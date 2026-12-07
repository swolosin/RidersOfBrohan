"""Print TSM's accounting ledger (sales, expenses, cancels, expirations) from its SavedVariables.

TSM writes these on logout / reload. Usage: python tools/tsm_ledger.py
"""
import re

SV = r"C:\Program Files (x86)\World of Warcraft\_forever_\WTF\Account\<ACCOUNT>\SavedVariables\TradeSkillMaster.lua"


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
