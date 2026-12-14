"""Load RidersOfBrohan in Lua 5.1 (the WoW Lua version) against a fake WoW API and test it.

Run:  python -I tests/run_tests.py
"""
import math
import os
import re
import sys
from pathlib import Path

from lupa import lua51

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ADDON = os.path.join(ROOT, "RidersOfBrohan")

failures = []


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + (f"  ({detail})" if detail and not cond else ""))
    if not cond:
        failures.append(name)


def toc_files():
    with open(os.path.join(ADDON, "RidersOfBrohan.toc"), encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and os.path.exists(os.path.join(ADDON, line.replace("\\", os.sep))):
                yield line.replace("\\", os.sep)  # per-player files (Plan/Companion) may be absent


sys.path.insert(0, os.path.join(ROOT, "mcp"))
from wowguide_mcp import wowpaths  # noqa: E402

QUESTIE = str(wowpaths.wow_dir() / "Interface" / "AddOns" / "Questie")
AUCTIONATOR = str(wowpaths.wow_dir() / "Interface" / "AddOns" / "Auctionator")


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


def perf_data_tests(lua, ns, fire):
    """Performance with the data addon loaded: event storms are debounced, BestSpot is cached."""
    lua.execute("""
        local ids = {}
        for id, q in pairs(ROBDB.quests) do
            if q.sl and q.sl[1] == 1436 and q.l and q.l >= 10 and q.l <= 16 and (q.k or q.it) then ids[#ids + 1] = id end
        end
        table.sort(ids)
        WOW.perfKeep = { level = WOW.level, map = WOW.zoneMap, px = WOW.px, py = WOW.py, time = WOW.time, printed = WOW.printed }
        WOW.level, WOW.zoneMap, WOW.px, WOW.py = 12, 1436, 0.5, 0.5
        WOW.quests = {}
        for i = 1, math.min(8, #ids) do
            local q = ROBDB.quests[ids[i]]
            WOW.quests[#WOW.quests + 1] = { title = q.n, questID = ids[i], level = q.l, isHeader = false }
        end
        RidersOfBrohan.QuestData.Invalidate()
        WOW.RunTimers() WOW.RunTimers()
        PERF = {}
        PERF_ORIG = {}
        local function wrap(t, k, name)
            local f = t[k]
            PERF_ORIG[#PERF_ORIG + 1] = { t, k, f }
            t[k] = function(...) PERF[name] = (PERF[name] or 0) + 1 return f(...) end
        end
        local ns = RidersOfBrohan
        wrap(ROBDB.DB, 'BestSpot', 'bestspot')
        wrap(ns.Guide, 'Recompute', 'recompute')
        wrap(ns.State, 'Snapshot', 'snapshot')
        wrap(ns.Tracker, 'Render', 'tracker')
        wrap(ns.Panel, 'Render', 'panel')
        function PERF_BURST(n)
            for _ = 1, n do
                ns:Fire('QUEST_LOG_UPDATE') ns:Fire('BAG_UPDATE_DELAYED') ns:Fire('UNIT_QUEST_LOG_CHANGED', 'player')
            end
        end
    """)
    nq = lua.eval("#WOW.quests")
    check("perf: test quest log has quests", nq >= 4, nq)
    lua.execute("PERF_BURST(200)")
    check("perf: a quest log storm recomputes nothing before the timers", (lua.eval("PERF.recompute") or 0) == 0)
    lua.execute("WOW.RunTimers() WOW.RunTimers()")
    got = dict(lua.eval("PERF").items())
    check("perf: 200-event storm -> one recompute", got.get("recompute", 0) == 1, got)
    check("perf: storm -> tracker and panel render once", got.get("tracker", 0) <= 1 and got.get("panel", 0) <= 1, got)
    check("perf: storm -> at most one snapshot", got.get("snapshot", 0) <= 1, got)
    check("perf: storm -> BestSpot at most once per quest", got.get("bestspot", 0) <= nq, (got, nq))
    lua.execute("PERF = {} PERF_BURST(200) WOW.RunTimers() WOW.RunTimers()")
    got = dict(lua.eval("PERF").items())
    check("perf: second storm, nothing changed -> no BestSpot (cached)", got.get("bestspot", 0) == 0 and got.get("recompute", 0) == 1, got)
    # snapshots wait for combat to end
    lua.execute("PERF = {} WOW.combat = true RidersOfBrohan:Fire('BAG_UPDATE_DELAYED') WOW.RunTimers()")
    check("perf: no snapshot in combat", (lua.eval("PERF.snapshot") or 0) == 0)
    lua.execute("WOW.combat = false RidersOfBrohan:Fire('PLAYER_REGEN_ENABLED') WOW.RunTimers()")
    check("perf: snapshot after combat", (lua.eval("PERF.snapshot") or 0) == 1)

    # spot cache: what invalidates it
    L = ns.QuestLoc
    qid = lua.eval("WOW.quests[1].questID")
    lua.execute("RidersOfBrohan.QuestLoc.ResetCache()")
    t1 = L.NearestForQuest(qid)

    def misses():
        return lua.eval("RidersOfBrohan.QuestLoc.stats.misses")
    m0 = misses()
    t1.kind, t1.note = "mutated", "mutated"
    t2 = L.NearestForQuest(qid)
    check("perf: cached spot is handed out as a copy", t2 is not None and t2.kind != "mutated" and misses() == m0, t2 and t2.kind)
    lua.execute("WOW.px = 0.505")  # 5 yards
    L.NearestForQuest(qid)
    check("perf: a few yards keeps the cache", misses() == m0)
    lua.execute("WOW.px = 0.6")  # 100 yards
    L.NearestForQuest(qid)
    check("perf: moving 100 yards recomputes", misses() == m0 + 1)
    lua.execute("WOW.level = 13")
    L.NearestForQuest(qid)
    check("perf: a level up recomputes", misses() == m0 + 2)
    ns.QuestData.Invalidate()
    L.NearestForQuest(qid)
    check("perf: quest data change recomputes", misses() == m0 + 3)
    lua.execute("RidersOfBrohan.db.wrongSpots = { { questID = 1, kind = 'giver', mapID = 1, x = 1, y = 1 } }")
    L.NearestForQuest(qid)
    check("perf: a /rob wrong report recomputes", misses() == m0 + 4)
    lua.execute("RidersOfBrohan.db.wrongSpots = {}")

    # one quest log read per pick (State.Pass), a fresh one outside
    lua.execute("""
        local S = RidersOfBrohan.State
        WOW.passSame = S.Pass(function() return S.Quests() == S.Quests() end)
        WOW.outSame = S.Quests() == S.Quests()
        WOW.passErr = pcall(S.Pass, function() error('passboom') end)
        WOW.afterErr = S.Quests() == S.Quests()
    """)
    check("perf: quest log read once inside a pass", lua.eval("WOW.passSame") is True)
    check("perf: outside a pass every read is fresh", lua.eval("WOW.outSame") is False)
    check("perf: a failing pass still ends", lua.eval("WOW.passErr") is False and lua.eval("WOW.afterErr") is False)

    # the 2-second tick rests while nothing changed
    G = ns.Guide
    lua.execute("WOW.px = 0.5 WOW.level = 12 RidersOfBrohan.Guide:Recompute() PERF = {}")

    def ticks(code):
        lua.execute("PERF = {} " + code + " RidersOfBrohan.Guide.Tick()")
        return lua.eval("PERF.recompute") or 0
    check("perf: tick right after a pick does nothing", ticks("WOW.time = WOW.time + 1") == 0)
    check("perf: standing still, 5 s later -> no recompute", ticks("WOW.time = WOW.time + 5") == 0)
    check("perf: walked 50 yards -> recompute", ticks("WOW.time = WOW.time + 5 WOW.px = 0.55") == 1)
    check("perf: standing still past IDLE -> recompute", ticks(f"WOW.time = WOW.time + {G.IDLE + 1}") == 1)
    check("perf: in combat -> no recompute", ticks("WOW.time = WOW.time + 60 WOW.px = 0.7 WOW.combat = true") == 0)
    lua.execute("WOW.combat = false")

    lua.execute("""
        for i = #PERF_ORIG, 1, -1 do local o = PERF_ORIG[i] o[1][o[2]] = o[3] end
        local k = WOW.perfKeep
        WOW.level, WOW.zoneMap, WOW.px, WOW.py, WOW.time, WOW.printed = k.level, k.map, k.px, k.py, k.time, k.printed
        RidersOfBrohan.QuestLoc.ResetCache()
    """)


def perf_tests(lua, ns):
    """/rob perf (off by default, no wrappers when off) and the SavedVariables caps."""
    P = ns.Perf
    check("perf: profiler off by default", P.on is False)
    check("perf: off = the plain functions, no wrappers",
          lua.eval("rawequal(RidersOfBrohan.Safe, RidersOfBrohan._SafePlain) and rawequal(RidersOfBrohan.Safe1, RidersOfBrohan._Safe1Plain)") is True)
    lua.execute("RidersOfBrohan:Fire('QUEST_LOG_UPDATE') WOW.RunTimers() RidersOfBrohan.Safe('perf off test', function() end)")
    check("perf: off records nothing", len(list(P.stats.keys())) == 0)
    lua.execute("WOW.perfPrinted, WOW.printed = WOW.printed, {} SlashCmdList.RIDERSOFBROHAN('perf on')")
    check("perf: /rob perf on swaps in the timed functions", P.on is True and lua.eval("rawequal(RidersOfBrohan.Safe, RidersOfBrohan._SafePlain)") is False)
    # handler owners come from the stack at registration: "EVENT (Module)"
    lua.execute("""
        local real = debugstack
        debugstack = function() return 'Interface/AddOns/RidersOfBrohan/Core.lua:90: in function On\\nInterface/AddOns/RidersOfBrohan/Modules/Guide.lua:12: in main chunk' end
        RidersOfBrohan:On('CG_PERFTEST', function() WOW.perfHit = (WOW.perfHit or 0) + 1 end)
        debugstack = real
        RidersOfBrohan:Fire('CG_PERFTEST') RidersOfBrohan:Fire('CG_PERFTEST')
        RidersOfBrohan.Safe('perf safe', function(a, b) WOW.perfArgs = a .. b end, 'x', 'y')
        RidersOfBrohan.Safe1('perf safe1', function(e) WOW.perfE = e end, 0.25)
    """)
    st = P.stats
    check("perf: event handler timed under EVENT (Module)", st["CG_PERFTEST (Guide)"] is not None and st["CG_PERFTEST (Guide)"].n == 2,
          list(st.keys()))
    check("perf: ns.Safe / Safe1 timed and still pass arguments",
          st["perf safe"] is not None and st["perf safe1"] is not None and lua.eval("WOW.perfArgs") == "xy" and lua.eval("WOW.perfE") == 0.25)
    lua.execute("""RidersOfBrohan.Perf.stats = { ['A (Guide)'] = { ms = 2, n = 1, max = 2 }, ['B (Guide)'] = { ms = 3, n = 2, max = 2 },
        tick = { ms = 1, n = 9, max = 0.2 } }""")
    rows, mods = P.Rows()
    check("perf: rows sorted by time, modules rolled up", rows[1].key == "B (Guide)" and mods[1].key == "Guide" and mods[1].ms == 5 and mods[1].n == 3,
          (rows[1].key, mods[1].key))
    lua.execute("WOW.printed = {} SlashCmdList.RIDERSOFBROHAN('perf')")
    out = lua.eval("table.concat(WOW.printed, '\\n')")
    check("perf: /rob perf prints modules and handlers", "By module" in out and "Guide" in out and "B (Guide)" in out, out)
    names = [r.name for r in ns.SelfTest.Run()[0].values()]
    check("perf: selftest has a profiler line while on", "profiler" in names)
    lua.execute("SlashCmdList.RIDERSOFBROHAN('perf off')")
    check("perf: off again restores the plain functions", P.on is False and lua.eval("rawequal(RidersOfBrohan.Safe, RidersOfBrohan._SafePlain)") is True)
    n_before = len(list(P.stats.keys()))
    lua.execute("RidersOfBrohan:Fire('CG_PERFTEST') RidersOfBrohan.Safe('perf after off', function() end)")
    check("perf: off adds no numbers", len(list(P.stats.keys())) == n_before)
    names = [r.name for r in ns.SelfTest.Run()[0].values()]
    check("perf: no profiler line in selftest when off", "profiler" not in names)
    lua.execute("SlashCmdList.RIDERSOFBROHAN('perf reset')")
    check("perf: reset clears", len(list(P.stats.keys())) == 0)
    lua.execute("WOW.printed = WOW.perfPrinted")

    # SavedVariables caps
    lua.execute("""
        WOW.capKeep, WOW.capTime, WOW.printed = WOW.printed, WOW.time, {}
        for i = 1, 60 do WOW.time = WOW.time + 1 RidersOfBrohan.Error('cap test', 'capboom ' .. i) end
        local n, newest = 0, false
        for _, e in pairs(RidersOfBrohan.char.errors) do
            if e.msg:find('capboom') then n = n + 1 if e.msg == 'capboom 60' then newest = true end end
        end
        WOW.capN, WOW.capNewest = n, newest
        for k, v in pairs(RidersOfBrohan.char.errors) do if v.msg:find('capboom') then RidersOfBrohan.char.errors[k] = nil end end
        WOW.printed, WOW.time = WOW.capKeep, WOW.capTime
    """)
    check("caps: errors capped, newest kept", lua.eval("WOW.capN") == ns.ERRORS_MAX and lua.eval("WOW.capNewest") is True, lua.eval("WOW.capN"))
    lua.execute("WOW.sk = { a = 900, b = 1100, c = 'x' } WOW.skN = RidersOfBrohan.PruneSkipped(WOW.sk, 1000)")
    check("caps: expired skips dropped", lua.eval("WOW.skN") == 2 and lua.eval("WOW.sk.b") == 1100 and lua.eval("WOW.sk.a") is None)
    lua.execute("""WOW.nodes = {} for i = 1, 310 do WOW.nodes[i] = { x = i / 1000, y = 0.5, count = (i % 7) + 1, last = i } end
        WOW.nodesDropped = RidersOfBrohan.Gathering.PruneNodes(WOW.nodes, 300)
        local min = 99 for _, n in ipairs(WOW.nodes) do if n.count < min then min = n.count end end WOW.nodesMin = min""")
    check("caps: gathered nodes capped per map, most gathered kept",
          lua.eval("#WOW.nodes") == 300 and lua.eval("WOW.nodesDropped") == 10 and lua.eval("WOW.nodesMin") >= 1)
    lua.execute("""
        local N = RidersOfBrohan.Narrator
        local long = string.rep('a', 1000)
        WOW.jr = {}
        for i = 1, 200 do WOW.jr[i] = { t = 'q' .. i, x = long, r = long, p = 'progress', s = i, d = (i % 2 == 0) and i or nil } end
        WOW.jrN = N.Trim(WOW.jr, 150, 300)
    """)
    check("caps: old handed-in journal entries shortened",
          lua.eval("#WOW.jr[2].x") == 300 and lua.eval("WOW.jr[2].p") is None and lua.eval("#WOW.jr[2].r") == 300, lua.eval("WOW.jrN"))
    check("caps: open and recent journal entries keep their text",
          lua.eval("#WOW.jr[1].x") == 1000 and lua.eval("WOW.jr[1].p") == "progress" and lua.eval("#WOW.jr[200].x") == 1000)
    check("caps: trimmed count", lua.eval("WOW.jrN") == 25, lua.eval("WOW.jrN"))
    lua.execute("WOW.pr = { a = { last = 1 }, b = { last = 3 }, c = { last = 2 } } RidersOfBrohan.Prune(WOW.pr, 2, 'last')")
    check("caps: Prune keeps the newest", lua.eval("WOW.pr.a") is None and lua.eval("WOW.pr.b") is not None and lua.eval("WOW.pr.c") is not None)


def main():
    lua = lua51.LuaRuntime(unpack_returned_tuples=True)
    lua.execute("math.atan2 = math.atan2 or math.atan")
    with open(os.path.join(ROOT, "tests", "wow_stub.lua"), encoding="utf-8") as f:
        lua.execute(f.read())

    ns = lua.eval("{}")
    load = lua.eval("function(src, name, ns) local fn, err = loadstring(src, '@' .. name) if not fn then error(err) end return fn('RidersOfBrohan', ns) end")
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
    fire(ns, "ADDON_LOADED", "RidersOfBrohan")
    ns.db.debug = True  # make the event bus print any error it catches
    # test the engine itself, not whatever personal plan is in Data/Plan.lua right now
    notes_ok = ns.Plan is not None and ns.Plan.waypoints is not None
    check("Plan plan parses", notes_ok)
    ns.Plan.waypoints = lua.eval("{}")
    ns.Plan.tips = lua.eval("{}")
    ns.SkipQuests = lua.eval("{}")
    fire(ns, "PLAYER_LOGIN")
    lua.execute("WOW.RunTimers() WOW.RunTimers()")
    check("db initialised", ns.db is not None and ns.char is not None)
    check("slash command registered", lua.eval("SlashCmdList.RIDERSOFBROHAN ~= nil"))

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
        RidersOfBrohan.Plan.updated = 'test-plan'
        RidersOfBrohan.Plan.waypoints = {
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
        RidersOfBrohan.Plan.updated = 'test-pickup'
        RidersOfBrohan.Plan.waypoints = {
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
    # /rob cleanup: preview keeps everything; "yes" drops only off-plan, unfinished quests
    lua.execute("""
        WOW.quests = {
            { title = 'Gnolls', questID = 124, level = 20, isHeader = false, done = false },
            { title = 'Fishin', questID = 95065, level = 12, isHeader = false, done = false },
            { title = 'Tinkmaster', questID = 2923, level = 20, isHeader = false, done = true },
        }
    """)
    lua.execute("SlashCmdList.RIDERSOFBROHAN('cleanup')")
    check("cleanup preview abandons nothing", lua.eval("#WOW.quests") == 3)
    lua.execute("SlashCmdList.RIDERSOFBROHAN('cleanup yes') WOW.RunTimers() WOW.RunTimers() WOW.RunTimers()")
    left = sorted(lua.eval(f"WOW.quests[{i}].questID") for i in range(1, lua.eval("#WOW.quests") + 1))
    check("cleanup drops only off-plan unfinished quest", left == [124, 2923], left)
    lua.execute("WOW.quests = {}")
    ns.Guide.Recompute(ns.Guide)
    check("turned in -> plan finished", ns.Guide.current.kind != "claude", ns.Guide.current.title)
    lua.execute("RidersOfBrohan.Plan.waypoints = {} WOW.quests = { { title = 'The Defias Brotherhood', questID = 155, level = 18, isHeader = false, done = true } }")

    # manual waypoint via slash command overrides everything
    lua.execute("SlashCmdList.RIDERSOFBROHAN('way Westfall 56 47 Sentinel Hill')")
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
    lua.execute("SlashCmdList.RIDERSOFBROHAN('clear')")

    # gathering: no skill -> learn; with skill -> zone advice
    lua.execute("SlashCmdList.RIDERSOFBROHAN('herb')")
    check("herb mode without skill", ns.Guide.current.title == "Learn Herbalism", ns.Guide.current.title)
    lua.execute("WOW.skills = { { 'Herbalism', 90, 150 } }")
    ns.Guide.Recompute(ns.Guide)
    check("herb 90 in Westfall -> sweep", ns.Guide.current.title.startswith("Sweep Westfall"), ns.Guide.current.title)

    # node recording via spell events
    lua.execute("""
        WOW.spells = { [2366] = 'Herb Gathering' }
        WOW.px, WOW.py = 0.30, 0.30
        RidersOfBrohan:Fire('UNIT_SPELLCAST_SENT', 'player', 'Briarthorn', 'guid1', 2366)
        RidersOfBrohan:Fire('UNIT_SPELLCAST_SUCCEEDED', 'player', 'guid1', 2366)
        WOW.px, WOW.py = 0.50, 0.50
        WOW.time = WOW.time + 700
    """)
    check("node recorded", lua.eval("#RidersOfBrohanDB.nodes.herb[1436]") == 1)
    check("gather spell by ID on any client language", ns.GatherKind(2575, "Bergbau") == "mine" and ns.GatherKind(11993, None) == "herb"
          and ns.GatherKind(99999, "Mining") == "mine" and ns.GatherKind(99999, "Bergbau") is None)
    lua.execute("""
        WOW.spells = { [2368] = 'Kräutersammeln' }
        WOW.px, WOW.py = 0.70, 0.70
        RidersOfBrohan:Fire('UNIT_SPELLCAST_SENT', 'player', 'Wilddornrose', 'guid2', 2368)
        RidersOfBrohan:Fire('UNIT_SPELLCAST_SUCCEEDED', 'player', 'guid2', 2368)
        WOW.px, WOW.py = 0.50, 0.50
    """)
    check("node recorded from a German herb cast (by spell ID)", lua.eval("#RidersOfBrohanDB.nodes.herb[1436]") == 2)
    lua.execute("table.remove(RidersOfBrohanDB.nodes.herb[1436], 2)")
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
        C_Item.GetDetailedItemLevelInfo = function() return 8 end
        C_Reputation.GetNumFactions = function() return 2 end
        C_Reputation.GetFactionDataByIndex = function(i)
            if i == 1 then return { factionID = 469, name = "Alliance", isHeader = true } end
            return { factionID = 72, name = "Stormwind", isHeader = false, reaction = 5,
                currentReactionThreshold = 3000, nextReactionThreshold = 9000, currentStanding = 4500 }
        end
    """)
    snap = ns.State.Snapshot()
    prof = snap.profile
    check("profile without error", prof is not None and prof.error is None, prof and prof.error)
    check("profile completed quests sorted", list(prof.completed.values()) == [5, 7, 783])
    check("profile gear", prof.gear[1].id == 2589 and prof.gear[1].durability == 75 and prof.gear[1].name == "Linen Cloth Staff")
    check("profile reputation skips headers", len(prof.reputation) == 1 and prof.reputation[1].name == "Stormwind")
    check("profile hearth + race name", prof.hearth == "Darkshire" and prof.raceName == "Human")
    lua.execute("WOW.realUnitRace = UnitRace function UnitRace() return 'Elfo de la noche', 'NightElf' end")
    check("race name is English on a non-English client", ns.State.RaceName() == "Night Elf")
    lua.execute("UnitRace = WOW.realUnitRace")

    # Forever / locale correctness (2026-12-12 code review)
    lua.execute("WOW.keptSkills = WOW.skills WOW.skills = { { 'Herbalism', 90, 150 }, { 'Alchemy', 40, 75 } }")
    profs = ns.State.Professions()
    check("professions: each listed once, keyed by English name via skill ID",
          len(list(profs.keys())) == 2 and profs.Herbalism.rank == 90 and profs.Alchemy.id == 171)
    lua.execute("WOW.skills = WOW.keptSkills")
    check("zone key: English name from the map ID", ns.Map.Key(1436) == "Westfall" and ns.Map.IdByName("westfall") == 1436)
    lua.execute("WOW.realInfo = C_Map.GetMapInfo C_Map.GetMapInfo = function(id) local m = WOW.realInfo(id) "
                "if m and id == 1436 then return setmetatable({ name = 'Páramos de Poniente' }, { __index = m }) end return m end")
    check("zone key stays English on a Spanish client", ns.Map.Key(1436) == "Westfall" and ns.Map.CurrentZone() == "Westfall"
          and ns.Map.Name(1436) == "Páramos de Poniente")
    lua.execute("C_Map.GetMapInfo = WOW.realInfo")
    check("own loot lines only", ns.Panel.IsOwnLoot("You receive loot: |Hitem:2589|h[Linen Cloth]|hx2")
          and ns.Panel.IsOwnLoot("You create: [Minor Healing Potion].") and not ns.Panel.IsOwnLoot("Bob receives loot: [Linen Cloth]."))
    lua.execute("WOW.keptLoot = LOOT_ITEM_SELF LOOT_ITEM_SELF = 'Recibes botín: %s' RidersOfBrohan.Panel._resetLoot()")
    check("own loot matches the client's own language", ns.Panel.IsOwnLoot("Recibes botín: [Lino]"))
    lua.execute("LOOT_ITEM_SELF = WOW.keptLoot RidersOfBrohan.Panel._resetLoot()")
    check("npc ID from an obfuscated GUID", ns.Guide.NpcFromGUID("Creature-0-a1b2-c3-1436-235-0000ZZ9F") == 235
          and ns.Guide.NpcFromGUID("Player-1-0ABC") is None)
    check("non-wearables have no gear slot", ns.State.EquipSlot("INVTYPE_NON_EQUIP_IGNORE") is None
          and ns.State.EquipSlot("") is None and ns.State.EquipSlot("INVTYPE_HEAD") == "INVTYPE_HEAD")
    lua.execute("WOW.watched = { name = 'Stormwind', reaction = 5, currentReactionThreshold = 3000, nextReactionThreshold = 9000, currentStanding = 4500 }")
    ctx = ns.Panel.Context()
    check("window shows the watched reputation (C_Reputation)", ctx.rep == "Stormwind: Friendly, 1500 / 6000.", ctx.rep)
    lua.execute("WOW.watched = nil")
    missing = lua.eval("""(function()
        local ns, names, miss = RidersOfBrohan, {}, {}
        for z in pairs(ns.Zones) do names[z] = true end
        for _, steps in pairs(ns.Routes) do for _, st in ipairs(steps) do for _, z in ipairs(st.zones) do names[z] = true end end end
        for _, z in pairs(ns.StartZones) do names[z] = true end
        for _, kind in pairs(ns.GatherZones) do for _, b in ipairs(kind) do for _, z in ipairs(b[3] or {}) do names[z] = true end end end
        names["@start"] = nil
        local known = {}
        for _, n in pairs(ns.ZoneIDs) do known[n] = true end
        for z in pairs(names) do if not known[z] then miss[#miss + 1] = z end end
        table.sort(miss)
        return table.concat(miss, ", ")
    end)()""")
    check("every zone our data names has a map ID (non-English clients)", missing == "", missing)

    # tracker + tooltips work from the quest log alone
    lua.execute("WOW.quests = { { title = 'Gnolls', questID = 124, level = 20, isHeader = false } }")
    lines = [l.text for l in ns.Tracker.Lines().values()]
    check("tracker without data", any("Gnolls" in t for t in lines), lines)
    lua.execute("SlashCmdList.RIDERSOFBROHAN('tracker on')")
    check("tracker on command", ns.db.trackerOn is True)
    lua.execute("SlashCmdList.RIDERSOFBROHAN('tracker off')")
    tl = [l.text for l in ns.QuestTooltips.LinesFor("Defias Thug").values()]
    check("mob tooltip shows quest progress", tl == ["Quest: Gnolls 3/8"], tl)
    check("unrelated mob has no line", len(list(ns.QuestTooltips.LinesFor("Murloc").values())) == 0)
    lua.execute("WOW.quests = {}")

    # quest data + map pins: idle without RidersOfBrohan_Data, live with it
    check("pins idle without data", ns.QuestData.Ready() is False and len(list(ns.Pins.Collect(1431).values())) == 0)
    dbdir = os.path.join(ROOT, "RidersOfBrohan_Data")
    if os.path.exists(os.path.join(dbdir, "Quests.lua")):
        dbns = lua.table()
        for line in Path(os.path.join(dbdir, "RidersOfBrohan_Data.toc")).read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#"):
                lua.execute("return function(...) " + Path(os.path.join(dbdir, line)).read_text(encoding="utf-8") + "\nend")("RidersOfBrohan_Data", dbns)
        lua.execute("C_QuestLog.GetAllCompletedQuestIDs = function() return {} end WOW.level = 24 WOW.quests = {}")
        ns.QuestData.Load()
        ns.QuestData.Invalidate()
        check("quest data ready", ns.QuestData.Ready() is True)
        lua.execute("WOW.quests = { { title = 'The Visiting Mage', questID = 93464, level = 38, isHeader = false }, { title = 'The Night Watch', questID = 56, level = 24, isHeader = false } }")
        tl = [l.text for l in ns.QuestTooltips.LinesFor("Defias Thug").values()]
        check("tooltip marks a quest new in Forever, not a Classic one",
              tl == ["Quest: The Visiting Mage 3/8 (new in Forever)", "Quest: The Night Watch 3/8"], tl)
        lua.execute("WOW.quests = {}")
        pins = list(ns.Pins.Collect(1431).values())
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
        check("quest locations from RidersOfBrohan_Data", L.Source() == "RidersOfBrohan_Data")
        fin = L.FinisherForQuest(56)
        check("turn-in location for Night Watch", fin is not None and fin.mapID == 1431 and fin.npc == "Commander Althea Ebonlocke")
        lua.execute("WOW.quests[1].done = false")
        near = L.NearestForQuest(56)
        check("nearest objective is a skeleton camp in Duskwood", near is not None and near.mapID == 1431 and "Skeletal" in (near.npc or ""), near and near.npc)
        # objectives done by the quest's own numbers, not the (localized) objective text; read once per frame
        lua.execute("""WOW.realObjectives = C_QuestLog.GetQuestObjectives WOW.objCalls = 0
            C_QuestLog.GetQuestObjectives = function(id) WOW.objCalls = WOW.objCalls + 1
                return { { text = 'Skelettkrieger getötet: 8/8', type = 'monster', finished = true, numFulfilled = 8, numRequired = 8 },
                         { text = 'Skelettmagier getötet: 2/6', type = 'monster', finished = false, numFulfilled = 2, numRequired = 6 } } end
            GetLocale = function() return 'deDE' end""")
        ns.Pins.ResetProgress()
        pins = list(ns.Pins.Collect(1431).values())
        check("pins: a finished kill objective (by type and count) loses its camps", not any(p.kind == "objective" and p.npc == 48 for p in pins)
              and any(p.kind == "objective" and p.npc == 203 for p in pins))
        lua.execute("WOW.objCalls = 0")
        near = L.NearestForQuest(56)
        L.ObjectiveSpots(56)
        check("arrow skips the finished kill objective on a German client", near is not None and near.npc == "Skeletal Mage", near and near.npc)
        check("quest objectives read once per quest per frame", lua.eval("WOW.objCalls") == 0, lua.eval("WOW.objCalls"))
        lua.execute("C_QuestLog.GetQuestObjectives = WOW.realObjectives GetLocale = nil")
        ns.Pins.ResetProgress()
        DF = ns.Pins.DoneFrom
        want = lua.eval("{ kills = { { 48, 8, 'Skeletal Warrior' }, { 203, 6, 'Skeletal Mage' } }, items = { { 900, 5, 'Bone Dust' } } }")
        cnt = lua.eval("function(id) return id == 900 and 5 or 0 end")
        r = DF(want, lua.eval("{ { type = 'monster', numFulfilled = 3, numRequired = 8 }, { type = 'monster', numFulfilled = 6, numRequired = 6 } }"), cnt, False)
        check("done: kills matched in order by count, items by what you carry", r.kills[1] is False and r.kills[2] is True and r["items"][900] is True)
        r = DF(want, lua.eval("{ { type = 'monster', numFulfilled = 6, numRequired = 6 }, { type = 'monster', numFulfilled = 3, numRequired = 8 } }"), cnt, False)
        check("done: client lists kills in another order -> paired by count", r.kills[1] is False and r.kills[2] is True)
        same = lua.eval("{ kills = { { 48, 5, 'Skeletal Warrior' }, { 203, 6, 'Skeletal Mage' } }, items = {} }")
        r = DF(same, lua.eval("{ { type = 'monster', numFulfilled = 5, numRequired = 5 }, { type = 'monster', numFulfilled = 0, numRequired = 5 } }"), cnt, False)
        check("done: counts disagree and are ambiguous -> nothing marked done", r.kills[1] is False and r.kills[2] is False)
        objs = lua.eval("{ { text = 'Skeletal Mage slain: 6/6', finished = true }, { text = 'Bone Dust: 1/5', finished = false } }")
        r = DF(want, objs, lua.eval("function() return 0 end"), True)
        check("done: no objective types -> English text match as a last resort", r.kills[2] is True and r.kills[1] is False and r["items"][900] is False)
        r = DF(want, objs, lua.eval("function() return 0 end"), False)
        check("done: no text matching on other languages", r.kills[2] is False)
        # level-aware camps: Westfall Stew's meat drops from 10-32 mobs; a level 13 goes to an at-level one
        lua.execute("WOW.level = 13 WOW.zoneMap = 1436 WOW.px = 0.56 WOW.py = 0.47 WOW.quests = { { title = 'Westfall Stew', questID = 38, level = 13, isHeader = false, done = false } }")
        ns.QuestData.Invalidate()
        near = L.NearestForQuest(38)
        check("level 13 sent to an at-level stew mob, not the 30+ one", near is not None and near.hi is not None and near.hi <= 15 and near.fit in ("even", "easy"), near and (near.npc, near.lo, near.hi))
        check("spot text names the mob level", "level" in (L.SpotText(near) or "") and "your level" in L.SpotText(near), L.SpotText(near))
        est = lua.eval("{ npc = 'Ridge Stalker', lo = 21, hi = 22, fit = 'even', est = 'quest' }")
        check("an estimated level says 'about'", "about level 21-22" in L.SpotText(est), L.SpotText(est))
        spots = list(L.ObjectiveSpots(38).values())
        check("the high camp is still listed, just last", any((s.lo or 0) >= 28 for s in spots) and spots[0].hi < 28)
        # town batching: standing at a giver, about to walk out - pick up the quest done at the same place first
        G, DB = ns.Guide, ns.QuestData.db.DB
        found = None
        lua.execute("WOW.quests = {}")
        for lvl, zm in ((8, 1429), (13, 1436), (18, 1433), (6, 1426), (10, 1411), (8, 1438)):
            lua.execute(f"WOW.level = {lvl}")
            ns.QuestData.Invalidate()
            who = ns.QuestData.Who()
            ids = [i for i in ns.QuestData.Available().values() if ns.QuestData.Quest(i).sl and ns.QuestData.Quest(i).sl[1] == zm and (ns.QuestData.Quest(i).k or ns.QuestData.Quest(i).it)]
            for g in DB.GroupByArea(lua.table_from(ids), who).values():
                if len(g.ids) < 2:
                    continue
                a, b = g.ids[1], g.ids[2]
                qa, qb = ns.QuestData.Quest(a), ns.QuestData.Quest(b)
                if qa.sl[1] == qb.sl[1] and (qa.sl[2] - qb.sl[2]) ** 2 + (qa.sl[3] - qb.sl[3]) ** 2 < 49 and (qa.sl[2] - g.area.x) ** 2 + (qa.sl[3] - g.area.y) ** 2 > 400:
                    found = (lvl, zm, a, b, g.area)
                    break
            if found:
                break
        check("found two quests from one town done at one camp", found is not None)
        if found:
            lvl, zm, a, b, area = found
            qa = ns.QuestData.Quest(a)
            lua.execute(f"WOW.level = {lvl} WOW.zoneMap = {zm} WOW.px = {qa.sl[2] / 100} WOW.py = {qa.sl[3] / 100}")
            lua.execute(f"WOW.quests = {{ {{ title = 'A', questID = {a}, level = {lvl}, isHeader = false, done = false }} }}")
            ns.QuestData.Invalidate()
            Op = ns.Opportunity
            realJ = Op.Judge
            Op.Judge = lua.eval("function() return 'do', 'test', 1 end")
            tgt = L.NearestForQuest(a)
            tgt.title = "A"
            G.BATCH_TRIP = 50  # the stub's maps are small: 1.0 of a map is a few hundred yards
            r = G.BatchPickup(tgt)
            bt, bline = r if isinstance(r, tuple) else (r, None)
            if bt is None:
                qb = ns.QuestData.Quest(b)
                print("     debug:", a, b, "trip", ns.Map.FromPlayer(tgt.mapID, tgt.x, tgt.y), "giver", ns.Map.FromPlayer(qb.sl[1], qb.sl[2] / 100, qb.sl[3] / 100), "avail", b in list(ns.QuestData.Available().values()))
            check("batching: pick up the same-camp quest before leaving town", bt is not None and bt.kind == "pickup" and bt.key.startswith("a"), bline)
            lua.execute(f"WOW.px = {tgt.x} WOW.py = {tgt.y}")
            check("batching: not once you're already at the camp", G.BatchPickup(tgt) is None)
            Op.Judge = realJ
            G.BATCH_TRIP = 300
        lua.execute("WOW.level = 24 WOW.zoneMap = 1431 WOW.px = 0.73 WOW.py = 0.46 WOW.quests = {}")
        ns.QuestData.Invalidate()
        # never "go back to the giver" for work we can't place (it sent a player to Millstipe without the hand)
        where = lambda i: lua.eval("function(L, i) local t, why = L.NearestForQuest(i) return { t = t, why = why } end")(L, i)  # noqa: E731
        r = where(377)
        check("dungeon quest has no arrow spot", r.t is None and r.why == "dungeon", (r.t and r.t.npc, r.why))
        r = where(96139)
        check("item we can't place -> unknown, not the giver", r.t is None and r.why == "unknown", (r.t and r.t.npc, r.why))
        r = where(94)
        check("explore quest ending at its giver / unknown item -> unknown", r.t is None and r.why == "unknown", r.why)
        r = where(5)
        check("talk-to quest still points at who to talk to", r.t is not None and r.t.npc == "Chef Grual", r.t and r.t.npc)
        lua.globals().ns_test = ns
        wrong = lua.execute("""
            local L, QD = ns_test.QuestLoc, ns_test.QuestData
            local bad, total = 0, 0
            for id, q in pairs(QD.db.quests) do
                local self = false -- a few quests really are about the giver (fight or watch them)
                for _, k in ipairs(q.k or {}) do self = self or k[1] == q.e end
                if q.e and q.e == q.s and not self then
                    total = total + 1
                    local t = L.NearestForQuest(id)
                    local n = QD.NPC(q.e)
                    if t and q.el and t.npc == (n and n.n) and t.x == q.el[2] / 100 and t.y == q.el[3] / 100 then bad = bad + 1 end
                end
            end
            return { bad = bad, total = total }
        """)
        check("no unfinished quest anywhere points back at its own giver", wrong.total > 1000 and wrong.bad == 0, (wrong.bad, wrong.total))
        lua.execute("""WOW.keepQ, WOW.keepP = WOW.quests, WOW.printed WOW.printed = {}
            WOW.quests = { { title = 'Crime and Punishment', questID = 377, level = 26, isHeader = false } }""")
        keepPlan, ns.Plan = ns.Plan, None
        keepMode, ns.char.mode = ns.char.mode, "level"
        ns.QuestData.Invalidate()
        ns.Guide.manual = None
        ns.Guide.Recompute(ns.Guide)
        ns.Guide.Recompute(ns.Guide)
        cur, said = ns.Guide.current, lua.eval("table.concat(WOW.printed, '\\n')")
        check("arrow ignores the dungeon quest", cur is None or cur.key != "q377", cur and cur.title)
        check("and says why once, with the dungeon", said.count("is a dungeon quest") == 1 and "The Stockade" in said, said[:300])
        # stacking: everything in town, then the shared spot, then back; nothing above your level.
        # Own little world so the rules are tested, not the data. Stub maps are 1000 yards wide.
        lua.execute("""
            local L, O, QD = ns_test.QuestLoc, ns_test.Opportunity, ns_test.QuestData
            WOW.keep = { L.NearestForQuest, L.FinisherForQuest, L.AvailableQuests, O.Judge, QD.Quest, ns_test.SkipQuests, WOW.level, WOW.zoneMap, WOW.px, WOW.py, GetTime }
            ns_test.SkipQuests = {}
            WOW.work, WOW.home, WOW.offer = {}, {}, {}
            local function P(s) return s and { mapID = 1436, x = s[1], y = s[2], npc = s[3] } end
            L.NearestForQuest = function(i) local t = P(WOW.work[i]) return t, not t and "unknown" or nil end
            L.FinisherForQuest = function(i) return P(WOW.home[i] or { 0.1, 0.1, "Giver" }) end
            L.AvailableQuests = function() local o = {} for i, v in pairs(WOW.offer) do o[#o + 1] = { questID = i, name = "Q" .. i, level = v[3], target = P(v) } end return o end
            O.Judge = function(_, c) return c.lvl and c.lvl > 26 and "later" or "do", "", 1 end
            WOW.keepCtx, O.Context = O.Context, function(q) return { lvl = q.l } end
            QD.Quest = function(i) return { n = "Q" .. i, s = 1, e = 1, l = WOW.offer[i] and WOW.offer[i][3] } end
            WOW.level, WOW.zoneMap = 23, 1436
            WOW.clock = 100000
            GetTime = function() return WOW.clock end
            WOW.log = function(...) WOW.quests = {} for _, v in ipairs({ ... }) do WOW.quests[#WOW.quests + 1] = { questID = v[1], title = "Q" .. v[1], level = v[2], done = v[3] or false, isHeader = false, suggestedGroup = v[4] } end end
            WOW.at = function(x, y) WOW.px, WOW.py = x, y WOW.clock = WOW.clock + 60 ns_test.Guide:Recompute() return ns_test.Guide.current and ns_test.Guide.current.key end
        """)
        go = lambda x, y: lua.globals().WOW.at(x, y)  # noqa: E731
        lua.execute("""WOW.work = { [1] = { 0.6, 0.1 }, [2] = { 0.7, 0.1 }, [3] = { 0.1, 0.45 }, [4] = { 0.65, 0.2 }, [5] = { 0.3, 0.1 } }
            WOW.offer = { [4] = { 0.12, 0.1, 24 } } WOW.log({ 1, 23 }, { 2, 24 }, { 3, 23 })""")
        check("stack: takes the quest in town before leaving", go(0.1, 0.1) == "a4", ns.Guide.current.title)
        lua.execute("WOW.offer = {} WOW.log({ 1, 23 }, { 2, 24 }, { 3, 23 }, { 4, 24 })")
        check("stack: goes where three quests overlap, not to the nearest single one", go(0.1, 0.1) in ("q1", "q4"), ns.Guide.current.title)
        check("stack: says what else is there", "+2 quests here" in ns.Guide.current.note, ns.Guide.current.note)
        lua.execute("WOW.log({ 1, 23, true }, { 2, 24 }, { 3, 23 }, { 4, 24 })")
        check("stack: one done, stays for the others next door", go(0.6, 0.1) in ("q2", "q4"), ns.Guide.current.title)
        lua.execute("WOW.log({ 1, 23, true }, { 2, 24, true }, { 4, 24, true })")
        check("stack: all done -> hand in together", go(0.6, 0.1) in ("q1", "q2", "q4") and ns.Guide.current.kind == "turnin", ns.Guide.current.title)
        lua.execute("WOW.log({ 5, 25 }, { 1, 23 })")
        check("level: 2 above you comes after the easier one", go(0.1, 0.1) == "q1", ns.Guide.current.title)
        lua.execute("WOW.printed = {} WOW.log({ 5, 27 }, { 1, 23 })")
        check("level: 4 above you waits", go(0.1, 0.1) == "q1" and go(0.3, 0.1) == "q1", ns.Guide.current.title)
        check("level: and says when it comes back", "again at level 24" in lua.eval("table.concat(WOW.printed, ' ')"), lua.eval("table.concat(WOW.printed, ' ')")[:300])
        lua.execute("WOW.offer = {} WOW.log({ 5, 17 }, { 3, 23 })")
        check("level: a quest 6 below you comes after the others, even when it's nearer", go(0.1, 0.1) == "q3", ns.Guide.current.title)
        lua.execute("WOW.log({ 5, 17 })")
        check("level: alone in the log it's still shown, and says why it's poor", go(0.1, 0.1) == "q5" and "almost no XP" in ns.Guide.current.note, ns.Guide.current.note)
        lua.execute("WOW.log({ 5, 0 }, { 3, 23 })")
        check("level: a quest without a level isn't called low", go(0.1, 0.1) == "q5", ns.Guide.current.title)
        lua.execute("WOW.log({ 1, 23 })")
        lua.execute("WOW.offer = { [4] = { 0.12, 0.1, 27 } }")
        check("level: never offers a quest 4 above you", go(0.1, 0.1) == "q1", ns.Guide.current.title)
        lua.execute("WOW.offer = { [4] = { 0.5, 0.1, 24 } } WOW.log({ 1, 23 })")
        check("stack: short detour for one more quest in the same area", go(0.1, 0.1) == "a4", ns.Guide.current.title)
        lua.execute("""
            local L, O, QD, k = ns_test.QuestLoc, ns_test.Opportunity, ns_test.QuestData, WOW.keep
            L.NearestForQuest, L.FinisherForQuest, L.AvailableQuests, O.Judge, QD.Quest, O.Context = k[1], k[2], k[3], k[4], k[5], WOW.keepCtx
            ns_test.SkipQuests, WOW.level, WOW.zoneMap, WOW.px, WOW.py, GetTime = k[6], k[7], k[8], k[9], k[10], k[11]
        """)
        ns.Plan, ns.char.mode = keepPlan, keepMode
        lua.execute("WOW.quests, WOW.printed = WOW.keepQ, WOW.keepP")
        ns.QuestData.Invalidate()
        av = list(L.AvailableQuests(24, 20).values())
        check("available quests with targets", len(av) > 0 and all(a.target and a.target.mapID for a in av))
        check("no gray quests offered", all(a.level == 0 or a.level >= 19 for a in av))
        # /rob recipes
        lua.execute("WOW.keepPrinted = WOW.printed WOW.printed = {} WOW.realSkill = ns_State_Skill")
        realSkill = ns.State.Skill
        ns.State.Skill = lua.eval("function(n) if n == 'Alchemy' then return 60, 75 end end")
        ns.QuestData.Recipes("alch")
        out = lua.eval("table.concat(WOW.printed, '\\n')")
        check("/rob recipes alchemy lists recipes with reagents", "Alchemy 60/75" in out and "x " in out and "Empty Vial" in out, out[:300])
        check("/rob recipes says how many you carry and where to learn", "(have 0)" in out and "can make 0" in out and "learn it:" in out, out[:300])
        line = ns.QuestData.RecipeLine(lua.eval("{ rec = { re = { { 1, 2 }, { 2, 1 } } } }"),
                                       lua.eval("function(id) return id == 1 and 'Peacebloom' or 'Empty Vial' end"),
                                       lua.eval("function(id) return id == 1 and 5 or 3 end"))
        check("recipe line: reagents you carry and how many you can make", line == "2x Peacebloom (have 5), 1x Empty Vial (have 3) - can make 2", line)
        first = list(ns.QuestData.db.DB.LevelingRecipes("Alchemy", 60, None, 4).values())[0]
        lua.execute(f"WOW.knownSpells = {{ [{first.id}] = true }}")
        lua.execute("WOW.printed = {}")
        ns.QuestData.Recipes("alch")
        out = lua.eval("table.concat(WOW.printed, '\\n')")
        check("/rob recipes marks a recipe you know", "you know it" in out, out[:300])
        lua.execute("WOW.knownSpells = nil")
        lua.execute("WOW.printed = {}")
        ns.QuestData.Recipes("alch")
        check("/rob recipes asks to open the profession window once", "Open your Alchemy window once" in lua.eval("table.concat(WOW.printed, ' ')"))
        # the profession window's list (C_TradeSkillUI) is cached per profession by skill line, not name
        lua.execute(f"""C_TradeSkillUI = {{
            GetBaseProfessionInfo = function() return {{ professionID = 2823, parentProfessionID = 171, professionName = 'Alquimia' }} end,
            GetAllRecipeIDs = function() return {{ {first.id}, 99999 }} end,
            GetRecipeInfo = function(id) return {{ recipeID = id, learned = id == {first.id} }} end }}
            RidersOfBrohan.char.recipes = nil
            RidersOfBrohan:Fire('TRADE_SKILL_SHOW') WOW.RunTimers() WOW.printed = {{}}""")
        rec = ns.char.recipes
        check("profession window: learned recipes cached under the English profession", rec is not None and rec.Alchemy is not None
              and rec.Alchemy[first.id] is True and rec.Alchemy[99999] is None)
        ns.QuestData.Recipes("alch")
        out = lua.eval("table.concat(WOW.printed, '\\n')")
        check("/rob recipes knows recipes from the profession window", "you know it" in out and "Open your" not in out, out[:300])
        check("snapshot lists the window's recipes for the AI", ns.State.Profile().recipes.Alchemy[1] == first.id)
        lua.execute("C_TradeSkillUI = nil RidersOfBrohan.char.recipes = nil WOW.printed = {}")
        check("profession name: empty text is no profession", ns.QuestData.ProfessionName("") is None and ns.QuestData.ProfessionName("  ") is None
              and ns.QuestData.ProfessionName("tail") == "Tailoring")
        # only Tailoring learned: the no-argument form must show Tailoring, not the first name in the list
        ns.State.Skill = lua.eval("function(n) if n == 'Tailoring' then return 60, 75 end end")
        ns.QuestData.Recipes("")
        out = lua.eval("table.concat(WOW.printed, ' ')")
        check("/rob recipes with no arg uses your professions", "Tailoring 60/75" in out and "Alchemy" not in out, out[:200])
        ns.State.Skill = realSkill
        # /rob find
        lua.execute("WOW.printed = {}")
        hits = ns.QuestData.Find("innkeeper")
        check("/rob find innkeeper", hits is not None and "1." in lua.eval("table.concat(WOW.printed, ' ')"))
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
        # auction house: the maths, what's listed, filling in Blizzard's window - and never posting
        A = ns.Auction
        check("ah: matches the cheapest, ignores silly prices", A.SafePrice(127, 143) == 127 and A.SafePrice(1, 100) == 70 and A.SafePrice(900, 100) == 150 and A.SafePrice(None, 80) == 80)
        check("ah: must beat the vendor after the cut", A.Gain(130, 33, 56) == 5068 and A.Gain(34, 33, 500) is None and A.Gain(50, 10, 2) is None)
        lua.execute("""
            WOW.items = { [2592] = { name = 'Wool Cloth', quality = 1, sellPrice = 33 }, [1015] = { name = 'Lean Wolf Flank', quality = 1, sellPrice = 5 },
                          [9] = { name = 'Junk', quality = 0, sellPrice = 1 }, [10] = { name = 'Cheap', quality = 1, sellPrice = 100 } }
            WOW.bag = { ['0:1'] = { id = 2592, count = 20 }, ['0:2'] = { id = 2592, count = 5 }, ['0:3'] = { id = 1015, count = 10 },
                        ['0:4'] = { id = 9, count = 5 }, ['1:1'] = { id = 10, count = 5 } }
            local prices = { [2592] = { 127, 143 }, [1015] = { 300, 300 }, [9] = { 900, 900 }, [10] = { 101, 101 } }
            TSM_API = { ToItemString = function(l) return tonumber(tostring(l):match("item:(%d+)")) or l end,
                GetCustomPriceValue = function(s, i) return prices[i] and prices[i][s == "dbmarket" and 2 or 1] end }
            WOW.quests = { { title = 'Kabobs', questID = 90, isHeader = false, done = false } }
            RidersOfBrohan.QuestData.Invalidate()
            UIParent.GetWidth = function() return 2000 end
            UIParent.GetLeft = function() return 0 end
            WOW.posted = 0
            C_AuctionHouse = { SupportsCopperValues = function() return true end, PostItem = function() WOW.posted = WOW.posted + 1 end,
                PostCommodity = function() WOW.posted = WOW.posted + 1 end, GetCommoditySearchResultInfo = function() return { unitPrice = 120 } end }
            local itemID = C_Item.GetItemID
            C_Item.GetItemID = function(loc) return loc.id end
            ItemLocation = { CreateFromBagAndSlot = function(_, b, s) return { id = WOW.bag[b .. ":" .. s].id, IsValid = function() return true end } end }
            local function Sell()
                local s = { PriceInput = { v = 0 }, QuantityInput = {} }
                function s.PriceInput:SetAmount(v) self.v = v end
                function s.PriceInput:GetAmount() return self.v end
                function s.QuantityInput:SetQuantity(v) self.v = v end
                function s:GetItem() return self.item end
                function s:GetMaxQuantity() return 25 end
                function s:UpdatePostState() end
                return s
            end
            AuctionHouseFrame = { CommoditiesSellFrame = Sell(), ItemSellFrame = Sell(), left = 10, IsVisible = function() return true end,
                GetLeft = function(self) return self.left end, SetPostItem = function(self, loc) self.CommoditiesSellFrame.item = loc end }
        """)
        sug = list(A.Suggestions().values())
        check("ah: only what beats the vendor, stacks joined, quest items marked keep",
              [(e.name, e.count, bool(e.keep)) for e in sug] == [("Wool Cloth", 25, False), ("Lean Wolf Flank", 10, True)], [(e.name, e.count, e.keep) for e in sug])
        lua.execute("RidersOfBrohan:Fire('AUCTION_HOUSE_SHOW')")
        check("ah: list shows next to the window", A.Refresh() == 2)
        A.Fill(sug[0])
        sell = lua.eval("AuctionHouseFrame.CommoditiesSellFrame")
        check("ah: click fills in item, amount and price", (sell.item.id, sell.QuantityInput.v, sell.PriceInput.v) == (2592, 25, 127))
        lua.execute("RidersOfBrohan:Fire('COMMODITY_SEARCH_RESULTS_UPDATED', 2592)")
        check("ah: live price replaces ours", sell.PriceInput.v == 120)
        A.Fill(sug[0])
        lua.execute("AuctionHouseFrame.CommoditiesSellFrame.PriceInput:SetAmount(999) RidersOfBrohan:Fire('COMMODITY_SEARCH_RESULTS_UPDATED', 2592)")
        check("ah: never overrides a price you typed", sell.PriceInput.v == 999)
        lua.execute("AuctionHouseFrame.left = -5000")
        check("ah: list hides when TSM covers the window", A.Refresh() == 0)
        check("ah: nothing was ever posted", lua.eval("WOW.posted") == 0)
        lua.execute("RidersOfBrohan:Fire('AUCTION_HOUSE_CLOSED') AuctionHouseFrame = nil TSM_API = nil WOW.bag = {} WOW.quests = {} RidersOfBrohan.QuestData.Invalidate()")

        # focus: map modes, gathering hotspots, extra quests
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
        check("judge: too high -> later, with the level to come back at", v == "later" and "come back at level 10" in why, why)
        v, why, _ = O.Judge(lua.eval("{ l = 6, xp = 450, im = 1 }"), lua.eval("{ level = 6, xpMax = 2800 }"))
        check("judge: dungeon quest -> group", v == "group" and "dungeon" in why, why)
        v, why, _ = O.Judge(lua.eval("{ l = 6, xp = 450, k = { { 1, 1 } } }"), lua.eval("{ level = 6, xpMax = 2800, kind = 'group' }"))
        check("judge: elite objective -> group", v == "group" and "elite" in why, why)
        v, why, _ = O.Judge(lua.eval("{ l = 6, xp = 450, k = { { 1, 1 } } }"), lua.eval("{ level = 10, xpMax = 2800, kind = 'group', turninNear = true }"))
        check("judge: elite quest soloable 4 levels later", v == "do", why)
        v, why, _ = O.Judge(lua.eval("{ l = 6, xp = 120, it = { { 1, 10 } } }"), lua.eval("{ level = 6, xpMax = 2800, turninNear = true, dropChance = 0.3, completionist = true }"))
        check("judge: completionist keeps an in-area quest at your level", v == "do" and "finishing this area" in why, why)
        v, why, _ = O.Judge(lua.eval("{ l = 14, xp = 900, it = { { 1, 3 } } }"), lua.eval("{ level = 14, xpMax = 12900, turninNear = true, completionist = true, spot = { fit = 'deadly', hi = 29 } }"))
        check("judge: every camp 4+ levels up -> later, with the level to come back", v == "later" and "27" in why, why)
        v, why, _ = O.Judge(lua.eval("{ l = 14, xp = 900, k = { { 1, 3 } } }"), lua.eval("{ level = 14, xpMax = 12900, turninNear = true, completionist = true, spot = { fit = 'hard', hi = 16 } }"))
        check("judge: a named mob 2 levels up is still do", v == "do", why)
        v, why, _ = O.Judge(lua.eval("{ l = 6, xp = 200, k = { { 1, 6 } } }"), lua.eval("{ level = 6, xpMax = 2800, turninNear = false }"))
        check("judge: turn-in far -> skip", v == "skip" and "far" in why, why)
        # camping coach (pure)
        Camp = ns.Camp
        def advice(ctx):
            return {a.key: a.text for a in Camp.Advice(lua.eval(ctx)).values()}
        a = advice("{ level = 5, class = 'WARRIOR', professions = {}, restedPct = 0, quests = { unlocked = false, outdoors = 95998, course = {} }, outdoorsWhere = 'from Sam' }")
        check("camp: not unlocked -> points to The Great Outdoors, nothing else", list(a) == ["unlock"] and "The Great Outdoors" in a["unlock"], a)
        a = advice("{ level = 3, class = 'WARRIOR', professions = {}, quests = { unlocked = false, outdoors = 95998, course = {} } }")
        check("camp: too low to unlock -> quiet", a == {}, a)
        a = advice("{ level = 16, class = 'MAGE', professions = { Leatherworking = { rank = 25 }, Cooking = { rank = 70 }, Herbalism = { rank = 12 } }, restedPct = 2, quests = { unlocked = true, course = { Leatherworking = 97922 } } }")
        check("camp: leatherworker low on rest -> Camp Tent", "tent" in a and "Camp Tent" in a["obj:Leatherworking"] and "Camping 101" in a["obj:Leatherworking"], a)
        check("camp: campfire tier and next kit", "Basic Campfire" in a["fire"] and "Journeyman Campfire" in a["fire_next"] and "Lord Serpentis" in a["fire_next"], a)
        check("camp: profession under 20 -> what 20 brings", "soon:Herbalism" in a and "Incense Candle" in a["soon:Herbalism"])
        check("camp: caster told which camps to look for", "Mana Well" in a["role"])
        check("camp: sleeping bag chain mentioned at 14+", "bag" in a)
        a = advice("{ level = 20, class = 'MAGE', professions = { Herbalism = { rank = 50 }, Cooking = { rank = 230 } }, restedPct = 40, quests = { unlocked = true, course = {} } }")
        check("camp: own class buff doesn't stack (mage + Incense Candle)", "Arcane Intellect" in a["obj:Herbalism"], a["obj:Herbalism"])
        check("camp: expert campfire at 220+", "Expert Campfire" in a["fire"] and "fire_next" not in a)
        check("camp: no rest nag with plenty of rested XP", "tent" not in a and "rest" not in a)
        a = advice("{ level = 30, class = 'WARRIOR', professions = { Mining = { rank = 120 }, Cooking = { rank = 10 } }, restedPct = 10, quests = { unlocked = true, course = {} } }")
        check("camp: tier 2 blueprint named when close", "Rock Garden" in a.get("up:Mining", "") and "Relic Guardian" in a["up:Mining"], a)
        check("camp: melee told which camps to look for", "Sharpening Wheel" in a["role"])
        check("camp: nothing invents a campfire reputation", not any("reputation" in t.lower() for t in a.values()))
        # profession coach (pure)
        Prof = ns.Professions
        def padv(ctx):
            return {a.key: a.text for a in Prof.Advice(lua.eval(ctx)).values()}
        a = padv("{ level = 9, professions = { Tailoring = { rank = 70, max = 75 }, Mining = { rank = 30, max = 75 } } }")
        check("prof: crafting capped before level 10 -> says when Journeyman opens", "level 10" in a.get("cap:Tailoring", "") and "Journeyman" in a["cap:Tailoring"], a)
        a2 = padv("{ level = 6, professions = { Herbalism = { rank = 72, max = 75 }, Skinning = { rank = 140, max = 150 } } }")
        check("prof: gathering Journeyman has no level gate (Forever)", "Journeyman Herbalism" in a2.get("train:Herbalism", ""), a2)
        check("prof: gathering Expert opens at 10 (Forever)", "level 10" in a2.get("cap:Skinning", "") and "Expert" in a2["cap:Skinning"], a2)
        a2 = padv("{ level = 22, professions = { Mining = { rank = 220, max = 225 }, Tailoring = { rank = 220, max = 225 } } }")
        check("prof: gathering Artisan at 25, crafting at 35", "level 25" in a2.get("cap:Mining", "") and "level 35" in a2.get("cap:Tailoring", ""), a2)
        check("prof: not near the cap -> no rank advice", not any(k.endswith("Mining") for k in a), a)
        check("prof: First Aid suggested", "firstaid" in a)
        check("prof: both primary slots used -> no slot advice", "slot" not in a)
        a = padv("{ level = 22, professions = { Skinning = { rank = 150, max = 150 }, Tailoring = { rank = 60, max = 150 }, ['First Aid'] = { rank = 150, max = 150 } } }")
        check("prof: capped at 150, level 20+ -> train Expert", "Expert Skinning" in a.get("train:Skinning", "") and "no more skill-ups" in a["train:Skinning"], a)
        check("prof: First Aid Expert comes from a book, not the trainer", "Under Wraps" in a.get("train:First Aid", ""), a)
        a = padv("{ level = 24, professions = { Skinning = { rank = 60, max = 75 }, Herbalism = { rank = 50, max = 150 } } }")
        check("prof: skinning behind level-24 mobs (need 120)", "need 120" in a.get("behind:Skinning", ""), a)
        check("prof: herbalism far behind -> gather on route", "about 120" in a.get("behind:Herbalism", ""), a)
        a = padv("{ level = 24, professions = { Herbalism = { rank = 110, max = 150 } } }")
        check("prof: herbalism close enough -> quiet", "behind:Herbalism" not in a, a)
        check("prof: one free slot named", "1 free profession slot" in a.get("slot", ""), a)
        check("prof: skinning formula", [ns.ProfessionRules.SkinSkill(x) for x in (15, 20, 30)] == [50, 100, 150])
        # class coach (pure, then against the baked data)
        CC = ns.ClassCoach
        def cadv(ctx):
            return {a.key: a.text for a in CC.Advice(lua.eval(ctx)).values()}
        a = cadv("{ class = 'WARLOCK', level = 9 }")
        check("class: two levels before -> says what level 10 brings", "Voidwalker" in a.get("soon:10", ""), a)
        a = cadv("{ class = 'WARLOCK', level = 10, status = { { exists = true, name = 'The Slaughtered Lamb', where = 'from Gakin (Stormwind 26, 77)' } } }")
        check("class: milestone open -> due, with the quest and where", "Voidwalker" in a.get("due:10", "") and "The Slaughtered Lamb" in a["due:10"] and "Stormwind" in a["due:10"], a)
        a = cadv("{ class = 'WARLOCK', level = 12, status = { { exists = true, done = true } } }")
        check("class: started or done -> quiet", "due:10" not in a, a)
        a = cadv("{ class = 'PALADIN', level = 26, status = { { exists = true, done = true }, { exists = true, inLog = true }, { exists = false } } }")
        check("class: another faction's quest -> not mentioned", "due:25" not in a and "due:20" not in a, a)
        a = cadv("{ class = 'MAGE', level = 20 }")
        check("class: mage pace at 20 mentions Teleport", any("Teleport" in t for k, t in a.items() if k.startswith("pace")), a)
        check("class: forever-only quests say 'check what it gives'", "check what it gives" in a.get("due:20", ""), a)
        DBx = ns.QuestData.db.DB
        st = DBx.NamedQuests(lua.eval("{ class = 'WARLOCK', race = 'Human', faction = 'A', level = 10 }"), lua.eval("{}"), lua.eval("{}"),
                             lua.eval("{ \"The Slaughtered Lamb\", \"Gan'rul's Summons\", \"Halgar's Summons\", \"Gakin's Summons\" }"))
        q = st.avail and ns.QuestData.db.quests[st.avail]
        check("class: alliance warlock 10 -> an alliance voidwalker quest to pick up", st.exists and q and q.f != "H", (st.exists, st.avail))
        st = DBx.NamedQuests(lua.eval("{ class = 'MAGE', race = 'Human', faction = 'A', level = 30 }"), lua.eval("{}"), lua.eval("{}"), lua.eval("{ 'Speak with Deino' }"))
        check("class: horde-only quest -> doesn't exist for alliance", not st.exists, st.exists)
        missing = []
        for cls, miles in ns.ClassMilestones.items():
            for m in miles.values():
                found = False
                for qid in ns.QuestData.db.quests:
                    qq = ns.QuestData.db.quests[qid]
                    if qq.c and cls in list(qq.c.values()) and qq.n in list(m.quests.values()):
                        found = True
                        break
                if not found:
                    missing.append((cls, m.level))
        check("class: every milestone matches a class quest in the data", not missing, missing)
        # keep rules against the baked data
        D = ns.QuestData.db.DB
        def kr(item, ctx):
            r = D.KeepReason(item, lua.eval(ctx))
            return r if isinstance(r, tuple) else (r, None)
        k, why = kr(5465, "{ profs = { Cooking = 20 } }")
        check("keep: Small Spider Leg kept by a cook at 20 (Kaldorei Spider Kabob)", k == "recipe" and "Spider" in why, (k, why))
        k, why = kr(5465, "{ profs = { Cooking = 150 } }")
        check("keep: ... but not once every recipe for it is gray", k is None, (k, why))
        k, why = kr(5465, "{ profs = {} }")
        check("keep: no Cooking -> no recipe reason", k is None, (k, why))
        k, why = kr(12205, "{ profs = { Cooking = 120 } }")
        check("keep: White Spider Meat kept at Cooking 120 for Spider Sausage at 200", k == "recipe" and "Spider Sausage" in why, (k, why))
        k, why = kr(929, "{ profs = {}, inLog = { [715] = true } }")
        check("keep: an item a quest in your log asks for", k == "quest" and "Liquid Stone" in why, (k, why))
        k, why = kr(16305, "{ profs = {}, completed = {} }")
        check("keep: an item that starts a quest", k == "quest" and "starts" in why, (k, why))
        uses = D.ItemUses(6889)
        check("item uses: Small Egg -> Herb Baked Egg first", uses.recipes[1].rec.n == "Herb Baked Egg", uses.recipes[1].rec.n)
        # extra quests: stand on a quest giver in Elwynn; never asks, only adds what's on the way
        lua.execute("WOW.level = 9 WOW.quests = {} WOW.keepNotes = ns_notes")
        keepNotes = ns.Plan
        ns.Plan = None
        ns.QuestData.Invalidate()
        OK = lua.eval("function() return 'do', 'test', 1 end")
        realJudge, realStops = O.Judge, O.Stops
        O.Judge = OK
        giver = None
        for qid in ns.QuestData.Available().values():
            q = ns.QuestData.Quest(qid)
            if q.sl and q.sl[1] == 1429 and q.el and q.el[1] == 1429 and (q.k or q.it):
                spot = ns.QuestLoc.ObjectiveSpots(qid)[1]
                if spot and spot.mapID == 1429:
                    giver = (qid, q.sl[2] / 100, q.sl[3] / 100, q.el[2] / 100, q.el[3] / 100, spot.x, spot.y)
                    break
        check("found an Elwynn quest to test with", giver is not None)
        lua.execute(f"WOW.zoneMap = 1429 WOW.px = {giver[1]} WOW.py = {giver[2]}")
        check("no plan: nothing is added", len(O.Find()) == 0)
        stops = lua.execute(f"return {{ {{ mapID = 1429, x = {giver[3]}, y = {giver[4]} }}, {{ mapID = 1429, x = {giver[5]}, y = {giver[6]} }} }}")
        O.Stops = lua.eval("function(s) return function() return s end end")(stops)
        ids = [e.id for e in O.Find().values()]
        check("good quest on the route is found", giver[0] in ids, ids)
        far = lua.eval("{ { mapID = 1429, x = 0.02, y = 0.02 } }")
        check("quest away from the route doesn't fit", not O.Fits(giver[0], far))
        O.Judge = lua.eval("function() return 'skip', 'test', 50 end")
        check("poor quest is ignored silently", len(O.Find()) == 0)
        O.Judge = OK
        lua.execute("WOW.printed = {}")
        F.ExtrasCommand("on")
        lua.execute("WOW.printed = {}")
        O.Tick(10)
        said = [x for x in lua.eval("WOW.printed").values() if "added to your route" in x]
        check("added without asking, one chat line", ns.char.extraQuests[giver[0]] and len(said) == 1, said)
        check("no pop-up window exists", lua.eval("RidersOfBrohanOpportunity") is None and O.Show is None)
        check("added quest counts as plan quest", F.PlanQuests()[giver[0]] is True)
        lua.execute("WOW.printed = {}")
        O.Tick(10)
        check("not added twice", not any("added to your route" in x for x in lua.eval("WOW.printed").values()))
        never = lua.eval("function() return false end")
        dt = O.Detour(never)
        dt = dt[0] if isinstance(dt, tuple) else dt
        check("arrow detours to the giver right here", dt is not None and dt.kind == "pickup" and dt.extraID in ids, dt and dt.title)
        # the giver's own dialog is the truth: quest not there -> say it once, move on
        G = ns.Guide
        npc = ns.QuestData.Quest(giver[0]).s
        G.current = dt
        dtid = dt.extraID
        npc = ns.QuestData.Quest(dtid).s
        G.CheckOffer(npc + 1, lua.eval("{}"))
        check("another NPC proves nothing", not G.NotOffered(dtid))
        G.current = dt
        G.CheckOffer(npc, lua.eval("function(i) return { [i] = true } end")(dtid))
        check("offered quest stays", not G.NotOffered(dtid))
        G.current = dt
        lua.execute("WOW.printed = {}")
        G.CheckOffer(npc, lua.eval("{}"))
        check("quest the giver doesn't have is dropped", G.NotOffered(dtid) and any("Not available here" in x for x in lua.eval("WOW.printed").values()))
        dt2 = O.Detour(never)
        dt2 = dt2[0] if isinstance(dt2, tuple) else dt2
        check("arrow moves on from it", dt2 is None or dt2.extraID != dtid)
        ns.Plan = lua.execute(f"return {{ updated = 'offer', waypoints = {{ {{ zone = 'Elwynn Forest', mapID = 1429, x = 10, y = 10, pickup = {dtid} }}, {{ zone = 'Elwynn Forest', mapID = 1429, x = 50, y = 50, minLevel = 60 }} }} }}")
        check("plan pickup step moves on too", G.PlanStatus(G).step == 2)
        ns.Plan = None
        lua.execute("RidersOfBrohan:Fire('QUEST_TURNED_IN', 1)")
        check("a turn-in can unlock it again", not G.NotOffered(dtid))
        for i in ids:
            O.Drop(i)
        check("skipped quest is never added again", giver[0] not in [e.id for e in O.Find().values()] and O.Detour(never) is None)
        F.ExtrasCommand("off")
        check("/rob extras off", F.Extras() is False)
        F.ExtrasCommand("ai")
        O.Judge, O.Stops = realJudge, realStops
        # real stops come from the plan and drop finished steps
        ns.Plan = lua.eval("{ updated = 'x', waypoints = { { zone = 'Elwynn Forest', mapID = 1429, x = 10, y = 10, minLevel = 2 }, { zone = 'Elwynn Forest', mapID = 1429, x = 50, y = 50, minLevel = 60 } } }")
        st = list(O.Stops().values())
        check("only remaining plan stops count", len(st) == 1 and abs(st[0].x - 0.5) < 1e-6, len(st))
        ns.Plan = None
        lua.execute("WOW.printed = {}")
        F.Command("all")
        check("/rob map all", F.Mode() == "all" and "all" in lua.eval("table.concat(WOW.printed, ' ')"))
        F.Command("ai")
        check("/rob map ai -> default (nearby without a plan)", F.Mode() == "nearby")
        ns.Plan = keepNotes
        lua.execute("WOW.level = 24")
        # --- logistics: quest log space, flight paths (Logistics.lua) ---
        LG = ns.Logistics
        qs = lua.eval("""{ { id = 1, title = 'Gray One', level = 14 }, { id = 2, title = 'Red One', level = 30 },
            { id = 3, title = 'Deadmines Run', level = 22 }, { id = 4, title = 'Fine One', level = 23 },
            { id = 5, title = 'Done Gray', level = 10, complete = true } }""")
        a = LG.LogAdvice(qs, 7, 24, lua.eval("{ [3] = 'dungeon' }"))
        drops = [d.title for d in a.drop.values()]
        check("quest log: full when 2 or fewer slots are left", a.full is True and a.free == 2 and a.used == 5, (a.free, a.used))
        check("quest log: drop gray first, then too high, then dungeon; never a finished one", drops == ["Gray One", "Red One", "Deadmines Run"], drops)
        check("quest log: room left is not full", LG.LogAdvice(qs, 25, 24).full is False)
        check("quest log: unknown size never full", LG.LogAdvice(qs, None, 24).full is False)
        world = lua.eval("function(m, x, y) if m == 99 then return nil end return 1, x * 1000, y * 1000 end")
        nodes = lua.eval("{ { x = 0.5, y = 0.5, known = true }, { x = 0.9, y = 0.9, known = false } }")
        ms = lua.eval("{ { id = 10, c = { 5, 50.02, 50 } }, { id = 11, c = { 5, 90, 90 } }, { id = 12, c = { 99, 50, 50 } } }")
        got = LG.MatchNodes(nodes, 1, ms, world)
        check("flight paths: known node matches its flight master by position", got[10] is True and got[11] is None and got[12] is None)
        d = lua.eval("function(m) return m.d end")
        ms = lua.eval("{ { id = 1, d = 100 }, { id = 2, d = 40 }, { id = 3, d = 30 }, { id = 4, d = 900 } }")
        m, dd = LG.Unlearned(ms, lua.eval("{ [3] = true }"), lua.eval("{}"), d)
        check("flight paths: nearest one you don't know, within range", m.id == 2 and dd == 40)
        check("flight paths: nothing when all known or far", LG.Unlearned(ms, lua.eval("{ [1] = true, [2] = true, [3] = true }"), lua.eval("{}"), d)[0] is None)
        lua.execute("""
            WOW.guids = { npc = 'Creature-0-1-0-1-352-0000' }
            GetTaxiMapID = function() return 1429 end
            C_TaxiMap = { GetAllTaxiNodes = function() return { { position = CreateVector2D(0.5, 0.5), state = 0 } } end }
            RidersOfBrohan.char.flights = nil
            RidersOfBrohan:Fire('TAXIMAP_OPENED')
            WOW.guids = nil
        """)
        lua.execute("""WOW.guids = { npc = 'Creature-0-1-0-1-999-0000' }
            C_TaxiMap.GetAllTaxiNodes = function() return { { nodeID = 2, position = CreateVector2D(0.5, 0.5), state = 2 } } end
            C_TaxiMap.GetTaxiNodesForMap = function() return { { nodeID = 2, isUndiscovered = WOW.undisc } } end
            WOW.realMatch, WOW.matched = RidersOfBrohan.Logistics.MatchNodes, {}
            RidersOfBrohan.Logistics.MatchNodes = function(n, ...) WOW.matched[#WOW.matched + 1] = n[1].known return WOW.realMatch(n, ...) end
            WOW.undisc = false RidersOfBrohan:Fire('TAXIMAP_OPENED') WOW.undisc = true RidersOfBrohan:Fire('TAXIMAP_OPENED')
            RidersOfBrohan.Logistics.MatchNodes = WOW.realMatch WOW.guids = nil""")
        check("flight paths: an unreachable node you discovered counts as known", list(lua.eval("WOW.matched").values()) == [True, False], list(lua.eval("WOW.matched").values()))
        check("flight paths: opening a flight map records that flight master", ns.char.flights[352] is True)
        lua.execute("""C_QuestLog.GetMaxNumQuestsCanAccept = function() return 3 end
            WOW.quests = { { questID = 1, title = 'A', level = 10 }, { questID = 2, title = 'B', level = 24 } }""")
        check("no room: extras aren't added to a nearly full log", LG.HasRoom() is False)
        lua.execute("WOW._kl = WOW.printed WOW.printed = {} SlashCmdList.RIDERSOFBROHAN('log')")
        out = lua.eval("table.concat(WOW.printed, ' ')")
        check("/rob log names the gray quest", "2 of 3" in out and "A" in out and "gray" in out, out)
        lua.execute("WOW.printed = {} SlashCmdList.RIDERSOFBROHAN('flights')")
        check("/rob flights reports", "Flight paths:" in lua.eval("table.concat(WOW.printed, ' ')"))
        lua.execute("""SlashCmdList.RIDERSOFBROHAN('flights off')
            for _, l in ipairs(WOW.printed) do table.insert(WOW._kl, l) end WOW.printed = WOW._kl
            C_QuestLog.GetMaxNumQuestsCanAccept = nil C_TaxiMap = nil GetTaxiMapID = nil WOW.quests = {}""")
        check("/rob flights off", ns.db.flightNudge is False)
        ns.db.flightNudge = True
        prof = ns.State.Profile()
        # profile extras for the AI: gender, played time (only from the player's own /played), the bank
        S = ns.State
        lua.execute("WOW.realUnitSex = UnitSex UnitSex = function(u) return u == 'player' and 3 or 1 end")
        check("profile: gender from UnitSex", S.Gender() == "female")
        lua.execute("UnitSex = WOW.realUnitSex")
        fire(ns, "TIME_PLAYED_MSG", 7200, 600)
        check("profile: played time recorded from /played", ns.char.played.total == 7200 and ns.char.played.level == 600)
        items, free, total = S.SummariseBank(lua.eval("{ [-1] = { { id = 2589, count = 20, name = 'Linen Cloth' }, { id = 2589, count = 5 } }, [6] = { { id = 765, count = 3 } } }"),
                                             lua.eval("{ [-1] = 28, [6] = 6 }"))
        check("bank summary: stacks merged, free slots counted", items[1].id == 765 and items[2].count == 25 and free == 31 and total == 34)
        lua.execute("WOW.bag = { ['-1:1'] = { id = 2589, count = 12 } } WOW.realNum = C_Container.GetContainerNumSlots C_Container.GetContainerNumSlots = function(b) return b == -1 and 28 or (b >= 0 and b <= 5) and 16 or 0 end")
        fire(ns, "BANKFRAME_OPENED")
        ns.State.ScanBank()
        bank = ns.char.bank
        check("bank: scanned while the window is open", bank is not None and bank["items"][1].id == 2589 and bank["items"][1].count == 12 and bank.total == 28, bank and bank.total)
        fire(ns, "BANKFRAME_CLOSED")
        lua.execute("WOW.bag = {} RidersOfBrohan.State.ScanBank()")
        check("bank: kept after the window closes", ns.char.bank["items"][1].count == 12)
        lua.execute("C_Container.GetContainerNumSlots = WOW.realNum WOW.bag = nil")
        check("profile has gender, played and bank fields", ns.State.Profile().played is not None and ns.State.Profile().bank is not None)
        check("snapshot has logistics for the AI", prof.logistics is not None and prof.logistics.flightMasters[1] == 352)
        # flight map node states: 2 (unreachable) is ambiguous without GetTaxiNodesForMap's isUndiscovered
        NK = LG.NodeKnown
        check("flight node known: state 0/1 yes; 2 only when the map says you discovered it", NK(lua.eval("{ state = 0 }")) is True
              and NK(lua.eval("{ state = 1 }")) is True and NK(lua.eval("{ state = 2, nodeID = 5 }")) is False
              and NK(lua.eval("{ state = 2, nodeID = 5 }"), lua.eval("{ [5] = false }")) is True
              and NK(lua.eval("{ state = 2, nodeID = 5 }"), lua.eval("{ [5] = true }")) is False and NK(lua.eval("{}")) is True)
        check("flight seeding is per continent", LG.Seeded(lua.eval("{ [12] = true }"), 12) is True
              and LG.Seeded(lua.eval("{ [12] = true }"), 13) is False and LG.Seeded(True, 12) is False)
        check("log room: free slots above the warning margin", LG.Room(5, 7) == 0 and LG.Room(3, 25) == 20 and LG.Room(9, 7) == 0)
        # L.Tick for real: no reminder until a flight map has been opened once
        fm = None
        for hit in ns.QuestData.db.DB.FindService("flight master", "A").values():
            c = hit.npc.c
            if c and c[1] in (1429, 1436, 1433):
                fm = (hit.id, c[1], c[2], c[3], hit.npc.n)
                break
        check("a flight master on the test maps", fm is not None)
        if fm:
            lua.execute(f"""WOW.saidLines = {{}} WOW.realSay = RidersOfBrohan.Say
                RidersOfBrohan.Say = function(m) table.insert(WOW.saidLines, m) end
                RidersOfBrohan.char.flights = {{}} RidersOfBrohan.char.flightsSeeded = nil
                WOW.zoneMap = {fm[1]} WOW.px = {fm[2] / 100} WOW.py = {fm[3] / 100}""")
            LG.Tick(LG.EVERY)
            check("flight reminder: silent before any flight map was opened", lua.eval("#WOW.saidLines") == 0, lua.eval("WOW.saidLines[1]"))
            lua.execute("WOW.printed = {} SlashCmdList.RIDERSOFBROHAN('flights')")
            flights_out = lua.eval("table.concat(WOW.printed, ' ')")
            check("/rob flights asks to open a flight map once", "Open any flight map on this continent once" in flights_out)
            lua.execute("RidersOfBrohan.char.flightsSeeded = { [99999] = true }")
            LG.Tick(LG.EVERY)
            check("flight reminder: silent when only another continent's map was opened", lua.eval("#WOW.saidLines") == 0, lua.eval("WOW.saidLines[1]"))
            lua.execute(f"RidersOfBrohan.char.flightsSeeded = {{ [RidersOfBrohan.Map.World({fm[1]}, 0.5, 0.5)] = true }}")
            LG.Tick(LG.EVERY)
            said = lua.eval("WOW.saidLines[1]") or ""
            check("flight reminder once seeded: names the master you don't have", fm[4] in said and "don't have this flight path" in said, said)
            LG.Tick(LG.EVERY)
            check("flight reminder: said once", lua.eval("#WOW.saidLines") == 1)
            lua.execute("RidersOfBrohan.Say = WOW.realSay WOW.printed = WOW._kl")
        # --- travel planner (Logistics.lua L.Travel) ---
        T = LG.TRAVEL
        trav = lua.eval("function(...) return RidersOfBrohan.Logistics.Travel(...) end")
        nodes = lua.eval("{ { id = 1, n = 'Near Start', c = 1, x = 100, y = 0 }, { id = 2, n = 'Near End', c = 1, x = 9900, y = 0 }, { id = 3, n = 'Other', c = 2, x = 0, y = 0 } }")
        r = trav(1, 0, 0, 1, 10000, 0)
        check("travel: no flights known -> straight there at walking speed", r.best.how == "ground" and abs(r.best.seconds - 10000 / T.walk) < 1e-6
              and r.noFlights is True and r.saves is None and r.crossing is None, (r.best.how, r.best.seconds))
        r = trav(1, 0, 0, 1, 10000, 0, lua.eval("function(n) return { nodes = n } end")(nodes))
        fly_s = 100 / T.walk + T.flyOverhead + 9800 * T.flyDetour / T.fly + 100 / T.walk
        check("travel: same continent, a long trip flies between the nearest known nodes",
              r.best.how == "flight" and r.best["from"].n == "Near Start" and r.best.to.n == "Near End" and abs(r.best.seconds - fly_s) < 1e-6
              and abs(r.saves - (10000 / T.walk - fly_s)) < 1e-6 and r.noFlights is False, (r.best.how, r.best.seconds))
        r = trav(1, 0, 0, 1, 300, 0, lua.eval("function(n) return { nodes = n } end")(nodes))
        check("travel: a short trip goes straight (one node nearest both ends)", r.best.how == "ground" and len(list(r.options.values())) == 1)
        r = trav(1, 0, 0, 1, 10000, 0, lua.eval("function(n) return { nodes = n, speed = 14 } end")(nodes))
        check("travel: mounted speed is used on the ground legs", abs(r.ground.seconds - 10000 / 14) < 1e-6)
        opts = lua.eval("function(n, cd, bx) return { nodes = n, bind = { n = 'Inn', c = 1, x = bx, y = bx and 0 }, hearth = cd } end")
        r = trav(2, 0, 0, 1, 9950, 0, opts(nodes, 0, 9900))
        check("travel: other continent -> hearthstone to an inn there", r.crossing is True and r.ground is None and r.best.how == "hearth"
              and abs(r.best.seconds - (T.hearthCast + T.hearthLoad + 50 / T.walk)) < 1e-6, r.best and r.best.how)
        lines = list(LG.TravelLines(r, False).values())
        check("travel: lines say another continent and the hearth", "another continent" in lines[0] and "Hearthstone to Inn" in lines[1], lines)
        r = trav(2, 0, 0, 1, 9950, 0, opts(nodes, 600, 9900))
        lines = " ".join(LG.TravelLines(r, False).values())
        check("travel: hearthstone on cooldown is listed, never the best", r.best is None and "ready in 10 min" in lines, lines)
        r = trav(1, 0, 0, 1, 9950, 0, opts(lua.eval("{}"), 600, 9900))
        check("travel: same continent, hearth on cooldown -> walk it", r.best.how == "ground"
              and any(o.how == "hearth" for o in r.options.values()))
        r = trav(1, 0, 0, 1, 9950, 0, opts(lua.eval("{}"), 0, 9900))
        check("travel: hearth ready and much faster -> hearth", r.best.how == "hearth" and r.saves > 1000)
        r = trav(2, 0, 0, 1, 9950, 0, opts(nodes, 0, 50))
        check("travel: hearth, then fly from the inn", r.best.how == "hearth" and r.best.after.how == "flight"
              and "fly from Near Start to Near End" in LG.Describe(r.best, True), LG.Describe(r.best, True))
        r = trav(1, 0, 0, 1, 9950, 0, opts(lua.eval("{}"), 0, None))
        check("travel: inn known by name only -> said, not timed", r.hearthNoPos is True and not any(o.how == "hearth" for o in r.options.values()))
        r = trav(1, 0, 0, 1, 9950, 0, lua.eval("{ bind = { n = 'Inn', c = 1, x = 9900, y = 0 } }"))
        check("travel: no hearthstone in the bags -> no hearth option", not any(o.how == "hearth" for o in r.options.values()))
        r = trav(2, 0, 0, 1, 9950, 0, lua.eval("{ bind = { n = 'Inn', c = 2, x = 0, y = 0 }, hearth = 0 }"))
        lines = list(LG.TravelLines(r, False).values())
        check("travel: another continent, inn elsewhere -> says why nothing is timed", r.best is None and r.hearthWhy == "elsewhere"
              and "can't time it" in lines[0] and "isn't on that continent" in lines[0], lines)
        lines = list(LG.TravelLines(trav(2, 0, 0, 1, 1, 1), False).values())
        check("travel: another continent, no hearthstone -> says so", "no Hearthstone in your bags" in lines[0], lines)
        r = trav(2, 0, 0, 1, 9950, 0, opts(nodes, 600, 9900))
        lines = list(LG.TravelLines(r, False).values())
        check("travel: another continent, hearth on cooldown -> the reason is the cooldown", r.hearthWhy == "cooldown"
              and "on cooldown (ready in 10 min)" in lines[0], lines)
        r = trav(2, 0, 0, 1, 9950, 0, opts(nodes, 0, None))
        check("travel: another continent, inn by name only -> that's the reason", "isn't placed yet" in LG.TravelLines(r, False)[1])
        far = trav(1, 0, 0, 1, 10000, 0, lua.eval("function(n) return { nodes = n } end")(nodes))
        near = trav(1, 0, 0, 1, 1400, 0, lua.eval("function(n) return { nodes = n } end")(nodes))
        check("travel nudge: far and much faster yes; close no; crossing only with the hearth", LG.WorthNudge(far) is True
              and LG.WorthNudge(near) is False and LG.WorthNudge(trav(2, 0, 0, 1, 1, 1)) is False)
        check("travel durations", LG.Duration(30) == "under a minute" and LG.Duration(150) == "3 min" and LG.Duration(3900) == "1 h 05 min")
        c, wx, wy = LG.FromRect(lua.eval("{ c = 0, x1 = -1000, y1 = 1000, x2 = -2000, y2 = 0 }"), 0.5, 0.4)
        c2, mx, my = ns.Map.World(1436, 0.5, 0.4)
        check("travel: zone corners give the same world point as the client", c == c2 and abs(wx - mx) < 1e-6 and abs(wy - my) < 1e-6, (wx, wy, mx, my))
        # game side: the inn placed at the innkeeper, mount speed read while riding, /rob travel, one nudge
        lua.execute("""WOW._kt = WOW.printed WOW.printed = {}
            WOW.saidLines = {} WOW.realSay = RidersOfBrohan.Say
            RidersOfBrohan.Say = function(m) table.insert(WOW.saidLines, m) end
            RidersOfBrohan.char.flights = {} RidersOfBrohan.char.bind = nil RidersOfBrohan.char.mountSpeed = nil
            WOW.keptBind = GetBindLocation GetBindLocation = function() return WOW.bind end
            WOW.keptTarget = RidersOfBrohan.Arrow.GetTarget()
            WOW.bind = 'Lakeshire' WOW.zoneMap = 1433 WOW.px, WOW.py = 0.85, 0.5
            RidersOfBrohan:Fire('HEARTHSTONE_BOUND') WOW.RunTimers()""")
        check("travel: the inn's spot is recorded when the hearthstone is set", ns.char.bind.n == "Lakeshire" and ns.char.bind.map == 1433
              and ns.char.bind.how == "innkeeper")
        lua.execute("WOW.mounted = true WOW.runSpeed = 12.6")
        LG.TravelTick(LG.EVERY)
        lua.execute("WOW.mounted = false")
        check("travel: mount speed read from the client while riding", ns.char.mountSpeed == 12.6 and LG.GroundSpeed() == (12.6, True))
        ns.char.mountSpeed = None
        lua.execute("""WOW.bagCount = { [6948] = 1 } WOW.hearthCD = { 0, 0 }
            WOW.zoneMap = 1436 WOW.px, WOW.py = 0.5, 0.5
            RidersOfBrohan.Arrow.SetTarget({ mapID = 1433, x = 0.9, y = 0.5, title = 'Far Camp' })""")
        LG.TravelTick(LG.EVERY)
        said = lua.eval("WOW.saidLines[1]") or ""
        check("travel nudge: far target, hearth saves minutes -> one line", "Far Camp" in said and "Hearthstone to Lakeshire" in said, said)
        LG.TravelTick(LG.EVERY)
        check("travel nudge: said once per target", lua.eval("#WOW.saidLines") == 1)
        lua.execute("WOW.printed = {} SlashCmdList.RIDERSOFBROHAN('travel')")
        out = lua.eval("table.concat(WOW.printed, ' ')")
        check("/rob travel names the target, the fastest way and the walk", "Travel to" in out and "Far Camp" in out and "Fastest: Hearthstone to Lakeshire" in out
              and "run straight there" in out and "No flight path known" in out, out)
        lua.execute("WOW.hearthCD = { WOW.time - 60, 1800 } WOW.printed = {} SlashCmdList.RIDERSOFBROHAN('travel')")
        out = lua.eval("table.concat(WOW.printed, ' ')")
        check("/rob travel: hearthstone on cooldown -> run, hearth ready in 29 min", "Fastest: run straight there" in out and "ready in 29 min" in out, out)
        lua.execute("WOW.printed = {} SlashCmdList.RIDERSOFBROHAN('flights')")
        check("/rob flights shows the hearthstone's cooldown", "Lakeshire, ready in 29 min" in lua.eval("table.concat(WOW.printed, ' ')"))
        lua.execute("SlashCmdList.RIDERSOFBROHAN('travel off')")
        check("/rob travel off", ns.db.travelNudge is False)
        lua.execute("SlashCmdList.RIDERSOFBROHAN('travel on')")
        tp = ns.Logistics.Profile().travel
        check("travel profile for the AI: inn spot in yards, cooldown, speed, here, zone corners",
              tp.bind.n == "Lakeshire" and tp.bind.zone == "Redridge Mountains" and tp.hasHearth is True and tp.hearthCooldown == 1740
              and tp.speed == T.walk and tp.here.c == 0 and len(list(tp.rects.values())) >= 3, tp.error)
        lua.execute("WOW.bind = 'Goldshire'")
        check("travel: a changed hearthstone forgets the old spot", ns.Logistics.Bind().x is None and ns.Logistics.Bind().n == "Goldshire")
        lua.execute("GetSubZoneText = function() return 'Goldshire' end")
        LG.TravelTick(LG.EVERY)
        check("travel: walking through the inn's subzone places it (approximate)", ns.char.bind.n == "Goldshire" and ns.char.bind.how == "subzone")
        lua.execute("""GetSubZoneText = function() return '' end
            WOW.bind = nil WOW.bagCount = nil WOW.hearthCD = nil RidersOfBrohan.char.bind = nil
            GetBindLocation = WOW.keptBind RidersOfBrohan.Arrow.SetTarget(WOW.keptTarget)
            RidersOfBrohan.Say = WOW.realSay WOW.printed = WOW._kt""")
        # O.Tick once: runs end to end; extras are capped to the log's room, most XP first
        Op = ns.Opportunity
        lua.execute("WOW.extraFound = 0 RidersOfBrohan.char.extraQuests = {}")
        Op.Tick(Op.EVERY)
        check("extras tick runs without a plan and adds nothing", len(list(ns.char.extraQuests.keys())) == 0)
        realFind = Op.Find
        Op.Find = lua.eval("""function() return { { id = 9001, q = { n = 'Small', l = 24, xp = 100 } },
            { id = 9002, q = { n = 'Big', l = 24, xp = 900 } }, { id = 9003, q = { n = 'Mid', l = 24, xp = 500 } } } end""")
        lua.execute("""C_QuestLog.GetMaxNumQuestsCanAccept = function() return 5 end
            WOW.quests = { { questID = 1, title = 'A', level = 24 }, { questID = 2, title = 'B', level = 24 } }""")
        Op.Tick(Op.EVERY)
        added = sorted(ns.char.extraQuests.keys())
        check("extras: only as many as the log has room for, the most XP first", added == [9002], added)
        check("extras not picked up yet count against the room", ns.Opportunity.Pending() == 1)
        Op.Tick(Op.EVERY)
        added = sorted(ns.char.extraQuests.keys())
        check("extras: the next tick doesn't add another room's worth", added == [9002], added)
        Op.Find = realFind
        lua.execute("C_QuestLog.GetMaxNumQuestsCanAccept = nil WOW.quests = {} RidersOfBrohan.char.extraQuests = {} WOW.zoneMap = 1436 WOW.px, WOW.py = 0.5, 0.5")
        # --- quest narration and the journal (Narrator.lua) ---
        N = ns.Narrator
        check("narrator: clean game text", N.Clean("|cffff0000Red|r text|nnext\n line") == "Red text next line")
        long = "The Night Watch has fallen. " * 30
        pieces = list(N.Pieces(long).values())
        check("narrator: long text split under the limit", len(pieces) > 1 and all(len(p) <= 260 for p in pieces)
              and " ".join(pieces) == N.Clean(long), [len(p) for p in pieces])
        j = lua.eval("{}")
        for i, t in enumerate((10, 20, 30, 40)):
            N.Record(j, 100 + i, lua.eval("{ t = 'q' }"), t, 3)
        check("narrator: journal keeps the newest", len(list(j.keys())) == 3 and j[100] is None and j[103] is not None)
        lua.execute("""
            C_VoiceChat = { said = {},
                GetTtsVoices = function() return { { voiceID = 7, name = 'Voice A' }, { voiceID = 9, name = 'Voice B' } } end,
                SpeakText = function(v, text, rate, volume, overlap)
                    -- Forever: (voiceID, text, rate, volume, overlap); no destination argument
                    if type(text) ~= 'string' or type(rate) ~= 'number' or type(volume) ~= 'number' or type(overlap) ~= 'boolean' then
                        error('bad arguments to SpeakText')
                    end
                    C_VoiceChat.last = { v = v, rate = rate, volume = volume }
                    table.insert(C_VoiceChat.said, text)
                end,
                StopSpeakingText = function() C_VoiceChat.stopped = true end }
            WOW.questDialog = { id = 57, title = 'The Night Watch',
                text = 'Darkshire is under siege. Commander Althea Ebonlocke needs your help with the walking dead.',
                obj = 'Kill 8 Skeletal Warriors and 8 Skeletal Mages.' }
            RidersOfBrohan.char.journal = {}
            RidersOfBrohan:Fire('QUEST_DETAIL')
        """)
        je = ns.char.journal[57]
        check("journal: quest text kept when you open a quest", je is not None and je.t == "The Night Watch" and "Darkshire" in je.x and je.g == "Tester")
        check("voice off by default: nothing said", len(list(lua.eval("C_VoiceChat.said").values())) == 0)
        ns.db.voice.on = True
        lua.execute("RidersOfBrohan:Fire('QUEST_DETAIL')")
        said = list(lua.eval("C_VoiceChat.said").values())
        check("voice reads the title first", said[:1] == ["The Night Watch."], said)
        check("signature without destination kept", N.api == "plain", N.api)
        lua.execute("RidersOfBrohan:Fire('VOICE_CHAT_TTS_PLAYBACK_FINISHED') RidersOfBrohan:Fire('QUEST_ACCEPTED', 57) WOW.RunTimers()")
        for _ in range(8):
            lua.execute("RidersOfBrohan:Fire('VOICE_CHAT_TTS_PLAYBACK_FINISHED')")
        said = list(lua.eval("C_VoiceChat.said").values())
        check("voice reads the quest text", any("Darkshire is under siege" in x for x in said), said)
        check("on accept: task, chain and turn-in", any(x.startswith("Your task: Kill 8") for x in said)
              and any("part 2 of 3" in x and "The Night Watch" in x for x in said) and any(x.startswith("Hand it in to") for x in said), said)
        check("journal marks accepted", ns.char.journal[57].a is not None)
        story = list(N.StoryLines(57)[0].values())
        check("/rob story: chain and how you got here", any("part 2 of 3" in x for x in story) and "How you got here:" in story, story)
        check("story is the current quest when it's in your log", N.Current(ns.char.journal, lua.eval("{ [57] = {} }")) == 57)
        ctx = lua.eval("{ feed = {}, story = { 'The Night Watch (level 24)' } }")
        check("window shows a quest story section", any(s.key == "story" for s in ns.Panel.Sections(ctx).values()))
        # --- voices: quest givers in their own voice, the narrator for the rest ---
        V = lua.eval('''{ { voiceID = 1, name = 'Microsoft David Desktop - English (United States)' },
            { voiceID = 2, name = 'Microsoft Zira Desktop - English (United States)' },
            { voiceID = 3, name = 'Microsoft Mark - English (United States)' }, { voiceID = 4, name = 'Samantha' } }''')
        check("guess voice sex from names", N.GuessSex("Microsoft Zira Desktop") == 3 and N.GuessSex("Daniel") == 2
              and N.GuessSex("Microsoft Aria Online (Natural)") == 3 and N.GuessSex("Voice B") is None and N.GuessSex(None) is None)
        cfg = lua.eval("{ voice = 1 }")
        check("narrator is the voice the player picked", N.PickVoice(V, cfg, None) == 1)
        check("a female NPC gets a female voice", N.PickVoice(V, cfg, 3) == 2)
        check("a male NPC gets a male voice that isn't the narrator", N.PickVoice(V, cfg, 2) == 3)
        check("the player's male / female picks win", N.PickVoice(V, lua.eval("{ voice = 1, male = 1, female = 4 }"), 2) == 1
              and N.PickVoice(V, lua.eval("{ voice = 1, male = 1, female = 4 }"), 3) == 4)
        check("acted off: everyone in the narrator's voice", N.PickVoice(V, lua.eval("{ voice = 2, acted = false }"), 2) == 2)
        check("no voice fits: the game's alternate voice", N.PickVoice(lua.eval("{ { voiceID = 7, name = 'Voice A' } }"), lua.eval("{}"), 3, 7, 8) == 8)
        check("only voice fits is the narrator's: still that voice", N.PickVoice(lua.eval("{ { voiceID = 2, name = 'Zira' } }"), lua.eval("{ voice = 1 }"), 3) == 2)
        lua.execute('''
            C_VoiceChat.GetTtsVoices = function() return { { voiceID = 7, name = 'Microsoft David Desktop' },
                { voiceID = 9, name = 'Microsoft Zira Desktop' } } end
            C_VoiceChat.said, C_VoiceChat.by = {}, {}
            local speak = C_VoiceChat.SpeakText
            C_VoiceChat.SpeakText = function(v, text, ...) table.insert(C_VoiceChat.by, v) return speak(v, text, ...) end
            WOW.npcSex = 3
            RidersOfBrohan.db.voice.voice = 1
            RidersOfBrohan:Fire('QUEST_DETAIL')
            for _ = 1, 4 do RidersOfBrohan:Fire('VOICE_CHAT_TTS_PLAYBACK_FINISHED') end''')
        by = list(lua.eval("C_VoiceChat.by").values())
        check("title in the narrator's voice, a female giver's words in a female voice", by[:2] == [7, 9], by)
        check("journal keeps the giver's sex", ns.char.journal[57].gs == 3)
        lua.execute('''C_VoiceChat.said, C_VoiceChat.by = {}, {}
            WOW.npcSex = 2 WOW.questDialog.reward = 'Well done. The dead will rest now.'
            RidersOfBrohan:Fire('QUEST_COMPLETE')''')
        by = list(lua.eval("C_VoiceChat.by").values())
        check("turn-in words in the ender's voice", by[:1] == [7] and ns.char.journal[57].es == 2, by)
        check("status names narrator and quest-giver voices", "Narrator Microsoft David" in N.Status() and "women Microsoft Zira" in N.Status(), N.Status())
        lua.execute("WOW._kv = WOW.printed WOW.printed = {} SlashCmdList.RIDERSOFBROHAN('voice female 1') SlashCmdList.RIDERSOFBROHAN('voice acted off')")
        check("/rob voice female <n>, acted off", ns.db.voice.female == 1 and ns.db.voice.acted is False and "narrator's voice" in N.Status())
        lua.execute("WOW.printed = {} SlashCmdList.RIDERSOFBROHAN('voice voices')")
        check("/rob voice voices marks male and female", "(female)" in lua.eval("table.concat(WOW.printed, ' ')"))
        lua.execute("for _, l in ipairs(WOW.printed) do table.insert(WOW._kv, l) end WOW.printed = WOW._kv")
        lua.execute('''SlashCmdList.RIDERSOFBROHAN('voice acted on') SlashCmdList.RIDERSOFBROHAN('voice female 0')
            WOW.npcSex = nil WOW.questDialog.reward = nil RidersOfBrohan.db.voice.voice = nil''')
        check("/rob voice female 0 clears it", ns.db.voice.female is None and ns.db.voice.acted is True)
        lua.execute("C_VoiceChat.said = {}")
        N.api = None
        ns.db.voice.volume = 80
        check("speaks with the Forever signature (voice, text, rate, volume, overlap)",
              N.SpeakNow("hi") is True and N.api == "plain" and lua.eval("C_VoiceChat.last.volume") == 80, N.apiError)
        # a stopped line's PLAYBACK_FINISHED must not skip the line that replaced it
        lua.execute("""local N = RidersOfBrohan.Narrator
            N.Stop() C_VoiceChat.said = {} WOW.time = WOW.time + 10
            N.Say({ 'old one', 'old two' })
            RidersOfBrohan:Fire('VOICE_CHAT_TTS_PLAYBACK_STARTED', 11)
            WOW.time = WOW.time + 1
            N.Say({ 'new one', 'new two' }, true)
            WOW.time = WOW.time + 1
            RidersOfBrohan:Fire('VOICE_CHAT_TTS_PLAYBACK_FINISHED', 11)""")
        said = list(lua.eval("C_VoiceChat.said").values())
        check("tts: the interrupted line's FINISHED doesn't skip the new line", said[-1] == "new one", said)
        lua.execute("""RidersOfBrohan:Fire('VOICE_CHAT_TTS_PLAYBACK_STARTED', 12)
            RidersOfBrohan:Fire('VOICE_CHAT_TTS_PLAYBACK_FINISHED', 11)""")
        check("tts: a FINISHED for another utterance is ignored", list(lua.eval("C_VoiceChat.said").values())[-1] == "new one")
        lua.execute("RidersOfBrohan:Fire('VOICE_CHAT_TTS_PLAYBACK_FINISHED', 12)")
        check("tts: our line's FINISHED starts the next", list(lua.eval("C_VoiceChat.said").values())[-1] == "new two")
        lua.execute("""local N = RidersOfBrohan.Narrator
            N.Stop() C_VoiceChat.said = {} N.Say({ 'cannot say', 'after a failure' })
            RidersOfBrohan:Fire('VOICE_CHAT_TTS_PLAYBACK_FAILED', 13, 5)""")
        check("tts: a line the client can't say doesn't hold up the next", list(lua.eval("C_VoiceChat.said").values())[-1] == "after a failure")
        lua.execute("""local N = RidersOfBrohan.Narrator
            N.Stop() N.sawStarted = nil C_VoiceChat.said = {} WOW.time = WOW.time + 10
            N.Say({ 'a', 'b' }) WOW.time = WOW.time + 1
            N.Say({ 'c', 'd' }, true)
            RidersOfBrohan:Fire('VOICE_CHAT_TTS_PLAYBACK_FINISHED')""")
        check("tts without STARTED events: a FINISHED right after a stop is the old line's", list(lua.eval("C_VoiceChat.said").values())[-1] == "c")
        lua.execute("RidersOfBrohan:Fire('VOICE_CHAT_TTS_PLAYBACK_FINISHED')")
        check("tts without STARTED events: the next FINISHED moves on", list(lua.eval("C_VoiceChat.said").values())[-1] == "d")
        lua.execute("RidersOfBrohan.Narrator.Stop() WOW.time = WOW.time + 10")
        # lore: once per place, the town's first; a quest's own from the AI plan; nothing when off
        zone = next(iter(ns.Lore.zones.keys()))
        sub_ = next(iter(ns.Lore["sub"].keys()))
        check("lore due: the town, then its zone, then nothing", N.LoreDue(zone, sub_, lua.eval("{}"))[0] == sub_
              and N.LoreDue(zone, sub_, lua.table_from({sub_: True}))[0] == zone and N.LoreDue(zone, sub_, lua.table_from({sub_: True, zone: True})) is None)
        lua.globals().WOW.loreZone = zone
        lua.execute("""WOW.realZone = RidersOfBrohan.Map.CurrentZone RidersOfBrohan.Map.CurrentZone = function() return WOW.loreZone end
            RidersOfBrohan.char.loreHeard = {} C_VoiceChat.said = {} WOW.timers = {}
            RidersOfBrohan.db.voice.lore = false RidersOfBrohan:Fire('ZONE_CHANGED_NEW_AREA') WOW.RunTimers() WOW.n0 = #C_VoiceChat.said
            RidersOfBrohan.db.voice.lore = true RidersOfBrohan.db.enabled = false RidersOfBrohan:Fire('ZONE_CHANGED_NEW_AREA') WOW.RunTimers()
            RidersOfBrohan.db.enabled = true WOW.n1 = #C_VoiceChat.said
            RidersOfBrohan:Fire('ZONE_CHANGED_NEW_AREA') RidersOfBrohan:Fire('ZONE_CHANGED') WOW.RunTimers() WOW.n2 = #C_VoiceChat.said""")
        said = list(lua.eval("C_VoiceChat.said").values())
        check("lore: silent when lore or the addon is off", lua.eval("WOW.n0") == 0 and lua.eval("WOW.n1") == 0)
        check("lore: a new zone is introduced by name", said[:1] == [zone + "."], said)
        lua.execute("RidersOfBrohan.Narrator.Stop() C_VoiceChat.said = {} RidersOfBrohan:Fire('ZONE_CHANGED_NEW_AREA') WOW.RunTimers()")
        check("lore: told once per zone", len(list(lua.eval("C_VoiceChat.said").values())) == 0)
        lua.execute("""WOW.keepPlan = RidersOfBrohan.Plan RidersOfBrohan.Plan = { lore = { [57] = 'The watch stands alone.' }, waypoints = {} }
            RidersOfBrohan:Fire('QUEST_ACCEPTED', 57) WOW.RunTimers()""")
        check("lore: the plan's words for a quest come first when you accept it", list(lua.eval("C_VoiceChat.said").values())[:1] == ["The watch stands alone."],
              list(lua.eval("C_VoiceChat.said").values()))
        check("lore: and are in /rob story", "The watch stands alone." in list(N.StoryLines(57)[0].values()))
        lua.execute("""RidersOfBrohan.Plan = WOW.keepPlan RidersOfBrohan.Map.CurrentZone = WOW.realZone
            RidersOfBrohan.Narrator.Stop() C_VoiceChat.said = {} RidersOfBrohan.Narrator.Answer('Sell the cloth.')""")
        check("the AI's answer is read aloud", "Sell the cloth" in " ".join(lua.eval("C_VoiceChat.said").values()) or lua.eval("#RidersOfBrohan.Narrator.queue") > 0,
              list(lua.eval("C_VoiceChat.said").values()))
        lua.execute("RidersOfBrohan.Narrator.Stop() C_VoiceChat.said = {} RidersOfBrohan.db.voice.on = false RidersOfBrohan.Narrator.Answer('x') RidersOfBrohan:Fire('ZONE_CHANGED') WOW.RunTimers() RidersOfBrohan.db.voice.on = true")
        check("voice off: no answer, no lore", len(list(lua.eval("C_VoiceChat.said").values())) == 0)
        # closing the quest window: accepted (already in the log) keeps reading; declined stops it
        lua.execute("""WOW.questDialog = { id = 57, title = 'The Night Watch', text = 'Darkshire is under siege.' }
            RidersOfBrohan:Fire('QUEST_DETAIL') C_VoiceChat.stopped = nil
            WOW.quests = { { title = 'The Night Watch', questID = 57, level = 24, isHeader = false } }
            RidersOfBrohan:Fire('QUEST_FINISHED') WOW.RunTimers()""")
        check("closing an accepted quest doesn't cut the reading (slow QUEST_ACCEPTED)", lua.eval("C_VoiceChat.stopped") is None)
        lua.execute("""WOW.quests = {} RidersOfBrohan:Fire('QUEST_DETAIL') C_VoiceChat.stopped = nil
            RidersOfBrohan:Fire('QUEST_FINISHED') WOW.RunTimers()""")
        check("declining a quest stops the reading", lua.eval("C_VoiceChat.stopped") is True)
        lua.execute("RidersOfBrohan.Narrator.Stop() WOW.questDialog = {}")
        lua.execute("WOW.realIsLoaded = C_AddOns.IsAddOnLoaded C_AddOns.IsAddOnLoaded = function(n) return n == 'VoiceOver' end C_VoiceChat.said = {}")
        N.Stop()
        lua.execute("RidersOfBrohan:Fire('QUEST_DETAIL')")
        check("another narration addon reads the quest, not us", len(list(lua.eval("C_VoiceChat.said").values())) == 0 and N.OtherVoice() == "VoiceOver")
        lua.execute("C_AddOns.IsAddOnLoaded = WOW.realIsLoaded C_VoiceChat = nil")
        N.api = None
        check("no TTS in the client: no error", N.SpeakNow("hi") is False and N.Status().find("TTS: none") is not None)
        lua.execute("WOW._kept = WOW.printed WOW.printed = {} SlashCmdList.RIDERSOFBROHAN('voice off')")
        check("/rob voice off", ns.db.voice.on is False and "Voice off" in lua.eval("table.concat(WOW.printed, ' ')"))
        lua.execute("WOW.printed = {} SlashCmdList.RIDERSOFBROHAN('story 57')")
        check("/rob story 57 prints the chain", "part 2 of 3" in lua.eval("table.concat(WOW.printed, ' ')"))
        lua.execute("for _, l in ipairs(WOW.printed) do table.insert(WOW._kept, l) end WOW.printed = WOW._kept")
        lua.execute("WOW.questDialog = {} RidersOfBrohan.char.journal = {}")
        # crowded camp nudge: only kill / collect quests by our data's QuestKind (Crowded.lua)
        qof = lua.eval("function(id) return RidersOfBrohan.Crowded.QuestOf({ kind = 'quest', questID = id }) end")
        check("crowded: our data says kill (7 Kobold Camp Cleanup) yes, delivery (5 Jitters' Growling Gut) no", qof(7) == 7 and qof(5) is None,
              (qof(7), qof(5), lua.eval("RidersOfBrohan.QuestData.Ready()"), lua.eval("RidersOfBrohan.QuestData.Quest(5) and RidersOfBrohan.QuestData.db.DB.QuestKind(RidersOfBrohan.QuestData.Quest(5))")))

        # --- /rob wrong: a spot the player says is wrong leaves the picks (WrongSpots.lua) ---
        W = ns.WrongSpots
        lua.execute("""RidersOfBrohan.db.wrongSpots = {} WOW._kept = WOW.printed WOW.printed = {}
            WOW.level = 13 WOW.zoneMap = 1436 WOW.px = 0.56 WOW.py = 0.47
            WOW.quests = { { title = 'Westfall Stew', questID = 38, level = 13, isHeader = false, done = false } }""")
        ns.QuestData.Invalidate()
        first = L.NearestForQuest(38)
        check("wrong: Westfall Stew has an objective spot to mark", first is not None and first.locKind == "objective" and first.npcID is not None)
        lua.execute("RidersOfBrohan.Guide.current = RidersOfBrohan.QuestLoc.NearestForQuest(38)")
        lua.execute("local t = RidersOfBrohan.Guide.current t.kind, t.key, t.questID = 'quest', 'q38', 38")
        lua.execute("SlashCmdList.RIDERSOFBROHAN('wrong nothing|cff drops here')")
        rep = ns.db.wrongSpots[1]
        check("wrong: report recorded account-wide with quest, kind, place, map size, distance, note",
              rep is not None and rep.questID == 38 and rep.kind == "objective" and rep.mapID == 1436 and rep.mapW == 1000
              and rep.mapH == 1000 and rep.distance is not None and rep.note == "nothing/cff drops here" and rep.zone == "Westfall"
              and rep.npcID == first.npcID and rep.version is not None and rep.time is not None,
              rep and (rep.questID, rep.kind, rep.mapID, rep.mapW, rep.note, rep.zone))
        out = lua.eval("table.concat(WOW.printed, ' ')")
        check("wrong: one line says what was marked and how to undo", "Marked wrong: the objective spot of Westfall Stew" in out and "/rob wrong undo" in out, out[:300])
        nxt = L.NearestForQuest(38)
        check("wrong: the arrow moves to another camp (not within 40 yards)", nxt is not None
              and (W.Distance(rep, nxt.mapID, nxt.x * 100, nxt.y * 100) or 999) > 40, nxt and (nxt.npc, nxt.x, nxt.y))
        check("wrong: the spots list says how many were left out", L.ObjectiveSpots(38)[1] is not None and L.DroppedSpots(38) >= 1, L.DroppedSpots(38))
        check("wrong: event logged for the AI", any(e.kind == "wrong_spot" for e in ns.char.log.values()))
        # the Questie fallback is filtered too (the data addon missing or not ready)
        lua.execute(f"""WOW._qz = RidersOfBrohan.Questie
            RidersOfBrohan.Questie = {{ NearestForQuest = function() return {{ mapID = {rep.mapID}, x = {rep.x / 100}, y = {rep.y / 100} }} end,
                                        FinisherForQuest = function() return nil end, Ready = function() return true end }}""")
        lua.execute("WOW._qdReady = RidersOfBrohan.QuestData.Ready RidersOfBrohan.QuestData.Ready = function() return false end")
        check("wrong: Questie fallback spot marked wrong gives no arrow", L.NearestForQuest(38) is None)
        lua.execute("RidersOfBrohan.QuestData.Ready = WOW._qdReady RidersOfBrohan.Questie = WOW._qz")
        lua.execute("WOW.printed = {} SlashCmdList.RIDERSOFBROHAN('wrong list')")
        out = lua.eval("table.concat(WOW.printed, ' ')")
        check("wrong list shows the report", "1 wrong spot(s)" in out and "Westfall Stew" in out and "nothing/cff drops here" in out, out[:300])
        lua.execute("WOW.printed = {} SlashCmdList.RIDERSOFBROHAN('wrong undo')")
        back = L.NearestForQuest(38)
        check("wrong undo: list empty and the first camp is back", len(list(ns.db.wrongSpots.values())) == 0 and back.x == first.x and back.y == first.y
              and "Undone" in lua.eval("table.concat(WOW.printed, ' ')"))
        # turn-in: the finisher's marked spot is dropped (another spawn of the NPC, or none)
        fin = L.FinisherForQuest(38)
        check("wrong: Westfall Stew has a turn-in to mark", fin is not None and fin.locKind == "turnin")
        if fin is not None:
            lua.execute(f"RidersOfBrohan.WrongSpots.Add(RidersOfBrohan.WrongSpots.List(), {{ questID = 38, kind = 'turnin', mapID = {fin.mapID}, x = {fin.x * 100}, y = {fin.y * 100}, mapW = 1000, mapH = 1000 }})")
            fin2 = L.FinisherForQuest(38)
            check("wrong: marked turn-in left out", fin2 is None or (fin2.mapID != fin.mapID or ((fin2.x - fin.x) ** 2 + (fin2.y - fin.y) ** 2) ** 0.5 * 1000 > 40), fin2 and (fin2.x, fin2.y))
            check("wrong: an objective report doesn't hide the turn-in (kind matters)", L.ObjectiveSpots(38)[1] is not None and L.DroppedSpots(38) == 0)
            lua.execute("RidersOfBrohan.db.wrongSpots = {}")
        # quest giver: the marked giver isn't offered (pickups, batching, detours share QuestLoc)
        lua.execute("WOW.quests = {}")
        ns.QuestData.Invalidate()
        av = [a for a in L.AvailableQuests(13, 80).values() if a.target.mapID == 1436]
        check("wrong: a Westfall quest giver to mark", len(av) > 0)
        if av:
            a = av[0]
            lua.execute(f"RidersOfBrohan.WrongSpots.Add(RidersOfBrohan.WrongSpots.List(), {{ questID = {a.questID}, kind = 'giver', mapID = 1436, x = {a.target.x * 100}, y = {a.target.y * 100}, mapW = 1000, mapH = 1000 }})")
            g = L.GiverForQuest(a.questID)
            check("wrong: marked giver left out", g is None or ((g.x - a.target.x) ** 2 + (g.y - a.target.y) ** 2) ** 0.5 * 1000 > 40)
            check("wrong: QuestLoc.Reported for batching/detours", L.Reported(a.questID, "giver", ns.QuestData.Quest(a.questID).sl) is True)
            again = [x for x in L.AvailableQuests(13, 80).values() if x.questID == a.questID]
            check("wrong: pickup list skips or moves it", not again or again[0].target.x != a.target.x or again[0].target.y != a.target.y)
            lua.execute("RidersOfBrohan.db.wrongSpots = {}")
        # plan step: marked, the plan moves to the next step; undo puts it back
        lua.execute("""WOW._manual = RidersOfBrohan.Guide.manual RidersOfBrohan.Guide.manual = nil RidersOfBrohan.Plan.updated = 'wrong-test' RidersOfBrohan.char.notesVersion = nil
            RidersOfBrohan.Plan.waypoints = { { title = 'Stew camp', zone = 'Westfall', x = 40, y = 30, done = 38 },
                                              { title = 'Next', zone = 'Westfall', x = 60, y = 60, travel = true } }
            WOW.quests = { { title = 'Westfall Stew', questID = 38, level = 13, isHeader = false, done = false } }""")
        ns.QuestData.Invalidate()
        ns.Guide.Recompute(ns.Guide)
        check("wrong: plan step active", ns.Guide.current.kind == "claude" and ns.Guide.current.key == "claude:1", ns.Guide.current.key)
        lua.execute("SlashCmdList.RIDERSOFBROHAN('wrong')")
        rep = ns.db.wrongSpots[1]
        check("wrong: plan step recorded with its quest and plan key", rep is not None and rep.kind == "plan" and rep.questID == 38
              and rep.key == "plan:wrong-test:1" and rep.note is None and abs(rep.x - 40) < 0.01)
        check("wrong: plan moves on", ns.char.noteIndex == 2 and ns.Guide.current.title == "Next", (ns.char.noteIndex, ns.Guide.current.title))
        lua.execute("SlashCmdList.RIDERSOFBROHAN('wrong undo')")
        check("wrong undo: plan step back", ns.char.noteIndex == 1 and ns.Guide.current.title == "Stew camp", (ns.char.noteIndex, ns.Guide.current.title))
        lua.execute("RidersOfBrohan.Plan.waypoints = {} RidersOfBrohan.Plan.updated = nil RidersOfBrohan.Guide.manual = WOW._manual")
        lua.execute("RidersOfBrohan.Guide.current = { kind = 'travel', mapID = 1436, x = 0.5, y = 0.5 }")
        lua.execute("WOW.printed = {} RidersOfBrohan.WrongSpots.Mark('x')")
        check("wrong: travel goal can't be marked", len(list(ns.db.wrongSpots.values())) == 0 and "Nothing to mark" in lua.eval("table.concat(WOW.printed, ' ')"))
        lua.execute("RidersOfBrohan.WrongSpots.Add(RidersOfBrohan.WrongSpots.List(), { questID = 1, kind = 'giver', mapID = 1436, x = 1, y = 1 })")
        lua.execute("WOW.printed = {} SlashCmdList.RIDERSOFBROHAN('wrong clear')")
        check("wrong clear empties the list", len(list(ns.db.wrongSpots.values())) == 0 and "Cleared 1" in lua.eval("table.concat(WOW.printed, ' ')"))
        lua.execute("for _, l in ipairs(WOW.printed) do table.insert(WOW._kept, l) end WOW.printed = WOW._kept")


        # class trainer with the data addon: a known NPC decides by its exact class; nearest trainer
        lua.execute("""RidersOfBrohan.char.training = nil WOW.guids = { npc = 'Creature-0-1-0-1-375-0000' }
            WOW.trainer = { services = { { name = 'Renew', kind = 'available', cost = 1200, level = 24 } } }
            RidersOfBrohan:Fire('TRAINER_SHOW') WOW.RunTimers() RidersOfBrohan:Fire('TRAINER_CLOSED')""")
        check("trainer: known priest trainer cached by its NPC id", ns.char.training is not None and ns.char.training.trainer.npc == 375)
        lua.execute("""RidersOfBrohan.char.training = nil WOW.guids = { npc = 'Creature-0-1-0-1-198-0000' }
            RidersOfBrohan:Fire('TRAINER_SHOW') WOW.RunTimers() RidersOfBrohan:Fire('TRAINER_CLOSED')""")
        check("trainer: a mage trainer isn't a priest's class trainer", ns.char.training is None)
        npc, dyd = ns.Trainer.Nearest("PRIEST")
        check("trainer: nearest priest trainer is a friendly priest trainer", npc is not None and npc.tr == "Priest" and "A" in list(npc.f.values()) and dyd is not None,
              npc and (npc.n, dyd))
        lua.execute("WOW.trKept2, WOW.printed = WOW.printed, {} SlashCmdList.RIDERSOFBROHAN('train')")
        out = lua.eval("table.concat(WOW.printed, '\\n')")
        lua.execute("for _, l in ipairs(WOW.printed) do table.insert(WOW.trKept2, l) end WOW.printed = WOW.trKept2")
        check("trainer: /rob train names the nearest class trainer, no visit -> rough guess", "Nearest Priest trainer" in out and "rough Classic guess" in out, out)
        lua.execute("WOW.guids = nil WOW.trainer = nil RidersOfBrohan.char.training = nil")

        perf_data_tests(lua, ns, fire)

        lua.execute("WOW.quests = {} ROBDB = nil")
        ns.QuestData.db = None

    # --- /rob wrong: the pure part (WrongSpots.lua; the MCP server loads the same file) ---
    W = ns.WrongSpots
    rep = lua.eval("{ questID = 5, kind = 'giver', mapID = 1436, x = 50, y = 50, mapW = 2000, mapH = 1000 }")
    check("wrong distance: map size in yards per axis", abs(W.Distance(rep, 1436, 51, 50) - 20) < 1e-6 and abs(W.Distance(rep, 1436, 50, 52) - 20) < 1e-6)
    check("wrong distance: another map is never near", W.Distance(rep, 1429, 50, 50) is None)
    bare = lua.eval("{ questID = 5, kind = 'giver', mapID = 1436, x = 50, y = 50 }")
    check("wrong distance: no map size -> FALLBACK_PCT is 40 yards", abs(W.Distance(bare, 1436, 50 + W.FALLBACK_PCT, 50) - 40) < 1e-6)
    lst = lua.eval("{ { questID = 5, kind = 'giver', mapID = 1436, x = 50, y = 50, mapW = 1000, mapH = 1000, note = 'old' },"
                   "  { questID = 5, kind = 'objective', mapID = 1436, x = 50, y = 50, mapW = 1000, mapH = 1000 },"
                   "  { questID = 5, kind = 'giver', mapID = 1436, x = 50.5, y = 50, mapW = 1000, mapH = 1000, note = 'new' },"
                   "  { kind = 'plan', mapID = 1436, x = 10, y = 10, mapW = 1000, mapH = 1000 } }")
    r, d, i = W.Match(lst, 5, "giver", 1436, 50.2, 50)
    check("wrong match: newest report for the same quest and kind", r is not None and r.note == "new" and i == 3 and abs(d - 3) < 1e-6, (r and r.note, d, i))
    check("wrong match: outside 40 yards no match", W.Match(lst, 5, "giver", 1436, 55, 50) is None)
    check("wrong match: another quest no match", W.Match(lst, 6, "giver", 1436, 50, 50) is None)
    check("wrong match: kind nil matches any kind (AI checks)", W.Match(lst, 5, None, 1436, 50, 50.1) is not None)
    check("wrong match: questless plan report matches a questless point", W.Match(lst, None, "plan", 1436, 10, 10.5) is not None)
    kept, dropped = W.Filter(lua.eval("{ { map = 1436, x = 50, y = 50 }, { mapID = 1436, x = 80, y = 80 } }"), lst, 5, "objective")
    check("wrong filter keeps the other camp", dropped == 1 and len(list(kept.values())) == 1 and kept[1].x == 80)
    check("wrong note: chat escapes and control characters out, cut to NOTE_MAX",
          W.CleanNote("a|Hlink\nb\t c") == "a/Hlink b c" and len(W.CleanNote("x" * 200)) == W.NOTE_MAX and W.CleanNote("  ") is None)
    small = lua.eval("{}")
    for k in range(5):
        W.Add(small, lua.eval(f"{{ n = {k} }}"), 3)
    check("wrong add: oldest drop off past max", len(list(small.values())) == 3 and small[1].n == 2)
    plan = lua.eval("{ updated = 'p1', waypoints = { { title = 'a', pickup = { 7, 8 } }, { title = 'b' } } }")
    ft = lambda t: list(W.FromTarget(lua.eval(t), plan) or [])  # noqa: E731
    pos = "mapID = 1436, x = 0.5, y = 0.5"
    check("wrong target: plan step -> its first pickup quest and plan key", ft(f"{{ kind = 'claude', key = 'claude:1', {pos} }}")[:3] == [7, "plan", "plan:p1:1"])
    check("wrong target: travel-only plan step has no quest", ft(f"{{ kind = 'claude', key = 'claude:2', {pos} }}")[:3] == [None, "plan", "plan:p1:2"])
    check("wrong target: pickup -> giver", ft(f"{{ kind = 'pickup', key = 'a12', {pos} }}")[:2] == [12, "giver"])
    check("wrong target: turn-in", ft(f"{{ kind = 'turnin', key = 'q12', {pos} }}")[:2] == [12, "turnin"])
    check("wrong target: quest objective vs talk-to destination", ft(f"{{ kind = 'quest', questID = 12, locKind = 'objective', {pos} }}")[1] == "objective"
          and ft(f"{{ kind = 'quest', key = 'q12', locKind = 'turnin', {pos} }}")[1] == "turnin")
    check("wrong target: manual, travel and no position -> nothing", ft(f"{{ kind = 'manual', {pos} }}") == [] and ft(f"{{ kind = 'travel', {pos} }}") == []
          and ft("{ kind = 'turnin', key = 'q12' }") == [])
    check("wrong describe", W.Describe(lua.eval("{ kind = 'turnin', questID = 9, zone = 'Westfall', x = 1.25, y = 2 }"), "Stew")
          == "the turn-in of Stew (Westfall 1.2, 2.0)" or W.Describe(lua.eval("{ kind = 'turnin', questID = 9, zone = 'Westfall', x = 1.25, y = 2 }"), "Stew")
          == "the turn-in of Stew (Westfall 1.3, 2.0)")

    # self-test runs end to end in the stub (no Questie loaded -> those checks fail, that's fine)
    results, passed, failed = ns.SelfTest.Run()
    names = {r.name: r for r in results.values()}
    check("selftest ran", passed > 5 and "zone names" in names and ns.char.selftest.results is not None, f"{passed}/{failed}")
    check("selftest lists known gathering spell IDs", "gathering spells known" in names, list(names)[:5])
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
    lua.execute("WOW.combat = false RidersOfBrohan:Fire('PLAYER_REGEN_ENABLED') WOW.RunTimers()")
    check("ranks upgraded after combat", lua.eval("WOW.actions[1]") == 598 and lua.eval("WOW.actions[13]") == 598,
          (lua.eval("WOW.actions[1]"), lua.eval("WOW.actions[13]")))
    check("ranks leave max-rank spells alone", lua.eval("WOW.actions[2]") == 2050)
    check("ranks leave cursor empty", lua.eval("WOW.cursor") is None)

    # quest accept is the player's by default: the dialog stays open to read
    lua.execute("WOW.questDialog = { id = 98386, title = \"Alther's Mill\", xp = 1650 } RidersOfBrohan:Fire('QUEST_DETAIL')")
    check("no auto-accept by default", lua.eval("WOW.questDialog.accepted") is None)
    lua.execute("SlashCmdList.RIDERSOFBROHAN('autoaccept on')")
    lua.execute("WOW.questDialog = { id = 98386, title = \"Alther's Mill\", xp = 1650 } RidersOfBrohan:Fire('QUEST_DETAIL')")
    check("auto-accept when turned on", lua.eval("WOW.questDialog.accepted") is True)
    lua.execute("RidersOfBrohan.SkipQuests = RidersOfBrohan.SkipQuests or {} RidersOfBrohan.SkipQuests[999] = true")
    lua.execute("WOW.questDialog = { id = 999, title = 'Slow quest' } RidersOfBrohan:Fire('QUEST_DETAIL')")
    check("skip-list quest not accepted", lua.eval("WOW.questDialog.accepted") is None)
    lua.execute("SlashCmdList.RIDERSOFBROHAN('autoaccept off')")

    # auto sell: greys and plan 'vendor' items go; whites and AH items stay
    lua.execute("""
        WOW.items = { [1] = { name = 'Broken Fang', quality = 0, sellPrice = 12 },
                      [2] = { name = 'Linen Cloth', quality = 1, sellPrice = 13 },
                      [3] = { name = 'Minor Defense', quality = 1, sellPrice = 5 } }
        RidersOfBrohan.SellPlan = RidersOfBrohan.SellPlan or {}
        RidersOfBrohan.SellPlan[3] = { vendor = true }
        WOW.bag = { ['0:1'] = { id = 1, count = 3 }, ['0:2'] = { id = 2 }, ['1:4'] = { id = 3 } }
        WOW.sold = {}
        RidersOfBrohan:Fire('MERCHANT_SHOW')
        for _ = 1, 5 do WOW.RunTimers() end
    """)
    sold = sorted(lua.eval(f"WOW.sold[{i}]") for i in range(1, lua.eval("#WOW.sold") + 1))
    check("auto-sell greys + plan vendor items only", sold == ["0:1", "1:4"], sold)
    # reopening the vendor mid-sale: one sell chain, every item sold once
    lua.execute("""
        WOW.items[4] = { name = 'Torn Pelt', quality = 0, sellPrice = 3 }
        WOW.bag = { ['0:1'] = { id = 1 }, ['0:2'] = { id = 4 }, ['0:3'] = { id = 1 } }
        WOW.sold = {} WOW.timers = {}
        RidersOfBrohan:Fire('MERCHANT_SHOW')
        RidersOfBrohan:Fire('MERCHANT_CLOSED')
        RidersOfBrohan:Fire('MERCHANT_SHOW')
        for _ = 1, 6 do WOW.RunTimers() end
    """)
    sold = [lua.eval(f"WOW.sold[{i}]") for i in range(1, lua.eval("#WOW.sold") + 1)]
    check("auto-sell: a reopened vendor doesn't run two sell chains", sorted(sold) == ["0:1", "0:2", "0:3"], sold)
    # the grey-items reminder stays quiet while auto-sell is selling them
    lua.execute("""WOW.saidLines = {} WOW.realSay = RidersOfBrohan.Say
        RidersOfBrohan.Say = function(m) table.insert(WOW.saidLines, m) end
        WOW.bag = { ['0:1'] = { id = 1, count = 2 } } WOW.sold = {}
        RidersOfBrohan:Fire('MERCHANT_SHOW') WOW.RunTimers() RidersOfBrohan:Fire('MERCHANT_CLOSED')""")
    check("no 'sell your greys' line while auto-sell runs", not any("grey items" in (lua.eval(f"WOW.saidLines[{i}]") or "") for i in range(1, lua.eval("#WOW.saidLines") + 1)))
    lua.execute("""RidersOfBrohan.db.autoSell = false WOW.bag = { ['0:1'] = { id = 1, count = 2 } }
        RidersOfBrohan:Fire('MERCHANT_SHOW') WOW.RunTimers() RidersOfBrohan:Fire('MERCHANT_CLOSED')
        RidersOfBrohan.db.autoSell = true RidersOfBrohan.Say = WOW.realSay""")
    check("auto-sell off: the grey-items reminder", any("grey items" in (lua.eval(f"WOW.saidLines[{i}]") or "") for i in range(1, lua.eval("#WOW.saidLines") + 1)))
    lua.execute("WOW.bag = {} WOW.sold = {}")

    # turn-ins: only quests in your log; a repeatable hand-in (not in the log) is left to you
    lua.execute("WOW.quests = { { title = 'Kept', questID = 4242, isHeader = false } } WOW.questDialog = { id = 4242, title = 'Kept' } RidersOfBrohan:Fire('QUEST_PROGRESS')")
    check("turn-in: quest in the log is completed", lua.eval("WOW.questDialog.completed") is True)
    lua.execute("WOW.questDialog = { id = 7777, title = 'Additional Scales' } RidersOfBrohan:Fire('QUEST_PROGRESS')")
    check("turn-in: repeatable hand-in not in the log is left alone", lua.eval("WOW.questDialog.completed") is None)

    # keep rules (pure decision + the baked data)
    A = ns.Automation
    ents = lua.eval("""{
        { itemID = 1, quality = 0, price = 12, link = 'grey' },
        { itemID = 2, quality = 1, price = 13, link = 'spider leg', plan = { vendor = true } },
        { itemID = 3, quality = 1, price = 5, link = 'vendor me', plan = { vendor = true } },
        { itemID = 4, quality = 1, price = 50, link = 'ah item', plan = { vendor = true }, ahGain = 900 },
        { itemID = 5, quality = 1, price = 20, link = 'white, no plan' } }""")
    keep = lua.eval("function(id) if id == 2 then return 'recipe', 'Cooking: Kaldorei Spider Kabob' end end")
    sell, kept = A.Decide(ents, keep)
    check("keep: reagent and AH item kept, grey and plan-vendor sold, unplanned white untouched",
          sorted(sell[i].link for i in range(1, len(sell) + 1)) == ["grey", "vendor me"] and
          sorted(kept[i].link for i in range(1, len(kept) + 1)) == ["ah item", "spider leg"], (list(sell.values()), list(kept.values())))

    # companion window (pure parts)
    P = ns.Panel
    feed = lua.eval("{}")
    for i in range(12):
        P.Push(feed, f"line {i}", i, 8)
    check("panel feed keeps the newest 8, newest first", lua.eval("#select(1, ...)", feed) == 8 and feed[1].text == "line 11")
    check("lore: subzone beats zone", "dam" in (lua.eval("(RidersOfBrohan.LoreFor('Loch Modan', 'Stonewrought Dam'))") or "").lower())
    check("lore: zone when the subzone is unknown", lua.eval("select(2, RidersOfBrohan.LoreFor('Westfall', 'Nowhere'))") == "Westfall")
    r = P.NextWand("PRIEST", 13, "A", "Lesser Magic Wand")
    check("wand: priest 13 with a Lesser Magic Wand gets the Greater Magic Wand now", r.now and r.now.n == "Greater Magic Wand", r.now and r.now.n)
    check("wand: no wand advice for a warrior", P.NextWand("WARRIOR", 30, "A", None) is None)
    r = P.NextWand("MAGE", 10, "H", None)
    check("wand: no Alliance-only quest wand for Horde", all(w is None or w.f != "A" for w in (r.now, r.drop, r.soon)))
    lines = P.WandLines(P.NextWand("PRIEST", 27, "A", "Lesser Magic Wand"))
    check("wand lines name the current wand and the gain", "Lesser Magic Wand" in lines[1] and "%" in lines[2], list(lines.values()))
    keep2 = lua.eval("function(id) if id == 2 then return 'quest', 'Additional Scales needs it' end end")
    uses = lua.eval("function(id) if id == 3 then return { recipes = { { prof = 'Cooking', rec = { n = 'Herb Baked Egg' } } }, quests = {} } end return { recipes = {}, quests = {} } end")
    notes = P.BagNotes(lua.eval("{ { itemID = 2, name = 'Scale' }, { itemID = 3, name = 'Small Egg' }, { itemID = 4, name = 'Rock' } }"), keep2, uses, lua.eval("{}"))
    check("bag notes: quest item kept, egg points at Cooking, junk silent",
          notes[1] == "Scale: keep, Additional Scales needs it." and "Cooking" in notes[2] and notes[3] is None, list(notes.values()))
    secs = P.Sections(lua.eval("{ feed = {}, lore = 'x', loreWhere = 'Here', wand = { 'w' }, free = {} }"))
    check("panel sections: Now, Here, Upgrades", [secs[i].key for i in range(1, len(secs) + 1)] == ["now", "here", "up"])
    lua.execute("RidersOfBrohanDB.panel.shown = true RidersOfBrohan.Say('to the window', 'paneltest', true)")
    check("Say goes to the window, not chat, while it's shown",
          ns.Panel.feed[1].text == "to the window" and "to the window" not in lua.eval("table.concat(WOW.printed, ' ')"))
    lua.execute("RidersOfBrohanDB.panel.shown = false RidersOfBrohan.Say('to chat', 'paneltest2', true)")
    check("Say prints in chat when the window is hidden", "to chat" in lua.eval("table.concat(WOW.printed, ' ')"))
    lua.execute("RidersOfBrohanDB.panel.shown = true")

    # quests ranked by the client's own XP
    lua.execute("WOW.quests = { { title = 'A', questID = 1, isHeader = false }, { title = 'B', questID = 2, isHeader = false } } WOW.questXP = { [1] = 200, [2] = 1650 }")
    top = ns.Automation.QuestXP()
    check("quests ranked by XP", top[1].id == 2 and top[1].xp == 1650)

    # questing mode: off clears the goal and hides the arrow; plan status tracks the plan
    lua.execute("SlashCmdList.RIDERSOFBROHAN('questing off')")
    check("questing off clears goal", ns.Guide.current is None and not ns.Arrow.GetTarget())
    lua.execute("RidersOfBrohan.char.questing = true RidersOfBrohan.Guide:Recompute()")
    check("questing back on picks a goal", ns.Guide.current is not None)
    lua.execute("""
        RidersOfBrohan.Plan.updated = 'status-test'
        RidersOfBrohan.Plan.waypoints = { { title = 'Kill', zone = 'Westfall', x = 50, y = 50, done = 4242 } }
        WOW.quests = { { title = 'Q', questID = 4242, isHeader = false, done = false } }
    """)
    check("plan status active", lua.eval("RidersOfBrohan.Guide:PlanStatus().status") == "active")
    lua.execute("WOW.quests = {}")
    check("plan status finished", lua.eval("RidersOfBrohan.Guide:PlanStatus().status") == "finished")
    lua.execute("RidersOfBrohan.Guide:Recompute()")
    out2 = lua.eval("table.concat(WOW.printed, ' ')")
    check("finished plan tells player to re-plan", "plan my session" in out2)
    lua.execute("RidersOfBrohan.Plan.waypoints = {}")
    check("arrow default above head", lua.eval("RidersOfBrohanDB.arrow.y") == 280, lua.eval("RidersOfBrohanDB.arrow.y"))

    # /rob plan: records the request and reloads; companion status is reported after login
    lua.execute("WOW.savedPrinted = WOW.printed WOW.reloaded = false SlashCmdList.RIDERSOFBROHAN('plan')")
    check("/rob plan records request", lua.eval("RidersOfBrohan.char.planRequest") is not None)
    lua.execute("RidersOfBrohan.Companion = { state = 'ready', request = RidersOfBrohan.char.planRequest, message = 'Go to Darkshire' } WOW.printed = {}")
    lua.execute("RidersOfBrohan:Fire('CG_READY') WOW.RunTimers()")
    out3 = lua.eval("table.concat(WOW.printed, ' ')")
    check("companion ready is announced", "New plan loaded" in out3, out3[:200])
    lua.execute("RidersOfBrohan.char.planRequest = time() RidersOfBrohan.char.planRequestSeen = nil RidersOfBrohan.Companion = { state = 'none' } WOW.printed = {}")
    lua.execute("RidersOfBrohan:Fire('CG_READY') WOW.RunTimers()")
    out4 = lua.eval("table.concat(WOW.printed, ' ')")
    check("missing companion is reported", "isn't running" in out4, out4[:200])
    lua.execute("RidersOfBrohan.char.planRequest = nil WOW.printed = WOW.savedPrinted")

    # /rob ask: question rides with the sync; the answer is printed after reload
    lua.execute("WOW.savedPrinted = WOW.printed WOW.reloaded = false SlashCmdList.RIDERSOFBROHAN('ask what do I do with Wool Cloth?')")
    check("/rob ask stores question + reloads", lua.eval("RidersOfBrohan.char.aiAsk.text") == "what do I do with Wool Cloth?" and lua.eval("WOW.reloaded") is True)
    lua.execute("RidersOfBrohan.Companion = { state = 'ready', kind = 'answer', request = RidersOfBrohan.char.aiAsk.at, message = 'Keep 20 for First Aid, sell the rest.' } WOW.printed = {}")
    lua.execute("RidersOfBrohan:Fire('CG_READY') WOW.RunTimers()")
    out5 = lua.eval("table.concat(WOW.printed, ' ')")
    check("AI answer printed once", "Keep 20 for First Aid" in out5 and lua.eval("RidersOfBrohan.char.aiAskSeen") is True, out5[:200])
    lua.execute("WOW.printed = {} RidersOfBrohan:Fire('CG_READY') WOW.RunTimers()")
    check("answer not repeated", "Keep 20" not in lua.eval("table.concat(WOW.printed, ' ')"))
    lua.execute("RidersOfBrohan.char.aiAsk = nil RidersOfBrohan.Companion = nil WOW.printed = WOW.savedPrinted")

    # bars: snapshot shows keybinds; plan fills EMPTY slots only; macros created
    lua.execute("""
        WOW.book = { { id = 585, name = 'Smite', rank = 1 }, { id = 2651, name = 'Perception' }, { id = 2096, name = 'Mind Vision', rank = 1 } }
        WOW.actions = { [1] = 585 }
        WOW.bindings = { ACTIONBUTTON1 = '1', MULTIACTIONBAR1BUTTON2 = 'SHIFT-2' }
        WOW.macros = {}
        RidersOfBrohan.Plan.macros = { { name = 'SP Dots', body = '#showtooltip\\n/cast Shadow Word: Pain' } }
        RidersOfBrohan.Plan.bars = {
            { slot = 1, spell = 'Perception' },          -- occupied: must be kept
            { slot = 62, spell = 'Perception' },
            { slot = 63, spell = 'Mind Vision' },
            { slot = 64, macro = 'SP Dots' },
        }
    """)
    snap = lua.eval("RidersOfBrohan.Bars.Snapshot()")
    s1 = [s for s in snap.slots.values() if s.slot == 1][0]
    check("bars snapshot has keybind", s1["keys"] == "1" and s1.name.startswith("Smite"), (s1["keys"], s1.name))
    lua.execute("RidersOfBrohan.Bars.Apply(false)")
    check("bars preview changes nothing", lua.eval("WOW.actions[62]") is None)
    lua.execute("RidersOfBrohan.Bars.Apply(true)")
    check("bars keep occupied slot", lua.eval("WOW.actions[1]") == 585)
    check("bars place unranked + ranked spells", lua.eval("WOW.actions[62]") == 2651 and lua.eval("WOW.actions[63]") == 2096)
    check("bars create + place macro", lua.eval("WOW.macros[1] and WOW.macros[1].name") == "SP Dots" and lua.eval("WOW.actions[64]") == "macro:1")
    lua.execute("RidersOfBrohan.Plan.macros = nil RidersOfBrohan.Plan.bars = nil WOW.actions = {} WOW.book = {}")

    # --- other automation addons doing our chores (Clash.lua) ---
    CL = ns.Clash
    lua.execute("WOW.keepPrinted = WOW.printed")  # the coaching check at the end reads these
    others = lua.eval("""{
        { label = 'Leatrix Plus', can = { turnin = true, accept = true, sell = true, repair = true },
          opts = { turnin = true, accept = true, sell = true, repair = false } },
        { label = 'Questie', can = { turnin = true, accept = true }, opts = { turnin = false, accept = true } },
        { label = 'Zygor Guides', can = { turnin = true, accept = true } },
    }""")
    ours = lua.eval("{ turnin = true, accept = false, sell = true, repair = true }")
    found = list(CL.Find(others, ours).values())
    by = {f.key: f for f in found}
    check("clash: only chores both do, ours on", sorted(by) == ["sell", "turnin"], sorted(by))
    check("clash: option on = sure, unreadable = maybe, off = not listed",
          list(by["turnin"].sure.values()) == ["Leatrix Plus"] and list(by["turnin"].maybe.values()) == ["Zygor Guides"])
    check("clash: their auto-accept doesn't clash while ours is off", "accept" not in by)
    msg = CL.Message(CL.Find(others, ours))
    check("clash: one line names the addons and our off commands",
          msg is not None and "\n" not in msg and "Leatrix Plus" in msg and "Zygor Guides (maybe)" in msg
          and "/rob autoquest off" in msg and "/rob autosell off" in msg and "/rob autorepair off" not in msg, msg)
    check("clash: nothing to say without overlap", CL.Message(CL.Find(lua.eval("{}"), ours)) is None)
    check("clash: our addon off -> no chores of ours",
          len(CL.Find(others, CL.Ours(lua.eval("{ enabled = false, autoQuest = true, autoSell = true }")))) == 0)
    o = CL.Ours(lua.eval("{ enabled = true, autoQuest = true, autoAccept = true, autoSell = false, autoRepair = true }"))
    check("clash: ours from settings", o.turnin and o.accept and not o.sell and o.repair)
    # reading their saved settings: shapes from their public source, errors never escape
    read = lua.eval("""function()
        local loaded = { Questie = true, Leatrix_Plus = true, RXPGuides = true, ZygorGuidesViewerClassic = true, AutoTurnIn = true }
        local G = {
            Questie = { db = { profile = { autocomplete = true, autoAccept = { enabled = false } } } },
            LeaPlusDB = { AutomateQuests = 'Off', AutoSellJunk = 'On', AutoRepairGear = 'Off' },
            RXPSettings = { profileKeys = { ['Tester - TestRealm'] = 'Mine' },
                profiles = { Mine = { enableQuestAutomation = false, autoSellJunk = true } } },
            AutoTurnIn = { db = { profile = { enabled = true, completeonly = true, sell_junk = 1, auto_repair = true } } },
        }
        local out = {}
        for _, r in ipairs(RidersOfBrohan.Clash.Read(function(f) return loaded[f] end, G, 'Tester - TestRealm')) do
            out[r.label] = r.opts or 'unreadable'
        end
        return out
    end""")()
    q, lp, rxp, ati = read["Questie"], read["Leatrix Plus"], read["RestedXP"], read["AutoTurnIn"]
    check("clash read: Questie autocomplete / autoAccept.enabled", q.turnin is True and q.accept is False)
    check("clash read: Leatrix Plus On/Off strings", lp.turnin is False and lp.accept is False and lp.sell is True and lp.repair is False)
    check("clash read: RestedXP raw AceDB profile for this character", rxp.turnin is False and rxp.sell is True)
    check("clash read: AutoTurnIn turn-in only, no junk selling", ati.turnin is True and ati.accept is False and ati.sell is False and ati.repair is True)
    check("clash read: Zygor loaded, settings unknown", read["Zygor Guides"] == "unreadable")
    check("clash read: not loaded -> not listed", read["Guidelime"] is None)
    check("clash read: older Questie boolean autoaccept", lua.eval("""RidersOfBrohan.Clash.Read(function(f) return f == 'Questie' end,
        { Questie = { db = { profile = { autoaccept = true } } } })[1].opts.accept""") is True)
    bad = lua.eval("""RidersOfBrohan.Clash.Read(function(f) if f == 'Guidelime' then error('nope') end return f == 'Questie' end,
        { Questie = { db = setmetatable({}, { __index = function() error('broken addon') end }) } })""")
    check("clash read: a broken addon table or loader is survived", len(bad) == 1 and bad[1].opts is None)
    # live: an addon really loaded at login -> one line in chat
    lua.execute("""WOW.loaded = { Leatrix_Plus = true } LeaPlusDB = { AutomateQuests = 'On', AutoSellJunk = 'Off', AutoRepairGear = 'Off' }
        WOW.printed = {} RidersOfBrohan.db.autoQuest, RidersOfBrohan.db.autoSell = true, true""")
    CL.Report(False)
    lines = [x for x in lua.eval("WOW.printed").values() if "Other addons" in x]
    ok_st, detail = CL.SelfTest()
    check("clash live: Leatrix auto quests -> one line with /rob autoquest off", len(lines) == 1 and "/rob autoquest off" in lines[0], lines)
    check("clash selftest line names the overlap", ok_st is False and "Leatrix Plus" in detail and "quest turn-in" in detail, detail)
    lua.execute("WOW.loaded = nil LeaPlusDB = nil WOW.printed = {}")
    CL.Report(True)
    check("/rob clash all clear", any("No other addon" in x for x in lua.eval("WOW.printed").values()))
    check("clash selftest passes with nothing loaded", CL.SelfTest()[0] is True)
    lua.execute("WOW.printed = WOW.keepPrinted WOW.keepPrinted = nil")

    # --- crowded camp nudge (Crowded.lua) ---
    CR = ns.Crowded
    check("crowded due: 8 min at the camp", CR.Due(100, 580, True, 480) is True and CR.Due(100, 579, True, 480) is False)
    check("crowded due: never away from the camp or without a start", CR.Due(100, 9999, False, 480) is False and CR.Due(None, 9999, True, 480) is False)
    st = lua.eval("{}")
    steps = [CR.Step(st, "q1", 2, True, t, 480) for t in (0, 300, 470)]
    progressed = CR.Step(st, "q1", 3, True, 500, 480)
    later = CR.Step(st, "q1", 3, True, 979, 480), CR.Step(st, "q1", 3, True, 980, 480)
    check("crowded step: progress restarts the clock", steps == [False] * 3 and progressed is False and later == (False, True), (steps, later))
    left = CR.Step(st, "q1", 3, False, 1500, 480), CR.Step(st, "q1", 3, True, 1900, 480), CR.Step(st, "q1", 3, True, 1980, 480)
    check("crowded step: time away doesn't count", left == (False, False, True), left)
    check("crowded step: a new step starts over", CR.Step(st, "q2", 3, True, 2000, 480) is False)
    # end to end: a kill quest at its camp, counts stuck, the ticker runs
    lua.execute("""RidersOfBrohan.Crowded.Reset()
        WOW.saidLines = {} WOW.realSay = RidersOfBrohan.Say
        RidersOfBrohan.Say = function(m, key) table.insert(WOW.saidLines, m) end
        WOW.realObjs, WOW.objCount = C_QuestLog.GetQuestObjectives, 2
        C_QuestLog.GetQuestObjectives = function() return { { text = 'x', finished = false, numFulfilled = WOW.objCount, numRequired = 8 } } end
        WOW.zoneMap, WOW.px, WOW.py, WOW.combat, WOW.dead = 1436, 0.5, 0.5, false, false
        WOW.keepCurrent = RidersOfBrohan.Guide.current
        RidersOfBrohan.Guide.current = { kind = 'quest', key = 'q990001', questID = 990001, title = 'Busy Camp', mapID = 1436, x = 0.55, y = 0.5 }
        function WOW.Run(sec) for _ = 1, sec / 5 do WOW.time = WOW.time + 5 RidersOfBrohan.Crowded.Tick(5) end end""")
    said = lambda: list(lua.eval("WOW.saidLines").values())  # noqa: E731
    lua.execute("WOW.Run(420)")
    n7 = len(said())
    lua.execute("WOW.objCount = 3 WOW.Run(420)")
    n14 = len(said())
    lua.execute("WOW.Run(90)")
    first = said()
    lua.execute("WOW.Run(900)")
    check("crowded e2e: quiet while counts move", n7 == 0 and n14 == 0, (n7, n14))
    check("crowded e2e: says it once after 8 still minutes, offers /rob skip",
          len(first) == 1 and "Busy Camp" in first[0] and "8 minutes" in first[0] and "/rob skip" in first[0] and len(said()) == 1, said())
    lua.execute("""RidersOfBrohan.Crowded.Reset() WOW.saidLines = {} WOW.px = 0.95 WOW.Run(1500)""")
    away = len(said())
    lua.execute("WOW.px = 0.5 WOW.Run(400)")
    back = len(said())
    lua.execute("WOW.Run(100)")
    check("crowded e2e: away from the camp the clock waits", away == 0 and back == 0 and len(said()) == 1, (away, back, len(said())))
    lua.execute("RidersOfBrohan.Crowded.Reset() WOW.saidLines = {} RidersOfBrohan.db.crowdNudge = false WOW.Run(1200)")
    check("/rob busy off silences it", len(said()) == 0)
    lua.execute("""RidersOfBrohan.db.crowdNudge = true RidersOfBrohan.Crowded.Reset()
        RidersOfBrohan.Guide.current = { kind = 'turnin', key = 'q990001', title = 'Turn in', mapID = 1436, x = 0.55, y = 0.5 }
        WOW.Run(1200)""")
    check("crowded: only kill/collect steps, not turn-ins", len(said()) == 0)
    lua.execute("""RidersOfBrohan.Say = WOW.realSay C_QuestLog.GetQuestObjectives = WOW.realObjs
        RidersOfBrohan.Guide.current = WOW.keepCurrent RidersOfBrohan.Crowded.Reset() WOW.Run = nil""")

    # party: snapshot (no names) and the party coach (pure, then once per session)
    lua.execute("WOW.group = nil")
    pt = ns.State.Party()
    check("party: solo -> size 1, no members", pt.size == 1 and not pt.raid and len(pt.members) == 0, (pt.size, pt.raid))
    check("party: solo -> no advice", len(ns.Party.Advice(lua.eval("{ level = 20, size = 1, members = {} }"))) == 0)
    lua.execute("WOW.group = { units = { party1 = { level = 16, class = 'MAGE' }, party2 = { level = 31, class = 'WARRIOR' } } }")
    pt = ns.State.Party()
    m = [(x.level, x["class"]) for x in pt.members.values()]
    check("party: size counts you, members are the others", pt.size == 3 and not pt.raid and m == [(16, "MAGE"), (31, "WARRIOR")], (pt.size, m))
    check("party: snapshot keeps no names", all(set(x.keys()) <= {"level", "class"} for x in pt.members.values()))
    lua.execute("WOW.group = { raid = true, units = { raid1 = { level = 14, class = 'PRIEST', me = true }, raid2 = { level = 15, class = 'ROGUE' } } }")
    pt = ns.State.Party()
    check("party: raid -> flag set, you left out", pt.raid and pt.size == 2 and len(pt.members) == 1, (pt.raid, pt.size, len(pt.members)))
    def padv2(ctx):
        return {a.key: a.text for a in ns.Party.Advice(lua.eval(ctx)).values()}
    a = padv2("{ level = 20, size = 2, members = { { level = 21, class = 'MAGE' } } }")
    check("party: grouped -> kills shared, items per player", "kill objectives count for everyone" in a.get("loot", "") and "gap" not in a, a)
    a = padv2("{ level = 20, size = 2, members = { { level = 32, class = 'MAGE' } } }")
    check("party: member 12 above -> XP warning with the dungeon rule", "12 levels above you" in a.get("gap", "") and "level 20 or higher" in a["gap"], a)
    a = padv2("{ level = 40, size = 3, members = { { level = 39 }, { level = 28 } } }")
    check("party: you far above a member -> warning names you as the high one", "You are 12 levels above" in a.get("gap", "") and "level 28 or higher" in a["gap"], a)
    a = padv2("{ level = 20, size = 2, members = { { level = 30 } } }")
    check("party: exactly 10 apart -> no warning", "gap" not in a, a)
    lua.execute("WOW.group = { units = { party1 = { level = WOW.level + 15, class = 'MAGE' } } }")
    first = ns.Party.Nudge()
    again = ns.Party.Nudge()
    check("party: nudge says loot and gap once per session", len(first) == 2 and len(again) == 0, (len(first), len(again)))
    lua.execute("""WOW.partyLines = 0 WOW.realSay2 = RidersOfBrohan.Say RidersOfBrohan.Say = function() WOW.partyLines = WOW.partyLines + 1 end
        RidersOfBrohan.db.enabled = false WOW.timers = {} RidersOfBrohan:Fire('GROUP_ROSTER_UPDATE') WOW.RunTimers()
        RidersOfBrohan.db.enabled = true RidersOfBrohan.Say = WOW.realSay2""")
    check("party: no lines while the addon is switched off", lua.eval("WOW.partyLines") == 0)
    lua.execute("WOW.group = nil")


    # --- class trainer budget (Modules/Trainer.lua; pure parts are also coach.py's) ---
    TR = ns.Trainer
    check("trainer: money text", [TR.FormatMoney(x) for x in (12345, 4567, 5, 0, 10000)] == ["1g 23s", "45s 67c", "5c", "0c", "1g"],
          [TR.FormatMoney(x) for x in (12345, 4567, 5, 0, 10000)])
    SVC = """{ { name = 'Holy', kind = 'header', level = 0 },
        { name = 'Lesser Heal', sub = 'Rank 2', kind = 'used', cost = 100, level = 4 },
        { name = 'Renew', sub = 'Rank 1', kind = 'available', cost = 1200, level = 14, skill = 'Holy' },
        { name = 'Mind Blast', sub = 'Rank 2', kind = 'available', cost = 800, level = 14, skill = 'Shadow' },
        { name = 'Heal', sub = 'Rank 1', kind = 'unavailable', cost = 1500, level = 16, skill = 'Holy' },
        { name = 'Fade', sub = 'Rank 2', kind = 'unavailable', cost = 500, level = 16, skill = 'Shadow' } }"""
    lv = TR.Parse(lua.eval(SVC))
    rows = [(e.level, e.cost, e.count) for e in lv.values()]
    check("trainer: parse groups by level, skips known spells and headers", rows == [(14, 2000, 2), (16, 2000, 2)], rows)
    check("trainer: parse keeps names with rank", list(lv[1].names.values()) == ["Renew (Rank 1)", "Mind Blast (Rank 2)"], list(lv[1].names.values()))
    lua.execute("WOW.trainer = { services = " + SVC + " }")
    rd = TR.Parse(TR.ReadServices()[0])
    rows = [(e.level, e.cost, e.count) for e in rd.values()]
    check("trainer: the window's list read in Forever's order (known spells left out, names with rank)",
          rows == [(14, 2000, 2), (16, 2000, 2)] and rd[1].names[1] == "Renew (Rank 1)", rows)
    lua.execute("WOW.trainer = nil")
    lua.execute("WOW.trCache = { levels = RidersOfBrohan.Trainer.Parse(" + SVC + ") }")
    cache = lua.eval("WOW.trCache")
    b = TR.Budget(cache, 14)
    check("trainer: budget now = everything up to your level", (b.now.cost, b.now.count, bool(b.now.estimate)) == (2000, 2, False))
    nx = [(n.level, n.cost, bool(n.estimate)) for n in b.next.values()]
    check("trainer: next levels from the cache, then the estimate past its last level", nx == [(16, 2000, False), (18, TR.ESTIMATE[18], True)], nx)
    b = TR.Budget(cache, 16)
    nx = [(n.level, n.cost, bool(n.estimate)) for n in b.next.values()]
    check("trainer: past the cache -> estimate, flagged", (b.now.cost, b.now.count) == (4000, 4)
          and nx == [(18, TR.ESTIMATE[18], True), (20, TR.ESTIMATE[20], True)], (b.now.cost, nx))
    b = TR.Budget(None, 14)
    nx = [(n.level, bool(n.estimate)) for n in b.next.values()]
    check("trainer: no visit -> estimate for now and the next two even levels", b.now.estimate and b.now.cost == TR.ESTIMATE[14]
          and nx == [(16, True), (18, True)] and not b.cached, nx)
    check("trainer: estimate table covers every even level 2-60", all(TR.ESTIMATE[x] for x in range(2, 61, 2)))
    lu = TR.LevelUpLine(cache, 16, 12345)
    check("trainer: level-up line from the cache, gold covers it", lu is not None and "(4 spells)" in lu and "about 40s." in lu and "covers it" in lu, lu)
    lu = TR.LevelUpLine(cache, 16, 1000)
    check("trainer: level-up line says the shortfall", lu is not None and "30s short" in lu and "auction house" in lu, lu)
    check("trainer: odd level with the cache seeing ahead -> quiet", TR.LevelUpLine(cache, 15, 12345) is None)
    lu = TR.LevelUpLine(None, 16, 12345)
    check("trainer: no visit, even level -> rough guess line", lu is not None and "rough Classic guess" in lu, lu)
    check("trainer: no visit, odd level -> quiet", TR.LevelUpLine(None, 17, 12345) is None)
    b = TR.Budget(cache, 14)
    ah = TR.AHLine(b, 3000, 14)
    check("trainer: AH note when money is tight", ah is not None and "Keep about 20s" in ah and "up to 10s" in ah, ah)
    ah = TR.AHLine(b, 1000, 14)
    check("trainer: AH note when money is short", ah is not None and "buy only what you need" in ah, ah)
    check("trainer: no AH note with plenty of gold", TR.AHLine(b, 5000, 14) is None)
    check("trainer: riding goal 40 first, paladins skip to 60, nothing once learned",
          TR.Riding(None, "PRIEST").lvl == 40 and TR.Riding(0, "PALADIN").lvl == 60 and TR.Riding(75, "PRIEST").lvl == 60 and TR.Riding(150, "MAGE") is None)
    adv = {a.key: a.text for a in TR.Advice(lua.table_from({"budget": TR.Budget(cache, 14), "money": 3000, "level": 14,
                                                              "riding": TR.Riding(0, "PRIEST")})).values()}
    check("trainer: advice has now, next, gold and riding", "2 spells, about 20s" in adv.get("now", "") and "next:16" in adv
          and "Enough for now; 60s more" in adv.get("gold", "") and "save 100g on top" in adv.get("riding", "") and "Riding at 40: 100g" in adv.get("riding", "") and "90g at Honored" in adv["riding"], adv)
    IS = TR.IsClassTrainer
    tabs = lua.eval("{ 'Holy', 'Shadow' }")
    check("trainer: class trainer test is locale-proof", not IS(True, None, "PRIEST", tabs, tabs)
          and IS(False, lua.eval("{ tr = 'Priest' }"), "PRIEST") and not IS(False, lua.eval("{ tr = 'Riding' }"), "PRIEST")
          and not IS(False, lua.eval("{ tr = 'Hunter, Rogue' }"), "HUNTER")
          and IS(False, None, "PRIEST", lua.eval("{ 'Holy' }"), tabs) and not IS(False, None, "PRIEST", lua.eval("{ 'Alchemy' }"), tabs))
    hits = lua.eval("""{ { id = 1, npc = { n = 'Weapon Master', tr = 'Warrior, Rogue', c = { 1, 1, 1 } }, dist = 1 },
        { id = 2, npc = { n = 'Far', tr = 'Warrior', c = { 1, 50, 50 } }, dist = math.huge },
        { id = 3, npc = { n = 'Near', tr = 'Warrior', c = { 1, 60, 60 } }, dist = math.huge } }""")
    best, d = TR.PickTrainer(hits, "WARRIOR", lua.eval("function(n) return n.n == 'Near' and 100 or 900 end"))
    check("trainer: nearest trainer of your class only", best.npc.n == "Near" and d == 100, (best and best.npc.n, d))
    # cycle 7 review fixes
    best, d = TR.PickTrainer(lua.eval("""{ { id = 1, npc = { n = 'Map pct close', tr = 'Warrior', c = { 1, 50, 50 } }, dist = 1 },
        { id = 2, npc = { n = 'My continent', tr = 'Warrior', c = { 2, 50, 50 } }, dist = math.huge } }"""), "WARRIOR",
        lua.eval("function() return nil end"), lua.eval("function(n) return n.n == 'My continent' end"))
    check("trainer: no yards known -> no map-percent 'distance', your continent first", d is None and best.npc.n == "My continent", (best and best.npc.n, d))
    empty = lua.eval("{ seenAt = 1, seenLevel = 20, hidesUnavailable = false, levels = {} }")
    b = TR.Budget(empty, 20)
    adv = {a.key: a.text for a in TR.Advice(lua.table_from({"budget": b, "money": 100, "level": 20})).values()}
    check("trainer: visited with everything bought -> nothing new, not the Classic estimate", b.cached and b.now.cost == 0 and not b.now.estimate
          and TR.Visited(empty) and adv.get("now") == "Nothing new to train right now." and TR.LevelUpLine(empty, 20, 100) is None, adv)
    hid = lua.eval("{ seenAt = 1, seenLevel = 14, hidesUnavailable = true, levels = { { level = 14, cost = 1200, count = 1 } } }")
    b = TR.Budget(hid, 18)
    est = TR.ESTIMATE[16] + TR.ESTIMATE[18]
    check("trainer: hidden filter, levels reached since the visit -> estimated into now, flagged", b.now.estimate and b.now.cost == 1200 + est
          and b.now.estCost == est and b.now["from"] == 16 and b.now.to == 18 and b.now.count == 1
          and [n.level for n in b.next.values()] == [20, 22], (b.now.cost, b.now.estCost))
    adv = {a.key: a.text for a in TR.Advice(lua.table_from({"budget": b, "money": 100, "level": 18})).values()}
    check("trainer: advice splits the list's spells from the guess for levels 16-18", "plus about" in adv.get("now", "") and "levels 16-18" in adv["now"]
          and "showed nothing past level 14" in adv["now"] and "Nothing new" not in adv["now"], adv)
    lu = TR.LevelUpLine(hid, 18, 10 ** 7)
    check("trainer: level-up past a hidden list counts the estimate once", lu is not None and TR.FormatMoney(1200 + est) in lu, lu)
    b = TR.Budget(lua.eval("{ seenAt = 1, seenLevel = 14, hidesUnavailable = true, levels = {} }"), 16)
    adv = {a.key: a.text for a in TR.Advice(lua.table_from({"budget": b, "money": 100, "level": 16})).values()}
    check("trainer: hidden filter, all bought, one level on -> 'Level 16 spells' guess", adv.get("now", "").startswith("Level 16 spells: about"), adv)
    b = TR.Budget(None, 14)
    need, at, guess, both = TR.Due(b, 14)
    check("trainer: before the first visit, money due counts this level's guess and the next", need == TR.ESTIMATE[14] + TR.ESTIMATE[16]
          and at == 16 and guess and both, (need, at, guess, both))
    ah = TR.AHLine(b, need + 1, 14)
    check("trainer: AH note says now and at the next level", ah is not None and "now and at level 16" in ah, ah)
    r = TR.Riding(None, "PRIEST")
    check("trainer: unreadable Riding skill -> goal marked unknown, not rank 0", r.unknown is True and r.lvl == 40 and TR.Riding(0, "PRIEST").unknown is None
          and TR.Riding(None, "PALADIN").lvl == 60, r and r.lvl)
    adv = {a.key: a.text for a in TR.Advice(lua.table_from({"budget": TR.Budget(cache, 14), "money": 3000, "level": 14, "riding": r})).values()}
    check("trainer: unknown riding says so", "couldn't read your Riding skill" in adv.get("riding", ""), adv)
    lua.execute("WOW._skills = WOW.skills WOW.skills = { { 'Riding', 75, 150 } }")
    rank_list = TR.RidingRank()
    lua.execute("WOW.skills = {}")
    rank_none = TR.RidingRank()
    lua.execute("WOW.skills = WOW._skills")
    check("trainer: Riding read by skill line ID from the skill list; unreadable -> nil", rank_list == 75 and rank_none is None, (rank_list, rank_none))
    # the window: an unknown NPC counts only when a service is one of your spellbook tabs; profession trainers never
    lua.execute("WOW.trKept, WOW.printed, WOW.trLevel, WOW.level = WOW.printed, {}, WOW.level, 14")
    lua.execute("RidersOfBrohan.char.training = nil WOW.trainer = { services = " + SVC + " }")
    lua.execute("RidersOfBrohan:Fire('TRAINER_SHOW') WOW.RunTimers() RidersOfBrohan:Fire('TRAINER_CLOSED')")
    check("trainer: unknown NPC without a matching spellbook tab -> not cached", ns.char.training is None)
    lua.execute("""WOW.realLines, WOW.realLine = C_SpellBook.GetNumSpellBookSkillLines, C_SpellBook.GetSpellBookSkillLineInfo
        C_SpellBook.GetNumSpellBookSkillLines = function() return 3 end
        C_SpellBook.GetSpellBookSkillLineInfo = function(i) return { name = ({ 'General', 'Holy', 'Shadow' })[i], itemIndexOffset = 0, numSpellBookItems = 0 } end
        WOW.trainer.tradeskill = true RidersOfBrohan:Fire('TRAINER_SHOW') WOW.RunTimers() RidersOfBrohan:Fire('TRAINER_CLOSED')""")
    check("trainer: profession trainer -> not cached", ns.char.training is None)
    lua.execute("WOW.trainer.tradeskill = false WOW.trainer.type = 7 RidersOfBrohan:Fire('TRAINER_SHOW') WOW.RunTimers() RidersOfBrohan:Fire('TRAINER_CLOSED')")
    t = ns.char.training
    check("trainer: class trainer list cached (never bought)", t is not None and [(e.level, e.cost) for e in t.levels.values()] == [(14, 2000), (16, 2000)]
          and t.seenLevel == 14 and t.trainerType == 7 and not t.hidesUnavailable and t.trainer.mapID == 1436, t and list(t.keys()))
    check("trainer: the visit is logged for the AI", any(e.kind == "training" and "2 trainable for 20s" in e.text for e in ns.char.log.values()))
    lua.execute("C_SpellBook.GetNumSpellBookSkillLines, C_SpellBook.GetSpellBookSkillLineInfo = WOW.realLines, WOW.realLine")
    pr = ns.State.Profile().training
    check("trainer: profile carries the budget and the cache", pr.nowCost == 2000 and pr.nowCount == 2 and pr.money == 12345 and pr.shortNow == 0
          and pr.next[1].level == 16 and pr.riding.level == 40 and len(list(pr.levels.values())) == 2, pr and dict(pr))
    # level-up reminder and the auction house note go through ns.Say, only while the guide is active
    lua.execute("""WOW.trSaid = {} WOW.realSay3 = RidersOfBrohan.Say RidersOfBrohan.Say = function(m) table.insert(WOW.trSaid, m) end
        WOW.timers = {} RidersOfBrohan:Fire('PLAYER_LEVEL_UP', 16) WOW.RunTimers()""")
    said = list(lua.eval("WOW.trSaid").values())
    check("trainer: level-up says the cost and that your gold covers it", any("New spells at your trainer (4 spells): about 40s" in m and "covers it" in m for m in said), said)
    lua.execute("WOW.trSaid = {} RidersOfBrohan.db.enabled = false WOW.timers = {} RidersOfBrohan:Fire('PLAYER_LEVEL_UP', 16) WOW.RunTimers() RidersOfBrohan.db.enabled = true")
    check("trainer: no level-up line while the addon is off", not any("New spells" in m for m in lua.eval("WOW.trSaid").values()))
    lua.execute("""WOW.trSaid = {} WOW.money = 3000 WOW.timers = {} RidersOfBrohan:Fire('AUCTION_HOUSE_SHOW') WOW.RunTimers()
        RidersOfBrohan:Fire('PLAYER_MONEY') RidersOfBrohan:Fire('AUCTION_HOUSE_CLOSED')""")
    said = [m for m in lua.eval("WOW.trSaid").values() if "training" in m.lower()]
    check("trainer: one gentle AH note per visit", len(said) == 1 and "Keep about 20s for training now" in said[0], said)
    lua.execute("""WOW.trSaid = {} WOW.money = 5000 WOW.timers = {} RidersOfBrohan:Fire('AUCTION_HOUSE_SHOW') WOW.RunTimers()
        WOW.money = 1500 RidersOfBrohan:Fire('PLAYER_MONEY') RidersOfBrohan:Fire('PLAYER_MONEY') RidersOfBrohan:Fire('AUCTION_HOUSE_CLOSED')""")
    said = [m for m in lua.eval("WOW.trSaid").values() if "training" in m.lower()]
    check("trainer: quiet with plenty of gold, one note when a purchase drops you below", len(said) == 1 and "buy only what you need" in said[0], list(lua.eval("WOW.trSaid").values()))
    lua.execute("RidersOfBrohan.Say = WOW.realSay3 WOW.money = nil WOW.timers = {}")
    lua.execute("WOW.printed = {} SlashCmdList.RIDERSOFBROHAN('train')")
    out = lua.eval("table.concat(WOW.printed, '\\n')")
    check("trainer: /rob train shows now, next, gold, riding and the last trainer", "Trainable now: 2 spells, about 20s" in out and "Level 16" in out
          and "Gold: 1g 23s" in out and "Riding at 40" in out and "Your last class trainer: Westfall 50, 50" in out, out)
    lua.execute("""WOW.realNearest = RidersOfBrohan.Trainer.Nearest
        RidersOfBrohan.Trainer.Nearest = function() return { n = 'Far Away', c = { 1436, 40, 40 }, tr = 'Priest' }, nil end
        WOW.printed = {} SlashCmdList.RIDERSOFBROHAN('train') RidersOfBrohan.Trainer.Nearest = WOW.realNearest""")
    out = lua.eval("table.concat(WOW.printed, '\\n')")
    check("trainer: /rob train says 'A Priest trainer', not 'Nearest', with no distance", "A Priest trainer: " in out and "Nearest" not in out, out)
    lua.execute("WOW.trainer.hideUnavailable = true WOW.trainer.services = { { name = 'Renew', kind = 'available', cost = 1200, level = 14 } }")
    lua.execute("""C_SpellBook.GetNumSpellBookSkillLines = function() return 3 end
        C_SpellBook.GetSpellBookSkillLineInfo = function(i) return { name = ({ 'General', 'Holy', 'Shadow' })[i], itemIndexOffset = 0, numSpellBookItems = 0 } end
        WOW.trainer.services[1].skill = 'Holy' RidersOfBrohan:Fire('TRAINER_SHOW') WOW.RunTimers() RidersOfBrohan:Fire('TRAINER_CLOSED')
        C_SpellBook.GetNumSpellBookSkillLines, C_SpellBook.GetSpellBookSkillLineInfo = WOW.realLines, WOW.realLine""")
    b = TR.Budget(ns.char.training, 14)
    check("trainer: filter hides future spells -> flagged, next levels estimated", ns.char.training.hidesUnavailable and all(n.estimate for n in b.next.values()))
    lua.execute("WOW.printed = {} SlashCmdList.RIDERSOFBROHAN('train')")
    check("trainer: /rob train says how to see later levels", "Unavailable" in lua.eval("table.concat(WOW.printed, '\\n')"))
    lua.execute("WOW.trainer = nil RidersOfBrohan.char.training = nil WOW.printed, WOW.level = WOW.trKept, WOW.trLevel")

    # error capture: a failing handler is recorded, not thrown
    lua.execute("RidersOfBrohan:On('CG_TEST', function() error('boom') end) RidersOfBrohan:Fire('CG_TEST')")
    errs_saved = [e for e in ns.char.errors.values() if "boom" in e.msg]
    check("errors captured for Claude", len(errs_saved) == 1)
    lua.execute("for k, v in pairs(RidersOfBrohan.char.errors) do if v.msg:find('boom') then RidersOfBrohan.char.errors[k] = nil end end")
    # OnUpdate and timer callbacks are guarded too: an error is recorded once, never thrown every frame
    lua.execute("""WOW.tickF = RidersOfBrohan.OnTick('tick test', function(e) if e > 1 then error('tickboom') end WOW.ticked = e end)
        WOW.tickF._script_OnUpdate(WOW.tickF, 0.5) WOW.tickF._script_OnUpdate(WOW.tickF, 2)
        RidersOfBrohan.Guard('guard test', function(a) error('guardboom ' .. a) end)('x')""")
    errs_saved = {e.where: e.msg for e in ns.char.errors.values() if "boom" in e.msg}
    check("OnTick passes elapsed and records errors", lua.eval("WOW.ticked") == 0.5 and "tickboom" in errs_saved.get("tick test", ""), errs_saved)
    check("Guard records errors with arguments", "guardboom x" in errs_saved.get("guard test", ""), errs_saved)
    lua.execute("for k, v in pairs(RidersOfBrohan.char.errors) do if v.msg:find('boom') then RidersOfBrohan.char.errors[k] = nil end end")

    perf_tests(lua, ns)
    cover_edge_tests(lua, ns)

    out = "\n".join(lua.eval("table.concat(WOW.printed, '\\n')").split("\n"))
    check("printed coaching", "Herb" in out or "herb" in out)
    # no Lua errors were swallowed by the event bus
    errs = [e.where + ": " + e.msg for e in ns.char.errors.values()]
    check("no captured errors", not errs, "; ".join(errs))

    questie_contract()

    print()
    print(f"{len(failures)} failure(s)" if failures else "All tests passed.")
    sys.exit(1 if failures else 0)


def cover_edge_tests(lua, ns):
    """Edge cases for small helpers nothing else exercised: nil inputs, empty data, old SavedVariables."""
    lua.execute("WOW._ckept = WOW.printed WOW.printed = {}")
    M = ns.Map
    check("cover: FormatDistance nil -> ?, yards, kilo-yards, fractional yards truncated",
          M.FormatDistance(None) == "?" and M.FormatDistance(999) == "999 yd" and M.FormatDistance(1500) == "1.5k yd"
          and M.FormatDistance(12.7) == "12 yd" and M.FormatDistance(0) == "0 yd",
          (M.FormatDistance(None), M.FormatDistance(999), M.FormatDistance(1500), M.FormatDistance(12.7)))
    TR = ns.Trainer
    check("cover: FormatMoney nil/negative/junk -> 0c, gold hides copper",
          TR.FormatMoney(None) == "0c" and TR.FormatMoney(-5) == "0c" and TR.FormatMoney("x") == "0c"
          and TR.FormatMoney(10203) == "1g 2s" and TR.FormatMoney(203) == "2s 3c")
    lua.execute("C_CurrencyInfo = { GetCoinText = function() error('no coin') end }")
    coin_err = TR.Coin(250)
    lua.execute("C_CurrencyInfo = { GetCoinText = function() return '' end }")
    coin_empty = TR.Coin(250)
    lua.execute("C_CurrencyInfo = { GetCoinText = function(c, sep) return 'C' .. c .. sep end }")
    coin_client, coin_nil = TR.Coin(250), TR.Coin(None)
    lua.execute("C_CurrencyInfo = nil")
    check("cover: Coin falls back to ours when the client errors or says nothing, clamps nil to 0",
          coin_err == "2s 50c" and coin_empty == "2s 50c" and coin_client == "C250 " and coin_nil == "C0 " and TR.Coin(250) == "2s 50c",
          (coin_err, coin_empty, coin_client, coin_nil))
    P = ns.Party
    def wg(ctx):
        return P.WidestGap(lua.eval(ctx))
    check("cover: WidestGap no members / levelless members -> nil", wg("{ level = 20 }")[0] is None and wg("{ level = 20, members = { {}, { level = 20 } } }")[0] is None)
    gap, who = wg("{ level = 30, members = { { name = 'a', level = 33 }, { name = 'b', level = 24 } } }")
    check("cover: WidestGap picks the widest either way, signed", gap == -6 and who.name == "b", gap)
    check("cover: WidestGap with no level treats you as level 1", wg("{ members = { { level = 9 } } }")[0] == 8)
    L = ns.Logistics
    def hw(t):
        return L.HearthWhyText(lua.eval(t) if t else None)
    check("cover: HearthWhyText nil / unknown code -> nil", hw(None) is None and hw("{}") is None and hw("{ hearthWhy = 'zzz' }") is None)
    check("cover: HearthWhyText every reason has words", all(hw(f"{{ hearthWhy = '{w}' }}") for w in ("nohearth", "noinn", "nopos", "unknown", "elsewhere")))
    check("cover: HearthWhyText cooldown with and without the hearth option",
          hw("{ hearthWhy = 'cooldown' }") == "your Hearthstone is on cooldown"
          and "ready in 5 min" in hw("{ hearthWhy = 'cooldown', options = { { how = 'walk' }, { how = 'hearth', cooldown = 300 } } }"))
    check("cover: Duration nil/negative -> under a minute, hours padded",
          L.Duration(None) == "under a minute" and L.Duration(-9) == "under a minute" and L.Duration(3900) == "1 h 05 min")
    hid = lua.eval("RidersOfBrohan.Logistics.TRAVEL.hearthItem")
    lua.execute("WOW._cbag, WOW._ccd = WOW.bagCount, WOW.hearthCD WOW.bagCount = {}")
    no_stone = L.HearthCooldown()
    lua.execute(f"WOW.bagCount = {{ [{hid}] = 1 }} WOW.hearthCD = {{ 0, 0 }}")
    ready = L.HearthCooldown()
    lua.execute("WOW._cgcd = C_Container.GetItemCooldown C_Container.GetItemCooldown = function() error('cd') end")
    errored = L.HearthCooldown()
    lua.execute("C_Container.GetItemCooldown = function() return GetTime() - 1, 2.5 end")
    gcd = L.HearthCooldown()
    lua.execute("C_Container.GetItemCooldown = function() return GetTime() - 10, 1810 end")
    left = L.HearthCooldown()
    lua.execute("C_Container.GetItemCooldown = WOW._cgcd WOW.bagCount, WOW.hearthCD = WOW._cbag, WOW._ccd")
    check("cover: HearthCooldown no stone -> nil, ready / API error / global cooldown -> 0, real cooldown -> seconds",
          no_stone is None and ready == 0 and errored == 0 and gcd == 0 and abs(left - 1800) < 1e-6, (no_stone, ready, errored, gcd, left))
    W = ns.WrongSpots
    lua.execute("WOW._cws = RidersOfBrohan.db.wrongSpots RidersOfBrohan.db.wrongSpots = 'old'")
    check("cover: wrong spots: a non-table list from an older version is reset", W.Excluded(5, "giver", 1436, 50, 50) is False
          and len(W.List()) == 0 and lua.eval("type(RidersOfBrohan.db.wrongSpots)") == "table")
    check("cover: wrong spots: Excluded with no quest id -> false", W.Excluded(None, "giver", 1436, 50, 50) is False)
    lua.execute("WOW.printed = {}")
    check("cover: wrong spots: undo with nothing to undo says so", W.Undo() is None and "No wrong spots to undo" in lua.eval("table.concat(WOW.printed, ' ')"))
    lua.execute("WOW.printed = {} RidersOfBrohan.WrongSpots.Clear()")
    check("cover: wrong spots: clearing none reports 0", "Cleared 0" in lua.eval("table.concat(WOW.printed, ' ')"))
    lua.execute("""WOW._cplan, WOW._cidx = RidersOfBrohan.Plan.updated, RidersOfBrohan.char.noteIndex
        RidersOfBrohan.Plan.updated = 'stampX' RidersOfBrohan.char.noteIndex = 4
        RidersOfBrohan.WrongSpots.Add(RidersOfBrohan.WrongSpots.List(), { questID = 5, kind = 'giver', mapID = 1436, x = 50, y = 50, key = 'plan:stampX:3' })""")
    r = W.Undo()
    check("cover: wrong spots: undoing a plan step you just passed steps back to it", r is not None and lua.eval("RidersOfBrohan.char.noteIndex") == 3)
    lua.execute("""RidersOfBrohan.char.noteIndex = 6
        RidersOfBrohan.WrongSpots.Add(RidersOfBrohan.WrongSpots.List(), { questID = 5, kind = 'giver', mapID = 1436, x = 50, y = 50, key = 'plan:stampX:3' })""")
    W.Undo()
    check("cover: wrong spots: undo leaves the plan alone once you've moved on", lua.eval("RidersOfBrohan.char.noteIndex") == 6)
    lua.execute("""RidersOfBrohan.Plan.updated, RidersOfBrohan.char.noteIndex = WOW._cplan, WOW._cidx
        RidersOfBrohan.db.wrongSpots = WOW._cws WOW.printed = WOW._ckept""")


if __name__ == "__main__":
    main()
