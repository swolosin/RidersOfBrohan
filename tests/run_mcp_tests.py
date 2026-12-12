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

# plan focus validation
check("focus validated", game.validate_focus({"map": "focus", "gather": 1, "min_xp_pct": 100}) == {"map": "focus", "gather": True, "min_xp_pct": 25.0})
try:
    game.validate_focus({"map": "busy"})
    check("bad focus refused", False)
except ValueError:
    check("bad focus refused", True)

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
        check("clients: backup of the original", json.loads(cd_path.with_name(cd_path.name + ".bak").read_text(encoding="utf-8"))["theme"] == "dark")
        check("clients: second run changes nothing", "already connected" in clients.connect(cd))
        check("clients: status says connected", clients.status(cd) == "connected" or not cd.installed())
        clients.disconnect(cd)
        data = json.loads(cd_path.read_text(encoding="utf-8"))
        check("clients: disconnect removes only ours", "wow-forever-guide" not in data["mcpServers"] and "other" in data["mcpServers"])
        cd_path.write_text("{ not json", encoding="utf-8")
        check("clients: broken settings file left alone", "left" in clients.connect(cd) and cd_path.read_text(encoding="utf-8") == "{ not json")

        # entry shapes each app asks for
        check("clients: Copilot entry typed stdio with tools", (lambda e: e["type"] == "stdio" and e["tools"] == ["*"])(clients.entry(clients.BY_ID["copilot"])))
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


with mock.patch.object(companion.shutil, "which", side_effect=lambda n: f"/bin/{n}"), \
     mock.patch.object(companion.clients, "status", return_value="connected"), \
     mock.patch.object(companion.subprocess, "run", side_effect=fake_run):
    check("codex: answer read from -o file", companion.run_codex("plan", "rules") == "codex done")
    cmd, stdin = seen[-1]
    check("codex: exec, read-only sandbox, prompt on stdin", cmd[1] == "exec" and "read-only" in cmd and cmd[-1] == "-" and "rules" in stdin and "plan" in stdin, cmd)
    check("gemini: only our MCP server offered", companion.run_gemini("plan", "rules") == "cli done" and clients.NAME in seen[-1][0], seen[-1][0])
    check("grok: headless -p run", companion.run_grok("plan", "rules") == "cli done" and seen[-1][0][1] == "-p")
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

print()
print(f"{failed} failed" if failed else "All MCP tests passed.")
sys.exit(1 if failed else 0)
