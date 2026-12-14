"""Every check in one go. Run after any change, before committing:

    uv run --directory mcp python ../tests/run_all.py

luacheck (when it's on PATH, or at C:\\Dev\\tools\\luacheck), ruff (when it's on PATH), the Forever API
check, the lint, all four suites, the end-to-end session (run_e2e) and the data spot-check. Exit 1 if any fail.
CI runs this same file on Windows, macOS and Linux (.github/workflows/ci.yml).
"""
import os
import shutil
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LUACHECK = shutil.which("luacheck") or r"C:\Dev\tools\luacheck\luacheck.exe"
RUFF = shutil.which("ruff")

steps = []
if os.path.exists(LUACHECK):
    steps.append(("luacheck", [LUACHECK, "RidersOfBrohan", "RidersOfBrohan_Data/API.lua", "RidersOfBrohan_Data/Fixes.lua", "--codes", "-q"]))
if RUFF:  # Python lint (rules in ruff.toml); optional like luacheck, CI installs it
    steps.append(("ruff", [RUFF, "check", ".", "--quiet"]))
for name in ("check_api", "lint", "run_tests", "run_db_tests", "run_mcp_tests", "run_e2e"):
    steps.append((name, [sys.executable, os.path.join(ROOT, "tests", name + ".py")]))
steps.append(("spot_check", [sys.executable, os.path.join(ROOT, "tools", "spot_check.py"), "--strict"]))

# children print non-ASCII (quest names, arrows); a Windows console's code page would choke on it
ENV = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
failed = []
for name, cmd in steps:
    t = time.time()
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", env=ENV, check=False)
    ok = r.returncode == 0
    print(f"{'ok  ' if ok else 'FAIL'} {name:14s} {time.time() - t:5.1f}s")
    if not ok:
        failed.append(name)
        out = (r.stdout + r.stderr).splitlines()
        for line in [ln for ln in out if "FAIL" in ln or "LINT" in ln or "API " in ln or "rror" in ln or "(W" in ln][:15] or out[-15:]:
            print("     " + line)
print()
print("All checks passed." if not failed else f"Failed: {', '.join(failed)}")
sys.exit(1 if failed else 0)
