## @file   symbols.py
#
#  @brief  Read symbols and pins from a KiCad symbol library
#
#  @date   2026-12-19
#  @author Aryan Kashem

import re
from pathlib import Path

KIT_DIR = Path(__file__).resolve().parent.parent  # Root of the kicad-kit repo
LIB_BASE = KIT_DIR / "lib" / "ak"  # Library path without an extension
SYMBOL_LIB = LIB_BASE.with_suffix(".kicad_sym")  # Shared symbol library
TOKEN = re.compile(r'"(?:\\.|[^"\\])*"|[()]|[^\s()"]+')  # S-expression token


def parse(text):
    """
    @brief Parse KiCad S-expression text into nested lists
    @param text File contents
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
            stack[-1].append(token.strip('"'))
    return stack[0][0]


def _children(node, tag):
    return [c for c in node if isinstance(c, list) and c and c[0] == tag]


def load_symbols(path=SYMBOL_LIB):
    """
    @brief Load every symbol in a library
    @param path Symbol library file
    @return Dict of symbol name to parsed symbol, empty if the file is missing
    """
    if not path.exists():
        return {}
    symbols = {s[1]: s for s in _children(parse(path.read_text(encoding="utf-8")), "symbol")}
    # Derived symbols keep their pins in the parent
    return {
        name: s + [u for e in _children(s, "extends") for u in _children(symbols[e[1]], "symbol")]
        for name, s in symbols.items()
    }


def properties(symbol):
    """
    @brief Get the properties of a symbol
    @param symbol Parsed symbol
    @return Dict of property name to value
    """
    return {p[1]: p[2] for p in _children(symbol, "property")}


def pins(symbol):
    """
    @brief List the pins of a symbol, including its units
    @param symbol Parsed symbol
    @return Sorted list of (number, name, electrical type)
    """
    found = {
        (_children(pin, "number")[0][1], _children(pin, "name")[0][1], pin[1])
        for node in [symbol, *_children(symbol, "symbol")]
        for pin in _children(node, "pin")
    }
    # Numeric pins in order first, then BGA style names
    return sorted(found, key=lambda p: (not p[0].isdigit(), int(p[0]) if p[0].isdigit() else 0, p))


def print_pins(name, symbol):
    """
    @brief Print a pin table to check against the datasheet
    @param name Symbol name
    @param symbol Parsed symbol
    """
    props = properties(symbol)
    print(f"\n{name}  footprint {props.get('Footprint') or 'none'}")
    print(f"datasheet {props.get('Datasheet') or 'none'}")
    for number, pin_name, kind in pins(symbol):
        print(f"  {number:>5}  {pin_name:<24} {kind}")
