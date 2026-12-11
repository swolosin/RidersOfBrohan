"""Build dist/WoWForeverGuide.zip to give to a friend.

Contents: ClaudeGuide/ (addon, with an EMPTY plan - no personal data), ClaudeGuideDB/ (quest data),
ClaudeGuideUI/ (interface, with an empty AI proposal), mcp/ (server source), ai/ (AI playbooks),
tests/wow_stub.lua (the MCP server reads addon settings through it), tools/screenshot.ps1,
docs/research/ (public guide research only), SETUP.md.

    python tools/package.py
"""
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "dist" / "WoWForeverGuide.zip"
TOP = "WoWForeverGuide"

BLANK_PLAN = '''-- Your plan. Your AI assistant writes this file through the wow-forever-guide MCP server
-- (tool set_plan) after you /cg sync. /reload in game to load a new one.
local _, ns = ...

ns.ClaudeNotes = {
\tupdated = "",
\tmessage = "No plan yet: type /cg sync, then ask your AI assistant to 'plan my session', then /reload.",
\twaypoints = {},
\ttips = {},
}

ns.SkipQuests = {}

ns.SellPlan = {}
'''

SKIP_DOCS = {"2026-12-09_installed_addons_study.md"}  # about the author's own install


def add_tree(z, src: Path, arc: str, skip=lambda p: False):
    for p in sorted(src.rglob("*")):
        rel = p.relative_to(src)
        if p.is_dir() or skip(rel) or any(part in {".venv", "__pycache__", ".pytest_cache"} for part in rel.parts):
            continue
        z.write(p, f"{TOP}/{arc}/{rel.as_posix()}")


def main():
    OUT.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
        add_tree(z, ROOT / "ClaudeGuide", "ClaudeGuide",
                 skip=lambda r: r.as_posix() in {"Data/ClaudeNotes.lua", "Data/ClaudeNotes.lua.bak", "Data/Companion.lua"})
        z.writestr(f"{TOP}/ClaudeGuide/Data/ClaudeNotes.lua", BLANK_PLAN)
        z.writestr(f"{TOP}/ClaudeGuide/Data/Companion.lua",
                   "-- Written by the ClaudeGuide companion app (outside the game). Read on login / reload.\n"
                   "local _, ns = ...\nns.Companion = { state = \"none\" }\n")
        add_tree(z, ROOT / "ClaudeGuideDB", "ClaudeGuideDB")
        add_tree(z, ROOT / "ClaudeGuideUI", "ClaudeGuideUI", skip=lambda r: r.as_posix() == "Data/UIPlan.lua")
        z.writestr(f"{TOP}/ClaudeGuideUI/Data/UIPlan.lua",
                   "-- Written by the AI through the MCP tool set_ui. Preview in game with /cgui setup.\n"
                   "local _, ns = ...\nns.UIPlan = nil\n")
        add_tree(z, ROOT / "ai", "ai")
        z.write(ROOT / "tests" / "wow_stub.lua", f"{TOP}/tests/wow_stub.lua")
        z.write(ROOT / "Start Companion.cmd", f"{TOP}/Start Companion.cmd")
        add_tree(z, ROOT / "mcp", "mcp", skip=lambda r: r.name == "uv.lock")
        z.write(ROOT / "tools" / "screenshot.ps1", f"{TOP}/tools/screenshot.ps1")
        add_tree(z, ROOT / "docs" / "research", "docs/research", skip=lambda r: r.name in SKIP_DOCS)
        z.write(ROOT / "SETUP.md", f"{TOP}/SETUP.md")
        z.writestr(f"{TOP}/README.txt", "Open SETUP.md for install steps.\n")
    names = zipfile.ZipFile(OUT).namelist()
    print(f"{OUT}  ({OUT.stat().st_size // 1024} KB, {len(names)} files)")


if __name__ == "__main__":
    main()
