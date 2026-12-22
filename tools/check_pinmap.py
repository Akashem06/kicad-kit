## @file   check_pinmap.py
#
#  @brief  Check an STM32 pin map against the official ST pin data
#
#  @date   2026-12-19
#  @author Aryan Kashem

import argparse
import csv
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

PIN_DATA_URL = "https://raw.githubusercontent.com/STMicroelectronics/STM32_open_pin_data/master/mcu"  # ST open pin data
CACHE_DIR = Path(__file__).resolve().parent.parent / ".pin_cache"  # Downloaded pin files


def load_pins(mcu):
    """
    @brief Load the I/O pins of an STM32, downloading the pin file once
    @param mcu ST pin data name, for example STM32H723VETx
    @return Dict of pin name to the set of signals it supports
    """
    path = CACHE_DIR / f"{mcu}.xml"
    if not path.exists():
        CACHE_DIR.mkdir(exist_ok=True)
        with urllib.request.urlopen(f"{PIN_DATA_URL}/{mcu}.xml", timeout=30) as response:
            path.write_bytes(response.read())
    root = ET.parse(path).getroot()
    ns = {"st": root.tag[1:root.tag.index("}")]}
    # Names look like PH0-OSC_IN or PA13(JTMS/SWDIO), keep the port name only
    return {
        re.split(r"[-(]", pin.get("Name"))[0]: {s.get("Name") for s in pin.findall("st:Signal", ns)}
        for pin in root.findall("st:Pin", ns)
        if pin.get("Type") == "I/O"
    }


def find_problems(rows, pins):
    """
    @brief Find missing pins, pins or nets used twice, and unsupported signals
    @param rows Pin map rows with net, pin and signal
    @param pins Dict from load_pins
    @return List of problem descriptions
    """
    problems = []
    seen = {"pin": set(), "net": set()}
    for row in rows:
        if row["pin"] not in pins:
            problems.append(f"{row['net']} uses {row['pin']}, which this package does not have")
        elif row["signal"] != "GPIO" and row["signal"] not in pins[row["pin"]]:
            problems.append(f"{row['pin']} has no {row['signal']}")
        for key, used in seen.items():
            if row[key] in used:
                problems.append(f"{key} {row[key]} is used twice")
            used.add(row[key])
    return problems


def main():
    """
    @brief Check one pin map file
    @return 0 if the pin map works, 1 otherwise
    """
    parser = argparse.ArgumentParser(description="Check an STM32 pin map")
    parser.add_argument("mcu", help="ST pin data name, for example STM32H723VETx")
    parser.add_argument("map", type=Path, help="CSV with net, pin and signal columns")
    args = parser.parse_args()

    pins = load_pins(args.mcu)
    with args.map.open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    problems = find_problems(rows, pins)
    for problem in problems:
        print(f"error  {problem}")
    free = sorted(set(pins) - {row["pin"] for row in rows})
    print(f"{len(rows)} of {len(pins)} pins used, {len(problems)} errors")
    print(f"free  {' '.join(free)}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
