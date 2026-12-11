-- RidersOfBrohan: optional bridge to Questie (Forever edition).
-- Questie ships a full quest database with NPC / object spawn coordinates. When it
-- is loaded we use its internal modules (read-only) to find the nearest objective,
-- turn-in NPC, or available quest giver. Everything is pcall-guarded: if Questie
-- changes its internals the guide falls back to route hubs instead of erroring.
local _, ns = ...

local Q = {}
ns.Questie = Q

local function Mod(name)
	local loader = _G.QuestieLoader
	if not (loader and loader.ImportModule) then return nil end
	local ok, m = pcall(loader.ImportModule, loader, name)
	if ok then return m end
end

function Q.Ready()
	local api = _G.Questie and _G.Questie.API
	return (api and api.isReady) and true or false
end

-- Questie spawn (areaId, x%, y%) -> our target table
local function ToTarget(spawn, areaId, name, extra)
	if not (spawn and areaId) then return nil end
	local ZoneDB = Mod("ZoneDB")
	if not (ZoneDB and ZoneDB.GetUiMapIdByAreaId) then return nil end
	local ok, uiMapId = pcall(ZoneDB.GetUiMapIdByAreaId, ZoneDB, areaId)
	if not ok or not uiMapId then return nil end
	local t = { mapID = uiMapId, x = spawn[1] / 100, y = spawn[2] / 100, npc = name }
	for k, v in pairs(extra or {}) do t[k] = v end
	return t
end

-- QuestieDB.GetQuest returns Questie's cached quest object; for quests in the log
-- Questie has already populated Objectives[].spawnList on that same object.
-- (Don't use TrackerData/TrackerMapEligibility.Refresh*: they mutate Questie's tracker.)
local function GetQuest(questID)
	local DB = Mod("QuestieDB")
	if DB and DB.GetQuest then
		local ok, quest = pcall(DB.GetQuest, questID)
		if ok then return quest end
	end
end

-- Nearest place to progress a quest already in the log (objective or turn-in)
function Q.NearestForQuest(questID)
	if not Q.Ready() then return nil end
	local DU = Mod("DistanceUtils")
	local quest = GetQuest(questID)
	if not (DU and DU.GetNearestSpawnForQuest and quest) then return nil end
	local ok, spawn, zone, name = pcall(DU.GetNearestSpawnForQuest, quest)
	if not ok then ns.Debug("Questie nearest failed: " .. tostring(spawn)) return nil end
	return ToTarget(spawn, zone, name)
end

-- Nearest turn-in NPC/object for a quest
function Q.FinisherForQuest(questID)
	if not Q.Ready() then return nil end
	local DU = Mod("DistanceUtils")
	local quest = GetQuest(questID)
	if not (DU and DU.GetNearestFinisherOrStarter and quest and quest.Finisher) then return nil end
	local ok, spawn, zone, name = pcall(DU.GetNearestFinisherOrStarter, quest.Finisher)
	if ok then return ToTarget(spawn, zone, name) end
end

-- Available quests (Questie's own list, respects its filters). Returns a list of
-- { questID, name, level, target } ; caller picks the nearest.
function Q.AvailableQuests(playerLevel, maxCount)
	if not Q.Ready() then return {} end
	local AQ, DB, DU = Mod("AvailableQuests"), Mod("QuestieDB"), Mod("DistanceUtils")
	local set = AQ and AQ.__availableQuests
	if not (set and DB and DB.GetQuest and DU and DU.GetNearestFinisherOrStarter) then return {} end
	local out, n = {}, 0
	for questID in pairs(set) do
		local ok, quest = pcall(DB.GetQuest, questID)
		if ok and quest and quest.Starts then
			local lvl = quest.level or 0
			-- skip grey quests (little XP) unless they're the only thing around
			if lvl <= 0 or lvl >= playerLevel - 5 then
				local ok2, spawn, zone, name = pcall(DU.GetNearestFinisherOrStarter, quest.Starts)
				local t = ok2 and ToTarget(spawn, zone, name)
				if t then
					out[#out + 1] = { questID = questID, name = quest.name, level = lvl, target = t }
					n = n + 1
					if maxCount and n >= maxCount then break end
				end
			end
		end
	end
	return out
end

-- TomTom stand-in ---------------------------------------------------------------------
-- Questie (and many other addons) offer "Set TomTom Target" when a global TomTom
-- exists. If the real TomTom isn't installed we provide a tiny compatible object
-- so those buttons and ctrl-clicks on Questie map icons drive our arrow instead.
local shim = { _claudeGuide = true }
function shim:AddWaypoint(mapID, x, y, opts)
	local title = type(opts) == "table" and opts.title or "Waypoint"
	ns.Guide:SetManual({ mapID = mapID, x = x, y = y, title = title, note = "from " .. tostring(opts and opts.from or "map") })
	return shim._token
end
function shim:RemoveWaypoint() end
function shim:ClearWaypoint() ns.Guide:ClearManual() end
shim._token = {}

ns:On("CG_READY", function()
	if ns.db.tomtomShim and _G.TomTom == nil then
		_G.TomTom = shim
		ns.Debug("TomTom shim installed")
	end
end)
