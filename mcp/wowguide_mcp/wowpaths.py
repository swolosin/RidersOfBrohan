"""Where things live on this computer.

Blizzard ships WoW: Forever for Windows and macOS. Linux isn't official, but people run the Windows
client through Wine (Lutris, Steam/Proton, Bottles, plain Wine), so we look inside those too.

Everything that needs a path asks this module:
  system()     "windows" | "mac" | "linux"
  find_wow()   the game flavor folder (".../World of Warcraft/_forever_") or None
  wow_dir()    find_wow() or this OS's usual location (for messages / first run)
  data_dir()   our own cache/state folder (per-OS convention)
  describe()   a summary for the installer, the AI and bug reports

Order for the game folder: env WOW_FOREVER_DIR > remembered choice (config.json) > auto-detect.
No network, nothing written except config.json via remember().
"""
from __future__ import annotations

import contextlib
import glob
import json
import os
import platform
import string
import sys
from pathlib import Path

APP = "RidersOfBrohan"
FLAVOR = "_forever_"
OUR_ADDONS = ("RidersOfBrohan", "RidersOfBrohan_Data")
WOW_NAME = "World of Warcraft"


def system() -> str:
    if sys.platform == "win32":
        return "windows"
    if sys.platform == "darwin":
        return "mac"
    return "linux"


# ---------------------------------------------------------------- our data folder
def data_dir() -> Path:
    s = system()
    if s == "windows":
        base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
        legacy = base / "WoWForeverGuide"  # pre-rename caches (large downloads): keep using them
        new = base / APP
        return legacy if legacy.exists() and not new.exists() else new
    if s == "mac":
        return Path.home() / "Library" / "Application Support" / APP
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share") / APP


def _config_file() -> Path:
    return data_dir() / "config.json"


def _config() -> dict:
    try:
        return json.loads(_config_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def remember(flavor_dir: Path) -> None:
    """Save the chosen game folder so every tool finds it next time."""
    _save(wow_dir=str(flavor_dir))


def ai_choice() -> dict:
    """The companion's saved AI: {backend, url?, model?, context?}. Never holds keys."""
    v = _config().get("ai")
    return v if isinstance(v, dict) else {}


def remember_ai(choice: dict) -> None:
    _save(ai={k: v for k, v in choice.items() if v is not None})


def _save(**values) -> None:
    cfg = _config()
    cfg.update(values)
    f = _config_file()
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(cfg, indent=1), encoding="utf-8")


# ---------------------------------------------------------------- finding the game
def _windows_registry() -> list[Path]:
    out = []
    try:
        import winreg
    except ImportError:
        return out
    for view in (winreg.KEY_WOW64_64KEY, winreg.KEY_WOW64_32KEY):
        for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
            try:
                with winreg.OpenKey(hive, r"SOFTWARE\Blizzard Entertainment\World of Warcraft", 0,
                                    winreg.KEY_READ | view) as k:
                    p = Path(winreg.QueryValueEx(k, "InstallPath")[0])
            except OSError:
                continue
            # InstallPath may point at the root or at a flavor folder (_retail_, _classic_...)
            out.append(p.parent if p.name.startswith("_") and p.name.endswith("_") else p)
    return out


def _windows_guesses() -> list[Path]:
    drives = [f"{d}:\\" for d in string.ascii_uppercase if os.path.exists(f"{d}:\\")]
    rel = ["Program Files (x86)", "Program Files", "", "Games", "Battle.net", "Blizzard", r"Games\Blizzard"]
    return [Path(d, r, WOW_NAME) for d in drives for r in rel]


def _mac_guesses() -> list[Path]:
    return [Path("/Applications", WOW_NAME), Path.home() / "Applications" / WOW_NAME,
            Path("/Applications/Games", WOW_NAME)]


def _linux_guesses() -> list[Path]:
    """Windows client inside a Wine prefix (Lutris, Proton, Bottles, ~/.wine)."""
    h = str(Path.home())
    drive_c = [
        f"{h}/.wine/drive_c",
        f"{h}/Games/*/drive_c",                                                  # Lutris default
        f"{h}/.local/share/lutris/prefixes/*/drive_c",
        f"{h}/.local/share/Steam/steamapps/compatdata/*/pfx/drive_c",            # Proton
        f"{h}/.steam/steam/steamapps/compatdata/*/pfx/drive_c",
        f"{h}/.var/app/com.valvesoftware.Steam/.local/share/Steam/steamapps/compatdata/*/pfx/drive_c",
        f"{h}/.local/share/bottles/bottles/*/drive_c",
        f"{h}/.var/app/com.usebottles.bottles/data/bottles/bottles/*/drive_c",
    ]
    out = []
    for pat in drive_c:
        for c in glob.glob(pat):
            for rel in ("Program Files (x86)", "Program Files", ""):
                out.append(Path(c, rel, WOW_NAME))
    return out


def candidates() -> list[Path]:
    """Possible 'World of Warcraft' root folders on this OS, most likely first (may not exist)."""
    s = system()
    found = _windows_registry() + _windows_guesses() if s == "windows" else (
        _mac_guesses() if s == "mac" else _linux_guesses())
    seen, out = set(), []
    for p in found:
        key = str(p).lower() if s != "linux" else str(p)
        if key not in seen:
            seen.add(key)
            out.append(p)
    return out


def _as_flavor_dir(p: Path, flavor: str) -> Path:
    """Accept either the root or the flavor folder (any letter case: Wine on Linux is case-sensitive)."""
    return p if p.name.lower() == flavor.lower() else ci_path(p, flavor)


def find_wow(flavor: str = FLAVOR) -> Path | None:
    env = os.environ.get("WOW_FOREVER_DIR")
    if env:
        return _as_flavor_dir(Path(env), flavor)
    remembered = _config().get("wow_dir")
    # an older installer could remember a root or _retail_ folder: only trust a real flavor folder
    if remembered and Path(remembered).name.lower() == flavor and Path(remembered).is_dir():
        return Path(remembered)
    for root in candidates():
        d = ci_path(root, flavor)  # a "_Forever_" made by hand in a Wine prefix still counts
        if d.is_dir():
            return d
    return None


def how_found() -> str:
    if os.environ.get("WOW_FOREVER_DIR"):
        return "WOW_FOREVER_DIR"
    r = _config().get("wow_dir")
    if r and Path(r).name.lower() == FLAVOR and Path(r).is_dir():
        return "remembered"
    return "detected" if find_wow() else "not found"


def default_root() -> Path:
    s = system()
    if s == "windows":
        return Path(r"C:\Program Files (x86)", WOW_NAME)
    if s == "mac":
        return Path("/Applications", WOW_NAME)
    return Path.home() / ".wine" / "drive_c" / "Program Files (x86)" / WOW_NAME


def wow_dir(flavor: str = FLAVOR) -> Path:
    return find_wow(flavor) or default_root() / flavor


def flavors(root: Path) -> list[str]:
    try:
        return sorted(p.name for p in root.iterdir() if p.is_dir() and p.name.startswith("_") and p.name.endswith("_"))
    except OSError:
        return []


def ci_path(base: Path, *parts: str) -> Path:
    """base/parts, reusing a folder that already exists with other letter case.

    Windows and macOS don't care about case, but Linux (WoW in Wine) does: a player who made
    "interface/addons" by hand would otherwise get a second "Interface/AddOns" that the game
    may never read. Parts that don't exist yet keep the spelling given here.
    """
    p = Path(base)
    for part in parts:
        exact = p / part
        if p.is_dir():
            # the name as it is on disk: on Windows and macOS `exact.exists()` is true for any case, so
            # look at the folder's real entries (an exact match wins over one that differs in case)
            with contextlib.suppress(OSError):
                names = [c.name for c in p.iterdir()]
                if part not in names:
                    exact = next((p / n for n in names if n.lower() == part.lower()), exact)
        p = exact
    return p


def addons_dir(flavor_dir: Path) -> Path:
    """<flavor>/Interface/AddOns, matching an existing folder's case (see ci_path)."""
    return ci_path(flavor_dir, "Interface", "AddOns")


def accounts(flavor_dir: Path | None = None) -> list[Path]:
    """WTF/Account/<NAME> folders (skips SavedVariables at that level)."""
    base = ci_path(flavor_dir or wow_dir(), "WTF", "Account")
    try:
        return sorted(p for p in base.iterdir() if p.is_dir() and p.name != "SavedVariables")
    except OSError:
        return []


def describe() -> dict:
    d = find_wow()
    addons = addons_dir(d) if d else None
    return {
        "os": system(),
        "os_version": platform.platform(terse=True),
        "cpu": platform.machine(),
        "python": platform.python_version(),
        "wow_dir": str(d) if d else None,
        "found_by": how_found(),
        "other_flavors": [f for f in flavors(d.parent) if f != FLAVOR] if d else [],
        "addons_dir": str(addons) if addons else None,
        "our_addons": {a: (addons / a).exists() for a in OUR_ADDONS} if addons else {},
        "data_dir": str(data_dir()),
        "note": None if d else f"WoW Forever not found. Usual place on {system()}: {default_root() / FLAVOR}",
    }


if __name__ == "__main__":
    print(json.dumps(describe(), indent=1))
