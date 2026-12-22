## @file   textcheck.py
#
#  @brief  Find text that would draw rotated, and supplies that do not point up or down
#
#  @date   2026-12-21
#  @author Aryan Kashem
#
#  @details Usage, python textcheck.py path/to/hw
#           Checks the root page and every page in sheets/

import glob
import sys

from symlib import ch, parse, pins


def check_page(path):
    """
    @brief  Print problems on one page
    @return Number of text items checked
    """
    d = parse(open(path, encoding="utf-8").read())
    embedded = ch(d, "lib_symbols")[0]
    lib = {c[1]: c for c in ch(embedded, "symbol")}
    n = 0
    for kind in ("label", "hierarchical_label", "global_label"):
        for q in ch(d, kind):
            n += 1
            if ch(q, "at")[0][3] in ("90", "270"):
                print(path, "rotated", kind, q[1])
    for q in ch(d, "symbol"):
        lib_id = ch(q, "lib_id")[0][1]
        rot = int(ch(q, "at")[0][3]) % 180
        for p in ch(q, "property"):
            if p[2] == '""' or ch(p, "hide") or ch(ch(p, "effects")[0], "hide"):
                continue
            n += 1
            if (int(float(ch(p, "at")[0][3])) + rot) % 180:
                print(path, "rotated text", p[1], p[2])
        if lib_id.startswith('"power'):
            if ch(q, "at")[0][3] not in ("0", "180"):
                print(path, "sideways supply", ch(q, "at"))
            continue
        s = lib[lib_id]
        # Passives may stand vertical, IC pins must read left to right
        if "Device:" in s[1] or "Crystal" in s[1]:
            continue
        for unit in pins(s).values():
            for pin in unit:
                n += 1
                if pin[5] in (90, 270) and not ch(s, "pin_numbers"):
                    print(path, "vertical pin with a number", s[1], pin[0])
    return n


if __name__ == "__main__":
    root = sys.argv[1]
    total = sum(check_page(f) for f in glob.glob(root + "/*.kicad_sch") + glob.glob(root + "/sheets/*.kicad_sch"))
    print(total, "text items checked")
