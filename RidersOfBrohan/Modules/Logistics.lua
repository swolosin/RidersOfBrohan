-- Logistics: the small things that cost the most time when they're missed.
--   * Quest log space: Forever routes are built around a full quest log. When it's nearly full we
--     say so once and name the quests worth dropping (gray, far too high, dungeon quests). We never
--     abandon anything ourselves: that's the player's click.
--   * Flight paths: we learn which flight masters you know from the flight map you open, and when you
--     walk past one you don't know yet we say so once ("take every flight path the first time").
--   * Hearthstone: where it's set, for the AI and for /rob flights.
-- Pure parts (tested): L.LogAdvice, L.Room, L.NodeKnown, L.MatchNodes, L.Unlearned. Game parts below them.
local _, ns = ...
local L = {}
ns.Logistics = L

L.WARN_FREE = 2       -- warn when this many slots (or fewer) are left
L.GRAY, L.LATER = 6, 5 -- levels below / above you that make a quest worth dropping
L.NODE_YARDS = 80     -- a flight-map node and a flight master this close are the same place
L.NEAR_YARDS = 250    -- say so when an unknown flight master is this close
L.EVERY = 5           -- seconds between flight-master checks

-- Quest log -----------------------------------------------------------------------------------
-- quests = State.Quests() list; max = the log's size; level = yours; kinds = { [id] = DB.QuestKind } (optional)
-- Returns { used, max, free, full, drop = { { id, title, reason } } } with the best ones to drop first.
function L.LogAdvice(quests, max, level, kinds)
	kinds = kinds or {}
	local out = { used = #quests, max = max or 0, drop = {} }
	out.free = math.max(0, out.max - out.used)
	out.full = out.max > 0 and out.free <= L.WARN_FREE
	local cands = {}
	for _, q in ipairs(quests) do
		if not q.complete and q.level and q.level > 0 then
			local gap, reason, rank = level - q.level, nil, nil
			if gap >= L.GRAY then
				reason, rank = ("level %d, gray to you: almost no XP"):format(q.level), 1
			elseif -gap >= L.LATER then
				reason, rank = ("level %d, too high for now: take it again later"):format(q.level), 2
			elseif kinds[q.id] == "dungeon" then
				reason, rank = "a dungeon quest: drop it unless you're running that dungeon soon", 3
			end
			if reason then cands[#cands + 1] = { id = q.id, title = q.title, reason = reason, rank = rank, gap = gap } end
		end
	end
	table.sort(cands, function(a, b)
		if a.rank ~= b.rank then return a.rank < b.rank end
		if a.gap ~= b.gap then return a.gap > b.gap end
		return a.id < b.id
	end)
	for _, c in ipairs(cands) do out.drop[#out.drop + 1] = { id = c.id, title = c.title, reason = c.reason } end
	return out
end

-- Flight paths ------------------------------------------------------------------------------
-- nodes = { { x, y, known } } on the flight map (0-1); masters = { { id, c = { mapID, x%, y% } } };
-- world(mapID, x, y) -> continent, wx, wy. Returns the set of master ids whose node you know.
function L.MatchNodes(nodes, taxiMap, masters, world)
	local pts = {}
	for _, n in ipairs(nodes) do
		if n.known then
			local c, wx, wy = world(taxiMap, n.x, n.y)
			if c then pts[#pts + 1] = { c, wx, wy } end
		end
	end
	local out = {}
	for _, m in ipairs(masters) do
		local c, wx, wy = world(m.c[1], m.c[2] / 100, m.c[3] / 100)
		if c then
			for _, p in ipairs(pts) do
				if p[1] == c and math.sqrt((p[2] - wx) ^ 2 + (p[3] - wy) ^ 2) <= L.NODE_YARDS then out[m.id] = true break end
			end
		end
	end
	return out
end

-- The nearest flight master you don't know within L.NEAR_YARDS, not already mentioned.
-- masters = { { id, n, c } }; dist(m) -> yards or nil; learned/said = sets of ids.
function L.Unlearned(masters, learned, said, dist)
	local best, bestD
	for _, m in ipairs(masters) do
		if not learned[m.id] and not said[m.id] then
			local d = dist(m)
			if d and d <= L.NEAR_YARDS and (not bestD or d < bestD) then best, bestD = m, d end
		end
	end
	return best, bestD
end

-- Is a node from C_TaxiMap.GetAllTaxiNodes one you know? isUndiscovered when the client sends it.
-- Otherwise state, retail's Enum.FlightPathState: 0 current and 1 reachable are known; 2 (unreachable)
-- is ambiguous without isUndiscovered (retail also marks undiscovered nodes that way), so it counts as
-- unknown: a stray reminder for a known but unconnected path beats never reminding at all.
-- The Forever enum dump doesn't list the members: UNCONFIRMED (in-game test R8 records them).
function L.NodeKnown(n)
	if n.isUndiscovered ~= nil then return not n.isUndiscovered end
	return n.state == nil or n.state == 0 or n.state == 1
end

-- Has a flight map on this continent been opened? (flight maps show one continent at a time)
function L.Seeded(seeded, continent)
	return type(seeded) == "table" and continent ~= nil and seeded[continent] == true
end

-- Game side -----------------------------------------------------------------------------------
local QD = function() return ns.QuestData end

-- The log's size as the client reports it. UNCONFIRMED: on the retail engine
-- GetMaxNumQuestsCanAccept may answer the engine's 35 rather than Forever's own cap (one source says
-- 40); /rob selftest shows the number and in-game test R7 records the real one.
function L.LogMax()
	local Q = C_QuestLog
	for _, f in ipairs({ "GetMaxNumQuestsCanAccept", "GetMaxNumQuests" }) do
		if Q and Q[f] then
			local ok, n = pcall(Q[f])
			if ok and type(n) == "number" and n > 0 then return n end
		end
	end
	return nil
end

local function Kinds(quests)
	local out, qd = {}, QD()
	if not (qd and qd.Ready() and qd.db.DB.QuestKind) then return out end
	for _, q in ipairs(quests) do
		local rec = qd.Quest(q.id)
		if rec then
			local ok, k = pcall(qd.db.DB.QuestKind, rec)
			if ok then out[q.id] = k end
		end
	end
	return out
end

function L.Log()
	local quests = ns.State.Quests()
	return L.LogAdvice(quests, L.LogMax(), UnitLevel("player"), Kinds(quests))
end

-- Free slots above the warning margin (L.WARN_FREE, the same line LogAdvice calls "full"):
-- how many extras Opportunity may still add. math.huge when the client doesn't give the size.
function L.Room(used, max)
	max = max or L.LogMax()
	if not max then return math.huge end
	used = used or #ns.State.Quests()
	return math.max(0, max - used - L.WARN_FREE)
end

-- Is there room to add a quest to the route? (Opportunity asks before it adds extras.)
function L.HasRoom() return L.Room() > 0 end

local warnedAt
local function LogNudge()
	if not ns.Active() then return end
	local a = L.Log()
	if not a.full then warnedAt = nil return end
	if warnedAt == a.used then return end
	warnedAt = a.used
	local first = a.drop[1]
	ns.Say(("Quest log %d/%d.%s"):format(a.used, a.max, first
		and (" Worth dropping: |cffffd100%s|r (%s). /rob log for more."):format(first.title, first.reason)
		or " Hand in what's done before you take more."), "questlog")
end

function L.LogReport()
	local a = L.Log()
	if a.max == 0 then ns.Print(("Quest log: %d quests (the client didn't give its size)."):format(a.used))
	else ns.Print(("Quest log: %d of %d, %d free."):format(a.used, a.max, a.free)) end
	if not a.drop[1] then ns.Print("Nothing worth dropping: every quest is close to your level.") return end
	ns.Print("Worth dropping (right-click it in the quest log, Abandon):")
	for i, d in ipairs(a.drop) do
		if i > 6 then break end
		ns.Print(("  |cffffd100%s|r - %s"):format(tostring(d.title), d.reason))
	end
end

-- flight masters friendly to you, from the data addon
local masters
local function Masters()
	if masters then return masters end
	local qd = QD()
	if not (qd and qd.Ready() and qd.db.DB.FindService) then return {} end
	masters = {}
	for _, hit in ipairs(qd.db.DB.FindService("flight master", qd.Who().faction)) do
		if hit.npc.c then masters[#masters + 1] = { id = hit.id, n = hit.npc.n, c = hit.npc.c } end
	end
	return masters
end

local function Learned()
	ns.char.flights = ns.char.flights or {}
	return ns.char.flights
end

ns:On("TAXIMAP_OPENED", function()
	local learned = Learned()
	local id = ns.Guide and ns.Guide.NpcFromGUID and ns.Guide.NpcFromGUID(UnitGUID("npc"))
	if id then learned[id] = true end
	if not (C_TaxiMap and C_TaxiMap.GetAllTaxiNodes and GetTaxiMapID) then return end
	local mapID = GetTaxiMapID()
	local ok, list = pcall(C_TaxiMap.GetAllTaxiNodes, mapID)
	if not (ok and type(list) == "table" and mapID) then return end
	local nodes = {}
	for _, n in ipairs(list) do
		local p = n.position
		local x, y = p and (p.x or (p.GetXY and p:GetXY())), p and (p.y or (p.GetXY and select(2, p:GetXY())))
		if x and y then nodes[#nodes + 1] = { x = x, y = y, known = L.NodeKnown(n) } end
	end
	for mid in pairs(L.MatchNodes(nodes, mapID, Masters(), ns.Map.World)) do learned[mid] = true end
	-- from now on "you don't have this flight path" means it on this continent: the map showed every
	-- path you had there (the other continent stays quiet until you open a flight map on it)
	local continent = ns.Map.World(mapID, 0.5, 0.5)
	if continent then
		if type(ns.char.flightsSeeded) ~= "table" then ns.char.flightsSeeded = {} end
		ns.char.flightsSeeded[continent] = true
	end
end)

local said, acc = {}, 0
function L.Tick(elapsed)
	acc = acc + elapsed
	if acc < L.EVERY then return end
	acc = 0
	if not ns.Active() or ns.db.flightNudge == false or InCombatLockdown() or UnitIsDeadOrGhost("player") then return end
	-- until a flight map has been opened we only know the masters we talked to since this version:
	-- reminding then would tell an old character to learn paths it already has
	if type(ns.char.flightsSeeded) ~= "table" or not next(ns.char.flightsSeeded) then return end
	if UnitOnTaxi and UnitOnTaxi("player") then return end
	local seeded = ns.char.flightsSeeded
	local m, d = L.Unlearned(Masters(), Learned(), said, function(x)
		if not L.Seeded(seeded, (ns.Map.World(x.c[1], x.c[2] / 100, x.c[3] / 100))) then return nil end
		return (ns.Map.FromPlayer(x.c[1], x.c[2] / 100, x.c[3] / 100))
	end)
	if not m then return end
	said[m.id] = true
	local _, bearing = ns.Map.FromPlayer(m.c[1], m.c[2] / 100, m.c[3] / 100)
	ns.Say(("Flight master |cffffd100%s|r is %s %s and you don't have this flight path yet: talk to them once to learn it."):format(
		m.n or "?", ns.Map.FormatDistance(d and math.floor(d)), bearing and ns.Map.Compass(bearing) or ""), "flight")
end

function L.FlightsReport()
	local learned, list, have = Learned(), Masters(), 0
	for _, m in ipairs(list) do if learned[m.id] then have = have + 1 end end
	ns.Print(("Flight paths: %d of %d flight masters known (open any flight map to update this)."):format(have, #list))
	local here0 = ns.Map.PlayerPos()
	local hereCont = here0 and ns.Map.World(here0, 0.5, 0.5)
	if not L.Seeded(ns.char.flightsSeeded, hereCont) then
		ns.Print("  Open any flight map on this continent once so I know your paths; until then I won't remind you about flight masters here.")
	end
	local here = ns.Map.PlayerPos()
	local zone = here and ns.Map.ZoneOf(here)
	for _, m in ipairs(list) do
		if not learned[m.id] and m.c[1] == zone then
			ns.Print(("  Not known here: |cffffd100%s|r at %.0f, %.0f"):format(m.n or "?", m.c[2], m.c[3]))
		end
	end
	local hearth = GetBindLocation and GetBindLocation()
	if hearth then ns.Print("Hearthstone: " .. hearth) end
end

-- for the snapshot (the AI)
function L.Profile()
	local a = L.Log()
	local known = {}
	for id in pairs(Learned()) do known[#known + 1] = id end
	table.sort(known)
	return { logMax = a.max, logFree = a.free, logDrop = a.drop, flightMasters = known, flightsSeeded = type(ns.char.flightsSeeded) == "table" and next(ns.char.flightsSeeded) ~= nil }
end

ns:On("QUEST_ACCEPTED", function() C_Timer.After(1, function() ns.Safe("quest log", LogNudge) end) end)
ns:On("CG_READY", function() ns.OnTick("flights", L.Tick) end)
