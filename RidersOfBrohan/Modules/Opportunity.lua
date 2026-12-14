-- Extra quests: the plan decides what's worth doing; this only catches good quests it missed.
-- It never asks and never interrupts. Every few seconds, out of combat, it looks at quest givers
-- next to you and quietly adds a quest to the route when BOTH are true:
--   * the XP is worth the work (O.Judge says "do")
--   * it's on your way: objective and turn-in are near a stop you still have in the plan
-- Added quests get map pins, and the arrow takes the short detour (O.Detour, used by Guide.lua).
-- One chat line per town says what was added. Anything else is ignored in silence.
-- /rob skip drops an added quest for good; /rob extras off turns the whole thing off.
local _, ns = ...
local O = {}
ns.Opportunity = O

O.GIVER, O.EVERY = 80, 4      -- yards to a quest giver; seconds between checks
O.ROUTE = 400                 -- yards from a remaining plan stop that still count as "on your way"
O.HANDIN, O.WORK, O.STAY = 60, 150, 250 -- detour distances: hand in, start an objective, stay on it

-- Pure judgement (tested) -----------------------------------------------------------------
-- q = quest record; ctx = { level, xpMax, turninNear (bool), dropChance (avg 0-1 or nil),
--   kind (DB.QuestKind: "dungeon"/"group"/"kill"/...), completionist (bool), minPct,
--   spot (DB.BestSpot for this character: { fit, hi, ... } or nil) }
-- returns verdict, reason, effort (rough number of kills/loots; 99 = not solo now). Verdicts:
--   "do"    worth doing now
--   "skip"  not worth the time (gray, or too little XP for the work)
--   "later" too high for now: the reason says the level to come back at
--   "group" a dungeon quest or one that goes through elites: do it with a group
-- Only "do" is ever routed to; the others are explained, never silently dropped.
O.LATER, O.GRAY = 4, 6 -- levels above you that are "later"; levels below you that are gray
function O.Judge(q, ctx)
	local level, xp = ctx.level or 1, q.xp or 0
	if q.im or ctx.kind == "dungeon" then return "group", "it's a dungeon quest - take it when you run the dungeon with a group", 99 end
	if q.l and q.l - level >= O.LATER then
		return "later", ("it's level %d - come back at level %d"):format(q.l, q.l - 2), 99
	end
	-- every place to do it is 4+ levels above you (ctx.spot = the best spot, DB.BestSpot)
	local sp = ctx.spot
	if sp and sp.fit == "deadly" and sp.hi then
		return "later", ("its mobs are level %d - come back at level %d"):format(sp.hi, sp.hi - 2), 99
	end
	if ctx.kind == "group" and not (q.l and level - q.l >= 3) then
		return "group", "it goes through elite mobs - bring a group, or come back a few levels higher", 99
	end
	if q.l and level - q.l >= O.GRAY then return "skip", "it's far below your level - almost no XP", 99 end
	local effort = 0
	for _, k in ipairs(q.k or {}) do effort = effort + (k[2] or 1) end
	for _, it in ipairs(q.it or {}) do effort = effort + (it[2] or 1) / math.max(ctx.dropChance or 0.5, 0.15) end
	local pct = ctx.xpMax and ctx.xpMax > 0 and (xp / ctx.xpMax * 100) or 0
	local minPct = ctx.minPct or 4
	local xpText = xp > 0 and ("%d XP, %.0f%% of a level"):format(xp, pct) or "no XP listed"
	if effort == 0 and pct > 0 then return "do", xpText .. " for just talking to someone - easy win", effort end
	-- Completionist (default): a quest at your level that starts and ends where you are is part of
	-- clearing the zone, and Forever zones are tuned to be done nearly whole.
	if ctx.completionist and ctx.turninNear and q.l and math.abs(q.l - level) <= 2 and effort <= 40 then
		return "do", xpText .. " - part of finishing this area", effort
	end
	if not ctx.turninNear and pct < minPct * 2 then
		return "skip", xpText .. ", but the turn-in is far off your route", effort
	end
	if pct >= minPct * 2 then return "do", xpText .. " - well worth the detour", effort end
	if pct >= minPct and effort <= 12 then return "do", xpText .. (" for about %d kills/loots - quick"):format(math.ceil(effort)), effort end
	return "skip", xpText .. (" for about %d kills/loots - too much work for the return"):format(math.ceil(effort)), effort
end

-- The route ----------------------------------------------------------------------------------
-- remaining plan stops as { mapID, x, y (0-1) }; nil without an active plan
function O.Stops()
	local ps = ns.Guide:PlanStatus()
	if ps.status ~= "active" then return nil end
	local out, wps = {}, ns.Plan.waypoints
	for i = ps.step, #wps do
		local w = wps[i]
		if w.x and w.y then out[#out + 1] = { mapID = w.mapID or ns.Map.IdByName(w.zone), x = w.x / 100, y = w.y / 100 } end
	end
	return out
end

local function Near(a, b)
	local ac, ax, ay = ns.Map.World(a.mapID, a.x, a.y)
	local bc, bx, by = ns.Map.World(b.mapID, b.x, b.y)
	return ac ~= nil and ac == bc and (ns.Map.Vector(ax, ay, bx, by)) <= O.ROUTE
end

-- Is this place near any stop? (tested)
function O.OnRoute(spot, stops)
	if not (spot and spot.mapID and spot.x) then return false end
	for _, s in ipairs(stops) do if s.mapID and Near(spot, s) then return true end end
	return false
end

-- Objective (if it has one) and turn-in both on the way?
function O.Fits(id, stops)
	if not O.OnRoute(ns.QuestLoc.FinisherForQuest(id), stops) then return false end
	local q = ns.QuestData.Quest(id)
	if not q then return false end
	-- nothing to kill or collect: a delivery if it ends at someone else; back to the giver = hidden work
	if not q.k and not q.it then return q.e ~= nil and q.e ~= q.s end
	for _, spot in ipairs(ns.QuestLoc.ObjectiveSpots(id)) do
		if O.OnRoute(spot, stops) then return true end
	end
	return false -- elsewhere, or we don't know where: not our call to add it
end

local function AvgDrop(q)
	local QD, total, n = ns.QuestData, 0, 0
	for _, it in ipairs(q.it or {}) do
		local item = QD.Item(it[1])
		local d = item and item.d and item.d[1]
		if d and d[2] then total, n = total + d[2], n + 1 end
	end
	return n > 0 and total / n or nil
end

-- DB.BestSpot with no position depends only on the quest and your level, and the guide judges up to
-- 80 nearby quests per pick: kept per quest until your level or the quest data changes. Read only.
local spotOf, spotLevel = {}, nil
ns:On("CG_QUESTDATA_CHANGED", function() spotOf = {} end)
local function LevelSpot(DB, q)
	local level = UnitLevel("player")
	if level ~= spotLevel then spotOf, spotLevel = {}, level end
	local spot = spotOf[q]
	if spot == nil then
		spot = DB.BestSpot(q, ns.QuestData.Who()) or false
		spotOf[q] = spot
	end
	return spot or nil
end

function O.Context(q, turninNear)
	if turninNear == nil and q.el then
		local d = ns.Map.FromPlayer(q.el[1], q.el[2] / 100, q.el[3] / 100)
		turninNear = d ~= nil and d < 900
	end
	local DB = ns.QuestData.db and ns.QuestData.db.DB
	local spot = DB and DB.BestSpot and (q.k or q.it) and LevelSpot(DB, q) or nil
	return { level = UnitLevel("player"), xpMax = UnitXPMax("player"), turninNear = turninNear, dropChance = AvgDrop(q),
		minPct = ns.Focus.MinXpPct(), kind = DB and DB.QuestKind and DB.QuestKind(q) or nil,
		completionist = ns.db.completionist ~= false, spot = spot }
end

-- Good, on-route quests from givers around you that the plan doesn't have: list of { id, q }
function O.Find()
	local QD, out = ns.QuestData, {}
	if not (QD and QD.Ready()) then return out end
	local stops = O.Stops()
	if not stops or #stops == 0 then return out end -- no plan: the guide already walks you quest to quest
	local plan, dropped = ns.Focus.PlanQuests(), ns.char.oppSkip or {}
	for _, id in ipairs(QD.Available()) do
		local q = QD.Quest(id)
		if q and q.sl and not plan[id] and not dropped[id] and not ns.Guide.NotOffered(id) and not (ns.SkipQuests and ns.SkipQuests[id]) then
			local d = ns.Map.FromPlayer(q.sl[1], q.sl[2] / 100, q.sl[3] / 100)
			if d and d <= O.GIVER and O.Judge(q, O.Context(q, true)) == "do" and O.Fits(id, stops) then
				out[#out + 1] = { id = id, q = q }
			end
		end
	end
	return out
end

-- Extras already added but not picked up yet: they will take log slots too, so Add counts them
-- against the free room (otherwise every tick would add a full room's worth again).
function O.Pending()
	local extra = ns.char and ns.char.extraQuests
	if not extra then return 0 end
	local done, n = ns.QuestData and ns.QuestData.Ready() and ns.QuestData.Completed() or {}, 0
	for id in pairs(extra) do
		if not done[id] and not C_QuestLog.GetLogIndexForQuestID(id) and not ns.Guide.NotOffered(id) then n = n + 1 end
	end
	return n
end

function O.Add(list)
	if #list == 0 then return end
	-- a nearly full quest log: extras would crowd out the plan's own quests. Add only as many as fit
	-- above the log warning margin (Logistics.Room), the most XP first.
	local room = (ns.Logistics and ns.Logistics.Room() or math.huge) - O.Pending()
	if room <= 0 then return end
	if #list > room then
		table.sort(list, function(a, b) return (a.q.xp or 0) > (b.q.xp or 0) end)
	end
	ns.char.extraQuests = ns.char.extraQuests or {}
	local names = {}
	for i, e in ipairs(list) do
		if i > room then break end
		ns.char.extraQuests[e.id] = true
		names[#names + 1] = e.q.n or "?"
		local _, reason = O.Judge(e.q, O.Context(e.q, true))
		ns.Log("extra_quest", ("Added %s (%d) to the route: %s"):format(e.q.n or "?", e.id, reason))
	end
	ns.Print(("On your way, added to your route: |cffffd100%s|r"):format(table.concat(names, ", ")))
	if ns.Pins and ns.Pins.Refresh then ns.Pins.Refresh() end
	ns.Guide:Recompute()
end

-- /rob skip on an added quest: never again
function O.Drop(id)
	if ns.char.extraQuests then ns.char.extraQuests[id] = nil end
	ns.char.oppSkip = ns.char.oppSkip or {}
	ns.char.oppSkip[id] = true
	ns.Log("extra_dropped", ("Player skipped added quest %d"):format(id))
	if ns.Pins and ns.Pins.Refresh then ns.Pins.Refresh() end
end

-- Short detours from the plan ----------------------------------------------------------------
-- 1. a finished quest whose turn-in is right here  2. an added quest's giver right here
-- 3. an added quest's objective close by (you stay on it until it's done or you walk away)
local function DistOf(t) return t and t.mapID and t.x and (ns.Map.FromPlayer(t.mapID, t.x, t.y)) or nil end

function O.Detour(skipped)
	if not ns.Focus.Extras() or not (ns.QuestData and ns.QuestData.Ready()) then return nil end
	local best, bestD
	local function Offer(t, d, limit, kind, id, title, note)
		if not d or d > limit or (bestD and d >= bestD) then return end
		best, bestD = t, d
		t.kind, t.key, t.title, t.note, t.extraID = kind, (kind == "pickup" and "a" or "q") .. id, title, note, id
	end
	local extra, inLog = ns.char.extraQuests or {}, {}
	for _, q in ipairs(ns.State.Quests()) do
		inLog[q.id] = true
		if not skipped("q" .. q.id) and not (ns.SkipQuests and ns.SkipQuests[q.id]) then
			if q.complete then
				local t = ns.QuestLoc.FinisherForQuest(q.id)
				Offer(t, DistOf(t), O.HANDIN, "turnin", q.id, "Turn in: " .. q.title, t and t.npc and ("Talk to " .. t.npc) or "Return to the quest giver")
			elseif extra[q.id] then
				local t = ns.QuestLoc.NearestForQuest(q.id)
				local on = ns.Guide.current and ns.Guide.current.key == "q" .. q.id
				Offer(t, DistOf(t), on and O.STAY or O.WORK, "quest", q.id, q.title, "On your way")
			end
		end
	end
	local done = ns.QuestData.Completed()
	for id in pairs(extra) do
		local q = not inLog[id] and not done[id] and not skipped("a" .. id) and ns.QuestData.Quest(id)
		local g = q and q.sl and not ns.QuestData.FromItem(q) and not ns.Guide.NotOffered(id) and ns.QuestLoc.GiverForQuest(id)
		if g then -- the giver's spot, or its next camp when that one was marked wrong (/rob wrong)
			local npc = q.s and ns.QuestData.NPC(q.s)
			local t = { mapID = g.mapID, x = g.x, y = g.y, npc = npc and npc.n }
			Offer(t, DistOf(t), O.GIVER, "pickup", id, "Pick up: " .. (q.n or "quest"), npc and npc.n and ("From " .. npc.n) or nil)
		end
	end
	if not best then return nil end
	return best, ("On your way: |cffffd100%s|r%s"):format(best.title, best.npc and (" - " .. best.npc) or "")
end

local acc = 0
function O.Tick(elapsed)
	acc = acc + elapsed
	if acc < O.EVERY then return end
	acc = 0
	if not ns.Active() or InCombatLockdown() or UnitIsDeadOrGhost("player") or not ns.Focus.Extras() then return end
	O.Add(O.Find())
end

ns:On("CG_READY", function() ns.OnTick("extras", O.Tick) end)
