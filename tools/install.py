"""Install or update Riders of Brohan on this computer (Windows, macOS, or Linux running WoW in Wine).

Finds WoW: Forever, copies the addons into Interface/AddOns, keeps the player's current AI plan
when updating, carries settings over from the old addon names, remembers the folder for the AI
tools, and prints the exact settings to connect an AI app on this machine.

    python tools/install.py               install / update (asks for the folder if WoW isn't found)
    python tools/install.py --check       only report what it sees, change nothing
    python tools/install.py --wow PATH    use this WoW folder (the root or its _forever_ folder)
    python tools/install.py --link        developer mode: link to this folder instead of copying
    python tools/install.py --ai          list the AI apps on this computer and whether they're connected
    python tools/install.py --connect all add the guide to every AI app found (or name them: claude-desktop codex ...)
    python tools/install.py --disconnect all   take it out again
    python tools/install.py --skill-zip   make wow-forever-guide-skill.zip to upload to Claude Desktop / claude.ai

The launchers (Install.cmd, ./Install.command, ./install.sh) take the same options and find a
Python 3.11+ for you. Standard library only. Close the game first (WoW only reads addons at startup).
"""
from __future__ import annotations

import argparse
import contextlib
import importlib.util
import os
import shutil
import stat
import subprocess
import sys
from pathlib import Path

if sys.version_info < (3, 11):  # noqa: UP036 - run with an old python directly: say so, not a confusing error later
    raise SystemExit(f"Riders of Brohan needs Python 3.11 or newer (this is {sys.version.split()[0]}). "
                     "Use the Install launcher (it can use uv), or install Python 3.11+ from python.org.")

ROOT = Path(__file__).resolve().parents[1]
# Files the AI writes inside the addon folders; an update must not wipe the player's plan.
PRESERVE = {"RidersOfBrohan": ["Data/Plan.lua", "Data/Companion.lua"]}
OLD_NAMES = ("ClaudeGuide", "ClaudeGuideDB", "ClaudeGuideUI")


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


PKG = ROOT / "mcp" / "wowguide_mcp"
wp = _load("wowpaths", PKG / "wowpaths.py")
clients = _load("clients", PKG / "clients.py")


def say(msg: str = "") -> None:
    print(msg, flush=True)


def is_link(p: Path) -> bool:
    """A symlink, or a Windows junction (os.path.isjunction only exists from Python 3.12, and on 3.11
    is_symlink() is False for a junction, so read the reparse tag ourselves)."""
    if p.is_symlink():
        return True
    try:
        st = os.lstat(p)
    except OSError:
        return False
    return bool(getattr(st, "st_file_attributes", 0) & 0x400) and getattr(st, "st_reparse_tag", 0) == 0xA0000003


def _long(p: Path) -> str:
    """On Windows, the long-path (backslash-backslash-?) form of a path, so copies and deletes deep
    inside the addon work past the 260-character limit (WoW on a long path, e.g. a nested Games folder). Elsewhere unchanged."""
    s = os.path.abspath(str(p))
    if wp.system() != "windows" or s.startswith("\\\\?\\"):
        return s
    s = s.replace("/", "\\")
    return "\\\\?\\UNC\\" + s[2:] if s.startswith("\\\\") else "\\\\?\\" + s


def _force(func, path, _exc) -> None:
    """rmtree retry for read-only entries (Windows read-only attribute, or a read-only folder)."""
    for q in (os.path.dirname(path), path):
        with contextlib.suppress(OSError):
            os.chmod(q, os.stat(q).st_mode | stat.S_IWRITE | (stat.S_IXUSR | stat.S_IRUSR if os.path.isdir(q) else 0))
    func(path)


def _rmtree(p: Path) -> None:
    kw = {"onexc": _force} if sys.version_info >= (3, 12) else {"onerror": _force}
    shutil.rmtree(_long(p), **kw)


def ours(p: Path) -> bool:
    """Only ever replace a folder that is one of our addons."""
    return (p / f"{p.name}.toc").exists() and "Riders of Brohan" in (p / f"{p.name}.toc").read_text(encoding="utf-8", errors="ignore")


def make_link(target: Path, src: Path) -> None:
    if wp.system() == "windows":  # junctions need no admin rights, unlike symlinks
        subprocess.run(["cmd", "/c", "mklink", "/J", str(target), str(src)], check=True, capture_output=True)
    else:
        os.symlink(src, target, target_is_directory=True)


def backup_player_files(dst: Path, name: str) -> dict[str, bytes]:
    """The player's plan and companion state from an installed copy, also written to
    <data_dir>/backup/<addon>/ first, so a crash halfway through an update can't lose them."""
    kept: dict[str, bytes] = {}
    for rel in PRESERVE.get(name, []):
        f = dst / rel
        if f.is_file():
            kept[rel] = f.read_bytes()
            b = wp.data_dir() / "backup" / name / rel
            b.parent.mkdir(parents=True, exist_ok=True)
            b.write_bytes(kept[rel])
    return kept


def _clear(p: Path) -> None:
    if is_link(p):  # never recurse into a link's target
        os.unlink(p) if p.is_symlink() else os.rmdir(p)
    elif p.is_file():
        p.unlink()
    elif p.exists():
        _rmtree(p)


def install_addon(name: str, addons: Path, link: bool) -> None:
    src, dst = ROOT / name, addons / name
    if not src.is_dir():
        raise SystemExit(f"Missing {src} - run this from the unzipped Riders of Brohan folder.")
    kept: dict[str, bytes] = {}
    if is_link(dst):
        if link and Path(os.path.realpath(dst)) == src.resolve():
            say(f"  {name}: already linked")
            return
        os.unlink(dst) if dst.is_symlink() else os.rmdir(dst)
    elif dst.exists():
        if not ours(dst):
            raise SystemExit(f"{dst} exists but isn't ours - not touching it. Move it away and run again.")
        kept = backup_player_files(dst, name)
    if link:
        _clear(dst)
        ensure_player_files(src, name)
        make_link(dst, src)
        say(f"  {name}: linked -> {src}")
        return
    # Copy the new version next to the old one, then swap with renames: the installed addon is never
    # half-deleted, and the old copy comes back if the swap fails (e.g. the game still has it open).
    # The dot names don't match their .toc, so WoW ignores a leftover.
    stage, old = addons / f".{name}.new", addons / f".{name}.old"
    _clear(stage)
    _clear(old)
    try:
        shutil.copytree(_long(src), _long(stage),
                        ignore=shutil.ignore_patterns("__pycache__", "*.bak", "*.pyc", ".DS_Store", "*.tmp"))
        for rel, data in kept.items():
            (stage / rel).parent.mkdir(parents=True, exist_ok=True)
            (stage / rel).write_bytes(data)
        ensure_player_files(stage, name)
    except OSError as e:
        with contextlib.suppress(OSError):
            _clear(stage)
        raise SystemExit(no_write(addons, e)) from e
    try:
        if dst.exists():
            os.replace(dst, old)
        os.replace(stage, dst)
    except OSError as e:
        if old.exists() and not dst.exists():
            os.replace(old, dst)
        _clear(stage)
        raise SystemExit(f"Couldn't replace {dst} ({e}). Your installed copy is unchanged; close WoW and run this again.") from e
    _clear(old)
    say(f"  {name}: installed" + (" (kept your current plan)" if kept else ""))


def no_write(addons: Path, e: OSError) -> str:
    return (f"Can't write to {addons} ({e.strerror or e}). Your installed copy is unchanged. Make that folder "
            "writable for your user (WoW under Program Files: right-click > Properties > Security, or run the "
            "Battle.net 'Repair'), close WoW, and run this again.")


def ensure_player_files(folder: Path, name: str) -> None:
    """The per-player files (AI plan, companion state) aren't in git: create blank ones
    so the TOC finds every file. Data/Defaults.lua holds the actual empty values."""
    for rel in PRESERVE.get(name, []):
        f = folder / rel
        if not f.exists():
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text("-- Per-player file, written by your AI / the companion. Empty until then.\nlocal _, ns = ...\n",
                         encoding="utf-8")


NOT_FOREVER = ("{wow} isn't WoW Forever's folder. Launch WoW Forever once so the _forever_ folder exists, "
               "then point --wow at it (or at the World of Warcraft folder that holds it).")


def as_forever(p: Path) -> Path | None:
    """The _forever_ folder for a path the player gave: the folder itself, or the World of Warcraft
    root holding it. Anything else (a root without _forever_, _retail_, _classic_...) is None, so we
    never install into another game version's AddOns or remember that folder."""
    if p.name.lower() == wp.FLAVOR:
        return p
    inner = wp.ci_path(p, wp.FLAVOR)
    return inner if inner.is_dir() else None


def ask_for_wow() -> Path | None:
    if not sys.stdin or not sys.stdin.isatty():
        return None
    say(f"Couldn't find WoW Forever. Usual place on this computer: {wp.default_root()}")
    raw = input("Paste your 'World of Warcraft' folder (or Enter to cancel): ").strip().strip('"').strip("'")
    return Path(raw).expanduser() if raw else None


def ai_status() -> None:
    say("\nAI apps on this computer (sign in with your normal subscription; no API key needed):")
    for row in clients.overview():
        skill = f"  skill {row['skill']}" if "skill" in row else ""
        say(f"  {row['app']:<40} {row['status']:<22} ({row['id']}){skill}")
    say(f"Connect them all:  {clients.installer('--connect all')}")


def pick(names: list[str]) -> list:
    if not names or names == ["all"]:
        return [c for c in clients.CLIENTS if c.installed()]
    bad = [n for n in names if n not in clients.BY_ID]
    if bad:
        raise SystemExit(f"Unknown app(s): {', '.join(bad)}. Choose from: {', '.join(clients.BY_ID)}")
    return [clients.BY_ID[n] for n in names]


def connect(names: list[str], undo: bool = False) -> int:
    found = pick(names)
    if not found:
        say("No supported AI app found. Install one (Claude Desktop, ChatGPT desktop / Codex, Gemini CLI, Grok Build,")
        say("Cursor, GitHub Copilot or LM Studio) and run this again, or see SETUP.md for the settings to paste.")
        return 1
    if not undo and not shutil.which("uv"):
        say(uv_hint())
    for c in found:
        say("  " + (clients.disconnect(c) if undo else clients.connect(c)))
    if not undo:
        say("Restart any AI app that was open so it picks up the change.")
    return 0


def uv_hint() -> str:
    cmd = ('powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"'
           if wp.system() == "windows" else "curl -LsSf https://astral.sh/uv/install.sh | sh")
    return f"  uv isn't installed yet (it runs the AI tools). Install it once:\n    {cmd}\n  then run this again."


def ai_settings() -> None:
    """After an install: offer to connect the AI apps found; print paste-in settings for the rest."""
    found = [c for c in clients.CLIENTS if c.installed()]
    say("\nConnect an AI so it can read your character and write the in-game plan.")
    if not shutil.which("uv"):
        say(uv_hint())
    states = {c.id: clients.status(c) for c in found}
    todo = [c for c in found if states[c.id] != "connected"]   # not connected, or connected to an old folder / bare uv
    if todo and sys.stdin and sys.stdin.isatty():
        say("  Found: " + ", ".join(c.name + (" (out of date)" if states[c.id] == "out of date" else "") for c in todo))
        if input("  Add or update Riders of Brohan in these apps? [Y/n] ").strip().lower() in ("", "y", "yes"):
            for c in todo:
                say("  " + clients.connect(c))
            todo = []
    for c in todo:
        say(f"  {c.name}: {clients.manual_steps(c)}")
    if not found:
        say(f"  No AI app found. Settings for each app are in SETUP.md; run '{clients.installer('--ai')}' later.")
    launcher = {"windows": "Start Companion.cmd", "mac": "Start Companion.command", "linux": "start-companion.sh"}[wp.system()]
    say(f"  Or run '{launcher}' while you play: it uses whichever AI app you're signed in to.")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--wow", help="WoW folder (root or _forever_)")
    ap.add_argument("--check", action="store_true", help="report only")
    ap.add_argument("--link", action="store_true", help="developer mode: link instead of copy")
    ap.add_argument("--no-ai-help", action="store_true")
    ap.add_argument("--ai", action="store_true", help="list AI apps and whether the guide is connected")
    ap.add_argument("--connect", nargs="*", metavar="APP", help="connect the guide to AI apps ('all' or ids)")
    ap.add_argument("--disconnect", nargs="*", metavar="APP", help="remove the guide from AI apps")
    ap.add_argument("--skill-zip", action="store_true", help="make the skill zip for the Claude apps' skill upload")
    a = ap.parse_args()
    if a.skill_zip:
        out = clients.skill_zip(ROOT / "wow-forever-guide-skill.zip")
        say(f"Made {out}. Upload it in Claude Desktop or claude.ai: Settings > Capabilities > Skills.")
        return 0
    if a.ai:
        ai_status()
        return 0
    if a.connect is not None:
        return connect(a.connect)
    if a.disconnect is not None:
        return connect(a.disconnect, undo=True)

    info = wp.describe()
    say(f"Riders of Brohan installer - {info['os']} ({info['os_version']}, {info['cpu']})")
    if info["os"] == "linux":
        say("  Linux isn't an official WoW platform; looking inside Wine/Lutris/Proton/Bottles prefixes.")

    given = Path(a.wow).expanduser() if a.wow else None
    if not given and not wp.find_wow() and not a.check:
        given = ask_for_wow()
    wow = as_forever(given) if given else wp.find_wow()
    if given and not wow:
        say(NOT_FOREVER.format(wow=given))
        return 1
    if not wow or not wow.is_dir():
        say(f"WoW Forever not found{f' at {wow}' if wow else ''}. Run again with --wow \"<your World of Warcraft folder>\".")
        return 1
    addons = wp.addons_dir(wow)  # reuses a lowercase interface/addons on Linux (Wine) instead of making a second one
    say(f"  WoW Forever: {wow}")
    others = [f for f in wp.flavors(wow.parent) if f != wp.FLAVOR]
    if others:
        say(f"  (also found {', '.join(others)} - this addon is for Forever only)")
    if a.check:
        say(f"  Data folder (settings, caches, plan backups): {wp.data_dir()}")
        for n in wp.OUR_ADDONS:
            p = addons / n
            say(f"  {n}: {'linked' if is_link(p) else 'installed' if p.exists() else 'missing'}")
        old = [n for n in OLD_NAMES if (addons / n).exists()]
        if old:
            say(f"  old-name folders still present: {', '.join(old)} (safe to delete)")
        return 0

    try:
        addons.mkdir(parents=True, exist_ok=True)
    except OSError as e:  # read-only drive / folder, or a dangling AddOns link
        say(no_write(addons, e))
        return 1
    try:
        for n in wp.OUR_ADDONS:
            install_addon(n, addons, a.link)
    except OSError as e:
        say(no_write(addons, e))
        return 1
    migrate = _load("migrate_names", ROOT / "tools" / "migrate_names.py")
    migrate.migrate(wow, log=say)
    old = [n for n in OLD_NAMES if (addons / n).exists()]
    if old:
        say(f"  Note: old-name folders {', '.join(old)} are still in AddOns - delete them so the addon doesn't load twice.")
    wp.remember(wow)
    say("Done. Restart WoW (not just /reload) and tick both Riders of Brohan addons in the AddOns list.")
    if not a.no_ai_help:
        ai_settings()
    return 0


if __name__ == "__main__":
    sys.exit(main())
