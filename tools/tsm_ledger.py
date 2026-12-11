"""Print TSM's accounting ledger (sales, expenses, cancels, expirations) from its SavedVariables.

TSM writes these on logout / reload. Usage: python tools/tsm_ledger.py
"""
import re
import sys as _sys
from pathlib import Path as _P
_sys.path.insert(0, str(_P(__file__).resolve().parents[1] / "mcp"))
from wowguide_mcp import wowpaths  # noqa: E402

SV = next((str(p) for a in wowpaths.accounts() for p in [a / "SavedVariables" / "TradeSkillMaster.lua"] if p.exists()), "")


def main():
    with open(SV, encoding="utf-8", errors="replace") as f:
        s = f.read()
    for key in ("csvSales", "csvIncome", "csvExpense", "csvCancelled", "csvExpired", "csvBuys"):
        pat = re.compile(r'\["r@Normal@internalData@' + key + r'"\] = "((?:[^"\\]|\\.)*)"')
        m = pat.search(s)
        print("==", key)
        print(m.group(1).replace("\\n", "\n") if m else "(none)")
    for m in re.finditer(r'\["s@[^"]*internalData@money"\] = (\d+)', s):
        print("money (copper):", m.group(1))


if __name__ == "__main__":
    main()
