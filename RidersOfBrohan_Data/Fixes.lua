-- RidersOfBrohan_Data: hand-made corrections, each checked against a source. Not generated: bake_db.py
-- and the import tools never touch this file. Loaded last, before API.lua. Add a line only with a
-- source and a date; mark it UNCONFIRMED until someone sees it in game (docs/QA/IN_GAME_TEST_PLAN.md).
local _, ns = ...
local t = ns.quests or {}
local function Fix(id, field, value) if t[id] then t[id][field] = value end end
local function AddNext(id, nextId)
	local q = t[id]
	if not q then return end
	q.nx = q.nx or {}
	for _, v in ipairs(q.nx) do if v == nextId then return end end
	q.nx[#q.nx + 1] = nextId
end

-- Forever follow-ups that EverlookDB lists without their first part, so the arrow offered them early.
-- Source: outof.games Forever database (game data 1.60.1), read 2026-12-12. UNCONFIRMED in game.
Fix(93464, "pre", { 1389 })            -- The Visiting Mage after Draenethyst Crystals (Magtoor, Swamp of Sorrows)
AddNext(1389, 93464)
Fix(95613, "pre", { 95603 })           -- Keeping the Light On after Bats in the Belfry (Sister Rowland, Riverglades)
AddNext(95603, 95613)
Fix(91688, "preAny", { 92449, 92591 }) -- To the Summit of Eternity after Blight No More or Final Death (Mount Hyjal);
                                       -- the source lists both; "any one" until someone checks in game
AddNext(92449, 91688)
AddNext(92591, 91688)
AddNext(95643, 95562)                  -- Indiscriminate Purge leads to 95562 (Riverglades)
AddNext(97074, 95511)                  -- Learning to Ride (Night Elf) leads to 95511

-- Names the live client uses (its own creature cache, build 71346; tools/check_cache.py finds these).
if ns.npcs and ns.npcs[14721] then ns.npcs[14721].n = "Field Marshal Stonebridge" end -- was Afrasiabi

-- Camping 101 (every profession, every starting area) needs any one "The Great Outdoors", not the
-- one in its own starting area: outof.games says "Finish one of" and lists all seven (read
-- 2026-12-12 for 96658 Camping 101: Cooking in Brill and 97904 Camping 101: Fishing in Durotar).
-- EverlookDB only kept the local one, so a player who camped in another starting area never got
-- the offer. The rule is applied to every "Camping 101:" quest; UNCONFIRMED in game beyond those two.
do
	local outdoors = {}
	for id, q in pairs(t) do
		if q.n == "The Great Outdoors" and q.cat == "Camping" then outdoors[#outdoors + 1] = id end
	end
	table.sort(outdoors)
	local isOutdoors = {}
	for _, id in ipairs(outdoors) do isOutdoors[id] = true end
	for _, q in pairs(t) do
		if type(q.n) == "string" and q.n:find("^Camping 101: ") and q.pre and #q.pre == 1 and isOutdoors[q.pre[1]] then
			q.pre, q.preAny = nil, outdoors
		end
	end
end
