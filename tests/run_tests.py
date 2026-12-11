"""Load ClaudeGuide in Lua 5.1 (the WoW Lua version) against a fake WoW API and test it.

Run:  python -I tests/run_tests.py
"""
import math
import os
import re
import sys

from lupa import lua51

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ADDON = os.path.join(ROOT, "ClaudeGuide")

failures = []


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + (f"  ({detail})" if detail and not cond else ""))
    if not cond:
        failures.append(name)


def toc_files():
    with open(os.path.join(ADDON, "ClaudeGuide.toc"), encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#"):
                yield line.replace("\\", os.sep)


QUESTIE = r"C:\Program Files (x86)\World of Warcraft\_forever_\Interface\AddOns\Questie"
AUCTIONATOR = r"C:\Program Files (x86)\World of Warcraft\_forever_\Interface\AddOns\Auctionator"


def questie_contract():
    """The installed Questie / Auctionator still define everything QuestieBridge / Auction use.
    Re-run after updating those addons."""
    if not os.path.isdir(QUESTIE):
        print("SKIP questie contract (not installed)")
        return
    src = ""
    for base, _, files in os.walk(QUESTIE):
        for fn in files:
            if fn.endswith(".lua"):
                with open(os.path.join(base, fn), encoding="utf-8", errors="replace") as f:
                    src += f.read()
    needs = {
        "QuestieDB.GetQuest": r"function QuestieDB\.GetQuest\(",
        "DistanceUtils.GetNearestSpawnForQuest": r"function DistanceUtils\.GetNearestSpawnForQuest\(",
        "DistanceUtils.GetNearestFinisherOrStarter": r"function DistanceUtils\.GetNearestFinisherOrStarter\(",
        "ZoneDB:GetUiMapIdByAreaId": r"function ZoneDB:GetUiMapIdByAreaId\(",
        "AvailableQuests.__availableQuests": r"AvailableQuests\.__availableQuests\s*=",
        "Questie.API.RegisterOnReady": r"function Questie\.API\.RegisterOnReady\(",
        "Questie.API.RegisterForQuestUpdates": r"function Questie\.API\.RegisterForQuestUpdates\(",
        "quest.Starts / quest.Finisher": r"QO\.Starts\s*=.*?QO\.Finisher\s*=",
        "TomTom check is a plain global": r"TomTom ~= nil and TomTom\.AddWaypoint ~= nil",
    }
    for name, pat in needs.items():
        check("questie contract: " + name, re.search(pat, src, re.S) is not None)
    if os.path.isdir(AUCTIONATOR):
        api = ""
        for base, _, files in os.walk(os.path.join(AUCTIONATOR, "Source", "API")):
            for fn in files:
                with open(os.path.join(base, fn), encoding="utf-8", errors="replace") as f:
                    api += f.read()
        for fn in ("GetAuctionPriceByItemLink", "GetAuctionAgeByItemLink"):
            check("auctionator contract: " + fn, f"function Auctionator.API.v1.{fn}(" in api)


def main():
    lua = lua51.LuaRuntime(unpack_returned_tuples=True)
    lua.execute("math.atan2 = math.atan2 or math.atan")
    with open(os.path.join(ROOT, "tests", "wow_stub.lua"), encoding="utf-8") as f:
        lua.execute(f.read())

    ns = lua.eval("{}")
    load = lua.eval("function(src, name, ns) local fn, err = loadstring(src, '@' .. name) if not fn then error(err) end return fn('ClaudeGuide', ns) end")
    for rel in toc_files():
        with open(os.path.join(ADDON, rel), encoding="utf-8") as f:
            src = f.read()
        try:
            load(src, rel, ns)
            check(f"load {rel}", True)
        except Exception as e:  # noqa: BLE001
            check(f"load {rel}", False, str(e))
    if failures:
        sys.exit(1)

    fire = lua.eval("function(ns, ev, ...) ns:Fire(ev, ...) end")
    fire(ns, "ADDON_LOADED", "ClaudeGuide")
    ns.db.debug = True  # make the event bus print any error it catches
    # test the engine itself, not whatever personal plan is in Data/ClaudeNotes.lua right now
    notes_ok = ns.ClaudeNotes is not None and ns.ClaudeNotes.waypoints is not None
    check("ClaudeNotes plan parses", notes_ok)
    ns.ClaudeNotes.waypoints = lua.eval("{}")
    ns.ClaudeNotes.tips = lua.eval("{}")
    ns.SkipQuests = lua.eval("{}")
    fire(ns, "PLAYER_LOGIN")
    lua.execute("WOW.RunTimers() WOW.RunTimers()")
    check("db initialised", ns.db is not None and ns.char is not None)
    check("slash command registered", lua.eval("SlashCmdList.CLAUDEGUIDE ~= nil"))

    # --- map math ---
    Map = ns.Map
    d, b = Map.Vector(0, 0, 0, 100)  # 100 yd west
    check("west is +pi/2", abs(b - math.pi / 2) < 1e-6 and abs(d - 100) < 1e-6, f"b={b}")
    d, b = Map.Vector(0, 0, 100, 0)  # north
    check("north is 0", abs(b) < 1e-6)
    check("compass E", Map.Compass(-math.pi / 2) == "E", Map.Compass(-math.pi / 2))
    check("compass NW", Map.Compass(math.pi / 4) == "NW")
    check("relative wraps", abs(Map.Relative(3.0, -3.0) - (6.0 - 2 * math.pi)) < 1e-6)
    # player in centre of Westfall; point straight north on the same map (map y smaller)
    lua.execute("WOW.zoneMap = 1436; WOW.px, WOW.py = 0.5, 0.5")
    d, b = Map.FromPlayer(1436, 0.5, 0.4)
    check("FromPlayer north 100yd", abs(d - 100) < 1e-6 and abs(b) < 1e-6, f"d={d} b={b}")
    d, b = Map.FromPlayer(1436, 0.6, 0.5)  # east
    check("FromPlayer east", abs(b + math.pi / 2) < 1e-6, f"b={b}")
    check("IdByName", Map.IdByName("westfall") == 1436)

    # --- route / data ---
    step = ns.GetRouteStep("Alliance", 19)
    check("route 19 alliance -> Redridge", step.zones[1] == "Redridge Mountains", step.zones[1])
    step = ns.GetRouteStep("Horde", 50)
    check("route 50 horde shared", step.min == 50)
    check("gather bracket herb 120", ns.GatherBracket("herb", 120)[1] == 115)
    check("dungeons at 18 alliance", any(d.name == "The Deadmines" for d in ns.DungeonsForLevel(18, "Alliance").values()))

    # --- guide: no quests, no Questie -> travel goal on the route ---
    lua.execute("WOW.level = 19; WOW.quests = {}")
    ns.Guide.Recompute(ns.Guide)
    cur = ns.Guide.current
    check("guide picks travel to Redridge", cur is not None and cur.kind == "travel" and cur.zoneName == "Redridge Mountains",
          cur and (cur.kind, cur.title))
    check("arrow has target", ns.Arrow.GetTarget() is not None)

    # quest in log, no Questie -> text-only quest goal
    lua.execute("WOW.quests = { { title = 'The Defias Brotherhood', questID = 155, level = 18, isHeader = false } }")
    ns.Guide.Recompute(ns.Guide)
    cur = ns.Guide.current
    check("guide picks active quest", cur.kind == "quest" and cur.title == "The Defias Brotherhood", cur.title)
    lua.execute("WOW.quests[1].done = true")
    ns.Guide.Recompute(ns.Guide)
    check("complete quest -> turn in", ns.Guide.current.kind == "turnin")

    # Claude plan steps: 'done' step is skipped once its quest is complete; arrival doesn't end it
    lua.execute("""
        WOW.quests = { { title = 'Gnolls', questID = 124, level = 20, isHeader = false, done = false } }
        ClaudeGuide.ClaudeNotes.updated = 'test-plan'
        ClaudeGuide.ClaudeNotes.waypoints = {
            { title = 'Kill gnolls', zone = 'Westfall', x = 50, y = 50, done = 124 },
            { title = 'Turn in gnolls', zone = 'Westfall', x = 60, y = 60, turnin = 124 },
        }
    """)
    ns.Guide.Recompute(ns.Guide)
    check("plan step 1 active", ns.Guide.current.title == "Kill gnolls", ns.Guide.current.title)
    ns.Arrow.Update()  # player stands on the step: must NOT advance
    ns.Guide.Recompute(ns.Guide)
    check("arrival doesn't end a quest step", ns.Guide.current.title == "Kill gnolls", ns.Guide.current.title)
    lua.execute("WOW.quests[1].done = true")
    ns.Guide.Recompute(ns.Guide)
    check("complete quest advances to turn-in step", ns.Guide.current.title == "Turn in gnolls", ns.Guide.current.title)
    # pickup steps wait until the quest is in the log (arriving isn't enough)
    lua.execute("""
        WOW.quests = {}
        ClaudeGuide.ClaudeNotes.updated = 'test-pickup'
        ClaudeGuide.ClaudeNotes.waypoints = {
            { title = 'Take gnolls + wolves', zone = 'Westfall', x = 50, y = 50, pickup = { 124, 125 } },
            { title = 'Kill gnolls', zone = 'Westfall', x = 60, y = 60, done = 124 },
        }
    """)
    ns.Guide.Recompute(ns.Guide)
    ns.Arrow.Update()
    ns.Guide.Recompute(ns.Guide)
    check("arrival doesn't end a pickup step", ns.Guide.current.title == "Take gnolls + wolves", ns.Guide.current.title)
    lua.execute("WOW.quests = { { title = 'Gnolls', questID = 124, level = 20, isHeader = false, done = false } }")
    ns.Guide.Recompute(ns.Guide)
    check("pickup waits for every quest", ns.Guide.current.title == "Take gnolls + wolves", ns.Guide.current.title)
    lua.execute("WOW.flagged = { [125] = true }")
    ns.Guide.Recompute(ns.Guide)
    check("pickup done once accepted (or already turned in)", ns.Guide.current.title == "Kill gnolls", ns.Guide.current.title)
    lua.execute("WOW.flagged = nil")
    # /cg cleanup: preview keeps everything; "yes" drops only off-plan, unfinished quests
    lua.execute("""
        WOW.quests = {
            { title = 'Gnolls', questID = 124, level = 20, isHeader = false, done = false },
            { title = 'Fishin', questID = 95065, level = 12, isHeader = false, done = false },
            { title = 'Tinkmaster', questID = 2923, level = 20, isHeader = false, done = true },
        }
    """)
    lua.execute("SlashCmdList.CLAUDEGUIDE('cleanup')")
    check("cleanup preview abandons nothing", lua.eval("#WOW.quests") == 3)
    lua.execute("SlashCmdList.CLAUDEGUIDE('cleanup yes') WOW.RunTimers() WOW.RunTimers() WOW.RunTimers()")
    left = sorted(lua.eval("WOW.quests[%d].questID" % i) for i in range(1, lua.eval("#WOW.quests") + 1))
    check("cleanup drops only off-plan unfinished quest", left == [124, 2923], left)
    lua.execute("WOW.quests = {}")
    ns.Guide.Recompute(ns.Guide)
    check("turned in -> plan finished", ns.Guide.current.kind != "claude", ns.Guide.current.title)
    lua.execute("ClaudeGuide.ClaudeNotes.waypoints = {} WOW.quests = { { title = 'The Defias Brotherhood', questID = 155, level = 18, isHeader = false, done = true } }")

    # manual waypoint via slash command overrides everything
    lua.execute("SlashCmdList.CLAUDEGUIDE('way Westfall 56 47 Sentinel Hill')")
    cur = ns.Guide.current
    check("manual waypoint", cur.kind == "manual" and abs(cur.x - 0.56) < 1e-9 and cur.title == "Sentinel Hill", cur.title)
    # arrive at it -> cleared
    lua.execute("WOW.px, WOW.py = 0.56, 0.47")
    ns.Arrow.Update()
    lua.execute("WOW.RunTimers()")
    check("arrival clears manual", ns.Guide.manual is None)

    # TomTom shim drives the arrow
    lua.execute("TomTom:AddWaypoint(1429, 0.42, 0.66, { title = 'Goldshire', from = 'Questie' })")
    check("TomTom shim", ns.Guide.current.title == "Goldshire")
    lua.execute("SlashCmdList.CLAUDEGUIDE('clear')")

    # gathering: no skill -> learn; with skill -> zone advice
    lua.execute("SlashCmdList.CLAUDEGUIDE('herb')")
    check("herb mode without skill", ns.Guide.current.title == "Learn Herbalism", ns.Guide.current.title)
    lua.execute("WOW.skills = { { 'Herbalism', 90, 150 } }")
    ns.Guide.Recompute(ns.Guide)
    check("herb 90 in Westfall -> sweep", ns.Guide.current.title.startswith("Sweep Westfall"), ns.Guide.current.title)

    # node recording via spell events
    lua.execute("""
        WOW.spells = { [2366] = 'Herb Gathering' }
        WOW.px, WOW.py = 0.30, 0.30
        ClaudeGuide:Fire('UNIT_SPELLCAST_SENT', 'player', 'Briarthorn', 'guid1', 2366)
        ClaudeGuide:Fire('UNIT_SPELLCAST_SUCCEEDED', 'player', 'guid1', 2366)
        WOW.px, WOW.py = 0.50, 0.50
        WOW.time = WOW.time + 700
    """)
    check("node recorded", lua.eval("#ClaudeGuideDB.nodes.herb[1436]") == 1)
    ns.Guide.Recompute(ns.Guide)
    check("leads to recorded node", ns.Guide.current.title.startswith("Briarthorn"), ns.Guide.current.title)

    # snapshot for Claude Code
    snap = ns.State.Snapshot()
    check("snapshot", snap.level == 19 and snap.zone == "Westfall" and snap.goal is not None)
    lua.execute("""
        C_QuestLog.GetAllCompletedQuestIDs = function() return { 783, 7, 5 } end
        function GetInventoryItemLink(_, slot) if slot == 16 then return "|cff1eff00|Hitem:2589::::|h[Linen Cloth Staff]|h|r" end end
        function GetInventoryItemDurability(slot) return 30, 40 end
        function GetBindLocation() return "Darkshire" end
        function GetNumFactions() return 2 end
        function GetFactionInfo(i) if i == 1 then return "Alliance", "", 0, 0, 0, 0, false, false, true end return "Stormwind", "", 5, 3000, 9000, 4500, false, false, false end
    """)
    snap = ns.State.Snapshot()
    prof = snap.profile
    check("profile without error", prof is not None and prof.error is None, prof and prof.error)
    check("profile completed quests sorted", list(prof.completed.values()) == [5, 7, 783])
    check("profile gear", prof.gear[1].id == 2589 and prof.gear[1].durability == 75 and prof.gear[1].name == "Linen Cloth Staff")
    check("profile reputation skips headers", len(prof.reputation) == 1 and prof.reputation[1].name == "Stormwind")
    check("profile hearth + race name", prof.hearth == "Darkshire" and prof.raceName is not None)

    # tracker + tooltips work from the quest log alone
    lua.execute("WOW.quests = { { title = 'Gnolls', questID = 124, level = 20, isHeader = false } }")
    lines = [l.text for l in ns.Tracker.Lines().values()]
    check("tracker without data", any("Gnolls" in t for t in lines), lines)
    lua.execute("SlashCmdList.CLAUDEGUIDE('tracker on')")
    check("tracker on command", ns.db.trackerOn is True)
    lua.execute("SlashCmdList.CLAUDEGUIDE('tracker off')")
    tl = [l.text for l in ns.QuestTooltips.LinesFor("Defias Thug").values()]
    check("mob tooltip shows quest progress", tl == ["Quest: Gnolls 3/8"], tl)
    check("unrelated mob has no line", len(list(ns.QuestTooltips.LinesFor("Murloc").values())) == 0)
    lua.execute("WOW.quests = {}")

    # quest data + map pins: idle without ClaudeGuideDB, live with it
    check("pins idle without data", ns.QuestData.Ready() is False and len(list(ns.Pins.Collect(1431).values())) == 0)
    dbdir = os.path.join(ROOT, "ClaudeGuideDB")
    if os.path.exists(os.path.join(dbdir, "Quests.lua")):
        dbns = lua.table()
        for line in open(os.path.join(dbdir, "ClaudeGuideDB.toc"), encoding="utf-8"):
            line = line.strip()
            if line and not line.startswith("#"):
                lua.execute("return function(...) " + open(os.path.join(dbdir, line), encoding="utf-8").read() + "\nend")("ClaudeGuideDB", dbns)
        lua.execute("C_QuestLog.GetAllCompletedQuestIDs = function() return {} end WOW.level = 24 WOW.quests = {}")
        ns.QuestData.Load()
        ns.QuestData.Invalidate()
        check("quest data ready", ns.QuestData.Ready() is True)
        pins = list(ns.Pins.Collect(1431).values())
        kinds = {p.kind for p in pins}
        check("duskwood shows available quests", any(p.questID == 56 and p.kind == "available" for p in pins), len(pins))
        check("pins are 0-1 coords", all(0 <= p.x <= 1 and 0 <= p.y <= 1 for p in pins))
        lua.execute("WOW.quests = { { title = 'The Night Watch', questID = 56, level = 24, isHeader = false } }")
        ns.QuestData.Invalidate()
        pins = list(ns.Pins.Collect(1431).values())
        check("in-log quest shows mob camps", any(p.kind == "objective" and p.npc == 48 for p in pins))
        check("in-log quest not offered again", not any(p.kind == "available" and p.questID == 56 for p in pins))
        lua.execute("WOW.quests[1].done = true")
        ns.QuestData.Invalidate()
        pins = list(ns.Pins.Collect(1431).values())
        check("finished quest shows turn-in", any(p.kind == "turnin" and p.questID == 56 for p in pins))
        cq = [ns.QuestData.Quest(i).n for i in ns.QuestData.ClassQuests().values()]
        check("priest class quests found", len(cq) >= 1 and all(ns.QuestData.Quest(i).c is not None for i in ns.QuestData.ClassQuests().values()), cq[:5])
        lua.execute("WOW.keepPrinted = WOW.printed WOW.printed = {}")
        ns.QuestData.AnnounceClassQuests()
        out = lua.eval("table.concat(WOW.printed, ' ')")
        check("class quest announced once", "Class quest available" in out, out[:200])
        lua.execute("WOW.printed = {}")
        ns.QuestData.AnnounceClassQuests()
        check("not repeated", "Class quest" not in lua.eval("table.concat(WOW.printed, ' ')"))
        lua.execute("WOW.printed = WOW.keepPrinted")
        lua.execute("WOW.quests = { { title = 'The Night Watch', questID = 56, level = 24, isHeader = false } }")
        ns.QuestData.Invalidate()
        lines = [l.text for l in ns.Tracker.Lines().values()]
        check("tracker groups by zone + shows quest", len(lines) >= 2 and "The Night Watch" in lines[1], lines[:4])
        lua.execute("WOW.quests[1].done = true")
        lines = [l.text for l in ns.Tracker.Lines().values()]
        check("tracker shows turn-in NPC", any("turn in to Commander Althea Ebonlocke" in t for t in lines), lines)
        # arrow locations come from our data now, not Questie
        L = ns.QuestLoc
        check("quest locations from ClaudeGuideDB", L.Source() == "ClaudeGuideDB")
        fin = L.FinisherForQuest(56)
        check("turn-in location for Night Watch", fin is not None and fin.mapID == 1431 and fin.npc == "Commander Althea Ebonlocke")
        lua.execute("WOW.quests[1].done = false")
        near = L.NearestForQuest(56)
        check("nearest objective is a skeleton camp in Duskwood", near is not None and near.mapID == 1431 and "Skeletal" in (near.npc or ""), near and near.npc)
        av = list(L.AvailableQuests(24, 20).values())
        check("available quests with targets", len(av) > 0 and all(a.target and a.target.mapID for a in av))
        check("no gray quests offered", all(a.level == 0 or a.level >= 19 for a in av))
        # /cg recipes
        lua.execute("WOW.keepPrinted = WOW.printed WOW.printed = {} WOW.realSkill = ns_State_Skill")
        realSkill = ns.State.Skill
        ns.State.Skill = lua.eval("function(n) if n == 'Alchemy' then return 60, 75 end end")
        ns.QuestData.Recipes("alch")
        out = lua.eval("table.concat(WOW.printed, '\\n')")
        check("/cg recipes alchemy lists recipes with reagents", "Alchemy 60/75" in out and "x " in out and "Empty Vial" in out, out[:300])
        lua.execute("WOW.printed = {}")
        ns.QuestData.Recipes("")
        check("/cg recipes with no arg uses your professions", "Alchemy 60/75" in lua.eval("table.concat(WOW.printed, ' ')"))
        ns.State.Skill = realSkill
        # /cg find
        lua.execute("WOW.printed = {}")
        hits = ns.QuestData.Find("innkeeper")
        check("/cg find innkeeper", hits is not None and "1." in lua.eval("table.concat(WOW.printed, ' ')"))
        lua.execute("WOW.printed = WOW.keepPrinted")
        # object pins: a quest whose item comes from chests/books
        dbq = dbns.quests
        target = None
        for qid, q in dbq.items():
            for it in (q.it.values() if q.it else []):
                item = dbns["items"][it[1]]
                if item and item.o:
                    target = (qid, item.o[1].m, q.n)
                    break
            if target:
                break
        lua.execute(f"WOW.quests = {{ {{ title = {target[2]!r}, questID = {target[0]}, level = 24, isHeader = false }} }}".replace("'", '"') if '"' not in target[2] else "WOW.quests = {}")
        ns.QuestData.Invalidate()
        pins = list(ns.Pins.Collect(target[1]).values())
        check("object pins for quest items", any(p.kind == "objective" and p.questID == target[0] and p.npc is None for p in pins), target)
        # focus: map modes, gathering hotspots, off-plan pop-ups
        F, O = ns.Focus, ns.Opportunity
        plan = lua.eval("{ [56] = true }")
        avail = lua.eval("function(id) return { kind = 'available', questID = id } end")
        check("focus hides off-plan quests", not F.Keep(avail(1), "focus", plan, 10))
        check("focus keeps plan quests", F.Keep(avail(56), "focus", plan, None))
        check("nearby shows close quests only", F.Keep(avail(1), "nearby", plan, 100) and not F.Keep(avail(1), "nearby", plan, 2000))
        check("all shows everything", F.Keep(avail(1), "all", plan, None))
        check("quest-log pins always shown", F.Keep(lua.eval("{ kind = 'turnin', questID = 1 }"), "focus", plan, None))
        nodes = lua.eval("{ {'Peacebloom',10,10}, {'Peacebloom',11,12}, {'Silverleaf',12,11}, {'Peacebloom',13,13}, {'Mageroyal',14,14}, {'Copper Vein',60,60}, {'Copper Vein',61,61}, {'Copper Vein',62,60} }")
        hs = list(F.Hotspots(nodes, lua.eval("{ herb = 20 }"), 5).values())
        check("herb hotspot found, mageroyal (50) skipped", len(hs) == 1 and hs[0].count == 4 and "Peacebloom" in hs[0].label, [(h.label, h.count) for h in hs])
        hs = list(F.Hotspots(nodes, lua.eval("{ herb = 20, mine = 1 }"), 5).values())
        check("ore hotspot too with mining", len(hs) == 2)
        lua.execute("ns_q = { l = 6, xp = 450, k = { { 1, 8 } } }")
        v, why, _ = O.Judge(lua.eval("ns_q"), lua.eval("{ level = 6, xpMax = 2800, turninNear = true }"))
        check("judge: 16% of a level -> do it", v == "do", why)
        v, why, _ = O.Judge(lua.eval("{ l = 6, xp = 120, it = { { 1, 10 } } }"), lua.eval("{ level = 6, xpMax = 2800, turninNear = true, dropChance = 0.3 }"))
        check("judge: little XP, lots of loot -> skip", v == "skip" and "too much work" in why, why)
        v, why, _ = O.Judge(lua.eval("{ l = 12, xp = 900 }"), lua.eval("{ level = 6, xpMax = 2800 }"))
        check("judge: too high -> skip", v == "skip" and "too dangerous" in why)
        v, why, _ = O.Judge(lua.eval("{ l = 6, xp = 200, k = { { 1, 6 } } }"), lua.eval("{ level = 6, xpMax = 2800, turninNear = false }"))
        check("judge: turn-in far -> skip", v == "skip" and "far" in why, why)
        # pop-up: stand on a quest giver in Elwynn at level 5, no plan
        lua.execute("WOW.level = 5 WOW.quests = {} WOW.keepNotes = ns_notes")
        keepNotes = ns.ClaudeNotes
        ns.ClaudeNotes = None
        ns.QuestData.Invalidate()
        giver = None
        for qid in ns.QuestData.Available().values():
            q = ns.QuestData.Quest(qid)
            if q.sl and q.sl[1] == 1429:
                giver = (qid, q.sl[2], q.sl[3])
                break
        lua.execute(f"WOW.zoneMap = 1429 WOW.px = {giver[1] / 100} WOW.py = {giver[2] / 100}")
        fid, fq, how = O.Find()
        check("pop-up finds the quest giver you're standing at", fid is not None and how == "giver", (fid, how))
        O.Show(fid, fq, how)
        check("pop-up shown with advice", O.current is not None and O.current.verdict in ("do", "skip"))
        O.Answer("do")
        check("'Do it' adds quest to focus", F.PlanQuests()[fid] is True and ns.char.extraQuests[fid])
        check("answered quest not offered again", O.Find()[0] != fid)
        lua.execute("WOW.printed = {}")
        F.Command("all")
        check("/cg map all", F.Mode() == "all" and "all" in lua.eval("table.concat(WOW.printed, ' ')"))
        F.Command("ai")
        check("/cg map ai -> default (nearby without a plan)", F.Mode() == "nearby")
        ns.ClaudeNotes = keepNotes
        lua.execute("WOW.level = 24")
        lua.execute("WOW.quests = {} CGDB = nil")
        ns.QuestData.db = None

    # self-test runs end to end in the stub (no Questie loaded -> those checks fail, that's fine)
    results, passed, failed = ns.SelfTest.Run()
    names = {r.name: r for r in results.values()}
    check("selftest ran", passed > 5 and "zone names" in names and ns.char.selftest.results is not None, f"{passed}/{failed}")
    check("selftest no internal errors", not any((r.detail or "").startswith("ERROR") for r in names.values()),
          [ (n, r.detail) for n, r in names.items() if (r.detail or "").startswith("ERROR")])

    # spell ranks: bar slot with Smite R1 moves to R3; unknown-rank spells untouched
    lua.execute("""
        WOW.book = { { id = 585, name = 'Smite', rank = 1 }, { id = 591, name = 'Smite', rank = 2 },
                     { id = 598, name = 'Smite', rank = 3 }, { id = 2050, name = 'Lesser Heal', rank = 1 } }
        WOW.actions = { [1] = 585, [2] = 2050, [13] = 591 }
        WOW.combat = true
    """)
    ns.Ranks.Run(True)
    check("ranks wait for combat to end", lua.eval("WOW.actions[1]") == 585)
    lua.execute("WOW.combat = false ClaudeGuide:Fire('PLAYER_REGEN_ENABLED') WOW.RunTimers()")
    check("ranks upgraded after combat", lua.eval("WOW.actions[1]") == 598 and lua.eval("WOW.actions[13]") == 598,
          (lua.eval("WOW.actions[1]"), lua.eval("WOW.actions[13]")))
    check("ranks leave max-rank spells alone", lua.eval("WOW.actions[2]") == 2050)
    check("ranks leave cursor empty", lua.eval("WOW.cursor") is None)

    # quest accept is the player's by default: the dialog stays open to read
    lua.execute("WOW.questDialog = { id = 98386, title = \"Alther's Mill\", xp = 1650 } ClaudeGuide:Fire('QUEST_DETAIL')")
    check("no auto-accept by default", lua.eval("WOW.questDialog.accepted") is None)
    lua.execute("SlashCmdList.CLAUDEGUIDE('autoaccept on')")
    lua.execute("WOW.questDialog = { id = 98386, title = \"Alther's Mill\", xp = 1650 } ClaudeGuide:Fire('QUEST_DETAIL')")
    check("auto-accept when turned on", lua.eval("WOW.questDialog.accepted") is True)
    lua.execute("ClaudeGuide.SkipQuests = ClaudeGuide.SkipQuests or {} ClaudeGuide.SkipQuests[999] = true")
    lua.execute("WOW.questDialog = { id = 999, title = 'Slow quest' } ClaudeGuide:Fire('QUEST_DETAIL')")
    check("skip-list quest not accepted", lua.eval("WOW.questDialog.accepted") is None)
    lua.execute("SlashCmdList.CLAUDEGUIDE('autoaccept off')")

    # auto sell: greys and plan 'vendor' items go; whites and AH items stay
    lua.execute("""
        WOW.items = { [1] = { name = 'Broken Fang', quality = 0, sellPrice = 12 },
                      [2] = { name = 'Linen Cloth', quality = 1, sellPrice = 13 },
                      [3] = { name = 'Minor Defense', quality = 1, sellPrice = 5 } }
        ClaudeGuide.SellPlan = ClaudeGuide.SellPlan or {}
        ClaudeGuide.SellPlan[3] = { vendor = true }
        WOW.bag = { ['0:1'] = { id = 1, count = 3 }, ['0:2'] = { id = 2 }, ['1:4'] = { id = 3 } }
        WOW.sold = {}
        ClaudeGuide:Fire('MERCHANT_SHOW')
        for _ = 1, 5 do WOW.RunTimers() end
    """)
    sold = sorted(lua.eval("WOW.sold[%d]" % i) for i in range(1, lua.eval("#WOW.sold") + 1))
    check("auto-sell greys + plan vendor items only", sold == ["0:1", "1:4"], sold)

    # quests ranked by the client's own XP
    lua.execute("WOW.quests = { { title = 'A', questID = 1, isHeader = false }, { title = 'B', questID = 2, isHeader = false } } WOW.questXP = { [1] = 200, [2] = 1650 }")
    top = ns.Automation.QuestXP()
    check("quests ranked by XP", top[1].id == 2 and top[1].xp == 1650)

    # questing mode: off clears the goal and hides the arrow; plan status tracks the plan
    lua.execute("SlashCmdList.CLAUDEGUIDE('questing off')")
    check("questing off clears goal", ns.Guide.current is None and not ns.Arrow.GetTarget())
    lua.execute("ClaudeGuide.char.questing = true ClaudeGuide.Guide:Recompute()")
    check("questing back on picks a goal", ns.Guide.current is not None)
    lua.execute("""
        ClaudeGuide.ClaudeNotes.updated = 'status-test'
        ClaudeGuide.ClaudeNotes.waypoints = { { title = 'Kill', zone = 'Westfall', x = 50, y = 50, done = 4242 } }
        WOW.quests = { { title = 'Q', questID = 4242, isHeader = false, done = false } }
    """)
    check("plan status active", lua.eval("ClaudeGuide.Guide:PlanStatus().status") == "active")
    lua.execute("WOW.quests = {}")
    check("plan status finished", lua.eval("ClaudeGuide.Guide:PlanStatus().status") == "finished")
    lua.execute("ClaudeGuide.Guide:Recompute()")
    out2 = lua.eval("table.concat(WOW.printed, ' ')")
    check("finished plan tells player to re-plan", "plan my session" in out2)
    lua.execute("ClaudeGuide.ClaudeNotes.waypoints = {}")
    check("arrow default above head", lua.eval("ClaudeGuideDB.arrow.y") == 280, lua.eval("ClaudeGuideDB.arrow.y"))

    # /cg plan: records the request and reloads; companion status is reported after login
    lua.execute("WOW.savedPrinted = WOW.printed WOW.reloaded = false SlashCmdList.CLAUDEGUIDE('plan')")
    check("/cg plan records request", lua.eval("ClaudeGuide.char.planRequest") is not None)
    lua.execute("ClaudeGuide.Companion = { state = 'ready', request = ClaudeGuide.char.planRequest, message = 'Go to Darkshire' } WOW.printed = {}")
    lua.execute("ClaudeGuide:Fire('CG_READY') WOW.RunTimers()")
    out3 = lua.eval("table.concat(WOW.printed, ' ')")
    check("companion ready is announced", "New plan loaded" in out3, out3[:200])
    lua.execute("ClaudeGuide.char.planRequest = time() ClaudeGuide.char.planRequestSeen = nil ClaudeGuide.Companion = { state = 'none' } WOW.printed = {}")
    lua.execute("ClaudeGuide:Fire('CG_READY') WOW.RunTimers()")
    out4 = lua.eval("table.concat(WOW.printed, ' ')")
    check("missing companion is reported", "isn't running" in out4, out4[:200])
    lua.execute("ClaudeGuide.char.planRequest = nil WOW.printed = WOW.savedPrinted")

    # /cg ask: question rides with the sync; the answer is printed after reload
    lua.execute("WOW.savedPrinted = WOW.printed WOW.reloaded = false SlashCmdList.CLAUDEGUIDE('ask what do I do with Wool Cloth?')")
    check("/cg ask stores question + reloads", lua.eval("ClaudeGuide.char.aiAsk.text") == "what do I do with Wool Cloth?" and lua.eval("WOW.reloaded") is True)
    lua.execute("ClaudeGuide.Companion = { state = 'ready', kind = 'answer', request = ClaudeGuide.char.aiAsk.at, message = 'Keep 20 for First Aid, sell the rest.' } WOW.printed = {}")
    lua.execute("ClaudeGuide:Fire('CG_READY') WOW.RunTimers()")
    out5 = lua.eval("table.concat(WOW.printed, ' ')")
    check("AI answer printed once", "Keep 20 for First Aid" in out5 and lua.eval("ClaudeGuide.char.aiAskSeen") is True, out5[:200])
    lua.execute("WOW.printed = {} ClaudeGuide:Fire('CG_READY') WOW.RunTimers()")
    check("answer not repeated", "Keep 20" not in lua.eval("table.concat(WOW.printed, ' ')"))
    lua.execute("ClaudeGuide.char.aiAsk = nil ClaudeGuide.Companion = nil WOW.printed = WOW.savedPrinted")

    # bars: snapshot shows keybinds; plan fills EMPTY slots only; macros created
    lua.execute("""
        WOW.book = { { id = 585, name = 'Smite', rank = 1 }, { id = 2651, name = 'Perception' }, { id = 2096, name = 'Mind Vision', rank = 1 } }
        WOW.actions = { [1] = 585 }
        WOW.bindings = { ACTIONBUTTON1 = '1', MULTIACTIONBAR1BUTTON2 = 'SHIFT-2' }
        WOW.macros = {}
        ClaudeGuide.ClaudeNotes.macros = { { name = 'SP Dots', body = '#showtooltip\\n/cast Shadow Word: Pain' } }
        ClaudeGuide.ClaudeNotes.bars = {
            { slot = 1, spell = 'Perception' },          -- occupied: must be kept
            { slot = 62, spell = 'Perception' },
            { slot = 63, spell = 'Mind Vision' },
            { slot = 64, macro = 'SP Dots' },
        }
    """)
    snap = lua.eval("ClaudeGuide.Bars.Snapshot()")
    s1 = [s for s in snap.slots.values() if s.slot == 1][0]
    check("bars snapshot has keybind", s1["keys"] == "1" and s1.name.startswith("Smite"), (s1["keys"], s1.name))
    lua.execute("ClaudeGuide.Bars.Apply(false)")
    check("bars preview changes nothing", lua.eval("WOW.actions[62]") is None)
    lua.execute("ClaudeGuide.Bars.Apply(true)")
    check("bars keep occupied slot", lua.eval("WOW.actions[1]") == 585)
    check("bars place unranked + ranked spells", lua.eval("WOW.actions[62]") == 2651 and lua.eval("WOW.actions[63]") == 2096)
    check("bars create + place macro", lua.eval("WOW.macros[1] and WOW.macros[1].name") == "SP Dots" and lua.eval("WOW.actions[64]") == "macro:1")
    lua.execute("ClaudeGuide.ClaudeNotes.macros = nil ClaudeGuide.ClaudeNotes.bars = nil WOW.actions = {} WOW.book = {}")

    # error capture: a failing handler is recorded, not thrown
    lua.execute("ClaudeGuide:On('CG_TEST', function() error('boom') end) ClaudeGuide:Fire('CG_TEST')")
    errs_saved = [e for e in ns.char.errors.values() if "boom" in e.msg]
    check("errors captured for Claude", len(errs_saved) == 1)
    lua.execute("for k, v in pairs(ClaudeGuide.char.errors) do if v.msg:find('boom') then ClaudeGuide.char.errors[k] = nil end end")

    out = "\n".join(lua.eval("table.concat(WOW.printed, '\\n')").split("\n"))
    check("printed coaching", "Herb" in out or "herb" in out)
    # no Lua errors were swallowed by the event bus
    errs = [e.where + ": " + e.msg for e in ns.char.errors.values()]
    check("no captured errors", not errs, "; ".join(errs))

    questie_contract()

    print()
    print(f"{len(failures)} failure(s)" if failures else "All tests passed.")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
