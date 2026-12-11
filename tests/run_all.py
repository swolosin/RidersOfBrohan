"""Every check in one go. Run after any change, before committing:

    uv run --directory mcp python ../tests/run_all.py

luacheck (if installed at C:\\Dev\\tools\\luacheck), the lint, and all four suites. Exit 1 if any fail.
"""
import os
import shutil
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LUACHECK = shutil.which("luacheck") or r"C:\Dev\tools\luacheck\luacheck.exe"

steps = []
if os.path.exists(LUACHECK):
    steps.append(("luacheck", [LUACHECK, "RidersOfBrohan", "RidersOfBrohan_UI", "RidersOfBrohan_Data/API.lua", "--codes", "-q"]))
for name in ("lint", "run_tests", "run_ui_tests", "run_db_tests", "run_mcp_tests"):
    steps.append((name, [sys.executable, os.path.join(ROOT, "tests", name + ".py")]))

failed = []
for name, cmd in steps:
    t = time.time()
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    ok = r.returncode == 0
    print(f"{'ok  ' if ok else 'FAIL'} {name:14s} {time.time() - t:5.1f}s")
    if not ok:
        failed.append(name)
        out = (r.stdout + r.stderr).splitlines()
        for line in [l for l in out if "FAIL" in l or "LINT" in l or "rror" in l or "(W" in l][:15] or out[-15:]:
            print("     " + line)
print()
print("All checks passed." if not failed else f"Failed: {', '.join(failed)}")
sys.exit(1 if failed else 0)
