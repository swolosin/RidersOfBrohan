-- RidersOfBrohan: the decision engine. Every couple of seconds it picks ONE goal and
-- points the arrow at it. Priority (leveling mode):
--   1. manual waypoint (/rob way, Questie "Set TomTom Target", ctrl-click map icon)
--   2. waypoints the AI left in Data\Plan.lua (with short detours for what's right next to you)
--   3. turn in a finished quest (nearest finisher)
--   4. progress an active quest (nearest objective)
--   5. pick up a nearby quest
--   6. travel to the next zone on the Forever leveling route
-- Gathering mode replaces 3-6 with the gathering helper.
local _, ns = ...

local Guide = { current = nil, manual = nil }
ns.Guide = Guide

local lastKey, lastPick = nil, 0
local availCache, availTime = nil, 0
local arrivedKey

local function Skipped(key)
	local until_ = key and ns.char.skipped[key]
	return until_ and until_ > time()
end

local function Where(t)
	if not (t and t.mapID and t.x) then return "" end
	return (" (%s %.0f, %.0f)"):format(ns.Map.Name(t.mapID) or "?", t.x * 100, t.y * 100)
end

local function DistOf(t)
	if not (t and t.mapID and t.x) then return nil end
	return (ns.Map.FromPlayer(t.mapID, t.x, t.y))
end

local function FirstObjective(q)
	for _, o in ipairs(q.objectives or {}) do
		if not o.done then return o.text end
	end
end

-- AI plan waypoints --------------------------------------------------------------
-- Step conditions (all optional):
--   done = questID  -> step finished when that quest is complete or gone from the log
--   turnin = questID -> step finished when that quest is gone from the log (turned in)
--   minLevel = n    -> step finished once you reach level n
--   pickup = questID or {ids} -> step finished once every quest is in your log (or already
--                     turned in) - you read and accept it yourself, the arrow waits for you
--   travel = true   -> pure travel stop: finishes when you arrive
-- Steps without a condition (older plans) also finish on arrival.
local function Flagged(id)
	return C_QuestLog and C_QuestLog.IsQuestFlaggedCompleted and C_QuestLog.IsQuestFlaggedCompleted(id)
end

-- Quests their giver turned out not to have for you (this session; see CheckOffer below)
local notOffered = {}
local turnedInAt = -60
function Guide.NotOffered(id) return notOffered[id] == true end
-- the pickup list is cached for 10 s, objective spots until you move; /rob wrong changes both
function Guide.InvalidateAvailable()
	availCache = nil
	if ns.QuestLoc and ns.QuestLoc.ResetCache then ns.QuestLoc.ResetCache() end
end

local function StepDone(w, inLog)
	if w.pickup then
		local ids = type(w.pickup) == "table" and w.pickup or { w.pickup }
		for _, id in ipairs(ids) do
			if not inLog[id] and not Flagged(id) and not notOffered[id] then return false end
		end
		return true
	end
	if w.done then
		local q = inLog[w.done]
		return (not q) or q.complete
	end
	if w.turnin then return not inLog[w.turnin] end
	if w.minLevel then return UnitLevel("player") >= w.minLevel end
	return false
end

local function NotesWaypoint()
	local notes = ns.Plan
	if not (notes and notes.waypoints and #notes.waypoints > 0) then return nil end
	if ns.char.notesVersion ~= notes.updated then ns.char.notesVersion, ns.char.noteIndex = notes.updated, 1 end
	local inLog = {}
	for _, q in ipairs(ns.State.Quests()) do inLog[q.id] = q end
	local i = ns.char.noteIndex or 1
	while notes.waypoints[i] and StepDone(notes.waypoints[i], inLog) do i = i + 1 end
	ns.char.noteIndex = i
	local w = notes.waypoints[i]
	if not w then return nil end
	local mapID = w.mapID or ns.Map.IdByName(w.zone)
	return {
		kind = "claude", key = "claude:" .. i, mapID = mapID, x = w.x and w.x / 100, y = w.y and w.y / 100,
		title = w.title or ("Plan step " .. i), note = w.note, radius = w.radius,
		conditional = (w.done or w.turnin or w.minLevel or w.pickup) and true or nil, -- travel/none: ends on arrival
		pickup = w.pickup and true or nil,
	}, ("AI plan, step %d/%d: %s%s%s"):format(i, #notes.waypoints, w.title or "", w.note and (" - " .. w.note) or "", w.zone and (" in " .. w.zone) or "")
end

-- Leveling --------------------------------------------------------------------------
-- Turn-ins and objectives compete on distance. A turn-in gets a bonus (it's pure XP),
-- but one on another continent / far zone no longer drags you across the world: it
-- waits until you pass by (2026-12-05: was sending a lvl 20 in Redridge to Ironforge).
local TURNIN_BONUS = 0.5
local FAR = 2500 -- yards; beyond this a turn-in is "later"

local function QuestGoal(quests, level)
	local best, bestScore, bestLine
	local unlocated -- finished quest we can't place (no Questie data): text-only fallback
	for _, q in ipairs(quests) do
		if q.complete and not Skipped("q" .. q.id) and not (ns.SkipQuests and ns.SkipQuests[q.id]) then
			local t = ns.QuestLoc.FinisherForQuest(q.id) or ns.QuestLoc.NearestForQuest(q.id)
			local d = DistOf(t)
			if not t then unlocated = unlocated or q end
			if d and d <= FAR then
				local score = d * TURNIN_BONUS
				if not bestScore or score < bestScore then
					best = t
					best.kind, best.key, best.title = "turnin", "q" .. q.id, "Turn in: " .. q.title
					best.note = t.npc and ("Talk to " .. t.npc) or "Return to the quest giver"
					local back = ns.QuestData.Ready() and ns.QuestData.db.DB.ReturnsHere(q.id, ns.QuestData.Who())
					if back and #back > 0 then best.note = best.note .. "\nIts next part sends you back to where you just were" end
					bestScore = score
					bestLine = ("|cff00ff00Quest complete:|r %s - turn in to %s%s"):format(q.title, t.npc or "the quest giver", Where(t))
				end
			end
		end
	end

	for _, q in ipairs(quests) do
		if not q.complete and not Skipped("q" .. q.id) and not (ns.SkipQuests and ns.SkipQuests[q.id]) then
			local t = ns.QuestLoc.NearestForQuest(q.id)
			local d = DistOf(t)
			-- quests well above your level are deprioritised, not ignored
			local penalty = (q.level and q.level > level + 2) and 3 or 1
			local score = (d or 40000) * penalty
			if not d or d > FAR then score = score + 100000 end -- other zone: only if nothing local
			if not bestScore or score < bestScore then
				local obj = FirstObjective(q)
				local spot = ns.QuestLoc.SpotText and ns.QuestLoc.SpotText(t)
				best = t or {}
				best.kind, best.key, best.title, best.questID = "quest", "q" .. q.id, q.title, q.id
				best.note = obj or ""
				if spot and t.lo then best.note = (obj and (obj .. "\n") or "") .. spot end
				bestScore = score
				bestLine = ("Work on |cffffd100%s|r: %s%s%s"):format(q.title, obj or "see quest log",
					spot and (" - " .. spot) or "", Where(t))
			end
		end
	end
	if not best and unlocated then
		return { kind = "turnin", key = "q" .. unlocated.id, title = "Turn in: " .. unlocated.title, note = "Return to the quest giver" },
			("|cff00ff00Quest complete:|r %s - return to the quest giver"):format(unlocated.title)
	end
	return best, bestLine
end

local function AvailableGoal(level)
	if GetTime() - availTime > 10 or not availCache then
		availCache, availTime = ns.QuestLoc.AvailableQuests(level, 80), GetTime()
	end
	local best, bestD
	for _, a in ipairs(availCache) do
		if not Skipped("a" .. a.questID) and not notOffered[a.questID] then
			local d = DistOf(a.target)
			if d and d < 1500 then
				local q = ns.QuestData.Quest(a.questID)
				local verdict, _, effort = "do", nil, 0
				if q then verdict, _, effort = ns.Opportunity.Judge(q, ns.Opportunity.Context(q)) end
				if verdict ~= "do" then d = d + 1500 end -- poor value: only when nothing better is around
				if effort ~= 99 and (not bestD or d < bestD) then best, bestD = a, d end
			end
		end
	end
	if not best then return nil end
	local t = best.target
	t.kind, t.key, t.title = "pickup", "a" .. best.questID, "Pick up: " .. (best.name or "quest")
	t.note = t.npc and ("From " .. t.npc) or nil
	return t, ("New quest nearby: |cffffd100%s|r from %s%s"):format(best.name or "?", t.npc or "?", Where(t))
end

local function RouteGoal(level)
	local faction = UnitFactionGroup("player")
	local _, race = UnitRace("player")
	local step = ns.GetRouteStep(faction, level)
	local pMap = ns.Map.PlayerPos()
	local zoneMap, zoneName = ns.Map.ZoneOf(pMap)
	local myCont = zoneMap and ns.Map.World(zoneMap, 0.5, 0.5)

	local choice
	for _, z in ipairs(step.zones) do
		if z == "@start" then z = ns.StartZones[race] or z end
		local id = ns.Map.IdByName(z)
		if z ~= zoneName and id then
			local c = ns.Map.World(id, 0.5, 0.5)
			if not myCont or c == myCont then choice = z break end
			choice = choice or z
		end
	end
	if not choice then
		return { kind = "info", key = "route:" .. step.min, title = "Explore " .. (zoneName or "this zone"), note = step.note },
			step.note .. " I can't find more quests nearby - check the quest givers in town."
	end
	local id = ns.Map.IdByName(choice)
	local hubName, hx, hy = ns.GetHub(choice, faction)
	local t = { kind = "travel", key = "travel:" .. choice, zoneName = choice, mapID = id,
		x = hx or (id and 0.5), y = hy or (id and 0.5), radius = 40,
		title = "Travel to " .. choice .. (hubName and (" - " .. hubName) or ""), note = step.note }
	return t, ("Route (%d-%d): head to |cffffd100%s|r%s. %s"):format(step.min, step.max, choice,
		hubName and (" - " .. hubName) or "", step.note)
end

-- Town batching (tested): before you walk out to an objective, pick up the quests given right here
-- whose work is at the same place, so you don't come back to town just to be sent out again.
-- Returns a pickup target or nil. BATCH_GIVER = yards to the giver, BATCH_TRIP = only for trips at
-- least this long (a camp next door isn't worth stopping for).
Guide.BATCH_GIVER, Guide.BATCH_TRIP = 200, 300
function Guide.BatchPickup(target)
	local QD = ns.QuestData
	if not (target and target.mapID and QD and QD.Ready()) then return nil end
	local trip = DistOf(target)
	if not trip or trip < Guide.BATCH_TRIP then return nil end
	local DB, who = QD.db.DB, QD.Who()
	local there = { map = target.mapID, x = target.x * 100, y = target.y * 100 }
	local best, bestD, bestG
	for _, id in ipairs(QD.Available()) do
		local q = QD.Quest(id)
		-- the giver's spot, or its next camp when the player marked that one wrong (/rob wrong)
		local g = q and q.sl and ns.QuestLoc.GiverForQuest(id)
		if g and not Skipped("a" .. id) and not notOffered[id] and not (ns.SkipQuests and ns.SkipQuests[id]) then
			local d = ns.Map.FromPlayer(g.mapID, g.x, g.y)
			if d and d <= Guide.BATCH_GIVER and (not bestD or d < bestD)
				and ns.Opportunity.Judge(q, ns.Opportunity.Context(q, true)) == "do"
				and DB.WorkableAt(q, who, there) then
				best, bestD, bestG = id, d, g
			end
		end
	end
	if not best then return nil end
	local q = QD.Quest(best)
	local n = q.s and QD.NPC(q.s)
	local t = { mapID = bestG.mapID, x = bestG.x, y = bestG.y, npc = n and n.n,
		kind = "pickup", key = "a" .. best, title = "Pick up: " .. q.n, note = "Its work is where you're headed next" }
	return t, ("Before you head out, pick up |cffffd100%s|r from %s%s - it's done at the same place as %s."):format(
		q.n, t.npc or "the quest giver", Where(t), target.title or "your next objective")
end

function Guide:Pick()
	if self.manual then
		return self.manual, ("Waypoint: %s%s"):format(self.manual.title or "", Where(self.manual))
	end
	local t, line = NotesWaypoint()
	if t then
		local dt, dline = ns.Opportunity.Detour(Skipped) -- something worth doing right next to you first
		if dt then return dt, dline end
		return t, line
	end
	if ns.char.mode == "gather" then return ns.Gathering.Goal() end

	local level = UnitLevel("player")
	local quests = ns.State.Quests()
	t, line = QuestGoal(quests, level)
	if t then
		if t.kind == "quest" then
			local bt, bline = Guide.BatchPickup(t)
			if bt then return bt, bline end
		end
		return t, line
	end
	t, line = AvailableGoal(level)
	if t then return t, line end
	return RouteGoal(level)
end

-- Where you are in the AI-written plan: active | finished | outleveled | none
function Guide:PlanStatus()
	local notes = ns.Plan
	local wps = notes and notes.waypoints
	if not (wps and #wps > 0) then return { status = "none", step = 0, total = 0 } end
	local inLog = {}
	for _, q in ipairs(ns.State.Quests()) do inLog[q.id] = q end
	local i = (ns.char.notesVersion == notes.updated and ns.char.noteIndex) or 1
	while wps[i] and StepDone(wps[i], inLog) do i = i + 1 end
	local st = { step = math.min(i, #wps), total = #wps, title = wps[i] and wps[i].title, updated = notes.updated }
	if not wps[i] then st.status = "finished"
	elseif notes.maxLevel and UnitLevel("player") > notes.maxLevel then st.status = "outleveled"
	else st.status = "active" end
	return st
end

local function NeedNewPlanText(st)
	local why = st.status == "outleveled" and "You've outleveled your plan." or "You've finished your plan."
	return why .. " Time for new quests: type |cffffff00/rob plan|r (companion app) - or |cffffff00/rob sync|r and ask your AI to |cffffff00plan my session|r."
end
Guide.NeedNewPlanText = NeedNewPlanText

local lastPos = {} -- where you stood at the last pick (map, x, y), for Guide.Tick

local function RecomputePass(self)
	local ps = self:PlanStatus()
	if (ps.status == "finished" or ps.status == "outleveled") and ns.char.planDoneSaid ~= ps.updated then
		ns.char.planDoneSaid = ps.updated
		ns.Print(NeedNewPlanText(ps))
	end
	local ok, t, line = xpcall(function() return self:Pick() end, ns.Traceback)
	if not ok then ns.Error("pick", t) return end
	self.current, self.line = t, line
	local key = t and (t.key or t.title)
	if key ~= lastKey then
		lastKey = key
		arrivedKey = nil
		-- announced before the arrow moves (SetTarget can say "X should be right here" at once); deduped,
		-- so a goal that comes back after a short detour isn't announced again within chatRepeat
		if line then ns.Say(line, "goal:" .. tostring(key)) end
		if t and t.title then ns.Banner(t.title) end
	end
	ns.Arrow.SetTarget(t)
	lastPick = GetTime()
	lastPos.map, lastPos.x, lastPos.y = ns.Map.PlayerPos()
end

-- One pick. The quest log is read once for the whole pass (State.Pass), not once per question.
function Guide:Recompute()
	if not ns.Active() then ns.Arrow.SetTarget(nil) self.current, self.line = nil, nil return end
	ns.State.Pass(RecomputePass, self)
end

function Guide:Announce(force)
	if self.line then ns.Say(self.line, "goal:" .. tostring(self.current and self.current.key), force) end
end

function Guide:Skip()
	local t = self.current
	if not t then return end
	if t.kind == "claude" then
		ns.char.noteIndex = (ns.char.noteIndex or 1) + 1
	elseif t == self.manual then
		self.manual = nil
	elseif t.key then
		ns.char.skipped[t.key] = time() + 300
		if t.extraID and (ns.char.extraQuests or {})[t.extraID] then ns.Opportunity.Drop(t.extraID) end
	end
	if t.nodeKey then ns.Gathering.MarkVisited(t) end
	ns.Print("Skipped: " .. (t.title or "?"))
	self:Recompute()
end

function Guide:Arrived(t)
	if arrivedKey == (t.key or t.title) then return end
	arrivedKey = t.key or t.title
	if t == self.manual then
		ns.Print("Arrived: " .. (t.title or "waypoint"))
		self.manual = nil
	elseif t.kind == "claude" then
		if t.conditional then
			-- you're in the area; the step ends when its quest condition is met
			ns.Say((t.pickup and "You're there - talk to the quest giver and accept when you're ready. " or "You're there. ")
				.. (t.note or t.title or ""), "here:" .. t.key)
			return
		end
		ns.char.noteIndex = (ns.char.noteIndex or 1) + 1
	elseif t.kind == "gather" then
		ns.Gathering.MarkVisited(t)
	elseif t.kind == "quest" then
		ns.Say("You're there. " .. (t.note ~= "" and t.note or "Check the quest objective."), "here:" .. t.key)
		return
	elseif t.kind == "turnin" or t.kind == "pickup" then
		-- once per NPC goal: the resting tick can re-arrive later than chatRepeat, so remember the last one
		local hk = "here:" .. (t.npc or t.key)
		if Guide.saidHere ~= hk then
			Guide.saidHere = hk
			ns.Say(("%s should be right here."):format(t.npc or "The NPC"), hk)
		end
		return
	end
	C_Timer.After(0.2, function() ns.Safe("arrived", Guide.Recompute, Guide) end)
end

function Guide:SetManual(t)
	t.kind, t.key = "manual", "manual:" .. tostring(t.title) .. tostring(t.x)
	self.manual = t
	self:Recompute()
end

function Guide:ClearManual()
	self.manual = nil
	self:Recompute()
end

-- The NPC is the truth -----------------------------------------------------------------------
-- You opened the giver's dialog and the quest the arrow wants isn't there (wrong data, a missing
-- prerequisite): say so once and move on instead of pointing at someone who can't help.
-- offered = set of quest IDs this NPC has for you; npcID = who you're talking to. (tested)
function Guide.CheckOffer(npcID, offered)
	local t = Guide.current
	if not (npcID and t and ns.QuestData.Ready()) then return end
	if GetTime() - turnedInAt < 5 then return end -- a follow-up can take a moment to show up
	local ids = {}
	if t.kind == "claude" then
		local w = ns.Plan and ns.Plan.waypoints and ns.Plan.waypoints[ns.char.noteIndex or 1]
		ids = w and w.pickup and (type(w.pickup) == "table" and w.pickup or { w.pickup }) or {}
	elseif t.kind == "pickup" then
		ids = { tonumber((t.key or ""):match("^a(%d+)$")) }
	end
	local inLog, names = ns.QuestData.InLog(), {}
	for _, id in ipairs(ids) do
		local q = ns.QuestData.Quest(id)
		if q and q.s == npcID and not offered[id] and not inLog[id] and not Flagged(id) and not notOffered[id] then
			notOffered[id] = true
			names[#names + 1] = q.n or tostring(id)
			ns.Log("not_offered", ("%s (%d): its listed giver doesn't offer it"):format(q.n or "?", id))
		end
	end
	if #names == 0 then return end
	ns.Print(("Not available here right now: |cffffd100%s|r. Moving on."):format(table.concat(names, ", ")))
	Guide:Recompute()
end

function Guide.NpcFromGUID(guid)
	if type(guid) ~= "string" or (issecretvalue and issecretvalue(guid)) then return nil end
	-- Creature-0-server-instance-zone-npcID-spawn. Forever scrambles the server and spawn
	-- fields, so split on "-" and read field 6 instead of matching digits.
	local kind, _, _, _, _, id = strsplit("-", guid)
	if kind ~= "Creature" and kind ~= "Vehicle" then return nil end
	return tonumber(id)
end

local function NpcID() return Guide.NpcFromGUID(UnitGUID("npc")) end

local listSeen = 0
ns:On("GOSSIP_SHOW", function()
	if not ns.Active() or not (C_GossipInfo and C_GossipInfo.GetAvailableQuests) then return end
	listSeen = GetTime()
	local offered = {}
	for _, q in ipairs(C_GossipInfo.GetAvailableQuests() or {}) do offered[q.questID] = true end
	Guide.CheckOffer(NpcID(), offered)
end)
ns:On("QUEST_GREETING", function()
	if not ns.Active() or not GetAvailableQuestInfo then return end
	listSeen = GetTime()
	local offered = {}
	for i = 1, (GetNumAvailableQuests and GetNumAvailableQuests() or 0) do
		local id = select(5, GetAvailableQuestInfo(i))
		if not id then return end -- can't tell which quests these are
		offered[id] = true
	end
	Guide.CheckOffer(NpcID(), offered)
end)
-- straight to an unfinished quest with no list first: it's the only thing this NPC has
ns:On("QUEST_PROGRESS", function()
	if ns.Active() and GetTime() - listSeen > 60 then Guide.CheckOffer(NpcID(), {}) end
end)
-- these can unlock quests
ns:On("QUEST_TURNED_IN", function() notOffered, turnedInAt = {}, GetTime() end)
ns:On("PLAYER_LEVEL_UP", function() notOffered = {} end)

-- Contextual coaching ------------------------------------------------------------------
local function ZoneAdvice()
	if not ns.Active() then return end
	local zone = ns.Map.CurrentZone()
	local z = ns.Zones[zone]
	if not z then return end
	local level = UnitLevel("player")
	if level < z.min - 2 then
		ns.Say(("%s is a %d-%d zone and you're %d - mobs here will be tough. Be careful."):format(zone, z.min, z.max, level), "zone:" .. zone)
	elseif level > z.max + 2 then
		ns.Say(("You've outleveled %s (%d-%d). Quests here give little XP now."):format(zone, z.min, z.max), "zone:" .. zone)
	end
end

-- The route note only when the route moves on (not every level); training is Trainer.lua's level-up line.
local function LevelAdvice(level)
	if not ns.Active() then return end
	local faction = UnitFactionGroup("player")
	local step = ns.GetRouteStep(faction, level)
	if ns.char.routeSaid ~= step.min then
		ns.char.routeSaid = step.min
		ns.Say(("|cffffd100Level %d!|r %s"):format(level, step.note), "lvl" .. level, true)
	end
	local ds = ns.DungeonsForLevel(level, faction)
	if #ds > 0 then
		local names = {}
		for _, d in ipairs(ds) do names[#names + 1] = d.name .. (d.new and " (new)" or "") end
		ns.Say("Good dungeon(s) for your level: " .. table.concat(names, ", ") .. ". Look for a group in /4 or LookingForGroup.", "dng" .. level, true)
	end
end

local function Periodic()
	if not ns.Active() then return end
	local free = ns.State.BagSpace()
	if free <= 2 then ns.Say(("Bags almost full (%d free) - vendor greys on your next town visit."):format(free), "bags") end
end

-- Wiring -----------------------------------------------------------------------------
local pendingRecompute = false
local function Soon()
	if pendingRecompute then return end
	pendingRecompute = true
	C_Timer.After(0.5, function() pendingRecompute = false ns.Safe("recompute", Guide.Recompute, Guide) end)
end

-- The 2-second check. Events (quest log, zone, level) recompute on their own through Soon, so this
-- only catches what changes without one: where you stand, and skips running out. Nothing to do while
-- the guide is off (one pick hides the arrow), in combat (PLAYER_REGEN_ENABLED catches up), or while
-- you stand still: then once every IDLE seconds. MOVED = yards that count as moving. (tested)
Guide.IDLE, Guide.MOVED, Guide.EVERY = 30, 10, 4
local function Moved()
	if not lastPos.map then return true end
	local d = ns.Map.FromPlayer(lastPos.map, lastPos.x, lastPos.y)
	return d == nil or d > Guide.MOVED
end
function Guide.Tick()
	if not ns.Active() then
		if Guide.current then Guide:Recompute() end
		return
	end
	if InCombatLockdown() then return end
	-- travel goals finish when you enter the zone
	local c = Guide.current
	if c and c.kind == "travel" and c.zoneName == ns.Map.CurrentZone() then Soon() return end
	local since = GetTime() - lastPick
	if since <= Guide.EVERY or (since < Guide.IDLE and not Moved()) then return end
	Guide:Recompute()
end

ns:On("CG_READY", function()
	C_Timer.NewTicker(2, ns.Guard("tick", Guide.Tick))
	C_Timer.NewTicker(30, function() ns.Safe("periodic", Periodic) end)
	C_Timer.After(3, function() ns.Safe("startup", function()
		local notes = ns.Plan
		if notes and notes.updated ~= ns.char.seenNotes then
			ns.char.seenNotes = notes.updated
			if notes.message then ns.Print("|cffc8a050AI:|r " .. notes.message) end
			for _, tip in ipairs(notes.tips or {}) do ns.Print("|cffc8a050AI tip:|r " .. tip) end
		end
		local rested, xpMax = GetXPExhaustion(), UnitXPMax("player")
		if rested and xpMax and xpMax > 0 then
			ns.Say(("Rested XP: %d%% of a level - kills give double XP until it runs out."):format(rested / xpMax * 100), "rested")
		end
		ZoneAdvice()
		Guide:Recompute()
	end) end)
	local api = _G.Questie and _G.Questie.API
	if api and api.RegisterOnReady then
		pcall(api.RegisterOnReady, function() availCache = nil Soon() end)
		if api.RegisterForQuestUpdates then pcall(api.RegisterForQuestUpdates, function() availCache = nil Soon() end) end
	end
end)

ns:On("QUEST_LOG_UPDATE", Soon)
ns:On("QUEST_TURNED_IN", function() availCache = nil Soon() end)
ns:On("QUEST_ACCEPTED", function() availCache = nil Soon() end)
ns:On("ZONE_CHANGED_NEW_AREA", function() availCache = nil C_Timer.After(2, ns.Guard("zone advice", ZoneAdvice)) Soon() end)
ns:On("PLAYER_LEVEL_UP", function(_, level) availCache = nil C_Timer.After(1, function() ns.Safe("level advice", LevelAdvice, level) end) Soon() end)
ns:On("SKILL_LINES_CHANGED", function() if ns.char.mode == "gather" then Soon() end end)
ns:On("PLAYER_REGEN_ENABLED", Soon) -- the tick rests in combat
