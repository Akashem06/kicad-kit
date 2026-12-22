## @file   fpcheck.py
#
#  @brief  Check every part's footprint exists and has a pad for each connected pin
#
#  @date   2026-12-21
#  @author Aryan Kashem
#
#  @details Usage, python fpcheck.py design.net
#           Also lists values with no LCSC field. Footprint dimensions are not checked.

import sys

from symlib import AK_FOOTPRINTS, FOOTPRINT_DIR, ch, dump, parse


def footprint_path(name):
    """
    @brief  File of a footprint like "Package_SO:SOIC-8"
    """
    lib, fp = name.split(":")
    folder = AK_FOOTPRINTS if lib == "ak" else FOOTPRINT_DIR / f"{lib}.pretty"
    return folder / f"{fp}.kicad_mod"


def main(netlist):
    """
    @brief Print the count, bad parts and values without an LCSC number
    """
    d = parse(open(netlist, encoding="utf-8").read())
    used = {}
    for net in ch(ch(d, "nets")[0], "net"):
        for node in ch(net, "node"):
            used.setdefault(ch(node, "ref")[0][1], set()).add(ch(node, "pin")[0][1].strip('"'))
    count, bad, no_lcsc = 0, [], set()
    for comp in ch(ch(d, "components")[0], "comp"):
        ref = ch(comp, "ref")[0][1]
        path = footprint_path(ch(comp, "footprint")[0][1].strip('"'))
        count += 1
        if not path.exists():
            bad.append((ref, path.name, "missing"))
            continue
        pads = {p[1].strip('"') for p in ch(parse(path.read_text(encoding="utf-8")), "pad")}
        if not used.get(ref, set()) <= pads:
            bad.append(ref)
        # Bare test point pads are copper only, nothing to buy
        if "LCSC" not in dump(comp) and not path.parent.name.startswith("TestPoint"):
            no_lcsc.add(ch(comp, "value")[0][1])
    print(count, "footprints bad", bad, "no LCSC", sorted(no_lcsc))


if __name__ == "__main__":
    main(sys.argv[1])
