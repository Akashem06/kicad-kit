## @file   symlib.py
#
#  @brief  Load KiCad symbols as nested lists, with pin positions
#
#  @date   2026-12-21
#  @author Aryan Kashem

import os
import re
from pathlib import Path

KIT_DIR = Path(__file__).resolve().parents[2]  # Root of the kicad-kit repo
KICAD_DIR = Path(os.environ.get("KICAD_DIR", Path.home() / "AppData/Local/Programs/KiCad/10.0"))  # KiCad install
KICAD_CLI = KICAD_DIR / "bin" / "kicad-cli.exe"  # Command line tool
SYMBOL_DIR = KICAD_DIR / "share/kicad/symbols"  # Stock symbol libraries
FOOTPRINT_DIR = KICAD_DIR / "share/kicad/footprints"  # Stock footprint libraries
AK_SYMBOLS = KIT_DIR / "lib/ak.kicad_sym"  # Shared symbol library
AK_FOOTPRINTS = KIT_DIR / "lib/ak.pretty"  # Shared footprint library
TOKEN = re.compile(r'"(?:\\.|[^"\\])*"|[()]|[^\s()"]+')  # S-expression token
_cache = {}  # Library name to {symbol name: symbol}


def parse(text):
    """
    @brief  Parse KiCad S-expression text into nested lists
    @param  text File contents
    @return The top level expression
    """
    stack = [[]]
    for token in TOKEN.findall(text):
        if token == "(":
            stack.append([])
        elif token == ")":
            done = stack.pop()
            stack[-1].append(done)
        else:
            stack[-1].append(token)
    return stack[0][0]


def dump(node):
    """
    @brief  Write nested lists back to S-expression text on one line
    @param  node Expression or atom
    @return Text
    """
    return node if isinstance(node, str) else "(" + " ".join(map(dump, node)) + ")"


def ch(node, tag):
    """
    @brief  Children of a node with the given tag
    @param  node Expression
    @param  tag  First atom to match, e.g. "pin"
    @return List of matching children
    """
    return [c for c in node if isinstance(c, list) and c and c[0] == tag]


def lib(name):
    """
    @brief  Load a symbol library once, "ak" is the shared one
    @param  name Library nickname
    @return Dict of symbol name to symbol
    """
    if name not in _cache:
        path = AK_SYMBOLS if name == "ak" else SYMBOL_DIR / f"{name}.kicad_sym"
        top = parse(path.read_text(encoding="utf-8"))
        _cache[name] = {s[1].strip('"'): s for s in ch(top, "symbol")}
    return _cache[name]


def load(name, symbol):
    """
    @brief  Flattened symbol, derived ones merged with their parent
    @param  name   Library nickname
    @param  symbol Symbol name
    @return Symbol expression
    """
    s = lib(name)[symbol]
    ext = ch(s, "extends")
    if not ext:
        return s
    parent_name = ext[0][1].strip('"')
    parent = load(name, parent_name)
    mine = {q[1]: q for q in ch(s, "property")}
    out = ["symbol", f'"{symbol}"']
    seen = set()
    for c in parent[2:]:
        if isinstance(c, list) and c[0] == "property":
            out.append(mine.get(c[1], c))
            seen.add(c[1])
        elif isinstance(c, list) and c[0] == "symbol":
            # Rename units from the parent name to ours
            out.append([c[0], '"' + symbol + c[1].strip('"')[len(parent_name):] + '"', *c[2:]])
        else:
            out.append(c)
    return out + [q for k, q in mine.items() if k not in seen]


def pins(s):
    """
    @brief  Pins of a symbol by unit, body style 1 only
    @param  s Symbol expression
    @return Dict of unit to list of (number, name, type, x, y, angle), unit 0 is shared
    """
    out = {}
    for u in ch(s, "symbol"):
        unit, body = map(int, u[1].strip('"').rsplit("_", 2)[1:])
        if body > 1:
            continue
        for p in ch(u, "pin"):
            at = ch(p, "at")[0]
            out.setdefault(unit, []).append((ch(p, "number")[0][1].strip('"'), ch(p, "name")[0][1].strip('"'), p[1],
                                             float(at[1]), float(at[2]), int(float(at[3]))))
    return out


def prop(s, key):
    """
    @brief  Value of a symbol property
    @param  s   Symbol expression
    @param  key Property name, e.g. "Footprint"
    @return Value, or "" when missing
    """
    return next((q[2].strip('"') for q in ch(s, "property") if q[1] == f'"{key}"'), "")
