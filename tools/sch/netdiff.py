## @file   netdiff.py
#
#  @brief  Compare two KiCad netlists and show what a change added or broke
#
#  @date   2026-12-21
#  @author Aryan Kashem
#
#  @details Usage, python netdiff.py old.net new.net [REF ...]
#           Wiring between parts that exist in both is compared. Listed REFs are left out of that
#           comparison and printed with the new parts, for parts that were renumbered on purpose.

import re
import sys


def read_nets(path):
    """
    @brief  Nets of a KiCad netlist
    @param  path Netlist file from kicad-cli sch export netlist
    @return Dict of net name to frozenset of (ref, pin)
    """
    text = open(path, encoding="utf-8").read()
    text = text[text.index("(nets"):]
    nets = {}
    for chunk in re.split(r"\(net\s", text)[1:]:
        name = re.search(r'\(name "([^"]*)"', chunk)[1]
        nets[name] = frozenset(re.findall(r'\(ref "([^"]*)"\)\s*\(pin "([^"]*)"', chunk))
    return nets


def main(old_path, new_path, loose):
    """
    @brief Print lost and changed wiring, then every net that gained new parts
    @param loose Refs to leave out of the comparison
    """
    old, new = read_nets(old_path), read_nets(new_path)
    old_refs = {q[0] for v in old.values() for q in v}
    keep = lambda q: q[0] not in loose
    before = {frozenset(filter(keep, v)) for v in old.values()}
    after = {frozenset(q for q in v if q[0] in old_refs and keep(q)) for v in new.values()}
    print("old wiring lost", len(before - after - {frozenset()}), "changed", len(after - before - {frozenset()}))
    for name, members in sorted(new.items()):
        if any(q[0] not in old_refs for q in members):
            shown = sorted(q for q in members if q[0] not in old_refs or q[0] in loose)
            print(name, *["%s.%s" % q for q in shown])


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], set(sys.argv[3:]))
