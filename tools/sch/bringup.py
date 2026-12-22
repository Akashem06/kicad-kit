## @file   bringup.py
#
#  @brief  Draft a first power-up and bring-up plan from the netlist's power tree
#
#  @date   2026-12-21
#  @author Aryan Kashem
#
#  @details Usage, python bringup.py design.net > docs/bringup.md
#           Finds every rail, what makes it (regulator pin or inductor), its test points and loads, and orders
#           rails so each one comes after the rail feeding it. Expected voltages come from the net name
#           (+3V3 is 3.3 V), anything else is left for the human to fill in. Review and edit the result.

import re
import sys
from collections import defaultdict

from netlist import is_ground, load, short

ICS = re.compile(r"^U\d+$")  # Refs that count as chips


def volts(name):
    """
    @brief  Voltage from a rail name, +3V3 is 3.3, None when the name does not say
    """
    m = re.fullmatch(r"[+]?(\d+)V(\d*)[A-Z]?", short(name))
    return float(f"{m[1]}.{m[2] or 0}") if m else None


def rails(parts, nets):
    """
    @brief  Power nets and what drives them
    @return Dict of net to {"src": set of refs, "fed_by": set of nets, "tp": [...], "loads": set}
    """
    out = {}
    for net, nodes in nets.items():
        if is_ground(net):
            continue
        powered = [n for n in nodes if n.type.startswith("power_in")]
        driven = [n for n in nodes if n.type.startswith("power_out")]
        if not powered and not driven:
            continue
        r = {"src": set(), "fed_by": set(), "tp": [], "loads": set()}
        for n in driven:
            r["src"].add(n.ref)
        # Buck outputs come through an inductor, credit the chip driving its switch node
        for n in nodes:
            if n.ref.startswith("L") and not driven and n.ref in parts:
                sw = [q.net for q in parts[n.ref].pins if q.net != net]
                r["src"] |= {q.ref for s in sw for q in nets.get(s, []) if q.type.startswith("power_out")} or {n.ref}
            if n.ref.startswith("TP"):
                r["tp"].append(n.ref)
        r["loads"] = {n.ref for n in powered if ICS.match(n.ref)}
        # Skip switch nodes and core caps, nothing loads them and nobody probes them
        if r["loads"] or r["tp"]:
            out[net] = r
    # A rail is fed by the power inputs of the chips that make it
    for net, r in out.items():
        for src in r["src"]:
            for n in parts[src].pins if src in parts else []:
                if n.net in out and n.net != net and n.type.startswith("power_in"):
                    r["fed_by"].add(n.net)
    return out


def order(rs):
    """
    @brief  Rails sorted so each comes after its feeding rails
    """
    depth = {}

    def d(net, seen=()):
        if net in depth:
            return depth[net]
        if net in seen:
            return 0
        depth[net] = 1 + max((d(f, seen + (net,)) for f in rs[net]["fed_by"]), default=-1)
        return depth[net]

    return sorted(rs, key=lambda n: (d(n), short(n)))


def main(path):
    """
    @brief Print the plan as Markdown
    """
    parts, nets = load(path)
    rs = rails(parts, nets)
    seq = order(rs)
    tp = lambda r: ", ".join(rs[r]["tp"]) or "no test point, add one"
    print("# Bring-up plan (draft)\n\nGenerated from the netlist by kicad-kit bringup.py. Edit before use.\n")
    print("## Before power\n")
    print("- Visual check under a microscope, solder bridges on fine pitch parts, part orientation")
    for r in seq:
        print(f"- Resistance {short(r)} to GND at {tp(r)}, expect no short (well above 10 ohm, note the value)")
    print("\n## First power\n")
    print("- Bench supply, current limit about 100 mA, then raise once nothing gets hot")
    print("- Only the input rail first. Fit or enable the next stage only after the previous one measures right\n")
    print("| Step | Rail | Made by | Fed from | Expect | Measure at | Loads |")
    print("|---|---|---|---|---|---|---|")
    for i, r in enumerate(seq, 1):
        v = volts(r)
        src = ", ".join(f"{s} {parts[s].value}" for s in sorted(rs[r]["src"]) if s in parts) or "connector or outside"
        print(f"| {i} | {short(r)} | {src} | {', '.join(map(short, sorted(rs[r]['fed_by']))) or '-'} | {f'{v:g} V' if v else 'fill in'} | {tp(r)} | {len(rs[r]['loads'])} chips |")
    print("\n## Then\n")
    crystals = sorted(p.ref for p in parts.values() if p.ref.startswith("Y"))
    print(f"- Clocks, scope each crystal or oscillator ({', '.join(crystals) or 'none found'}) at the load cap, check frequency")
    print("- Debug, attach SWD or JTAG, read the chip ID before loading any firmware")
    print("- Reset and strap pins, measure each one in reset, compare with the support table")
    print("- One interface at a time, with a known good test (loopback, read an ID register)")
    print("- Write every measurement into the bring-up log with the date and board serial")


if __name__ == "__main__":
    main(sys.argv[1])
