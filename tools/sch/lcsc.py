## @file   lcsc.py
#
#  @brief  Look up parts and stock by LCSC number or search text, and check a whole design's LCSC fields
#
#  @date   2026-12-21
#  @author Aryan Kashem
#
#  @details Usage
#           python lcsc.py search "BAV99" [--limit 8]   part options with stock and price
#           python lcsc.py check design.net             every LCSC field in the design
#           Data comes from jlcsearch (tscircuit), a free mirror of the JLCPCB parts catalog. It covers most
#           LCSC parts but not all, and stock is JLC's, so confirm on the LCSC product page before ordering.
#           Never script LCSC's own website, their terms forbid bulk data capture.

import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

API = "https://jlcsearch.tscircuit.com/components/list.json"  # Free JSON search
LOW_STOCK = 1000  # Flag parts with less stock than this


def query(text, limit=8):
    """
    @brief  Search the catalog
    @param  text  Part name, value or C number
    @return List of component dicts (lcsc, mfr, package, stock, price, description)
    """
    url = f"{API}?{urllib.parse.urlencode({'search': text, 'limit': limit})}"
    req = urllib.request.Request(url, headers={"User-Agent": "kicad-kit"})
    # The mirror sometimes answers 500, try twice before treating the part as not found
    for attempt in range(2):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read())["components"]
        except urllib.error.HTTPError:
            time.sleep(2)
    return []


def unit_price(c):
    """
    @brief  Price for the first quantity break, in USD
    """
    first = (c.get("price") or "").split(",")[0]
    return first.split(":")[-1] if first else "?"


def show(c):
    """
    @brief  One line per component
    """
    return f"C{c['lcsc']:<9} {c['mfr'][:24]:24} {c['package'][:12]:12} stock {c['stock'] if c['stock'] is not None else '?':>9}  ${unit_price(c):8} {c['description'][:70]}"


def by_number(cnum):
    """
    @brief  Exact match for a C number, or None
    """
    n = int(cnum.lstrip("Cc"))
    return next((c for c in query(f"C{n}", 5) if c["lcsc"] == n), None)


def check_design(path):
    """
    @brief  Check stock for every LCSC field in a netlist, print problems
    @return Number of problems
    """
    from netlist import load
    parts, _ = load(path)
    by_c = {}
    for p in parts.values():
        c = p.fields.get("LCSC", "")
        if p.ref.startswith("#") or p.footprint.startswith("TestPoint:"):
            continue
        by_c.setdefault(c if re.fullmatch(r"C\d+", c) else f"none {p.value}", []).append(p)
    bad = 0
    for cnum, ps in sorted(by_c.items()):
        refs = " ".join(p.ref for p in ps[:6]) + (" ..." if len(ps) > 6 else "")
        if not re.fullmatch(r"C\d+", cnum):
            print(f"no LCSC      {ps[0].value:24} {refs}")
            bad += 1
            continue
        c = by_number(cnum)
        time.sleep(0.2)
        if c is None:
            print(f"not found    {cnum:10} {ps[0].value:24} {refs}  confirm on lcsc.com")
            bad += 1
        elif c["stock"] is None:
            print(f"stock ?      {show(c)}  used {len(ps)}x, mirror has no stock figure, check lcsc.com")
        elif c["stock"] < max(LOW_STOCK, 10 * len(ps)):
            print(f"low stock    {show(c)}  used {len(ps)}x")
            bad += 1
        else:
            print(f"ok           {show(c)}  used {len(ps)}x")
    return bad


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("search")
    s.add_argument("text")
    s.add_argument("--limit", type=int, default=8)
    k = sub.add_parser("check")
    k.add_argument("netlist")
    a = ap.parse_args()
    if a.cmd == "search":
        rows = query(a.text, a.limit)
        print("\n".join(show(c) for c in rows) or "nothing found, search LCSC by hand and mark the part unverified")
    else:
        sys.exit(1 if check_design(a.netlist) else 0)
