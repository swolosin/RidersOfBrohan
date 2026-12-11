-- Role layouts + class adjustments. Read-only data: profiles store only what differs.
-- Values are setting paths -> value. Positions use the mover format "POINT,x,y" relative to the
-- screen (anchor chosen by screen region, offsets in pixels at the snapped scale).
local _, ns = ...
local P = { list = {} }
ns.Presets = P

local function Def(id, t) t.id = id P.list[id] = t return t end

Def("MELEE", {
	label = "Damage (melee)",
	desc = "Unit frames close to the centre, small party/raid frames on the left, target cast bar under the target.",
	values = {
		["unitframes.raid.width"] = 72, ["unitframes.raid.height"] = 34, ["unitframes.raid.debuffs"] = false,
		["unitframes.healPrediction"] = false, ["unitframes.player.castbarCentre"] = false,
		["nameplates.threatColors"] = false, ["actionbars.rows"] = 3,
	},
	movers = {
		player = "BOTTOM,-280,250", target = "BOTTOM,280,250", raid = "LEFT,20,0", party = "LEFT,20,60",
		actionbars = "BOTTOM,0,40", buffs = "TOPRIGHT,-220,-10", targetCastbar = "BOTTOM,280,215",
	},
})

Def("RANGED", {
	label = "Damage (ranged / hunter)",
	desc = "Like melee, with your cast bar centred above the action bars.",
	inherit = "MELEE",
	values = { ["unitframes.player.castbarCentre"] = true },
	movers = { playerCastbar = "BOTTOM,0,190" },
})

Def("CASTER", {
	label = "Damage (caster)",
	desc = "Cast bar centred above the action bars, mana tick bar on the player frame.",
	inherit = "RANGED",
	values = { ["unitframes.player.manaTick"] = true },
})

Def("TANK", {
	label = "Tank",
	desc = "Threat colours on nameplates (off-tank aware), big target cast bar for interrupts, incoming heals shown.",
	inherit = "MELEE",
	values = { ["nameplates.threatColors"] = true, ["unitframes.healPrediction"] = true, ["unitframes.target.bigCastbar"] = true },
	movers = { targetCastbar = "CENTER,0,-120" },
})

Def("HEALER", {
	label = "Healer",
	desc = "Large party/raid frames bottom-centre above your bars, debuffs you can dispel highlighted, incoming heals and HoT indicators, cast bar centred.",
	values = {
		["unitframes.raid.width"] = 92, ["unitframes.raid.height"] = 46, ["unitframes.raid.debuffs"] = true,
		["unitframes.raid.dispelHighlight"] = true, ["unitframes.raid.hotIndicators"] = true,
		["unitframes.healPrediction"] = true, ["unitframes.player.castbarCentre"] = true, ["unitframes.player.manaTick"] = true,
		["nameplates.threatColors"] = false, ["nameplates.friendlyNamesOnly"] = true, ["actionbars.rows"] = 2,
	},
	movers = {
		player = "BOTTOM,-330,300", target = "BOTTOM,330,300", raid = "BOTTOM,0,170", party = "BOTTOM,0,170",
		actionbars = "BOTTOM,0,40", buffs = "TOPRIGHT,-220,-10", playerCastbar = "BOTTOM,0,140", targetCastbar = "BOTTOM,330,265",
	},
})

-- Class extras applied on top of any role.
P.class = {
	WARRIOR = { ["actionbars.stanceBar"] = true },
	PALADIN = { ["actionbars.stanceBar"] = true }, -- auras live on the stance bar
	HUNTER = { ["actionbars.petBar"] = true, ["unitframes.pet.happiness"] = true, ["infobar.ammo"] = true },
	ROGUE = { ["unitframes.player.comboPoints"] = true, ["unitframes.player.energyTick"] = true },
	PRIEST = { ["unitframes.player.manaTick"] = true },
	SHAMAN = { ["unitframes.player.manaTick"] = true },
	MAGE = { ["unitframes.player.manaTick"] = true },
	WARLOCK = { ["actionbars.petBar"] = true, ["infobar.shards"] = true, ["unitframes.player.manaTick"] = true },
	DRUID = { ["actionbars.stanceBar"] = true, ["unitframes.player.comboPoints"] = true, ["unitframes.player.energyTick"] = true },
}

local function Lookup(preset, path, field, depth)
	local p = P.list[preset]
	if not p or (depth or 0) > 5 then return nil end
	local v = p[field] and p[field][path]
	if v ~= nil then return v end
	if p.inherit then return Lookup(p.inherit, path, field, (depth or 0) + 1) end
end

function P.Value(preset, path)
	local v = Lookup(preset, path, "values")
	if v ~= nil then return v end
	local _, class = UnitClass("player")
	local c = P.class[class or ""]
	return c and c[path]
end

function P.Mover(preset, key) return Lookup(preset, key, "movers") end

-- Sensible default before the AI or player chooses.
function P.Suggest()
	local _, class = UnitClass("player")
	local roles = ns.Forever.roles[class or ""] or { "MELEE" }
	local first = roles[1]
	if first == "HEALER" and class == "PRIEST" then return "HEALER" end
	if class == "MAGE" or class == "WARLOCK" then return "CASTER" end
	if class == "HUNTER" then return "RANGED" end
	if class == "WARRIOR" then return "MELEE" end
	return (first == "CASTER" and "CASTER") or (first == "TANK" and "TANK") or (first == "HEALER" and "HEALER") or "MELEE"
end

function P.Describe()
	local out = {}
	for id, p in pairs(P.list) do out[#out + 1] = { id = id, label = p.label, desc = p.desc, inherit = p.inherit } end
	table.sort(out, function(a, b) return a.id < b.id end)
	return out
end
