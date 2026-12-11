"""Carry saved settings from the old addon names (ClaudeGuide / ClaudeGuideUI) to Riders of Brohan.

Copies WTF/.../SavedVariables/ClaudeGuide.lua -> RidersOfBrohan.lua (and ClaudeGuideUI.lua ->
RidersOfBrohan_UI.lua) with the variables renamed. Run with the game closed. Old files are kept;
existing new files are never overwritten. tools/install.py runs this for you.

    python tools/migrate_names.py [--wow <_forever_ folder>]
"""
from __future__ import annotations

import argparse
import importlib.util
import re
import sys
from pathlib import Path

MAP = {
    "ClaudeGuide.lua": ("RidersOfBrohan.lua", {"ClaudeGuideDB": "RidersOfBrohanDB", "ClaudeGuideCharDB": "RidersOfBrohanCharDB"}),
    "ClaudeGuideUI.lua": ("RidersOfBrohan_UI.lua", {"CGUI_DB": "ROBUI_DB", "CGUI_Char": "ROBUI_Char"}),
}


def _wowpaths():
    p = Path(__file__).resolve().parents[1] / "mcp" / "wowguide_mcp" / "wowpaths.py"
    spec = importlib.util.spec_from_file_location("wowpaths", p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def migrate(wow: Path, log=print) -> int:
    wtf = wow / "WTF" / "Account"
    if not wtf.exists():
        return 0
    done = 0
    for old_name, (new_name, names) in MAP.items():
        for old in wtf.rglob(old_name):
            new = old.with_name(new_name)
            if new.exists():
                continue
            text = old.read_text(encoding="utf-8")
            for a, b in names.items():
                text = re.sub(rf"^{re.escape(a)}(\s*=)", rf"{b}\1", text, flags=re.M)
            new.write_text(text, encoding="utf-8")
            log(f"  carried over saved settings: {old.relative_to(wtf)} -> {new.name}")
            done += 1
    return done


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--wow", help="the game's _forever_ folder (auto-detected if omitted)")
    a = ap.parse_args()
    wow = Path(a.wow) if a.wow else _wowpaths().find_wow()
    if not wow:
        print("WoW Forever not found; pass --wow <folder>.")
        return 1
    print(f"{migrate(wow)} file(s) migrated.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
