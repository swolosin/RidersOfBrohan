"""One-time: carry saved settings from the old addon names to Riders of Brohan.

Copies WTF/.../SavedVariables/ClaudeGuide.lua -> RidersOfBrohan.lua (and ClaudeGuideUI.lua ->
RidersOfBrohan_UI.lua) with the variables renamed. Run with the game closed. Old files are kept;
existing new files are never overwritten.

    python tools/migrate_names.py
"""
import re
import sys
from pathlib import Path

WTF = Path(r"C:\Program Files (x86)\World of Warcraft\_forever_\WTF\Account")
MAP = {
    "ClaudeGuide.lua": ("RidersOfBrohan.lua", {"ClaudeGuideDB": "RidersOfBrohanDB", "ClaudeGuideCharDB": "RidersOfBrohanCharDB"}),
    "ClaudeGuideUI.lua": ("RidersOfBrohan_UI.lua", {"CGUI_DB": "ROBUI_DB", "CGUI_Char": "ROBUI_Char"}),
}


def main() -> int:
    if not WTF.exists():
        print("No WTF folder found.")
        return 1
    done = 0
    for old_name, (new_name, names) in MAP.items():
        for old in WTF.rglob(old_name):
            new = old.with_name(new_name)
            if new.exists():
                print(f"skip (already there): {new}")
                continue
            text = old.read_text(encoding="utf-8")
            for a, b in names.items():
                text = re.sub(rf"^{re.escape(a)}(\s*=)", rf"{b}\1", text, flags=re.M)
            new.write_text(text, encoding="utf-8")
            print(f"copied: {old.relative_to(WTF)} -> {new.name}")
            done += 1
    print(f"{done} file(s) migrated.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
