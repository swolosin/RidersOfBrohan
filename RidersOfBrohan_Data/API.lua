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
function DB.PrereqsDone(q, completed)
	if not q.pre then return true end
	for _, p in ipairs(q.pre) do
		if not completed[p] then return false, p end
	end
	return true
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
			if okLevel and DB.Eligible(q, who) and DB.PrereqsDone(q, completed) and (q.s or q.si) and not DB.StartItem(q) then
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

function DB.Where(npcId)
	local n = ns.npcs and ns.npcs[npcId]
	if not n or not n.c then return nil end
	return n.c[1], n.c[2], n.c[3]
end

function DB.Quest(id) return ns.quests and ns.quests[id] end
function DB.NPC(id) return ns.npcs and ns.npcs[id] end
function DB.Item(id) return ns.items and ns.items[id] end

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
