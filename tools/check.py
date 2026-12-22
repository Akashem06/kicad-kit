## @file   check.py
#
#  @brief  Run ERC and DRC on KiCad projects
#
#  @date   2026-12-19
#  @author Aryan Kashem

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

INSTALL_DIRS = [
    Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "KiCad",  # Per-user install
    Path(os.environ.get("PROGRAMFILES", "")) / "KiCad",  # System install
]


def find_kicad_cli():
    """
    @brief Find kicad-cli on PATH or in the Windows install folders
    @return Path to kicad-cli, exits if it is missing
    """
    if on_path := shutil.which("kicad-cli"):
        return on_path
    found = [cli for d in INSTALL_DIRS for cli in d.glob("*/bin/kicad-cli.exe")]
    if not found:
        sys.exit("kicad-cli not found, install KiCad or add it to PATH")
    # Newest version, from the folder name
    return str(max(found, key=lambda p: [int(n) for n in p.parts[-3].split(".") if n.isdigit()]))


def run_check(cli, kind, path):
    """
    @brief Run ERC or DRC on one file
    @param cli Path to kicad-cli
    @param kind Either erc or drc
    @param path Schematic or board file
    @return List of violations from the JSON report
    """
    command = ["sch", "erc"] if kind == "erc" else ["pcb", "drc", "--schematic-parity"]
    with tempfile.TemporaryDirectory() as tmp:
        report = Path(tmp) / "report.json"
        result = subprocess.run(
            [cli, *command, "--format", "json", "--output", str(report), str(path)],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        if result.returncode or not report.exists():
            sys.exit(f"{kind} failed on {path}\n{result.stdout}{result.stderr}")
        data = json.loads(report.read_text(encoding="utf-8"))

    if kind == "erc":
        return [v for sheet in data["sheets"] for v in sheet["violations"]]
    return data["violations"] + data["unconnected_items"] + data.get("schematic_parity", [])


def print_violations(kind, path, violations):
    """
    @brief Print the violations for one file
    @param kind Either erc or drc
    @param path Checked file
    @param violations Violations to print
    @return Number of errors, warnings not counted
    """
    errors = sum(v["severity"] == "error" for v in violations)
    print(f"\n{kind.upper()} {path.name}  {errors} errors, {len(violations) - errors} warnings")
    for v in violations:
        print(f"  {v['severity']:<8} {v['description']}")
        for item in v.get("items", []):
            print(f"           {item['description']}")
    return errors


def main():
    """
    @brief Check every KiCad project under a folder
    @return 0 if there are no errors, 1 otherwise
    """
    parser = argparse.ArgumentParser(description="Run ERC and DRC on KiCad projects")
    parser.add_argument("folder", type=Path, help="folder to search for .kicad_pro files")
    args = parser.parse_args()

    projects = sorted(args.folder.rglob("*.kicad_pro"))
    if not projects:
        sys.exit(f"No KiCad projects in {args.folder}")

    cli = find_kicad_cli()
    errors = 0
    for project in projects:
        for kind, suffix in (("erc", ".kicad_sch"), ("drc", ".kicad_pcb")):
            path = project.with_suffix(suffix)
            if path.exists():
                errors += print_violations(kind, path, run_check(cli, kind, path))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
