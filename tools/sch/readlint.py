## @file   readlint.py
#
#  @brief  Readability checks ERC does not do, crossing wires, four way junctions, touching pins, text overlaps
#
#  @date   2026-12-21
#  @author Aryan Kashem
#
#  @details Usage, python readlint.py path/to/hw
#           Rules from Midnight Sun schematic onboarding and Aryan's drawing rules
#           - Wires should not cross, use a label instead
#           - No four way junctions, keep to T joins
#           - No two pins touching without a visible wire
#           - Text should not sit on other text
#           Text sizes are estimated (1.05 mm per character at 1.27 mm font), so overlaps are "possible".
#           Run textcheck.py too, for rotated text.

import glob
import math
import sys
from collections import Counter

from symlib import ch, parse, pins

CHAR_W = 1.05  # Estimated character width in mm at the 1.27 mm font
CHAR_H = 1.27  # Text height in mm
R = lambda v: round(v, 2)  # Round coordinates so equal points compare equal


def wires(d):
    """
    @brief  Wire segments as ((x1, y1), (x2, y2))
    """
    out = []
    for w in ch(d, "wire"):
        xy = ch(ch(w, "pts")[0], "xy")
        out.append(((R(float(xy[0][1])), R(float(xy[0][2]))), (R(float(xy[1][1])), R(float(xy[1][2])))))
    return out


def inside(p, s):
    """
    @brief  True when point p is strictly inside segment s, not at its ends
    """
    (x1, y1), (x2, y2) = s
    if p in s:
        return False
    if x1 == x2 == p[0]:
        return min(y1, y2) < p[1] < max(y1, y2)
    if y1 == y2 == p[1]:
        return min(x1, x2) < p[0] < max(x1, x2)
    return False


def crossings(ws):
    """
    @brief  Points where a horizontal and a vertical wire cross without either ending there
    """
    hs = [w for w in ws if w[0][1] == w[1][1]]
    vs = [w for w in ws if w[0][0] == w[1][0]]
    out = []
    for h in hs:
        for v in vs:
            p = (v[0][0], h[0][1])
            if inside(p, h) and inside(p, v):
                out.append(p)
    return out


def four_way(ws, dots):
    """
    @brief  Junction points with wires leaving in all four directions
    """
    out = []
    for p in dots:
        dirs = set()
        for a, b in ws:
            for s, e in ((a, b), (b, a)):
                if s == p or inside(p, (a, b)):
                    for q in (e,) if s == p else (a, b):
                        if q != p:
                            dirs.add((math.copysign(1, q[0] - p[0]) if q[0] != p[0] else 0, math.copysign(1, q[1] - p[1]) if q[1] != p[1] else 0))
        if len(dirs) >= 4:
            out.append(p)
    return out


def pin_ends(d):
    """
    @brief  Absolute pin end points of every placed symbol
    @return List of (point, ref, pin number)
    """
    lib = {c[1].strip('"'): c for c in ch(ch(d, "lib_symbols")[0], "symbol")}
    out = []
    for s in ch(d, "symbol"):
        lid = ch(s, "lib_id")[0][1].strip('"')
        if lid not in lib:
            continue
        at = ch(s, "at")[0]
        x, y, a = float(at[1]), float(at[2]), math.radians(float(at[3]))
        unit = int(ch(s, "unit")[0][1]) if ch(s, "unit") else 1
        ref = next((q[2].strip('"') for q in ch(s, "property") if q[1] == '"Reference"'), "?")
        ps = pins(lib[lid])
        for num, _, _, px, py, _ in ps.get(unit, []) + ps.get(0, []):
            rx, ry = px * math.cos(a) - py * math.sin(a), px * math.sin(a) + py * math.cos(a)
            out.append(((R(x + rx), R(y - ry)), ref, num))
    return out


def touching(ends, ws):
    """
    @brief  Pins of different parts that meet with no wire at that point
    """
    wired = {p for w in ws for p in w}
    at = {}
    for p, ref, num in ends:
        at.setdefault(p, []).append((ref, num))
    return [(p, v) for p, v in at.items() if len({r for r, _ in v}) > 1 and p not in wired and not p[0] == p[1] == 0]


def text_boxes(d):
    """
    @brief  Estimated boxes of labels and visible fields, as (x1, y1, x2, y2, text)
    """
    out = []

    def box(t, x, y, ang, just):
        w, h = len(t) * CHAR_W, CHAR_H
        if ang in (90, 270):
            return None  # textcheck.py reports rotated text
        if "left" in just:
            x1 = x
        elif "right" in just:
            x1 = x - w
        else:
            x1 = x - w / 2
        y1 = y - h if "bottom" in just else y - h / 2
        return (x1, y1, x1 + w, y1 + h, t)

    for kind in ("label", "hierarchical_label", "global_label"):
        for q in ch(d, kind):
            at = ch(q, "at")[0]
            just = " ".join(map(str, ch(ch(q, "effects")[0], "justify")[0][1:])) if ch(ch(q, "effects")[0], "justify") else ""
            b = box(q[1].strip('"'), float(at[1]), float(at[2]), int(float(at[3])) % 360, just or "left bottom")
            b and out.append(b)
    for s in ch(d, "symbol"):
        if ch(s, "lib_id")[0][1].startswith('"power'):
            continue
        for p in ch(s, "property"):
            eff = ch(p, "effects")
            if p[2] == '""' or ch(p, "hide") or (eff and ch(eff[0], "hide")):
                continue
            at = ch(p, "at")[0]
            just = " ".join(map(str, ch(eff[0], "justify")[0][1:])) if eff and ch(eff[0], "justify") else ""
            b = box(p[2].strip('"'), float(at[1]), float(at[2]), int(float(at[3])) % 180, just)
            b and out.append(b)
    return out


def overlaps(boxes):
    """
    @brief  Pairs of text boxes that overlap by more than a sliver
    """
    out = []
    for i, a in enumerate(boxes):
        for b in boxes[i + 1:]:
            dx = min(a[2], b[2]) - max(a[0], b[0])
            dy = min(a[3], b[3]) - max(a[1], b[1])
            if dx > .3 and dy > .3 and a[4] != b[4]:
                out.append((a[4], b[4], R(a[0]), R(a[1])))
    return out


def lint(path):
    """
    @brief  Print findings for one page
    @return Number of findings
    """
    d = parse(open(path, encoding="utf-8").read())
    ws = wires(d)
    dots = [(R(float(ch(j, "at")[0][1])), R(float(ch(j, "at")[0][2]))) for j in ch(d, "junction")]
    found = [f"wires cross at {p}" for p in crossings(ws)]
    found += [f"four way junction at {p}" for p in four_way(ws, dots)]
    found += [f"pins touch without a wire at {p}, {v}" for p, v in touching(pin_ends(d), ws)]
    found += [f"text may overlap, '{a}' and '{b}' near ({x}, {y})" for a, b, x, y in overlaps(text_boxes(d))]
    for f in found:
        print(f"{path.replace(chr(92), '/').rsplit('/', 1)[-1]:28} {f}")
    return len(found)


if __name__ == "__main__":
    root = sys.argv[1]
    files = glob.glob(root + "/*.kicad_sch") + glob.glob(root + "/sheets/*.kicad_sch")
    total = sum(lint(f) for f in files)
    print(f"{len(files)} pages, {total} readability items")
