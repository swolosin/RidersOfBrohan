-- Lookups over the baked data. Pure functions on plain tables so they run in tests too.
--   ns.DB.Eligible(q, who)   -> true / false, reason
--   ns.DB.Available(who, completed, inLog) -> list of quest ids the character can pick up now
--   ns.DB.Where(npcId)       -> map, x, y (densest camp or fixed spot)
-- who = { class = "PRIEST", race = "Human", faction = "A", level = 23 }
local _, ns = ...
local DB = {}
ns.DB = DB
-- shared with the guide addon when both are loaded
if ClaudeGuide_RegisterDB then ClaudeGuide_RegisterDB(ns) end
CGDB = ns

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

function DB.Available(who, completed, inLog, opts)
	opts = opts or {}
	local out = {}
	local lvl = who.level or 1
	for id, q in pairs(ns.quests or {}) do
		if not completed[id] and not (inLog and inLog[id]) then
			local min = q.min or q.r or 1
			local okLevel = lvl >= min and (opts.anyLevel or not q.l or q.l <= lvl + (opts.above or 4))
			if okLevel and DB.Eligible(q, who) and DB.PrereqsDone(q, completed) and (q.s or q.si) then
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
