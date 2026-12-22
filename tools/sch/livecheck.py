## @file   livecheck.py
#
#  @brief  Check it is safe to overwrite live pages with generated ones
#
#  @date   2026-12-21
#  @author Aryan Kashem
#
#  @details Usage, python livecheck.py live_hw generated_hw
#           For each page, says if the generated copy differs from the live one, and if KiCad's local
#           history (live_hw/.history) holds edits that are not in the live file yet. Pages someone
#           edited by hand must not be overwritten.

import collections
import re
import subprocess
import sys
from pathlib import Path

from symlib import dump, parse


def items(text):
    """
    @brief  Top level items of a page, ignoring layout of the file
    @return Counter of item text
    """
    c = collections.Counter()
    for q in parse(text)[1:]:
        if isinstance(q, list):
            c[re.sub(r"\s+", " ", dump(q))] += 1
    return c


def history(live, rel):
    """
    @brief  A page as KiCad's last autosave in .history has it
    @return (text, unix time of that autosave), or (None, 0) when there is none
    """
    git = ["git", "-C", str(live / ".history")]
    r = subprocess.run(git + ["show", f"HEAD:{rel}"], capture_output=True, text=True, encoding="utf-8")
    if r.returncode:
        return None, 0
    when = subprocess.run(git + ["log", "-1", "--format=%ct", "--", rel], capture_output=True, text=True).stdout.strip()
    return r.stdout, int(when or 0)


def main(live, gen):
    """
    @brief Print one line per page
    """
    live, gen = Path(live), Path(gen)
    for page in sorted(gen.glob("*.kicad_sch")) + sorted(gen.glob("sheets/*.kicad_sch")):
        rel = page.relative_to(gen).as_posix()
        mine = live / rel
        if not mine.exists():
            print(f"{rel:36} new page")
            continue
        now = mine.read_text(encoding="utf-8")
        same = items(now) == items(page.read_text(encoding="utf-8"))
        saved, when = history(live, rel)
        # Only an autosave newer than the live file can hold edits we would lose
        if saved is None or items(saved) == items(now):
            auto = "no newer edits"
        elif when > mine.stat().st_mtime:
            auto = "NEWER AUTOSAVE DIFFERS, do not overwrite"
        else:
            auto = "no newer edits"
        print(f"{rel:36} {'same' if same else 'changes'}, {auto}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
