"""Read TradeSkillMaster desktop-app price data (TradeSkillMaster_AppHelper/AppData.lua).

The TSM desktop app downloads hourly AuctionDB data into that file. Values are
base-32 encoded (0-9A-V). Prices are copper.

Usage:
  python tools/tsm_prices.py 2589 2592          # item ids
  python tools/tsm_prices.py --bags             # price everything in the last /rob sync snapshot
  python tools/tsm_prices.py --json ...         # machine-readable
"""
import argparse
import json
import os
import re
import subprocess
import sys
import sys as _sys
from pathlib import Path as _P

_sys.path.insert(0, str(_P(__file__).resolve().parents[1] / "mcp"))
from wowguide_mcp import wowpaths

APPDATA = str(wowpaths.wow_dir() / "Interface" / "AddOns" / "TradeSkillMaster_AppHelper" / "AppData.lua")
HERE = os.path.dirname(os.path.abspath(__file__))


def b32(v):
    return int(v, 32) if v not in ("", None) else None


def load(path=APPDATA):
    with open(path, encoding="utf-8") as f:
        s = f.read()
    items, meta = {}, {}
    for m in re.finditer(r'LoadData\("([^"]+)","([^"]+)",\[\[(.*?)\]\]\)', s, re.S):
        tag, scope, body = m.groups()
        fm = re.search(r"fields=\{([^}]*)\}", body)
        if not fm:
            continue
        fields = [x.strip().strip('"') for x in fm.group(1).split(",")]
        dt = re.search(r"downloadTime=(\d+)", body)
        meta[tag] = {"scope": scope, "downloadTime": int(dt.group(1)) if dt else None}
        d = body.find("data={")
        for row in re.findall(r"\{([^{}]*)\}", body[d + 6:]):
            parts = row.split(",")
            if len(parts) != len(fields):
                continue
            key = parts[0].strip('"')
            rec = items.setdefault(key, {})
            for name, val in zip(fields[1:], parts[1:], strict=False):
                rec[name] = b32(val)
    return items, meta


def money(c):
    if c is None:
        return "-"
    g, s, cc = c // 10000, (c // 100) % 100, c % 100
    return f"{g}g{s:02d}s" if g else (f"{s}s{cc:02d}c" if s else f"{cc}c")


def bag_items():
    out = subprocess.run([sys.executable, os.path.join(HERE, "read_state.py")], capture_output=True, text=True, encoding="utf-8",
                         env=dict(os.environ, PYTHONUTF8="1"), check=True)
    snap = json.loads(out.stdout)["snapshot"]
    return snap.get("bags") or []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ids", nargs="*")
    ap.add_argument("--bags", action="store_true")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    items, meta = load()
    rows = []
    if a.bags:
        for b in bag_items():
            rows.append((str(b["id"]), b.get("name"), b.get("count"), b.get("vendor"), b.get("bound")))
    else:
        rows = [(i, None, None, None, None) for i in a.ids]
    result = []
    for iid, name, count, vendor, bound in rows:
        p = items.get(iid, {})
        result.append({"id": iid, "name": name, "count": count, "vendor": vendor, "bound": bound, **p})
    if a.json:
        print(json.dumps({"meta": meta, "items": result}, indent=1))
        return
    print(f"{'item':34} {'n':>3} {'vendor':>8} {'minBuy':>9} {'mkt(realm)':>10} {'#auc':>5} {'regMkt':>9} {'regSale':>9} {'sold/d':>7} {'sale%':>5}")
    for r in result:
        print(f"{(r['name'] or r['id'])[:34]:34} {r['count'] or '':>3} {money(r['vendor']):>8} {money(r.get('minBuyout')):>9} "
              f"{money(r.get('marketValue')):>10} {r.get('numAuctions') if r.get('numAuctions') is not None else '-':>5} "
              f"{money(r.get('regionMarketValue')):>9} {money(r.get('regionSale')):>9} "
              f"{r.get('regionSoldPerDay') if r.get('regionSoldPerDay') is not None else '-':>7} "
              f"{r.get('regionSalePercent') if r.get('regionSalePercent') is not None else '-':>5}{'  BOUND' if r['bound'] else ''}")


if __name__ == "__main__":
    main()
