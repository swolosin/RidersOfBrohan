"""Read RidersOfBrohan's SavedVariables and print them as JSON.

WoW writes SavedVariables only on /reload, logout or quit, so type /rob sync
(or /reload) in game first. Claude Code runs this to "see" your character.

Usage:
  python -I tools/read_state.py                 # newest character snapshot
  python -I tools/read_state.py --all           # every character + account data
Each character carries wrong_spots: the spots marked with /rob wrong on that account.
  python -I tools/read_state.py [--wow "<the game's _forever_ folder>"]   (auto-detected on Windows/macOS/Linux)
Requires:  pip install lupa
"""
import argparse
import functools
import glob
import json
import os
import sys
import sys as _sys
from pathlib import Path as _P

_sys.path.insert(0, str(_P(__file__).resolve().parents[1] / "mcp"))
from wowguide_mcp import wowpaths

DEFAULT_WOW = str(wowpaths.wow_dir())


def lua_to_py(obj):
    from lupa import lua51  # noqa: F401  (type check only)
    if hasattr(obj, "items"):  # Lua table
        items = list(obj.items())
        keys = [k for k, _ in items]
        if keys and all(isinstance(k, int) for k in keys) and sorted(keys) == list(range(1, len(keys) + 1)):
            return [lua_to_py(obj[i]) for i in range(1, len(keys) + 1)]
        return {str(k): lua_to_py(v) for k, v in items}
    return obj


def load_sv(path):
    """Execute a SavedVariables file in an empty sandboxed Lua and return its globals."""
    from lupa import lua51
    rt = lua51.LuaRuntime(unpack_returned_tuples=True, register_eval=False)
    with open(path, encoding="utf-8", errors="replace") as f:
        src = f.read()
    env = rt.eval("{}")
    loader = rt.eval("function(src, env) local fn = assert(loadstring(src)); setfenv(fn, env); fn(); return env end")
    return lua_to_py(loader(src, env))


def wrong_spots(char_file):
    """Spots marked with /rob wrong on this character's account (oldest first), [] if none."""
    return _account_spots(str(wowpaths.ci_path(_P(char_file).parents[3], "SavedVariables", "RidersOfBrohan.lua")))


@functools.cache
def _account_spots(path):
    """One read per account file, however many characters share it."""
    acct = _P(path)
    if not acct.exists():
        return []
    try:  # the account file may be mid-write at logout or broken: never lose the character report over it
        got = (load_sv(str(acct)).get("RidersOfBrohanDB") or {}).get("wrongSpots") or []
    except Exception:  # noqa: BLE001 - any parse/read failure means "no reports readable"
        return []
    return got if isinstance(got, list) else list(got.values()) if isinstance(got, dict) else []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--wow", default=DEFAULT_WOW)
    ap.add_argument("--all", action="store_true")
    args = ap.parse_args()

    # escape the folder: "[" in a path like "D:\Games [SSD]" would otherwise be a glob pattern
    base = glob.escape(str(wowpaths.ci_path(_P(args.wow), "WTF", "Account")))
    char_files = glob.glob(os.path.join(base, "*", "*", "*", "SavedVariables", "RidersOfBrohan.lua"))
    acct_files = glob.glob(os.path.join(base, "*", "SavedVariables", "RidersOfBrohan.lua"))
    if not char_files:
        print("No RidersOfBrohan character data yet. Log in, then type /rob sync in game.", file=sys.stderr)
        sys.exit(1)

    chars = []
    for p in char_files:
        data = load_sv(p).get("RidersOfBrohanCharDB", {})
        snap = data.get("snapshot") or {}
        parts = p.split(os.sep)
        chars.append({
            "file": p, "realm": parts[-4], "character": parts[-3],
            "mtime": os.path.getmtime(p), "snapshot": snap,
            "log": (data.get("log") or [])[-40:], "mode": data.get("mode"),
            "errors": list((data.get("errors") or {}).values()),
            "selftest": data.get("selftest"),
        })
    chars.sort(key=lambda c: c["mtime"], reverse=True)
    # /rob wrong reports are account-wide (RidersOfBrohanDB.wrongSpots): show them with each character
    for c in chars:
        c["wrong_spots"] = wrong_spots(c["file"])

    if args.all:
        acct = {p: load_sv(p).get("RidersOfBrohanDB", {}) for p in acct_files}
        # node lists can be long - summarise
        for a in acct.values():
            nodes = a.get("nodes") or {}
            a["nodes"] = {k: {m: len(v) for m, v in (nodes.get(k) or {}).items()} for k in nodes}
        out = {"characters": chars, "account": acct}
    else:
        out = chars[0]
    print(json.dumps(out, indent=2, default=str))


if __name__ == "__main__":
    main()
