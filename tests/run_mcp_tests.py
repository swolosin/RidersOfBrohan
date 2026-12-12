"""MCP server checks on the baked data (no game, no synced character needed).

    uv run --directory mcp python ../tests/run_mcp_tests.py
"""
import asyncio
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "mcp"))
os.environ.setdefault("CG_DB_DIR", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "RidersOfBrohan_Data"))

from wowguide_mcp import db, game, server  # noqa: E402

failed = 0


def check(name, cond, detail=""):
    global failed
    print(("ok   " if cond else "FAIL ") + name + ("" if cond or detail == "" else f"  -> {detail}"))
    failed += 0 if cond else 1


# tools registered and exposed to the companion
tools = {t.name for t in asyncio.run(server.mcp.list_tools())}
for t in ("available_quests", "quest_details", "find_npc_service", "profession_plan", "gathering_spots", "set_focus",
          "get_character", "set_plan"):
    check(f"tool {t} registered", t in tools)
from wowguide_mcp import companion  # noqa: E402
check("every companion tool exists on the server",
      all(t in tools for t in companion.PLAN_TOOLS), [t for t in companion.PLAN_TOOLS if t not in tools])

# data lookups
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
    with mock.patch.dict(os.environ, {"WOW_FOREVER_DIR": str(home / "W")}):
        check("env override accepts the root folder", wowpaths.find_wow() == home / "W" / "_forever_")

    # full install into a fake game folder, isolated from the real config
    wow = home / "World of Warcraft" / "_forever_"
    (wow / "Interface" / "AddOns" / "SomeoneElses").mkdir(parents=True)
    (wow / "WTF" / "Account" / "ACC" / "SavedVariables").mkdir(parents=True)
    (wow / "WTF" / "Account" / "ACC" / "SavedVariables" / "ClaudeGuide.lua").write_text("ClaudeGuideDB = {\n}\n", encoding="utf-8")
    env = dict(clean_env, LOCALAPPDATA=str(home / "appdata"), XDG_DATA_HOME=str(home / "appdata"), HOME=str(home))
    run = lambda *a: subprocess.run([sys.executable, str(REPO / "tools" / "install.py"), "--wow", str(wow.parent), "--no-ai-help", *a],
                                    capture_output=True, text=True, env=env, timeout=120)
    r = run()
    addons = wow / "Interface" / "AddOns"
    check("installer: exit 0", r.returncode == 0, (r.stdout + r.stderr)[-300:])
    check("installer: both addons copied", all((addons / n / f"{n}.toc").exists() for n in wowpaths.OUR_ADDONS))
    check("installer: never touches other addons", (addons / "SomeoneElses").is_dir())
    check("installer: old settings carried over", "RidersOfBrohanDB" in (wow / "WTF" / "Account" / "ACC" / "SavedVariables" / "RidersOfBrohan.lua").read_text())
    (addons / "RidersOfBrohan" / "Data" / "Plan.lua").write_text("-- my plan\n", encoding="utf-8")
    r = run()
    check("installer: update keeps the player's plan", (addons / "RidersOfBrohan" / "Data" / "Plan.lua").read_text() == "-- my plan\n", r.stdout[-200:])
    shutil.rmtree(addons / "RidersOfBrohan_Data")
    (addons / "RidersOfBrohan_Data").mkdir()
    (addons / "RidersOfBrohan_Data" / "x.lua").write_text("", encoding="utf-8")
    r = run()
    check("installer: refuses to delete a folder that isn't ours", r.returncode != 0 and (addons / "RidersOfBrohan_Data" / "x.lua").exists())
    check("installer: remembered the folder for the AI tools", any((home / "appdata").rglob("config.json")))
    r = run("--check")
    check("installer --check reports", r.returncode == 0 and "RidersOfBrohan:" in r.stdout, r.stdout[-200:])

print()
print(f"{failed} failed" if failed else "All MCP tests passed.")
sys.exit(1 if failed else 0)
