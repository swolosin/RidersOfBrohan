-- Everything that is special about the WoW Forever client lives here (one place, no flavour soup).
local _, ns = ...
local F = {}
ns.Forever = F

F.isForever = (WOW_PROJECT_CAMELOT ~= nil and WOW_PROJECT_ID == WOW_PROJECT_CAMELOT) or (select(4, GetBuildInfo()) or 0) >= 16000

-- Forever names are "First Last"; realm names come back empty.
function F.PlayerKey()
	local first, last
	if UnitNameUnmodified then first, last = UnitNameUnmodified("player") end
	if not first then first, last = UnitName("player") end
	return (last and last ~= "") and (first .. " " .. last) or (first or "?")
end

-- Bank: base bank + 8 bags (containers 6..14); bag slots live in the Characterbanktab container.
F.bankContainers = { 6, 7, 8, 9, 10, 11, 12, 13, 14 }
F.bagContainers = { 0, 1, 2, 3, 4 }

-- Action bar paging per class (state driver fragments, page numbers).
F.paging = {
	PRIEST = "[form:1] 7;",
	WARRIOR = "[bonusbar:1] 7; [bonusbar:2] 8; [bonusbar:3] 9;",
	DRUID = "[bonusbar:1,nostealth] 7; [bonusbar:1,stealth] 8; [bonusbar:3] 9; [bonusbar:2] 10; [bonusbar:4] 10;",
	ROGUE = "[bonusbar:1] 7;",
}
F.barConditions = "[overridebar] 14; [vehicleui][possessbar] 12; [shapeshift] 13; [bar:2] 2; [bar:3] 3; [bar:4] 4; [bar:5] 5; [bar:6] 6;"

-- Blizzard extras Forever adds that a clean minimap hides.
F.minimapKill = { "MinimapCompassTextureUnderlay" }
function F.MinimapExtras()
	local out = {}
	if MinimapCluster and MinimapCluster.DielFrame then table.insert(out, MinimapCluster.DielFrame) end
	for _, n in ipairs(F.minimapKill) do if _G[n] then table.insert(out, _G[n]) end end
	return out
end

-- Classic-style mechanics present in Forever.
F.energyTick = 2.0       -- seconds between energy ticks
F.manaRule = 5.0         -- five-second rule
F.maxRaidGroups = 8

F.classes = { "WARRIOR", "PALADIN", "HUNTER", "ROGUE", "PRIEST", "SHAMAN", "MAGE", "WARLOCK", "DRUID" }
F.roles = {
	WARRIOR = { "TANK", "MELEE" },
	PALADIN = { "HEALER", "TANK", "MELEE" },
	HUNTER = { "RANGED" },
	ROGUE = { "MELEE" },
	PRIEST = { "HEALER", "CASTER" },
	SHAMAN = { "HEALER", "CASTER", "MELEE" },
	MAGE = { "CASTER" },
	WARLOCK = { "CASTER" },
	DRUID = { "HEALER", "TANK", "MELEE", "CASTER" },
}

function F.GamepadActive()
	return C_GamePad and C_GamePad.IsEnabled and C_GamePad.IsEnabled() and GetCVarBool and GetCVarBool("GamePadEnable") or false
end

-- Action API across client generations. Modern clients moved these into C_ActionBar (some with
-- table results); older ones keep the globals. Resolve once, always call through F.Action.
-- Looked up lazily so tests/clients that define them later still work.
local CAB = setmetatable({}, { __index = function(_, k) return C_ActionBar and C_ActionBar[k] end })
F.Action = {}
local A = F.Action
for _, name in ipairs({ "HasAction", "GetActionTexture", "IsUsableAction", "IsActionInRange", "IsCurrentAction",
	"IsAutoRepeatAction", "IsConsumableAction", "IsStackableAction", "ActionHasRange", "PickupAction" }) do
	A[name] = function(...)
		local fn = CAB[name] or _G[name]
		if fn then return fn(...) end
	end
end
-- count of a consumable action (charges/uses)
function A.GetActionCount(slot)
	local fn = CAB.GetActionUseCount or _G.GetActionCount
	return fn and fn(slot) or 0
end
-- start, duration (numbers or secrets) from either the table API or the old 3-value one
function A.GetActionCooldown(slot)
	if CAB.GetActionCooldown then
		local info = CAB.GetActionCooldown(slot)
		if type(info) == "table" then return info.startTime, info.duration end
		return info
	end
	if _G.GetActionCooldown then return _G.GetActionCooldown(slot) end
end
