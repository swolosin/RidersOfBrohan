"""Read/write the WoW: Forever files the guide uses. No network, no game input.

Paths:
  WOW              the game's _forever_ folder, found by wowpaths (Windows, macOS, Linux/Wine);
                   override with env WOW_FOREVER_DIR
  addon            <WOW>/Interface/AddOns/RidersOfBrohan
  saved data       <WOW>/WTF/Account/*/.../SavedVariables/RidersOfBrohan.lua (written on /reload or logout)
"""
from __future__ import annotations

import glob
import math
import os
import re
import time
from pathlib import Path

from . import wowpaths

WOW = wowpaths.wow_dir()
ADDONS = wowpaths.addons_dir(WOW)
ADDON = ADDONS / "RidersOfBrohan"
NOTES = Path(os.environ["CG_PLAN_FILE"]) if os.environ.get("CG_PLAN_FILE") else ADDON / "Data" / "Plan.lua"
COMPANION = NOTES.parent / "Companion.lua"
XP_DIR = ADDONS / "QuestieDB" / "support" / "Forever" / "QuestXP"
TSM_APPDATA = ADDONS / "TradeSkillMaster_AppHelper" / "AppData.lua"


# ---------------------------------------------------------------- Lua <-> Python
def _runtime():
    """A Lua 5.1 runtime without the python bridge's eval/builtins. Files are still run only
    through _sandboxed() (empty environment), because the runtime itself has os and io."""
    from lupa import lua51
    try:
        return lua51.LuaRuntime(unpack_returned_tuples=True, register_eval=False, register_builtins=False)
    except TypeError:  # older lupa without register_builtins
        return lua51.LuaRuntime(unpack_returned_tuples=True, register_eval=False)


# Compile `src`, give it an empty table as its globals (no os, io, require, python...) and run it
# with the given arguments. Plan.lua and SavedVariables are text an AI or the game wrote: data only.
_SANDBOX = "function(src, env, ...) local fn = assert(loadstring(src)); setfenv(fn, env); fn(...); return env end"


def lua_to_py(obj):
    if hasattr(obj, "items"):
        items = list(obj.items())
        keys = [k for k, _ in items]
        if keys and all(isinstance(k, int) for k in keys) and sorted(keys) == list(range(1, len(keys) + 1)):
            return [lua_to_py(obj[i]) for i in range(1, len(keys) + 1)]
        return {(k if isinstance(k, int) else str(k)): lua_to_py(v) for k, v in items}
    return obj


def load_saved_vars(path: str | Path) -> dict:
    """Run a SavedVariables file in an empty sandbox and return its globals."""
    rt = _runtime()
    src = Path(path).read_text(encoding="utf-8", errors="replace")
    return lua_to_py(rt.eval(_SANDBOX)(src, rt.eval("{}")))


_CTRL = re.compile(r"[\x00-\x1f\x7f]")
_LUA_KEYWORDS = {"and", "break", "do", "else", "elseif", "end", "false", "for", "function", "if", "in", "local", "nil", "not",
                 "or", "repeat", "return", "then", "true", "until", "while"}


def lua_str(s) -> str:
    s = str(s).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\r", "")
    # other control characters as \ddd escapes: valid Lua 5.1, and nothing raw that could end the line
    s = _CTRL.sub(lambda m: f"\\{ord(m.group()):03d}", s)
    return f'"{s}"'


def lua_comment(s) -> str:
    """Text safe after `--`: Lua ends a line comment at \n *or* \r, so every control character
    becomes a space. Otherwise an AI-written reason like "x\ros.execute(...)" would be code."""
    return re.sub(r"\s+", " ", _CTRL.sub(" ", str(s))).strip()


def lua_value(v, indent="\t") -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, int):
        return repr(v)
    if isinstance(v, float):
        if math.isnan(v):
            return "(0/0)"
        if math.isinf(v):  # same value as math.huge, but needs no globals (Plan.lua runs in an empty env)
            return "(1/0)" if v > 0 else "(-1/0)"
        return repr(v)
    if isinstance(v, str):
        return lua_str(v)
    if isinstance(v, list):
        inner = ",\n".join(indent + "\t" + lua_value(x, indent + "\t") for x in v)
        return "{\n" + inner + (",\n" if v else "") + indent + "}"
    if isinstance(v, dict):
        parts = []
        for k, x in v.items():
            plain = re.fullmatch(r"[A-Za-z_]\w*", str(k)) and str(k) not in _LUA_KEYWORDS
            key = f"[{k}]" if isinstance(k, int) else (k if plain else f"[{lua_str(k)}]")
            parts.append(f"{indent}\t{key} = {lua_value(x, indent + chr(9))}")
        return "{\n" + ",\n".join(parts) + (",\n" if parts else "") + indent + "}"
    if v is None:
        return "nil"
    raise TypeError(f"can't write {type(v)} to Lua")


# ---------------------------------------------------------------- characters
def character_files() -> list[dict]:
    out = []
    # escape the game folder: "[" or "*" in a path (e.g. "Games [SSD]") would be read as a pattern
    pattern = os.path.join(glob.escape(str(wowpaths.ci_path(WOW, "WTF", "Account"))), "*", "*", "*", "SavedVariables", "RidersOfBrohan.lua")
    for p in glob.glob(pattern):
        parts = Path(p).parts
        out.append({"file": p, "account": parts[-5], "realm": parts[-4], "character": parts[-3], "mtime": os.path.getmtime(p)})
    out.sort(key=lambda c: c["mtime"], reverse=True)
    return out


def account_file(char_file: str | Path) -> Path:
    """The account-wide SavedVariables next to a character's: WTF/Account/<account>/SavedVariables/RidersOfBrohan.lua."""
    acct = Path(char_file).parents[3]
    return wowpaths.ci_path(acct, "SavedVariables", "RidersOfBrohan.lua")


def load_wrong_spots(char_file: str | Path) -> list[dict]:
    """Spots the player marked with /rob wrong (RidersOfBrohanDB.wrongSpots, account-wide), oldest first.
    [] when the account file isn't there yet or can't be read."""
    path = account_file(char_file)
    if not path.exists():
        return []
    try:
        got = (load_saved_vars(path).get("RidersOfBrohanDB") or {}).get("wrongSpots") or []
    except Exception:  # noqa: BLE001 - a half-written file mid-save: no reports this time
        return []
    if isinstance(got, dict):  # a list with holes reads back as a dict
        got = [got[k] for k in sorted(got, key=lambda k: (not isinstance(k, int), k))]
    return [r for r in got if isinstance(r, dict)]


def load_character(name: str | None = None) -> dict:
    files = character_files()
    if not files:
        raise FileNotFoundError("No RidersOfBrohan data yet. Log in with the addon enabled and type /rob sync in game.")
    pick = files[0]
    if name:
        match = [f for f in files if f["character"].lower().startswith(name.lower())]
        if not match:
            raise FileNotFoundError(f"No character '{name}'. Known: {', '.join(f['character'] for f in files)}")
        pick = match[0]
    data = load_saved_vars(pick["file"]).get("RidersOfBrohanCharDB", {})
    errors = data.get("errors") or {}
    return {
        "character": pick["character"], "account": pick["account"],
        "synced_minutes_ago": round((time.time() - pick["mtime"]) / 60, 1),
        "snapshot": data.get("snapshot") or {},
        "log": (data.get("log") or [])[-40:],
        "errors": list(errors.values()) if isinstance(errors, dict) else errors,
        "selftest": data.get("selftest") or {},
        "journal": data.get("journal") or {},
        "plan_step": data.get("noteIndex"), "plan_version_seen": data.get("notesVersion"),
        "plan_request": data.get("planRequest"), "ai_ask": data.get("aiAsk"), "file_mtime": pick["mtime"],
        "wrong_spots": load_wrong_spots(pick["file"]),
    }


# ---------------------------------------------------------------- the plan file (Data/Plan.lua)
EMPTY_PLAN = {"updated": "", "message": "", "waypoints": [], "tips": [], "skip_quests": {}, "sell_plan": {}, "focus": {}}


def read_plan() -> dict:
    if not NOTES.exists():
        return dict(EMPTY_PLAN)
    rt = _runtime()
    ns = rt.eval("{}")
    # empty environment: Plan.lua only fills `ns` (its `...`); it can't reach os, io or python
    rt.eval(_SANDBOX)(NOTES.read_text(encoding="utf-8"), rt.eval("{}"), "RidersOfBrohan", ns)
    ns = lua_to_py(ns)
    notes = ns.get("Plan") or {}
    return {
        "updated": notes.get("updated", ""), "message": notes.get("message", ""), "max_level": notes.get("maxLevel"),
        "bars": notes.get("bars") or [], "macros": notes.get("macros") or [], "focus": notes.get("focus") or {},
        "waypoints": notes.get("waypoints") or [], "tips": notes.get("tips") or [], "lore": notes.get("lore") or {},
        "skip_quests": ns.get("SkipQuests") or {}, "sell_plan": ns.get("SellPlan") or {},
    }


WAYPOINT_KEYS = {"title", "zone", "x", "y", "note", "done", "turnin", "minLevel", "radius", "pickup", "travel"}


def validate_waypoints(wps: list[dict]) -> list[dict]:
    clean = []
    for i, w in enumerate(wps, 1):
        bad = set(w) - WAYPOINT_KEYS
        if bad:
            raise ValueError(f"waypoint {i}: unknown keys {sorted(bad)} (allowed: {sorted(WAYPOINT_KEYS)})")
        if not w.get("title"):
            raise ValueError(f"waypoint {i}: needs a title")
        if not w.get("zone") or w.get("x") is None or w.get("y") is None:
            raise ValueError(f"waypoint {i}: needs zone, x and y (map percent 0-100)")
        if not (0 <= float(w["x"]) <= 100 and 0 <= float(w["y"]) <= 100):
            raise ValueError(f"waypoint {i}: x/y are map percentages 0-100")
        for k in ("done", "turnin", "minLevel"):
            if k in w and w[k] is not None:
                w[k] = int(w[k])
        conds = [k for k in ("pickup", "done", "turnin", "minLevel") if w.get(k) is not None]
        if len(conds) > 1:
            raise ValueError(f"waypoint {i}: give ONE finish condition, not {conds}")
        if not conds and not w.get("travel"):
            raise ValueError(
                f"waypoint {i} ({w['title']!r}): needs a finish condition - pickup=<questID> to take a quest, "
                "done=<questID> for kill/collect/loot objectives (finishes when the quest reads complete), "
                "turnin=<questID>, minLevel=<n>, or travel=true for a pure travel stop that ends on arrival")
        if w.get("travel") and conds:
            raise ValueError(f"waypoint {i}: travel=true can't be combined with {conds}")
        if w.get("pickup") is not None:
            pk = w["pickup"]
            w["pickup"] = [int(x) for x in pk] if isinstance(pk, (list, tuple)) else int(pk)
        clean.append({k: v for k, v in w.items() if v is not None})
    return clean


def validate_bars(bars: list[dict]) -> list[dict]:
    out = []
    for i, b in enumerate(bars, 1):
        try:
            slot = int(b["slot"])
        except (KeyError, TypeError, ValueError):
            slot = 0  # missing or not a number: same clear error as out of range
        if not 1 <= slot <= 180:
            raise ValueError(f"bar entry {i}: slot must be 1-180")
        if bool(b.get("spell")) == bool(b.get("macro")):
            raise ValueError(f"bar entry {i}: give exactly one of spell (exact spellbook name, no rank) or macro (name)")
        e = {"slot": slot}
        e.update({k: str(b[k]) for k in ("spell", "macro") if b.get(k)})
        if b.get("replace"):
            e["replace"] = True
        out.append(e)
    return out


def validate_macros(macros: list[dict]) -> list[dict]:
    out = []
    for i, m in enumerate(macros, 1):
        name, body = str(m.get("name") or ""), str(m.get("body") or "")
        if not name or len(name) > 16:
            raise ValueError(f"macro {i}: name required, max 16 characters")
        if not body or len(body) > 255:
            raise ValueError(f"macro {i}: body required, max 255 characters (WoW limit)")
        e = {"name": name, "body": body}
        if m.get("icon"):
            e["icon"] = str(m["icon"])
        out.append(e)
    return out


FOCUS_MAP = {"focus", "nearby", "all"}


def validate_focus(f: dict) -> dict:
    """Map / extra-quest focus written by the AI: {map, gather, opportunities, min_xp_pct}."""
    out: dict = {}
    for k, v in f.items():
        if k == "map":
            if v not in FOCUS_MAP:
                raise ValueError(f"focus.map must be one of {sorted(FOCUS_MAP)}")
            out[k] = v
        elif k in ("gather", "opportunities"):
            out[k] = bool(v)
        elif k == "min_xp_pct":
            out[k] = max(0.5, min(25.0, float(v)))
        else:
            raise ValueError(f"unknown focus key {k!r} (allowed: map, gather, opportunities, min_xp_pct)")
    return out


LORE_CHARS, LORE_MAX = 400, 60


def validate_lore(lore: dict) -> dict[int, str]:
    """{questID: a sentence or two read aloud when the quest is accepted}, short plain text; the newest LORE_MAX."""
    out = {}
    for k, v in lore.items():
        text = " ".join(str(v).replace("|", " ").split())
        if len(text) > LORE_CHARS:
            raise ValueError(f"lore for quest {k} is {len(text)} characters; keep it to a sentence or two ({LORE_CHARS} at most)")
        if text:
            out[int(k)] = text
    return dict(list(out.items())[-LORE_MAX:])


def write_plan(plan: dict) -> Path:
    """Write Data/Plan.lua. The player picks it up with /reload."""
    skip = {int(k): str(v) for k, v in (plan.get("skip_quests") or {}).items()}
    sell = {int(k): v for k, v in (plan.get("sell_plan") or {}).items()}
    notes = {
        "updated": plan.get("updated") or time.strftime("%Y-%m-%d %H:%M:%S"),
        "message": plan.get("message") or "",
        "waypoints": validate_waypoints(list(plan.get("waypoints") or [])),
        "tips": [str(t) for t in (plan.get("tips") or [])],
    }
    if plan.get("lore"):
        notes["lore"] = validate_lore(plan["lore"])
    if plan.get("max_level"):
        notes["maxLevel"] = int(plan["max_level"])
    if plan.get("bars"):
        notes["bars"] = validate_bars(plan["bars"])
    if plan.get("macros"):
        notes["macros"] = validate_macros(plan["macros"])
    if plan.get("focus"):
        notes["focus"] = validate_focus(plan["focus"])
    lines = [
        "-- Plan written by an AI assistant through the wow-forever-guide MCP server.",
        "-- /reload in game to load it. Format: see the MCP tool 'set_plan'.",
        "local _, ns = ...",
        "",
        "ns.Plan = " + lua_value(notes, ""),
        "",
        "-- Quests the guide never routes to (and /rob cleanup offers to abandon). Value = reason.",
        "ns.SkipQuests = {",
        *[f"\t[{k}] = true, -- {lua_comment(v)}" for k, v in sorted(skip.items())],
        "}",
        "",
        "-- itemID -> { post = copper each } (post on AH) | { vendor = true } (auto-sold) | { keep = true }",
        "ns.SellPlan = " + lua_value(sell, ""),
        "",
    ]
    text = "\n".join(lines)
    # prove it compiles before replacing the live file (compile only: nothing in it runs here)
    ok, err = _runtime().eval("function(src) local f, e = loadstring(src); return f ~= nil, e end")(text)
    if not ok:
        raise ValueError(f"plan didn't compile as Lua: {err}")
    NOTES.parent.mkdir(parents=True, exist_ok=True)
    if NOTES.exists():
        NOTES.with_suffix(".lua.bak").write_text(NOTES.read_text(encoding="utf-8"), encoding="utf-8")
    NOTES.write_text(text, encoding="utf-8")
    return NOTES


# ---------------------------------------------------------------- quest XP (QuestieDB Forever traces)
_xp_cache: dict | None = None


def quest_xp_db() -> dict[int, tuple[int, int]]:
    global _xp_cache
    if _xp_cache is None:
        db = {}
        for name in ("xpDB-classic.lua", "xpDB-traces.lua"):  # traces (real Forever players) override
            f = XP_DIR / name
            if f.exists():
                for m in re.finditer(r"\[(\d+)\]\s*=\s*\{\s*(\d+)\s*,\s*(\d+)\s*\}", f.read_text(encoding="utf-8", errors="ignore")):
                    db[int(m.group(1))] = (int(m.group(2)), int(m.group(3)))
        _xp_cache = db
    return _xp_cache


# ---------------------------------------------------------------- TSM desktop-app prices
def tsm_prices() -> tuple[dict, dict]:
    if not TSM_APPDATA.exists():
        return {}, {}
    s = TSM_APPDATA.read_text(encoding="utf-8", errors="ignore")
    items, meta = {}, {}
    for m in re.finditer(r'LoadData\("([^"]+)","([^"]+)",\[\[(.*?)\]\]\)', s, re.S):
        tag, scope, body = m.groups()
        fm = re.search(r"fields=\{([^}]*)\}", body)
        if not fm:
            continue
        fields = [x.strip().strip('"') for x in fm.group(1).split(",")]
        dt = re.search(r"downloadTime=(\d+)", body)
        meta[tag] = {"scope": scope, "downloaded": int(dt.group(1)) if dt else None}
        d = body.find("data={")
        for row in re.findall(r"\{([^{}]*)\}", body[d + 6:]):
            parts = row.split(",")
            if len(parts) != len(fields):
                continue
            rec = items.setdefault(parts[0].strip('"'), {})
            for name, val in zip(fields[1:], parts[1:], strict=False):
                rec[name] = int(val, 32) if val not in ("", None) else None
    return items, meta


def money(c) -> str:
    if c is None:
        return "-"
    g, s, cc = c // 10000, (c // 100) % 100, c % 100
    return f"{g}g{s:02d}s{cc:02d}c" if g else (f"{s}s{cc:02d}c" if s else f"{cc}c")


# ---------------------------------------------------------------- companion status (Data/Companion.lua)
def write_companion_status(**fields) -> None:
    """state: watching | working | ready | error. The addon reads it on the next login / reload."""
    fields.setdefault("heartbeat", int(time.time()))
    fields.setdefault("at", int(time.time()))
    body = lua_value({k: v for k, v in fields.items() if v is not None}, "")
    text = ("-- Written by the RidersOfBrohan companion app (outside the game). Read on login / reload.\n"
            "local _, ns = ...\nns.Companion = " + body + "\n")
    COMPANION.parent.mkdir(parents=True, exist_ok=True)
    tmp = COMPANION.with_suffix(".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, COMPANION)
