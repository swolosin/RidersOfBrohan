-- Our quest tracker (replaces Blizzard's objective tracker when on: /rob tracker on).
-- Clean list: quests grouped by zone, level-coloured titles, objectives with progress,
-- finished quests show who to turn in to. Click a quest = point the arrow there.
-- Off by default until tried in game.
local _, ns = ...
local T = {}
ns.Tracker = T

local MAX_LINES = 40
local WIDTH = 250

-- Pure part (tested): lines to show. Each { text, r, g, b, indent, questID, kind }
function T.Lines()
	local QD = ns.QuestData
	local quests = ns.State and ns.State.Quests() or {}
	local level = UnitLevel("player") or 1
	local groups, order = {}, {}
	for _, q in ipairs(quests) do
		local dq = QD and QD.Quest and QD.Quest(q.id)
		local zone = "Other"
		if dq and dq.sl and ns.Map and ns.Map.Name then zone = ns.Map.Name(dq.sl[1]) or zone end
		if dq and q.complete and dq.el and ns.Map and ns.Map.Name then zone = ns.Map.Name(dq.el[1]) or zone end
		if not groups[zone] then groups[zone] = {} order[#order + 1] = zone end
		table.insert(groups[zone], { q = q, dq = dq })
	end
	table.sort(order)
	local out = {}
	for _, zone in ipairs(order) do
		out[#out + 1] = { text = zone, r = 0.6, g = 0.6, b = 0.62, indent = 0, kind = "zone" }
		for _, e in ipairs(groups[zone]) do
			local q, dq = e.q, e.dq
			local c = GetQuestDifficultyColor and GetQuestDifficultyColor(q.level or level) or { r = 1, g = 0.82, b = 0.1 }
			out[#out + 1] = { text = ("[%d] %s"):format(q.level or 0, q.title or "?"), r = c.r, g = c.g, b = c.b, indent = 6, questID = q.id, kind = "quest" }
			if q.complete then
				local who = dq and dq.e and QD.NPC(dq.e)
				out[#out + 1] = { text = "Ready: turn in" .. (who and who.n and (" to " .. who.n) or ""), r = 0.3, g = 1, b = 0.3, indent = 14, questID = q.id, kind = "turnin" }
			else
				for _, o in ipairs(q.objectives or {}) do
					if o.text and o.text ~= "" then
						local done = o.done
						out[#out + 1] = { text = (done and "|TInterface\\RaidFrame\\ReadyCheck-Ready:0|t " or "- ") .. o.text,
							r = done and 0.5 or 0.9, g = done and 0.5 or 0.9, b = done and 0.5 or 0.9, indent = 14, questID = q.id, kind = "objective" }
					end
				end
			end
		end
	end
	return out
end

-- Frame ------------------------------------------------------------------------------------
local frame, rows = nil, {}

local function Target(questID, kind)
	local dq = ns.QuestData and ns.QuestData.Quest(questID)
	if not dq then return end
	local L, t, why = ns.QuestLoc
	local log = ns.QuestData.InLog()[questID]
	if kind == "turnin" or (log and log.complete) then t = L.FinisherForQuest(questID) else t, why = L.NearestForQuest(questID) end
	if t then
		ns.Guide:SetManual({ mapID = t.mapID, x = t.x, y = t.y, title = dq.n })
	else
		ns.Print(why == "dungeon" and ("|cffffd100%s|r is a dungeon quest: you need a group."):format(dq.n or "?")
			or ("I don't know where to go for |cffffd100%s|r."):format(dq.n or "?"))
	end
end

local function Build()
	frame = CreateFrame("Frame", "RidersOfBrohanTracker", UIParent)
	frame:SetSize(WIDTH, 20)
	local p = ns.db.tracker
	frame:SetPoint(p.point, UIParent, p.point, p.x, p.y)
	frame:SetMovable(true)
	frame:EnableMouse(true)
	frame:RegisterForDrag("LeftButton")
	frame:SetScript("OnDragStart", function(self) if IsShiftKeyDown() then self:StartMoving() end end)
	frame:SetScript("OnDragStop", function(self)
		self:StopMovingOrSizing()
		local point, _, _, x, y = self:GetPoint()
		ns.db.tracker.point, ns.db.tracker.x, ns.db.tracker.y = point, math.floor(x + 0.5), math.floor(y + 0.5)
	end)
	local bg = frame:CreateTexture(nil, "BACKGROUND")
	bg:SetAllPoints()
	bg:SetColorTexture(0.05, 0.05, 0.06, 0.45)
	frame.title = frame:CreateFontString(nil, "OVERLAY", "GameFontNormal")
	frame.title:SetPoint("TOPLEFT", 6, -4)
	frame.title:SetText("Quests")
end

local function Row(i)
	if rows[i] then return rows[i] end
	local b = CreateFrame("Button", nil, frame)
	b:SetHeight(14)
	b.text = b:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
	b.text:SetAllPoints()
	b.text:SetJustifyH("LEFT")
	b.text:SetWordWrap(false)
	b:SetScript("OnClick", function(self) if self.questID then Target(self.questID, self.kind) end end)
	rows[i] = b
	return b
end

function T.Render()
	if not (ns.db and ns.db.trackerOn) then if frame then frame:Hide() end return end
	if not frame then Build() end
	local lines = T.Lines()
	local n = math.min(#lines, MAX_LINES)
	for i = 1, n do
		local l, r = lines[i], Row(i)
		r:ClearAllPoints()
		r:SetPoint("TOPLEFT", frame, "TOPLEFT", 6 + l.indent, -20 - (i - 1) * 14)
		r:SetPoint("RIGHT", frame, "RIGHT", -6, 0)
		r.text:SetText(l.text)
		r.text:SetTextColor(l.r, l.g, l.b)
		r.questID, r.kind = l.questID, l.kind
		r:Show()
	end
	for i = n + 1, #rows do rows[i]:Hide() end
	frame.title:SetText(("Quests (%d)"):format(#(ns.State.Quests())))
	frame:SetHeight(24 + n * 14)
	frame:Show()
end

local hidden
local function BlizzardTracker(show)
	local f = ObjectiveTrackerFrame
	if not f or (InCombatLockdown and InCombatLockdown()) then return end
	if not hidden then hidden = CreateFrame("Frame") hidden:Hide() end
	if show then
		if T.blizzParent then f:SetParent(T.blizzParent) T.blizzParent = nil end
	else
		if not T.blizzParent then T.blizzParent = f:GetParent() end
		f:SetParent(hidden)
	end
end

function T.Set(on)
	ns.db.trackerOn = on
	BlizzardTracker(not on)
	T.Render()
end

local pending
local function Soon()
	if pending then return end
	pending = true
	C_Timer.After(0.3, function() pending = false ns.Safe("tracker", T.Render) end)
end

ns:On("CG_READY", function()
	if ns.db.trackerOn then BlizzardTracker(false) end
	T.Render()
end)
ns:On("QUEST_LOG_UPDATE", Soon)
ns:On("QUEST_WATCH_LIST_CHANGED", Soon)
ns:On("UNIT_QUEST_LOG_CHANGED", Soon)
ns:On("PLAYER_REGEN_ENABLED", function() if ns.db.trackerOn then BlizzardTracker(false) end end)
