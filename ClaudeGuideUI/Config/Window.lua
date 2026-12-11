-- The settings window: small and calm. Built from the settings schema, so every option the AI
-- can set is here too, and nothing exists only in code.
--   top: layout cards (Melee / Ranged / Caster / Tank / Healer)
--   left: modules   right: that module's basic settings (+ Advanced switch)
--   bottom: Move frames · Ask AI to set up · Reset module
local _, ns = ...
local W = {}
ns.Config = W
local Settings, Style = ns.Settings, ns.Style

local WIDTH, HEIGHT = 640, 470
local MODULE_ORDER = { "Style", "UnitFrames", "GroupFrames", "Auras", "ActionBars", "Nameplates", "InfoBar", "Minimap", "Tooltip", "Bags", "Chat", "Scale" }
local MODULE_LABEL = { Style = "Look", UnitFrames = "Unit frames", GroupFrames = "Party & raid", Auras = "Buffs", ActionBars = "Action bars", Nameplates = "Nameplates", InfoBar = "Info bar", Minimap = "Minimap", Tooltip = "Tooltips", Bags = "Bags", Chat = "Chat", Scale = "Scale" }

-- Pure part (tested): which settings a page shows.
function W.Rows(module, advanced)
	local out = {}
	for _, def in ipairs(Settings.list) do
		local m = def.module
		if m == "Scale" and def.path == "general.scale" then m = "Style" end
		if m == module and (advanced or def.basic) then out[#out + 1] = def end
	end
	return out
end

function W.Modules()
	local seen, out = {}, {}
	for _, def in ipairs(Settings.list) do
		local m = def.module == "Scale" and "Style" or def.module
		if m and not seen[m] then seen[m] = true end
	end
	for _, m in ipairs(MODULE_ORDER) do if seen[m] then out[#out + 1] = m seen[m] = nil end end
	for m in pairs(seen) do out[#out + 1] = m end
	return out
end

-- Widgets ----------------------------------------------------------------------------------
local function Button(parent, text, w, h, onClick)
	local b = CreateFrame("Button", nil, parent)
	b:SetSize(w, h or 22)
	Style.Panel(b, { alpha = 1 })
	Style.HoverAccent(b)
	b.text = Style.Text(b, 12)
	b.text:SetPoint("CENTER")
	b.text:SetText(text)
	b:SetScript("OnClick", onClick)
	return b
end

local function Label(row, def)
	local t = Style.Text(row, 12)
	t:SetPoint("LEFT", 0, 0)
	t:SetText(def.label or def.path)
	row:SetScript("OnEnter", function(self)
		if not def.desc then return end
		GameTooltip:SetOwner(self, "ANCHOR_RIGHT")
		GameTooltip:AddLine(def.label or def.path, 1, 1, 1)
		GameTooltip:AddLine(def.desc, 0.8, 0.8, 0.8, true)
		GameTooltip:AddLine(def.path, 0.5, 0.5, 0.5)
		GameTooltip:Show()
	end)
	row:SetScript("OnLeave", function() GameTooltip:Hide() end)
end

local function Apply(def, v)
	local _, err = Settings.Set(def.path, v)
	if err then ns.Print(err) end
	Settings.RefreshDirty()
	if def.desc and def.desc:find("reload") then ns.Print("|cffffff00/reload|r to apply " .. (def.label or def.path)) end
	W.RefreshPage()
end

local function Control(row, def)
	local v = Settings.Get(def.path)
	if def.type == "boolean" then
		local b = Button(row, v and "On" or "Off", 70, 20, function() Apply(def, not Settings.Get(def.path)) end)
		b:SetPoint("RIGHT")
		if v then Style.SetBorderColor(b, Style.Accent()) end
	elseif def.type == "choice" then
		local b = Button(row, tostring(v), 120, 20, function()
			local list, cur = def.choices, Settings.Get(def.path)
			local nextv = list[1]
			for i, c in ipairs(list) do if c == cur then nextv = list[i % #list + 1] end end
			Apply(def, nextv)
		end)
		b:SetPoint("RIGHT")
	elseif def.type == "number" then
		local step = def.step or 1
		local plus = Button(row, "+", 22, 20, function() Apply(def, Settings.Get(def.path) + step) end)
		plus:SetPoint("RIGHT")
		local val = Style.Text(row, 12)
		val:SetPoint("RIGHT", plus, "LEFT", -8, 0)
		val:SetWidth(46)
		val:SetJustifyH("CENTER")
		val:SetText(step < 1 and ("%.2f"):format(v) or tostring(v))
		local minus = Button(row, "-", 22, 20, function() Apply(def, Settings.Get(def.path) - step) end)
		minus:SetPoint("RIGHT", val, "LEFT", -8, 0)
	end
end

-- Window -----------------------------------------------------------------------------------
local f, page, rowsPool = nil, nil, {}
W.module, W.advanced = "Style", false

local function ClearRows()
	for _, r in ipairs(rowsPool) do r:Hide() r:SetParent(nil) end
	rowsPool = {}
end

function W.RefreshPage()
	if not f or not f:IsShown() then return end
	ClearRows()
	for i, def in ipairs(W.Rows(W.module, W.advanced)) do
		local row = CreateFrame("Frame", nil, page)
		row:SetSize(page:GetWidth() - 24, 26)
		row:SetPoint("TOPLEFT", 12, -12 - (i - 1) * 30)
		row:EnableMouse(true)
		Label(row, def)
		Control(row, def)
		rowsPool[#rowsPool + 1] = row
	end
	for _, card in ipairs(f.cards) do
		Style.SetBorderColor(card, card.preset == Settings.profile.preset and Style.Accent() or Style.colors.border)
	end
	f.adv.text:SetText(W.advanced and "Advanced: on" or "Advanced: off")
	for _, b in ipairs(f.tabs) do b.text:SetTextColor(unpack(b.module == W.module and Style.Accent() or Style.colors.text)) end
end

local function Build()
	f = CreateFrame("Frame", "CGUI_Config", UIParent)
	f:SetSize(WIDTH, HEIGHT)
	f:SetPoint("CENTER")
	f:SetFrameStrata("DIALOG")
	f:SetMovable(true)
	f:EnableMouse(true)
	f:RegisterForDrag("LeftButton")
	f:SetScript("OnDragStart", f.StartMoving)
	f:SetScript("OnDragStop", f.StopMovingOrSizing)
	f:SetClampedToScreen(true)
	tinsert(UISpecialFrames, "CGUI_Config") -- Esc closes
	Style.Panel(f, { alpha = 0.96 })
	local title = Style.Text(f, 15)
	title:SetPoint("TOPLEFT", 14, -12)
	title:SetText("|cff4fc3f7ClaudeGuide|r UI")
	local close = Button(f, "x", 22, 22, function() f:Hide() end)
	close:SetPoint("TOPRIGHT", -8, -8)

	-- layout cards
	f.cards = {}
	local presets = ns.Presets.Describe()
	local cw = (WIDTH - 28 - (#presets - 1) * 6) / #presets
	for i, p in ipairs(presets) do
		local card = Button(f, ns.Presets.list[p.id].label:gsub("Damage %((.-)%)", "%1"):gsub("^%l", string.upper), cw, 30, function()
			if InCombatLockdown() then ns.Print("After combat.") return end
			Settings.SetPreset(p.id)
			Settings.RefreshDirty()
			ns.Movers:Refresh()
			W.RefreshPage()
		end)
		card.preset = p.id
		card:SetPoint("TOPLEFT", 14 + (i - 1) * (cw + 6), -40)
		card:SetScript("OnEnter", function(self)
			GameTooltip:SetOwner(self, "ANCHOR_BOTTOM")
			GameTooltip:AddLine(ns.Presets.list[p.id].label, 1, 1, 1)
			GameTooltip:AddLine(p.desc, 0.8, 0.8, 0.8, true)
			GameTooltip:Show()
		end)
		card:SetScript("OnLeave", function() GameTooltip:Hide() end)
		f.cards[i] = card
	end

	-- module tabs
	f.tabs = {}
	for i, m in ipairs(W.Modules()) do
		local b = Button(f, MODULE_LABEL[m] or m, 130, 26, function() W.module = m W.RefreshPage() end)
		b.module = m
		b:SetPoint("TOPLEFT", 14, -84 - (i - 1) * 30)
		f.tabs[i] = b
	end
	page = CreateFrame("Frame", nil, f)
	page:SetPoint("TOPLEFT", 154, -84)
	page:SetPoint("BOTTOMRIGHT", -14, 48)
	Style.Panel(page, { alpha = 0.5 })

	-- bottom bar
	local move = Button(f, "Move frames", 120, 26, function() f:Hide() ns.Movers.Unlock(true) end)
	move:SetPoint("BOTTOMLEFT", 14, 12)
	local ai = Button(f, "Ask AI to set up", 140, 26, function()
		if ns.AskAI then ns.AskAI() else ns.Print("Type /cg ask set up my UI (needs the ClaudeGuide quest addon and its companion).") end
	end)
	ai:SetPoint("LEFT", move, "RIGHT", 8, 0)
	f.adv = Button(f, "Advanced: off", 120, 26, function() W.advanced = not W.advanced W.RefreshPage() end)
	f.adv:SetPoint("LEFT", ai, "RIGHT", 8, 0)
	local reset = Button(f, "Reset page", 100, 26, function() Settings.Reset(W.module) W.RefreshPage() end)
	reset:SetPoint("BOTTOMRIGHT", -14, 12)
end

-- "Ask AI": hand the request to the quest addon's /cg ask when it's installed
function ns.AskAI()
	local cmd = SlashCmdList and SlashCmdList.CLAUDEGUIDE
	if not cmd then ns.Print("The ClaudeGuide quest addon carries your question to the AI - it isn't loaded.") return end
	local _, class = UnitClass("player")
	cmd(("ask set up my UI: I play a %s. Read get_ui and my character, pick the right layout and propose it with set_ui."):format(class or "?"))
end

function W.Toggle()
	if InCombatLockdown() then ns.Print("Settings open after combat.") return end
	if not f then Build() end
	if f:IsShown() then f:Hide() else f:Show() W.RefreshPage() end
end
