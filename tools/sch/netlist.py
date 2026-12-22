## @file   netlist.py
#
#  @brief  Read a KiCad netlist into parts and nets, and print one part's pins as JSON
#
#  @date   2026-12-21
#  @author Aryan Kashem
#
#  @details Usage, python netlist.py design.net U9
#           Claude reads pins from this JSON, never by grepping .kicad_sch files, so pin numbers
#           and names always come from KiCad itself.
#           Make the netlist with kicad-cli sch export netlist -o design.net root.kicad_sch

import json
import sys
from dataclasses import dataclass, field

from symlib import ch, parse

GROUND = {"GND", "GNDA", "GNDD", "AGND", "DGND", "PGND"}  # Net names treated as ground


@dataclass
class Node:
    """
    @brief One pin of one part on a net
    """
    ref: str  # Part reference, e.g. U9
    pin: str  # Pin number
    name: str  # Pin name from the symbol, "" when unnamed
    type: str  # KiCad pin type, e.g. power_in, passive
    net: str  # Net name


@dataclass
class Part:
    """
    @brief One placed part
    """
    ref: str  # Reference
    value: str  # Value field
    footprint: str  # Footprint id
    lib: str  # Library symbol id
    sheet: str = ""  # Sheet path, e.g. /can1/
    fields: dict = field(default_factory=dict)  # Extra fields, e.g. LCSC
    pins: list = field(default_factory=list)  # Connected Nodes


def text(node, tag):
    """
    @brief  Unquoted value of a child, or ""
    """
    c = ch(node, tag)
    return c[0][1].strip('"') if c else ""


def short(net):
    """
    @brief  Net name without the sheet path, /target_io/IO0 becomes IO0
    """
    return net.rsplit("/", 1)[-1]


def load(path):
    """
    @brief  Parse a netlist file
    @param  path File from kicad-cli sch export netlist
    @return (parts by ref, nets by name) where nets map to lists of Node
    """
    d = parse(open(path, encoding="utf-8").read())
    parts = {}
    for c in ch(ch(d, "components")[0], "comp"):
        ls = ch(c, "libsource")
        lib = f'{text(ls[0], "lib")}:{text(ls[0], "part")}' if ls else ""
        fields = {text(f, "name"): f[-1].strip('"') if isinstance(f[-1], str) else "" for f in ch(ch(c, "fields")[0], "field")} if ch(c, "fields") else {}
        sp = ch(c, "sheetpath")
        parts[text(c, "ref")] = Part(text(c, "ref"), text(c, "value"), text(c, "footprint"), lib, text(sp[0], "names") if sp else "", fields)
    nets = {}
    for n in ch(ch(d, "nets")[0], "net"):
        name = text(n, "name")
        for k in ch(n, "node"):
            node = Node(text(k, "ref"), text(k, "pin"), text(k, "pinfunction"), text(k, "pintype"), name)
            nets.setdefault(name, []).append(node)
            if node.ref in parts:
                parts[node.ref].pins.append(node)
    return parts, nets


def is_ground(net):
    """
    @brief  True for ground nets
    """
    return short(net) in GROUND


if __name__ == "__main__":
    parts, _ = load(sys.argv[1])
    p = parts[sys.argv[2]]
    out = {"ref": p.ref, "value": p.value, "footprint": p.footprint, "lib": p.lib, "fields": p.fields,
           "pins": sorted(({"pin": n.pin, "name": n.name, "type": n.type, "net": n.net} for n in p.pins), key=lambda x: x["pin"])}
    print(json.dumps(out, indent=1))
