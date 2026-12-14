-- Logistics: the small things that cost the most time when they're missed.
--   * Quest log space: Forever routes are built around a full quest log. When it's nearly full we
--     say so once and name the quests worth dropping (gray, far too high, dungeon quests). We never
--     abandon anything ourselves: that's the player's click.
--   * Flight paths: we learn which flight masters you know from the flight map you open, and when you
--     walk past one you don't know yet we say so once ("take every flight path the first time").
--   * Hearthstone: where it's set (name, and the spot once we've seen it), its cooldown.
--   * Travel planner (/rob travel): straight there, a flight path you know, or the hearthstone,
--     whichever is fastest; one nudge when a new far target has a much faster way.
-- Pure parts (tested): L.LogAdvice, L.Room, L.NodeKnown, L.MatchNodes, L.Unlearned, L.Travel and
-- its helpers. Game parts below them. mcp/wowguide_mcp/travel.py loads this file for the AI.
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

-- Is a node from C_TaxiMap.GetAllTaxiNodes one you know? Its state is Enum.FlightPathState: 0 current
-- and 1 reachable are known. 2 (unreachable) is either one you haven't discovered or one that doesn't
-- connect from here: undiscovered = { [nodeID] = bool } tells them apart (C_TaxiMap.GetTaxiNodesForMap's
-- isUndiscovered). Without an answer it counts as unknown: a stray reminder beats never reminding.
function L.NodeKnown(n, undiscovered)
	if n.state == nil or n.state == 0 or n.state == 1 then return true end
	return undiscovered ~= nil and n.nodeID ~= nil and undiscovered[n.nodeID] == false
end

-- Has a flight map on this continent been opened? (flight maps show one continent at a time)
function L.Seeded(seeded, continent)
	return type(seeded) == "table" and continent ~= nil and seeded[continent] == true
end

-- Travel planner ------------------------------------------------------------------------------
-- Every speed and overhead the planner uses, in one place. The AI's travel_plan tool loads this
-- file (mcp/wowguide_mcp/travel.py), so both sides use these numbers; docs/ARCHITECTURE.md
-- ("Travel planner") explains them. Distances are world yards (Map.World), times seconds.
L.TRAVEL = {
	walk = 7,           -- yd/s running without a mount: the engine's base run speed
	fly = 32,           -- yd/s on a flight path. UNCONFIRMED for Forever: our estimate, nobody timed one yet
	flyDetour = 1.25,   -- flight routes bend through other nodes: straight line x this. UNCONFIRMED, our estimate
	flyOverhead = 30,   -- s to talk to the flight master, take off and land. Our estimate
	hearthCast = 10,    -- s, the Hearthstone's cast (Classic and retail; UNCONFIRMED for Forever)
	hearthLoad = 20,    -- s of loading screen after it (depends on the computer). Our estimate
	far = 1500,         -- yd: the nudge only looks at targets at least this far
	save = 120,         -- s: and only when a flight or the hearthstone beats the straight way by this much
	hearthItem = 6948,  -- the Hearthstone's item ID
	hearthSpell = 8690, -- the spell it casts (we record where it took you). Seen working on Forever 2026-12-13
	maxSpeed = 21,      -- yd/s: a mount speed read from the client is capped here (guards odd readings)
}

local function Dist(ax, ay, bx, by) return math.sqrt((ax - bx) ^ 2 + (ay - by) ^ 2) end

-- The nearest node on continent c to x, y. nodes = { { c, x, y, ... } }. Returns node, yards.
function L.NearestNode(nodes, c, x, y)
	local best, bestD
	for _, n in ipairs(nodes or {}) do
		if n.c == c then
			local d = Dist(n.x, n.y, x, y)
			if not bestD or d < bestD then best, bestD = n, d end
		end
	end
	return best, bestD
end

-- One continent, from f to t: straight there at `speed`, or to the known flight node nearest you,
-- fly to the one nearest the target, and on from there. Assumes the two nodes are connected
-- (flight paths of your faction on one continent mostly are; UNCONFIRMED for every pair).
-- Returns fastest, ground, flight (flight nil when there's no useful pair of nodes).
function L.Leg(c, fx, fy, tx, ty, speed, nodes)
	local T = L.TRAVEL
	local yards = Dist(fx, fy, tx, ty)
	local ground = { how = "ground", seconds = yards / speed, yards = yards }
	local a, da = L.NearestNode(nodes, c, fx, fy)
	local b, db = L.NearestNode(nodes, c, tx, ty)
	if not (a and b) or a == b then return ground, ground, nil end
	local fly = { how = "flight", from = a, to = b, yards = yards,
		seconds = da / speed + T.flyOverhead + Dist(a.x, a.y, b.x, b.y) * T.flyDetour / T.fly + db / speed }
	return fly.seconds < ground.seconds and fly or ground, ground, fly
end

-- The ways from (fromCont, fx, fy) to (toCont, tx, ty), world yards. opts:
--   speed  = yd/s on the ground (your mount's if we've seen it, else L.TRAVEL.walk)
--   nodes  = the flight nodes you know { { id, n, c, x, y } }
--   bind   = the hearthstone's inn { n, c, x, y } (x, y nil when we only know its name)
--   hearth = seconds of hearthstone cooldown left (0 = ready, nil = no hearthstone)
-- Returns { options = { ... } fastest first, best = the fastest you can take now, ground = straight
-- there, yards, saves = seconds best beats ground by, crossing = other continent (no boat or
-- zeppelin data, so no ground option), noFlights = no known node on the target's continent,
-- hearthNoPos = the inn is known by name only, hearthWhy = why there's no hearthstone option you can
-- take now: "nohearth", "noinn", "nopos", "elsewhere" (inn not on the target's continent), "unknown"
-- (inn's continent unknown) or "cooldown" }. A hearth option carries bind, cooldown and after
-- (the leg from the inn, itself ground or flight).
function L.Travel(fromCont, fx, fy, toCont, tx, ty, opts)
	opts = opts or {}
	local T = L.TRAVEL
	local speed = opts.speed or T.walk
	local nodes = opts.nodes or {}
	local out = { options = {} }
	out.noFlights = L.NearestNode(nodes, toCont, tx, ty) == nil
	if fromCont ~= nil and fromCont == toCont then
		local _, ground, fly = L.Leg(toCont, fx, fy, tx, ty, speed, nodes)
		out.ground, out.yards = ground, ground.yards
		out.options[#out.options + 1] = ground
		if fly then out.options[#out.options + 1] = fly end
	else
		out.crossing = true
	end
	local b, cd = opts.bind, opts.hearth
	if not cd then
		out.hearthWhy = "nohearth"
	elseif not b then
		out.hearthWhy = "noinn"
	elseif not b.x then
		out.hearthNoPos, out.hearthWhy = true, "nopos"
	elseif b.c == nil or toCont == nil then
		out.hearthWhy = "unknown"
	elseif b.c ~= toCont then
		out.hearthWhy = "elsewhere"
	else
		local leg = L.Leg(toCont, b.x, b.y, tx, ty, speed, nodes)
		out.options[#out.options + 1] = { how = "hearth", bind = b, cooldown = cd, after = leg,
			seconds = T.hearthCast + T.hearthLoad + leg.seconds }
		if cd > 0 then out.hearthWhy = "cooldown" end
	end
	table.sort(out.options, function(p, q) return p.seconds < q.seconds end)
	for _, o in ipairs(out.options) do
		if not (o.how == "hearth" and o.cooldown > 0) then out.best = o break end
	end
	if out.best and out.ground and out.best ~= out.ground then out.saves = out.ground.seconds - out.best.seconds end
	return out
end

-- "under a minute", "4 min", "1 h 05 min"
function L.Duration(s)
	s = math.max(0, s or 0)
	if s < 60 then return "under a minute" end
	local m = math.floor(s / 60 + 0.5)
	if m < 60 then return m .. " min" end
	return ("%d h %02d min"):format(math.floor(m / 60), m % 60)
end

-- "under a minute" or "about 4 min"
function L.About(s) return (s or 0) < 60 and "under a minute" or ("about " .. L.Duration(s)) end

local function NodeName(n) return (n and n.n) or "?" end

-- One option in words. mounted = the ground speed is your mount's.
function L.Describe(o, mounted)
	local move = mounted and "ride" or "run"
	if o.how == "ground" then return move .. " straight there" end
	if o.how == "flight" then return ("%s to %s, fly to %s"):format(move, NodeName(o.from), NodeName(o.to)) end
	local s = "Hearthstone to " .. NodeName(o.bind)
	if o.after and o.after.how == "flight" then
		s = s .. (", fly from %s to %s"):format(NodeName(o.after.from), NodeName(o.after.to))
	end
	return s
end

-- Why the hearthstone can't be timed for a Travel() result (r.hearthWhy in words), or nil.
function L.HearthWhyText(r)
	local w = r and r.hearthWhy
	if w == "nohearth" then return "there's no Hearthstone in your bags" end
	if w == "noinn" then return "I don't know where your Hearthstone is set" end
	if w == "nopos" then return "your Hearthstone's inn isn't placed yet" end
	if w == "unknown" then return "I don't know which continent your Hearthstone's inn is on" end
	if w == "elsewhere" then return "your Hearthstone's inn isn't on that continent" end
	if w == "cooldown" then
		for _, o in ipairs(r.options or {}) do
			if o.how == "hearth" then return ("your Hearthstone is on cooldown (ready in %s)"):format(L.Duration(o.cooldown)) end
		end
		return "your Hearthstone is on cooldown"
	end
	return nil
end

-- Chat lines for a Travel() result: the fastest way first, then the others, then what we don't know.
function L.TravelLines(r, mounted)
	local out = {}
	local function add(s) out[#out + 1] = s end
	if r.crossing and r.best then add("It's on another continent: I have no boat or zeppelin times, so only the hearthstone is timed.")
	elseif r.crossing then
		add(("It's on another continent and I can't time it: I have no boat or zeppelin times, and %s."):format(
			L.HearthWhyText(r) or "the hearthstone can't get you there"))
	elseif r.yards then add(("%d yards away in a straight line."):format(math.floor(r.yards + 0.5))) end
	if r.best then
		local faster = r.saves and r.saves >= 30 and (" (%s faster than going straight)"):format(L.Duration(r.saves)) or ""
		add(("Fastest: %s, %s%s."):format(L.Describe(r.best, mounted), L.About(r.best.seconds), faster))
	end
	for _, o in ipairs(r.options) do
		if o ~= r.best then
			local wait = o.how == "hearth" and o.cooldown > 0 and (" - your Hearthstone is ready in %s"):format(L.Duration(o.cooldown)) or ""
			add(("Or %s: %s%s."):format(L.Describe(o, mounted), L.About(o.seconds), wait))
		end
	end
	if r.hearthNoPos then add("Your Hearthstone's inn isn't placed yet: I learn the spot when you set it at an innkeeper, hearth there, or walk through it.") end
	if r.noFlights then add("No flight path known on that continent: open a flight map there once and I'll count the ones you have.") end
	return out
end

-- Worth one chat line when a new target appears: far, and a flight or the hearthstone saves enough
-- (or, on another continent, the hearthstone gets you there).
function L.WorthNudge(r)
	local T = L.TRAVEL
	if not (r and r.best) then return false end
	if r.crossing then return r.best.how == "hearth" end
	return (r.yards or 0) >= T.far and (r.saves or 0) >= T.save
end

-- Map position (0-1) -> continent, world x, y from a zone's corners { c, x1, y1, x2, y2 } (the world
-- positions of map 0,0 and 1,1; zone maps are axis-aligned). For the AI, which has no client.
function L.FromRect(r, x, y)
	return r.c, r.x1 + (r.x2 - r.x1) * y, r.y1 + (r.y2 - r.y1) * x
end

-- Game side -----------------------------------------------------------------------------------
local QD = function() return ns.QuestData end

-- The log's size as the client reports it: 40 on Forever (/rob selftest, 2026-12-13, build 71346).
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
	local undiscovered = {}
	if C_TaxiMap.GetTaxiNodesForMap then
		local ok2, all = pcall(C_TaxiMap.GetTaxiNodesForMap, mapID)
		for _, n in ipairs(ok2 and type(all) == "table" and all or {}) do undiscovered[n.nodeID] = n.isUndiscovered end
	end
	local nodes = {}
	for _, n in ipairs(list) do
		local p = n.position
		local x, y = p and (p.x or (p.GetXY and p:GetXY())), p and (p.y or (p.GetXY and select(2, p:GetXY())))
		if x and y then nodes[#nodes + 1] = { x = x, y = y, known = L.NodeKnown(n, undiscovered) } end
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
	local hearth, cd = GetBindLocation and GetBindLocation(), L.HearthCooldown()
	if hearth then
		ns.Print("Hearthstone: " .. hearth .. (cd == nil and " (not in your bags)" or cd > 0 and (", ready in " .. L.Duration(cd)) or ", ready"))
	end
end

-- Travel (game side) ---------------------------------------------------------------------------
-- The flight masters you know, with world positions.
function L.KnownNodes()
	local learned, out = Learned(), {}
	for _, m in ipairs(Masters()) do
		if learned[m.id] then
			local c, wx, wy = ns.Map.World(m.c[1], m.c[2] / 100, m.c[3] / 100)
			if c then out[#out + 1] = { id = m.id, n = m.n, c = c, x = wx, y = wy, map = m.c[1], mx = m.c[2], my = m.c[3] } end
		end
	end
	return out
end

-- Seconds of hearthstone cooldown left: 0 when ready, nil when it isn't in your bags.
function L.HearthCooldown()
	local T = L.TRAVEL
	if not (C_Item and C_Item.GetItemCount) or (C_Item.GetItemCount(T.hearthItem) or 0) < 1 then return nil end
	if not (C_Container and C_Container.GetItemCooldown) then return 0 end
	local ok, start, dur = pcall(C_Container.GetItemCooldown, T.hearthItem)
	if not (ok and type(start) == "number" and type(dur) == "number" and start > 0) then return 0 end
	local left = start + dur - GetTime()
	return left > 2 and left or 0 -- a second or two is the global cooldown
end

-- Where the hearthstone takes you: { n, c, x, y } in world yards, or { n } when we only know the
-- name (GetBindLocation, the client's own words: never parsed, only compared with other client
-- names). The spot is ours (ns.char.bind) and only counts while the name still matches.
function L.Bind()
	local name = GetBindLocation and GetBindLocation()
	if not name or name == "" then return nil end
	local b = ns.char.bind
	if type(b) == "table" and b.n == name and b.map and b.x then
		local c, wx, wy = ns.Map.World(b.map, b.x, b.y)
		if c then return { n = name, c = c, x = wx, y = wy, how = b.how, map = b.map, mx = b.x * 100, my = b.y * 100 } end
	end
	return { n = name }
end

local function RecordBind(how)
	local name = GetBindLocation and GetBindLocation()
	local map, x, y = ns.Map.PlayerPos()
	if not (name and name ~= "" and x) then return false end
	ns.char.bind = { n = name, map = map, x = x, y = y, how = how, at = time() }
	return true
end

local function Here()
	local m, x, y = ns.Map.PlayerPos()
	if not x then return nil end
	return ns.Map.World(m, x, y)
end

-- Ground speed for the planner: the mount speed we last read while you were mounted, else walking.
function L.GroundSpeed()
	local s = tonumber(ns.char.mountSpeed)
	if s and s > L.TRAVEL.walk then return s, true end
	return L.TRAVEL.walk, false
end

-- Read-only: while you ride (not on a flight), keep the run speed the client reports. That is your
-- mount's speed, so we never have to guess riding ranks by spell ID. UNCONFIRMED that Forever's
-- GetUnitSpeed reports the mounted speed as retail's does (in-game test T4).
local function WatchMount()
	if not (IsMounted and GetUnitSpeed and IsMounted()) then return end
	if UnitOnTaxi and UnitOnTaxi("player") then return end
	local _, run = GetUnitSpeed("player")
	if type(run) == "number" and run > L.TRAVEL.walk + 0.5 then
		ns.char.mountSpeed = math.min(L.TRAVEL.maxSpeed, math.floor(run * 10 + 0.5) / 10)
	end
end

-- Travel() from where you stand to a map point (x, y 0-1). nil when either position is unknown.
function L.PlanTo(mapID, x, y)
	local fc, fx, fy = Here()
	local tc, tx, ty = ns.Map.World(mapID, x, y)
	if not (fc and tc) then return nil end
	local speed, mounted = L.GroundSpeed()
	local r = L.Travel(fc, fx, fy, tc, tx, ty, { speed = speed, nodes = L.KnownNodes(), bind = L.Bind(), hearth = L.HearthCooldown() })
	r.mounted = mounted
	return r
end

function L.TravelReport()
	local t = ns.Arrow and ns.Arrow.GetTarget()
	if not (t and t.mapID and t.x) then ns.Print("Travel: the arrow has no target with a position right now.")
	else
		local r = L.PlanTo(t.mapID, t.x, t.y)
		if not r then ns.Print("Travel: no position here (inside an instance?). Try again outside.")
		else
			ns.Print(("Travel to |cffffd100%s|r:"):format(t.title or "the arrow's target"))
			for _, line in ipairs(L.TravelLines(r, r.mounted)) do ns.Print("  " .. line) end
		end
	end
	ns.Print(("Travel tips for far targets: %s (|cffffff00/rob travel on|off|r)."):format(ns.db.travelNudge == false and "off" or "on"))
end

local nudged, lastKey, tacc = {}, nil, 0
function L.TravelTick(elapsed)
	tacc = tacc + elapsed
	if tacc < L.EVERY then return end
	tacc = 0
	if not ns.char then return end
	WatchMount()
	-- walking through the inn's own subzone places a bind we only knew by name (approximate: the
	-- subzone can be a whole town). Both names are the client's, so this works in any language.
	local name = GetBindLocation and GetBindLocation()
	local b, sub = ns.char.bind, GetSubZoneText and GetSubZoneText()
	if name and name ~= "" and sub == name and (type(b) ~= "table" or b.n ~= name) then RecordBind("subzone") end
	if not ns.Active() or ns.db.travelNudge == false or InCombatLockdown() or UnitIsDeadOrGhost("player") then return end
	if UnitOnTaxi and UnitOnTaxi("player") then return end
	local t = ns.Arrow and ns.Arrow.GetTarget()
	if not (t and t.mapID and t.x) then return end
	local key = ("%d:%.3f:%.3f"):format(t.mapID, t.x, t.y)
	if key == lastKey then return end
	local r = L.PlanTo(t.mapID, t.x, t.y)
	if not r then return end -- no position yet: look again on the next tick
	lastKey = key
	if nudged[key] or not L.WorthNudge(r) then return end
	nudged[key] = true
	ns.Say(("Long way to |cffffd100%s|r. Fastest: %s, %s. |cffffff00/rob travel|r for more."):format(
		t.title or "your target", L.Describe(r.best, r.mounted), L.About(r.best.seconds)), "travel:" .. key)
end

-- set at an innkeeper: you're standing at the inn
ns:On("HEARTHSTONE_BOUND", function()
	C_Timer.After(1, ns.Guard("bind", function() RecordBind("innkeeper") end))
end)

-- after a hearth you stand at the inn: record it once the teleport is done (moved away from the
-- cast spot, or another continent), checked a few times and on the loading screen's end
local hearthFrom
local function AfterHearth()
	local h = hearthFrom
	if not h then return end
	local c, x, y = Here()
	if c and (c ~= h.c or Dist(x, y, h.x, h.y) > 200) then
		hearthFrom = nil
		RecordBind("hearth")
	elseif h.tries < 4 then
		h.tries = h.tries + 1
		C_Timer.After(5, ns.Guard("bind", AfterHearth))
	else
		hearthFrom = nil
	end
end
ns:On("UNIT_SPELLCAST_SUCCEEDED", function(_, unit, _, spellID)
	if unit ~= "player" or spellID ~= L.TRAVEL.hearthSpell then return end
	local c, x, y = Here()
	hearthFrom = { c = c, x = x or 0, y = y or 0, tries = 0 }
	C_Timer.After(5, ns.Guard("bind", AfterHearth))
end)
ns:On("PLAYER_ENTERING_WORLD", function() if hearthFrom then C_Timer.After(1, ns.Guard("bind", AfterHearth)) end end)

-- The world corners of every zone we know (cached: they don't change), so the AI can turn map
-- percent into yards. { { m, c, x1, y1, x2, y2 } }
local rects
function L.ZoneRects()
	if rects then return rects end
	local out = {}
	for id in pairs(ns.ZoneIDs or {}) do
		local c, x1, y1 = ns.Map.World(id, 0, 0)
		local c2, x2, y2 = ns.Map.World(id, 1, 1)
		if c and c == c2 then
			out[#out + 1] = { m = id, c = c, x1 = math.floor(x1 + 0.5), y1 = math.floor(y1 + 0.5), x2 = math.floor(x2 + 0.5), y2 = math.floor(y2 + 0.5) }
		end
	end
	table.sort(out, function(a, b) return a.m < b.m end)
	if out[1] then rects = out end
	return out
end

local function Round(v) return v and math.floor(v + 0.5) end

-- What the AI's travel_plan needs: where you are, the flight nodes you know, the inn and the
-- hearthstone's cooldown (as of this snapshot), your ground speed, and the zones' corners.
function L.TravelProfile()
	local nodes = {}
	for _, n in ipairs(L.KnownNodes()) do
		nodes[#nodes + 1] = { id = n.id, n = n.n, c = n.c, x = Round(n.x), y = Round(n.y), zone = ns.Map.Key(n.map), mx = n.mx, my = n.my }
	end
	local b = L.Bind()
	if b and b.x then b = { n = b.n, c = b.c, x = Round(b.x), y = Round(b.y), how = b.how, zone = ns.Map.Key(b.map), mx = b.mx, my = b.my } end
	local hc, hx, hy = Here()
	local cd = L.HearthCooldown()
	local speed, mounted = L.GroundSpeed()
	return { nodes = nodes, bind = b, hasHearth = cd ~= nil, hearthCooldown = cd and Round(cd), speed = speed, mounted = mounted,
		here = hc and { c = hc, x = Round(hx), y = Round(hy) } or nil, rects = L.ZoneRects(), at = time() }
end

-- for the snapshot (the AI)
function L.Profile()
	local a = L.Log()
	local known = {}
	for id in pairs(Learned()) do known[#known + 1] = id end
	table.sort(known)
	local ok, travel = pcall(L.TravelProfile)
	return { logMax = a.max, logFree = a.free, logDrop = a.drop, flightMasters = known, flightsSeeded = type(ns.char.flightsSeeded) == "table" and next(ns.char.flightsSeeded) ~= nil,
		travel = ok and travel or { error = tostring(travel) } }
end

ns:On("QUEST_ACCEPTED", function() C_Timer.After(1, function() ns.Safe("quest log", LogNudge) end) end)
ns:On("CG_READY", function() ns.OnTick("flights", L.Tick) ns.OnTick("travel", L.TravelTick) end)
