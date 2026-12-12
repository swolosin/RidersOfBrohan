"""Load the baked RidersOfBrohan_Data in plain Lua and check the lookup API on real data."""
import os, sys
from lupa import lua51
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DBDIR = os.path.join(ROOT, "RidersOfBrohan_Data")
fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name + ("" if cond or detail == "" else f"  -> {detail}"))
    if not cond: fails.append(name)

lua = lua51.LuaRuntime(unpack_returned_tuples=True)
ns = lua.table()
for line in open(os.path.join(DBDIR, "RidersOfBrohan_Data.toc"), encoding="utf-8"):
    line = line.strip()
    if line and not line.startswith("#"):
        fn = lua.execute("return function(...) " + open(os.path.join(DBDIR, line), encoding="utf-8").read() + "\nend")
        fn("RidersOfBrohan_Data", ns)
DB = ns.DB
q56 = DB.Quest(56)
check("quest 56 loaded", q56 is not None and q56.n == "The Night Watch")
check("giver location", q56.sl[1] == 1431 and abs(q56.sl[2] - 73.5) < 0.5)
check("kill objectives", q56.k[1][1] == 48 and q56.k[1][2] == 8)
check("mob camp", DB.Where(48)[0] == 1431)
human_priest = lua.eval('{ class = "PRIEST", race = "Human", faction = "A", level = 23 }')
check("alliance quest ok for human", DB.Eligible(q56, human_priest) is True)
orc = lua.eval('{ class = "WARRIOR", race = "Orc", faction = "H", level = 23 }')
check("alliance quest blocked for horde", DB.Eligible(q56, orc)[1] == "faction")
q26 = DB.Quest(26)
check("druid class quest blocked for priest", DB.Eligible(q26, human_priest)[1] == "class")
none = lua.eval("{}")
avail = list(DB.Available(human_priest, none, none).values())
check("some quests available at 23", len(avail) > 20)
check("night watch chain start available at 23", 56 in avail)
check("no horde quests offered", all(ns.quests[i].f != "H" for i in avail))
done = lua.eval("{ [56] = true }")
avail2 = list(DB.Available(human_priest, done, none).values())
check("follow-up unlocks after 56", 57 in avail2 and 57 not in avail)
ghost = [96137, 96138, 79362, 79363]  # start from a ghost's drop; Sirra only takes them back
old = lua.eval('{ class = "PRIEST", race = "Human", faction = "A", level = 30 }')
a30 = list(DB.Available(old, none, none).values())
check("item-started quests aren't sent to an NPC", not any(i in a30 for i in ghost) and all(DB.StartItem(DB.Quest(i)) for i in ghost))
check("quests an NPC gives stay available", DB.StartItem(DB.Quest(96139)) is None and 96139 in a30)
low = lua.eval('{ class = "PRIEST", race = "Human", faction = "A", level = 1 }')
a1 = list(DB.Available(low, none, none).values())
check("level-1 human sees Northshire start", 783 in a1)
if ns.services and len(list(ns.services.keys())) > 1000:
    hits = list(DB.FindService("mage trainer", "A", 1429, 48.0, 42.0).values())
    check("nearest alliance mage trainer in Elwynn", len(hits) > 0 and hits[0].npc.c[1] == 1429 and "Mage" in (hits[0].npc.tr or ""), hits[0].npc.n if hits else None)
    horde = list(DB.FindService("mage trainer", "H", 1429, 48.0, 42.0).values())
    check("horde not sent to alliance trainers", all(h.npc.f is None or "H" in list(h.npc.f.values()) for h in horde))
    fm = list(DB.FindService("flight master", "A", 1431, 73.0, 44.0).values())
    check("flight master in Darkshire", len(fm) > 0 and fm[0].npc.c[1] == 1431, fm[0].npc.n if fm else None)
    herb = list(DB.FindService("herbalism trainer", "A", 1453, 50.0, 50.0).values())
    check("herbalism trainers found", len(herb) > 0 and "Herbalism" in herb[0].npc.tr)
if ns.nodes:
    elwynn = ns.nodes.herb[1429]
    check("Elwynn has Peacebloom spots", elwynn is not None and any(n[1] == "Peacebloom" for n in elwynn.values()))
# recipes
lvl = list(DB.LevelingRecipes("Alchemy", 1, None, 5).values())
check("alchemy at 1 has orange recipes", len(lvl) > 0 and lvl[0].color == "orange", [r.rec.n for r in lvl])
fa = list(DB.LevelingRecipes("First Aid", 1, None, 10).values())
check("Forever: Minor Healing Potion is First Aid", any(r.rec.n == "Minor Healing Potion" for r in fa))
check("orange before yellow", all(lvl[i].color == "orange" or lvl[i + 1].color != "orange" for i in range(len(lvl) - 1)))
mhp = ns.recipes["First Aid"][1244431]
check("recipe colours", DB.RecipeColor(mhp, 1) == "orange" and DB.RecipeColor(mhp, 200) == "gray")
check("reagent names", DB.ItemName(2447) == "Peacebloom")
cook = [r for r in ns.recipes["Cooking"].values() if r.ri]
check("recipe items carry a source", len(cook) > 20 and any(r.rv for r in cook))
check("recipe source text", isinstance(DB.RecipeSource(cook[0]), str))
# objects
with_obj = [i for i in ns["items"].values() if i.o]
check("quest items picked from objects", len(with_obj) > 100, len(with_obj))
print(f"meta: {dict(ns.meta)}")
print("All DB tests passed." if not fails else f"{len(fails)} failed")
sys.exit(1 if fails else 0)
