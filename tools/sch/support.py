## @file   support.py
#
#  @brief  Check every IC has the supporting parts around it, decoupling, pull resistors, no floating inputs
#
#  @date   2026-12-21
#  @author Aryan Kashem
#
#  @details Usage, python support.py design.net [REF ...]
#           Rules (Midnight Sun Standards - Schematic and industry review notes)
#           - At least one capacitor to ground per power pin of each IC, counted on the IC's own sheet
#           - Inputs must not float, each input or bidirectional pin needs another part on its net
#           - Enable, reset, boot and mode pins should see a resistor or a rail, so the state in reset is known
#           This only finds what is missing. The datasheet's typical application still has to be compared
#           by hand, and the result written into the project's support table.

import re
import sys
from collections import defaultdict

from netlist import is_ground, load, short

ICS = re.compile(r"^(U|IC)\d+$")  # Refs checked
STRAP = re.compile(r"(^|[^A-Z])(EN|ENABLE|RST|RESET|NRST|BOOT\d?|MODE|SEL\d?|PG|CFG\d?|PROGRAMN|INITN|DONE|WP|HOLD|CS|LDAC|STB)($|[^A-Z])", re.I)  # Pins whose idle state matters


def caps_to_ground(parts, nets, net, sheet):
    """
    @brief  Capacitors on one sheet with one pin on net and the other on ground
    """
    out = []
    for n in nets[net]:
        p = parts.get(n.ref)
        if not p or not p.ref.startswith("C") or p.sheet != sheet:
            continue
        others = [q.net for q in p.pins if q.pin != n.pin]
        if any(is_ground(o) for o in others):
            out.append(p.ref)
    return out


def check(parts, nets, refs):
    """
    @brief  Find missing support parts
    @return List of (ref, problem) tuples
    """
    found = []
    for ref in refs:
        p = parts[ref]
        # Decoupling, compare power pins on each rail with the caps on that rail
        rails = defaultdict(list)
        for n in p.pins:
            if n.type.startswith("power_in") and not is_ground(n.net):
                rails[n.net].append(n.pin)
        for net, ps in rails.items():
            c = caps_to_ground(parts, nets, net, p.sheet)
            if not c:
                found.append((ref, f"no capacitor to ground on {short(net)} on its sheet ({len(ps)} power pins)"))
            elif len(c) < len(ps):
                found.append((ref, f"{short(net)} has {len(ps)} power pins and {len(c)} caps on its sheet, want one 100 nF per pin"))
        unused = []
        for n in p.pins:
            if "no_connect" in n.type:
                continue
            others = [q for q in nets[n.net] if q.ref != ref]
            # Floating inputs, nothing else on the net
            if n.type == "input" and not others:
                found.append((ref, f"input pin {n.pin} {n.name} on {short(n.net)} connects to nothing else"))
            elif n.type in ("bidirectional", "tri_state") and not others:
                unused.append(n.pin)
            # Strap pins, want a resistor or a rail so the state is known in reset
            if STRAP.search(n.name) and others:
                has_r = any(parts.get(q.ref) and q.ref.startswith("R") for q in others)
                rail = n.net.startswith("+") or is_ground(n.net) or short(n.net) in ("VIO", "VTARGET")
                if not has_r and not rail:
                    found.append((ref, f"pin {n.pin} {n.name} on {short(n.net)} has no pull resistor or rail, state in reset unknown"))
        # Unused IO is normal, but should carry a no-connect flag so it reads as intended
        if unused:
            found.append((ref, f"{len(unused)} IO pins go nowhere and have no no-connect flag ({' '.join(unused[:8])}{' ...' if len(unused) > 8 else ''})"))
    return found


if __name__ == "__main__":
    parts, nets = load(sys.argv[1])
    refs = sys.argv[2:] or sorted((r for r in parts if ICS.match(r)), key=lambda r: int(re.sub(r"\D", "", r)))
    found = check(parts, nets, refs)
    for ref, msg in found:
        print(f"{ref:5} {parts[ref].value:22} {msg}")
    print(f"{len(refs)} ICs checked, {len(found)} items to look at")
