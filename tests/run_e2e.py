"""End-to-end: one player's session from first login, every feature together (run by tests/run_all.py).

    uv run --directory mcp python ../tests/run_e2e.py [--transcript]

Loads RidersOfBrohan (TOC order) against tests/wow_stub.lua plus a small harness (time-aware timers,
tickers and OnUpdate frames, a real quest log, a class and race, two continents) and plays a fresh
level 1 Human Warrior in Northshire and a level 1 Orc Warrior in the Valley of Trials: real starting
quests from RidersOfBrohan_Data, level-ups with the class trainer, a vendor, a flight map, a zone
change, a party, combat with a rank swap waiting, /rob off, every /rob command in /rob help and a
/reload (SavedVariables written in the game's format, read back by a fresh load and by the MCP's
game.py). Asserts: no captured errors, no repeated unsolicited line, nothing said while /rob off,
the arrow's target always a real zone with 0-1 coordinates (or no position at all), SavedVariables
round-trip, a sane number of lines, and the first minutes stay short.
--transcript prints what the player saw.
"""
import os
import re
import sys
import tempfile
from pathlib import Path
from unittest import mock

from lupa import lua51

ROOT = Path(__file__).resolve().parent.parent
ADDON = ROOT / "RidersOfBrohan"
DATA = ROOT / "RidersOfBrohan_Data"
sys.path.insert(0, str(ROOT / "mcp"))
os.environ.setdefault("CG_DB_DIR", str(DATA))

failures = []
TRANSCRIPT = "--transcript" in sys.argv


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + (f"  ({detail})" if detail and not cond else ""))
    if not cond:
        failures.append(name)


def toc_files(folder, toc):
    for line in (folder / toc).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and line.endswith(".lua") and (folder / line.replace("\\", "/")).exists():
            yield line.replace("\\", "/")  # per-player files (Plan/Companion) may be absent


# Extra fakes on top of wow_stub.lua. Only client names (tests/data/forever_api.txt).
HARNESS = r"""
-- time-aware timers: C_Timer.After(d) runs d seconds later, tickers repeat; WOW.Advance moves the clock
WOW.timers, WOW.tickers, WOW.frames = {}, {}, {}
C_Timer.After = function(d, fn) table.insert(WOW.timers, { at = WOW.time + (d or 0), fn = fn }) end
C_Timer.NewTicker = function(d, fn)
	local t = { every = d, at = WOW.time + d, fn = fn }
	t.Cancel = function() t.cancelled = true end
	table.insert(WOW.tickers, t)
	return t
end
function WOW.RunTimers()
	local due, keep = {}, {}
	for _, t in ipairs(WOW.timers) do if t.at <= WOW.time then due[#due + 1] = t else keep[#keep + 1] = t end end
	WOW.timers = keep
	table.sort(due, function(a, b) return a.at < b.at end)
	for _, t in ipairs(due) do t.fn() end
	return #due
end
local stubFrame = CreateFrame
function CreateFrame(...)
	local f = stubFrame(...)
	table.insert(WOW.frames, f)
	return f
end
function WOW.Advance(seconds, step)
	step = step or 0.5
	local n = math.max(1, math.floor(seconds / step + 0.5))
	for _ = 1, n do
		WOW.time = WOW.time + step
		for _ = 1, 20 do if WOW.RunTimers() == 0 then break end end
		for _, t in ipairs(WOW.tickers) do
			if not t.cancelled and t.at <= WOW.time then t.at = WOW.time + t.every t.fn() end
		end
		for _, f in ipairs(WOW.frames) do
			local s = rawget(f, "_script_OnUpdate")
			if s and rawget(f, "_shown") ~= false then s(f, step) end
		end
	end
end

-- the player: class, race (local name, token), XP, rested, money
function UnitClass(unit)
	local g = unit and WOW.group and WOW.group.units[unit]
	if g then return g.class, g.class end
	return WOW.className, WOW.class
end
function UnitRace() return WOW.raceName or WOW.race, WOW.race end
function UnitXP() return WOW.xp or 0 end
function UnitXPMax() return WOW.xpMax or 400 end
function GetXPExhaustion() return WOW.rested end
function UnitAffectingCombat() return WOW.combat end

-- two continents: Eastern Kingdoms (Elwynn, Westfall, Redridge) and Kalimdor (Durotar, The Barrens)
local maps = {
	[1429] = { mapID = 1429, name = "Elwynn Forest", mapType = 3, parentMapID = 1415, origin = { 0, 0 }, cont = 0 },
	[1436] = { mapID = 1436, name = "Westfall", mapType = 3, parentMapID = 1415, origin = { -1000, 1000 }, cont = 0 },
	[1433] = { mapID = 1433, name = "Redridge Mountains", mapType = 3, parentMapID = 1415, origin = { 0, -1000 }, cont = 0 },
	[1415] = { mapID = 1415, name = "Eastern Kingdoms", mapType = 2, parentMapID = 946 },
	[1411] = { mapID = 1411, name = "Durotar", mapType = 3, parentMapID = 1414, origin = { 0, 0 }, cont = 1 },
	[1413] = { mapID = 1413, name = "The Barrens", mapType = 3, parentMapID = 1414, origin = { 0, 1000 }, cont = 1 },
	[1414] = { mapID = 1414, name = "Kalimdor", mapType = 2, parentMapID = 946 },
}
WOW.maps = maps
C_Map.GetMapInfo = function(id) return maps[id] end
C_Map.GetWorldPosFromMapPos = function(id, v)
	local m = maps[id]
	if not (m and m.origin) then return nil end
	return m.cont, CreateVector2D(m.origin[1] - v.y * 1000, m.origin[2] - v.x * 1000)
end

-- quest log: WOW.quests rows + WOW.objectives[questID] (numFulfilled/numRequired/type), turned-in set
WOW.objectives, WOW.flagged = {}, {}
C_QuestLog.GetQuestObjectives = function(id) return WOW.objectives[id] or {} end
C_QuestLog.IsQuestFlaggedCompleted = function(id) return WOW.flagged[id] or false end
C_QuestLog.GetAllCompletedQuestIDs = function()
	local out = {}
	for id in pairs(WOW.flagged) do out[#out + 1] = id end
	return out
end
function GetNumQuestChoices() return 0 end
function GetQuestReward() WOW.rewardTaken = WOW.questDialog.id end
-- an NPC's quest list: WOW.gossip = { active = { { questID, isComplete } }, available = { { questID } } }
C_GossipInfo = {
	GetActiveQuests = function() return WOW.gossip and WOW.gossip.active or {} end,
	GetAvailableQuests = function() return WOW.gossip and WOW.gossip.available or {} end,
	SelectActiveQuest = function(id) WOW.gossipPicked = id end,
	SelectAvailableQuest = function(id) WOW.gossipPicked = id end,
}
function BreakUpLargeNumbers(n) return tostring(n) end
function GetRepairAllCost() return 0, false end
function GetInventoryItemLink() return nil end -- a fresh character: nothing worth listing
C_Container.GetContainerNumFreeSlots = function() return WOW.freeSlots or 5 end

-- flight map: WOW.taxi = { mapID = , nodes = { { x, y, known } } }
function GetTaxiMapID() return WOW.taxi and WOW.taxi.mapID end
C_TaxiMap = { GetAllTaxiNodes = function()
	local out = {}
	for _, n in ipairs(WOW.taxi and WOW.taxi.nodes or {}) do
		out[#out + 1] = { position = CreateVector2D(n[1], n[2]), state = n[3] and 1 or 2, name = n[4] }
	end
	return out
end }

-- chat capture: { t, msg, cmd = the /rob command being handled, or nil when the addon spoke on its own }
WOW.chat = {}
DEFAULT_CHAT_FRAME = { AddMessage = function(_, m)
	table.insert(WOW.printed, m)
	table.insert(WOW.chat, { t = WOW.time, msg = m, cmd = WOW.inCmd, off = WOW.isOff, where = "chat" })
end }

-- SavedVariables in the game's own format (the client writes ["key"] = value, one per line, tabs)
local function esc(s) return '"' .. s:gsub('\\', '\\\\'):gsub('"', '\\"'):gsub('\n', '\\n'):gsub('\r', '\\r') .. '"' end
function WOW.Serialize(name, v)
	local out, problems, seen = {}, {}, {}
	local function key(k)
		if type(k) == "number" then return "[" .. string.format("%.14g", k) .. "]" end
		return "[" .. esc(tostring(k)) .. "]"
	end
	local function val(x, path, depth)
		local t = type(x)
		if t == "string" then return esc(x)
		elseif t == "number" then
			if x ~= x or x == math.huge or x == -math.huge then problems[#problems + 1] = path .. " is " .. tostring(x) return "0" end
			if x == math.floor(x) and math.abs(x) < 1e15 then return string.format("%d", x) end
			return string.format("%.14g", x)
		elseif t == "boolean" then return tostring(x)
		elseif t == "table" then
			if seen[x] then problems[#problems + 1] = path .. " is a cycle" return "nil" end
			seen[x] = true
			local keys = {}
			for k in pairs(x) do keys[#keys + 1] = k end
			table.sort(keys, function(a, b)
				if type(a) == type(b) and (type(a) == "number" or type(a) == "string") then return a < b end
				return type(a) == "number"
			end)
			local ind = string.rep("\t", depth + 1)
			local parts = { "{\n" }
			for _, k in ipairs(keys) do
				local kt = type(k)
				if kt ~= "string" and kt ~= "number" then problems[#problems + 1] = path .. " has a " .. kt .. " key"
				else
					local s = val(x[k], path .. "." .. tostring(k), depth + 1)
					if s then parts[#parts + 1] = ind .. key(k) .. " = " .. s .. ",\n" end
				end
			end
			seen[x] = nil
			parts[#parts + 1] = string.rep("\t", depth) .. "}"
			return table.concat(parts)
		end
		problems[#problems + 1] = path .. " holds a " .. t .. " (the game drops it)"
		return nil
	end
	out[1] = name .. " = " .. (val(v, name, 0) or "nil") .. "\n"
	return table.concat(out), problems
end
"""


class Session:
    """One fresh load of the addon (a login or a /reload): own Lua state, the same saved variables."""

    def __init__(self, who, saved=None, data=True):
        self.lua = lua = lua51.LuaRuntime(unpack_returned_tuples=True)
        lua.execute("math.atan2 = math.atan2 or math.atan")
        lua.execute((ROOT / "tests" / "wow_stub.lua").read_text(encoding="utf-8"))
        lua.execute(HARNESS)
        for k, v in who.items():
            lua.globals().WOW[k] = v
        if saved:  # the game runs the SavedVariables files before ADDON_LOADED
            for src in saved.values():
                lua.execute(src)
        if data:  # LoadAddOn("RidersOfBrohan_Data") runs its TOC like the client does
            files = [(f, (DATA / f).read_text(encoding="utf-8")) for f in toc_files(DATA, "RidersOfBrohan_Data.toc")]
            run = lua.eval("function(src, name, ns) local fn = assert(loadstring(src, '@' .. name)) fn('RidersOfBrohan_Data', ns) end")

            def load_data(name):
                if name != "RidersOfBrohan_Data" or lua.eval("ROBDB ~= nil"):
                    return lua.eval("ROBDB ~= nil"), None
                dns = lua.table()
                for f, src in files:
                    run(src, f, dns)
                return True, None
            lua.globals().C_AddOns.LoadAddOn = load_data
        self.ns = ns = lua.eval("{}")
        load = lua.eval("function(src, name, ns) local fn, err = loadstring(src, '@' .. name) if not fn then error(err) end return fn('RidersOfBrohan', ns) end")
        for rel in toc_files(ADDON, "RidersOfBrohan.toc"):
            load((ADDON / rel).read_text(encoding="utf-8"), rel, ns)
        # the engine, not whatever personal plan sits in Data/Plan.lua right now
        lua.execute("""local ns = RidersOfBrohan ns.Plan.waypoints, ns.Plan.tips, ns.Plan.message, ns.Plan.updated = {}, {}, nil, ''
            ns.SkipQuests = {} ns.Companion = {}""")
        lua.execute("""
            local ns = RidersOfBrohan
            WOW.targets = {}
            local set = ns.Arrow.SetTarget
            ns.Arrow.SetTarget = function(t)
                table.insert(WOW.targets, t and { mapID = t.mapID, x = t.x, y = t.y, title = t.title, kind = t.kind, time = WOW.time } or false)
                return set(t)
            end
            local take = ns.Panel.Take
            ns.Panel.Take = function(msg)
                local r = take(msg)
                if r then table.insert(WOW.chat, { t = WOW.time, msg = msg, cmd = WOW.inCmd, off = WOW.isOff, where = "panel" }) end
                return r
            end
            local slash = SlashCmdList.RIDERSOFBROHAN
            SlashCmdList.RIDERSOFBROHAN = function(msg) WOW.inCmd = msg slash(msg) WOW.inCmd = nil end
        """)
        self.fire_fn = lua.eval("function(ns, ev, ...) ns:Fire(ev, ...) end")

    # ---- driving the game
    def fire(self, ev, *args):
        self.fire_fn(self.ns, ev, *args)

    def advance(self, seconds, step=0.5):
        self.lua.globals().WOW.Advance(seconds, step)

    def run(self, code):
        self.lua.execute(code)

    def ev(self, expr):
        return self.lua.eval(expr)

    def slash(self, msg):
        self.lua.globals().SlashCmdList.RIDERSOFBROHAN(msg)

    def login(self):
        self.fire("ADDON_LOADED", "RidersOfBrohan")
        self.fire("PLAYER_LOGIN")
        self.fire("PLAYER_ENTERING_WORLD", True, False)

    # ---- reading what happened
    def chat(self):
        rows = self.ev("WOW.chat")
        return [{"t": r.t, "msg": r.msg, "cmd": r.cmd, "off": r.off, "where": r.where} for r in rows.values()]

    def errors(self):
        errs = self.ev("RidersOfBrohan.char and RidersOfBrohan.char.errors or {}")
        return {k: v.msg for k, v in errs.items()}

    def saved(self):
        """The two SavedVariables files as the client would write them (and any value it can't)."""
        out, problems = {}, []
        for name in ("RidersOfBrohanDB", "RidersOfBrohanCharDB"):
            src, probs = self.lua.globals().WOW.Serialize(name, self.lua.globals()[name])
            out[name] = src
            problems += list(probs.values())
        return out, problems


# ------------------------------------------------------------------ the two starts
# Quests from RidersOfBrohan_Data (ids, givers and objective counts as baked); positions are the givers'.
STARTS = {
    "Alliance": {
        "who": {"race": "Human", "raceName": "Human", "class": "WARRIOR", "className": "Warrior", "faction": "Alliance",
                 "zoneMap": 1429, "zoneText": "Elwynn Forest", "px": 0.482, "py": 0.429},
        "trainer": (911, 1429, 0.502, 0.423), "vendor": (152, 1429, 0.475, 0.416),
        # questID: (title, level, giver npc, giver spot, turn-in npc, turn-in spot, objectives)
        "chain": [
            (783, "A Threat Within", 1, 823, (0.482, 0.429), 197, (0.489, 0.416), []),
            (7, "Kobold Camp Cleanup", 2, 197, (0.489, 0.416), 197, (0.489, 0.416), [("monster", "Kobold Vermin slain", 10, None)]),
            (5261, "Eagan Peltskinner", 2, 823, (0.482, 0.429), 196, (0.489, 0.402), []),
            (33, "Wolves Across the Border", 2, 196, (0.489, 0.402), 196, (0.489, 0.402), [("item", "Tough Wolf Meat", 8, 750)]),
        ],
        "class_quest": 3100, "side": 18,
        "zone2": (1436, "Westfall", 0.56, 0.47), "flight": (523, 1436, 0.566, 0.526),
    },
    "Horde": {
        "who": {"race": "Orc", "raceName": "Orc", "class": "WARRIOR", "className": "Warrior", "faction": "Horde",
                 "zoneMap": 1411, "zoneText": "Durotar", "px": 0.433, "py": 0.685},
        "trainer": (3153, 1411, 0.429, 0.694), "vendor": (3158, 1411, 0.424, 0.674),
        "chain": [
            (4641, "Your Place in the World", 1, 10176, (0.433, 0.685), 3143, (0.421, 0.683), []),
            (788, "Cutting Teeth", 2, 3143, (0.421, 0.683), 3143, (0.421, 0.683), [("monster", "Mottled Boar slain", 10, None)]),
            (789, "Sting of the Scorpid", 3, 3143, (0.421, 0.683), 3143, (0.421, 0.683), [("item", "Scorpid Worker Tail", 10, 4862)]),
        ],
        "class_quest": 2383, "side": 792,
        "zone2": (1413, "The Barrens", 0.52, 0.30), "flight": (3615, 1413, 0.515, 0.303),
    },
}

# grey items in the bags for the vendor (ids not in the data: plain junk)
JUNK = {90001: ("Chipped Claw", 0, 7), 90002: ("Broken Arrow", 0, 3)}
# every first word after /rob in /rob help must be swept below (checked)
SWEEP = ["", "help", "next", "skip", "wrong", "wrong list", "wrong undo", "wrong clear", "herb", "mine", "level",
         "way 50 50 Test spot", "way Westfall 40 40 There", "clear", "bars", "quests", "ranks", "map focus", "map nearby",
         "map all", "map herbs on", "map herbs off", "map focus", "extras off", "extras on", "log", "flights", "flights off",
         "flights on", "travel", "travel off", "travel on", "recipes", "recipes alchemy", "find innkeeper", "find",
         "panel chat on", "panel chat off", "panel", "panel", "tracker on", "tracker off", "pins off", "pins on", "auto",
         "auto off", "auto on", "autoquest", "autoaccept", "autosell", "autorepair", "clash", "busy off", "busy on",
         "cleanup", "route", "dungeons", "camp", "prof", "train", "class", "party", "completionist off", "completionist on",
         "ah", "voice", "voice test", "voice voices", "voice off", "story", "selftest", "perf", "perf on", "perf", "perf reset", "perf off", "arrow lock", "arrow unlock",
         "arrow scale 1.2", "arrow hide", "arrow show", "arrow reset", "chat off", "chat on", "banner off", "banner on",
         "pin off", "pin on", "off", "on", "questing", "status", "bars yes"]
RELOADING = ["questing off", "questing on", "plan", "ask what should I do with my Linen Cloth?", "sync"]


class Player:
    """Drives one character through sessions; every /reload starts a fresh Session with the saved variables."""

    def __init__(self, start):
        self.start = STARTS[start]
        self.name = start
        self.who = dict(self.start["who"], level=1, xp=0, xpMax=400, rested=None, money=0, time=1000)
        self.saved = None
        self.sessions = []
        self.s = None
        self.problems = []  # SavedVariables values the client couldn't write

    # ---- sessions
    def first_login(self):
        self.s = s = Session(self.who)
        self.sessions.append(s)
        s.run("WOW.items = {} WOW.bag = {} WOW.bagCount = {}")
        for iid, (name, q, price) in JUNK.items():
            s.run(f"WOW.items[{iid}] = {{ name = '{name}', quality = {q}, sellPrice = {price} }}")
        s.login()
        return s

    def reload(self):
        """/reload: the client writes both SavedVariables files, then loads the addon again from them."""
        self.saved, probs = self.s.saved()
        self.problems += probs
        before = dict(self.saved)
        s = self.new_session_with(self.saved)
        # what a fresh load reads back is what was written (before ADDON_LOADED adds its defaults)
        again = {n: s.lua.globals().WOW.Serialize(n, s.lua.globals()[n])[0] for n in before}
        s.login()
        return before == again

    def new_session_with(self, saved):
        """The world stays as it was (level, position, quest log, bags, spellbook); only the addon reloads."""
        who = dict(self.who)
        g = self.s.lua.globals().WOW
        for k in ("level", "xp", "money", "zoneMap", "zoneText", "px", "py", "time"):
            who[k] = g[k]
        self.s = Session(who, saved=saved)
        for k in ("quests", "objectives", "flagged", "bag", "bagCount", "items", "book", "actions"):
            src, _ = g.Serialize("X", g[k])
            self.s.lua.execute(src)
            self.s.lua.globals().WOW[k] = self.s.lua.globals().X
        self.sessions.append(self.s)
        return self.s

    # ---- the world
    def npc(self, npc_id):
        self.s.run(f"WOW.npcSex = 2 WOW.guids = {{ npc = 'Creature-0-1-0-1-{npc_id}-0000' }}")

    def walk_to(self, x, y, speed=7.0):
        """Run in a straight line on the current map (7 yd/s on 1000-yard zones), the clock moving."""
        g = self.s.lua.globals().WOW
        dx, dy = x - g.px, y - g.py
        yards = ((dx * 1000) ** 2 + (dy * 1000) ** 2) ** 0.5
        steps = max(1, int(yards / speed))
        for _i in range(1, steps + 1):
            g.px, g.py = g.px + dx / steps, g.py + dy / steps
            self.s.advance(1, 1)
        g.px, g.py = x, y

    def follow_arrow(self):
        t = self.s.ev("RidersOfBrohan.Arrow.GetTarget()")
        if t and t.mapID == self.s.ev("WOW.zoneMap") and t.x:
            self.walk_to(t.x, t.y)
        return t

    def zone(self, map_id, text, x, y):
        self.s.run(f"WOW.zoneMap = {map_id} WOW.zoneText = '{text}' WOW.px, WOW.py = {x}, {y}")
        self.s.fire("ZONE_CHANGED_NEW_AREA")
        self.s.advance(5)

    def accept(self, row):
        qid, title, level, giver, (gx, gy), *_, objs = row
        s = self.s
        self.walk_to(gx, gy)
        self.npc(giver)
        s.run(f"WOW.questDialog = {{ id = {qid}, title = '{title}', text = 'Quest text.', obj = 'Do it.', xp = 100 }}")
        s.fire("QUEST_DETAIL")
        s.advance(2)
        s.run(f"table.insert(WOW.quests, {{ title = '{title}', questID = {qid}, level = {level}, isHeader = false, done = false }})")
        o = ", ".join(f"{{ text = '{t}: 0/{n}', type = '{k}', finished = false, numFulfilled = 0, numRequired = {n} }}" for k, t, n, _ in objs)
        s.run(f"WOW.objectives[{qid}] = {{ {o} }}")
        if not objs:
            s.run("WOW.quests[#WOW.quests].done = true")
        s.fire("QUEST_ACCEPTED", qid)
        s.fire("QUEST_LOG_UPDATE")
        s.fire("QUEST_FINISHED")
        s.run("WOW.npcSex = nil WOW.guids = nil")
        s.advance(2)

    def work(self, row, seconds=90):
        """Follow the arrow to the camp and make progress objective by objective."""
        qid, _, _, _, _, _, _, objs = row
        s = self.s
        self.follow_arrow()
        for i, (_kind, text, n, item) in enumerate(objs, 1):
            for have in range(1, n + 1):
                s.advance(seconds / n)
                s.run(f"local o = WOW.objectives[{qid}][{i}] o.numFulfilled = {have} o.text = '{text}: {have}/{n}' o.finished = {str(have >= n).lower()}")
                if item:
                    s.run(f"WOW.bagCount[{item}] = {have}")
                s.fire("UNIT_QUEST_LOG_CHANGED", "player")
                s.fire("QUEST_LOG_UPDATE")
                self.gain_xp(25)
        s.run(f"for _, q in ipairs(WOW.quests) do if q.questID == {qid} then q.done = true end end")
        s.fire("QUEST_LOG_UPDATE")
        s.advance(2)

    def turn_in(self, row, xp=170):
        qid, title, _, _, _, ender, (ex, ey), objs = row
        s = self.s
        self.walk_to(ex, ey)
        self.npc(ender)
        # the NPC's list first (the finished quest and whatever else they offer you), like the client
        s.run(f"""local QD, av = RidersOfBrohan.QuestData, {{}}
            for _, id in ipairs(QD.Available()) do local q = QD.Quest(id) if q and q.s == {ender} then av[#av + 1] = {{ questID = id }} end end
            WOW.gossip = {{ active = {{ {{ questID = {qid}, isComplete = true }} }}, available = av }} WOW.gossipPicked = nil""")
        s.fire("GOSSIP_SHOW")
        s.advance(0.5)
        s.run("WOW.gossip = nil")
        s.run(f"WOW.questDialog = {{ id = {qid}, title = '{title}', progress = 'Well?', reward = 'Thanks.' }} WOW.rewardTaken = nil")
        if objs:
            s.fire("QUEST_PROGRESS")
            s.advance(0.5)
        s.fire("QUEST_COMPLETE")  # auto turn-in takes the only reward
        s.advance(0.5)
        took = s.ev("WOW.rewardTaken") == qid
        s.run(f"""for i, q in ipairs(WOW.quests) do if q.questID == {qid} then table.remove(WOW.quests, i) break end end
            WOW.objectives[{qid}] = nil WOW.flagged[{qid}] = true""")
        for _, _, _, item in objs:
            if item:
                s.run(f"WOW.bagCount[{item}] = nil")
        s.run("WOW.money = (WOW.money or 0) + 50")
        s.fire("QUEST_TURNED_IN", qid, xp, 50)
        s.fire("PLAYER_MONEY")
        s.fire("QUEST_REMOVED", qid)
        s.fire("QUEST_LOG_UPDATE")
        s.fire("QUEST_FINISHED")
        s.run("WOW.npcSex = nil WOW.guids = nil")
        self.gain_xp(xp)
        s.advance(2)
        return took

    def gain_xp(self, xp):
        g = self.s.lua.globals().WOW
        g.xp = (g.xp or 0) + xp
        while g.xp >= (g.xpMax or 400) and g.level < 60:
            g.xp -= g.xpMax
            self.level_up(g.level + 1)

    def level_up(self, level):
        g = self.s.lua.globals().WOW
        g.level, g.xpMax = level, 400 + 300 * level
        self.s.fire("PLAYER_LEVEL_UP", level, 0, 0, 0, 0, 0, 0, 0, 0)
        self.s.advance(1)

    def trainer(self):
        npc, m, x, y = self.start["trainer"]
        s = self.s
        if s.ev("WOW.zoneMap") == m:
            self.walk_to(x, y)
        self.npc(npc)
        lvl = s.ev("WOW.level")
        s.run(f"""WOW.trainer = {{ type = 0, services = {{
            {{ name = 'Combat', kind = 'header' }},
            {{ name = 'Heroic Strike', sub = 'Rank 2', kind = 'available', cost = 100, level = 8, skill = 'Arms' }},
            {{ name = 'Thunder Clap', sub = 'Rank 1', kind = '{'used' if lvl >= 10 else 'available'}', cost = 100, level = 6, skill = 'Arms' }},
            {{ name = 'Hamstring', sub = 'Rank 1', kind = 'unavailable', cost = 200, level = 8, skill = 'Arms' }},
            {{ name = 'Sunder Armor', sub = 'Rank 1', kind = 'unavailable', cost = 200, level = 10, skill = 'Protection' }},
            {{ name = 'Rend', sub = 'Rank 2', kind = 'unavailable', cost = 300, level = 10, skill = 'Arms' }} }} }}""")
        s.fire("TRAINER_SHOW")
        s.advance(1)
        s.fire("TRAINER_UPDATE")
        s.advance(3)
        s.fire("TRAINER_CLOSED")
        s.run("WOW.trainer = nil WOW.npcSex = nil WOW.guids = nil")
        s.advance(2)
        return s.ev("RidersOfBrohan.char.training ~= nil")

    def vendor(self):
        npc, m, x, y = self.start["vendor"]
        s = self.s
        if s.ev("WOW.zoneMap") == m:
            self.walk_to(x, y)
        self.npc(npc)
        s.run("WOW.sold = {} WOW.bag['0:1'] = { id = 90001, count = 3 } WOW.bag['0:2'] = { id = 90002, count = 1 }")
        s.fire("MERCHANT_SHOW")
        s.advance(3)
        s.fire("MERCHANT_CLOSED")
        s.run("WOW.npcSex = nil WOW.guids = nil")
        s.advance(1)
        return sorted(s.ev("WOW.sold").values())

    def flight_map(self):
        npc, m, x, y = self.start["flight"]
        self.walk_to(x, y)
        self.npc(npc)
        self.s.run(f"WOW.taxi = {{ mapID = {m}, nodes = {{ {{ {x}, {y}, true, 'Here' }} }} }}")
        self.s.fire("TAXIMAP_OPENED", 1)
        self.s.advance(1)
        self.s.fire("TAXIMAP_CLOSED")
        self.s.run("WOW.taxi = nil WOW.npcSex = nil WOW.guids = nil")
        self.s.advance(2)
        return self.s.ev(f"RidersOfBrohan.char.flights and RidersOfBrohan.char.flights[{npc}]")

    def party(self):
        s = self.s
        s.run("WOW.group = { raid = false, units = { party1 = { level = WOW.level + 1, class = 'MAGE' }, party2 = { level = WOW.level + 6, class = 'PRIEST' } } }")
        for _ in range(3):
            s.fire("GROUP_ROSTER_UPDATE")
        s.advance(6)
        s.run("WOW.group = nil")
        s.fire("GROUP_ROSTER_UPDATE")
        s.advance(6)

    def combat_rank_swap(self):
        """A new rank learned mid-fight: the bar waits for combat to end (bars are protected)."""
        s = self.s
        s.run("""WOW.book = { { id = 78, name = 'Heroic Strike', rank = 1 } } WOW.actions = { [1] = 78 }
            WOW.combat = true""")
        s.fire("PLAYER_REGEN_DISABLED")
        s.run("table.insert(WOW.book, { id = 284, name = 'Heroic Strike', rank = 2 })")
        s.fire("LEARNED_SPELL_IN_SKILL_LINE", 284, 1)
        s.fire("SPELLS_CHANGED")
        s.advance(5)
        during = s.ev("WOW.actions[1]")
        s.run("WOW.combat = false")
        s.fire("PLAYER_REGEN_ENABLED")
        s.advance(5)
        return during, s.ev("WOW.actions[1]")

    def class_row(self, qid):
        q = self.s.ev(f"RidersOfBrohan.QuestData.Quest({qid})")
        return (qid, q.n, q.l, q.s, (q.sl[2] / 100, q.sl[3] / 100), q.e, (q.el[2] / 100, q.el[3] / 100), [])


# ------------------------------------------------------------------ what the player saw
def said(lines):
    """Lines the addon printed on its own (not a reply to a /rob command), errors aside."""
    return [ln for ln in lines if not ln["cmd"] and "Riders of Brohan error" not in ln["msg"]]


def repeats(lines, window=60):
    """The same unsolicited line twice within `window` seconds in the same place."""
    last, out = {}, []
    for ln in said(lines):
        k = (ln["where"], ln["msg"])
        if k in last and ln["t"] - last[k] < window:
            out.append(f'{ln["msg"][:90]} ({ln["t"] - last[k]:.0f}s apart)')
        last[k] = ln["t"]
    return out


def bad_targets(s):
    """Arrow targets that are neither a real zone with 0-1 coordinates nor clearly position-less."""
    out = []
    for t in s.ev("WOW.targets").values():
        if not t:
            continue
        has_map, has_xy = t.mapID is not None, t.x is not None and t.y is not None
        if not has_map and t.x is None and t.y is None:
            continue  # text-only goal: no position, no arrow
        known = has_map and (s.ev(f"RidersOfBrohan.ZoneIDs[{int(t.mapID)}] ~= nil or WOW.maps[{int(t.mapID)}] ~= nil"))
        if not (has_map and has_xy and known and 0 <= t.x <= 1 and 0 <= t.y <= 1):
            out.append(f"{t.kind} {t.title!r} map={t.mapID} x={t.x} y={t.y}")
    return out


def plain(msg):
    return re.sub(r"\|c[0-9a-fA-F]{8}|\|r", "", msg)


def transcript(lines, t0, until):
    return [f"[{ln['t'] - t0:5.0f}s] {ln['where']:5s} {plain(ln['msg'])}" for ln in lines if t0 <= ln["t"] <= t0 + until and not ln["cmd"]]


def help_commands(s):
    s.run("WOW.chat = {}")
    s.slash("help")
    words = set()
    for ln in s.chat():
        words.update(re.findall(r"/rob ([a-z]+)", plain(ln["msg"])))
    return words


def mcp_reads(player, tag):
    """The produced SavedVariables, written where the game keeps them, read by the MCP's own loaders."""
    from wowguide_mcp import game, server
    saved, _ = player.s.saved()
    with tempfile.TemporaryDirectory() as tmp:
        acct = Path(tmp) / "WTF" / "Account" / "ACC"
        char_dir = acct / "Realm" / ("E2e" + player.name) / "SavedVariables"
        char_dir.mkdir(parents=True)
        (char_dir / "RidersOfBrohan.lua").write_text(saved["RidersOfBrohanCharDB"], encoding="utf-8")
        (acct / "SavedVariables").mkdir()
        (acct / "SavedVariables" / "RidersOfBrohan.lua").write_text(saved["RidersOfBrohanDB"], encoding="utf-8")
        with mock.patch.object(game, "WOW", Path(tmp)):
            ch = game.load_character("E2e" + player.name)
            snap = ch["snapshot"]
            check(f"{tag}: game.py reads the character file (level, quests, journal)",
                  snap.get("level") == player.s.ev("WOW.level") and ch["journal"] and isinstance(snap.get("quests") or [], list),
                  (snap.get("level"), len(ch["journal"] or {})))
            check(f"{tag}: no errors reach the AI", ch["errors"] == [], ch["errors"][:2])
            bad = [r.get("name") for r in (ch["selftest"].get("results") or []) if not r.get("ok") and r.get("name") not in STUB_ONLY]
            check(f"{tag}: selftest saved, nothing fails but what the stub can't do", ch["selftest"].get("pass", 0) > 0 and bad == [], bad)
            full = server.get_character("E2e" + player.name, include_profile=True)
            tr = full["snapshot"].get("training") or {}
            logi = (full["snapshot"].get("profile") or {}).get("logistics")
            check(f"{tag}: get_character builds training, party and logistics from it",
                  tr.get("next") is not None and isinstance(full["snapshot"].get("party"), dict) and isinstance(logi, dict),
                  (tr.get("source"), full["snapshot"].get("party"), type(logi)))
            check(f"{tag}: account file (wrong spots) reads back", isinstance(game.load_wrong_spots(char_dir / "RidersOfBrohan.lua"), list))


# ------------------------------------------------------------------ one character's evening
def play(start):
    tag = start
    p = Player(start)
    s = p.first_login()
    t0 = s.ev("WOW.time")
    s.advance(20)
    first = s.chat()
    chain = p.start["chain"]
    took = []
    for row in chain:
        p.accept(row)
        if row[7]:
            p.work(row)
        took.append(p.turn_in(row, 170 if row[7] else 40))
    check(f"{tag}: auto turn-in took every reward", all(took), took)
    panel = [plain(ln["msg"]) for ln in s.chat() if ln["where"] == "panel"]
    check(f"{tag}: a new goal is announced before 'X should be right here'", panel and "should be right here" not in panel[0], panel[:2])
    for lvl in range(s.ev("WOW.level") + 1, 6):
        p.level_up(lvl)
        s.advance(10)
    cq = p.class_row(p.start["class_quest"])
    p.accept(cq)
    check(f"{tag}: class quest turned in", p.turn_in(cq, 40))
    five = transcript(s.chat(), t0, 300)
    lv = [ln for ln in said(s.chat()) if re.match(r"Level \d+!", plain(ln["msg"]))]
    check(f"{tag}: the route note once per route step, not every level", len(lv) == 1, [plain(x["msg"])[:40] for x in lv])
    broke = s.ev("RidersOfBrohan.Trainer.LevelUpLine(nil, 2, 0)") or ""
    check(f"{tag}: trainer line with no money says so, no auction house advice", "no money yet" in broke and "auction house" not in broke, broke)
    cls = [plain(ln["msg"]) for ln in s.chat() if "Class quest available" in ln["msg"]]
    check(f"{tag}: class quests announced are this class's own", len(cls) == 1 and cq[1] in cls[0], cls)
    p.level_up(6)
    s.advance(5)
    check(f"{tag}: class trainer read at 6", p.trainer())
    sold = p.vendor()
    check(f"{tag}: vendor sold the greys", sold == ["0:1", "0:2"], sold)
    during, after = p.combat_rank_swap()
    check(f"{tag}: rank swap waits for combat to end", during == 78 and after == 284, (during, after))
    p.party()

    # /rob off: nothing said and no chores on its own until /rob on (2026-12-12: level, zone, grey-item,
    # class-quest and coach lines, and the bar rank swap, all ran while off)
    s.slash("off")
    s.run("WOW.isOff = true")
    p.level_up(7)
    p.level_up(8)
    s.fire("SKILL_LINES_CHANGED")
    s.fire("PLAYER_ENTERING_WORLD", False, True)
    s.run("WOW.freeSlots = 0")
    s.advance(40)
    s.run("WOW.freeSlots = nil")
    s.run("WOW.book = { { id = 6343, name = 'Thunder Clap', rank = 1 } } WOW.actions = { [2] = 6343 }")
    s.run("table.insert(WOW.book, { id = 8198, name = 'Thunder Clap', rank = 2 })")
    s.fire("LEARNED_SPELL_IN_SKILL_LINE", 8198, 1)
    s.advance(5)
    check(f"{tag}: /rob off leaves the action bars alone", s.ev("WOW.actions[2]") == 6343, s.ev("WOW.actions[2]"))
    side = p.class_row(p.start["side"])
    p.accept(side)
    spot = s.ev(f"RidersOfBrohan.QuestLoc.NearestForQuest({side[0]})")
    if spot and spot.mapID == s.ev("WOW.zoneMap"):
        p.walk_to(spot.x, spot.y)
    s.advance(600, 2)  # a camp that gives no progress for 10 minutes
    p.zone(*p.start["zone2"])
    p.vendor()
    p.party()
    p.zone(p.start["who"]["zoneMap"], p.start["who"]["zoneText"], p.start["who"]["px"], p.start["who"]["py"])
    s.run("WOW.isOff = nil")
    off = [ln for ln in s.chat() if ln["off"] and not ln["cmd"]]
    check(f"{tag}: nothing printed while /rob off", off == [], [plain(x["msg"])[:80] for x in off][:5])
    s.slash("on")
    s.advance(10)
    s.fire("SPELLS_CHANGED")  # the client fires it often (zoning, login): the swap happens once on again
    s.advance(5)
    check(f"{tag}: back on, the next SPELLS_CHANGED swaps the rank", s.ev("WOW.actions[2]") == 8198, s.ev("WOW.actions[2]"))

    # /reload mid-session
    check(f"{tag}: SavedVariables round-trip through a /reload", p.reload())
    s = p.s
    s.advance(30)
    check(f"{tag}: quest journal kept across /reload", s.ev(f"RidersOfBrohan.char.journal[{chain[0][0]}] ~= nil"))
    check(f"{tag}: trainer list kept across /reload", s.ev("RidersOfBrohan.char.training ~= nil"))

    # out into the world: a new zone, a flight master, levels to 10, the trainer again
    p.zone(*p.start["zone2"])
    check(f"{tag}: flight master learned from the flight map", p.flight_map())
    for lvl in range(s.ev("WOW.level") + 1, 11):
        p.level_up(lvl)
        s.advance(20)
    check(f"{tag}: class trainer read at 10", p.trainer() and s.ev("RidersOfBrohan.char.training.seenLevel") == 10)
    s.advance(60)

    # every /rob command in /rob help
    words = help_commands(s)
    swept = {c.split()[0] if c else "" for c in SWEEP + RELOADING}
    check(f"{tag}: every command in /rob help is exercised", not (words - swept), sorted(words - swept))
    for cmd in SWEEP:
        s.slash(cmd)
        s.advance(1)
        if cmd == "arrow reset":  # 2026-12-12: reset put it back at the old spot (y 170), not the default
            check(f"{tag}: /rob arrow reset goes back to the default spot", s.ev("RidersOfBrohan.db.arrow.y == RidersOfBrohan.defaults.arrow.y"),
                  s.ev("RidersOfBrohan.db.arrow.y"))
    s.slash("debug")
    s.slash("debug")
    for cmd in RELOADING:
        s.slash(cmd)
        if s.ev("WOW.reloaded"):
            check(f"{tag}: /rob {cmd.split()[0]} reload round-trips", p.reload())
            s = p.s
            s.advance(10)
    s.slash("cleanup yes")
    s.advance(10)
    s.slash("sync")
    check(f"{tag}: final sync reloads", s.ev("WOW.reloaded") is True)
    check(f"{tag}: final round-trip", p.reload())
    s = p.s
    s.advance(10)

    # what every session saw
    for i, ss in enumerate(p.sessions):
        lines = ss.chat()
        check(f"{tag} session {i + 1}: no captured errors", ss.errors() == {}, list(ss.errors().items())[:3])
        check(f"{tag} session {i + 1}: no unsolicited line repeated within a minute", repeats(lines) == [], repeats(lines)[:4])
        check(f"{tag} session {i + 1}: arrow target valid or nil", bad_targets(ss) == [], bad_targets(ss)[:3])
    check(f"{tag}: SavedVariables hold only what the client can write", p.problems == [], p.problems[:5])
    total = sum(len(said(ss.chat())) for ss in p.sessions)
    check(f"{tag}: unsolicited lines over the session under the cap", total <= SPAM_CAP, total)
    first_said = said([ln for ln in first if ln["where"] == "chat"])
    check(f"{tag}: first login: at most {FIRST_CAP} chat lines before the first quest", len(first_said) <= FIRST_CAP,
          [plain(x["msg"])[:70] for x in first_said])
    mcp_reads(p, tag)
    if TRANSCRIPT:
        print(f"--- {tag}: first 5 minutes")
        print("\n".join(five))
        print(f"--- {tag}: unsolicited lines over the whole session: {total}")
    return p, five


# selftest lines that fail only because the stub has no Questie, map pins or spell names
STUB_ONLY = {"questie loaded", "blizzard waypoint api", "gathering spell names", "text to speech", "auctionator api"}
SPAM_CAP = 120   # lines the addon says on its own over the whole scripted evening (two hours of play)
FIRST_CAP = 4    # chat lines in the first 20 seconds of a brand-new character


def main():
    for start in ("Alliance", "Horde"):
        play(start)
    print()
    print(f"{len(failures)} failure(s)" if failures else "e2e: all passed")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
