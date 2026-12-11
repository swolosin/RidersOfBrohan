-- Where to go for a quest, for the arrow (Guide.lua). Our own data (RidersOfBrohan_Data) first;
-- Questie only as a fallback when our data addon isn't loaded. Same answers either way:
--   NearestForQuest(id)  -> nearest unfinished objective (mob camp, drop mob, object) or nil
--   FinisherForQuest(id) -> turn-in NPC
--   AvailableQuests(level, max) -> { questID, name, level, target } for quests you can pick up
-- target = { mapID, x, y (0-1), npc = name }
local _, ns = ...
local L = {}
ns.QuestLoc = L

local function Ours() return ns.QuestData and ns.QuestData.Ready() end

function L.Ready() return Ours() or (ns.Questie and ns.Questie.Ready()) or false end
function L.Source() return Ours() and "RidersOfBrohan_Data" or (ns.Questie and ns.Questie.Ready() and "Questie") or "none" end

local function At(c, name)
	if c and c[1] then return { mapID = c[1], x = c[2] / 100, y = c[3] / 100, npc = name } end
end

-- every place that can progress the quest's unfinished objectives
function L.ObjectiveSpots(id)
	local QD, out = ns.QuestData, {}
	local q = QD.Quest(id)
	if not q then return out end
	for _, k in ipairs(q.k or {}) do
		local n = QD.NPC(k[1])
		if n and not ns.Pins.ObjectiveDone(id, n.n) then out[#out + 1] = At(n.c, n.n) end
	end
	for _, it in ipairs(q.it or {}) do
		local item = QD.Item(it[1])
		if item and not ns.Pins.ObjectiveDone(id, item.n) then
			for i, d in ipairs(item.d or {}) do
				if i > 3 then break end
				local n = QD.NPC(d[1])
				if n then out[#out + 1] = At(n.c, n.n) end
			end
			for _, o in ipairs(item.o or {}) do
				out[#out + 1] = { mapID = o.m, x = o.x / 100, y = o.y / 100, npc = o.n }
			end
		end
	end
	return out
end

local function Nearest(list)
	local best, bestD
	for _, t in ipairs(list) do
		local d = ns.Map.FromPlayer(t.mapID, t.x, t.y)
		if d and (not bestD or d < bestD) then best, bestD = t, d end
	end
	return best or list[1]
end

function L.NearestForQuest(id)
	if Ours() then
		local spots = L.ObjectiveSpots(id)
		if #spots > 0 then return Nearest(spots) end
		return L.FinisherForQuest(id) -- "talk to" / delivery quests: the destination is the objective
	end
	return ns.Questie and ns.Questie.NearestForQuest(id)
end

function L.FinisherForQuest(id)
	if Ours() then
		local q = ns.QuestData.Quest(id)
		local n = q and q.e and ns.QuestData.NPC(q.e)
		return q and At(q.el, n and n.n)
	end
	return ns.Questie and ns.Questie.FinisherForQuest(id)
end

function L.AvailableQuests(level, maxCount)
	if not Ours() then return ns.Questie and ns.Questie.AvailableQuests(level, maxCount) or {} end
	local QD, out = ns.QuestData, {}
	for _, id in ipairs(QD.Available()) do
		local q = QD.Quest(id)
		-- skip gray quests (little XP) and dungeon quests
		if q and q.sl and not q.im and (not q.l or q.l >= level - 5) then
			local n = q.s and QD.NPC(q.s)
			out[#out + 1] = { questID = id, name = q.n, level = q.l or 0, target = At(q.sl, n and n.n) }
			if maxCount and #out >= maxCount then break end
		end
	end
	return out
end
