-- Visual style helpers (explicit functions on our own frames; no global metatable injection).
-- Flat panels, 1px borders, one accent colour, cropped icons, whole-pixel spacing.
local _, ns = ...
local St = ns:NewModule("Style", 2)
ns.Style = St

St.blank = "Interface\\Buttons\\WHITE8X8"
St.bar = "Interface\\TargetingFrame\\UI-StatusBar"
St.fonts = {
	clean = "Fonts\\FRIZQT__.TTF",
	blizzard = "Fonts\\FRIZQT__.TTF",
	narrow = "Fonts\\ARIALN.TTF",
}
St.accents = {
	blue = { 0.31, 0.76, 0.97 }, teal = { 0.2, 0.8, 0.7 }, gold = { 1, 0.82, 0.2 }, white = { 0.9, 0.9, 0.9 },
}
St.colors = {
	panel = { 0.08, 0.08, 0.09 }, border = { 0, 0, 0 }, text = { 0.92, 0.92, 0.92 }, dim = { 0.6, 0.6, 0.62 },
}

local registry = { panels = setmetatable({}, { __mode = "k" }), fonts = setmetatable({}, { __mode = "k" }), accent = setmetatable({}, { __mode = "k" }) }

function St.Accent()
	local a = ns.Settings.Get("general.accent")
	if a == "class" then
		local _, class = UnitClass("player")
		local c = RAID_CLASS_COLORS and RAID_CLASS_COLORS[class or ""]
		if c then return { c.r, c.g, c.b } end
		a = "blue"
	end
	return St.accents[a] or St.accents.blue
end

local function Px(x) return ns.Scale.Snap(x) end

-- Flat backdrop + 1px border. opts: { alpha, inset, shadow, transparent }
function St.Panel(frame, opts)
	opts = opts or {}
	if not frame.cguiBg then
		local bg = frame:CreateTexture(nil, "BACKGROUND", nil, -8)
		bg:SetTexture(St.blank)
		frame.cguiBg = bg
		local edges = {}
		for i = 1, 4 do
			local e = frame:CreateTexture(nil, "BORDER", nil, 7)
			e:SetTexture(St.blank)
			edges[i] = e
		end
		frame.cguiEdges = edges
	end
	local m = Px(1)
	local bg, e = frame.cguiBg, frame.cguiEdges
	bg:ClearAllPoints()
	bg:SetPoint("TOPLEFT", m, -m)
	bg:SetPoint("BOTTOMRIGHT", -m, m)
	local c = St.colors.panel
	bg:SetVertexColor(c[1], c[2], c[3], opts.alpha or ns.Settings.Get("general.panelAlpha"))
	-- top, bottom, left, right
	e[1]:ClearAllPoints() e[1]:SetPoint("TOPLEFT") e[1]:SetPoint("TOPRIGHT") e[1]:SetHeight(m)
	e[2]:ClearAllPoints() e[2]:SetPoint("BOTTOMLEFT") e[2]:SetPoint("BOTTOMRIGHT") e[2]:SetHeight(m)
	e[3]:ClearAllPoints() e[3]:SetPoint("TOPLEFT") e[3]:SetPoint("BOTTOMLEFT") e[3]:SetWidth(m)
	e[4]:ClearAllPoints() e[4]:SetPoint("TOPRIGHT") e[4]:SetPoint("BOTTOMRIGHT") e[4]:SetWidth(m)
	St.SetBorderColor(frame, St.colors.border)
	registry.panels[frame] = opts
	return frame
end

function St.SetBorderColor(frame, c)
	for _, e in ipairs(frame.cguiEdges or {}) do e:SetVertexColor(c[1], c[2], c[3], c[4] or 1) end
end

-- Accent border while hovered (buttons, list rows).
function St.HoverAccent(frame)
	if frame.cguiHover then return end
	frame.cguiHover = true
	frame:HookScript("OnEnter", function(self) St.SetBorderColor(self, St.Accent()) end)
	frame:HookScript("OnLeave", function(self) St.SetBorderColor(self, St.colors.border) end)
	registry.accent[frame] = true
end

function St.Font(fs, size, outline)
	local f = St.fonts[ns.Settings.Get("general.font")] or St.fonts.clean
	fs:SetFont(f, size or ns.Settings.Get("general.fontSize"), outline or "")
	fs:SetShadowOffset(outline and 0 or 1, outline and 0 or -1)
	fs:SetShadowColor(0, 0, 0, 0.8)
	registry.fonts[fs] = { size = size, outline = outline }
	return fs
end

function St.Text(parent, size, outline, layer)
	local fs = parent:CreateFontString(nil, layer or "OVERLAY")
	St.Font(fs, size, outline)
	local c = St.colors.text
	fs:SetTextColor(c[1], c[2], c[3])
	return fs
end

function St.StatusBar(parent)
	local b = CreateFrame("StatusBar", nil, parent)
	b:SetStatusBarTexture(St.bar)
	local tex = b:GetStatusBarTexture()
	if tex and tex.SetSnapToPixelGrid then tex:SetSnapToPixelGrid(false) tex:SetTexelSnappingBias(0) end
	St.Panel(b, { alpha = 1 })
	return b
end

function St.CropIcon(tex)
	tex:SetTexCoord(0.08, 0.92, 0.08, 0.92)
	return tex
end

function St:Refresh()
	for frame, opts in pairs(registry.panels) do St.Panel(frame, opts) end
	for fs, o in pairs(registry.fonts) do St.Font(fs, o.size, o.outline) end
end
