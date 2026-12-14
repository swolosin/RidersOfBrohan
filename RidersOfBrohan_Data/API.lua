-- Lookups over the baked data. Pure functions on plain tables so they run in tests too.
--   ns.DB.Eligible(q, who)   -> true / false, reason
--   ns.DB.Available(who, completed, inLog) -> list of quest ids the character can pick up now
--   ns.DB.Where(npcId)       -> map, x, y (densest camp or fixed spot)
-- who = { class = "PRIEST", race = "Human", faction = "A", level = 23 }
local _, ns = ...
local DB = {}
ns.DB = DB
-- shared with the guide addon when both are loaded
if RidersOfBrohan_RegisterDB then RidersOfBrohan_RegisterDB(ns) end
ROBDB = ns

local function Has(list, v)
	if not list then return true end
	for _, x in ipairs(list) do if x == v then return true end end
	return false
end

function DB.Eligible(q, who)
	if q.f and q.f ~= who.faction then return false, "faction" end
	if q.c and not Has(q.c, who.class) then return false, "class" end
	if q.ra and who.race and not Has(q.ra, who.race) then return false, "race" end
	if q.ev then return false, "event" end
	return true
end

-- prerequisites: Forever data lists the previous quest(s) in a chain; all must be done
-- pre = all of these turned in; preAny = any one of them (breadcrumbs, race variants). Returns
-- false and a quest that would unlock it.
function DB.PrereqsDone(q, completed)
	for _, p in ipairs(q.pre or {}) do
		if not completed[p] then return false, p end
	end
	if q.preAny and q.preAny[1] then
		for _, p in ipairs(q.preAny) do
			if completed[p] then return true end
		end
		return false, q.preAny[1]
	end
	return true
end

-- Pick-one quests (ex): once one of the group is turned in or taken, the game won't offer the rest.
function DB.LockedOut(q, completed, inLog)
	for _, p in ipairs(q.ex or {}) do
		if completed[p] or (inLog and inLog[p]) then return true, p end
	end
	return false
end

-- Quests you start from a looted item: the listed "giver" is only where you hand them in.
-- (An item the NPC gives you with the quest has no drop source.) Returns itemID, drops or nil.
function DB.StartItem(q)
	local it = q and q.si and ns.items and ns.items[q.si]
	if it and it.d and it.d[1] then return q.si, it.d end
end

function DB.Available(who, completed, inLog, opts)
	opts = opts or {}
	local out = {}
	local lvl = who.level or 1
	for id, q in pairs(ns.quests or {}) do
		if not completed[id] and not (inLog and inLog[id]) then
			local min = q.min or q.r or 1
			local okLevel = lvl >= min and (opts.anyLevel or not q.l or q.l <= lvl + (opts.above or 4))
			if okLevel and DB.Eligible(q, who) and DB.PrereqsDone(q, completed) and not DB.LockedOut(q, completed, inLog)
				and (q.s or q.si) and not DB.StartItem(q) then
				out[#out + 1] = id
			end
		end
	end
	table.sort(out, function(a, b)
		local qa, qb = ns.quests[a], ns.quests[b]
		if (qa.l or 0) ~= (qb.l or 0) then return (qa.l or 0) < (qb.l or 0) end
		return a < b
	end)
	return out
end

-- Quests by name for one character (class milestones): exists = some quest with that name is for
-- them, done = one is turned in, inLog = one is in the log, avail = one they can pick up now (any
-- level gate except min), giver of that one. Names are the English client's.
function DB.NamedQuests(who, completed, inLog, names)
	local want, out = {}, { exists = false, done = false, inLog = false }
	for _, n in ipairs(names or {}) do want[n] = true end
	for id, q in pairs(ns.quests or {}) do
		if want[q.n] and DB.Eligible(q, who) then
			out.exists = true
			if completed[id] then out.done = true
			elseif inLog and inLog[id] then out.inLog = true
			elseif (who.level or 1) >= (q.min or q.r or 1) and DB.PrereqsDone(q, completed) and q.s and not DB.LockedOut(q, completed, inLog)
				and (not out.avail or (q.l or 0) < (ns.quests[out.avail].l or 0)) then
				out.avail = id
			end
		end
	end
	return out
end

function DB.Where(npcId)
	local n = ns.npcs and ns.npcs[npcId]
	if not n or not n.c then return nil end
	return n.c[1], n.c[2], n.c[3]
end

function DB.Quest(id) return ns.quests and ns.quests[id] end
function DB.NPC(id) return ns.npcs and ns.npcs[id] end
function DB.Item(id) return ns.items and ns.items[id] end
-- True for a quest Classic Era doesn't have: id above QuestieDB's Classic list (QuestieQuests.lua sets nf).
function DB.NewInForever(q) return q ~= nil and q.nf == true end

-- Service NPCs. query = words like "herbalism trainer", "flight master", "innkeeper", "mage trainer".
-- Matches services, trainer specialty, title and name; only NPCs friendly to your faction.
-- Returns a list of { id, npc, dist } sorted by distance on the given map (other maps after).
function DB.FindService(query, faction, mapID, x, y)
	local words = {}
	for w in tostring(query or ""):lower():gmatch("%S+") do words[#words + 1] = w end
	local out = {}
	for id, n in pairs(ns.services or {}) do
		local friendly = not n.f
		if n.f then for _, f in ipairs(n.f) do if f == faction then friendly = true end end end
		if friendly then
			local hay = (table.concat(n.sv, " ") .. " " .. (n.tr or "") .. " " .. (n.t or "") .. " " .. (n.n or "")):lower()
			local ok = #words > 0
			for _, w in ipairs(words) do if not hay:find(w, 1, true) then ok = false break end end
			if ok then
				local d = math.huge
				if n.c and n.c[1] == mapID and x then d = math.sqrt((n.c[2] - x) ^ 2 + (n.c[3] - y) ^ 2) end
				out[#out + 1] = { id = id, npc = n, dist = d }
			end
		end
	end
	table.sort(out, function(a, b) if a.dist ~= b.dist then return a.dist < b.dist end return a.id < b.id end)
	return out
end

-- Profession recipes. Skill colours: s = { orange-from, yellow-from, green-from, gray-from }.
function DB.RecipeColor(rec, skill)
	local s = rec.s or {}
	if skill < (s[1] or 0) then return "unavailable" end
	if s[4] and s[4] > 0 and skill >= s[4] then return "gray" end
	if s[3] and s[3] > 0 and skill >= s[3] then return "green" end
	if s[2] and s[2] > 0 and skill >= s[2] then return "yellow" end
	return "orange"
end

-- Recipes worth making at this skill to level up: orange first, then yellow, lowest requirement first.
-- known (optional) = set of spell IDs the player already has; unknown recipes are included and
-- flagged, so the guide can say where to learn them.
function DB.LevelingRecipes(prof, skill, known, n)
	local out = {}
	for id, rec in pairs(ns.recipes and ns.recipes[prof] or {}) do
		local col = DB.RecipeColor(rec, skill)
		if col == "orange" or col == "yellow" then
			out[#out + 1] = { id = id, rec = rec, color = col, known = known and known[id] or false }
		end
	end
	table.sort(out, function(a, b)
		if a.color ~= b.color then return a.color == "orange" end
		if a.known ~= b.known then return a.known end
		if (a.rec.s[1] or 0) ~= (b.rec.s[1] or 0) then return (a.rec.s[1] or 0) > (b.rec.s[1] or 0) end
		return a.id < b.id
	end)
	local res = {}
	for i = 1, math.min(n or 5, #out) do res[i] = out[i] end
	return res
end

function DB.ItemName(id) return (ns.itemNames and ns.itemNames[id]) or (ns.items and ns.items[id] and ns.items[id].n) end

-- "how do I learn it" in plain words
function DB.RecipeSource(rec)
	if rec.ri then
		local v = rec.rv and rec.rv[1] and ns.npcs and ns.npcs[rec.rv[1]]
		local vs = rec.rv and rec.rv[1] and ns.services and ns.services[rec.rv[1]]
		local who = (v and v.n) or (vs and vs.n)
		if who then return ("recipe from %s"):format(who) end
		return ("recipe item (%s)"):format(rec.rs or "found in the world")
	end
	if rec.src and rec.src:find("trainer") then return "trainer" end
	return rec.src or "unknown"
end

-- What an item is good for: recipes that use it and quests that ask for it. Built once.
local reagentIndex, questItemIndex
local function Indexes()
	if reagentIndex then return reagentIndex, questItemIndex end
	reagentIndex, questItemIndex = {}, {}
	for prof, list in pairs(ns.recipes or {}) do
		for id, rec in pairs(list) do
			for _, r in ipairs(rec.re or {}) do
				local l = reagentIndex[r[1]] or {}
				reagentIndex[r[1]] = l
				l[#l + 1] = { prof = prof, id = id, rec = rec, count = r[2] }
			end
		end
	end
	for id, q in pairs(ns.quests or {}) do
		for _, it in ipairs(q.it or {}) do
			local l = questItemIndex[it[1]] or {}
			questItemIndex[it[1]] = l
			l[#l + 1] = id
		end
	end
	return reagentIndex, questItemIndex
end

-- Uses of an item: { recipes = { { prof, id, rec, count } ... } sorted by skill, quests = { questID ... } }
function DB.ItemUses(itemID)
	local ri, qi = Indexes()
	local recipes = {}
	for _, r in ipairs(ri[itemID] or {}) do recipes[#recipes + 1] = r end
	table.sort(recipes, function(a, b)
		local sa, sb = a.rec.s and a.rec.s[1] or 0, b.rec.s and b.rec.s[1] or 0
		if sa ~= sb then return sa < sb end
		return a.id < b.id
	end)
	return { recipes = recipes, quests = qi[itemID] or {} }
end

-- Why NOT to sell an item, or nil. Never sells what a quest you hold needs, what starts a quest,
-- or a reagent for a recipe that still gives skill-ups in a profession you have (within KEEP_AHEAD
-- points of your skill, so an egg at Cooking 40 is kept for the recipe at 75).
-- ctx = { profs = { [name] = skill }, inLog = { [questID] = true }, completed = { [questID] = true } }
DB.KEEP_AHEAD = 100
function DB.KeepReason(itemID, ctx)
	ctx = ctx or {}
	local uses = DB.ItemUses(itemID)
	for _, qid in ipairs(uses.quests) do
		if ctx.inLog and ctx.inLog[qid] then
			local q = ns.quests[qid]
			return "quest", ("%s needs it"):format(q and q.n or "a quest you have")
		end
	end
	for id, q in pairs(ns.quests or {}) do
		if q.si == itemID and not (ctx.completed and ctx.completed[id]) and not (ctx.inLog and ctx.inLog[id]) then
			return "quest", ("it starts %s"):format(q.n or "a quest")
		end
	end
	for _, r in ipairs(uses.recipes) do
		local skill = ctx.profs and ctx.profs[r.prof]
		local s = r.rec.s or {}
		if skill and (s[4] or 0) > skill and (s[1] or 0) <= skill + DB.KEEP_AHEAD then
			return "recipe", ("%s: %s (skill %d)"):format(r.prof, r.rec.n or "a recipe", s[1] or 0)
		end
	end
end

---------------------------------------------------------------------------------------------------
-- Routing: where a quest is best done for THIS character (level-aware camps, elites, quest kinds,
-- shared areas and follow-ups). Pure functions on the baked tables, so the arrow (Lua) and the AI
-- (mcp/wowguide_mcp/db.py, same file) always agree. Coordinates are map percent (0-100).
---------------------------------------------------------------------------------------------------

-- Mob level range and rank: lo, hi, rank (1 elite, 2 rare elite, 3 boss, 4 rare). nil when unknown.
function DB.MobLevel(npcId)
	local l = ns.npcLevels and ns.npcLevels[npcId]
	if l then return l[1], l[2], l[3] or 0 end
end

-- Levels of known mobs around a point, for mobs the data has no level for (mostly Forever's new
-- zones). Built per map on first use: grid cells of AREA_CELL map percent -> { {lo, hi}, ... }.
DB.AREA_CELL, DB.AREA_MIN = 6, 3
local areaGrid = {}
-- Mobs some quest has you kill or loot: the ones that tell you how hard an area is.
local combat
function DB.CombatMobs()
	if combat then return combat end
	combat = {}
	for _, q in pairs(ns.quests or {}) do
		for _, k in ipairs(q.k or {}) do combat[k[1]] = true end
		for _, it in ipairs(q.it or {}) do
			local item = ns.items and ns.items[it[1]]
			for _, d in ipairs(item and item.d or {}) do combat[d[1]] = true end
		end
	end
	return combat
end
local function gridFor(map)
	local g = areaGrid[map]
	if g then return g end
	g = {}
	areaGrid[map] = g
	if not (ns.npcs and ns.npcLevels) then return g end
	DB.CombatMobs()
	for id, n in pairs(ns.npcs) do
		local l = ns.npcLevels[id]
		-- only mobs players fight (critters, guards and vendors would drag the level around), and no
		-- elites, bosses or rares, which sit apart from the camps around them
		if l and (l[3] or 0) == 0 and combat[id] then
			for _, p in ipairs(n.sp or (n.c and { n.c }) or {}) do
				if p[1] == map then
					local key = math.floor(p[2] / DB.AREA_CELL) * 100 + math.floor(p[3] / DB.AREA_CELL)
					local cell = g[key]
					if not cell then cell = {}; g[key] = cell end
					cell[#cell + 1] = l
				end
			end
		end
	end
	return g
end

-- Typical mob level near map, x, y: lo, hi (medians of the known mobs in this and the 8 cells around
-- it), or nil when fewer than AREA_MIN are known there.
function DB.AreaLevel(map, x, y)
	if not (map and x and y) then return nil end
	local g = gridFor(map)
	local cx, cy = math.floor(x / DB.AREA_CELL), math.floor(y / DB.AREA_CELL)
	local los, his = {}, {}
	for dx = -1, 1 do
		for dy = -1, 1 do
			for _, l in ipairs(g[(cx + dx) * 100 + (cy + dy)] or {}) do
				los[#los + 1] = l[1]; his[#his + 1] = l[2] or l[1]
			end
		end
	end
	if #los < DB.AREA_MIN then return nil end
	table.sort(los); table.sort(his)
	return los[math.floor((#los + 1) / 2)], his[math.floor((#his + 1) / 2)]
end

-- Level for routing at one camp: lo, hi, rank, est. est is nil when the data knows the level,
-- "area" when it comes from the mobs around the camp, "quest" when it comes from the quest level
-- (questLevel-1 .. questLevel+1), and nil levels when there is nothing at all.
-- Forever added new quests to old zones (a level 29 quest in Mulgore, with new mobs made for it), so
-- when the area and the quest disagree by more than AREA_TRUST levels, the quest level wins.
DB.AREA_TRUST = 4
function DB.SpotLevel(npcId, map, x, y, questLevel)
	local lo, hi, rank = DB.MobLevel(npcId)
	if lo then return lo, hi, rank end
	lo, hi = DB.AreaLevel(map, x, y)
	if lo and (not questLevel or math.abs(lo - questLevel) <= DB.AREA_TRUST) then return lo, hi, 0, "area" end
	if questLevel then return math.max(1, questLevel - 1), questLevel + 1, 0, "quest" end
end

function DB.IsElite(npcId)
	local _, _, rank = DB.MobLevel(npcId)
	return rank == 1 or rank == 2 or rank == 3
end

-- Highest mob level that gives no XP (Classic formula; Forever keeps the Classic XP curve).
function DB.GrayLevel(level)
	if level <= 5 then return 0 end
	if level <= 39 then return level - math.floor(level / 10) - 5 end
	return level - math.floor(level / 5) - 1
end

-- How mobs of lo..hi play for a player of `level`, and a cost factor for routing (1 = ideal):
-- "gray" (no XP, fine for loot), "easy", "even", "hard" (+2/+3), "deadly" (+4 or more), "unknown".
DB.FIT_COST = { gray = 1.2, easy = 1.0, even = 1.0, hard = 2.0, deadly = 8.0, unknown = 1.4 }
function DB.LevelFit(lo, hi, level)
	if not lo or not level then return "unknown", DB.FIT_COST.unknown end
	local top = hi or lo
	local fit
	if top <= DB.GrayLevel(level) then fit = "gray"
	elseif top - level <= -3 then fit = "easy"
	elseif top - level <= 1 then fit = "even"
	elseif top - level <= 3 then fit = "hard"
	else fit = "deadly" end
	return fit, DB.FIT_COST[fit]
end

-- Cluster points { {map,x,y}, ... } (same map, within CAMP_R map percent), biggest first:
-- { { map, x, y, n }, ... }, at most MAX_CAMPS.
DB.CAMP_R, DB.MAX_CAMPS = 5, 5
function DB.Cluster(pts)
	local out, used = {}, {}
	local r2 = DB.CAMP_R * DB.CAMP_R
	local function near(o, p) return o[1] == p[1] and (o[2] - p[2]) ^ 2 + (o[3] - p[3]) ^ 2 <= r2 end
	while #out < DB.MAX_CAMPS do
		local best, bestN
		for i, p in ipairs(pts) do
			if not used[i] then
				local cnt = 0
				for j, o in ipairs(pts) do if not used[j] and near(o, p) then cnt = cnt + 1 end end
				if not bestN or cnt > bestN then best, bestN = i, cnt end
			end
		end
		if not best then break end
		local p, sx, sy, cnt = pts[best], 0, 0, 0
		for j, o in ipairs(pts) do
			if not used[j] and near(o, p) then
				used[j] = true
				sx, sy, cnt = sx + o[2], sy + o[3], cnt + 1
			end
		end
		out[#out + 1] = { p[1], math.floor(sx / cnt * 10 + 0.5) / 10, math.floor(sy / cnt * 10 + 0.5) / 10, cnt }
	end
	return out
end

-- Mob camps: a mob with spawns in three places has three camps to choose from.
local campCache = {}
-- The nearest camp of npcId that skip(map, x, y) doesn't rule out (dist(map, x, y) -> any number, smaller
-- is nearer; nil = unknown, sorted last). For a spot the player marked wrong: the same NPC elsewhere.
function DB.NextCamp(npcId, skip, dist)
	local best, bestD
	for _, camp in ipairs(DB.Camps(npcId)) do
		if not skip(camp[1], camp[2], camp[3]) then
			local d = dist(camp[1], camp[2], camp[3]) or 1e9
			if not bestD or d < bestD then best, bestD = camp, d end
		end
	end
	return best
end

function DB.Camps(npcId)
	if not campCache[npcId] then
		local n = ns.npcs and ns.npcs[npcId]
		campCache[npcId] = n and DB.Cluster(n.sp or (n.c and { n.c }) or {}) or {}
	end
	return campCache[npcId]
end

-- Every place that can progress quest q, judged for who.level.
-- done(name) (optional) -> true when the objective naming that mob/item is already finished.
-- Each spot: { map, x, y, kind = "kill"|"drop"|"object", npc, name, lo, hi, rank, fit, est, chance, size, cost }
-- (est = "area" or "quest" when the mob's level is an estimate; see DB.SpotLevel).
-- cost is a multiplier (1 = ideal): level fit x elite x 1/sqrt(drop chance) x small-camp penalty.
DB.MIN_DROP = 0.04
-- Droppers with no known chance (QuestieDrops.lua lists every dropper without chances): routed as if
-- this likely, so a known 40% dropper at your level still wins, but an at-level unknown one beats a
-- deadly known one.
DB.UNKNOWN_DROP = 0.15
function DB.ObjectiveSpots(q, who, done)
	local out = {}
	if not q then return out end
	local level = who and who.level
	local function add(npcId, kind, chance)
		local n = ns.npcs and ns.npcs[npcId]
		if not n then return end
		for _, c in ipairs(DB.Camps(npcId)) do
			-- unknown mob levels are estimated per camp, so two camps of the same mob can still differ
			local lo, hi, rank, est = DB.SpotLevel(npcId, c[1], c[2], c[3], q.l)
			local fit, cost = DB.LevelFit(lo, hi, level)
			local elite = rank == 1 or rank == 2 or rank == 3
			if elite then cost = cost * 4 end
			if est then cost = cost * 1.1 end
			cost = cost / math.sqrt(math.max(chance or 1, 0.05))
			local small = c[4] < 3 and 1.3 or 1
			out[#out + 1] = { map = c[1], x = c[2], y = c[3], kind = kind, npc = npcId, name = n.n, lo = lo, hi = hi,
				rank = rank, elite = elite or nil, fit = fit, est = est, chance = chance, size = c[4], cost = cost * small }
		end
	end
	for _, k in ipairs(q.k or {}) do
		local n = ns.npcs and ns.npcs[k[1]]
		if not (done and n and done(n.n)) then add(k[1], "kill", 1) end
	end
	for _, it in ipairs(q.it or {}) do
		local item = ns.items and ns.items[it[1]]
		if item and not (done and done(item.n)) then
			for _, d in ipairs(item.d or {}) do
				local chance = d[2] or DB.UNKNOWN_DROP
				if chance >= DB.MIN_DROP then add(d[1], "drop", chance) end
			end
			if item.o then
				local pts = {}
				for i, o in ipairs(item.o) do pts[i] = { o.m, o.x, o.y } end
				for _, c in ipairs(DB.Cluster(pts)) do
					out[#out + 1] = { map = c[1], x = c[2], y = c[3], kind = "object", name = item.n, fit = "even",
						size = c[4], cost = c[4] < 2 and 1.2 or 1 }
				end
			end
		end
	end
	return out
end

-- The best spot to work on q: lowest (distance + ROUTE_BASE) x cost. dist(map, x, y) -> yards or nil
-- (nil = unknown / other continent). Without dist, the cheapest spot in the quest's own zones wins.
-- Returns best, alternatives (sorted). A "deadly" spot only wins when nothing else exists.
DB.ROUTE_BASE, DB.FAR = 250, 6000
function DB.BestSpot(q, who, dist, done)
	local spots = DB.ObjectiveSpots(q, who, done)
	if #spots == 0 then return nil, spots end
	local home = {}
	for _, c in ipairs({ q.sl, q.el }) do if c then home[c[1]] = true end end
	for _, s in ipairs(spots) do
		local d = dist and dist(s.map, s.x, s.y)
		if not d then d = home[s.map] and 1500 or DB.FAR end
		s.dist = d
		s.score = (d + DB.ROUTE_BASE) * s.cost
	end
	table.sort(spots, function(a, b)
		if a.score ~= b.score then return a.score < b.score end
		return (a.size or 0) > (b.size or 0)
	end)
	return spots[1], spots
end

-- What kind of quest this is, for the guide and the AI:
--   "dungeon"  objectives inside an instance (needs a group going there)
--   "group"    every way to finish it goes through elites (a group, or come back 3+ levels later)
--   "kill" / "collect" / "delivery" (take something to someone else) / "talk" (back to the giver)
function DB.QuestKind(q)
	if not q then return nil end
	if q.im then return "dungeon" end
	local needsElite = false
	for _, k in ipairs(q.k or {}) do
		if DB.IsElite(k[1]) then needsElite = true end
	end
	for _, it in ipairs(q.it or {}) do
		local item = ns.items and ns.items[it[1]]
		if item and item.d and #item.d > 0 and not item.o then
			local allElite = true
			for _, d in ipairs(item.d) do
				if (d[2] or 1) >= DB.MIN_DROP and not DB.IsElite(d[1]) then allElite = false end
			end
			if allElite then needsElite = true end
		end
	end
	if needsElite then return "group" end
	if q.k then return "kill" end
	if q.it then return "collect" end
	if q.e and q.s and q.e ~= q.s then return "delivery" end
	return "talk"
end

-- Where the work of a quest happens for `who`: its best objective spot, or the turn-in when the
-- quest has nothing to kill or collect. { map, x, y } or nil.
function DB.Area(q, who, dist)
	local best = DB.BestSpot(q, who, dist)
	if best then return { map = best.map, x = best.x, y = best.y } end
	if q and q.el then return { map = q.el[1], x = q.el[2], y = q.el[3] } end
end

DB.AREA_R = 8 -- map percent: two objectives this close are "one stop"
function DB.SameArea(a, b, r)
	r = r or DB.AREA_R
	return a ~= nil and b ~= nil and a.map == b.map and (a.x - b.x) ^ 2 + (a.y - b.y) ^ 2 <= r * r
end

-- Can quest q be worked on at `area` ({ map, x, y } map percent) by who? True when any of its
-- objective spots that isn't deadly for who's level is there (or, with nothing to kill or collect,
-- its turn-in is). Use it to ask "while I'm out there, could I do this one too?".
function DB.WorkableAt(q, who, area, r)
	if not (q and area) then return false end
	if not q.k and not q.it then
		return q.el ~= nil and DB.SameArea({ map = q.el[1], x = q.el[2], y = q.el[3] }, area, r)
	end
	for _, s in ipairs(DB.ObjectiveSpots(q, who)) do
		if s.fit ~= "deadly" and DB.SameArea(s, area, r) then return true end
	end
	return false
end

-- Follow-ups of quest qid (its chain's next parts this character can take) whose work is in the
-- same place as qid's. The guide warns: "the next part brings you back here".
function DB.ReturnsHere(qid, who)
	local q = DB.Quest(qid)
	local out = {}
	if not (q and q.nx) then return out end
	local here = DB.Area(q, who)
	for _, nid in ipairs(q.nx) do
		local f = DB.Quest(nid)
		if f and DB.Eligible(f, who) and (f.k or f.it) and DB.WorkableAt(f, who, here) then out[#out + 1] = nid end
	end
	return out
end

-- Group quest ids by where their work is: { { area = {map,x,y}, ids = {...} }, ... }, biggest first.
-- Use it to batch: pick up every quest of a group before heading out.
function DB.GroupByArea(ids, who)
	local groups = {}
	for _, id in ipairs(ids) do
		local q = DB.Quest(id)
		local a = q and DB.Area(q, who)
		if a then
			local home
			for _, g in ipairs(groups) do if DB.SameArea(g.area, a) then home = g break end end
			if home then home.ids[#home.ids + 1] = id else groups[#groups + 1] = { area = a, ids = { id } } end
		end
	end
	table.sort(groups, function(a, b)
		if #a.ids ~= #b.ids then return #a.ids > #b.ids end
		return a.ids[1] < b.ids[1]
	end)
	return groups
end

-- Continents by UiMap id (Classic maps; 1 Kalimdor, 2 Eastern Kingdoms). Forever's new zones are
-- left out until a source says where they are (Mount Hyjal is in Kalimdor): UNCONFIRMED.
DB.CONTINENT = {}
for _, m in ipairs({ 1411, 1412, 1413, 1438, 1439, 1440, 1441, 1442, 1443, 1444, 1445, 1446, 1447, 1448, 1449,
	1450, 1451, 1452, 1454, 1456, 1457, 2482 }) do DB.CONTINENT[m] = 1 end
for _, m in ipairs({ 1416, 1417, 1418, 1419, 1420, 1421, 1422, 1423, 1424, 1425, 1426, 1427, 1428, 1429, 1430,
	1431, 1432, 1433, 1434, 1435, 1436, 1437, 1453, 1455, 1458 }) do DB.CONTINENT[m] = 2 end
DB.CITY = { [1453] = true, [1454] = true, [1455] = true, [1456] = true, [1457] = true, [1458] = true }

-- How much a zone's quest XP counts from where you are: staying beats moving, moving on the same
-- continent beats a boat or zeppelin. Unknown continents sit in between.
DB.ZONE_STAY, DB.ZONE_SAME_CONT, DB.ZONE_OTHER_CONT, DB.ZONE_UNKNOWN = 1.3, 1.0, 0.55, 0.8
function DB.ZoneFactor(map, here)
	if not here then return 1 end
	if map == here then return DB.ZONE_STAY end
	local a, b = DB.CONTINENT[map], DB.CONTINENT[here]
	if not (a and b) then return DB.ZONE_UNKNOWN end
	return a == b and DB.ZONE_SAME_CONT or DB.ZONE_OTHER_CONT
end

-- Which zones have the most good questing for `who` right now (completionist view: zones are best
-- done nearly whole). Counts quests a solo player can do at level-1..level+2 by the zone where the
-- WORK is (a Stormwind giver who sends you to Westfall counts for Westfall); a quest with nothing to
-- kill or collect counts where you hand it in. With `here` (the map you're on), zones are ranked by
-- xp x DB.ZoneFactor, so the guide doesn't send you across the sea for a few more quests.
-- When no zone has 3 such quests (it happens around 49-52) it looks again for any zone with solo work up
-- to level+3 and marks those thin = true: do them, and fill up with a dungeon run.
-- { { map, name, quests, xp, score, group, dungeon, low, high, thin }, ... } best first.
function DB.ZoneOverview(who, completed, inLog, here)
	local out = DB.ZonesWith(who, completed, inLog, here, 2, 3)
	if #out == 0 then
		out = DB.ZonesWith(who, completed, inLog, here, 3, 1)
		for _, z in ipairs(out) do z.thin = true end
	end
	return out
end

-- The zones with at least `min` solo quests from level-1 to level+above
function DB.ZonesWith(who, completed, inLog, here, above, min)
	local ids = DB.Available(who, completed or {}, inLog, { above = above })
	local by = {}
	local level = who.level or 1
	for _, id in ipairs(ids) do
		local q = ns.quests[id]
		local kind = DB.QuestKind(q)
		local map
		if kind == "dungeon" or kind == "group" then
			map = q.sl and q.sl[1]
		else
			local a = (q.k or q.it) and DB.Area(q, who)
			map = (a and a.map) or (q.el and q.el[1]) or (q.sl and q.sl[1])
		end
		if map then
			local z = by[map]
			if not z then
				z = { map = map, name = ns.zones and ns.zones[map], quests = 0, xp = 0, group = 0, dungeon = 0, low = 99, high = 0 }
				by[map] = z
			end
			if kind == "dungeon" then z.dungeon = z.dungeon + 1
			elseif kind == "group" then z.group = z.group + 1
			elseif not q.l or q.l >= DB.GrayLevel(level) then
				z.quests, z.xp = z.quests + 1, z.xp + (q.xp or 0)
				if q.l then z.low, z.high = math.min(z.low, q.l), math.max(z.high, q.l) end
			end
		end
	end
	local out = {}
	for _, z in pairs(by) do
		-- one stray quest is no reason to go; a city is a stop, not a questing zone
		if z.quests >= min and not (DB.CITY[z.map] and z.map ~= here) then
			z.score = z.xp * DB.ZoneFactor(z.map, here)
			out[#out + 1] = z
		end
	end
	table.sort(out, function(a, b) if a.score ~= b.score then return a.score > b.score end return a.map < b.map end)
	return out
end

---------------------------------------------------------------------------------------------------
-- Camping quests (cat = "Camping" in the baked data): one "The Great Outdoors" per starting area
-- unlocks camping; its follow-ups "Camping 101: <Profession>" teach each profession's camp object.
-- Returns { unlocked = bool, outdoors = questId or nil (nearest you can take), course = { [prof] = id } }.
---------------------------------------------------------------------------------------------------
function DB.CampingQuests(who, completed, map, x, y)
	completed = completed or {}
	local out, outdoorsIds = { unlocked = false, course = {} }, {}
	for id, q in pairs(ns.quests or {}) do
		if q.cat == "Camping" and q.n == "The Great Outdoors" then
			outdoorsIds[#outdoorsIds + 1] = id
			if completed[id] then out.unlocked = true end
		end
	end
	table.sort(outdoorsIds)
	local bestD
	for _, id in ipairs(outdoorsIds) do
		local q = ns.quests[id]
		if not completed[id] and DB.Eligible(q, { class = who.class, race = who.race, faction = who.faction, level = math.max(who.level or 1, q.min or 1) }) == true and q.sl then
			local d = (map and q.sl[1] == map and x) and ((q.sl[2] - x) ^ 2 + (q.sl[3] - y) ^ 2) or 1e9 + id
			if not bestD or d < bestD then out.outdoors, bestD = id, d end
		end
	end
	for _, id in ipairs(outdoorsIds) do
		if completed[id] then
			for _, nid in ipairs(ns.quests[id].nx or {}) do
				local f = ns.quests[nid]
				local prof = f and f.n and f.n:match("^Camping 101: (.+)$")
				if prof and not completed[nid] and DB.Eligible(f, who) == true then out.course[prof] = nid end
			end
		end
	end
	return out
end

-- The chain a quest belongs to, as this character would play it. Backward: the quest's `pre`
-- (first one that fits who), else the `preAny` you did (or the first that fits). Forward: the
-- follow-up in `nx` that fits who, preferring one that names this quest as a prerequisite.
-- Stops on loops and after 30 steps. Returns { before = {oldest..newest}, after = {...},
-- pos = n, total = n }. Used by the narrator ("part 3 of 5") and the AI's quest_story tool.
local CHAIN_MAX = 30
local function Fits(q, who) return q ~= nil and (not who or DB.Eligible(q, who) == true) end
local function Names(q, id)
	for _, p in ipairs(q.pre or {}) do if p == id then return true end end
	for _, p in ipairs(q.preAny or {}) do if p == id then return true end end
	return false
end
function DB.Chain(qid, who, completed)
	local seen, before, after = { [qid] = true }, {}, {}
	local cur = DB.Quest(qid)
	while cur and #before < CHAIN_MAX do
		local pick
		for _, p in ipairs(cur.pre or {}) do
			if not seen[p] and Fits(DB.Quest(p), who) then pick = p break end
		end
		if not pick then
			local first
			for _, p in ipairs(cur.preAny or {}) do
				if not seen[p] and Fits(DB.Quest(p), who) then
					first = first or p
					if completed and completed[p] then pick = p break end
				end
			end
			pick = pick or first
		end
		if not pick then break end
		seen[pick] = true
		table.insert(before, 1, pick)
		cur = DB.Quest(pick)
	end
	local id
	cur, id = DB.Quest(qid), qid
	while cur and cur.nx and #after < CHAIN_MAX do
		local pick, loose
		for _, n in ipairs(cur.nx) do
			local f = DB.Quest(n)
			if not seen[n] and Fits(f, who) then
				if Names(f, id) then pick = n break end
				loose = loose or n
			end
		end
		pick = pick or loose
		if not pick then break end
		seen[pick] = true
		after[#after + 1] = pick
		cur, id = DB.Quest(pick), pick
	end
	return { before = before, after = after, pos = #before + 1, total = #before + 1 + #after }
end
