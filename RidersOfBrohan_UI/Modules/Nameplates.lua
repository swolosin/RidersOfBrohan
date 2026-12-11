-- Nameplates: our bar inside each Blizzard plate (Blizzard's art is faded out, its plate frame
-- and click area stay, so targeting works as always). Secret-safe like the unit frames.
--   colours: hostile/neutral/friendly, class colours for players, threat colours (tank-aware)
--   quest marks: "!" + progress on mobs your quests still need (matched by name, no GUIDs)
local _, ns = ...
local NP = ns:NewModule("Nameplates", 24)
ns.Nameplates = NP
local Settings, Style, Safe = ns.Settings, ns.Style, ns.Safe
local UF = ns.UnitFrames
local D = Settings.Define

D("nameplates.enabled", { default = true, type = "boolean", basic = true, label = "Nameplates", desc = "Our nameplate style (reload)", module = "Nameplates" })
D("nameplates.width", { default = 120, type = "number", min = 60, max = 220, step = 2, basic = true, label = "Plate width", module = "Nameplates" })
D("nameplates.height", { default = 10, type = "number", min = 4, max = 24, step = 1, label = "Plate height", module = "Nameplates" })
D("nameplates.threatColors", { default = false, type = "boolean", basic = true, label = "Threat colours", desc = "Tank: green = you hold it, red = it's loose. Others: red = it's on you.", module = "Nameplates" })
D("nameplates.friendlyNamesOnly", { default = false, type = "boolean", label = "Friendly players: name only", module = "Nameplates" })
D("nameplates.questMarks", { default = true, type = "boolean", basic = true, label = "Quest marks", module = "Nameplates" })
D("nameplates.castbar", { default = true, type = "boolean", label = "Cast bars on plates", module = "Nameplates" })

NP.plates = {} -- unit -> our frame

local THREAT = {
	tank = { [0] = { 0.9, 0.2, 0.2 }, [1] = { 0.95, 0.6, 0.2 }, [2] = { 0.95, 0.6, 0.2 }, [3] = { 0.25, 0.8, 0.35 } },
	other = { [1] = { 0.95, 0.6, 0.2 }, [2] = { 0.95, 0.4, 0.2 }, [3] = { 0.9, 0.2, 0.2 } },
}

function NP.IsTank()
	local role = UnitGroupRolesAssigned and UnitGroupRolesAssigned("player")
	if Safe.CanUse(role) and role == "TANK" then return true end
	return Settings.profile and Settings.profile.preset == "TANK"
end

-- Pure part (tested): threat colour for a status (0-3) or nil for "use normal colour"
function NP.ThreatColor(status, tank)
	if not Settings.Get("nameplates.threatColors") or not Safe.CanUse(status) or status == nil then return nil end
	if tank then return THREAT.tank[status] end
	return THREAT.other[status]
end

-- Quest mark text for a unit name ("3/8") from the quest log, or nil
function NP.QuestMark(name)
	if not Settings.Get("nameplates.questMarks") or type(name) ~= "string" then return nil end
	local log = ROBUI_QuestLog and ROBUI_QuestLog() or NP.QuestLog()
	for _, q in ipairs(log) do
		for _, o in ipairs(q.objectives or {}) do
			if not o.done and o.text and o.text:find(name, 1, true) then
				return (o.have and o.need) and ("%d/%d"):format(o.have, o.need) or "!"
			end
		end
	end
	return nil
end

-- quest log objectives (cached; refreshed on QUEST_LOG_UPDATE)
local logCache
function NP.QuestLog()
	if logCache then return logCache end
	logCache = {}
	if not (C_QuestLog and C_QuestLog.GetNumQuestLogEntries) then return logCache end
	for i = 1, C_QuestLog.GetNumQuestLogEntries() do
		local info = C_QuestLog.GetInfo(i)
		if info and not info.isHeader and info.questID and info.questID > 0 then
			local q = { objectives = {} }
			for _, o in ipairs(C_QuestLog.GetQuestObjectives(info.questID) or {}) do
				q.objectives[#q.objectives + 1] = { text = o.text, done = o.finished, have = o.numFulfilled, need = o.numRequired }
			end
			logCache[#logCache + 1] = q
		end
	end
	return logCache
end

local function Build(plate)
	local f = CreateFrame("Frame", nil, plate)
	f:SetAllPoints(plate)
	f.Health = CreateFrame("StatusBar", nil, f)
	f.Health:SetStatusBarTexture(Style.bar)
	f.Health:SetPoint("CENTER", f, "CENTER", 0, 0)
	Style.Panel(f.Health, { alpha = 1 })
	local bg = f.Health:CreateTexture(nil, "BACKGROUND")
	bg:SetAllPoints()
	bg:SetTexture(Style.blank)
	bg:SetVertexColor(0.06, 0.06, 0.07, 1)
	f.Name = Style.Text(f, 11, "OUTLINE")
	f.Name:SetPoint("BOTTOM", f.Health, "TOP", 0, 3)
	f.Name:SetWordWrap(false)
	f.HealthText = Style.Text(f.Health, 9, "OUTLINE")
	f.HealthText:SetPoint("CENTER")
	f.Quest = Style.Text(f, 12, "OUTLINE")
	f.Quest:SetPoint("LEFT", f.Health, "RIGHT", 4, 0)
	f.Quest:SetTextColor(1, 0.82, 0.1)
	plate.cgui = f
	return f
end

function NP.Layout(f)
	local w = ns.Scale.Snap(Settings.Get("nameplates.width"))
	local h = ns.Scale.Snap(Settings.Get("nameplates.height"))
	f.Health:SetSize(w, h)
end

function NP.UpdateColor(f)
	local u = f.unit
	local c = NP.ThreatColor(UnitThreatSituation and UnitThreatSituation("player", u), NP.IsTank())
	if c and not UnitIsPlayer(u) and UnitCanAttack("player", u) then
		f.Health:SetStatusBarColor(c[1], c[2], c[3])
	else
		UF.UpdateHealthColor(f)
		f.HealthText:SetTextColor(1, 1, 1)
	end
end

function NP.Update(f)
	local u = f.unit
	if not u or not UnitExists(u) then return end
	local friendlyPlayer = UnitIsPlayer(u) and UnitIsFriend("player", u)
	local nameOnly = friendlyPlayer and Settings.Get("nameplates.friendlyNamesOnly")
	f.Health:SetShown(not nameOnly)
	NP.Layout(f)
	f.Name:SetText(UnitName(u))
	if not nameOnly then
		f.Health:SetMinMaxValues(0, UnitHealthMax(u))
		f.Health:SetValue(UnitHealth(u))
		NP.UpdateColor(f)
		local name = UnitName(u)
		f.Quest:SetText(not UnitIsPlayer(u) and Safe.CanUse(name) and NP.QuestMark(name) or "")
	else
		f.Quest:SetText("")
	end
end

local function Added(unit)
	local plate = C_NamePlate.GetNamePlateForUnit(unit)
	if not plate then return end -- forbidden plate (friendly plates in instances): Blizzard draws it
	local f = plate.cgui or Build(plate)
	f.unit = unit
	if plate.UnitFrame then plate.UnitFrame:SetAlpha(0) end
	f:Show()
	NP.plates[unit] = f
	NP.Update(f)
end

local function Removed(unit)
	local f = NP.plates[unit]
	if f then f.unit = nil f:Hide() end
	NP.plates[unit] = nil
end

function NP:Enabled() return Settings.Get("nameplates.enabled") and C_NamePlate ~= nil end

function NP:Init()
	ns:On("NAME_PLATE_UNIT_ADDED", function(_, unit) Added(unit) end)
	ns:On("NAME_PLATE_UNIT_REMOVED", function(_, unit) Removed(unit) end)
	local function ForUnit(unit, fn) local f = unit and NP.plates[unit] if f then fn(f) end end
	ns:On("UNIT_HEALTH", function(_, unit)
		ForUnit(unit, function(f) f.Health:SetMinMaxValues(0, UnitHealthMax(unit)) f.Health:SetValue(UnitHealth(unit)) end)
	end)
	ns:On("UNIT_MAXHEALTH", function(_, unit) ForUnit(unit, NP.Update) end)
	ns:On("UNIT_THREAT_LIST_UPDATE", function(_, unit) ForUnit(unit, NP.UpdateColor) end)
	ns:On("UNIT_THREAT_SITUATION_UPDATE", function() for _, f in pairs(NP.plates) do NP.UpdateColor(f) end end)
	ns:On("UNIT_FACTION", function(_, unit) ForUnit(unit, NP.Update) end)
	ns:On("QUEST_LOG_UPDATE", function() logCache = nil for _, f in pairs(NP.plates) do NP.Update(f) end end)
end

function NP:Refresh()
	for _, f in pairs(NP.plates) do NP.Update(f) end
end
