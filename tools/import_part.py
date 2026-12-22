## @file   import_part.py
#
#  @brief  Import LCSC parts into the shared KiCad library
#
#  @date   2026-12-19
#  @author Aryan Kashem

import argparse
import re
import subprocess
import sys

from symbols import LIB_BASE, load_symbols, print_pins

MODEL_DIR = "${AK_KICAD_KIT}/lib/ak.3dshapes"  # Portable 3D model folder


def _lcsc_id(text):
    if not re.fullmatch(r"C\d+", text.upper()):
        raise argparse.ArgumentTypeError(f"{text} is not an LCSC number like C2040")
    return text.upper()


def make_models_portable():
    """
    @brief Replace absolute 3D model paths with the AK_KICAD_KIT variable
    """
    absolute = LIB_BASE.with_suffix(".3dshapes").as_posix()
    for footprint in LIB_BASE.with_suffix(".pretty").glob("*.kicad_mod"):
        text = footprint.read_text(encoding="utf-8")
        if absolute in text:
            footprint.write_text(text.replace(absolute, MODEL_DIR), encoding="utf-8")


def import_parts(ids, overwrite=False):
    """
    @brief Download symbols, footprints and 3D models
    @param ids LCSC part numbers
    @param overwrite Replace parts already in the library
    @return Exit code from easyeda2kicad
    """
    command = [sys.executable, "-m", "easyeda2kicad", "--full", "--output", str(LIB_BASE)]
    command += ["--overwrite"] if overwrite else []
    return subprocess.run([*command, "--lcsc_id", *ids]).returncode


def main():
    """
    @brief Import the parts, then print the pins of what changed
    @return Exit code from easyeda2kicad
    """
    parser = argparse.ArgumentParser(description="Import LCSC parts into the ak library")
    parser.add_argument("ids", nargs="+", type=_lcsc_id, help="LCSC part numbers")
    parser.add_argument("--overwrite", action="store_true", help="replace existing parts")
    args = parser.parse_args()

    before = load_symbols()
    code = import_parts(args.ids, args.overwrite)
    make_models_portable()
    for name, symbol in load_symbols().items():
        if before.get(name) != symbol:
            print_pins(name, symbol)
    return code


if __name__ == "__main__":
    sys.exit(main())
