"""AI access to the ClaudeGuide UI suite: schema, presets, current state, and setup proposals.

The schema and presets are read from the addon's own Lua (single source of truth): the addon is
loaded in a sandbox with the test stub, nothing runs in the game. Proposals are written to
ClaudeGuideUI/Data/UIPlan.lua; the player previews with /cgui setup and applies with /cgui setup yes.
"""
from __future__ import annotations

import glob
import os
import time
from pathlib import Path

from . import game

REPO = Path(__file__).resolve().parents[2]
UI_DIR = Path(os.environ["CG_UI_DIR"]) if os.environ.get("CG_UI_DIR") else (
    game.ADDONS / "ClaudeGuideUI" if (game.ADDONS / "ClaudeGuideUI").exists() else REPO / "ClaudeGuideUI")
PLAN = UI_DIR / "Data" / "UIPlan.lua"
STUB = REPO / "tests" / "wow_stub.lua"


def _toc() -> list[Path]:
    out = []
    for line in (UI_DIR / "ClaudeGuideUI.toc").read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            out.append(UI_DIR / line.replace("\\", "/"))
    return out


_cache: dict = {}


def _load():
    """Load the addon's files in a sandbox; returns the namespace as Python data."""
    stamp = max(p.stat().st_mtime for p in _toc())
    if _cache.get("stamp") == stamp:
        return _cache["ns"]
    rt = game._runtime()
    rt.execute(STUB.read_text(encoding="utf-8"))
    ns = rt.table()
    for p in _toc():
        if p.name == "UIPlan.lua":
            continue
        fn = rt.execute("return function(...) " + p.read_text(encoding="utf-8") + "\nend")
        fn("ClaudeGuideUI", ns)
    schema = {}
    for d in ns.Settings.list.values():
        d = game.lua_to_py(d)
        schema[d["path"]] = {k: v for k, v in d.items() if k != "path"}
    presets = {}
    for pid, p in ns.Presets.list.items():
        presets[pid] = game.lua_to_py(p)
    data = {"schema": schema, "presets": presets, "class": game.lua_to_py(ns.Presets["class"]),
            "roles": game.lua_to_py(ns.Forever.roles)}
    _cache.update(stamp=stamp, ns=data)
    return data


def schema(module: str | None = None) -> dict:
    s = _load()["schema"]
    if module:
        s = {k: v for k, v in s.items() if (v.get("module") or "").lower() == module.lower() or k.startswith(module.lower() + ".")}
    return s


def preset_paths() -> set[str]:
    out = set()
    for p in _load()["presets"].values():
        out |= set((p.get("values") or {}).keys())
    for c in _load()["class"].values():
        out |= set(c.keys())
    return out


def presets() -> dict:
    d = _load()
    out = []
    for pid, p in sorted(d["presets"].items()):
        out.append({"id": pid, "label": p.get("label"), "desc": p.get("desc"), "inherit": p.get("inherit"),
                    "values": p.get("values") or {}, "movers": p.get("movers") or {}})
    return {"presets": out, "class_extras": d["class"], "roles_by_class": d["roles"],
            "mover_format": "POINT,x,y relative to the same point of the screen (e.g. BOTTOM,0,170); "
                            "POINT in TOPLEFT TOP TOPRIGHT LEFT CENTER RIGHT BOTTOMLEFT BOTTOM BOTTOMRIGHT"}


def current() -> dict:
    """Account-wide UI state from SavedVariables (written on /reload or logout)."""
    files = glob.glob(str(game.WOW / "WTF" / "Account" / "*" / "SavedVariables" / "ClaudeGuideUI.lua"))
    if not files:
        return {"installed": (game.ADDONS / "ClaudeGuideUI").exists(), "state": None,
                "note": "No ClaudeGuideUI saved data yet (addon not installed in the game, or never loaded)."}
    f = max(files, key=os.path.getmtime)
    db = game.load_saved_vars(f).get("CGUI_DB") or {}
    return {"installed": True, "saved_minutes_ago": round((time.time() - os.path.getmtime(f)) / 60, 1),
            "characters": db.get("chars"), "profiles": db.get("profiles"), "account": db.get("account"),
            "applied_plan": db.get("appliedPlan"),
            "snapshot": db.get("snapshot")}  # screen size, UI scale, enabled modules, recent UI errors


POINTS = {"TOPLEFT", "TOP", "TOPRIGHT", "LEFT", "CENTER", "RIGHT", "BOTTOMLEFT", "BOTTOM", "BOTTOMRIGHT"}


def validate(preset: str | None, changes: dict | None, movers: dict | None) -> tuple[dict, list[str]]:
    d = _load()
    errors: list[str] = []
    out: dict = {}
    if preset:
        p = preset.upper()
        if p not in d["presets"]:
            errors.append(f"unknown preset {preset}; use one of {', '.join(sorted(d['presets']))}")
        else:
            out["preset"] = p
    sch = d["schema"]
    if changes:
        good = {}
        for path, v in changes.items():
            s = sch.get(path)
            if not s:
                hint = " (used by presets; its module isn't built yet)" if path in preset_paths() else ""
                errors.append(f"unknown setting {path}{hint}")
                continue
            t = s["type"]
            if t == "number":
                try:
                    v = float(v)
                    v = int(v) if v.is_integer() else v
                except (TypeError, ValueError):
                    errors.append(f"{path} needs a number")
                    continue
                if s.get("min") is not None and v < s["min"] or s.get("max") is not None and v > s["max"]:
                    errors.append(f"{path} must be between {s.get('min')} and {s.get('max')}")
                    continue
            elif t == "boolean":
                if not isinstance(v, bool):
                    errors.append(f"{path} needs true/false")
                    continue
            elif t == "choice":
                if v not in (s.get("choices") or []):
                    errors.append(f"{path} must be one of {s.get('choices')}")
                    continue
            elif t == "color":
                if not (isinstance(v, list) and len(v) in (3, 4) and all(isinstance(x, (int, float)) and 0 <= x <= 1 for x in v)):
                    errors.append(f"{path} needs [r,g,b] with values 0-1")
                    continue
            good[path] = v
        if good:
            out["changes"] = good
    if movers:
        good = {}
        for key, pos in movers.items():
            parts = str(pos).split(",")
            try:
                ok = len(parts) == 3 and parts[0] in POINTS and float(parts[1]) == float(parts[1]) and float(parts[2]) == float(parts[2])
            except ValueError:
                ok = False
            if not ok:
                errors.append(f"mover {key}: '{pos}' should look like BOTTOM,0,170")
                continue
            good[key] = f"{parts[0]},{int(float(parts[1]))},{int(float(parts[2]))}"
        if good:
            out["movers"] = good
    return out, errors


def write_plan(plan: dict, why: str, notes: list[str] | None) -> Path:
    body = dict(plan)
    body["id"] = time.strftime("%Y%m%d-%H%M%S")
    body["why"] = why
    if notes:
        body["notes"] = [str(n) for n in notes][:12]
    PLAN.parent.mkdir(parents=True, exist_ok=True)
    text = ("-- Written by the AI (MCP tool set_ui). Applied only when you type /cgui setup yes.\n"
            "local _, ns = ...\nns.UIPlan = " + game.lua_value(body, "") + "\n")
    PLAN.write_text(text, encoding="utf-8", newline="\n")
    return PLAN
