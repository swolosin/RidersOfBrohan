"""Build dist/RidersOfBrohan.zip to give to a friend.

Contents: RidersOfBrohan/ (addon, with an EMPTY plan - no personal data), RidersOfBrohan_Data/ (quest data),
RidersOfBrohan_UI/ (interface, with an empty AI proposal), mcp/ (server source), ai/ (AI playbooks),
tests/wow_stub.lua (the MCP server reads addon settings through it), tools/install.py +
migrate_names.py + screenshot.ps1, launchers for Windows (.cmd), macOS (.command) and Linux (.sh)
with execute bits set, docs/research/ (public guide research only), SETUP.md.

    python tools/package.py
"""
import subprocess
import zipfile
from pathlib import Path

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



def add_tree(z, src: Path, arc: str, skip=lambda p: False):
    for p in sorted(src.rglob("*")):
        rel = p.relative_to(src)
        if p.is_dir() or skip(rel) or any(part in {".venv", "__pycache__", ".pytest_cache"} for part in rel.parts):
            continue
        z.write(p, f"{TOP}/{arc}/{rel.as_posix()}")


LAUNCHERS = ["Install.cmd", "Start Companion.cmd", "Install.command", "Start Companion.command",
             "install.sh", "start-companion.sh"]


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


def main():
    OUT.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
        add_tree(z, ROOT / "RidersOfBrohan", "RidersOfBrohan",
                 skip=lambda r: r.as_posix() in {"Data/Plan.lua", "Data/Plan.lua.bak", "Data/Companion.lua"})
        z.writestr(f"{TOP}/RidersOfBrohan/Data/Plan.lua", BLANK_PLAN)
        z.writestr(f"{TOP}/RidersOfBrohan/Data/Companion.lua",
                   "-- Written by the RidersOfBrohan companion app (outside the game). Read on login / reload.\n"
                   "local _, ns = ...\nns.Companion = { state = \"none\" }\n")
        add_tree(z, ROOT / "RidersOfBrohan_Data", "RidersOfBrohan_Data")
        add_tree(z, ROOT / "RidersOfBrohan_UI", "RidersOfBrohan_UI", skip=lambda r: r.as_posix() == "Data/UIPlan.lua")
        z.writestr(f"{TOP}/RidersOfBrohan_UI/Data/UIPlan.lua",
                   "-- Written by the AI through the MCP tool set_ui. Preview in game with /robui setup.\n"
                   "local _, ns = ...\nns.UIPlan = nil\n")
        add_tree(z, ROOT / "ai", "ai")
        z.write(ROOT / "tests" / "wow_stub.lua", f"{TOP}/tests/wow_stub.lua")
        for name in LAUNCHERS:
            add_launcher(z, name)
        add_tree(z, ROOT / "mcp", "mcp")  # uv.lock included: everyone gets the same pinned dependencies
        for t in ("install.py", "migrate_names.py", "screenshot.ps1"):
            z.write(ROOT / "tools" / t, f"{TOP}/tools/{t}")
        tracked = set(subprocess.run(["git", "ls-files", "docs/research"], cwd=ROOT, capture_output=True,
                                     text=True).stdout.split())  # never ship local-only notes
        add_tree(z, ROOT / "docs" / "research", "docs/research", skip=lambda r: f"docs/research/{r.as_posix()}" not in tracked)
        z.write(ROOT / "SETUP.md", f"{TOP}/SETUP.md")
        z.writestr(f"{TOP}/README.txt", "Open SETUP.md for install steps.\n")
    names = zipfile.ZipFile(OUT).namelist()
    print(f"{OUT}  ({OUT.stat().st_size // 1024} KB, {len(names)} files)")


if __name__ == "__main__":
    main()
