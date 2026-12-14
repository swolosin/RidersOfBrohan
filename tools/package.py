"""Build dist/RidersOfBrohan.zip to give to a friend.

Contents: RidersOfBrohan/ (addon, with an EMPTY plan - no personal data), RidersOfBrohan_Data/ (quest data),
mcp/ (server source), ai/ (AI playbooks), skills/,
tests/wow_stub.lua (the MCP server reads addon settings through it), tools/install.py +
migrate_names.py + screenshot.ps1, launchers for Windows (.cmd), macOS (.command) and Linux (.sh)
with execute bits set, docs/research/ (public guide research only), SETUP.md, README.md, LICENSE.

Only files git tracks go in (no caches, virtualenvs or local notes). Without git (e.g. building from
an unzipped copy) it walks the folders and leaves out caches, backups and per-player files.

    python tools/package.py                 build the zip
    python tools/package.py --verify        build it, unzip into a scratch folder and install from
                                            there into a fake _forever_ folder; every file each
                                            .toc lists must arrive (CI runs this on every OS)
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "dist" / "RidersOfBrohan.zip"
TOP = "RidersOfBrohan"

BLANK_PLAN = '''-- Your plan. Your AI assistant writes this file through the wow-forever-guide MCP server
-- (tool set_plan) after you /rob sync. /reload in game to load a new one.
local _, ns = ...

ns.Plan = {
\tupdated = "",
\tmessage = "No plan yet: type /rob sync, then ask your AI assistant to 'plan my session', then /reload.",
\twaypoints = {},
\ttips = {},
}

ns.SkipQuests = {}

ns.SellPlan = {}
'''
BLANK_COMPANION = ("-- Written by the RidersOfBrohan companion app (outside the game). Read on login / reload.\n"
                   "local _, ns = ...\nns.Companion = { state = \"none\" }\n")

# Never shipped, whatever git or the folder holds: the player's own files, backups, temp files.
PLAYER_FILES = {"RidersOfBrohan/Data/Plan.lua", "RidersOfBrohan/Data/Companion.lua", "RidersOfBrohan/Data/Companion.tmp"}
SKIP_DIRS = {".git", ".venv", "venv", "__pycache__", ".pytest_cache", ".ruff_cache", ".mypy_cache", "node_modules",
             "dist", ".shots", ".tools", ".idea", ".vscode"}
SKIP_SUFFIXES = (".pyc", ".pyo", ".bak", ".tmp", ".swp", ".orig", ".rej")


def skipped(rel: str) -> bool:
    p = PurePosixPath(rel)
    return (rel in PLAYER_FILES or any(part in SKIP_DIRS for part in p.parts) or p.name == ".DS_Store"
            or p.name.endswith(SKIP_SUFFIXES) or ".bak" in p.suffixes)


def _git_files() -> list[str] | None:
    try:
        r = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, check=True)
    except (OSError, subprocess.CalledProcessError):
        return None
    return [f for f in r.stdout.decode("utf-8", "replace").split("\0") if f]


def _walk_files() -> list[str]:
    out = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for f in filenames:
            out.append(Path(dirpath, f).relative_to(ROOT).as_posix())
    return out


def repo_files() -> list[str]:
    """Repo-relative POSIX paths that may ship, from git when it's there."""
    files = _git_files()
    if files is None:
        print("git not available: packing from the folders (caches and backups left out)", file=sys.stderr)
        files = _walk_files()
    return sorted(f for f in files if not skipped(f) and (ROOT / f).is_file())


LAUNCHERS = ["Install.cmd", "Start Companion.cmd", "Guide Tool.cmd", "Install.command", "Start Companion.command",
             "install.sh", "start-companion.sh"]
TREES = ("RidersOfBrohan/", "RidersOfBrohan_Data/", "ai/", "skills/", "mcp/", "docs/research/")
SINGLES = ("tests/wow_stub.lua", "tools/install.py", "tools/guide.py", "tools/migrate_names.py", "tools/screenshot.ps1",
           "SETUP.md", "README.md", "LICENSE")


def add_launcher(z, name: str) -> None:
    """Right line endings per OS, and execute permission for the macOS/Linux scripts."""
    data = (ROOT / name).read_bytes().replace(b"\r\n", b"\n")
    info = zipfile.ZipInfo(f"{TOP}/{name}", date_time=(2026, 1, 1, 0, 0, 0))
    info.compress_type = zipfile.ZIP_DEFLATED
    if name.endswith(".cmd"):
        data = data.replace(b"\n", b"\r\n")
        info.external_attr = 0o644 << 16
    else:
        info.external_attr = 0o755 << 16
        info.create_system = 3  # unix, so unzip tools honour the mode
    z.writestr(info, data)


def build(out: Path = OUT) -> Path:
    files = repo_files()
    missing = [f for f in SINGLES if f not in files]
    if missing:
        raise SystemExit(f"missing from the repo: {', '.join(missing)}")
    want = [f for f in files if (f.startswith(TREES) or f in SINGLES) and f not in LAUNCHERS]
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for f in want:  # uv.lock included: everyone gets the same pinned dependencies
            z.write(ROOT / f, f"{TOP}/{f}")
        z.writestr(f"{TOP}/RidersOfBrohan/Data/Plan.lua", BLANK_PLAN)
        z.writestr(f"{TOP}/RidersOfBrohan/Data/Companion.lua", BLANK_COMPANION)
        for name in LAUNCHERS:
            add_launcher(z, name)
    return out


def toc_files(addon_dir: Path) -> list[str]:
    toc = addon_dir / f"{addon_dir.name}.toc"
    lines = [ln.strip() for ln in toc.read_text(encoding="utf-8").splitlines()]
    return [ln.replace("\\", "/") for ln in lines if ln and not ln.startswith("#")]


def verify(zip_path: Path) -> list[str]:
    """Unzip, install from the unzipped copy into a scratch _forever_ folder (scratch HOME, so the
    real config is never touched) and list what's wrong: every .toc entry must exist."""
    problems = []
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        with zipfile.ZipFile(zip_path) as z:
            blanks = {f"{TOP}/RidersOfBrohan/Data/Plan.lua", f"{TOP}/RidersOfBrohan/Data/Companion.lua"}
            problems += [f"shouldn't ship: {n}" for n in z.namelist() if n not in blanks and skipped(n.split("/", 1)[-1])]
            z.extractall(tmp / "unzipped")
        wow = tmp / "World of Warcraft" / "_forever_"
        wow.mkdir(parents=True)
        home = tmp / "home"
        home.mkdir()
        env = dict(os.environ, HOME=str(home), USERPROFILE=str(home), LOCALAPPDATA=str(home / "AppData" / "Local"),
                   APPDATA=str(home / "AppData" / "Roaming"), XDG_DATA_HOME=str(home / ".local" / "share"))
        env.pop("WOW_FOREVER_DIR", None)
        r = subprocess.run([sys.executable, str(tmp / "unzipped" / TOP / "tools" / "install.py"), "--wow", str(wow), "--no-ai-help"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, timeout=300, check=False)
        if r.returncode != 0:
            return [*problems, f"install from the zip failed ({r.returncode}): {(r.stdout + r.stderr)[-600:]}"]
        addons = wow / "Interface" / "AddOns"
        for name in ("RidersOfBrohan", "RidersOfBrohan_Data"):
            d = addons / name
            if not (d / f"{name}.toc").is_file():
                problems.append(f"{name}.toc not installed")
                continue
            problems += [f"{name}: the .toc lists {f} but it wasn't installed" for f in toc_files(d) if not (d / f).is_file()]
    return problems


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--verify", action="store_true", help="install from the built zip into a scratch folder and check it")
    ap.add_argument("--out", type=Path, default=OUT)
    a = ap.parse_args()
    out = build(a.out)
    with zipfile.ZipFile(out) as z:
        count = len(z.namelist())
    print(f"{out}  ({out.stat().st_size // 1024} KB, {count} files)")
    if a.verify:
        problems = verify(out)
        for p in problems:
            print("FAIL " + p)
        print("Package verified: installs, every .toc file present." if not problems else f"{len(problems)} problem(s)")
        return 1 if problems else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
