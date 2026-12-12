-- Focus: how busy the map is, and what else it shows. Questie showed every quest at once;
-- here the AI (plan file: ns.Plan.focus) or the player (/rob map ...) picks:
--   focus  - only quests in the AI's plan + quests in your log (default when there's a plan)
--   nearby - focus + quests within NEARBY yards of you (default without a plan)
--   all    - every quest you can do (the Questie view)
-- plus layers: gathering hotspots (herbs/ore for your skill) and extra on-route quests.
-- The player's choice wins over the AI's until they type /rob map ai.
local _, ns = ...
local F = {}
ns.Focus = F

F.MODES = { focus = true, nearby = true, all = true }
F.NEARBY = 400 -- yards

local function Notes() return ns.Plan and ns.Plan.focus or {} end

local function PlanHasSteps() return ns.Plan and ns.Plan.waypoints and #ns.Plan.waypoints > 0 end

function F.Mode()
	local m = ns.char and ns.char.mapMode or Notes().map
	if F.MODES[m] then return m end
	return PlanHasSteps() and "focus" or "nearby"
end

-- gathering layer: true/false from player, else AI, else "on if you have Herbalism or Mining"
function F.Gather()
	local v = ns.char and ns.char.mapGather
	if v == nil then v = Notes().gather end
	if v == nil then return (ns.State.Skill("Herbalism") or ns.State.Skill("Mining")) and true or false end
	return v and true or false
end

-- quietly add good on-route quests the plan missed: player, else AI, else on
function F.Extras()
	local v = ns.char and ns.char.extras
	if v == nil then v = Notes().opportunities end
	if v == nil then return true end
	return v and true or false
end

function F.MinXpPct() return tonumber(Notes().min_xp_pct) or 4 end

-- quest IDs the AI plan cares about (pickup / done / turnin, incl. finished steps)
function F.PlanQuests()
	local set = {}
	for _, w in ipairs(ns.Plan and ns.Plan.waypoints or {}) do
		for _, k in ipairs({ "pickup", "done", "turnin" }) do
			local v = w[k]
			if type(v) == "table" then for _, id in ipairs(v) do set[id] = true end elseif v then set[v] = true end
		end
	end
	for id in pairs(ns.char and ns.char.extraQuests or {}) do set[id] = true end -- added on the way (Opportunity.lua)
	return set
end

-- Pure filter (tested): keep a pin?
function F.Keep(p, mode, plan, dist)
	if p.kind == "gather" then return true end
	if p.kind ~= "available" then return true end -- your log: always shown
	if mode == "all" then return true end
	if plan[p.questID] then return true end
	return mode == "nearby" and dist ~= nil and dist <= F.NEARBY
end

function F.Filter(pins, mapID)
	local mode, plan = F.Mode(), F.PlanQuests()
	local out = {}
	for _, p in ipairs(pins) do
		local d
		if p.kind == "available" and mode == "nearby" and not plan[p.questID] then d = ns.Map.FromPlayer(mapID, p.x, p.y) end
		if F.Keep(p, mode, plan, d) then out[#out + 1] = p end
	end
	return out
end

-- Gathering hotspots ------------------------------------------------------------------------
-- Map split into CELL% squares; each square scores the nodes you can gather that still give
-- skill-ups (not gray: gray from required skill + 100). Best few squares become pins.
F.CELL = 8
local function ReqSkill()
	if F.req then return F.req end
	F.req = {}
	for _, e in ipairs(ns.Herbs or {}) do F.req[e[1]] = { "herb", e[2] } end
	for _, e in ipairs(ns.Ores or {}) do F.req[e[1]] = { "mine", e[2] } end
	return F.req
end

-- Pure part (tested). nodes = list of { name, x, y } in percent; skills = { herb = n|nil, mine = n|nil }
function F.Hotspots(nodes, skills, maxSpots)
	local req = ReqSkill()
	local cells = {}
	for _, n in ipairs(nodes) do
		local r = req[n[1]]
		local skill = r and skills[r[1]]
		if skill and skill >= r[2] then
			local value = (skill < r[2] + 100) and 1 or 0.15 -- gray nodes still count a little (materials)
			local key = math.floor(n[2] / F.CELL) .. ":" .. math.floor(n[3] / F.CELL)
			local c = cells[key]
			if not c then c = { score = 0, sx = 0, sy = 0, count = 0, names = {} } cells[key] = c end
			c.score, c.count = c.score + value, c.count + 1
			c.sx, c.sy = c.sx + n[2], c.sy + n[3]
			c.names[n[1]] = (c.names[n[1]] or 0) + 1
		end
	end
	local list = {}
	for _, c in pairs(cells) do
		if c.count >= 3 then
			local names = {}
			for name, k in pairs(c.names) do names[#names + 1] = { name, k } end
			table.sort(names, function(a, b) return a[2] > b[2] end)
			local label = {}
			for i = 1, math.min(3, #names) do label[i] = names[i][1] end
			list[#list + 1] = { x = c.sx / c.count, y = c.sy / c.count, score = c.score, count = c.count, label = table.concat(label, ", ") }
		end
	end
	table.sort(list, function(a, b) return a.score > b.score end)
	local res = {}
	for i = 1, math.min(maxSpots or 5, #list) do res[i] = list[i] end
	return res
end

function F.GatherPins(mapID)
	if not F.Gather() then return {} end
	local skills = { herb = ns.State.Skill("Herbalism"), mine = ns.State.Skill("Mining") }
	if not (skills.herb or skills.mine) then return {} end
	local db = ns.QuestData and ns.QuestData.Ready() and ns.QuestData.db.nodes
	local nodes = {}
	for _, kind in ipairs({ "herb", "mine" }) do
		if skills[kind] then
			for _, n in ipairs(db and db[kind] and db[kind][mapID] or {}) do nodes[#nodes + 1] = n end
			for _, n in ipairs(ns.db.nodes and ns.db.nodes[kind] and ns.db.nodes[kind][mapID] or {}) do
				nodes[#nodes + 1] = { n.name, n.x * 100, n.y * 100 }
			end
		end
	end
	local out = {}
	for _, h in ipairs(F.Hotspots(nodes, skills, 5)) do
		out[#out + 1] = { kind = "gather", x = h.x / 100, y = h.y / 100, label = ("%s (%d spots)"):format(h.label, h.count), color = { 0.3, 0.9, 0.4 } }
	end
	return out
end

-- /rob map focus|nearby|all|ai|herbs on|off  -  /rob extras on|off
function F.Command(rest)
	local a, b = (rest or ""):lower():match("^(%S*)%s*(%S*)")
	if F.MODES[a] then ns.char.mapMode = a
	elseif a == "ai" then ns.char.mapMode, ns.char.mapGather = nil, nil
	elseif a == "herbs" or a == "gather" or a == "ore" then
		if b == "on" then ns.char.mapGather = true elseif b == "off" then ns.char.mapGather = false else ns.char.mapGather = not F.Gather() end
	elseif a ~= "" then ns.Print("Usage: /rob map focus | nearby | all | herbs on|off | ai") return end
	ns.Print(("Map: |cffffff00%s|r%s, gathering spots %s. (/rob map focus | nearby | all | herbs on|off | ai)"):format(
		F.Mode(), ns.char.mapMode and "" or " (AI's choice)", F.Gather() and "on" or "off"))
	if ns.Pins and ns.Pins.Refresh then ns.Pins.Refresh() end
end

function F.ExtrasCommand(rest)
	rest = (rest or ""):lower()
	if rest == "on" then ns.char.extras = true elseif rest == "off" then ns.char.extras = false elseif rest == "ai" then ns.char.extras = nil end
	ns.Print("Adding good quests that are on your way: " .. (F.Extras() and "on" or "off") .. "  (/rob extras on | off | ai)")
end
