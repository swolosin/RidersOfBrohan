-- Where to go for a quest, for the arrow (Guide.lua). Our own data (RidersOfBrohan_Data) first;
-- Questie only as a fallback when our data addon isn't loaded. Same answers either way:
--   NearestForQuest(id)  -> best unfinished objective for your level and position; or nil + why:
--                           "dungeon" (needs a group) or "unknown" (our data has no place for it)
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
local function Compute(id)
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

-- Spot cache: DB.BestSpot rates every camp of every mob that counts, and the guide asks for every
-- quest in your log on each pick (2026-12-12: 20 quests = 20 BestSpot calls, over 1 MB of garbage per
-- pick, every few seconds while standing at a camp). An answer is kept per quest until something it
-- depends on changes: the quest data (CG_QUESTDATA_CHANGED: accept, turn-in, level up), which of its
-- objectives are done, your level, the /rob wrong list, or you moved CACHE_YARDS from where it was
-- worked out (camps are ordered by distance). Callers change the spots they get (kind, key, note), so
-- the cached ones are handed out as copies. (tested)
L.CACHE_YARDS = 40
local cache = {}
L.stats = { hits = 0, misses = 0 }
function L.ResetCache() cache = {} end
ns:On("CG_QUESTDATA_CHANGED", L.ResetCache)

-- which objectives are done, as one number (Pins.Progress is read once per frame anyway)
local function DoneSig(id)
	local p, sig = ns.Pins.Progress(id), 0
	for i, v in pairs(p.kills) do if v then sig = sig + 2 ^ i end end
	for item, v in pairs(p.items) do if v then sig = sig + item * 1024 end end
	return sig
end

local function Fresh(e, level, sig, wl)
	if e.level ~= level or e.sig ~= sig or e.wl ~= wl or e.wn ~= (wl and #wl or 0) or e.wlast ~= (wl and wl[#wl]) then return false end
	if not e.map then return ns.Map.PlayerPos() == nil end
	local d = ns.Map.FromPlayer(e.map, e.x, e.y)
	return d ~= nil and d <= L.CACHE_YARDS
end

local function Spots(id)
	local level, sig, wl = UnitLevel("player"), DoneSig(id), ns.db and ns.db.wrongSpots
	local e = cache[id]
	if e and Fresh(e, level, sig, wl) then
		L.stats.hits = L.stats.hits + 1
		return e.out, e.dropped
	end
	L.stats.misses = L.stats.misses + 1
	local out, dropped = Compute(id)
	local map, x, y = ns.Map.PlayerPos()
	cache[id] = { out = out, dropped = dropped, level = level, sig = sig, map = map, x = x, y = y,
		wl = wl, wn = wl and #wl or 0, wlast = wl and wl[#wl] }
	return out, dropped
end

local function Copy(s)
	local c = {}
	for k, v in pairs(s) do c[k] = v end
	return c
end

function L.ObjectiveSpots(id)
	local out = {}
	for i, s in ipairs((Spots(id))) do out[i] = Copy(s) end
	return out
end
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

-- anything left to kill or collect?
local function WorkLeft(id, q)
	local p = ns.Pins.Progress(id)
	for i in ipairs(q.k or {}) do if not p.kills[i] then return true end end
	for _, it in ipairs(q.it or {}) do if not p.items[it[1]] then return true end end
	return false
end

function L.NearestForQuest(id)
	if Ours() then
		local q = ns.QuestData.Quest(id)
		if not q then return nil, "unknown" end
		local errand = not q.k and not q.it -- nothing to kill or collect
		if q.im and not (errand and q.e ~= q.s) then return nil, "dungeon" end
		local spots, dropped = Spots(id)
		if #spots > 0 then return Copy(spots[1]) end
		if dropped > 0 then return nil, "unknown" end -- every spot left was marked wrong: no arrow beats a wrong one
		-- Only "talk to" / delivery quests have the turn-in NPC as their goal. Work we can't place, or an
		-- errand that ends where it started (go look at something), is never "back at the quest giver"
		-- (2026-12-12: Crime and Punishment, a Stockade quest, pointed at Millstipe).
		if (errand and q.e ~= nil and q.e == q.s) or (not errand and WorkLeft(id, q)) then return nil, "unknown" end
		return L.FinisherForQuest(id)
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
