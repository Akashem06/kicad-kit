## @file   placer.py
#
#  @brief  Place library symbols with every pin wired to a label, a supply or a no connect
#
#  @date   2026-12-21
#  @author Aryan Kashem
#
#  @details Coordinates passed to Placer.part are in 2.54 mm grid units, all others in mm.
#           A project fills LCSC and adds its own rails to RAILS before placing parts.

import copy

from symlib import ch, dump, load, pins, prop

G = 2.54  # Grid in mm
STOCK_POWER = {"+5V", "+3V3", "+1V8", "+2V5", "+1V1", "GND"}  # Rails with their own KiCad power symbol
RAILS = set(STOCK_POWER)  # Nets drawn as supply symbols, others get the VCC symbol with the net as value
LCSC = {}  # Value to LCSC part number
OPEN = []  # Pins left undecided, as (ref, number, name)
PROJECT = "project"  # Project name written into symbol instances


def f(v):
    """
    @brief  Short number text for KiCad files
    @param  v Value in mm
    @return Text with up to 4 decimals and no trailing zeros
    """
    return f"{v:.4f}".rstrip("0").rstrip(".") or "0"


class Placer:
    """
    @brief   Writes symbols, wires and supplies into one Sch page
    @details Keeps the embedded symbol copies and a list of busy areas so supplies do not land on labels
    """

    def __init__(p, s, paths, refs):
        """
        @brief  Start placing on a page
        @param  s     Page with o (text), u() (next uuid) and label()
        @param  paths Sheet instance paths, one per use of the page
        @param  refs  Shared Refs counter
        """
        p.s = s
        p.paths = paths
        p.refs = refs
        p.libs = {}
        p.occ = []

    def emb(p, l, n):
        """
        @brief  Embed a library symbol in the page once
        @return The flattened symbol
        """
        k = f"{l}:{n}"
        if k not in p.libs:
            c = copy.deepcopy(load(l, n))
            c[1] = f'"{k}"'
            p.libs[k] = c
        return load(l, n)

    def wire(p, *q):
        """
        @brief Draw wires through points in mm
        """
        for a, b in zip(q, q[1:]):
            if a != b:
                p.s.o += f'(wire (pts (xy {f(a[0])} {f(a[1])}) (xy {f(b[0])} {f(b[1])})) (stroke (width 0) (type default)) (uuid "{p.s.u()}"))\n'

    def inst(p, l, n, unit, x, y, rot, refs, val, props, nums):
        """
        @brief Write one symbol instance
        @param props List of (key, value, x, y, angle, hidden, justify)
        @param nums  Pin numbers that need a uuid
        """
        pr = "".join(f'(property "{k}" "{v}" (at {f(X)} {f(Y)} {a}){" (hide yes)" if h else ""} (effects (font (size 1.27 1.27)){j}))\n'
                     for k, v, X, Y, a, h, j in props)
        pi = "".join(f'(pin "{q}" (uuid "{p.s.u()}"))' for q in nums)
        ins = "".join(f'(path "{a}" (reference "{r}") (unit {unit}))' for a, r in zip(p.paths, refs))
        p.s.o += (f'(symbol (lib_id "{l}:{n}") (at {f(x)} {f(y)} {rot}) (unit {unit}) (exclude_from_sim no) (in_bom yes) '
                  f'(on_board yes) (dnp no) (uuid "{p.s.u()}")\n{pr}{pi}(instances (project "{PROJECT}" {ins})))\n')

    def rail(p, net, x, y, d):
        """
        @brief Supply symbol at (x, y) mm, pointing U, D, L or R
        """
        n = net if net in STOCK_POWER else "VCC"
        p.emb("power", n)
        g = net == "GND"
        rot = {"U": 180 if g else 0, "D": 0 if g else 180, "L": 270 if g else 90, "R": 90 if g else 270}[d]
        dx, dy = {"U": (0, -1), "D": (0, 1), "L": (-1, 0), "R": (1, 0)}[d]
        o = 3.6 + (len(net) * .6 if dx else 0)
        r = [f"#PWR{p.refs.power():04d}" for _ in p.paths]
        p.inst("power", n, 1, x, y, rot, r, net, [("Reference", r[0], x, y, 0, 1, ""), ("Value", net, x + dx * o, y + dy * o, 90 if dx else 0, 0, "")], ["1"])

    def part(p, l, n, refs, val, x, y, nets, unit=1, fp=None, stub=2, at={}, lcsc=None):
        """
        @brief   Place a symbol and wire every pin
        @param   x, y  Position in grid units
        @param   nets  Pin number to net. "NC" for a no connect, "WIRE" to wire by hand, None for undecided
        @param   at    Optional {"Reference": (dx, dy), "Value": (dx, dy)} text offsets in grid units
        @param   lcsc  LCSC number, when the value alone does not pick the part (e.g. a 0402 100nF)
        @details Rails get a supply symbol, other nets a short wire and a label
        """
        s = p.emb(l, n)
        x *= G
        y *= G
        allp = pins(s)
        ps = allp.get(unit) or allp[0]

        def pos(k):
            return next(([float(v) for v in ch(q, "at")[0][1:4]], [j for j in ch(ch(q, "effects")[0], "justify")])
                        for q in ch(s, "property") if q[1] == f'"{k}"')

        pr = []
        for k, v in (("Reference", refs[0]), ("Value", val)):
            (a, b, _), j = pos(k)
            if k in at:
                a, b, j = at[k][0] * G, -at[k][1] * G, []
            pr.append((k, v, x + a, y - b, 0, 0, " " + dump(j[0]) if j else ""))
        for k, v in (("Footprint", fp or prop(s, "Footprint")), ("Datasheet", prop(s, "Datasheet")), ("LCSC", lcsc or prop(s, "LCSC Part") or LCSC.get(val, ""))):
            if v:
                pr.append((k, v, x, y, 0, 1, ""))
        p.inst(l, n, unit, x, y, 0, refs, val, pr, [q[0] for q in ps])

        # Group pins by side, stacked pins must share a net
        D = {0: "L", 180: "R", 90: "D", 270: "U"}
        V = {"L": (-1, 0), "R": (1, 0), "U": (0, -1), "D": (0, 1)}
        side = {}
        seen = {}
        for num, name, ty, px, py, a in ps:
            net = nets.get(num)
            if (px, py) in seen:
                assert seen[px, py] == net, (n, num, net)
                continue
            seen[px, py] = net
            side.setdefault((D[a], px if a in (0, 180) else py), []).append((x + px, y - py, net, num, name))

        def hits(b):
            return any(b[0] < o[2] and o[0] < b[2] and b[1] < o[3] and o[1] < b[3] for o in p.occ)

        def sym(net, x, y):
            w = max(3, len(net) * 1.15) / 2
            return (x - w, y if net == "GND" else y - 4.4, x + w, y + 4.4 if net == "GND" else y)

        for (d, _), q in side.items():
            vx, vy = V[d]
            q.sort(key=lambda z: (z[1], z[0]))
            runs = []
            for a, b, net, num, name in q:
                if net in RAILS:
                    # Neighbouring pins on the same rail share one supply symbol
                    if d in "LR" and runs and runs[-1][0] == net and abs(b - runs[-1][1][-1][1]) < 1.5 * G:
                        runs[-1][1].append((a, b))
                    else:
                        runs.append((net, [(a, b)]))
                elif net == "NC":
                    p.s.o += f'(no_connect (at {f(a)} {f(b)}) (uuid "{p.s.u()}"))\n'
                elif net == "WIRE":
                    pass
                elif net is None:
                    OPEN.append((refs[0], num, name))
                else:
                    if d in "LR":
                        e = (a + vx * G * stub, b)
                        p.wire((a, b), e)
                        left = d == "L"
                    else:
                        m = (a, b + vy * G * 2)
                        e = (a + G, m[1])
                        p.wire((a, b), m, e)
                        left = False
                    p.s.label(net, e[0] / G, e[1] / G, left)
                    w = len(net) * 1.15
                    p.occ.append((e[0] - w if left else e[0], e[1] - 1.9, e[0] if left else e[0] + w, e[1] - .1))
                    p.occ.append((min(a, e[0]), b - .1, max(a, e[0]), b + .1))
            for net, z in runs:
                if d in "UD":
                    o = (z[0][0], z[0][1] + vy * G)
                    p.wire(z[0], o)
                    p.rail(net, *o, "D" if net == "GND" else "U")
                    p.occ.append(sym(net, *o))
                    continue
                e = [(a + vx * G, b) for a, b in z]
                for c, h in zip(z, e):
                    p.wire(c, h)
                for c, h in zip(e, e[1:]):
                    p.wire(c, h)
                if len(e) > 1:
                    p.occ.append((e[0][0] - .1, e[0][1], e[0][0] + .1, e[-1][1]))
                i = len(e) - 1 if net == "GND" else 0
                for j, c in enumerate(e):
                    if 0 < j < len(e) - 1 or (len(e) > 1 and j == i):
                        p.s.dot(c[0] / G, c[1] / G)
                # Walk outwards until the supply symbol has room
                for k in range(1, 12):
                    o = (e[i][0] + vx * G * k, e[i][1])
                    line = (min(e[i][0], o[0]) + .2, o[1] - .1, max(e[i][0], o[0]) - .2, o[1] + .1)
                    if not hits(sym(net, *o)) and not hits(line):
                        break
                else:
                    raise SystemExit(f"no room for {net} on {refs[0]}")
                p.wire(e[i], o)
                p.rail(net, *o, "D" if net == "GND" else "U")
                p.occ += [sym(net, *o), line]

    def finish(p):
        """
        @brief Write the embedded symbols into the page
        """
        p.s.o = p.s.o.replace("(lib_symbols)", "(lib_symbols\n" + "\n".join(dump(c) for c in p.libs.values()) + ")", 1)


class Refs:
    """
    @brief Reference counters shared by every page of a project
    """
    n = 0  # Last U number
    w = 0  # Last regular #PWR number
    hi = 900  # Last #PWR number from the high range
    extra = False  # Use the high range, so new supplies do not renumber later pages
    c = {"C": 1}  # Last number per prefix

    def x(r, k):
        """
        @brief  Next reference for a prefix
        @return One element list, e.g. ["R12"]
        """
        r.c[k] = r.c.get(k, 0) + 1
        return [f"{k}{r.c[k]}"]

    def u(r, k=1):
        """
        @brief  Next k IC references, one per use of a page
        """
        a = [f"U{r.n + i + 1}" for i in range(k)]
        r.n += k
        return a

    def power(r):
        """
        @brief  Next supply symbol number
        """
        if r.extra:
            r.hi += 1
            return r.hi
        r.w += 1
        return r.w
