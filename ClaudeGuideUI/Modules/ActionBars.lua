-- Action bars: our own secure buttons on the standard action slots, so your existing layout and
-- the guide's bar plans carry over unchanged.
--   main bar: slots 1-12, paged by stance/form/Shadowform and Shift+number pages
--   bar2 = bottom left (61-72)  bar3 = bottom right (49-60)  right = 25-36  right2 = 37-48
-- Keys: your normal WoW keybinds (Action Button 1, Bottom Left Bar 1, ...) are redirected to these
-- buttons with override bindings, so rebinding in the game's menu just works.
-- OFF by default until tested in game: /cgui set actionbars.enabled true, then /reload.
local _, ns = ...
local Act = ns.Forever.Action
local AB = ns:NewModule("ActionBars", 23)
ns.ActionBars = AB
local Settings, Style, Safe = ns.Settings, ns.Style, ns.Safe
local D = Settings.Define

D("actionbars.enabled", { default = false, type = "boolean", basic = true, label = "Action bars", desc = "Replace Blizzard's action bars (reload). Off until you've tried it.", module = "ActionBars" })
D("actionbars.size", { default = 36, type = "number", min = 24, max = 60, step = 1, basic = true, label = "Button size", module = "ActionBars" })
D("actionbars.spacing", { default = 3, type = "number", min = 0, max = 12, step = 1, label = "Button gap", module = "ActionBars" })
D("actionbars.rows", { default = 3, type = "number", min = 1, max = 3, step = 1, basic = true, label = "Bottom rows", desc = "1 = main bar, 2 = + bottom left, 3 = + bottom right", module = "ActionBars" })
D("actionbars.sideBars", { default = 1, type = "number", min = 0, max = 2, step = 1, label = "Right-side bars", module = "ActionBars" })
D("actionbars.sideFade", { default = true, type = "boolean", label = "Fade side bars until hovered", module = "ActionBars" })
D("actionbars.hotkeys", { default = true, type = "boolean", label = "Show keybinds", module = "ActionBars" })
D("actionbars.macroNames", { default = false, type = "boolean", label = "Show macro names", module = "ActionBars" })
D("actionbars.stanceBar", { default = false, type = "boolean", label = "Stance / form / aura bar", module = "ActionBars" })
D("actionbars.petBar", { default = false, type = "boolean", label = "Pet bar", module = "ActionBars" })

AB.bars, AB.buttons = {}, {}

local BARS = {
	{ key = "bar1", first = 1, binding = "ACTIONBUTTON", label = "Main bar", paged = true },
	{ key = "bar2", first = 61, binding = "MULTIACTIONBAR1BUTTON", label = "Bottom left bar", row = 2 },
	{ key = "bar3", first = 49, binding = "MULTIACTIONBAR2BUTTON", label = "Bottom right bar", row = 3 },
	{ key = "right", first = 25, binding = "MULTIACTIONBAR3BUTTON", label = "Right bar", side = 1 },
	{ key = "right2", first = 37, binding = "MULTIACTIONBAR4BUTTON", label = "Right bar 2", side = 2 },
}
AB.BARS = BARS

-- Paging driver: possess (Mind Control) -> 11, Shift+number pages, then class forms, else 1.
function AB.PageDriver(class)
	return "[possessbar][bonusbar:5] 11; [bar:2] 2; [bar:3] 3; [bar:4] 4; [bar:5] 5; [bar:6] 6; " .. (ns.Forever.paging[class or ""] or "") .. " 1"
end

local SHORT = { { "SHIFT%-", "S" }, { "CTRL%-", "C" }, { "ALT%-", "A" }, { "BUTTON", "M" }, { "MOUSEWHEELUP", "MwU" }, { "MOUSEWHEELDOWN", "MwD" },
	{ "NUMPAD", "N" }, { "PAGEUP", "PU" }, { "PAGEDOWN", "PD" }, { "SPACE", "Sp" }, { "INSERT", "Ins" }, { "DELETE", "Del" } }
function AB.ShortKey(key)
	if not key then return "" end
	for _, r in ipairs(SHORT) do key = key:gsub(r[1], r[2]) end
	return key
end

-- Visual update (insecure; never touches attributes) --------------------------------------
local function Slot(b) return b:GetAttribute("action") or b.first end

function AB.UpdateCooldown(b)
	local slot = Slot(b)
	local cd = b.Cooldown
	if C_ActionBar and C_ActionBar.GetActionCooldownDuration and cd.SetCooldownFromDurationObject then
		local ok = pcall(cd.SetCooldownFromDurationObject, cd, C_ActionBar.GetActionCooldownDuration(slot))
		if ok then return end
	end
	local start, duration = Act.GetActionCooldown(slot)
	if Safe.CanUse(start) and Safe.CanUse(duration) then
		if start and duration and duration > 0 then cd:SetCooldown(start, duration) else cd:Clear() end
	else
		pcall(cd.SetCooldown, cd, start, duration) -- widget accepts secret numbers
	end
end

function AB.UpdateUsable(b)
	local usable, noMana = Act.IsUsableAction(Slot(b))
	if not (Safe.CanUse(usable) and Safe.CanUse(noMana)) then b.Icon:SetVertexColor(1, 1, 1) return end
	if usable then b.Icon:SetVertexColor(1, 1, 1)
	elseif noMana then b.Icon:SetVertexColor(0.35, 0.45, 0.9)
	else b.Icon:SetVertexColor(0.4, 0.4, 0.4) end
end

function AB.UpdateRange(b, inRange)
	if inRange == nil then
		local slot = Slot(b)
		if not Act.ActionHasRange(slot) then b.HotKey:SetTextColor(0.9, 0.9, 0.9) return end
		inRange = Act.IsActionInRange(slot)
	end
	if not Safe.CanUse(inRange) then return end
	if inRange == false then b.HotKey:SetTextColor(0.95, 0.25, 0.2) else b.HotKey:SetTextColor(0.9, 0.9, 0.9) end
end

function AB.UpdateState(b)
	local slot = Slot(b)
	b:SetChecked((Act.IsCurrentAction(slot) or Act.IsAutoRepeatAction(slot)) and true or false)
end

function AB.UpdateCount(b)
	local slot = Slot(b)
	if C_ActionBar and C_ActionBar.GetActionDisplayCount then
		b.Count:SetText(C_ActionBar.GetActionDisplayCount(slot))
		return
	end
	local n = Act.GetActionCount(slot)
	if (Act.IsConsumableAction(slot) or Act.IsStackableAction(slot)) and Safe.CanUse(n) then
		b.Count:SetText(n > 9999 and "*" or n)
	else
		b.Count:SetText("")
	end
end

function AB.UpdateHotkey(b)
	if not Settings.Get("actionbars.hotkeys") then b.HotKey:SetText("") return end
	b.HotKey:SetText(AB.ShortKey(GetBindingKey(b.bindName)))
end

function AB.Update(b)
	local slot = Slot(b)
	local tex = Act.HasAction(slot) and Act.GetActionTexture(slot)
	if tex then
		b.Icon:SetTexture(tex)
		b.Icon:Show()
		b:SetAlpha(1)
		AB.UpdateCooldown(b)
		AB.UpdateUsable(b)
		AB.UpdateState(b)
		AB.UpdateCount(b)
		AB.UpdateRange(b)
		b.Name:SetText(Settings.Get("actionbars.macroNames") and (GetActionText(slot) or "") or "")
	else
		b.Icon:Hide()
		b.Cooldown:Clear()
		b.Count:SetText("")
		b.Name:SetText("")
		b:SetChecked(false)
		b:SetAlpha(AB.dragging and 1 or 0.35)
	end
	AB.UpdateHotkey(b)
end

-- Buttons ------------------------------------------------------------------------------------
local function MakeButton(bar, i, info)
	local name = "CGUI_" .. info.key .. "Button" .. i
	local b = CreateFrame("CheckButton", name, bar, "SecureActionButtonTemplate")
	b.first = info.first + i - 1
	b.bindName = info.binding .. i
	b:SetAttribute("type", "action")
	b:SetAttribute("action", b.first)
	b:SetAttribute("index", i)
	b:SetAttribute("checkselfcast", true)
	b:SetAttribute("checkfocuscast", true)
	b:RegisterForClicks("AnyUp")
	b:RegisterForDrag("LeftButton", "RightButton")
	if info.paged then
		b:SetAttribute("_childupdate-page", [[ self:SetAttribute("action", (message - 1) * 12 + self:GetAttribute("index")) ]])
	end
	Style.Panel(b, { alpha = 1 })
	Style.HoverAccent(b)
	b.Icon = b:CreateTexture(nil, "ARTWORK")
	local m = ns.Scale.Snap(1)
	b.Icon:SetPoint("TOPLEFT", m, -m)
	b.Icon:SetPoint("BOTTOMRIGHT", -m, m)
	Style.CropIcon(b.Icon)
	b.Cooldown = CreateFrame("Cooldown", nil, b, "CooldownFrameTemplate")
	b.Cooldown:SetAllPoints(b.Icon)
	b.Cooldown:SetDrawEdge(false)
	b.HotKey = Style.Text(b, 11, "OUTLINE")
	b.HotKey:SetPoint("TOPRIGHT", -2, -3)
	b.Count = Style.Text(b, 12, "OUTLINE")
	b.Count:SetPoint("BOTTOMRIGHT", -2, 3)
	b.Name = Style.Text(b, 9, "OUTLINE")
	b.Name:SetPoint("BOTTOM", 0, 2)
	local checked = b:CreateTexture(nil, "OVERLAY")
	checked:SetAllPoints(b.Icon)
	checked:SetColorTexture(1, 1, 1, 0.2)
	b:SetCheckedTexture(checked)
	local pushed = b:CreateTexture(nil, "OVERLAY")
	pushed:SetAllPoints(b.Icon)
	pushed:SetColorTexture(1, 0.82, 0.1, 0.25)
	b:SetPushedTexture(pushed)
	b:SetScript("OnEnter", function(self)
		if GameTooltip:IsForbidden() then return end
		GameTooltip_SetDefaultAnchor(GameTooltip, self)
		GameTooltip:SetAction(Slot(self))
	end)
	b:SetScript("OnLeave", function() GameTooltip:Hide() end)
	b:SetScript("OnDragStart", function(self)
		if InCombatLockdown() then return end
		if LOCK_ACTIONBAR == "1" and not IsModifiedClick("PICKUPACTION") then return end
		Act.PickupAction(Slot(self))
		AB.Update(self)
	end)
	b:SetScript("OnReceiveDrag", function(self)
		if InCombatLockdown() then return end
		PlaceAction(Slot(self))
		AB.Update(self)
	end)
	b:HookScript("OnAttributeChanged", function(self, key) if key == "action" then AB.Update(self) end end)
	AB.buttons[#AB.buttons + 1] = b
	return b
end

local function LayoutBar(bar)
	local size = ns.Scale.Snap(Settings.Get("actionbars.size"))
	local gap = ns.Scale.Snap(Settings.Get("actionbars.spacing"))
	local vertical = bar.info.side ~= nil
	for i, b in ipairs(bar.buttons) do
		b:SetSize(size, size)
		b:ClearAllPoints()
		if vertical then b:SetPoint("TOP", bar, "TOP", 0, -(i - 1) * (size + gap))
		else b:SetPoint("LEFT", bar, "LEFT", (i - 1) * (size + gap), 0) end
	end
	if vertical then bar:SetSize(size, 12 * size + 11 * gap) else bar:SetSize(12 * size + 11 * gap, size) end
end

local function Visible(info)
	if info.row then return Settings.Get("actionbars.rows") >= info.row end
	if info.side then return Settings.Get("actionbars.sideBars") >= info.side end
	return true
end

local DEFAULT_POS = { bar1 = "BOTTOM,0,40", bar2 = "BOTTOM,0,80", bar3 = "BOTTOM,0,120", right = "RIGHT,-4,0", right2 = "RIGHT,-44,0" }

local function MakeBar(info)
	local bar = CreateFrame("Frame", "CGUI_" .. info.key, UIParent, "SecureHandlerStateTemplate")
	bar.info = info
	bar.buttons = {}
	for i = 1, 12 do bar.buttons[i] = MakeButton(bar, i, info) end
	if info.paged then
		bar:SetAttribute("_onstate-page", [[
			self:SetAttribute("actionpage", newstate)
			control:ChildUpdate("page", newstate)
		]])
		local _, class = UnitClass("player")
		RegisterStateDriver(bar, "page", AB.PageDriver(class))
	end
	RegisterStateDriver(bar, "visibility", Visible(info) and "[petbattle] hide; show" or "hide")
	LayoutBar(bar)
	if info.side then
		bar:SetScript("OnEnter", nil)
		local function Fade(alpha) if Settings.Get("actionbars.sideFade") then bar:SetAlpha(alpha) end end
		for _, b in ipairs(bar.buttons) do
			b:HookScript("OnEnter", function() Fade(1) end)
			b:HookScript("OnLeave", function() Fade(0.15) end)
		end
		if Settings.Get("actionbars.sideFade") then bar:SetAlpha(0.15) end
	end
	AB.bars[info.key] = bar
	ns.Movers.Register(info.key, bar, DEFAULT_POS[info.key], info.label)
	return bar
end

-- Keybinds: redirect the game's own bindings to our buttons (override bindings, no saving).
function AB.Bind()
	if InCombatLockdown() then AB.needBind = true return end
	for _, bar in pairs(AB.bars) do
		ClearOverrideBindings(bar)
		for _, b in ipairs(bar.buttons) do
			for _, key in ipairs({ GetBindingKey(b.bindName) }) do
				if key and key ~= "" then SetOverrideBindingClick(bar, false, key, b:GetName()) end
			end
			AB.UpdateHotkey(b)
		end
	end
	AB.needBind = false
end

local function HideBlizzard()
	local hidden = ns.hiddenParent or (function() local x = CreateFrame("Frame") x:Hide() ns.hiddenParent = x return x end)()
	for _, n in ipairs({ "MainMenuBar", "MainActionBar", "MultiBarBottomLeft", "MultiBarBottomRight", "MultiBarLeft", "MultiBarRight",
		"MainMenuBarArtFrame", "MainMenuBarArtFrameBackground", "OverrideActionBar" }) do
		local f = _G[n]
		if f then
			if f.UnregisterAllEvents then f:UnregisterAllEvents() end
			f:SetParent(hidden)
		end
	end
	-- keep the stance and pet bars alive and movable (they were children of the main bar)
	for key, n in pairs({ stance = "StanceBar", pet = "PetActionBar", stance2 = "StanceBarFrame", pet2 = "PetActionBarFrame" }) do
		local f = _G[n]
		if f then
			f:SetParent(UIParent)
			local short = key:gsub("2$", "")
			local on = Settings.Get(short == "stance" and "actionbars.stanceBar" or "actionbars.petBar")
			if not on then f:SetAlpha(0) else f:SetAlpha(1) end
			ns.Movers.Register(short .. "Bar", f, short == "stance" and "BOTTOM,-300,164" or "BOTTOM,300,164", short == "stance" and "Stance bar" or "Pet bar")
		end
	end
end

function AB:Enabled() return Settings.Get("actionbars.enabled") and not ns.Forever.GamepadActive() end

function AB:Init()
	for _, info in ipairs(BARS) do MakeBar(info) end
	ns.SecureQueue.Run(HideBlizzard, "ab:hideblizzard")
	AB.Bind()
	local function All(fn) for _, b in ipairs(AB.buttons) do if b:IsVisible() then fn(b) end end end
	ns:On("ACTIONBAR_SLOT_CHANGED", function(_, slot)
		for _, b in ipairs(AB.buttons) do if slot == 0 or Slot(b) == slot then AB.Update(b) end end
	end)
	ns:On("ACTIONBAR_UPDATE_COOLDOWN", function() All(AB.UpdateCooldown) end)
	ns:On("SPELL_UPDATE_COOLDOWN", function() All(AB.UpdateCooldown) end)
	ns:On("ACTIONBAR_UPDATE_USABLE", function() All(AB.UpdateUsable) end)
	ns:On("SPELL_UPDATE_USABLE", function() All(AB.UpdateUsable) end)
	ns:On("ACTIONBAR_UPDATE_STATE", function() All(AB.UpdateState) end)
	ns:On("START_AUTOREPEAT_SPELL", function() All(AB.UpdateState) end)
	ns:On("STOP_AUTOREPEAT_SPELL", function() All(AB.UpdateState) end)
	ns:On("BAG_UPDATE_DELAYED", function() All(AB.UpdateCount) end)
	ns:On("UPDATE_BINDINGS", AB.Bind)
	ns:On("PLAYER_REGEN_ENABLED", function() if AB.needBind then AB.Bind() end end)
	ns:On("PLAYER_ENTERING_WORLD", function() All(AB.Update) end)
	ns:On("ACTIONBAR_SHOWGRID", function() AB.dragging = true All(AB.Update) end)
	ns:On("ACTIONBAR_HIDEGRID", function() AB.dragging = false All(AB.Update) end)
	-- range: event-driven when the client offers it, else a light poll
	if C_ActionBar and C_ActionBar.EnableActionRangeCheck then
		for _, b in ipairs(AB.buttons) do pcall(C_ActionBar.EnableActionRangeCheck, Slot(b), true) end
		ns:On("ACTION_RANGE_CHECK_UPDATE", function(_, slot, inRange)
			for _, b in ipairs(AB.buttons) do if Slot(b) == slot then AB.UpdateRange(b, inRange) end end
		end)
	else
		local t = 0
		AB.bars.bar1:HookScript("OnUpdate", function(_, el)
			t = t + el
			if t < 0.2 then return end
			t = 0
			All(AB.UpdateRange)
		end)
	end
	All(AB.Update)
end

function AB:Refresh()
	for _, bar in pairs(AB.bars) do
		LayoutBar(bar)
		RegisterStateDriver(bar, "visibility", Visible(bar.info) and "[petbattle] hide; show" or "hide")
		bar:SetAlpha((bar.info.side and Settings.Get("actionbars.sideFade")) and 0.15 or 1)
	end
	for _, b in ipairs(AB.buttons) do AB.Update(b) end
end
