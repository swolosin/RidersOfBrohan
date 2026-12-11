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
          "get_character", "set_plan", "set_ui", "ui_schema"):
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

# plan focus validation
check("focus validated", game.validate_focus({"map": "focus", "gather": 1, "min_xp_pct": 100}) == {"map": "focus", "gather": True, "min_xp_pct": 25.0})
try:
    game.validate_focus({"map": "busy"})
    check("bad focus refused", False)
except ValueError:
    check("bad focus refused", True)

print()
print(f"{failed} failed" if failed else "All MCP tests passed.")
sys.exit(1 if failed else 0)
