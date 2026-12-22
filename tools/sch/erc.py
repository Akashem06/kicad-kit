## @file   erc.py
#
#  @brief  Run KiCad ERC and print violation counts by severity and type
#
#  @date   2026-12-21
#  @author Aryan Kashem
#
#  @details Usage, python erc.py path/to/root.kicad_sch [report.json]
#           Compare the counts with the last run, a change should not add any.

import collections
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from symlib import KICAD_CLI


def run(root, report=None):
    """
    @brief  Run ERC on a schematic
    @param  root   Root .kicad_sch file
    @param  report Where to keep the JSON report, a temp file when None
    @return Counter of (severity, type)
    """
    report = Path(report or Path(tempfile.gettempdir()) / "erc.json")
    subprocess.run([str(KICAD_CLI), "sch", "erc", "--format", "json", "--severity-all", "-o", str(report), str(root)],
                   check=True, capture_output=True)
    d = json.loads(report.read_text(encoding="utf-8"))
    return collections.Counter((v["severity"], v["type"]) for s in d["sheets"] for v in s["violations"])


if __name__ == "__main__":
    for (sev, kind), n in sorted(run(*sys.argv[1:3]).items()):
        print(f"{sev:8} {kind:28} {n}")
