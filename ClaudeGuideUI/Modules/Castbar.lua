-- Cast bars for player / target / focus. Driven by Duration objects where the client has them
-- (UnitCastingDuration -> StatusBar:SetTimerDuration), so they keep working when cast times are
-- secret in combat. Non-interruptible casts: a pre-tinted shield shown via SetAlphaFromBoolean.
local _, ns = ...
local C = {}
ns.Castbar = C
local Safe, Style, Settings = ns.Safe, ns.Style, ns.Settings

local defaults = {
	player = { pos = "BOTTOM,-280,215", centre = "BOTTOM,0,190" },
	target = { pos = "BOTTOM,280,215", big = "CENTER,0,-120" },
	focus = { pos = "BOTTOM,-440,305" },
}

function C.DefaultPos(unit)
	local d = defaults[unit]
	if unit == "player" and Settings.Get("unitframes.player.castbarCentre") then return d.centre end
	if unit == "target" and Settings.Get("unitframes.target.bigCastbar") then return d.big end
	return d.pos
end

function C.Layout(bar)
	local unit = bar.unit
	local big = (unit == "target" and Settings.Get("unitframes.target.bigCastbar")) or (unit == "player" and Settings.Get("unitframes.player.castbarCentre"))
	local w = unit == "focus" and Settings.Get("unitframes.smallWidth") or Settings.Get("unitframes.width")
	if big then w = w * 1.2 end
	local h = big and 22 or 16
	bar:SetSize(ns.Scale.Snap(w - h - 2), ns.Scale.Snap(h))
	bar.Icon:SetSize(ns.Scale.Snap(h), ns.Scale.Snap(h))
	local item = ns.Movers.items[unit .. "Castbar"]
	if item then item.default = C.DefaultPos(unit) ns.Movers.Apply(unit .. "Castbar") end
end

function C.Create(parent)
	local unit = parent.unit
	local holder = CreateFrame("Frame", "CGUI_" .. unit .. "Castbar", UIParent)
	local bar = CreateFrame("StatusBar", nil, holder)
	bar.unit = unit
	bar.holder = holder
	bar:SetStatusBarTexture(Style.bar)
	local c = ns.UnitFrames.colors.cast
	bar:SetStatusBarColor(c[1], c[2], c[3])
	Style.Panel(bar, { alpha = 1 })
	bar.Icon = holder:CreateTexture(nil, "ARTWORK")
	Style.CropIcon(bar.Icon)
	bar.Icon:SetPoint("LEFT", holder, "LEFT", 0, 0)
	bar:SetPoint("LEFT", bar.Icon, "RIGHT", ns.Scale.Snap(2), 0)
	bar.Shield = bar:CreateTexture(nil, "OVERLAY")
	bar.Shield:SetAllPoints(bar:GetStatusBarTexture())
	bar.Shield:SetTexture(Style.blank)
	local n = ns.UnitFrames.colors.noInterrupt
	bar.Shield:SetVertexColor(n[1], n[2], n[3], 1)
	bar.Shield:SetAlpha(0)
	bar.Text = Style.Text(bar, 11, "OUTLINE")
	bar.Text:SetPoint("LEFT", 4, 0)
	bar.Text:SetPoint("RIGHT", -40, 0)
	bar.Text:SetJustifyH("LEFT")
	bar.Text:SetWordWrap(false)
	bar.Time = Style.Text(bar, 11, "OUTLINE")
	bar.Time:SetPoint("RIGHT", -4, 0)
	holder:SetScript("OnUpdate", function() C.OnUpdate(bar) end)
	holder:Hide()
	C.Layout(bar)
	holder:SetSize(bar:GetWidth() + bar.Icon:GetWidth() + 2, bar:GetHeight())
	ns.Movers.Register(unit .. "Castbar", holder, C.DefaultPos(unit), (unit:gsub("^%l", string.upper)) .. " cast bar")
	C.bars[unit] = bar
	return bar
end
C.bars = {}

local function Info(unit)
	local name, text, tex, startMS, endMS, _, _, notInterruptible, spellID = UnitCastingInfo(unit)
	if name then return "cast", name, tex, startMS, endMS, notInterruptible, spellID end
	name, text, tex, startMS, endMS, _, notInterruptible, spellID = UnitChannelInfo(unit)
	if name then return "channel", name, tex, startMS, endMS, notInterruptible, spellID end
end

function C.Update(bar)
	local unit = bar.unit
	local kind, name, tex, startMS, endMS, notInterruptible = Info(unit)
	if not kind then
		bar.kind = nil
		bar.holder:Hide()
		return
	end
	bar.kind = kind
	bar.Text:SetText(name)
	bar.Icon:SetTexture(tex)
	if bar.Shield.SetAlphaFromBoolean then
		bar.Shield:SetAlphaFromBoolean(notInterruptible, 0.85, 0)
	elseif Safe.CanUse(notInterruptible) then
		bar.Shield:SetAlpha(notInterruptible and 0.85 or 0)
	end
	local durationFn = kind == "cast" and UnitCastingDuration or UnitChannelDuration
	if bar.SetTimerDuration and durationFn then
		local dir = StatusBarTimerDirection and (kind == "cast" and StatusBarTimerDirection.ElapsedTime or StatusBarTimerDirection.RemainingTime)
		bar:SetTimerDuration(durationFn(unit), Enum and Enum.StatusBarInterpolation and Enum.StatusBarInterpolation.Immediate, dir)
		bar.manual = nil
	elseif Safe.CanUse(startMS) and Safe.CanUse(endMS) then
		bar.manual = { s = startMS / 1000, e = endMS / 1000 }
		bar:SetMinMaxValues(0, bar.manual.e - bar.manual.s)
	else
		bar.manual = nil
		bar:SetMinMaxValues(0, 1)
		bar:SetValue(1)
	end
	bar.holder:Show()
end

function C.OnUpdate(bar)
	if not bar.kind then return end
	if bar.manual then
		local now = GetTime()
		local m = bar.manual
		local v = bar.kind == "cast" and (now - m.s) or (m.e - now)
		bar:SetValue(v)
		local rem = m.e - now
		if rem < 0 then rem = 0 end
		bar.Time:SetFormattedText("%.1f", rem)
	elseif bar.GetTimerDuration then
		local d = bar:GetTimerDuration()
		if d and d.GetRemainingDuration then bar.Time:SetFormattedText("%.1f", d:GetRemainingDuration()) end
	end
end

local startEvents = { "UNIT_SPELLCAST_START", "UNIT_SPELLCAST_CHANNEL_START", "UNIT_SPELLCAST_DELAYED", "UNIT_SPELLCAST_CHANNEL_UPDATE",
	"UNIT_SPELLCAST_INTERRUPTIBLE", "UNIT_SPELLCAST_NOT_INTERRUPTIBLE" }
local stopEvents = { "UNIT_SPELLCAST_STOP", "UNIT_SPELLCAST_FAILED", "UNIT_SPELLCAST_INTERRUPTED", "UNIT_SPELLCAST_CHANNEL_STOP", "UNIT_SPELLCAST_SUCCEEDED" }

local function Hook()
	for _, ev in ipairs(startEvents) do
		ns:On(ev, function(_, unit) local b = C.bars[unit] if b then C.Update(b) end end)
	end
	for _, ev in ipairs(stopEvents) do
		ns:On(ev, function(_, unit)
			local b = C.bars[unit]
			if b then C.Update(b) end -- re-reads: a channel can follow a cast
		end)
	end
	ns:On("PLAYER_TARGET_CHANGED", function() if C.bars.target then C.Update(C.bars.target) end end)
	ns:On("PLAYER_FOCUS_CHANGED", function() if C.bars.focus then C.Update(C.bars.focus) end end)
	for _, n in ipairs({ "PlayerCastingBarFrame", "CastingBarFrame", "PetCastingBarFrame" }) do
		local f = _G[n]
		if f then ns.SecureQueue.Run(function() f:UnregisterAllEvents() f:Hide() if f.SetUnit then f:SetUnit(nil) end end, "hide:" .. n) end
	end
end
ns:On("CGUI_READY", function() if next(C.bars) then Hook() end end)
