-- Unit frames: player, target, target of target, focus, pet. Our own implementation (no oUF).
-- Secret-safe by construction: health/power/cast values only ever go into widgets
-- (SetMinMaxValues/SetValue/SetTimerDuration/SetFormattedText); Lua never compares them.
local _, ns = ...
local UF = ns:NewModule("UnitFrames", 20)
ns.UnitFrames = UF
local Safe, Style, Settings = ns.Safe, ns.Style, ns.Settings
local D = Settings.Define

-- settings -------------------------------------------------------------------------------
D("unitframes.enabled", { default = true, type = "boolean", basic = true, label = "Unit frames", desc = "Replace Blizzard's player/target/focus/pet frames (reload)", module = "UnitFrames" })
D("unitframes.width", { default = 230, type = "number", min = 120, max = 400, step = 2, basic = true, label = "Player/target width", module = "UnitFrames" })
D("unitframes.height", { default = 42, type = "number", min = 20, max = 90, step = 1, basic = true, label = "Player/target height", module = "UnitFrames" })
D("unitframes.powerHeight", { default = 8, type = "number", min = 0, max = 24, step = 1, label = "Power bar height", desc = "0 hides it", module = "UnitFrames" })
D("unitframes.smallWidth", { default = 120, type = "number", min = 60, max = 240, step = 2, label = "Target of target / pet / focus width", module = "UnitFrames" })
D("unitframes.classColor", { default = true, type = "boolean", basic = true, label = "Class-coloured health", desc = "Off = dark bars with coloured health text", module = "UnitFrames" })
D("unitframes.healthText", { default = "percent", type = "choice", choices = { "percent", "value", "both", "missing", "none" }, basic = true, label = "Health text", module = "UnitFrames" })
D("unitframes.rangeAlpha", { default = 0.45, type = "number", min = 0.1, max = 1, step = 0.05, label = "Out-of-range fade", module = "UnitFrames" })
D("unitframes.healPrediction", { default = false, type = "boolean", label = "Incoming heals", module = "UnitFrames" })
D("unitframes.player.castbarCentre", { default = false, type = "boolean", basic = true, label = "Player cast bar in the centre", module = "UnitFrames" })
D("unitframes.player.manaTick", { default = false, type = "boolean", label = "Mana regen / 5-second rule tick", module = "UnitFrames" })
D("unitframes.player.energyTick", { default = false, type = "boolean", label = "Energy tick", module = "UnitFrames" })
D("unitframes.player.comboPoints", { default = false, type = "boolean", label = "Combo points", module = "UnitFrames" })
D("unitframes.target.bigCastbar", { default = false, type = "boolean", label = "Big target cast bar (interrupts)", module = "UnitFrames" })
D("unitframes.pet.happiness", { default = false, type = "boolean", label = "Hunter pet happiness colour", module = "UnitFrames" })

UF.frames = {}
local colors = {
	health = { 0.22, 0.24, 0.26 }, back = { 0.06, 0.06, 0.07 },
	power = { MANA = { 0.25, 0.5, 0.95 }, RAGE = { 0.85, 0.2, 0.2 }, ENERGY = { 0.95, 0.85, 0.3 }, FOCUS = { 0.9, 0.55, 0.25 } },
	cast = { 0.31, 0.76, 0.97 }, noInterrupt = { 0.6, 0.6, 0.6 },
	reaction = { [1] = { 0.8, 0.25, 0.2 }, [2] = { 0.8, 0.25, 0.2 }, [3] = { 0.85, 0.45, 0.2 }, [4] = { 0.9, 0.8, 0.3 }, [5] = { 0.3, 0.75, 0.3 }, [6] = { 0.3, 0.75, 0.3 }, [7] = { 0.3, 0.75, 0.3 }, [8] = { 0.3, 0.75, 0.3 } },
}
UF.colors = colors

local units = {
	player = { label = "Player", default = "BOTTOM,-280,250", big = true, castbar = true },
	target = { label = "Target", default = "BOTTOM,280,250", big = true, castbar = true },
	targettarget = { label = "Target of target", default = "BOTTOM,440,212", poll = true },
	focus = { label = "Focus", default = "BOTTOM,-440,330", castbar = true },
	pet = { label = "Pet", default = "BOTTOM,-440,212" },
}
UF.units = units

-- element updates (each safe with secret values) ------------------------------------------
local function UnitColor(unit)
	if UnitIsPlayer(unit) then
		local _, class = UnitClass(unit)
		local c = class and Safe.ClassColor(class)
		if c then return c.r or c[1], c.g or c[2], c.b or c[3] end
	end
	local r = UnitReaction and UnitReaction(unit, "player")
	if Safe.CanUse(r) and r and colors.reaction[r] then local c = colors.reaction[r] return c[1], c[2], c[3] end
	return 0.5, 0.5, 0.5
end

function UF.UpdateHealth(f)
	local u = f.unit
	local hp = f.Health
	hp:SetMinMaxValues(0, UnitHealthMax(u))
	local interp = Enum and Enum.StatusBarInterpolation and Enum.StatusBarInterpolation.ExponentialEaseOut
	if interp then hp:SetValue(UnitHealth(u), interp) else hp:SetValue(UnitHealth(u)) end
	local mode = Settings.Get(f.healthTextKey or "unitframes.healthText")
	local t = f.HealthText
	if UnitIsDeadOrGhost and Safe.CanUse(UnitIsDeadOrGhost(u)) and UnitIsDeadOrGhost(u) then
		t:SetText("Dead")
	elseif UnitIsConnected and Safe.CanUse(UnitIsConnected(u)) and not UnitIsConnected(u) then
		t:SetText("Offline")
	elseif mode == "percent" then
		t:SetFormattedText("%d%%", Safe.HealthPercent(u))
	elseif mode == "value" then
		t:SetText(Safe.Short(UnitHealth(u)))
	elseif mode == "both" then
		t:SetFormattedText("%s | %d%%", Safe.Short(UnitHealth(u)), Safe.HealthPercent(u))
	elseif mode == "missing" then
		t:SetText(UnitHealthMissing and Safe.Wrap(Safe.HideZero(UnitHealthMissing(u)), "-") or "")
	else
		t:SetText("")
	end
end

function UF.UpdateHealthColor(f)
	local u = f.unit
	if Settings.Get("unitframes.classColor") then
		local r, g, b = UnitColor(u)
		f.Health:SetStatusBarColor(r, g, b)
		f.HealthText:SetTextColor(1, 1, 1)
	else
		local c = colors.health
		f.Health:SetStatusBarColor(c[1], c[2], c[3])
		local r, g, b = UnitColor(u)
		f.HealthText:SetTextColor(r, g, b)
	end
	if f.unit == "pet" and Settings.Get("unitframes.pet.happiness") and GetPetHappiness then
		local h = GetPetHappiness()
		local hc = h == 1 and { 0.8, 0.25, 0.2 } or h == 2 and { 0.9, 0.8, 0.3 } or nil
		if hc then f.Health:SetStatusBarColor(hc[1], hc[2], hc[3]) end
	end
end

function UF.UpdatePower(f)
	if not f.Power or not f.Power:IsShown() then return end
	local u = f.unit
	local ptype, token = UnitPowerType(u)
	f.Power:SetMinMaxValues(0, UnitPowerMax(u, ptype))
	f.Power:SetValue(UnitPower(u, ptype))
	local c = (Safe.CanUse(token) and colors.power[token]) or colors.power.MANA
	f.Power:SetStatusBarColor(c[1], c[2], c[3])
end

function UF.UpdateName(f)
	local u = f.unit
	local name = UnitName(u)
	local lvl = UnitLevel(u)
	if f.Level then
		if Safe.CanUse(lvl) and lvl and lvl < 0 then f.Level:SetText("??") else f.Level:SetText(lvl or "") end
	end
	f.Name:SetText(name or "")
end

function UF.UpdateHealPrediction(f)
	if not f.Heal then return end
	if not Settings.Get("unitframes.healPrediction") then f.Heal:Hide() return end
	f.Heal:Show()
	f.Heal:SetMinMaxValues(0, UnitHealthMax(f.unit))
	local v = UnitGetIncomingHeals and UnitGetIncomingHeals(f.unit)
	if Safe.CanUse(v) then v = v or 0 end -- only test it when it isn't secret
	f.Heal:SetValue(v)
end

function UF.UpdateRange(f)
	if f.unit == "player" then f:SetAlpha(1) return end
	local alpha = Settings.Get("unitframes.rangeAlpha")
	if UnitInRange and (UnitInParty(f.unit) or UnitInRaid(f.unit)) then
		local inRange = UnitInRange(f.unit)
		if f.SetAlphaFromBoolean then f:SetAlphaFromBoolean(inRange, 1, alpha) return end
		if Safe.CanUse(inRange) then f:SetAlpha(inRange and 1 or alpha) return end
	end
	if CheckInteractDistance and not (InCombatLockdown and InCombatLockdown()) then
		local near = CheckInteractDistance(f.unit, 4)
		if Safe.CanUse(near) then f:SetAlpha(near and 1 or alpha) return end
	end
	f:SetAlpha(1)
end

function UF.UpdateRaidIcon(f)
	if not f.RaidIcon then return end
	local i = GetRaidTargetIndex(f.unit)
	if i and Safe.CanUse(i) then SetRaidTargetIconTexture(f.RaidIcon, i) f.RaidIcon:Show()
	elseif i and f.RaidIcon.SetSpriteSheetCell then f.RaidIcon:Hide()
	else f.RaidIcon:Hide() end
end

function UF.UpdateAll(f)
	if not UnitExists(f.unit) then return end
	UF.UpdateHealth(f)
	UF.UpdateHealthColor(f)
	UF.UpdatePower(f)
	UF.UpdateName(f)
	UF.UpdateHealPrediction(f)
	UF.UpdateRaidIcon(f)
	UF.UpdateRange(f)
	if f.Castbar then ns.Castbar.Update(f.Castbar) end
end

-- building --------------------------------------------------------------------------------
local function Size(f)
	local info = units[f.unit]
	local w = info.big and Settings.Get("unitframes.width") or Settings.Get("unitframes.smallWidth")
	local h = info.big and Settings.Get("unitframes.height") or math.floor(Settings.Get("unitframes.height") * 0.6)
	local ph = info.big and Settings.Get("unitframes.powerHeight") or 0
	return ns.Scale.Snap(w), ns.Scale.Snap(h), ns.Scale.Snap(ph)
end

function UF.Layout(f)
	local w, h, ph = Size(f)
	local m = ns.Scale.Snap(1)
	f:SetSize(w, h)
	f.Health:ClearAllPoints()
	f.Health:SetPoint("TOPLEFT", m, -m)
	f.Health:SetPoint("TOPRIGHT", -m, -m)
	if f.Power and ph > 0 then
		f.Power:Show()
		f.Health:SetHeight(h - ph - 3 * m)
		f.Power:ClearAllPoints()
		f.Power:SetPoint("BOTTOMLEFT", m, m)
		f.Power:SetPoint("BOTTOMRIGHT", -m, m)
		f.Power:SetHeight(ph)
	else
		if f.Power then f.Power:Hide() end
		f.Health:SetHeight(h - 2 * m)
	end
end

local function Build(unit)
	local info = units[unit]
	local name = "CGUI_" .. unit
	local f = CreateFrame("Button", name, UIParent, "SecureUnitButtonTemplate" .. (PingableUnitFrameTemplate and ", PingableUnitFrameTemplate" or ""))
	f.unit = unit
	f:SetAttribute("unit", unit)
	f:SetAttribute("*type1", "target")
	f:SetAttribute("*type2", "togglemenu")
	f:RegisterForClicks("AnyUp")
	Style.Panel(f, { alpha = 1 })
	Style.HoverAccent(f)

	f.Health = CreateFrame("StatusBar", nil, f)
	f.Health:SetStatusBarTexture(Style.bar)
	local bg = f.Health:CreateTexture(nil, "BACKGROUND")
	bg:SetAllPoints()
	bg:SetTexture(Style.blank)
	bg:SetVertexColor(colors.back[1], colors.back[2], colors.back[3], 1)

	if info.big then
		f.Power = CreateFrame("StatusBar", nil, f)
		f.Power:SetStatusBarTexture(Style.bar)
		local pbg = f.Power:CreateTexture(nil, "BACKGROUND")
		pbg:SetAllPoints()
		pbg:SetTexture(Style.blank)
		pbg:SetVertexColor(0, 0, 0, 1)
		f.Heal = CreateFrame("StatusBar", nil, f.Health)
		f.Heal:SetAllPoints(f.Health)
		f.Heal:SetStatusBarTexture(Style.blank)
		f.Heal:SetStatusBarColor(0.3, 0.9, 0.4, 0.35)
		f.Heal:SetFrameLevel(f.Health:GetFrameLevel())
		f.Heal:Hide()
	end

	local over = CreateFrame("Frame", nil, f)
	over:SetAllPoints(f.Health)
	over:SetFrameLevel(f.Health:GetFrameLevel() + 2)
	f.Name = Style.Text(over, info.big and 13 or 11, "OUTLINE")
	f.Name:SetPoint("LEFT", 6, 0)
	f.Name:SetJustifyH("LEFT")
	f.HealthText = Style.Text(over, info.big and 13 or 11, "OUTLINE")
	f.HealthText:SetPoint("RIGHT", -6, 0)
	f.Name:SetPoint("RIGHT", f.HealthText, "LEFT", -4, 0)
	f.Name:SetWordWrap(false)
	if info.big then
		f.Level = Style.Text(over, 11, "OUTLINE")
		f.Level:SetPoint("BOTTOMLEFT", f, "TOPLEFT", 1, 3)
	end
	f.RaidIcon = over:CreateTexture(nil, "OVERLAY")
	f.RaidIcon:SetSize(18, 18)
	f.RaidIcon:SetPoint("CENTER", f, "TOP", 0, 0)
	f.RaidIcon:SetTexture("Interface\\TargetingFrame\\UI-RaidTargetingIcons")
	f.RaidIcon:Hide()

	UF.Layout(f)
	if info.castbar then f.Castbar = ns.Castbar.Create(f) end

	RegisterUnitWatch(f)
	f:SetScript("OnShow", UF.UpdateAll)
	UF.frames[unit] = f
	ns.Movers.Register(unit, f, info.default, info.label)
	return f
end

-- events ----------------------------------------------------------------------------------
local byUnit = UF.frames
local function ForUnit(unit, fn)
	local f = unit and byUnit[unit]
	if f and f:IsShown() then fn(f) end
end

local unitEvents = {
	UNIT_HEALTH = UF.UpdateHealth, UNIT_MAXHEALTH = UF.UpdateHealth,
	UNIT_POWER_UPDATE = UF.UpdatePower, UNIT_MAXPOWER = UF.UpdatePower, UNIT_DISPLAYPOWER = UF.UpdatePower,
	UNIT_NAME_UPDATE = UF.UpdateName, UNIT_LEVEL = UF.UpdateName,
	UNIT_FACTION = UF.UpdateHealthColor, UNIT_HEAL_PREDICTION = UF.UpdateHealPrediction,
	UNIT_HAPPINESS = UF.UpdateHealthColor, UNIT_CONNECTION = UF.UpdateHealth,
	UNIT_IN_RANGE_UPDATE = UF.UpdateRange,
}

local function HideBlizzard()
	local hidden = ns.hiddenParent or CreateFrame("Frame")
	hidden:Hide()
	ns.hiddenParent = hidden
	for _, n in ipairs({ "PlayerFrame", "TargetFrame", "FocusFrame", "PetFrame", "TargetFrameToT" }) do
		local fr = _G[n]
		if fr then
			fr:UnregisterAllEvents()
			fr:SetParent(hidden)
		end
	end
end

function UF:Enabled() return Settings.Get("unitframes.enabled") end

function UF:Init()
	for unit in pairs(units) do Build(unit) end
	ns.SecureQueue.Run(HideBlizzard, "uf:hideblizzard")
	for ev, fn in pairs(unitEvents) do
		ns:On(ev, function(_, unit)
			ForUnit(unit, fn)
			if unit == "target" then ForUnit("targettarget", fn) end
		end)
	end
	ns:On("PLAYER_TARGET_CHANGED", function() ForUnit("target", UF.UpdateAll) ForUnit("targettarget", UF.UpdateAll) end)
	ns:On("PLAYER_FOCUS_CHANGED", function() ForUnit("focus", UF.UpdateAll) end)
	ns:On("UNIT_PET", function(_, unit) if unit == "player" then ForUnit("pet", UF.UpdateAll) end end)
	ns:On("UNIT_TARGET", function(_, unit) if unit == "target" then ForUnit("targettarget", UF.UpdateAll) end end)
	ns:On("RAID_TARGET_UPDATE", function() for _, f in pairs(byUnit) do if f:IsShown() then UF.UpdateRaidIcon(f) end end end)
	ns:On("PLAYER_ENTERING_WORLD", function() for _, f in pairs(byUnit) do if f:IsShown() then UF.UpdateAll(f) end end end)
	-- target of target has no events of its own: light poll while shown
	local tot = byUnit.targettarget
	local acc = 0
	tot:HookScript("OnUpdate", function(self, el)
		acc = acc + el
		if acc > 0.25 then acc = 0 UF.UpdateAll(self) end
	end)
end

function UF:Refresh()
	for _, f in pairs(byUnit) do
		UF.Layout(f)
		if f.Castbar then ns.Castbar.Layout(f.Castbar) end
		if f:IsShown() then UF.UpdateAll(f) end
	end
end
