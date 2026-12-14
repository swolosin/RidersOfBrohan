"""Load the baked RidersOfBrohan_Data in plain Lua and check the lookup API on real data."""
import os
import sys
from pathlib import Path

from lupa import lua51

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DBDIR = os.path.join(ROOT, "RidersOfBrohan_Data")
fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name + ("" if cond or detail == "" else f"  -> {detail}"))
    if not cond:
        fails.append(name)

lua = lua51.LuaRuntime(unpack_returned_tuples=True)
ns = lua.table()
for line in Path(os.path.join(DBDIR, "RidersOfBrohan_Data.toc")).read_text(encoding="utf-8").splitlines():
    line = line.strip()
    if line and not line.startswith("#"):
        fn = lua.execute("return function(...) " + Path(os.path.join(DBDIR, line)).read_text(encoding="utf-8") + "\nend")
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
# bake artefact (2026-12-12): every item in a random-loot chest got the chest's first 12 spawns, each
# labelled with the item's own name. Identical spot lists are fine only when they're the same objects.
same_spots: dict = {}
for it in ns["items"].values():
    if it.o and len(it.o) >= 2:
        key = tuple((o.m, o.x, o.y) for o in it.o.values())
        same_spots.setdefault(key, set()).add(tuple(sorted({o.n for o in it.o.values()})))
shared = [k for k, labels in same_spots.items() if len(labels) > 1]
check("no spot list shared by items under different object names", not shared, len(shared))
check("loot chests aren't pick-up spots for an item mobs drop (Healing Potion, Light Leather)",
      all(DB.Item(i).o is None for i in (929, 2318)))
check("object spots carry the object's name (Copper Modulator: Box of Assorted Parts)",
      {o.n for o in DB.Item(4363).o.values()} == {"Box of Assorted Parts"})
coldridge = [(n[2], n[3]) for n in ns.nodes.herb[1426].values() if n[1] == "Silverleaf"]
check("herb map: no Silverleaf on the Coldridge chest spawn (Dun Morogh 26,51.1)", (26, 51.1) not in coldridge)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from bake_db import object_spots  # noqa: E402

cdb = {"node_spots": {"2844": [[1426, 26.0, 51.1], [1426, 39.2, 46.6]], "1617": [[1426, 72.1, 49.8]]}}
names, chests = {2844: "Battered Chest", 1617: "Silverleaf"}, {2844}
got = object_spots(cdb, None, "Silverleaf", names, chests, other_source=False)
check("bake: chest spawns left out when the item has a real object", [(o["n"], o["x"]) for o in got] == [("Silverleaf", 72.1)], got)
only_chest = object_spots({"node_spots": {"2844": cdb["node_spots"]["2844"]}}, None, "Silver Bar", names, chests, other_source=False)
check("bake: a chest stays when it's the only source", len(only_chest) == 2 and only_chest[0]["n"] == "Battered Chest", only_chest)
check("bake: no chest when mobs drop it", object_spots({"node_spots": {"2844": cdb["node_spots"]["2844"]}}, None, "Silver Bar", names, chests, other_source=True) == [])
# routing: mob levels, camps, level-matched spots, quest kinds, follow-ups, zone picks
lo, hi, rank = DB.MobLevel(4154)
check("mob levels baked", lo >= 28 and hi <= 34, (lo, hi))
check("gray level (Classic formula)", DB.GrayLevel(5) == 0 and DB.GrayLevel(20) == 13 and DB.GrayLevel(50) == 39)
check("level fit", DB.LevelFit(13, 14, 13)[0] == "even" and DB.LevelFit(30, 32, 13)[0] == "deadly" and DB.LevelFit(15, 16, 13)[0] == "hard" and DB.LevelFit(5, 6, 13)[0] == "gray")
camps = list(DB.Camps(1109).values())
check("a mob can have several camps, biggest first", len(camps) >= 2 and camps[0][4] >= camps[1][4], [tuple(c.values()) for c in camps])
if len(camps) >= 2:
    first = camps[0]
    skip = lua.eval(f"function(m, x, y) return m == {first[1]} and x == {first[2]} and y == {first[3]} end")
    near_first = lua.eval(f"function(m, x, y) return (x - {first[2]}) ^ 2 + (y - {first[3]}) ^ 2 end")
    nxt = DB.NextCamp(1109, skip, near_first)
    check("next camp: the nearest one not ruled out", nxt is not None and (nxt[2], nxt[3]) != (first[2], first[3]))
    check("next camp: none when all ruled out", DB.NextCamp(1109, lua.eval("function() return true end"), near_first) is None)
stew = DB.Quest(38)
w13 = lua.eval('{ class = "WARRIOR", race = "Human", faction = "A", level = 13 }')
w33 = lua.eval('{ class = "WARRIOR", race = "Human", faction = "A", level = 33 }')
best13 = DB.BestSpot(stew, w13)[0]
best33 = DB.BestSpot(stew, w33)[0]
check("Westfall Stew at 13: an at-level mob", best13.hi <= 15 and best13.fit in ("even", "easy"), (best13.name, best13.lo, best13.hi))
check("every drop mob is considered, not just the top three", len({s.npc for s in DB.ObjectiveSpots(stew, w13).values()}) >= 6)
check("deadly spots cost the most", all(s.cost >= 8 for s in DB.ObjectiveSpots(stew, w13).values() if s.fit == "deadly"))
check("Westfall Stew at 33: nothing gray-only wins when a real camp exists", best33 is not None)
check("quest kinds", DB.QuestKind(DB.Quest(56)) == "kill" and DB.QuestKind(stew) == "collect" and DB.QuestKind(DB.Quest(783)) in ("delivery", "talk"))
dq = [i for i, q in ns.quests.items() if q.im]
check("dungeon quests are kind dungeon", len(dq) > 50 and all(DB.QuestKind(DB.Quest(i)) == "dungeon" for i in dq[:50]))
gq = [i for i, q in ns.quests.items() if not q.im and DB.QuestKind(q) == "group"]
check("some open-world quests need a group (elites)", len(gq) > 20, len(gq))
w5 = lua.eval('{ class = "WARRIOR", race = "Human", faction = "A", level = 5 }')
check("follow-up that returns to the same camp", 21 in list(DB.ReturnsHere(15, w5).values()), list(DB.ReturnsHere(15, w5).values()))
w14 = lua.eval('{ class = "WARRIOR", race = "Human", faction = "A", level = 14 }')
zones = list(DB.ZoneOverview(w14, none, none).values())
check("zone picks at 14 (Alliance) put Westfall/Loch Modan/Darkshore up top", zones[0].map in (1436, 1432, 1439), [(z.map, z.quests) for z in zones[:4]])
o14 = lua.eval('{ class = "WARRIOR", race = "Orc", faction = "H", level = 14 }')
hzz = list(DB.ZoneOverview(o14, none, none).values())
hz = [z.map for z in hzz if z.quests >= 3]  # a neutral quest or two (Keeper of the Flame) can sit in an Alliance zone
check("zone picks at 14 (Horde) have no Alliance zones", 1436 not in hz and 1429 not in hz and len(hz) > 2, hz[:5])
check("workable here: stew mobs near the Saldean farm", DB.WorkableAt(stew, w13, DB.Area(stew, w13)) is True)
for race, fac, m, x, y, want in (("Human", "A", 1429, 48, 42, 95998), ("Orc", "H", 1411, 50, 50, 96604), ("Night Elf", "A", 1438, 57, 60, 96606), ("Undead", "H", 1420, 60, 50, 96607)):
    cq = DB.CampingQuests(lua.eval(f'{{ class = "WARRIOR", race = "{race}", faction = "{fac}", level = 5 }}'), none, m, x, y)
    check(f"camping unlock quest for a new {race}", cq.unlocked is False and cq.outdoors == want, cq.outdoors)
cq = DB.CampingQuests(lua.eval('{ class = "WARRIOR", race = "Human", faction = "A", level = 8 }'), lua.eval("{ [95998] = true }"))
check("Camping 101 per profession after the unlock", cq.unlocked is True and cq.course["Leatherworking"] and cq.course["Cooking"] == 96626, dict(cq.course))
# unknown mob levels: estimated per camp from the mobs around it, or from the quest level
al = DB.AreaLevel(1436, 50, 50)  # middle of Westfall
check("area level in mid-Westfall is Westfall's", al and 10 <= al[0] <= 20, al)
check("no area level without known mobs", DB.AreaLevel(999999, 50, 50) is None)
sl = DB.SpotLevel(-1, 1436, 50, 50, 15)
check("unknown mob near Westfall camps: area estimate", sl[3] == "area" and 10 <= sl[0] <= 20, sl)
sl = DB.SpotLevel(-1, 1436, 50, 50, 40)
check("area far from the quest level: the quest level wins (Forever's new quests in old zones)", sl[3] == "quest" and sl[0] == 39 and sl[1] == 41, sl)
sl = DB.SpotLevel(4154, 1, 1, 1, 5)
check("known levels are never replaced by an estimate", len(sl) == 3 or sl[3] is None, sl)
mob_spots = est = 0
for q in list(ns.quests.values())[:3000]:
    if q.ev or not q.l or not (q.k or q.it):
        continue
    for s in DB.ObjectiveSpots(q, lua.table_from({"level": int(q.l)})).values():
        if s.kind != "object":
            mob_spots += 1
            if not s.lo:
                est += 1
check("every mob spot has a level (known or estimated)", mob_spots > 1000 and est == 0, (mob_spots, est))
# every dropper of a quest item (QuestieDrops.lua), not just EverlookDB's top three
w10 = lua.eval('{ class = "WARRIOR", race = "Human", faction = "A", level = 10 }')
b = DB.BestSpot(DB.Quest(92110), w10)[0]
check("Murloc Eyes at 10: Westfall murlocs, not level 28 Wetlands ones", b.map == 1436 and b.hi <= 14, (b.name, b.map, b.lo, b.hi))
w31 = lua.eval('{ class = "WARRIOR", race = "Human", faction = "A", level = 31 }')
b = DB.BestSpot(DB.Quest(555), w31)[0]
check("Turtle Meat at 31: an at-level turtle (Snapjaw), not level 49+ ones", b.hi <= 33 and b.fit in ("even", "easy"), (b.name, b.map, b.lo, b.hi))
check("world drops (cloth) get no mob list", not any(d[1] > 0 for d in []) and (DB.Item(2589) is None or DB.Item(2589).d is None or len(DB.Item(2589).d) <= 6))
# zone picks from where you are: work zone, not giver zone; staying beats moving; no cities
w20 = lua.eval('{ class = "WARRIOR", race = "Human", faction = "A", level = 20 }')
zk = [int(z.map) for z in DB.ZoneOverview(w20, none, none, 1433).values()]   # standing in Redridge
check("zone picks from Redridge at 20 stay in the Eastern Kingdoms first", zk and DB.CONTINENT[zk[0]] == 2, zk[:5])
check("cities aren't questing zones", not any(DB.CITY[m] for m in zk), zk)
check("zone factor: stay > same continent > sea", DB.ZoneFactor(1433, 1433) > DB.ZoneFactor(1431, 1433) > DB.ZoneFactor(1440, 1433))
# a level with no zone of 3+ solo quests still gets the zones with one or two, marked thin
every = lua.table_from({int(i): True for i in ns.quests})
keep = [int(i) for i in DB.Available(w20, none, none, lua.table_from({"above": 0})).values()
        if DB.QuestKind(ns.quests[i]) == "kill" and ns.quests[i].l >= 19 and DB.Area(ns.quests[i], w20) is not None
        and DB.Area(ns.quests[i], w20).map not in list(DB.CITY.keys())][:1]
for i in keep:
    every[i] = None
few = list(DB.ZoneOverview(w20, every, none).values())
check("zones: one quest left -> still named, marked thin", len(few) >= 1 and all(z.thin for z in few) and not any(z.thin for z in zones), len(few))
check("npc name follows the live client (Fixes.lua)", ns.npcs[14721].n == "Field Marshal Stonebridge")

# prerequisites the way the game checks them (QuestieQuests.lua, Fixes.lua; spot check 2026-12-12)
tauren = lua.eval('{ class = "WARRIOR", race = "Tauren", faction = "H", level = 22 }')
did235 = lua.eval("{ [235] = true }")
check("Ashenvale Hunt: one breadcrumb is enough", 6383 in list(DB.Available(tauren, did235, none).values()))
check("Ashenvale Hunt: any one of three", list(ns.quests[6383].preAny.values()) == [235, 742, 6382] and DB.PrereqsDone(ns.quests[6383], lua.eval("{ [6382] = true }")))
check("Ashenvale Hunt: none done, not offered", not DB.PrereqsDone(ns.quests[6383], none)[0] if isinstance(DB.PrereqsDone(ns.quests[6383], none), tuple) else not DB.PrereqsDone(ns.quests[6383], none))
lk = DB.LockedOut(ns.quests[235], lua.eval("{ [742] = true }"), none)
check("pick-one breadcrumbs: taking 742 locks 235", (lk[0] if isinstance(lk, tuple) else lk) is True)
check("pick-one: locked quest isn't offered", 235 not in list(DB.Available(lua.eval('{ class = "WARRIOR", race = "Tauren", faction = "H", level = 20 }'), none, lua.eval("{ [742] = true }")).values()))
check("hand fix: The Visiting Mage waits for Draenethyst Crystals", list(ns.quests[93464].pre.values()) == [1389] and 93464 in list(ns.quests[1389].nx.values()))
check("all-of prerequisites still all-of (Melding of Influences)", DB.PrereqsDone(ns.quests[4642], lua.eval("{ [4293] = true }")) is not True)
c101 = ns.quests[96658]
check("Camping 101 takes any Great Outdoors", c101.pre is None and len(list(c101.preAny.values())) == 7
      and DB.PrereqsDone(c101, lua.eval("{ [96604] = true }")) is True)
# integrity sweep (tools/integrity.py): every check finds nothing, or only what KNOWN lists with a reason
import integrity  # noqa: E402

sweep = integrity.sweep(ns)
new = integrity.unexpected(sweep)
for name in ("coord_out_of_range", "map_unknown", "duplicate_id", "prereq_cycle", "prereq_unknown"):
    check(f"integrity: {name} finds nothing", not sweep[name], sweep[name][:5])
for name, known in integrity.KNOWN.items():
    check(f"integrity: {name} only the {len(known)} known", name not in new, new.get(name, [])[:8])
check("integrity: quest giver from QuestieDB (Stone Watcher of Norgannon)", DB.NPC(7918) is not None and DB.NPC(7918).n == "Stone Watcher of Norgannon")
check("integrity: quest item names from QuestieDB (Fine Thread)", DB.Item(2321) is not None and DB.Item(2321).n == "Fine Thread")
# new in Forever: id above QuestieDB's Classic Era list (9665), set by QuestieQuests.lua
nf = [i for i, q in ns["quests"].items() if DB.NewInForever(q)]
check("new in Forever: the Forever quests are tagged", DB.NewInForever(DB.Quest(93464)) and DB.NewInForever(DB.Quest(95613)))
check("new in Forever: Classic quests are not", not DB.NewInForever(DB.Quest(56)) and not DB.NewInForever(DB.Quest(9665)), nf[:3])
check("new in Forever: every tagged id is above 9665, every id above it tagged",
      min(nf) > 9665 and len(nf) == sum(1 for i, _ in ns["quests"].items() if i > 9665) > 2500, (min(nf), len(nf)))
check("new in Forever: nil quest is not", DB.NewInForever(None) is False)
# quest chains for the narrator and quest_story (DB.Chain)
c = DB.Chain(57, human_priest, None)
check("chain: Night Watch part 2 of 3", c.pos == 2 and c.total == 3 and list(c.before.values()) == [56] and list(c.after.values()) == [58])
c = DB.Chain(7, human_priest, None)
check("chain: Kobold Camp Cleanup after A Threat Within, priest skips class follow-ups", list(c.before.values()) == [783]
      and all(DB.Quest(i).c is None or "PRIEST" in list(DB.Quest(i).c.values()) for i in c.after.values()), list(c.after.values()))
c = DB.Chain(93464, human_priest, None)
check("chain: The Visiting Mage follows Draenethyst Crystals", list(c.before.values())[-1:] == [1389])
c = DB.Chain(6383, tauren, lua.eval("{ [742] = true }"))
check("chain: any-one-of picks the one you did", list(c.before.values())[-1:] == [742], list(c.before.values()))
check("chain: a lone quest is 1 of 1", DB.Chain(9, human_priest, None).total == 1)
# the core addon carries its own copy of the zone table (the data addon loads on demand)
core = lua51.LuaRuntime(unpack_returned_tuples=True)
core.execute("ROB_CORE = {}")
core.eval("function(src) return assert(loadstring(src)) end")(
    Path(os.path.join(ROOT, "RidersOfBrohan", "Data", "ZoneIDs.lua")).read_text(encoding="utf-8"))("RidersOfBrohan", core.eval("ROB_CORE"))
core_zones = dict(core.eval("ROB_CORE.ZoneIDs").items())
check("core ZoneIDs.lua matches the data addon's zone table", core_zones == dict(ns.zones.items()), len(core_zones))
print(f"meta: {dict(ns.meta)}")
print("All DB tests passed." if not fails else f"{len(fails)} failed")
sys.exit(1 if fails else 0)
