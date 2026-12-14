-- RidersOfBrohan: gathering helper (Herbalism / Mining)
-- 1. Recommends zones for your current skill.
-- 2. Remembers every node you gather (account-wide) and leads you node -> node.
local _, ns = ...

local G = {}
ns.Gathering = G

local visited = {}  -- [nodeKey] = GetTime() we last arrived / gathered
local REVISIT = 600 -- seconds before a visited node is offered again
local pending      -- cast in progress { kind, name, mapID, x, y, guid }

local reqSkill = {}
for _, e in ipairs(ns.Herbs) do reqSkill[e[1]] = e[2] end
for _, e in ipairs(ns.Ores) do reqSkill[e[1]] = e[2] end

local function SpellName(id) return C_Spell.GetSpellName(id) end

local function NodeKey(mapID, n) return mapID .. ":" .. math.floor(n.x * 1000) .. ":" .. math.floor(n.y * 1000) end

-- Gathered nodes are account-wide and kept forever, so each map's list is capped: past NODES_MAX the
-- spots gathered least (then longest ago) drop off. Returns how many went. (tested)
G.NODES_MAX = 300
function G.PruneNodes(list, max)
	max = max or G.NODES_MAX
	if type(list) ~= "table" or #list <= max then return 0 end
	table.sort(list, function(a, b)
		if (a.count or 1) ~= (b.count or 1) then return (a.count or 1) > (b.count or 1) end
		return (a.last or 0) > (b.last or 0)
	end)
	local drop = #list - max
	for i = #list, max + 1, -1 do list[i] = nil end
	return drop
end
ns:On("CG_INIT", function()
	for _, maps in pairs(ns.db.nodes or {}) do
		for _, list in pairs(type(maps) == "table" and maps or {}) do G.PruneNodes(list) end
	end
end)

-- Recording --------------------------------------------------------------------------
ns:On("UNIT_SPELLCAST_SENT", function(_, unit, targetName, castGUID, spellID)
	if unit ~= "player" then return end
	local kind = ns.GatherSpellID[spellID] or ns.GatherKind(spellID, SpellName(spellID))
	if not kind or not targetName or targetName == "" then return end
	local mapID, x, y = ns.Map.PlayerPos()
	if not x then return end
	pending = { kind = kind, name = targetName, mapID = ns.Map.ZoneOf(mapID) or mapID, x = x, y = y, guid = castGUID }
	if pending.mapID ~= mapID then
		-- convert sub-zone coordinates to the zone map so lookups line up
		local zx, zy = G.ToZone(mapID, pending.mapID, x, y)
		if zx then pending.x, pending.y = zx, zy else pending.mapID = mapID end
	end
end)

ns:On("UNIT_SPELLCAST_SUCCEEDED", function(_, unit, castGUID)
	if unit ~= "player" or not pending or pending.guid ~= castGUID then return end
	local p = pending
	pending = nil
	local store = ns.db.nodes[p.kind]
	store[p.mapID] = store[p.mapID] or {}
	local list = store[p.mapID]
	for _, n in ipairs(list) do
		if math.abs(n.x - p.x) < 0.006 and math.abs(n.y - p.y) < 0.006 then
			n.count, n.last, n.name = (n.count or 1) + 1, time(), p.name
			visited[NodeKey(p.mapID, n)] = GetTime()
			return
		end
	end
	G.PruneNodes(list, G.NODES_MAX - 1) -- room for the new one (a fresh spot always stays)
	local n = { x = p.x, y = p.y, name = p.name, count = 1, last = time() }
	list[#list + 1] = n
	visited[NodeKey(p.mapID, n)] = GetTime()
	ns.Debug(("recorded %s node %s at %.1f,%.1f"):format(p.kind, p.name, p.x * 100, p.y * 100))
end)

-- convert coordinates between a child map and its zone map using world coords
function G.ToZone(fromMap, toMap, x, y)
	local c, wx, wy = ns.Map.World(fromMap, x, y)
	if not c or not C_Map.GetMapPosFromWorldPos or not CreateVector2D then return nil end
	local ok, pos = pcall(C_Map.GetMapPosFromWorldPos, c, CreateVector2D(wx, wy), toMap)
	if ok and pos then return pos:GetXY() end
end

-- Guidance --------------------------------------------------------------------------
local function ContinentOf(mapID)
	return mapID and (ns.Map.World(mapID, 0.5, 0.5))
end

-- Learned nodes (where you gathered) plus known spawn spots from RidersOfBrohan_Data.
function G.NodesIn(kind, zoneMap)
	local list = {}
	for _, n in ipairs(ns.db.nodes[kind] and ns.db.nodes[kind][zoneMap] or {}) do list[#list + 1] = n end
	local db = ns.QuestData and ns.QuestData.Ready() and ns.QuestData.db.nodes
	for _, n in ipairs(db and db[kind] and db[kind][zoneMap] or {}) do
		list[#list + 1] = { name = n[1], x = n[2] / 100, y = n[3] / 100, known = true }
	end
	return list
end

function G.NearestNode(kind, zoneMap, skill)
	local list = G.NodesIn(kind, zoneMap)
	if #list == 0 then return nil end
	local best, bestD
	local now = GetTime()
	for _, n in ipairs(list) do
		local req = reqSkill[n.name] or 0
		local key = NodeKey(zoneMap, n)
		if req <= (skill or 0) and not (visited[key] and now - visited[key] < REVISIT) then
			local d = ns.Map.FromPlayer(zoneMap, n.x, n.y)
			if d and (not bestD or d < bestD) then best, bestD = n, d end
		end
	end
	return best, bestD
end

function G.MarkVisited(t)
	if t and t.nodeKey then visited[t.nodeKey] = GetTime() end
end

-- Returns a goal table for the guide, plus a coaching line
function G.Goal()
	local kind = ns.char.gather
	local skillName = ns.GatherSkill[kind]
	local skill, maxSkill = ns.State.Skill(skillName)
	if not skill then
		return { kind = "gather", title = "Learn " .. skillName, note = "Visit a " .. skillName .. " trainer in any capital or starting town." },
			"You don't have " .. skillName .. " yet - find a trainer (ask a city guard)."
	end
	if maxSkill and skill >= maxSkill and maxSkill < 300 then
		ns.Say(("%s is capped at %d/%d - train the next rank to keep leveling it."):format(skillName, skill, maxSkill), "gathercap")
	end

	local bracket = ns.GatherBracket(kind, skill)
	local picks = table.concat(ns.GatherTargets(kind, skill), ", ")
	local pMap = ns.Map.PlayerPos()
	local zoneMap, zoneName = ns.Map.ZoneOf(pMap)
	local goodHere = false
	for _, z in ipairs(bracket[3]) do if z == zoneName then goodHere = true end end

	if zoneMap then
		local node = G.NearestNode(kind, zoneMap, skill)
		if node then
			return { kind = "gather", mapID = zoneMap, x = node.x, y = node.y, radius = 8,
				nodeKey = NodeKey(zoneMap, node),
				title = node.name .. (node.count > 1 and (" (seen x" .. node.count .. ")") or ""),
				note = "Known node. " .. skillName .. " " .. skill .. " - good targets: " .. picks },
				("Next node: %s. %s %d."):format(node.name, skillName, skill)
		end
	end

	if goodHere then
		return { kind = "gather", title = "Sweep " .. zoneName .. " for " .. (kind == "herb" and "herbs" or "ore"),
			note = bracket[4] .. " Turn on minimap tracking (Find " .. (kind == "herb" and "Herbs" or "Minerals") .. "). Every node you pick is remembered." },
			("%s is a good %s zone at %d. Look for: %s. Turn on Find %s tracking."):format(zoneName, skillName, skill, picks, kind == "herb" and "Herbs" or "Minerals")
	end

	-- send the player to the best bracket zone on this continent
	local faction = UnitFactionGroup("player")
	local myCont = ContinentOf(pMap)
	local choice
	for _, z in ipairs(bracket[3]) do
		local id = ns.Map.IdByName(z)
		if id and (not myCont or ContinentOf(id) == myCont) then choice = z break end
	end
	choice = choice or bracket[3][1]
	local id = ns.Map.IdByName(choice)
	local hubName, hx, hy = ns.GetHub(choice, faction)
	return { kind = "travel", mapID = id, x = hx or (id and 0.5), y = hy or (id and 0.5), radius = 60,
		title = "Go to " .. choice .. " for " .. skillName,
		note = bracket[4] .. (hubName and (" Start near " .. hubName .. ".") or "") },
		("At %s %d the best spots are %s. Head to %s - look for %s."):format(skillName, skill, table.concat(bracket[3], ", "), choice, picks)
end
