"""MCP server checks on the baked data (no game, no synced character needed).

    uv run --directory mcp python ../tests/run_mcp_tests.py
"""
import asyncio
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "mcp"))
os.environ.setdefault("CG_DB_DIR", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "RidersOfBrohan_Data"))

from wowguide_mcp import db, game, server

failed = 0


def check(name, cond, detail=""):
    global failed
    print(("ok   " if cond else "FAIL ") + name + ("" if cond or detail == "" else f"  -> {detail}"))
    failed += 0 if cond else 1


# tools registered and exposed to the companion
tools = {t.name for t in asyncio.run(server.mcp.list_tools())}
for t in ("available_quests", "quest_details", "quest_spots", "recommend_zones", "coach_advice", "find_npc_service", "profession_plan", "gathering_spots", "set_focus",
          "get_character", "set_plan", "quest_story", "quest_history"):
    check(f"tool {t} registered", t in tools)
from wowguide_mcp import companion  # noqa: E402

check("every companion tool exists on the server",
      all(t in tools for t in companion.PLAN_TOOLS), [t for t in companion.PLAN_TOOLS if t not in tools])

# data lookups
# quest_story: chain from the data plus what the journal kept
hp = {"class": "PRIEST", "race": "Human", "faction": "A", "level": 24, "completed": [56]}
st = db.quest_story(57, hp, {"57": {"t": "The Night Watch", "x": "Darkshire is under siege.", "a": 100}, 56: {"x": "The dead walk."}})
check("quest_story: part 2 of 3 with journal text", st and st["part"] == 2 and st["of"] == 3
      and st["quest"]["quest_text"] == "Darkshire is under siege." and st["before"][0]["quest_text"] == "The dead walk."
      and st["before"][0]["done"] and st["after"][0]["id"] == 58, st)
check("quest_story: unknown quest", db.quest_story(999999, hp, {}) is None)
check("zone names", db.zone_name(1431) == "Duskwood" and db.zone_id("duskwood") == 1431)
inn = db.find_service("innkeeper", "A", "Duskwood", 73.0, 45.0)
check("nearest Duskwood innkeeper", inn and inn[0]["at"]["zone"] == "Duskwood", inn[:1])
horde = db.find_service("innkeeper", "H", "Duskwood", 73.0, 45.0)
check("horde not sent to Darkshire inn", not horde or horde[0]["name"] != inn[0]["name"])
rec = db.leveling_recipes("alchemy", 26)
check("alchemy recipes with reagents", rec and rec[0]["reagents"] and rec[0]["reagents"][0]["name"], rec[:1])
check("gathering spots in Elwynn at 26", len(db.gathering_spots("Elwynn Forest", "herb", 26)) > 0)
check("no Duskwood herbs at 26", db.gathering_spots("Duskwood", "herb", 26) == [])
q = db.quest_summary(56)
check("quest summary plain data", q["name"] == "The Night Watch" and q["kill"][0]["count"] == 8 and isinstance(q["next"], (int, list, type(None))))
w = {"class": "PRIEST", "race": "Human", "faction": "A", "level": 23, "completed": [], "in_log": []}
aq = db.available_quests(w, "Duskwood")
check("available quests in Duskwood for a 23 human priest", any(x["id"] == 56 for x in aq), [x["name"] for x in aq[:5]])
hq = db.available_quests(dict(w, faction="H", race="Orc", **{"class": "WARRIOR"}), "Duskwood")
check("not for horde", not any(x["id"] == 56 for x in hq))

# level-aware routing on the AI side: same answers as the arrow
w13 = {"class": "WARRIOR", "race": "Human", "faction": "A", "level": 13, "completed": [], "in_log": []}
sp = db.objective_spot(38, w13)
check("AI: Westfall Stew spot fits a level 13", sp and sp["fit"] in ("even", "easy") and sp["zone"] == "Westfall", sp)
check("AI: spots carry mob levels", sp and sp["mob_level"] and "-" in sp["mob_level"] or sp["mob_level"].isdigit())
cook = dict(w, professions={"Cooking": {"rank": 20, "max": 75}}, in_log=[], completed=[])
check("AI: keep_reason keeps a cooking reagent", (db.keep_reason(5465, cook) or ("",))[0] == "recipe", db.keep_reason(5465, cook))
check("AI: no profession, no keep", db.keep_reason(5465, dict(cook, professions={})) is None)
check("AI: vendor mark on a reagent is warned", len(db.sell_plan_conflicts({"5465": {"vendor": True}, "2589": {"post": 10}}, cook)) == 1)
check("AI: quest kinds", db.quest_kind(56) == "kill" and db.quest_kind(38) == "collect")
check("AI: kill objectives list mob levels", db.quest_summary(56)["kill"][0]["mob_level"] is not None)
z = db.zone_overview(dict(w13, level=14))
check("AI: zone picks at 14", z and z[0]["zone"] in ("Westfall", "Loch Modan", "Darkshore") and z[0]["solo_quests"] >= 3, z[:2])
check("AI: follow-up returns to the same camp", 21 in db.returns_here(15, dict(w13, level=5)))
groups = db.same_area_groups([q["id"] for q in db.available_quests(w13, "Westfall", 2, 200)], w13)
check("AI: Westfall quests grouped by place", any(len(g) > 1 for g in groups), groups[:3])
from wowguide_mcp import everlook  # noqa: E402

check("everlook level: Forever client numbers first", everlook.npc_level({"game_client": {"level": 12, "maxlevel": 13, "classification": 1}, "classic_db": {"lvl": [10, 11]}}) == {"level": [12, 13], "rank": "elite", "level_source": "game_client"})
check("everlook level: classic-db lvl as fallback", everlook.npc_level({"classic_db": {"lvl": [10, 11], "rank": 0}})["level"] == [10, 11])
check("everlook level: nothing known", everlook.npc_level({})["level"] is None)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
import bake_db  # noqa: E402

check("bake: Forever elite becomes rank 1", bake_db.level_of({"game_client": {"level": 30, "maxlevel": 31, "classification": "elite"}}) == (30, 31, 1))
check("bake: classic-db levels when the client has none", bake_db.level_of({"classic_db": {"lvl": [5, 6], "rank": 0}}) == (5, 6, 0))
check("bake: no level, no row", bake_db.level_of({"name": "x"}) is None)
import coverage_report  # noqa: E402

rows, cls, unplaced = coverage_report.collect()
for f in ("A", "H"):
    tot = {k: sum(r[k] for r in rows[f]) for k in rows[f][0]}
    check(f"coverage {f}: 80%+ of placeable objectives have a place", tot["placed"] >= 0.8 * tot["obj"], tot)
    check(f"coverage {f}: mob levels for half or more of placed quests", tot["leveled"] >= 0.5 * tot["placed"], tot)
    check(f"coverage {f}: every level band 1-55 has 50+ solo quests", all(r["quests"] >= 50 for r in rows[f][:11]), [r["quests"] for r in rows[f]])
check("coverage: class quests counted per class (Paladin is Alliance only)", "PALADIN" not in cls["H"] and sum(cls["A"]["PALADIN"]) > 0)
import import_questie_drops as iqd  # noqa: E402

check("questie import: splits a row with strings and nested tables", iqd.fields("'A, b',{1,2},nil,{[3]={{1.0,2.0}}}") == ["'A, b'", "{1,2}", "nil", "{[3]={{1.0,2.0}}}"])
rows = iqd.parse_items("[730] = {'Murloc Eye',{46,126},nil,nil,nil,nil,nil,nil,11,0,0,7,0},\n[2589] = {'Linen Cloth',{" + ",".join(str(i) for i in range(200)) + "},nil,nil,nil,nil,nil,nil,5,0,0,7,0},\n[765] = {'Silverleaf',{1,2},{1617},nil,nil,nil,nil,nil,5,0,0,7,0},\n")
check("questie import: mob drops kept, world drops and herbs left out", rows == {730: [46, 126]}, rows)
lv = bake_db.read_levels(bake_db.ROOT / "RidersOfBrohan_Data" / "NPCLevels.lua")
check("bake: reads back the shipped NPCLevels.lua", len(lv) > 3000 and all(lo <= hi for lo, hi, _ in lv.values()), len(lv))
# every quest at a plan's stops must be decided: done by the plan or skipped
darkshire = [{"title": "x", "zone": "Duskwood", "x": 73.6, "y": 46.9, "pickup": 56}]
und = db.undecided_at_stops(w, darkshire, {})
check("undecided quests in Darkshire listed, planned one isn't", und and 56 not in [x["id"] for x in und], [x["name"] for x in und])
check("skipped quests count as decided", db.undecided_at_stops(w, darkshire, {x["id"]: "no" for x in und}) == [])

# quest XP works without Questie (baked Forever data), and best-XP quests come with names
xp = server.get_quest_xp([56])["56"]
check("quest XP without Questie", xp and xp["xp"] > 0 and xp["level"] == 24, xp)
best = server.best_xp_quests(22, 24, 5)
check("best XP quests named, levels in range", best and all(r["name"] and 22 <= r["level"] <= 24 for r in best), best[:1])

# data freshness is checked at most once a second; the XP table follows the data's stamp
from unittest import mock  # noqa: E402

with mock.patch.object(db, "_files", wraps=db._files) as files_seen:
    db._cache["checked"] = __import__("time").monotonic()
    for _ in range(500):
        db.zone_name(1431)
    check("db: a burst of lookups doesn't re-read the TOC", files_seen.call_count == 0, files_seen.call_count)
db._cache.update(xp={}, xp_stamp=-1)
check("db: XP table rebuilt when the data stamp changes", db.quest_xp_all().get(56, (0, 0))[1] > 0)

# plan focus validation
check("focus validated", game.validate_focus({"map": "focus", "gather": 1, "min_xp_pct": 100}) == {"map": "focus", "gather": True, "min_xp_pct": 25.0})
try:
    game.validate_focus({"map": "busy"})
    check("bad focus refused", False)
except ValueError:
    check("bad focus refused", True)

import pathlib  # noqa: E402
import tempfile  # noqa: E402
from unittest import mock  # noqa: E402

# /rob wrong: player-reported wrong spots reach the AI's location tools (same 40-yard test as the arrow)
check("tool wrong_spots registered and offered to the companion", "wrong_spots" in tools and "wrong_spots" in companion.PLAN_TOOLS)
rep = {"questID": 38, "kind": "objective", "mapID": 1436, "x": 50.0, "y": 50.0, "mapW": 3000, "mapH": 2000, "note": "empty", "time": 1765500000}
hit = db.wrong_near([rep], 38, "objective", 1436, 50.5, 50.5)
check("wrong_near: within 40 yards (map size in yards)", hit and hit["note"] == "empty" and hit["yards_from_report"] == 18 and hit["reported"], hit)
check("wrong_near: 2% east on a 3000-yard map is 60 yards: no", db.wrong_near([rep], 38, "objective", 1436, 52, 50) is None)
check("wrong_near: other quest, other kind, other map: no", db.wrong_near([rep], 39, "objective", 1436, 50, 50) is None
      and db.wrong_near([rep], 38, "giver", 1436, 50, 50) is None and db.wrong_near([rep], 38, None, 1429, 50, 50) is None)
check("wrong_near: kind None matches any kind", db.wrong_near([rep], 38, None, 1436, 50, 50) is not None)
check("wrong_near: no map size -> about 1.2% is 40 yards", db.wrong_near([dict(rep, mapW=None, mapH=None)], 38, None, 1436, 51.1, 50) is not None
      and db.wrong_near([dict(rep, mapW=None, mapH=None)], 38, None, 1436, 51.3, 50) is None)
best = db.objective_spots(38, w13, 10)
mark = {"questID": 38, "kind": "objective", "mapID": best[0]["mapID"], "x": best[0]["x"], "y": best[0]["y"], "note": "nothing drops"}
again = db.objective_spots(38, dict(w13, wrong_spots=[mark]), 1000)
check("quest_spots: a marked camp is flagged and goes last", "reported_wrong" not in again[0] and (again[0]["x"], again[0]["y"]) != (mark["x"], mark["y"])
      and any(s.get("reported_wrong", {}).get("note") == "nothing drops" for s in again), [(s["x"], s["y"], s.get("reported_wrong")) for s in again])
sp_ok = db.objective_spot(38, dict(w13, wrong_spots=[mark]))
check("quest_details best_spot skips the marked camp", sp_ok and "reported_wrong" not in sp_ok)
qs = db.quest_summary(38)
giver_mark = {"questID": 38, "kind": "giver", "mapID": qs["start"]["mapID"], "x": qs["start"]["x"], "y": qs["start"]["y"], "time": 1765500000}
qs2 = db.quest_summary(38, dict(w13, wrong_spots=[giver_mark]))
check("quest_details: giver flagged, turn-in not, reports listed", qs2["start"].get("reported_wrong") and "reported_wrong" not in (qs2["end"] or {})
      and qs2["wrong_spot_reports"][0]["kind"] == "giver" and "reported_wrong" not in db.quest_summary(38)["start"], qs2["start"])
wps = [{"title": "Take stew", "zone": qs["start"]["zone"], "x": qs["start"]["x"], "y": qs["start"]["y"], "pickup": [38]},
       {"title": "Other", "zone": qs["start"]["zone"], "x": qs["start"]["x"], "y": qs["start"]["y"], "pickup": 39},
       {"title": "Far", "zone": qs["start"]["zone"], "x": 5, "y": 5, "done": 38}]
warn = db.wrong_spot_warnings(wps, [giver_mark])
check("set_plan check: only the waypoint near a marked spot of the same quest", len(warn) == 1 and "waypoint 1" in warn[0] and "quest 38" in warn[0], warn)
rows = db.wrong_spot_rows([giver_mark, mark])
check("wrong_spot_rows: newest first, named, no empty fields", rows[0]["kind"] == "objective" and rows[1]["quest"] == "Westfall Stew"
      and "npc_id" not in rows[0] and rows[1]["reported"] and db.wrong_spot_rows([giver_mark, mark], 39) == [], rows)
with tempfile.TemporaryDirectory() as tmp:
    acct = pathlib.Path(tmp) / "WTF" / "Account" / "ACC"
    (acct / "Realm" / "Hero" / "SavedVariables").mkdir(parents=True)
    (acct / "Realm" / "Hero" / "SavedVariables" / "RidersOfBrohan.lua").write_text("RidersOfBrohanCharDB = { snapshot = { level = 13 } }\n", encoding="utf-8")
    (acct / "SavedVariables").mkdir()
    (acct / "SavedVariables" / "RidersOfBrohan.lua").write_text(
        'RidersOfBrohanDB = { wrongSpots = { { questID = 38, kind = "giver", mapID = 1436, x = 1.5, y = 2, note = "gone" } } }\n', encoding="utf-8")
    with mock.patch.object(game, "WOW", pathlib.Path(tmp)):
        ch = game.load_character("Hero")
        check("game: character carries the account's wrong spots", ch["wrong_spots"] and ch["wrong_spots"][0]["note"] == "gone", ch.get("wrong_spots"))
        summ = server.get_character("Hero")
        full = server.get_character("Hero", include_profile=True)
        check("get_character: count by default, full list with include_profile", summ["wrong_spots"]["count"] == 1 and summ["wrong_spots"]["quests"] == [38]
              and full["wrong_spots"][0]["note"] == "gone", (summ["wrong_spots"], full["wrong_spots"]))
        check("wrong_spots tool lists them", server.wrong_spots()[0]["quest"] == "Westfall Stew" and server.wrong_spots(quest_id=1) == [])
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
        import wrong_spots_report as wsr
        got = wsr.load(str(acct / "Realm" / "Hero" / "SavedVariables" / "RidersOfBrohan.lua"))
        check("report tool: a character's file finds its account's reports", len(got) == 1 and got[0]["note"] == "gone", got)
    (acct / "SavedVariables" / "RidersOfBrohan.lua").write_text("RidersOfBrohanDB = {}\n", encoding="utf-8")
    with mock.patch.object(game, "WOW", pathlib.Path(tmp)):
        check("game: no reports yet -> []", game.load_character("Hero")["wrong_spots"] == [])
two = [dict(giver_mark, distance=5, time=1), dict(giver_mark, x=giver_mark["x"] + 0.3, distance=12, time=2, note="no one"),
       dict(mark, distance=300, time=3)]
groups = wsr.group(wsr.dedupe(wsr.reports_from({"characters": [{"wrong_spots": two}], "account": {"f": {"wrongSpots": two}}})))
check("report tool: same spot merged, read twice counted once", len(groups) == 2 and len(groups[0]["reports"]) == 2 and groups[0]["strength"] == "strong"
      and groups[1]["strength"].startswith("weak"), [(g["kind"], len(g["reports"]), g["strength"]) for g in groups])
md = wsr.markdown(groups)
check("report tool: checklist names the quest, our data and the fix", "38 Westfall Stew: giver" in md and 'Fix(38, "sl"' in md
      and "note: no one" in md and "UNCONFIRMED" in md, md[:400])

# ---------------------------------------------------------------- Plan.lua is data, never code
import contextlib  # noqa: E402
import pathlib  # noqa: E402
import tempfile  # noqa: E402
from unittest import mock  # noqa: E402

with tempfile.TemporaryDirectory() as tmp:
    tmp = pathlib.Path(tmp)
    marker = tmp / "pwned"
    evil = f'x\ros.execute("echo > {marker.as_posix()}")--'
    with mock.patch.object(game, "NOTES", tmp / "Plan.lua"):
        game.write_plan({"waypoints": [{"title": "a", "zone": "Duskwood", "x": 1, "y": 2, "travel": True}],
                         "skip_quests": {5: evil, 6: "a\x00b\x1bc\u2028d"}, "message": "hi\x01\r\nthere",
                         "sell_plan": {7: {"post": float("inf")}}})
        text = (tmp / "Plan.lua").read_text(encoding="utf-8")
        check("plan: no raw control characters in the file", not any(c in text for c in "\r\x00\x01\x1b"), repr(text[-300:]))
        p = game.read_plan()
        check("plan: a reason with \\r stays a comment", not marker.exists() and p["skip_quests"] == {5: True, 6: True}, p["skip_quests"])
        check("plan: message keeps its line break, control chars escaped", p["message"] == "hi\x01\nthere", repr(p["message"]))
        check("plan: inf written so it loads back", p["sell_plan"][7]["post"] == float("inf"), p["sell_plan"])
        (tmp / "Plan.lua").write_text(f'os.execute("echo > {marker.as_posix()}")\nlocal _, ns = ...\nns.Plan = {{}}\n', encoding="utf-8")
        with contextlib.suppress(Exception):  # lupa's LuaError; refusing is the point
            game.read_plan()
        check("plan: a Plan.lua that calls os.execute can't run it", not marker.exists())
        (tmp / "Plan.lua").write_text('local _, ns = ...\nns.Plan = { message = python and "bridge" or (io and "io" or "sealed") }\n', encoding="utf-8")
        check("plan: no python bridge or io inside Plan.lua", game.read_plan()["message"] == "sealed")
    check("lua: nan and keywords written as valid Lua", game.lua_value({"end": float("nan"), "x": float("-inf")}, "") == '{\n\t["end"] = (0/0),\n\tx = (-1/0),\n}')
    # a WoW folder with glob characters in its name, and a hand-made lowercase interface/addons (Wine)
    odd = tmp / "Games [SSD]" / "_forever_"
    sv = odd / "WTF" / "Account" / "ACC" / "Realm" / "Hero" / "SavedVariables"
    sv.mkdir(parents=True)
    (sv / "RidersOfBrohan.lua").write_text("RidersOfBrohanCharDB = {}\n", encoding="utf-8")
    with mock.patch.object(game, "WOW", odd):
        check("glob: game folder with [brackets] still finds characters", [c["character"] for c in game.character_files()] == ["Hero"])
    (odd / "interface" / "addons").mkdir(parents=True)
    check("paths: reuse an existing lowercase interface/addons", game.wowpaths.addons_dir(odd) == odd / "interface" / "addons")
    check("paths: missing folders keep the usual spelling", game.wowpaths.ci_path(odd, "Fonts", "X") == odd / "Fonts" / "X")

# ---------------------------------------------------------------- any platform Blizzard ships on
import pathlib  # noqa: E402
import shutil  # noqa: E402
import subprocess  # noqa: E402
import tempfile  # noqa: E402
from unittest import mock  # noqa: E402

from wowguide_mcp import wowpaths  # noqa: E402

check("system_info tool registered", "system_info" in tools)
REPO = pathlib.Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp:
    home = pathlib.Path(tmp)
    clean_env = {k: v for k, v in os.environ.items() if k not in ("WOW_FOREVER_DIR", "XDG_DATA_HOME")}

    def fake(os_name, make):
        target = home / make / "_forever_"
        target.mkdir(parents=True, exist_ok=True)
        with mock.patch.object(wowpaths, "system", return_value=os_name), \
             mock.patch.object(wowpaths.Path, "home", return_value=home), \
             mock.patch.object(wowpaths, "_config", return_value={}), \
             mock.patch.object(wowpaths, "_windows_registry", return_value=[]), \
             mock.patch.dict(os.environ, clean_env, clear=True):
            found = wowpaths.find_wow()
        shutil.rmtree(home / make.split("/")[0])
        return found, target

    f, t = fake("mac", "Applications/World of Warcraft")
    check("mac: finds ~/Applications/World of Warcraft/_forever_", f == t, f)
    f, t = fake("linux", "Games/world-of-warcraft/drive_c/Program Files (x86)/World of Warcraft")
    check("linux: finds WoW inside a Lutris Wine prefix", f == t, f)
    f, t = fake("linux", ".local/share/Steam/steamapps/compatdata/123/pfx/drive_c/Program Files (x86)/World of Warcraft")
    check("linux: finds WoW inside a Proton prefix", f == t, f)
    with mock.patch.object(wowpaths, "system", return_value="mac"), mock.patch.object(wowpaths.Path, "home", return_value=home):
        check("mac: data in ~/Library/Application Support", wowpaths.data_dir() == home / "Library" / "Application Support" / "RidersOfBrohan")
        check("mac: default WoW location", str(wowpaths.default_root()) .replace("\\", "/") == "/Applications/World of Warcraft")
    with mock.patch.object(wowpaths, "system", return_value="linux"), mock.patch.object(wowpaths.Path, "home", return_value=home), \
         mock.patch.dict(os.environ, clean_env, clear=True):
        check("linux: data in ~/.local/share", wowpaths.data_dir() == home / ".local" / "share" / "RidersOfBrohan")
    with mock.patch.object(wowpaths, "system", return_value="windows"), \
         mock.patch.dict(os.environ, dict(clean_env, LOCALAPPDATA=str(home / "lad")), clear=True):
        check("windows: data in %LOCALAPPDATA%", wowpaths.data_dir() == home / "lad" / "RidersOfBrohan")
        (home / "lad" / "WoWForeverGuide").mkdir(parents=True)
        check("windows: keeps using the pre-rename cache folder", wowpaths.data_dir() == home / "lad" / "WoWForeverGuide")
        shutil.rmtree(home / "lad")
        check("windows: default WoW location", str(wowpaths.default_root()).replace("\\", "/").endswith("Program Files (x86)/World of Warcraft"))
    with mock.patch.dict(os.environ, {"WOW_FOREVER_DIR": str(home / "W")}):
        check("env override accepts the root folder", wowpaths.find_wow() == home / "W" / "_forever_")

    # full install into a fake game folder, isolated from the real config
    wow = home / "World of Warcraft" / "_forever_"
    (wow / "Interface" / "AddOns" / "SomeoneElses").mkdir(parents=True)
    (wow / "WTF" / "Account" / "ACC" / "SavedVariables").mkdir(parents=True)
    (wow / "WTF" / "Account" / "ACC" / "SavedVariables" / "ClaudeGuide.lua").write_text("ClaudeGuideDB = {\n}\n", encoding="utf-8")
    env = dict(clean_env, LOCALAPPDATA=str(home / "appdata"), XDG_DATA_HOME=str(home / "appdata"), HOME=str(home))
    def run(*a):
        return subprocess.run([sys.executable, str(REPO / "tools" / "install.py"), "--wow", str(wow.parent), "--no-ai-help", *a],
                              capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, timeout=120, check=False)
    r = run()
    addons = wow / "Interface" / "AddOns"
    check("installer: exit 0", r.returncode == 0, (r.stdout + r.stderr)[-300:])
    check("installer: both addons copied", all((addons / n / f"{n}.toc").exists() for n in wowpaths.OUR_ADDONS))
    check("installer: never touches other addons", (addons / "SomeoneElses").is_dir())
    check("installer: old settings carried over", "RidersOfBrohanDB" in (wow / "WTF" / "Account" / "ACC" / "SavedVariables" / "RidersOfBrohan.lua").read_text(encoding="utf-8"))
    (addons / "RidersOfBrohan" / "Data" / "Plan.lua").write_text("-- my plan\n", encoding="utf-8")
    r = run()
    check("installer: update keeps the player's plan", (addons / "RidersOfBrohan" / "Data" / "Plan.lua").read_text(encoding="utf-8") == "-- my plan\n", r.stdout[-200:])
    shutil.rmtree(addons / "RidersOfBrohan_Data")
    (addons / "RidersOfBrohan_Data").mkdir()
    (addons / "RidersOfBrohan_Data" / "x.lua").write_text("", encoding="utf-8")
    r = run()
    check("installer: refuses to delete a folder that isn't ours", r.returncode != 0 and (addons / "RidersOfBrohan_Data" / "x.lua").exists())
    # Windows: %LOCALAPPDATA%, Linux: $XDG_DATA_HOME, macOS: ~/Library/Application Support (from HOME)
    where = home / "Library" / "Application Support" if sys.platform == "darwin" else home / "appdata"
    check("installer: remembered the folder for the AI tools", any(where.rglob("config.json")), where)
    r = run("--check")
    check("installer --check reports", r.returncode == 0 and "RidersOfBrohan:" in r.stdout, r.stdout[-200:])
    check("installer: the player's plan backed up outside the game folder before an update",
          any(p.read_text(encoding="utf-8") == "-- my plan\n" for p in where.rglob("Plan.lua")), list(where.rglob("*"))[:10])
    check("installer: no staging folders left behind", not [p.name for p in addons.iterdir() if p.name.startswith(".")])

    def run_at(folder, *a):
        return subprocess.run([sys.executable, str(REPO / "tools" / "install.py"), "--wow", str(folder), "--no-ai-help", *a],
                              capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, timeout=120, check=False)
    cfg_before = [p.read_text(encoding="utf-8") for p in where.rglob("config.json")]
    bare = home / "Other WoW"
    (bare / "_retail_").mkdir(parents=True)
    for target, what in ((bare, "a root without _forever_"), (bare / "_retail_", "_retail_")):
        r = run_at(target)
        check(f"installer: refuses {what}", r.returncode == 1 and "Launch WoW Forever once" in r.stdout
              and not (target / "Interface").exists() and not (bare / "Interface").exists(), r.stdout[-300:])
    check("installer: ... and doesn't remember it", [p.read_text(encoding="utf-8") for p in where.rglob("config.json")] == cfg_before)
    # Wine on Linux: a hand-made lowercase interface/addons is reused, not doubled
    wine = home / "Wine WoW" / "_forever_"
    (wine / "interface" / "addons").mkdir(parents=True)
    r = run_at(wine)
    check("installer: reuses an existing lowercase interface/addons", r.returncode == 0 and os.listdir(wine) == ["interface"]
          and (wine / "interface" / "addons" / "RidersOfBrohan" / "RidersOfBrohan.toc").exists(), (os.listdir(wine), r.stdout[-300:]))
    # SavedVariables that aren't valid UTF-8 are carried over byte for byte
    sv = wine / "WTF" / "Account" / "B" / "SavedVariables"
    sv.mkdir(parents=True)
    (sv / "ClaudeGuide.lua").write_bytes(b"ClaudeGuideDB = {\n\t[\"n\"] = \"\xff\xfe\",\n}\n")
    r = run_at(wine)
    check("installer: odd bytes in old settings don't stop the install", r.returncode == 0
          and (sv / "RidersOfBrohan.lua").read_bytes() == b"RidersOfBrohanDB = {\n\t[\"n\"] = \"\xff\xfe\",\n}\n", r.stdout[-300:])

    # a swap that fails puts the old copy back, plan included
    import importlib.util
    spec = importlib.util.spec_from_file_location("rob_install", REPO / "tools" / "install.py")
    inst = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(inst)
    real_replace, calls = os.replace, []

    def flaky(a, b):
        calls.append((a, b))
        if len(calls) == 2:  # old -> .old worked, .new -> live fails
            raise PermissionError("in use")
        return real_replace(a, b)
    with mock.patch.object(inst.wp, "data_dir", return_value=home / "bk"), mock.patch.object(inst.os, "replace", side_effect=flaky):
        try:
            inst.install_addon("RidersOfBrohan", addons, False)
            check("installer: failed swap restores the old copy", False)
        except SystemExit as e:
            check("installer: failed swap restores the old copy", "unchanged" in str(e)
                  and (addons / "RidersOfBrohan" / "Data" / "Plan.lua").read_text(encoding="utf-8") == "-- my plan\n"
                  and not [p.name for p in addons.iterdir() if p.name.startswith(".")], str(e))

    # junctions on Python 3.11 (no os.path.isjunction, is_symlink() False): still seen as links
    class _St:
        st_file_attributes, st_reparse_tag = 0x400, 0xA0000003
    with mock.patch.object(inst.os, "lstat", return_value=_St()):
        check("installer: a Windows junction counts as a link on any Python", inst.is_link(home / "j"))
    check("installer: a plain folder isn't a link", not inst.is_link(addons))
    # _clear never recurses into a link's target (a dev link must not delete the repo)
    tgt = home / "linktarget"
    (tgt / "keep").mkdir(parents=True)
    try:
        os.symlink(tgt, addons / ".lnk", target_is_directory=True)
    except OSError:     # Windows without admin or developer mode: a junction is what the installer meets there anyway
        subprocess.run(["cmd", "/c", "mklink", "/J", str(addons / ".lnk"), str(tgt)], check=True, capture_output=True)
    inst._clear(addons / ".lnk")
    check("installer: clearing a link leaves its target alone", (tgt / "keep").is_dir() and not (addons / ".lnk").exists())
    # read-only leftovers (Windows read-only attribute, read-only folder) are removed on retry
    ro = home / "ro"
    ro.mkdir()
    (ro / "f.lua").write_text("", encoding="utf-8")
    os.chmod(ro / "f.lua", 0o444)
    os.chmod(ro, 0o555)
    inst._force(os.unlink, str(ro / "f.lua"), None)
    check("installer: read-only file deleted after making it writable", not (ro / "f.lua").exists())
    with mock.patch.object(inst.shutil, "rmtree") as rt:
        inst._rmtree(ro)
        check("installer: rmtree retries read-only entries", rt.call_args.kwargs.get("onexc" if sys.version_info >= (3, 12) else "onerror") is inst._force)
    # Windows long paths: copies/deletes use the \\?\ form (local drive and UNC share)
    with mock.patch.object(inst.wp, "system", return_value="windows"), mock.patch.object(inst.os.path, "abspath", side_effect=lambda x: x):
        check("installer: long-path prefix on a drive", inst._long(pathlib.PurePath("D:/Games/World of Warcraft")).startswith("\\\\?\\D:"),
              inst._long(pathlib.PurePath("D:/Games/World of Warcraft")))
        check("installer: long-path prefix on a network share", inst._long("\\\\nas\\wow") == "\\\\?\\UNC\\nas\\wow")
    check("installer: paths unchanged off Windows", inst._long(addons) == str(addons) or sys.platform == "win32")
    # read-only AddOns (or one that can't be created): clear message, exit 1, no traceback
    with mock.patch.object(inst.shutil, "copytree", side_effect=PermissionError(13, "Permission denied")), \
         mock.patch.object(inst.wp, "data_dir", return_value=home / "bk"):
        try:
            inst.install_addon("RidersOfBrohan", addons, False)
            check("installer: unwritable AddOns gives a clear message", False)
        except SystemExit as e:
            check("installer: unwritable AddOns gives a clear message", "Can't write" in str(e) and "unchanged" in str(e)
                  and (addons / "RidersOfBrohan" / "Data" / "Plan.lua").exists()
                  and not [p.name for p in addons.iterdir() if p.name.startswith(".")], str(e))
    blocker = home / "blocked"
    blocker.write_text("", encoding="utf-8")  # a file where the folder should be: mkdir fails
    r = run_at(blocker / "_forever_")
    check("installer: AddOns that can't be made -> message, not a traceback", r.returncode == 1 and "Traceback" not in r.stderr, (r.stdout + r.stderr)[-300:])
    # running it with an old python says what to install
    with mock.patch.object(sys, "version_info", (3, 9, 0)):
        old = importlib.util.module_from_spec(importlib.util.spec_from_file_location("rob_install_old", REPO / "tools" / "install.py"))
        try:
            old.__spec__.loader.exec_module(old)
            check("installer: too-old python is refused clearly", False)
        except SystemExit as e:
            check("installer: too-old python is refused clearly", "3.11" in str(e), str(e))
    # a _forever_ folder in other letter case (Wine on Linux is case-sensitive)
    odd = home / "Games" / "wow" / "drive_c" / "Program Files (x86)" / "World of Warcraft" / "_Forever_"
    odd.mkdir(parents=True)
    with mock.patch.object(wowpaths, "system", return_value="linux"), mock.patch.object(wowpaths.Path, "home", return_value=home), \
         mock.patch.object(wowpaths, "_config", return_value={}), mock.patch.dict(os.environ, clean_env, clear=True):
        check("linux: finds a _Forever_ folder in other case", wowpaths.find_wow() == odd, wowpaths.find_wow())
    with mock.patch.dict(os.environ, {"WOW_FOREVER_DIR": str(odd.parent)}):
        check("env override reuses a _Forever_ folder in other case", wowpaths.find_wow() == odd, wowpaths.find_wow())
    with mock.patch.dict(os.environ, {"WOW_FOREVER_DIR": str(odd)}):
        check("env override takes the flavor folder in any case", wowpaths.find_wow() == odd)
    # unicode and spaces in the WoW path: a full install works
    uni = home / "Jeux vidéo" / "Wörld of Warcraft ✓" / "_forever_"
    uni.mkdir(parents=True)
    r = run_at(uni.parent)
    check("installer: unicode + spaces in the WoW path", r.returncode == 0 and (uni / "Interface" / "AddOns" / "RidersOfBrohan" / "RidersOfBrohan.toc").exists(), (r.stdout + r.stderr)[-300:])
    # an old install with extra files: stale modules go, the player's files stay; running twice is fine
    stale = uni / "Interface" / "AddOns" / "RidersOfBrohan" / "Modules" / "Removed.lua"
    stale.write_text("", encoding="utf-8")
    (uni / "Interface" / "AddOns" / "RidersOfBrohan" / "Data" / "Companion.lua").write_text("-- mine\n", encoding="utf-8")
    r1, r2 = run_at(uni.parent), run_at(uni.parent)
    check("installer: update drops stale modules, keeps Companion.lua, twice in a row", r1.returncode == 0 and r2.returncode == 0 and not stale.exists()
          and (uni / "Interface" / "AddOns" / "RidersOfBrohan" / "Data" / "Companion.lua").read_text(encoding="utf-8") == "-- mine\n", (r2.stdout + r2.stderr)[-300:])

# launchers run from a folder missing tools/install.py (zip not fully extracted): say so, exit 1
if shutil.which("bash") and os.name != "nt":  # on Windows "bash" can be the WSL stub with no Linux installed
    with tempfile.TemporaryDirectory() as tmp:
        for name in ("install.sh", "Install.command"):
            shutil.copy(REPO / name, tmp)
            r = subprocess.run(["bash", str(pathlib.Path(tmp) / name)], capture_output=True, text=True, stdin=subprocess.DEVNULL,
                               env=dict(os.environ, HOME=tmp), timeout=30, check=False)
            check(f"{name}: unextracted folder -> clear message", r.returncode == 1 and "Unzip the whole folder" in r.stdout, r.stdout + r.stderr)

# ---------------------------------------------------------------- the zip for friends (tools/package.py)
sys.path.insert(0, str(REPO / "tools"))
import zipfile  # noqa: E402

import package  # noqa: E402

with tempfile.TemporaryDirectory() as tmp:
    z = package.build(pathlib.Path(tmp) / "R.zip")
    with zipfile.ZipFile(z) as zf:
        names = zf.namelist()
    check("package: LICENSE and README.md ship", "RidersOfBrohan/LICENSE" in names and "RidersOfBrohan/README.md" in names)
    check("package: no caches, venvs or backups", not [n for n in names if any(x in n for x in (".ruff_cache", ".venv", "__pycache__", ".bak", ".tmp"))])
    check("package: blank per-player files", zipfile.ZipFile(z).read("RidersOfBrohan/RidersOfBrohan/Data/Plan.lua").decode().count('updated = ""') == 1)
    check("package: installs from the zip, every .toc file present", package.verify(z) == [])
    with mock.patch.object(package, "_git_files", return_value=None):
        walked = package.repo_files()
    check("package: without git, the walk skips caches and player files", walked and not [f for f in walked if package.skipped(f)]
          and not [f for f in walked if f.startswith("mcp/.venv")], [f for f in walked if ".venv" in f][:3])
check("package: skip rules", package.skipped("RidersOfBrohan/Data/Companion.tmp") and package.skipped("mcp/.ruff_cache/x")
      and package.skipped("RidersOfBrohan/Data/Plan.lua.bak") and not package.skipped("RidersOfBrohan/Core.lua"))

# ---------------------------------------------------------------- connecting AI apps (clients.py)
import json  # noqa: E402
import tomllib  # noqa: E402

from wowguide_mcp import clients  # noqa: E402

with tempfile.TemporaryDirectory() as tmp:
    home = pathlib.Path(tmp)
    env = {"HOME": str(home), "USERPROFILE": str(home), "APPDATA": str(home / "Roaming"), "PATH": os.environ.get("PATH", "")}
    want = {"mac": home / "Library/Application Support/Claude/claude_desktop_config.json",
            "linux": home / ".config/Claude/claude_desktop_config.json",
            "windows": home / "Roaming/Claude/claude_desktop_config.json"}
    for os_name, path in want.items():
        with mock.patch.object(wowpaths, "system", return_value=os_name), mock.patch.dict(os.environ, env, clear=True):
            check(f"clients: Claude Desktop settings on {os_name}", clients.BY_ID["claude-desktop"].path() == path, clients.BY_ID["claude-desktop"].path())
    with mock.patch.dict(os.environ, dict(env, CODEX_HOME=str(home / "cx")), clear=True):
        check("clients: Codex honours CODEX_HOME", clients.BY_ID["codex"].path() == home / "cx" / "config.toml")
    with mock.patch.dict(os.environ, env, clear=True):
        check("clients: Codex default ~/.codex", clients.BY_ID["codex"].path() == home / ".codex" / "config.toml")
        cmd, args = clients.server_command()
        check("clients: server command runs our package", args[-1] == "wow-forever-guide-mcp" and str(clients.MCP_DIR) in args, args)

        # JSON: keep everything that's already there
        cd = clients.BY_ID["claude-desktop"]
        cd_path = cd.path()
        cd_path.parent.mkdir(parents=True)
        cd_path.write_text(json.dumps({"mcpServers": {"other": {"command": "x"}}, "theme": "dark"}), encoding="utf-8")
        msg = clients.connect(cd)
        data = json.loads(cd_path.read_text(encoding="utf-8"))
        check("clients: JSON connect adds our server", data["mcpServers"]["wow-forever-guide"]["args"] == args, msg)
        check("clients: JSON connect keeps other servers and settings", data["mcpServers"]["other"] == {"command": "x"} and data["theme"] == "dark")
        baks = sorted(cd_path.parent.glob(cd_path.name + ".bak-*"))
        check("clients: time-stamped backup of the original", len(baks) == 1 and json.loads(baks[0].read_text(encoding="utf-8"))["theme"] == "dark", baks)
        check("clients: second run changes nothing", "already connected" in clients.connect(cd))
        check("clients: status says connected", clients.status(cd) == "connected" or not cd.installed())
        check("clients: no temp files left next to the settings", not list(cd_path.parent.glob(".*.tmp")))
        cc = clients.BY_ID["claude-code"]
        cmd0 = clients.server_command()[0]
        for out, want in ((f"Command: {cmd0}\nArgs: run --directory {clients.MCP_DIR} wow-forever-guide-mcp", "connected"),
                          ("Command: uv\nArgs: run --directory /old/mcp wow-forever-guide-mcp", "out of date")):
            with mock.patch.object(cc, "installed", return_value=True), \
                 mock.patch.object(clients, "_run", return_value=subprocess.CompletedProcess([], 0, stdout=out, stderr="")):
                check(f"clients: Claude Code entry {want}", clients.status(cc) == want, clients.status(cc))
        # an entry from an older install (old folder, bare uv) is "out of date" and connect fixes it
        data = json.loads(cd_path.read_text(encoding="utf-8"))
        data["mcpServers"]["wow-forever-guide"] = {"command": "uv", "args": ["run", "--directory", "/old/place/mcp", "wow-forever-guide-mcp"]}
        cd_path.write_text("\ufeff" + json.dumps(data), encoding="utf-8")   # Notepad's byte-order mark too
        check("clients: old entry reported out of date", clients.status(cd) == "out of date" or not cd.installed(), clients.status(cd))
        check("clients: connect replaces the old entry", "connected (" in clients.connect(cd)
              and json.loads(cd_path.read_text(encoding="utf-8"))["mcpServers"]["wow-forever-guide"] == clients.entry(cd))
        for _ in range(8):
            clients._backup(cd_path)
        check("clients: only the newest backups kept", len(list(cd_path.parent.glob(cd_path.name + ".bak-*"))) == clients.KEEP_BACKUPS)
        clients.disconnect(cd)
        data = json.loads(cd_path.read_text(encoding="utf-8"))
        check("clients: disconnect removes only ours", "wow-forever-guide" not in data["mcpServers"] and "other" in data["mcpServers"])
        cd_path.write_text("{ not json", encoding="utf-8")
        check("clients: broken settings file left alone", "left" in clients.connect(cd) and cd_path.read_text(encoding="utf-8") == "{ not json")

        # entry shapes each app asks for
        check("clients: Copilot entry typed stdio with tools", (lambda e: e["type"] == "stdio" and e["tools"] == ["*"])(clients.entry(clients.BY_ID["copilot"])))
        check("clients: Copilot row claims the CLI only (VS Code has its own mcp.json)", "VS Code" not in clients.BY_ID["copilot"].name
              and "VS Code" not in clients.BY_ID["copilot"].covers)
        check("clients: Cursor entry typed stdio", clients.entry(clients.BY_ID["cursor"])["type"] == "stdio")
        check("clients: Gemini entry trusted (background runs can call our tools)", clients.entry(clients.BY_ID["gemini"])["trust"] is True)
        check("clients: Claude Desktop entry plain", "type" not in clients.entry(cd))

        # TOML (Codex / ChatGPT desktop, Grok): replace our table and its sub-tables, keep the rest
        cx = clients.BY_ID["codex"]
        cx.path().parent.mkdir(parents=True)
        cx.path().write_text('model = "gpt-5"\n\n[mcp_servers.wow-forever-guide]\ncommand = "old"\n\n[mcp_servers.wow-forever-guide.env]\nX = "1"\n\n'
                             '[mcp_servers.other]\ncommand = "o"\n', encoding="utf-8")
        msg = clients.connect(cx)
        conf = tomllib.loads(cx.path().read_text(encoding="utf-8"))
        ours = conf["mcp_servers"]["wow-forever-guide"]
        check("clients: TOML connect replaces the old entry", ours["args"] == args and "env" not in ours, msg)
        check("clients: TOML connect keeps other settings", conf["model"] == "gpt-5" and conf["mcp_servers"]["other"]["command"] == "o")
        check("clients: TOML status connected", clients.status(cx) == "connected" or not cx.installed())
        # the folder as written in TOML (json-escaped: Windows backslashes are doubled)
        cx.path().write_text(cx.path().read_text(encoding="utf-8").replace(json.dumps(str(clients.MCP_DIR))[1:-1], "/old/mcp"), encoding="utf-8")
        check("clients: TOML entry for an old folder is out of date", clients.status(cx) == "out of date" or not cx.installed(), clients.status(cx))
        clients.connect(cx)
        check("clients: TOML reconnect fixes it", clients.status(cx) == "connected" or not cx.installed())
        clients.disconnect(cx)
        conf = tomllib.loads(cx.path().read_text(encoding="utf-8"))
        check("clients: TOML disconnect removes only ours", "wow-forever-guide" not in conf["mcp_servers"] and conf["model"] == "gpt-5")
        gk = clients.BY_ID["grok"]
        check("clients: Grok writes a new file", "connected" in clients.connect(gk) and "wow-forever-guide" in tomllib.loads(gk.path().read_text(encoding="utf-8"))["mcp_servers"])
        check("clients: manual steps for every app", all(clients.manual_steps(c) for c in clients.CLIENTS))
        gk.path().write_text('[mcp_servers]\nwow-forever-guide = { command = "x" }\n', encoding="utf-8")
        check("clients: TOML entry we can't replace is left alone", "left" in clients.connect(gk)
              and tomllib.loads(gk.path().read_text(encoding="utf-8"))["mcp_servers"]["wow-forever-guide"]["command"] == "x")
        cd_path.write_text('{"mcpServers": null}', encoding="utf-8")
        check("clients: odd mcpServers value left alone", "left" in clients.connect(cd) and clients.status(cd) != "connected")

        # skills: copied next to the connection, never over a folder that isn't ours, removed with it
        gm = clients.BY_ID["gemini"]
        msg = clients.connect(gm)
        sk = home / ".gemini" / "skills" / "wow-forever-guide" / "SKILL.md"
        check("skills: connect adds our skill", sk.is_file() and "Skill wow-forever-guide added" in msg, msg)
        check("skills: overview says installed", any(r.get("skill") == "installed" for r in clients.overview() if r["id"] == "gemini"))
        check("skills: reconnect keeps it", "Skill" in clients.connect(gm) and sk.is_file())
        check("skills: disconnect removes it", "removed" in clients.disconnect(gm) and not sk.parent.exists())
        sk.parent.mkdir(parents=True)
        sk.write_text("---\nname: wow-forever-guide\n---\nsomeone else's\n", encoding="utf-8")
        check("skills: a folder that isn't ours is left alone", "isn't ours" in clients.connect(gm) and "someone else" in sk.read_text(encoding="utf-8"))
        clients.disconnect(gm)
        check("skills: ... and kept on disconnect", sk.is_file())
        check("skills: Codex reads ~/.agents/skills", clients.BY_ID["codex"].skills_dir() == home / ".agents" / "skills")
        check("skills: Copilot follows COPILOT_HOME", clients.BY_ID["copilot"].skills_dir() == home / ".copilot" / "skills")
        check("skills: no skills folder, no note", clients.install_skills(clients.BY_ID["grok"]) == "")
        z = clients.skill_zip(home / "s.zip")
        import zipfile
        check("skills: zip holds the skill folder", "wow-forever-guide/SKILL.md" in zipfile.ZipFile(z).namelist())

import re  # noqa: E402

for skill in clients.our_skills():
    text = (skill / "SKILL.md").read_text(encoding="utf-8")
    front = dict(re.findall(r"^(name|description): (.*)$", text.split("---")[1], re.M))
    check(f"skill {skill.name}: name matches folder (Agent Skills rule)", front.get("name") == skill.name
          and re.fullmatch(r"[a-z0-9-]{1,64}", skill.name) is not None, front)
    check(f"skill {skill.name}: description 1-1024 chars", 0 < len(front.get("description", "")) <= 1024)
    check(f"skill {skill.name}: carries our mark", clients.SKILL_MARK in text)
check("skills: at least one ships", bool(clients.our_skills()))

# ---------------------------------------------------------------- looking things up (search, EverlookDB, links)
from wowguide_mcp import local_ai  # noqa: E402

hits = db.search("hogger")
check("search: Hogger the NPC first", hits and hits[0]["kind"] == "npc" and hits[0]["id"] == 448, hits[:2])
check("search: any order and case", db.search("CLOTH linen", "item")[0]["id"] == 2589)
check("search: kind narrows", all(h["kind"] == "quest" for h in db.search("defias", "quest")))
check("search: empty query, no matches", db.search("   ") == [])
check("search: quests say where the giver is", "giver_at" in db.search("westfall stew", "quest")[0])
check("search tool: says what to try when empty", server.search_forever_db("zzqqxx")["note"])
try:
    server.search_forever_db("x", kind="spaceship")
    check("search tool: rejects an unknown kind", False)
except ValueError:
    check("search tool: rejects an unknown kind", True)

# ---------------------------------------------------------------- fastest paths: lookup, item_info, zone_info, answer_context
from copy import deepcopy  # noqa: E402

from wowguide_mcp import lookup as lk  # noqa: E402

check("fuzzy: one typo in a word", lk.token_sim("linnen", "linen") > 0.7 and lk.token_sim("xyzw", "this") == 0.0)
check("fuzzy: swapped letters count once", lk.edit_distance("nigth", "night") == 1)
check("fuzzy: partial word and plural", lk.token_sim("gnarl", "gnarlpine") > 0.85 and lk.token_sim("hoggers", "hogger") == 0.9)
check("fuzzy: apostrophes and accents vanish", lk.norm("Mor'Ladim’s Skúll") == "morladims skull")


def top(q, **kw):
    got = lk.match(q, **kw)
    return (got[0]["kind"], got[0]["id"]) if got else None


check("lookup: typo 'linnen cloth' -> Linen Cloth", top("linnen cloth") == ("item", 2589))
check("lookup: case and word order", top("CLOTH LINEN") == ("item", 2589))
check("lookup: plural typo 'hoggers' -> Hogger", top("hoggers") == ("npc", 448))
check("lookup: no apostrophe 'morladim' -> Mor'Ladim", top("morladim", kind="npc") == ("npc", 522))
check("lookup: joined words 'thunderbluff' -> the zone", top("thunderbluff") == ("zone", 1456))
check("lookup: partial words 'gnarl ambush'", top("gnarl ambush") == ("npc", 2152))
check("lookup: question words ignored", top("where do i get silverleaf") == ("item", 765))
check("lookup: transposed letters 'the nigth watch'", top("the nigth watch", kind="quest") == ("quest", 56))
check("lookup: dungeons by name and short name", top("shadowfang keep") == ("dungeon", 33) and top("sfk") == ("dungeon", 33))
check("lookup: nonsense finds nothing", lk.match("zzqqxx vvbb") == [])

W23 = {"class": "PRIEST", "race": "Human", "faction": "A", "level": 23, "mapID": 1431, "x": 74, "y": 45, "completed": [],
       "in_log": [56], "professions": {}, "wrong_spots": []}
LOG = {56: {"id": 56, "complete": False, "objectives": [{"text": "Skeletal Warrior slain: 3/8", "done": False}]}}
r = lk.lookup("the night watch", w=W23, log_by_id=LOG)
check("lookup: same-name quests -> the one in the log, with progress and best camp",
      r.get("best", {}).get("id") == 56 and r["best"].get("left") == ["Skeletal Warrior slain: 3/8"] and r["best"].get("best_spot"), r.get("best"))
r = lk.lookup("westfall stew quest")
check("lookup: ambiguous chain parts give no best, list both with levels",
      r.get("ambiguous") and "best" not in r and {h["id"] for h in r["hits"][:2]} == {36, 38} and all("level" in h for h in r["hits"][:2]), r)
check("lookup: ...and a short brief of each, with who drops their items",
      [e["id"] for e in r["each"]] == [36, 38] and r["each"][1]["collect"][0]["dropped_by"], r.get("each"))
r = lk.lookup("linen cloth")
check("lookup: item best says who drops it, with camp and chance",
      r["best"]["dropped_by"][0]["chance_pct"] > 10 and r["best"]["dropped_by"][0]["at"]["zone"], r["best"].get("dropped_by"))
check("lookup: no random-loot chest spots for an item mobs drop (fixed in the bake, 2026-12-12)",
      not r["best"].get("objects"), r["best"].get("objects"))
ob = lk.item_brief(4363).get("objects") or []
check("item_info: object spots carry the object's name (Copper Modulator)", {o["what"] for o in ob} == {"Box of Assorted Parts"}, ob)
check("quest_details: new_in_forever for a Forever quest, false for a Classic one",
      db.quest_summary(93464)["new_in_forever"] is True and db.quest_summary(56)["new_in_forever"] is False)
check("lookup: quest brief says new in Forever only when it is",
      lk.quest_brief(93464).get("new_in_forever") is True and "new_in_forever" not in lk.quest_brief(56))
r = lk.lookup("mankrik")
check("lookup: NPC best lists the quests it gives", r["best"]["id"] == 3432 and r["best"].get("gives_quests"), r["best"])
r = lk.lookup("silverleaf")
check("lookup: herbs point at herb node zones", r["best"]["gather"]["profession"] == "Herbalism" and r["best"]["gather"]["zones"], r["best"])
check("lookup: ores map to their veins", lk.gather_zones("Copper Ore")["profession"] == "Mining")
r = lk.lookup("shadowfang keep")
check("lookup: dungeon has entrance zone marked UNCONFIRMED and no coordinates",
      r["best"]["entrance_zone"] == "Silverpine Forest" and "UNCONFIRMED" in r["best"]["entrance_zone_source"] and "x" not in r["best"], r["best"])
r = lk.lookup("horde flight master ashenvale")
check("lookup: service + faction + zone in one question", r.get("services") and all(s["at"]["zone"] == "Ashenvale" for s in r["services"])
      and {s["npc"] for s in r["services"]} & {11901, 12616}, r)
r = lk.lookup("nearest innkeeper", w=W23)
check("lookup: nearest innkeeper from the player's spot", r["services"][0]["at"]["zone"] == "Duskwood" and r["services"][0]["distance_map_pct"] < 5, r)
r = lk.lookup("innkeeper westfall")
check("lookup: no faction known -> both factions, labelled", r.get("services") and all("faction" in s for s in r["services"]), r)
check("lookup: empty answer says what to try", lk.lookup("zzqqxx vvbb")["note"])
check("lookup: hits carry zone + x, y", all(set(h["at"]) == {"zone", "x", "y"} for h in lk.lookup("defias")["hits"] if "at" in h))
check("lookup: zone named inside a question", lk.zone_in_query("flight master in ashenvale")[0] == 1440
      and lk.zone_in_query("westfall")[0] == 1436 and lk.resolve_zone("wetlnds") == 1437)
check("db: find_service with a zone and no position puts that zone first",
      db.find_service("flight master", "H", "Ashenvale")[0]["at"]["zone"] == "Ashenvale")
check("lookup: resolve quest names", lk.resolve_quests(["westfal stew"], W23)["westfal stew"] == [36, 38]
      and lk.resolve_quests(["The Night Watch"], W23, LOG)["The Night Watch"] == [56])
ib = lk.item_brief(730, dict(W23, professions={"Alchemy": {"rank": 1}}))
check("item_info: quests that need it, recipes that use it, keep advice", ib["quests_need_it"] and ib["recipes_use_it"]
      and ib["sell_advice"].startswith("keep"), ib)
check("item_info: no profession or quest -> sell advice", lk.item_brief(2589, dict(W23, faction="A"))["sell_advice"])
zb = lk.zone_brief(1437, 23, "A")
check("zone_info: Wetlands at 23 has quests near 23, flight master, dungeon list",
      all(abs(q["level"] - 23) <= 3 for q in zb["quests_for_level_23"]) and zb.get("flight_masters"), zb)
check("zone_info: Horde gets no Alliance quests", all(q.get("faction") != "A" for q in lk.zone_brief(1413, 15, "H")["quests_for_level_15"]))
for short, want in (("dm", {("dungeon", 36), ("dungeon", 429)}), ("st", {("dungeon", 109), ("zone", 1434)})):
    lr = lk.lookup(short)
    got = {(h["kind"], h["id"]) for h in lr["hits"]}
    check(f"lookup: '{short}' is ambiguous, both places listed, no best", lr.get("ambiguous") and want <= got and "best" not in lr
          and "more than one place" in lr.get("note", ""), lr)
dim = lk.lookup("dim")
check("lookup: 'dim' is Dire Maul", (dim.get("best") or {}).get("id") == 429 or dim["hits"][0]["id"] == 429, dim)
lr = lk.lookup("battlemaster", zone="Teldrassil")
conts = [lk._continent(db.zone_id(r["at"]["zone"])) for r in lr["services"]]
check("lookup: services elsewhere with no position -> the zone's continent first", "Teldrassil's continent first" in lr["note"]
      and conts == sorted(conts, key=lambda c: c != 1), lr)
check("lookup: services with nothing to measure from say they aren't ordered", "not ordered by distance" in lk.lookup("battlemaster").get("note", ""))

CTX = {"character": "Test", "synced_minutes_ago": 300, "errors": [{"msg": "x"}], "selftest": {}, "wrong_spots": [],
       "snapshot": {"class": "PRIEST", "race": "Human", "faction": "Alliance", "level": 23, "mapID": 1431, "x": 74, "y": 45, "xp": 9000,
                    "xpMax": 29400, "rested": 3000, "money": 123456, "bagsFree": 1, "profile": {"completed": []}, "professions": {},
                    "planStatus": {"status": "finished", "step": 5, "total": 5},
                    "quests": [{"id": 56, "title": "The Night Watch", "level": 24, "complete": False,
                                "objectives": [{"text": "Skeletal Warrior slain: 3/8", "done": False}]},
                               {"id": 165, "title": "The Hermit", "complete": True}]}}
with mock.patch.object(game, "load_character", side_effect=lambda *a, **k: deepcopy(CTX)), \
     mock.patch.object(game, "tsm_prices", return_value=({}, {})):
    ctx = server.answer_context()
    full = server.get_character()
    check("answer_context: who, where, xp %", ctx["you"]["zone"] == "Duskwood" and ctx["you"]["xp_pct"] == 30.6, ctx["you"])
    check("answer_context: log says where to go (turn-in first for a done quest)",
          ctx["quest_log"][0]["id"] == 165 and "turn in" in ctx["quest_log"][0]["go"]["what"]
          and ctx["quest_log"][1]["go"]["fit"] and ctx["quest_log"][1]["left"], ctx["quest_log"])
    check("answer_context: nearby quests and the nearest inn", ctx["pick_up_nearby"] and ctx["nearest"]["innkeeper"]["at"]["zone"] == "Duskwood", ctx)
    check("answer_context: alerts for stale sync, finished plan, errors, full bags",
          len(ctx["alerts"]) >= 4 and any("/rob sync" in a for a in ctx["alerts"]) and any("set_plan" in a for a in ctx["alerts"]), ctx["alerts"])
    check("answer_context: smaller than get_character", len(json.dumps(ctx)) < 4000, len(json.dumps(ctx)))
    qd = server.quest_details(["the nigth watch", 999999, "zzqq xxvv"])
    check("quest_details: a name resolves to the quest in the log", "56" in qd and qd["56"]["matched_name"] == "the nigth watch", list(qd))
    check("quest_details: unknown id and name say what to call next", qd["999999"]["next"] and "lookup" in qd["zzqq xxvv"]["next"], qd)
    qd = server.quest_details(["Westfall Stew"])
    check("quest_details: two quests share a name -> both, with a note", {"36", "38"} <= set(qd) and "note" in qd["Westfall Stew"], list(qd))
    lr = server.lookup("hoggers")
    check("lookup tool: answers with the best hit and the next tool", lr["best"]["id"] == 448 and lr["next"], lr)
    check("lookup tool: character's faction picks the services", all("faction" not in s for s in server.lookup("innkeeper")["services"]))
    ii = server.item_info(["murloc eye", 999999999, "zzqq"])
    check("item_info tool: by name, unknown ones explain", ii["murloc eye"]["id"] == 730 and ii["zzqq"]["next"], ii)
    check("item_info tool: keep advice for the character", "sell_advice" in ii["murloc eye"])
    zi = server.zone_info("wetlnds", level=23)
    check("zone_info tool: typo in the zone, level given", zi["zone"] == "Wetlands" and zi["faction"] == "Alliance", zi)
    zh = server.zone_info("The Barrens", faction="Horde")
    check("zone_info tool: another faction than the synced character -> neutral view for that faction (Horde quests shown)",
          zh["faction"] == "Horde" and any(q.get("faction") == "H" for q in zh["quests_for_level_23"]), zh)
    for q, kind_id in (("kraul bat", ("npc", 4538)), ("darrowshire spirit", ("npc", 11064)), ("spirit of the boar", ("quest", 2584))):
        lr = server.lookup(q)
        check(f"lookup: a name with a service word ({q}) finds the name, not services",
              "services" not in lr and lr["hits"][0]["kind"] == kind_id[0] and lr["hits"][0]["id"] == kind_id[1], lr)
    for q in ("bat", "spirit healer", "flight master ashenvale", "herbalism trainer", "orc flight master"):
        check(f"lookup: a service request ({q}) still lists services", server.lookup(q).get("services"), server.lookup(q))
    lr = server.lookup("battlemaster", zone="Teldrassil")
    conts = [lk._continent(db.zone_id(r["at"]["zone"])) for r in lr["services"]]
    check("lookup: services elsewhere -> your continent first, says it isn't by distance", "your continent first" in lr["note"]
          and "not ordered by distance" in lr["note"] and conts == sorted(conts, key=lambda c: c != 2), lr)
    try:
        server.zone_info("Narnia")
        check("zone_info tool: unknown zone raises with a hint", False)
    except ValueError as e:
        check("zone_info tool: unknown zone raises with a hint", "lookup" in str(e))
    check("search tool: falls back to typo matching", server.search_forever_db("linnen cloth")["matches"][0]["id"] == 2589)
    check("find_npc_service: a zone without position puts that zone first",
          server.find_npc_service("flight master", zone="Ashenvale")[0]["at"]["zone"] == "Ashenvale")
try:
    server.lookup("x", kind="spaceship")
    check("lookup tool: rejects an unknown kind", False)
except ValueError:
    check("lookup tool: rejects an unknown kind", True)
with mock.patch.object(game, "load_character", side_effect=FileNotFoundError("no data")):
    check("lookup tool: works with no synced character", server.lookup("linen cloth")["best"]["id"] == 2589)
    check("zone_info tool: works with no synced character", server.zone_info("Westfall", level=12, faction="Alliance")["quests_for_level_12"])
    check("quest_details tool: works before the first /rob sync", server.quest_details(["westfal stew", 56])["56"]["name"] == "The Night Watch")

with mock.patch.object(everlook, "_cached", return_value={"results": [
        {"id": 2589, "kind": "item", "name": "Linen Cloth", "detail": "common", "url": "/item/2589/linen-cloth"},
        "junk", {"id": 2963, "kind": "spell", "name": "Bolt of Linen Cloth", "nested": {"x": 1}}]}):
    rows = everlook.search("linen")
check("everlook search: unwraps results", [r["id"] for r in rows] == [2589, 2963], rows)
check("everlook search: relative links made absolute", rows[0]["url"] == "https://everlookdb.com/item/2589/linen-cloth")
check("everlook search: page link when none given", rows[1]["page"] == "https://everlookdb.com/spell/2963")
check("everlook search: nested values dropped", "nested" not in rows[1])
with mock.patch.object(everlook, "_cached", return_value=[{"id": 1, "kind": "npc", "name": "A"}]):
    check("everlook search: plain list works too", everlook.search("a")[0]["name"] == "A")
with mock.patch.object(everlook, "fetch", return_value={"error": "no column 'lvl'; did you mean level?"}):
    r = everlook.query("quests | where lvl gt 5")
check("everlook query: error comes back with help", "level" in r["error"] and "Syntax" in r["help"], r)
with mock.patch.object(everlook, "fetch", return_value={"columns": ["name"], "rows": [[str(i)] for i in range(80)], "total": 80}):
    r = everlook.query("quests", limit=10)
check("everlook query: rows cut with a note", len(r["rows"]) == 10 and "80" in r["cut"] and r["total"] == 80, r.keys())
with mock.patch.object(everlook, "search", side_effect=OSError("offline")):
    check("everlook tool: network trouble is an answer", "offline" in server.everlook_search("x")["error"])
with mock.patch.object(everlook, "_cached", return_value={"results": [
        {"id": 1, "kind": "item", "name": "A", "url": "https://evil.example/x", "page": "//evil.example/y",
         "links": {"md": "http://everlookdb.com/item/1.md", "ok": "https://everlookdb.com/item/1"}}]}):
    row = everlook.search("a")[0]
check("everlook search: links elsewhere dropped, EverlookDB https kept", "url" not in row and row["page"] == "https://everlookdb.com/item/1"
      and row["links"] == {"ok": "https://everlookdb.com/item/1"}, row)
with mock.patch.object(everlook, "npc", side_effect=OSError("offline")), mock.patch.object(everlook, "item", side_effect=OSError("offline")):
    check("npc_info: network trouble is an answer", "offline" in server.npc_info([46])["46"]["error"])
    check("item_sources: network trouble is an answer", "offline" in server.item_sources([2589])["2589"]["error"])

import json  # noqa: E402
import threading  # noqa: E402

# disk cache: misses expire, hits stay, two processes don't wipe each other, threads don't collide
from wowguide_mcp import bnet  # noqa: E402
from wowguide_mcp.cache import JsonCache  # noqa: E402

with tempfile.TemporaryDirectory() as tmp:
    f = pathlib.Path(tmp) / "c.json"
    f.write_text(json.dumps({"quest": {"1": None, "2": {"n": "old"}}}), encoding="utf-8")
    a, b = JsonCache(f), JsonCache(f)
    check("cache: an old miss without a stamp is asked again", a.fresh("quest", "1") == (False, None))
    check("cache: an old hit without a stamp is kept", a.fresh("quest", "2") == (True, {"n": "old"}))
    a.put("quest", "3", None)
    check("cache: a new miss is fresh for now", a.fresh("quest", "3") == (True, None))
    with mock.patch("wowguide_mcp.cache.time.time", return_value=__import__("time").time() + 8 * 86400):
        check("cache: ... and asked again after a week", a.fresh("quest", "3") == (False, None) and a.fresh("quest", "2")[0])
    a.save()
    b.put("npc", "9", {"n": "b"})
    b.save()
    merged = json.loads(f.read_text(encoding="utf-8"))
    check("cache: saves merge with what another process wrote", "3" in merged["quest"] and merged["npc"]["9"] == {"n": "b"}
          and merged["quest"]["2"] == {"n": "old"}, merged)
    check("cache: bulk readers still see plain values", merged["quest"]["2"] == {"n": "old"} and "_t" in merged)

    def hammer(n):
        for i in range(40):
            a.put("quest", f"{n}-{i}", i)
            a.save()
    ts = [threading.Thread(target=hammer, args=(n,)) for n in range(4)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    final = json.loads(f.read_text(encoding="utf-8"))
    check("cache: threads saving at once lose nothing", all(f"{n}-{i}" in final["quest"] for n in range(4) for i in range(40))
          and not list(pathlib.Path(tmp).glob("*.tmp")))

# a cache file that can't be read at save time (locked mid-swap, cut short) never wipes the cache
with tempfile.TemporaryDirectory() as tmp:
    f = pathlib.Path(tmp) / "c.json"
    f.write_text(json.dumps({"npc": {str(i): {"n": i} for i in range(50)}}), encoding="utf-8")
    c = JsonCache(f)
    check("cache: loads", c.fresh("npc", "7") == (True, {"n": 7}))
    f.write_text('{"npc": {"1": ', encoding="utf-8")  # another process cut it short
    c.put("npc", "new", {"n": "x"})
    c.save()
    kept = json.loads(f.read_text(encoding="utf-8"))
    check("cache: unreadable file at save keeps every entry we had", len(kept["npc"]) == 51 and kept["npc"]["new"] == {"n": "x"}, len(kept["npc"]))
    reads = []
    real = JsonCache._read
    with mock.patch.object(JsonCache, "_read", lambda self: reads.append(1) or real(self)):
        for i in range(5):
            c.put("npc", f"m{i}", i)
            c.save()
    check("cache: saves don't re-read a file nobody else changed", reads == [], len(reads))

# a non-numeric quest ID in a plan is an error, and the check goes on past it
with mock.patch.object(bnet, "quest", return_value=None):
    errs, warns = bnet.check_waypoints([{"title": "x", "pickup": "12a"}, {"title": "y", "done": 999999}])
check("bnet: bad quest ID is an error and later IDs are still checked", len(errs) == 2 and "whole number" in errs[0] and not warns, (errs, warns))

# settings entries: extra keys an app adds don't make an entry stale; a bare command does
check("clients: extra keys don't make an entry out of date",
      clients.same_entry({"command": "/x/uv", "args": ["a"], "disabled": False}, {"command": "/x/uv", "args": ["a"], "env": {}}))
check("clients: different args or a bare command are out of date",
      not clients.same_entry({"command": "/x/uv", "args": ["b"]}, {"command": "/x/uv", "args": ["a"]})
      and not clients.same_entry({"command": "uv", "args": ["a"]}, {"command": "/x/uv", "args": ["a"]}))

# a symlinked settings file stays a symlink and the edit reaches its target
if os.name != "nt":
    with tempfile.TemporaryDirectory() as tmp:
        real_f = pathlib.Path(tmp) / "dotfiles" / "settings.json"
        real_f.parent.mkdir()
        real_f.write_text("{}", encoding="utf-8")
        link = pathlib.Path(tmp) / "settings.json"
        link.symlink_to(real_f)
        clients._write(link, '{"a": 1}')
        check("clients: writing a symlinked settings file keeps the link", link.is_symlink() and json.loads(real_f.read_text(encoding="utf-8")) == {"a": 1})

# set_focus is not a new plan (a new `updated` resets the player's place in the waypoints)
with tempfile.TemporaryDirectory() as tmp, mock.patch.object(game, "NOTES", pathlib.Path(tmp) / "Plan.lua"):
    game.write_plan({"updated": "plan-1", "waypoints": [{"title": "a", "zone": "Duskwood", "x": 1, "y": 1, "travel": True}]})
    server.set_focus(map="nearby")
    p = game.read_plan()
    check("set_focus keeps the plan's stamp", p["updated"] == "plan-1" and p["focus"] == {"map": "nearby"}, p)
    with mock.patch.object(server.bnet, "available", return_value=True), \
         mock.patch.object(server.bnet, "check_waypoints", side_effect=RuntimeError("Blizzard API 401")), \
         mock.patch.object(server.everlook, "check_waypoints", return_value=[]), mock.patch.object(server, "_undecided", return_value=[]):
        out = server.set_plan("hi", [{"title": "b", "zone": "Duskwood", "x": 2, "y": 2, "travel": True}])
    check("set_plan: Battle.net error still writes the plan", "Plan written" in out and "401" in out and game.read_plan()["message"] == "hi", out)

# lore for the plan's quests: kept between plans, short, plain text, capped
with tempfile.TemporaryDirectory() as tmp, mock.patch.object(game, "NOTES", pathlib.Path(tmp) / "Plan.lua"), \
     mock.patch.object(server.bnet, "available", return_value=False), mock.patch.object(server.everlook, "check_waypoints", return_value=[]), \
     mock.patch.object(server, "_undecided", return_value=[]):
    step = [{"title": "b", "zone": "Duskwood", "x": 2, "y": 2, "travel": True}]
    server.set_plan("one", step, lore={"57": "The watch\nstands |cffalone."})
    server.set_plan("two", step, lore={"58": "Second."})
    p = game.read_plan()
    check("plan lore: kept when a new plan adds more, newlines and colour codes gone", p["lore"] == {57: "The watch stands cffalone.", 58: "Second."}, p["lore"])
    server.set_focus(map="nearby")
    check("plan lore: survives a focus change", set(game.read_plan()["lore"]) == {57, 58})
    with contextlib.suppress(ValueError):
        server.set_plan("three", step, lore={"59": "x" * 401})
    check("plan lore: too long is refused, the old plan stays", game.read_plan()["message"] == "two")
    server.set_plan("four", step, keep_existing_lists=False)
    check("plan lore: dropped with the other lists", game.read_plan()["lore"] == {})
check("plan lore: the newest are kept", list(game.validate_lore(dict.fromkeys(range(100), "t"))) == list(range(40, 100)))

# levels where no zone has three solo quests: say so, and which dungeon fits
from wowguide_mcp import db as _db  # noqa: E402

dung = _db.dungeons_for({"level": 50, "faction": "A"})
check("dungeons for a level", any(d.startswith("Maraudon") for d in dung) and _db.dungeons_for({"level": 13, "faction": "A"}) == [], dung)
with mock.patch.object(server, "_who", return_value={"level": 50, "faction": "A"}), mock.patch.object(_db, "zone_overview", return_value=[]):
    got = server.recommend_zones()
check("recommend_zones: thin levels suggest a dungeon", "Maraudon" in got.get("note", ""), got)

# the tools as commands (tools/guide.py), for AI apps that can't reach the MCP server
import io  # noqa: E402

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))
import guide  # noqa: E402

check("guide: name=value, numbers as numbers", guide.arguments(["query=linen cloth", "limit=3"]) == {"query": "linen cloth", "limit": 3})
with contextlib.redirect_stdout(io.StringIO()) as buf:
    rc = [guide.main(["lookup", "query=linen cloth"]), guide.main(["nope"]), guide.main(["lookup", "wrong=1"])]
check("guide: answers, and says what's wrong instead of crashing", rc == [0, 1, 1] and "2589" in buf.getvalue() and "No tool called" in buf.getvalue(), rc)

# the game cache reader (tools/check_cache.py) on a made-up file
import struct  # noqa: E402

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))
import check_cache  # noqa: E402

wdb = b"BOMW" + struct.pack("<5I", 71346, 0, 0, 0, 0) + b"".join(
    struct.pack("<II", i, len(t)) + t for i, t in ((1, b"\x01\x02Old Man\x00"), (2, b"\x01New Name\x00"), (3, b"Nobody\x00"))) + struct.pack("<II", 0, 0)
check("cache: build, same, different and unknown names", check_cache.build(wdb) == 71346
      and check_cache.compare(wdb, {1: "Old Man", 2: "Other"}.get) == (1, [(2, "Other", "New Name")], 1), check_cache.compare(wdb, {1: "Old Man", 2: "Other"}.get))

# Battle.net trouble never costs the player their plan
with mock.patch.object(bnet, "quest", side_effect=OSError("network down")):
    errs, warns = bnet.check_waypoints([{"title": "x", "zone": "Duskwood", "x": 1, "y": 1, "pickup": 56}])
check("bnet: offline is a warning, not an error", errs == [] and "not verified" in warns[0], (errs, warns))
with mock.patch.object(bnet, "credentials", side_effect=RuntimeError("none")) as cred:
    bnet._available = None
    bnet.available()
    bnet.available()
    check("bnet: credentials looked up once per process", cred.call_count == 1)
    bnet._available = None
links = server.source_links("quest", [176])["176"]
check("links: Wowhead Forever page", links["wowhead"] == "https://www.wowhead.com/forever/quest=176")
check("links: EverlookDB page and markdown", links["everlookdb"].endswith("/quest/176") and links["everlookdb_markdown"].endswith(".md"))
check("links: objects only on Wowhead", list(everlook.links("object", 5)) == ["wowhead"])
guide = server.how_to_research()
check("research playbook: Forever checks and order", "/forever/" in guide and "search_forever_db" in guide and "Classic" in guide)
check("research playbook: listed with the others", "playbook_research.md" in server.list_research())
names = {t.name for t in asyncio.run(server.mcp.list_tools())}
check("companion offers only tools that exist", set(companion.PLAN_TOOLS) <= names, set(companion.PLAN_TOOLS) - names)
check("local models offered only tools that exist", set(local_ai.ASK_TOOLS) <= names, set(local_ai.ASK_TOOLS) - names)
check("instructions point at the research tools", all(t in server.INSTRUCTIONS for t in ("how_to_research", "search_forever_db", "everlook_search", "source_links")))

# ---------------------------------------------------------------- local models (Ollama, llama.cpp, OpenAI-style)
import http.server  # noqa: E402
import json  # noqa: E402
import threading  # noqa: E402

from wowguide_mcp import local_ai, web  # noqa: E402


class Fake(http.server.BaseHTTPRequestHandler):
    """Speaks just enough of both APIs. replies = assistant messages to hand out, requests = what arrived."""
    replies, requests, refuse = [], [], None

    def log_message(self, *a):
        pass

    def _send(self, code, data):
        raw = json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        self._send(200, {"models": [{"name": "nomic-embed-text"}, {"name": "qwen3:8b"}]} if self.path == "/api/tags"
                   else {"data": [{"id": "my.gguf"}]} if self.path == "/v1/models" else {})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        Fake.requests.append((self.path, body, dict(self.headers)))
        if Fake.refuse and Fake.refuse in body:
            return self._send(400, {"error": f"model does not support {'tools' if Fake.refuse == 'tools' else 'thinking'}"})
        msg = Fake.replies.pop(0)
        self._send(200, {"message": msg} if self.path == "/api/chat" else {"choices": [{"message": msg}]})


srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Fake)
threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = f"http://127.0.0.1:{srv.server_port}"
CHAR = {"character": "Test", "snapshot": {"class": "PRIEST", "race": "Human", "faction": "Alliance", "level": 23, "zone": "Scarlet Raven Tavern",
        "mapID": 1431, "x": 74, "y": 45, "xp": 0, "xpMax": 29400, "profile": {"completed": []}, "professions": {"First Aid": {"rank": 34}},
        "quests": [{"id": 56, "title": "The Night Watch", "complete": False}, {"id": 165, "title": "The Hermit", "complete": True}]}}
with tempfile.TemporaryDirectory() as tmp, mock.patch.object(game, "load_character", return_value=CHAR), \
     mock.patch.object(game, "NOTES", pathlib.Path(tmp) / "Plan.lua"), mock.patch.object(server.bnet, "available", return_value=False), \
     mock.patch.object(server.everlook, "check_waypoints", return_value=[]), \
     mock.patch.object(wowpaths, "data_dir", return_value=pathlib.Path(tmp)), \
     mock.patch.dict(os.environ, {k: v for k, v in os.environ.items() if not k.startswith("ROB_")}, clear=True):
    cand = local_ai.candidates(CHAR)
    check("local: quest log and nearby quests offered", cand[56]["need"] == ["do", "turnin"] and cand[165]["need"] == ["turnin"] and 163 in cand, list(cand))
    check("local: every offered quest has known places", all(q["end"] and (q["spot"] or "do" not in q["need"]) for q in cand.values()))
    check("local: item-started quests aren't offered", not {79362, 96137} & set(cand))
    from wowguide_mcp import db as _db
    warned = _db.dungeon_steps([{"pickup": [377, 56]}, {"done": 377}, {"turnin": 377}, {"pickup": 389}])
    check("set_plan warns about dungeon quests, not turn-ins or errands", len(warned) == 2 and all("377" in w for w in warned), warned)
    # stacking and pacing
    from wowguide_mcp import route
    W = dict(_db.who("Test"), xp=0, xpMax=29400)
    at = lambda q, k: {x: _db.quest_summary(q)[k][x] for x in ("zone", "x", "y")}  # noqa: E731
    take = lambda q: dict(at(q, "start"), pickup=q)  # noqa: E731
    back = lambda q: dict(at(q, "end"), turnin=q)  # noqa: E731
    spot = lambda q, d=0: {**{x: _db.objective_spot(q)[x] for x in ("zone", "x", "y")}, "done": q, "x": _db.objective_spot(q)["x"] + d}  # noqa: E731
    bad = [take(56), spot(56), back(56), take(90), spot(90), back(90)]
    r = route.problems(bad, W)
    check("route: second trip for a quest that was there the first time", any("90" in x and "step 1 already" in x for x in r), r)
    check("route: follow-up quest is a fair second trip", not route.problems([take(56), spot(56), back(56), take(57), spot(57), back(57)], dict(W, level=24)),
          route.problems([take(56), spot(56), back(56), take(57), spot(57), back(57)], dict(W, level=24)))
    r = route.problems([take(56), take(90), spot(56), spot(90), dict(spot(56, 1), done=101), back(56)], dict(W, in_log=[101]))
    check("route: same area twice", any("101" in x and "one trip" in x for x in r), r)
    r = route.problems([take(57)], dict(W, level=19))
    check("route: too high for the player", len(r) == 1 and "Too hard alone" in r[0], r)
    r = route.problems([take(57)], dict(W, level=17))
    check("route: can't be picked up yet", len(r) == 1 and "before level 18" in r[0], r)
    r = route.problems([take(56), spot(56), back(56), take(57)], dict(W, level=23, xp=29000))
    check("route: levels gained on the way count", not r, r)
    t2 = route.tidy([take(56), spot(56), take(90), spot(90), dict(spot(56, 1), done=101), back(56), back(90)])
    check("route: tidy makes it one trip", [next(iter([k for k in ("pickup", "done", "turnin") if k in x])) + str(x.get("pickup") or x.get("done") or x.get("turnin"))
          for x in t2] == ["pickup56", "pickup90", "done56", "done101", "done90", "turnin56", "turnin90"], t2)
    server.set_plan(message="m", waypoints=[dict(take(56), title='x')], skip_quests={"56": "no", "90": "no"})
    check("set_plan: a quest in the plan is no longer skipped", set(map(int, game.read_plan()["skip_quests"])) == {90}, game.read_plan()["skip_quests"])
    (pathlib.Path(tmp) / "Plan.lua").unlink()
    b = local_ai.brief(CHAR, cand)
    check("local: briefing is short and names the zone", len(b) < 9000 and "in Duskwood" in b, len(b))
    adv = server.coach_advice()
    check("coach: camping not unlocked -> The Great Outdoors, with where", any("The Great Outdoors" in t and "Elwynn" in t for t in adv["camping"]), adv)
    check("coach: no colour codes reach the AI", not any("|c" in t for t in adv["camping"] + adv["professions"]))
    check("coach: two free profession slots", any("2 free profession slots" in t for t in adv["professions"]), adv["professions"])
    check("coach: class milestones reach the AI, without colour codes", "class" in adv and not any("|c" in t for t in adv["class"]), adv.get("class"))
    check("local: briefing carries the camping unlock as due", "ALSO DUE" in b and "The Great Outdoors" in b, b[-400:])
    wps, bad = local_ai.build_waypoints([{"quest": 163, "action": "turnin", "note": "x"}, {"quest": 56, "action": "do", "note": ""},
                                         {"quest": 999999, "action": "do", "note": ""}, {"quest": 56, "action": "do", "note": ""}], cand)
    conds = [next(k for k in ("pickup", "done", "turnin") if k in x) for x in wps]
    check("local: missing steps added, repeats and unknown quests dropped", conds == ["pickup", "turnin", "done", "turnin"] and len(bad) == 1, wps)
    check("local: coordinates are ours", (wps[0]["x"], wps[0]["y"]) == (cand[163]["start"]["x"], cand[163]["start"]["y"]))
    game.validate_waypoints([dict(x) for x in wps])

    good = json.dumps({"steps": [{"quest": 56, "action": "do", "note": "One at a time."}, {"quest": 165, "action": "turnin", "note": ""}],
                       "message": "Skeletons first.", "tips": ["Drink up."]})
    for kind, path in (("ollama", "/api/chat"), ("llamacpp", "/v1/chat/completions"), ("local", "/v1/chat/completions")):
        Fake.requests.clear()
        Fake.replies[:] = [{"role": "assistant", "content": '{"steps": [{"quest": 1234567, "action": "do", "note": ""}], "message": "", "tips": []}'},
                           {"role": "assistant", "content": "<think>hmm {</think>" + good}]
        m = local_ai.Model(local_ai.settings(kind, URL + "/v1"))
        said = local_ai.plan(m, CHAR)
        p, (got, body, _) = game.read_plan(), Fake.requests[0]
        check(f"{kind}: bad answer retried, then the plan is written", said == "Skeletons first." and len(Fake.requests) == 2
              and [x.get("done") or x.get("turnin") for x in p["waypoints"]] == [56, 165, 56], p["waypoints"])
        check(f"{kind}: right endpoint, answer format enforced", got == path and (body.get("format") == local_ai.PLAN_SCHEMA if kind == "ollama"
              else body["response_format"]["schema"] == body["response_format"]["json_schema"]["schema"] == local_ai.PLAN_SCHEMA), got)
        if kind == "ollama":
            check("ollama: context size set, embedding model not picked", body["options"]["num_ctx"] == 8192 and body["model"] == "qwen3:8b")
        Fake.requests.clear()
        args = {"query": "innkeeper"}
        Fake.replies[:] = [{"role": "assistant", "content": "", "tool_calls": [{"id": "a", "function": {
                            "name": "find_npc_service", "arguments": args if kind == "ollama" else json.dumps(args)}}]},
                           {"role": "assistant", "content": "", "tool_calls": [{"id": "b", "function": {"name": "set_plan", "arguments": {}}}]},
                           {"role": "assistant", "content": "Innkeeper Trelayne, in Darkshire."}]
        ans = local_ai.ask(m, "where is the inn?", CHAR)
        tool = Fake.requests[1][1]["messages"][-1]
        check(f"{kind}: question answered with a real lookup", "Trelayne" in ans and tool["role"] == "tool" and "Trelayne" in tool["content"], tool)
        check(f"{kind}: can't use tools it wasn't given", "no such lookup" in Fake.requests[2][1]["messages"][-1]["content"])
    Fake.refuse = "tools"
    Fake.replies[:] = [{"role": "assistant", "content": "I couldn't verify that."}]
    check("model without tool support still answers", "verify" in local_ai.ask(m, "hi", CHAR))
    Fake.refuse = "think"
    Fake.replies[:] = [{"role": "assistant", "content": '{"ok": true}'}]
    check("ollama model that can't switch off thinking works", local_ai.test(local_ai.Model(local_ai.settings("ollama", URL))) == "qwen3:8b")
    Fake.refuse = None
    Fake.replies[:] = [{"role": "assistant", "content": "I like turtles"}] * 2
    before = game.read_plan()
    try:
        local_ai.plan(m, CHAR)
        check("nonsense never replaces the plan", False)
    except local_ai.LocalAIError:
        check("nonsense never replaces the plan", game.read_plan() == before)
    wowpaths.remember(pathlib.Path(tmp) / "wow")
    wowpaths.remember_ai({"backend": "ollama", "model": "m1", "url": None})
    check("saved AI choice is used and keeps the game folder", companion.pick_backend(None) == "ollama"
          and local_ai.settings("ollama")["model"] == "m1" and wowpaths._config()["wow_dir"])
    check("another backend ignores that model", local_ai.settings("llamacpp")["model"] is None)
    srv.shutdown()
    srv.server_close()
    try:
        local_ai.Model(local_ai.settings("ollama", URL)).models()
        check("server not running: clear message", False)
    except local_ai.LocalAIError as e:
        check("server not running: clear message", "isn't running" in str(e) and "ollama serve" in str(e), e)

# the OpenAI backend must not need anything that isn't installed
with mock.patch.dict(os.environ, {"OPENAI_API_KEY": "test"}), mock.patch.object(web, "call", return_value=(200, json.dumps(
        {"id": "r", "output": [{"type": "message", "content": [{"type": "output_text", "text": "done"}]}]}))):
    check("openai backend runs", companion.run_openai("x", "y") == "done")

# subscription AI apps: the companion builds the right command and never needs an API key
check("every non-local backend has a runner", all(b in companion.RUNNERS for b in companion.BACKENDS if b not in local_ai.URLS))
seen = []


def fake_run(cmd, **kw):
    seen.append((cmd, kw.get("input")))
    if "-o" in cmd:
        pathlib.Path(cmd[cmd.index("-o") + 1]).write_text("codex done", encoding="utf-8")
    return subprocess.CompletedProcess(cmd, 0, stdout="cli done", stderr="")


with tempfile.TemporaryDirectory() as tmp, mock.patch.object(wowpaths, "data_dir", return_value=pathlib.Path(tmp) / "data"), \
     mock.patch.object(companion.shutil, "which", side_effect=lambda n: f"/bin/{n}"), \
     mock.patch.object(companion.clients, "status", return_value="connected"), \
     mock.patch.object(companion.subprocess, "run", side_effect=fake_run):
    check("codex: answer read from -o file", companion.run_codex("plan", "rules") == "codex done")
    cmd, stdin = seen[-1]
    check("codex: exec, read-only sandbox, prompt on stdin", cmd[1] == "exec" and "read-only" in cmd and cmd[-1] == "-" and "rules" in stdin and "plan" in stdin, cmd)
    check("gemini: only our MCP server offered, prompt on stdin", companion.run_gemini("plan\nline 2", "rules") == "cli done"
          and clients.NAME in seen[-1][0] and "line 2" in seen[-1][1] and not any("\n" in x for x in seen[-1][0]), seen[-1])
    check("grok: headless -p run", companion.run_grok("plan", "rules") == "cli done" and seen[-1][0][1] == "-p")
    check("claude: prompt on stdin, instructions from a file", companion.run_claude("plan | <x>\nline 2", "rules\nmore") == "cli done"
          and "line 2" in seen[-1][1] and not any("\n" in x or "|" in x for x in seen[-1][0])
          and (companion.workdir() / "instructions.md").read_text(encoding="utf-8") == "rules\nmore", seen[-1][0])
    work = companion.workdir()
    check("companion: works in its own data folder, not a shared /tmp name", work == pathlib.Path(tmp) / "data" / "companion"
          and (os.name == "nt" or (work.stat().st_mode & 0o777) == 0o700), oct(work.stat().st_mode))
with mock.patch.object(companion.shutil, "which", side_effect=lambda n: f"/bin/{n}"), \
     mock.patch.object(companion.clients, "status", return_value="not connected"):
    try:
        companion.run_codex("plan", "rules")
        check("codex not connected: says how to connect", False)
    except RuntimeError as e:
        check("codex not connected: says how to connect", "--connect codex" in str(e), e)
with mock.patch.dict(os.environ, {"OPENAI_API_KEY": "k"}), mock.patch.object(wowpaths, "ai_choice", return_value={}), \
     mock.patch.object(companion.shutil, "which", side_effect=lambda n: "/bin/gemini" if n == "gemini" else None), \
     mock.patch.object(companion.clients, "status", return_value="connected"), \
     mock.patch.object(companion.local_ai, "running", return_value=None):
    os.environ.pop("ROB_AI", None)
    check("auto-pick prefers a signed-in app over an API key", companion.pick_backend(None) == "gemini")

import copy  # noqa: E402

from wowguide_mcp import coach  # noqa: E402

# grouping: party in get_character, the party coach for the AI, kill quests weighted up when grouped
check("party: kill quest weighted up only when grouped", coach.quest_score({"xp": 1000, "kind": "kill"}, 2) == 1000 * coach.PARTY_KILL_BONUS
      and coach.quest_score({"xp": 1000, "kind": "kill"}, 1) == 1000 and coach.quest_score({"xp": 1100, "kind": "collect"}, 3) == 1100)
check("party: modest bonus (a much better collect quest still wins)", 1.0 < coach.PARTY_KILL_BONUS <= 1.25
      and coach.quest_score({"xp": 1500, "kind": "collect"}, 2) > coach.quest_score({"xp": 1000, "kind": "kill"}, 2))
check("party: old snapshot without party -> None, size 1", coach.party_summary({"level": 10}) is None and coach.party_size({}) == 1)
check("party: solo snapshot (empty Lua table) -> no members, no note",
      coach.party_summary({"level": 10, "party": {"size": 1, "raid": False, "members": {}}}) == {"size": 1, "raid": False, "members": [], "level_gap": 0})
GROUPED = copy.deepcopy(CHAR)
GROUPED["snapshot"]["party"] = {"size": 3, "raid": False, "members": [{"level": 35, "class": "MAGE"}, {"level": 22, "class": "ROGUE"}]}
GROUPED["selftest"] = None
ps = coach.party_summary(GROUPED["snapshot"])
check("party: summary has levels, classes, widest gap and the note", ps["size"] == 3 and ps["level_gap"] == 12
      and [m["class"] for m in ps["members"]] == ["MAGE", "ROGUE"] and "12 levels above" in ps["note"] and "kill" in ps["note"], ps)
with tempfile.TemporaryDirectory() as tmp, mock.patch.object(game, "load_character", side_effect=lambda *a, **k: copy.deepcopy(GROUPED)), \
     mock.patch.object(game, "NOTES", pathlib.Path(tmp) / "Plan.lua"), mock.patch.object(wowpaths, "data_dir", return_value=pathlib.Path(tmp)):
    got = server.get_character()["snapshot"]["party"]
    check("party: get_character exposes the party summary", got["size"] == 3 and got["level_gap"] == 12 and "note" in got, got)
    adv = server.coach_advice()
    check("party: coach_advice carries the in-game party lines", any("kill objectives count for everyone" in t for t in adv.get("party", []))
          and any("more than 12 levels above" in t for t in adv["party"]), adv.get("party"))
    with mock.patch.object(coach, "quest_score", wraps=coach.quest_score) as spy:
        cand = local_ai.candidates(GROUPED)
    check("party: local AI ranks quests with the party size", spy.called and all(c.args[1] == 3 for c in spy.call_args_list), spy.call_args_list[:2])
    check("party: local AI briefing says it's grouped", "In a party of 3" in local_ai.brief(GROUPED, cand))

# ---------------------------------------------------------------------------------- travel_plan
from wowguide_mcp import travel  # noqa: E402

RECTS = [{"m": 1431, "c": 0, "x1": 0, "y1": 0, "x2": -2000, "y2": -2000},       # Duskwood, 2000 yd square
         {"m": 1429, "c": 0, "x1": 2000, "y1": 0, "x2": 0, "y2": -2000},        # Elwynn, north of it
         {"m": 1457, "c": 1, "x1": 0, "y1": 0, "x2": -1000, "y2": -1000}]       # Darnassus, other continent
TRAVELER = copy.deepcopy(CHAR)
TRAVELER["snapshot"]["time"] = 1000
TRAVELER["selftest"] = None
TRAVELER["snapshot"]["profile"] = {"completed": [], "logistics": {"travel": {
    "here": {"c": 0, "x": -200, "y": -200}, "speed": 7, "mounted": False, "at": 1000,
    "nodes": [{"id": 1, "n": "Darkshire", "c": 0, "x": -250, "y": -250, "zone": "Duskwood", "mx": 12.5, "my": 12.5},
              {"id": 2, "n": "Far Node", "c": 0, "x": -1750, "y": -1750, "zone": "Duskwood", "mx": 87.5, "my": 87.5}],
    "bind": {"n": "Far Inn", "c": 0, "x": -1790, "y": -1790, "how": "innkeeper", "zone": "Duskwood"},
    "hasHearth": True, "hearthCooldown": 600, "rects": RECTS}}}
W = {"class": "PRIEST", "race": "Human", "faction": "A", "level": 23, "completed": [], "in_log": [56, 165]}
snap = TRAVELER["snapshot"]
A = travel.assumptions()
p = travel.plan(snap, W, "Duskwood", 90, 90, now=1300)
check("travel_plan: far trip flies between the known nodes nearest each end", p["best"]["how"] == "flight"
      and p["best"]["from"]["n"] == "Darkshire" and p["best"]["to"]["n"] == "Far Node" and abs(p["yards"] - 2263) <= 1 and p["saves_minutes"] > 2, p["best"])
hearth = next(o for o in p["options"] if o["how"] == "hearth")
check("travel_plan: hearthstone cooldown counted down since the sync, not picked", hearth["ready"] is False
      and hearth["cooldown_minutes"] == 5.0 and p["hearth"]["cooldown_minutes"] == 5.0 and any("ready in 5 min" in ln for ln in p["lines"]), hearth)
check("travel_plan: the game's own wording, no colour codes", p["lines"] and p["lines"][0].startswith("2263 yards") and not any("|c" in ln for ln in p["lines"]), p["lines"])
p2 = travel.plan(snap, W, "Duskwood", 90, 90, now=2000)
check("travel_plan: hearthstone ready and the inn is at the target -> hearth", p2["best"]["how"] == "hearth" and p2["best"]["inn"]["n"] == "Far Inn"
      and p2["best"]["minutes"] < 1, p2["best"])
fly_s = (50 * 2 ** 0.5) / A["walk"] + A["flyOverhead"] + (1500 * 2 ** 0.5) * A["flyDetour"] / A["fly"] + (50 * 2 ** 0.5) / A["walk"]
check("travel_plan: same numbers as the Lua (L.TRAVEL)", abs(p["best"]["minutes"] - round(fly_s / 60, 1)) < 1e-9 and A["walk"] == 7 and A["fly"] == 32, (p["best"], fly_s))
arch = (pathlib.Path(__file__).resolve().parents[1] / "docs" / "ARCHITECTURE.md").read_text(encoding="utf-8")
check("travel assumptions documented as coded", f"| {A['walk']} yd/s |" in arch and f"{A['fly']} yd/s along the straight line x {A['flyDetour']}" in arch
      and f"plus {A['flyOverhead']} s" in arch and f"{A['hearthCast']} s cast + {A['hearthLoad']} s loading" in arch)
bare = copy.deepcopy(snap)
bare["profile"]["logistics"]["travel"]["nodes"] = {}
p3 = travel.plan(bare, W, "Duskwood", 90, 90, now=1300)
check("travel_plan: no flight paths known -> run there, and it says so", p3["best"]["how"] == "ground" and p3["no_flight_paths_known_there"]
      and abs(p3["best"]["minutes"] - round(2263 / 7 / 60, 1)) <= 0.1, p3["best"])
p4 = travel.plan(snap, W, "Darnassus", 50, 50, now=2000)
check("travel_plan: another continent, inn not there -> no timed way, says no boat times", p4["other_continent"] and p4["best"] is None
      and "another continent" in p4["lines"][0], p4)
check("travel_plan: another continent with nothing timed says why (inn not there)", p4["why_not_timed"] == "your Hearthstone's inn isn't on that continent"
      and p4["hearth_unavailable"] == "elsewhere" and p4["why_not_timed"] in p4["lines"][0], p4)
named = copy.deepcopy(snap)
named["profile"]["logistics"]["travel"]["bind"] = {"n": "Far Inn"}
check("travel_plan: inn known by name only", travel.plan(named, W, "Duskwood", 90, 90, now=2000)["inn_known_by_name_only"] is True)
q56 = travel.plan(snap, W, quest_id=56, now=1300)
q165 = travel.plan(snap, W, quest_id=165, now=1300)
q57 = travel.plan(snap, W, quest_id=57, now=1300)
check("travel_plan: quest in the log -> its camp for the level; complete -> turn-in; not taken -> giver",
      "objective" in q56["to"]["what"] and (q56["to"]["x"], q56["to"]["y"]) == (79.3, 70.5)
      and "turn-in" in q165["to"]["what"] and (q165["to"]["x"], q165["to"]["y"]) == (28.1, 31.5)
      and "quest giver" in q57["to"]["what"], (q56["to"], q165["to"], q57["to"]))
for bad, why in ((dict(snap, profile={"completed": []}), "no travel data"), ):
    try:
        travel.plan(bad, W, "Duskwood", 50, 50)
        check("travel_plan: old sync without travel data -> clear error", False)
    except ValueError as e:
        check("travel_plan: old sync without travel data -> clear error", why in str(e), e)
try:
    travel.plan(snap, W, "Westfall", 50, 50)
    check("travel_plan: zone without corners -> clear error", False)
except ValueError as e:
    check("travel_plan: zone without corners -> clear error", "No world position" in str(e), e)
check("travel_plan: registered and open to the companion and local AI", "travel_plan" in tools and "travel_plan" in companion.PLAN_TOOLS
      and "travel_plan" in local_ai.ASK_TOOLS)
with tempfile.TemporaryDirectory() as tmp, mock.patch.object(game, "load_character", side_effect=lambda *a, **k: copy.deepcopy(TRAVELER)), \
     mock.patch.object(game, "NOTES", pathlib.Path(tmp) / "Plan.lua"), mock.patch.object(wowpaths, "data_dir", return_value=pathlib.Path(tmp)):
    got = server.travel_plan(zone="Duskwood", x=90, y=90)
    check("travel_plan tool: answers for the synced character", got["best"] is not None and got["assumptions"]["walk"] == 7, got.get("best"))
    trav = server.get_character()["snapshot"]["profile"]["logistics"]["travel"]
    check("get_character: travel nodes and inn shown, zone corners summarised", trav["nodes"][0]["n"] == "Darkshire" and trav["bind"]["n"] == "Far Inn"
          and isinstance(trav["rects"], str) and "3 zones" in trav["rects"], trav.get("rects"))
# training budget: get_character's training and coach_advice's training lines, from the addon's own Trainer.lua
tr_none = coach.training_summary({"level": 14, "money": 3000, "class": "PRIEST"})
check("training: no trainer visit -> estimate, flagged, riding goal at 40", tr_none["now"]["estimate"] and "estimate" in tr_none["source"]
      and all(n["estimate"] for n in tr_none["next"]) and [n["level"] for n in tr_none["next"]] == [16, 18] and tr_none["riding"]["level"] == 40, tr_none)
check("training: no Riding rank synced -> riding goal flagged rank_unknown", tr_none["riding"].get("rank_unknown") is True, tr_none)
EST = coach._ns()[1].Trainer.ESTIMATE
tr_bought = coach.training_summary({"level": 20, "money": 100, "class": "PRIEST", "profile": {"training": {
    "seenAt": 5, "seenLevel": 20, "hidesUnavailable": False, "ridingRank": 0, "levels": []}}})
check("training: a visit with an empty list (all bought) counts as a visit, nothing due now", "class trainer list" in tr_bought["source"]
      and tr_bought["now"]["cost"] == 0 and not tr_bought["now"]["estimate"] and "rank_unknown" not in tr_bought["riding"], tr_bought)
adv_b = coach._texts(coach._ns()[1].Trainer.Advice(coach._training_ctx(*coach._ns(), {"level": 20, "money": 100, "class": "PRIEST",
                     "profile": {"training": {"seenAt": 5, "seenLevel": 20, "levels": []}}})))
check("training: coach says nothing new to train after buying everything", "Nothing new to train right now." in adv_b, adv_b)
tr_hid = coach.training_summary({"level": 16, "money": 100, "class": "PRIEST", "profile": {"training": {
    "seenAt": 5, "seenLevel": 14, "hidesUnavailable": True, "levels": [{"level": 14, "cost": 1200, "count": 1}]}}})
check("training: hidden filter, a level on -> that level's guess in now, flagged with its levels", tr_hid["now"]["estimate"]
      and tr_hid["now"]["cost"] == 1200 + EST[16] and tr_hid["now"]["estimate_cost"] == EST[16] and tr_hid["now"]["estimate_levels"] == [16, 16], tr_hid)
TRAINED = copy.deepcopy(CHAR)
TRAINED["selftest"] = None
TRAINED["snapshot"].update({"level": 14, "money": 1500, "class": "PRIEST"})
TRAINED["snapshot"]["profile"] = {"completed": [], "training": {"seenLevel": 14, "seenAt": 1000, "hidesUnavailable": False, "ridingRank": 0,
                                  "levels": [{"level": 14, "cost": 2000, "count": 2, "names": ["Renew (Rank 1)"]},
                                             {"level": 16, "cost": 2500, "count": 3}]}}
ts = coach.training_summary(TRAINED["snapshot"])
check("training: from the trainer list -> now, next, shortfall in copper and gold text",
      ts["now"] == {"cost": 2000, "count": 2, "gold": "20s", "estimate": False} and not ts["can_afford_now"] and ts["short_now"] == 500
      and ts["next"][0] == {"level": 16, "cost": 2500, "count": 3, "gold": "25s", "estimate": False} and ts["next"][1]["estimate"]
      and "level 14" in ts["source"] and ts["money_gold"] == "15s", ts)
with tempfile.TemporaryDirectory() as tmp, mock.patch.object(game, "load_character", side_effect=lambda *a, **k: copy.deepcopy(TRAINED)), \
     mock.patch.object(game, "NOTES", pathlib.Path(tmp) / "Plan.lua"), mock.patch.object(wowpaths, "data_dir", return_value=pathlib.Path(tmp)):
    got = server.get_character()["snapshot"]
    check("training: get_character answers 'can I afford training?'", got["training"]["short_now"] == 500 and got["training"]["can_afford_now"] is False
          and "training" not in (got.get("profile") or {}), got.get("training"))
    adv = server.coach_advice()
    tl = adv.get("training", [])
    check("training: coach_advice carries the /rob train lines, no colour codes", any("Trainable now: 2 spells, about 20s" in t for t in tl)
          and any("5s short" in t for t in tl) and any("Riding at 40" in t for t in tl) and not any("|c" in t for t in tl), tl)

# --- edge cases for the Lua writers / readers and the bar validators (game.py) ---
_rt = game._runtime()
_nasty = ['plain', 'quote " and \\ backslash', 'line\nbreak', 'tab\tbell\x07nul\x00end', '\x01' + '5 digit after escape',
          ']] long bracket [[', 'unicode caf\u00e9 \u2028 sep', '-- not a comment', 'del\x7f']
_back = [_rt.eval(game.lua_str(t)) for t in _nasty]
check("cover: lua_str round-trips through Lua 5.1 (quotes, controls, digits after escapes, unicode)", _back == _nasty,
      [(a, b) for a, b in zip(_nasty, _back, strict=True) if a != b])
check("cover: lua_str drops \\r and never emits a raw control character",
      _rt.eval(game.lua_str("a\rb")) == "ab" and not game._CTRL.search(game.lua_str("x\x01\n\r\x1fy")))
_cm = game.lua_comment("why\ros.execute('x')\n  more\x00")
check("cover: lua_comment leaves no control characters, so a reason can't become code",
      not game._CTRL.search(_cm) and _cm == "why os.execute('x') more", _cm)
with tempfile.TemporaryDirectory() as _tmp:
    _sv = pathlib.Path(_tmp) / "sv.lua"
    _sv.write_text("A = { 1, 2, 3 }\nB = {}\nC = { [1] = 'x', [3] = 'y' }\nD = { n = 1, [2] = 'z' }\nE = os ~= nil or io ~= nil or print ~= nil\n",
                   encoding="utf-8")
    _g = game.load_saved_vars(_sv)
    check("cover: load_saved_vars runs with no os/io/print in reach", _g.get("E") is False, _g.get("E"))
    check("cover: lua_to_py: sequence -> list, sparse / mixed -> dict with int keys",
          _g["A"] == [1, 2, 3] and _g["C"] == {1: "x", 3: "y"} and _g["D"] == {"n": 1, 2: "z"}, _g)
    check("cover: lua_to_py: an empty table is an empty dict or list (falsy either way)", _g["B"] in ({}, []) and not _g["B"], _g["B"])
    _sv.write_text("os.execute('echo hi')\n", encoding="utf-8")
    try:
        game.load_saved_vars(_sv)
        check("cover: load_saved_vars: a file calling os.execute fails instead of running it", False)
    except Exception:  # noqa: BLE001
        check("cover: load_saved_vars: a file calling os.execute fails instead of running it", True)


def _raises(fn, *a):
    try:
        fn(*a)
    except ValueError as e:
        return str(e)
    return None


check("cover: validate_bars: slot out of range, both or neither of spell/macro -> clear errors",
      "1-180" in (_raises(game.validate_bars, [{"slot": 0, "spell": "x"}]) or "")
      and "1-180" in (_raises(game.validate_bars, [{"slot": 181, "spell": "x"}]) or "")
      and "exactly one" in (_raises(game.validate_bars, [{"slot": 1, "spell": "a", "macro": "b"}]) or "")
      and "exactly one" in (_raises(game.validate_bars, [{"slot": 1}]) or ""))
check("cover: validate_bars: missing or non-number slot -> the same clear ValueError, not KeyError",
      all("1-180" in (_raises(game.validate_bars, [b]) or "") for b in ({"spell": "x"}, {"slot": "abc", "spell": "x"}, {"slot": None, "spell": "x"})))
check("cover: validate_bars: keeps only known keys, replace only when true, slot from a string",
      game.validate_bars([{"slot": "12", "spell": "Smite", "replace": False, "junk": 1}, {"slot": 13, "macro": "M", "replace": 1}])
      == [{"slot": 12, "spell": "Smite"}, {"slot": 13, "macro": "M", "replace": True}])
check("cover: validate_macros: empty / long name, empty / long body -> clear errors, 16 and 255 chars allowed",
      _raises(game.validate_macros, [{"name": "", "body": "x"}]) and _raises(game.validate_macros, [{"name": "x" * 17, "body": "x"}])
      and _raises(game.validate_macros, [{"name": "m", "body": ""}]) and _raises(game.validate_macros, [{"name": "m", "body": "x" * 256}])
      and game.validate_macros([{"name": "x" * 16, "body": "y" * 255, "icon": 134400}]) == [{"name": "x" * 16, "body": "y" * 255, "icon": "134400"}])
# Docs can't drift: every /rob subcommand in Commands.lua and every MCP tool must be in README.md,
# and README's command table names no subcommand that doesn't exist.
_root = pathlib.Path(__file__).resolve().parent.parent
_readme = (_root / "README.md").read_text(encoding="utf-8")
_cmds_lua = (_root / "RidersOfBrohan" / "Modules" / "Commands.lua").read_text(encoding="utf-8")
_subs = set(re.findall(r'cmd == "([a-z]+)"', _cmds_lua))
_aliases = {"help", "camping", "profs", "professions", "training", "trainer", "group", "test", "fp", "on", "off"}
_readme_cmds = set(re.findall(r"/rob ([a-z]+)", _readme))
check("docs: every /rob subcommand is in README.md", not (_subs - _aliases - _readme_cmds), sorted(_subs - _aliases - _readme_cmds))
_cmd_table = _readme[_readme.index("## Commands"):_readme.index("## Make it better")]
_ghost = set(re.findall(r"/rob ([a-z]+)", _cmd_table)) - _subs
check("docs: README's command table names no missing /rob command", not _ghost, sorted(_ghost))
_missing_tools = sorted(t for t in tools if f"`{t}`" not in _readme)
check("docs: every MCP tool is in README.md", not _missing_tools, _missing_tools)
_agents = (_root / "AGENTS.md").read_text(encoding="utf-8")
_missing_agents = sorted(t for t in tools if f"`{t}`" not in _agents)
check("docs: every MCP tool is in AGENTS.md", not _missing_agents, _missing_agents)
_tool_table = _readme[_readme.index("## MCP tools"):_readme.index("## Commands")]
_first_cells = re.findall(r"^\| ([^|]+) \|", _tool_table, re.M)
_stale = sorted({t for c in _first_cells for t in re.findall(r"`([a-z_]+)`", c)} - tools)
check("docs: README's tool table names no missing tool", not _stale, _stale)
_arch = (_root / "docs" / "ARCHITECTURE.md").read_text(encoding="utf-8")
_toc = (_root / "RidersOfBrohan" / "RidersOfBrohan.toc").read_text(encoding="utf-8")
_mods = set(re.findall(r"^Modules[\\/](\w+)\.lua", _toc, re.M))
_files = {f.stem for f in (_root / "RidersOfBrohan" / "Modules").glob("*.lua")}
check("docs: toc lists every file in Modules/", _mods == _files, sorted(_mods ^ _files))
_py = {f.stem for f in (_root / "mcp" / "wowguide_mcp").glob("*.py")} - {"__init__"}
_no_arch = sorted(n for n in _mods | _py if not re.search(rf"\b{n}\b", _arch))
check("docs: ARCHITECTURE.md names every module and mcp file", not _no_arch, _no_arch)

print()
print(f"{failed} failed" if failed else "All MCP tests passed.")
sys.exit(1 if failed else 0)
