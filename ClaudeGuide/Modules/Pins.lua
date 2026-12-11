-- World map pins from our own quest data (replaces Questie's map icons):
--   ! available quests (yellow; class quests in class colour, profession quests in teal, repeatable blue)
--   ? turn-ins for finished quests in your log
--   o mob camps / drop sources for objectives you still need
-- Built on the map canvas callbacks (a data provider) with our own pin frames, so it stays
-- independent of Blizzard's pin pools. Idle unless ClaudeGuideDB is installed.
local _, ns = ...
local Pins = {}
ns.Pins = Pins

Pins.colors = {
	available = { 1, 0.82, 0.1 }, turnin = { 1, 0.82, 0.1 }, objective = { 0.95, 0.35, 0.3 }, object = { 0.75, 0.55, 1 },
	profession = { 0.2, 0.85, 0.75 }, repeatable = { 0.35, 0.65, 1 }, low = { 0.6, 0.6, 0.6 },
}
local PROFESSIONS = { Alchemy = true, Blacksmithing = true, Cooking = true, Enchanting = true, Engineering = true, ["First Aid"] = true,
	Fishing = true, Herbalism = true, Leatherworking = true, Mining = true, Skinning = true, Tailoring = true }

-- Pure part (tested): which pins belong on a map. Returns list of { kind, x, y, questID, npc, label, color }
function Pins.Collect(mapID)
	local QD = ns.QuestData
	local out = {}
	if not (QD and QD.Ready()) or not mapID then return out end
	local who = QD.Who()
	local classColor = RAID_CLASS_COLORS and RAID_CLASS_COLORS[who.class or ""]
	for _, id in ipairs(QD.Available()) do
		local q = QD.Quest(id)
		local at = q and q.sl
		if at and at[1] == mapID then
			local color = Pins.colors.available
			if q.c and classColor then color = { classColor.r, classColor.g, classColor.b }
			elseif q.cat and PROFESSIONS[q.cat] then color = Pins.colors.profession
			elseif q.rep then color = Pins.colors.repeatable
			elseif q.l and who.level - q.l >= 8 then color = Pins.colors.low end
			out[#out + 1] = { kind = "available", x = at[2] / 100, y = at[3] / 100, questID = id, npc = q.s, color = color }
		end
	end
	for id, info in pairs(QD.InLog()) do
		local q = QD.Quest(id)
		if q then
			if info.complete then
				local at = q.el
				if at and at[1] == mapID then
					out[#out + 1] = { kind = "turnin", x = at[2] / 100, y = at[3] / 100, questID = id, npc = q.e, color = Pins.colors.turnin }
				end
			else
				local function camp(npcId, label)
					local n = QD.NPC(npcId)
					local c = n and n.c
					if c and c[1] == mapID then
						out[#out + 1] = { kind = "objective", x = c[2] / 100, y = c[3] / 100, questID = id, npc = npcId, label = label, color = Pins.colors.objective }
					end
				end
				for _, k in ipairs(q.k or {}) do
					local n = QD.NPC(k[1])
					if not Pins.ObjectiveDone(id, n and n.n) then camp(k[1], n and n.n) end
				end
				for _, it in ipairs(q.it or {}) do
					local item = QD.Item(it[1])
					if item and not Pins.ObjectiveDone(id, item.n) then
						for i, d in ipairs(item.d or {}) do
							if i > 2 then break end -- the two best droppers
							camp(d[1], ("%s (%s)"):format(item.n or "item", d[2] and (math.floor(d[2] * 1000 + 0.5) / 10 .. "%") or "drops"))
						end
						-- chests, books, crates, plants the item is picked up from
						for _, o in ipairs(item.o or {}) do
							if o.m == mapID then
								out[#out + 1] = { kind = "objective", x = o.x / 100, y = o.y / 100, questID = id, label = ("%s (%s)"):format(item.n or "item", o.n or "object"), color = Pins.colors.object or Pins.colors.objective }
							end
						end
					end
				end
			end
		end
	end
	return out
end

-- What the map actually shows: Collect() trimmed by the focus mode, plus gathering spots.
function Pins.Visible(mapID)
	local out = ns.Focus and ns.Focus.Filter(Pins.Collect(mapID), mapID) or Pins.Collect(mapID)
	if ns.Focus then for _, g in ipairs(ns.Focus.GatherPins(mapID)) do out[#out + 1] = g end end
	return out
end

-- objective text from the quest log ("Skeletal Warrior slain: 8/8") marked done?
function Pins.ObjectiveDone(questID, name)
	if not name then return false end
	for _, q in ipairs(ns.State and ns.State.Quests() or {}) do
		if q.id == questID then
			for _, o in ipairs(q.objectives or {}) do
				if o.text and o.text:find(name, 1, true) then return o.done and true or false end
			end
		end
	end
	return false
end

-- Frames -----------------------------------------------------------------------------------
local pool, used = {}, {}
local ICONS = {
	available = { atlas = "QuestNormal", tex = "Interface\\GossipFrame\\AvailableQuestIcon", size = 18 },
	turnin = { atlas = "QuestTurnin", tex = "Interface\\GossipFrame\\ActiveQuestIcon", size = 18 },
	objective = { tex = "Interface\\Buttons\\WHITE8X8", size = 9 },
	gather = { tex = "Interface\\Icons\\INV_Misc_Flower_02", size = 16 },
}

local function Tooltip(pin)
	local p = pin.data
	GameTooltip:SetOwner(pin, "ANCHOR_RIGHT")
	if p.kind == "gather" then
		GameTooltip:AddLine("Gathering spot", 0.3, 0.9, 0.4)
		GameTooltip:AddLine(p.label, 1, 1, 1, true)
		GameTooltip:AddLine("Click to set the arrow. /cg map herbs off to hide.", 0.6, 0.6, 0.6)
		GameTooltip:Show()
		return
	end
	local q = ns.QuestData.Quest(p.questID)
	GameTooltip:AddLine(q and q.n or ("Quest " .. p.questID), 1, 0.82, 0.1)
	if q and q.l then GameTooltip:AddLine(("Level %d%s"):format(q.l, q.c and (" - " .. table.concat(q.c, "/") .. " quest") or ""), 0.8, 0.8, 0.8) end
	local npc = p.npc and ns.QuestData.NPC(p.npc)
	if p.kind == "available" then GameTooltip:AddLine("Pick up from " .. (npc and npc.n or "?"), 1, 1, 1)
	elseif p.kind == "turnin" then GameTooltip:AddLine("Turn in to " .. (npc and npc.n or "?"), 0.3, 1, 0.3)
	else GameTooltip:AddLine((p.label or (npc and npc.n) or "Objective"), 1, 0.5, 0.4) end
	if q and q.g then GameTooltip:AddLine(q.g, 0.7, 0.7, 0.7, true) end
	GameTooltip:Show()
end

local function Acquire(canvas)
	local pin = table.remove(pool)
	if not pin then
		pin = CreateFrame("Button", nil, canvas)
		pin.icon = pin:CreateTexture(nil, "OVERLAY")
		pin.icon:SetAllPoints()
		pin:SetScript("OnEnter", Tooltip)
		pin:SetScript("OnLeave", function() GameTooltip:Hide() end)
		pin:SetScript("OnClick", function(self)
			local d = self.data
			local mapID = WorldMapFrame and WorldMapFrame:GetMapID()
			ns.Guide:SetManual({ mapID = mapID, x = d.x, y = d.y, title = d.kind == "gather" and d.label or (ns.QuestData.Quest(d.questID) or {}).n or "Quest" })
		end)
	end
	pin:SetParent(canvas)
	used[#used + 1] = pin
	return pin
end

local function ReleaseAll()
	for _, pin in ipairs(used) do pin:Hide() pin.data = nil pool[#pool + 1] = pin end
	used = {}
end

local function Place(map)
	ReleaseAll()
	if not (ns.db and ns.db.pins ~= false) then return end
	local canvas = map:GetCanvas()
	local w, h = canvas:GetWidth(), canvas:GetHeight()
	local scale = 1 / (map:GetCanvasScale() or 1)
	for _, p in ipairs(Pins.Visible(map:GetMapID())) do
		local pin = Acquire(canvas)
		pin.data = p
		local icon = ICONS[p.kind]
		local size = icon.size
		pin:SetSize(size, size)
		pin:SetScale(scale)
		if icon.atlas and pin.icon.SetAtlas and C_Texture and C_Texture.GetAtlasInfo and C_Texture.GetAtlasInfo(icon.atlas) then
			pin.icon:SetAtlas(icon.atlas)
		else
			pin.icon:SetTexture(icon.tex)
		end
		if p.kind == "gather" then pin.icon:SetVertexColor(1, 1, 1) else pin.icon:SetVertexColor(p.color[1], p.color[2], p.color[3]) end
		pin:SetFrameLevel(canvas:GetFrameLevel() + (p.kind == "objective" and 2000 or 2100))
		pin:ClearAllPoints()
		pin:SetPoint("CENTER", canvas, "TOPLEFT", p.x * w / scale, -p.y * h / scale)
		pin:Show()
	end
end
Pins.Place = Place

function Pins.Attach()
	if Pins.provider or not WorldMapFrame or not WorldMapFrame.AddDataProvider or not MapCanvasDataProviderMixin then return end
	local prov = CreateFromMixins(MapCanvasDataProviderMixin)
	function prov:RefreshAllData() Place(self:GetMap()) end
	function prov:RemoveAllData() ReleaseAll() end
	function prov:OnMapChanged() Place(self:GetMap()) end
	function prov:OnCanvasScaleChanged() Place(self:GetMap()) end
	WorldMapFrame:AddDataProvider(prov)
	Pins.provider = prov
end

function Pins.Refresh()
	if Pins.provider and WorldMapFrame and WorldMapFrame:IsShown() then Place(WorldMapFrame) end
end

ns:On("CG_READY", function()
	if not ns.QuestData.Ready() then return end
	if WorldMapFrame then Pins.Attach() end
end)
-- the world map lives in a load-on-demand UI panel on Forever
ns:On("ADDON_LOADED", function() if ns.QuestData and ns.QuestData.Ready() and WorldMapFrame then Pins.Attach() end end)
ns:On("CG_QUESTDATA_CHANGED", Pins.Refresh)
