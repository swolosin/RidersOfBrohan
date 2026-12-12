-- Where to go for a quest, for the arrow (Guide.lua). Our own data (RidersOfBrohan_Data) first;
-- Questie only as a fallback when our data addon isn't loaded. Same answers either way:
--   NearestForQuest(id)  -> best unfinished objective for your level and position, or nil
--   ObjectiveSpots(id)   -> every objective spot, best first (mob level, fit, elite on each)
--   FinisherForQuest(id) -> turn-in NPC
--   AvailableQuests(level, max) -> { questID, name, level, target } for quests you can pick up
-- target = { mapID, x, y (0-1), npc = name, locKind = "giver"|"turnin"|"objective", npcID }
-- Spots the player marked with /rob wrong (WrongSpots.lua: same quest and kind within 40 yards) are
-- left out here, in this one place, so the arrow, detours and batching all move to the next candidate.
local _, ns = ...
local L = {}
ns.QuestLoc = L

local function Ours() return ns.QuestData and ns.QuestData.Ready() end

function L.Ready() return Ours() or (ns.Questie and ns.Questie.Ready()) or false end
function L.Source() return Ours() and "RidersOfBrohan_Data" or (ns.Questie and ns.Questie.Ready() and "Questie") or "none" end

local function At(c, name, kind, npcID)
	if c and c[1] then return { mapID = c[1], x = c[2] / 100, y = c[3] / 100, npc = name, locKind = kind, npcID = npcID } end
end

-- true when the player reported this spot (c = { map, x, y } map percent) wrong for the quest and kind
local function Wrong(id, kind, map, x, y)
	return ns.WrongSpots ~= nil and ns.WrongSpots.Excluded(id, kind, map, x, y)
end
function L.Reported(id, kind, c) return c ~= nil and c[1] ~= nil and Wrong(id, kind, c[1], c[2], c[3]) end

-- Every place that can progress the quest's unfinished objectives, best first for YOUR level and
-- position (RidersOfBrohan_Data API: DB.BestSpot). Each target also carries the mob's level range,
-- how it plays for you (fit: gray/easy/even/hard/deadly), elite, and the kind (kill/drop/object).
-- Same mob, two camps, or two mobs that drop the item: the one at your level wins over a closer
-- camp 5 levels up (2026-12-12: the arrow sent a level-13 to 30+ mobs for Westfall Stew).
local function DistPct(map, x, y) return ns.Map.FromPlayer(map, x / 100, y / 100) end

-- The spots, and how many were left out because the player marked them wrong (/rob wrong).
local function Spots(id)
	local QD, out, dropped = ns.QuestData, {}, 0
	local q = QD.Quest(id)
	if not q then return out, 0 end
	local done = function(name) return ns.Pins.ObjectiveDone(id, name) end
	local _, spots = QD.db.DB.BestSpot(q, QD.Who(), DistPct, done)
	for _, s in ipairs(spots) do
		if Wrong(id, "objective", s.map, s.x, s.y) then
			dropped = dropped + 1
		else
			out[#out + 1] = { mapID = s.map, x = s.x / 100, y = s.y / 100, npc = s.name, lo = s.lo, hi = s.hi,
				fit = s.fit, est = s.est, elite = s.elite, spotKind = s.kind, size = s.size, locKind = "objective", npcID = s.npc }
		end
	end
	return out, dropped
end
function L.ObjectiveSpots(id) return (Spots(id)) end
function L.DroppedSpots(id) return select(2, Spots(id)) end

-- Where an NPC of quest `id` stands: the data's spot c, or, when the player marked that one wrong,
-- the nearest other camp of the same NPC (spawn clusters) they didn't mark. nil when none is left.
local function NpcSpot(id, kind, c, npcID)
	if not (c and c[1]) then return nil end
	local QD = ns.QuestData
	local n = npcID and QD.NPC(npcID)
	local name = n and n.n
	if not Wrong(id, kind, c[1], c[2], c[3]) then return At(c, name, kind, npcID) end
	local best = npcID and QD.db.DB.NextCamp(npcID, function(m, x, y) return Wrong(id, kind, m, x, y) end, DistPct)
	return best and At(best, name, kind, npcID) or nil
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

-- The Questie fallback's answer, minus a spot the player marked wrong (no arrow beats a wrong one)
local function Unmarked(id, kind, t)
	if t and t.mapID and t.x and t.y and Wrong(id, kind, t.mapID, t.x * 100, t.y * 100) then return nil end
	return t
end

function L.NearestForQuest(id)
	if Ours() then
		local spots, dropped = Spots(id)
		if #spots > 0 then return spots[1] end
		if dropped > 0 then return nil end -- every spot left was marked wrong: no arrow beats a wrong one
		return L.FinisherForQuest(id) -- "talk to" / delivery quests: the destination is the objective
	end
	return Unmarked(id, "objective", ns.Questie and ns.Questie.NearestForQuest(id))
end

function L.FinisherForQuest(id)
	if Ours() then
		local q = ns.QuestData.Quest(id)
		return q and NpcSpot(id, "turnin", q.el, q.e)
	end
	return Unmarked(id, "turnin", ns.Questie and ns.Questie.FinisherForQuest(id))
end

-- The quest giver's spot (our data only), minus spots marked wrong. nil when unknown or all marked.
function L.GiverForQuest(id)
	local q = Ours() and ns.QuestData.Quest(id)
	return q and NpcSpot(id, "giver", q.sl, q.s) or nil
end

function L.AvailableQuests(level, maxCount)
	if not Ours() then return ns.Questie and ns.Questie.AvailableQuests(level, maxCount) or {} end
	local QD, out = ns.QuestData, {}
	for _, id in ipairs(QD.Available()) do
		local q = QD.Quest(id)
		-- skip gray quests (little XP) and dungeon quests
		local target = q and q.sl and not q.im and (not q.l or q.l >= level - 5) and L.GiverForQuest(id)
		if target then
			out[#out + 1] = { questID = id, name = q.n, level = q.l or 0, target = target }
			if maxCount and #out >= maxCount then break end
		end
	end
	return out
end
