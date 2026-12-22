## @file   list_pins.py
#
#  @brief  Print the pins of symbols in a KiCad library
#
#  @date   2026-12-19
#  @author Aryan Kashem

import argparse
import sys
from pathlib import Path

from symbols import SYMBOL_LIB, load_symbols, print_pins


def main():
    """
    @brief Print pins for every symbol matching the given text
    @return 0 if a symbol matched, 1 otherwise
    """
    parser = argparse.ArgumentParser(description="Print the pins of a symbol")
    parser.add_argument("name", help="part of the symbol name, any case")
    parser.add_argument("--lib", type=Path, default=SYMBOL_LIB, help="symbol library to read")
    args = parser.parse_args()

    matches = {n: s for n, s in load_symbols(args.lib).items() if args.name.lower() in n.lower()}
    for name, symbol in matches.items():
        print_pins(name, symbol)
    if not matches:
        print(f"No symbol matching {args.name} in {args.lib}")
    return 0 if matches else 1


if __name__ == "__main__":
    sys.exit(main())
