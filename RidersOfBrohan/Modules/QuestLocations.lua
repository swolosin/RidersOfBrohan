-- Where to go for a quest, for the arrow (Guide.lua). Our own data (RidersOfBrohan_Data) first;
-- Questie only as a fallback when our data addon isn't loaded. Same answers either way:
--   NearestForQuest(id)  -> best unfinished objective for your level and position, or nil
--   ObjectiveSpots(id)   -> every objective spot, best first (mob level, fit, elite on each)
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

-- Every place that can progress the quest's unfinished objectives, best first for YOUR level and
-- position (RidersOfBrohan_Data API: DB.BestSpot). Each target also carries the mob's level range,
-- how it plays for you (fit: gray/easy/even/hard/deadly), elite, and the kind (kill/drop/object).
-- Same mob, two camps, or two mobs that drop the item: the one at your level wins over a closer
-- camp 5 levels up (2026-12-12: the arrow sent a level-13 to 30+ mobs for Westfall Stew).
local function DistPct(map, x, y) return ns.Map.FromPlayer(map, x / 100, y / 100) end

function L.ObjectiveSpots(id)
	local QD, out = ns.QuestData, {}
	local q = QD.Quest(id)
	if not q then return out end
	local done = function(name) return ns.Pins.ObjectiveDone(id, name) end
	local _, spots = QD.db.DB.BestSpot(q, QD.Who(), DistPct, done)
	for _, s in ipairs(spots) do
		out[#out + 1] = { mapID = s.map, x = s.x / 100, y = s.y / 100, npc = s.name, lo = s.lo, hi = s.hi,
			fit = s.fit, est = s.est, elite = s.elite, spotKind = s.kind, size = s.size }
	end
	return out
end

-- "Fleshripper, level 13-14 (your level)" for the arrow note and chat line
local FIT_WORDS = { gray = "no XP", easy = "easy", even = "your level", hard = "tough", deadly = "too high for you" }
function L.SpotText(t)
	if not (t and t.npc) then return nil end
	local lv = t.lo and (t.hi and t.hi ~= t.lo and ("level %d-%d"):format(t.lo, t.hi) or ("level %d"):format(t.lo))
	if lv and t.est then lv = "about " .. lv end
	local words = {}
	if lv then words[#words + 1] = lv end
	if t.elite then words[#words + 1] = "elite" end
	if t.fit and FIT_WORDS[t.fit] then words[#words + 1] = FIT_WORDS[t.fit] end
	return #words > 0 and ("%s, %s"):format(t.npc, table.concat(words, ", ")) or t.npc
end

function L.NearestForQuest(id)
	if Ours() then
		local spots = L.ObjectiveSpots(id)
		if #spots > 0 then return spots[1] end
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
