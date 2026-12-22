# KiCad Kit

Shared KiCad 10 symbols, footprints and scripts for the projects in this folder.

## Setup

1. Run `uv sync`
2. In KiCad, Preferences > Configure Paths, add `AK_KICAD_KIT` pointing at this folder
3. Add `${AK_KICAD_KIT}/lib/ak.kicad_sym` and `${AK_KICAD_KIT}/lib/ak.pretty` as global libraries named `ak`, once the first part is imported

## Use

```
uv run tools/import_part.py C2040
uv run tools/list_pins.py RP2040
uv run tools/check.py ~/Projects/hardware/bus-tool/hw
uv run tools/check_pinmap.py STM32H723VETx ~/Projects/hardware/bus-tool/hw/mcu_pins.csv
```

- `import_part.py` adds LCSC parts to the `ak` library and prints their pins
- `list_pins.py` prints the pins of a symbol already in the library
- `check.py` runs ERC and DRC on every KiCad project in a folder, and exits 1 on errors
- `check_pinmap.py` checks an STM32 pin map against the official ST pin data

## Schematic tools

Plain Python in `tools/sch`, used by projects that draw their pages from code (Bus Forge `hw/gen`).

- `symlib.py` loads symbols and pin positions, `placer.py` places parts and wires every pin
- `erc.py` prints ERC counts, `netdiff.py` shows wiring a change added or broke
- `fpcheck.py` checks footprints have a pad for every pin, `textcheck.py` finds rotated text
- `render.py` turns pages into PNGs, `livecheck.py` says if a generated page is safe to install
- `netlist.py` prints one part's pins and nets as JSON from a KiCad netlist
- `support.py` finds missing decoupling, floating inputs and strap pins with no pull
- `readlint.py` finds crossing wires, four way junctions, touching pins and overlapping text
- `lcsc.py` searches parts with stock and price (jlcsearch) and checks every LCSC number in a design
- `bringup.py` drafts a power-up plan from the power tree

Imported parts are community drawn. Check the pins and footprint against the datasheet before using one.

## Resources

- [easyeda2kicad](https://github.com/uPesy/easyeda2kicad.py)
- [kicad-cli docs](https://docs.kicad.org/10.0/en/cli/cli.html)
