## @file   render.py
#
#  @brief  Render schematic pages to PNG, to review them without opening KiCad
#
#  @date   2026-12-21
#  @author Aryan Kashem
#
#  @details Usage, python render.py path/to/root.kicad_sch out_dir [page ...]
#           Pages are named like the SVG export, e.g. bus-forge-target_io-pin0. No names renders all.
#           Needs Chrome for the SVG to PNG step.

import os
import subprocess
import sys
from pathlib import Path

from symlib import KICAD_CLI

CHROME = next((p for p in (r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                           r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe") if os.path.exists(p)), None)  # Headless browser
SIZE = (2400, 1697)  # PNG size, A sheet aspect ratio


def render(root, out, names=()):
    """
    @brief  Export every page as SVG, then the chosen ones as PNG
    @param  root  Root .kicad_sch file
    @param  out   Output folder
    @param  names SVG names without extension, all when empty
    @return Paths of the PNG files
    """
    out = Path(out).resolve()
    svg = out / "svg"
    svg.mkdir(parents=True, exist_ok=True)
    subprocess.run([str(KICAD_CLI), "sch", "export", "svg", "-o", str(svg), str(root)], check=True, capture_output=True)
    done = []
    for name in names or [p.stem for p in svg.glob("*.svg")]:
        html = out / f"{name}.html"
        html.write_text(f'<body style="margin:0"><img src="svg/{name}.svg" width={SIZE[0]}>')
        png = out / f"{name}.png"
        subprocess.run([CHROME, "--headless=new", "--disable-gpu", f"--screenshot={png}", f"--window-size={SIZE[0]},{SIZE[1]}",
                        html.as_uri()], capture_output=True, timeout=90)
        html.unlink()
        done.append(png)
    return done


if __name__ == "__main__":
    for p in render(sys.argv[1], sys.argv[2], sys.argv[3:]):
        print(p, "ok" if p.exists() else "FAILED")
