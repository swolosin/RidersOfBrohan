-- Off-plan quests right next to you: "this isn't the plan, but <quest> is right here" with an
-- honest do-it / skip-it call. Checks every few seconds out of combat:
--   * a quest giver within GIVER yards whose quest you can take and that isn't in the plan
--   * you're standing in the kill/loot area of such a quest (giver in this zone)
-- "Do it" adds it to your focus (map pins, arrow to the giver) and tells the AI on next sync;
-- "Skip" never asks about it again; "Later" asks again in 15 minutes.
local _, ns = ...
local O = {}
ns.Opportunity = O

O.GIVER, O.AREA, O.EVERY, O.SNOOZE = 45, 90, 4, 900

-- Pure judgement (tested) -----------------------------------------------------------------
-- q = quest record; ctx = { level, xpMax, turninNear (bool), dropChance (avg 0-1 or nil) }
-- returns verdict ("do" / "skip"), reason, effort (rough number of kills/loots)
function O.Judge(q, ctx)
	local level, xp = ctx.level or 1, q.xp or 0
	if q.im then return "skip", "it's a dungeon quest - only worth it with a group going there", 99 end
	if q.l and q.l - level >= 4 then return "skip", ("it's level %d - too dangerous for now, come back later"):format(q.l), 99 end
	if q.l and level - q.l >= 6 then return "skip", "it's far below your level - almost no XP", 0 end
	local effort = 0
	for _, k in ipairs(q.k or {}) do effort = effort + (k[2] or 1) end
	for _, it in ipairs(q.it or {}) do effort = effort + (it[2] or 1) / math.max(ctx.dropChance or 0.5, 0.15) end
	local pct = ctx.xpMax and ctx.xpMax > 0 and (xp / ctx.xpMax * 100) or 0
	local minPct = ctx.minPct or 4
	local xpText = xp > 0 and ("%d XP, %.0f%% of a level"):format(xp, pct) or "no XP listed"
	if effort == 0 and pct > 0 then return "do", xpText .. " for just talking to someone - easy win", effort end
	if not ctx.turninNear and pct < minPct * 2 then
		return "skip", xpText .. ", but the turn-in is far off your route", effort
	end
	if pct >= minPct * 2 then return "do", xpText .. " - well worth the detour", effort end
	if pct >= minPct and effort <= 12 then return "do", xpText .. (" for about %d kills/loots - quick"):format(math.ceil(effort)), effort end
	return "skip", xpText .. (" for about %d kills/loots - too much work for the return"):format(math.ceil(effort)), effort
end

-- Finding them -----------------------------------------------------------------------------
local seen = {} -- questID -> time asked
local function Snoozed(id)
	local skip = ns.char.oppSkip and ns.char.oppSkip[id]
	if skip then return true end
	return seen[id] and GetTime() - seen[id] < O.SNOOZE
end

local function AvgDrop(q)
	local QD, total, n = ns.QuestData, 0, 0
	for _, it in ipairs(q.it or {}) do
		local item = QD.Item(it[1])
		local d = item and item.d and item.d[1]
		if d and d[2] then total, n = total + d[2], n + 1 end
	end
	return n > 0 and total / n or nil
end

function O.Context(q)
	local near
	if q.el then
		local d = ns.Map.FromPlayer(q.el[1], q.el[2] / 100, q.el[3] / 100)
		near = d ~= nil and d < 900
	end
	return { level = UnitLevel("player"), xpMax = UnitXPMax("player"), turninNear = near, dropChance = AvgDrop(q), minPct = ns.Focus.MinXpPct() }
end

function O.Find()
	local QD = ns.QuestData
	if not (QD and QD.Ready()) then return nil end
	local plan, inLog = ns.Focus.PlanQuests(), QD.InLog()
	local mapID = ns.Map.PlayerPos()
	if not mapID then return nil end
	local zone = ns.Map.ZoneOf(mapID) or mapID
	local level = UnitLevel("player")
	for _, id in ipairs(QD.Available()) do
		local q = QD.Quest(id)
		local here = q and q.sl and (q.sl[1] == mapID or q.sl[1] == zone)
		local worthAsking = q and not q.im and not (q.l and level - q.l >= 6)
		if here and worthAsking and not plan[id] and not inLog[id] and not Snoozed(id) and not (ns.SkipQuests and ns.SkipQuests[id]) then
			if q.sl then
				local d = ns.Map.FromPlayer(q.sl[1], q.sl[2] / 100, q.sl[3] / 100)
				if d and d <= O.GIVER then return id, q, "giver" end
			end
			-- standing in its objective area, giver in this zone
			do
				for _, k in ipairs(q.k or {}) do
					local n = QD.NPC(k[1])
					local c = n and n.c
					if c then
						local d = ns.Map.FromPlayer(c[1], c[2] / 100, c[3] / 100)
						if d and d <= O.AREA then return id, q, "area" end
					end
				end
			end
		end
	end
end

-- Pop-up ---------------------------------------------------------------------------------
local box
local function Button(parent, text, x)
	local b = CreateFrame("Button", nil, parent, "UIPanelButtonTemplate")
	b:SetSize(84, 22)
	b:SetPoint("BOTTOM", parent, "BOTTOM", x, 12)
	b:SetText(text)
	return b
end

local function Box()
	if box then return box end
	box = CreateFrame("Frame", "ClaudeGuideOpportunity", UIParent, "BackdropTemplate")
	box:SetSize(340, 150)
	box:SetPoint("TOP", UIParent, "TOP", 0, -140)
	box:SetFrameStrata("DIALOG")
	box:SetBackdrop({ bgFile = "Interface\\Buttons\\WHITE8X8", edgeFile = "Interface\\Buttons\\WHITE8X8", edgeSize = 1 })
	box:SetBackdropColor(0.05, 0.06, 0.08, 0.94)
	box:SetBackdropBorderColor(0.2, 0.6, 1, 1)
	box:Hide()
	box.title = box:CreateFontString(nil, "OVERLAY", "GameFontNormal")
	box.title:SetPoint("TOPLEFT", 12, -10)
	box.title:SetText("Off-plan quest nearby")
	box.text = box:CreateFontString(nil, "OVERLAY", "GameFontHighlight")
	box.text:SetPoint("TOPLEFT", 12, -30)
	box.text:SetPoint("RIGHT", -12, 0)
	box.text:SetJustifyH("LEFT")
	box.text:SetSpacing(2)
	box.yes = Button(box, "Do it", -92)
	box.later = Button(box, "Later", 0)
	box.no = Button(box, "Skip", 92)
	box.yes:SetScript("OnClick", function() O.Answer("do") end)
	box.later:SetScript("OnClick", function() O.Answer("later") end)
	box.no:SetScript("OnClick", function() O.Answer("skip") end)
	return box
end

function O.Text(q, how, verdict, reason)
	local npc = q.s and ns.QuestData.NPC(q.s)
	local where = how == "giver" and ("%s is right here"):format(npc and npc.n or "The quest giver")
		or ("You're where it happens - %s gives it"):format(npc and npc.n or "someone in this zone")
	local call = verdict == "do" and "|cff40ff40I'd do it:|r " or "|cffff8040I'd skip it:|r "
	return ("|cffffd100%s|r (level %s)\n%s.\n\n%s%s"):format(q.n or "Quest", tostring(q.l or "?"), where, call, reason)
end

function O.Show(id, q, how)
	local verdict, reason = O.Judge(q, O.Context(q))
	O.current = { id = id, q = q, how = how, verdict = verdict, reason = reason }
	seen[id] = GetTime()
	local b = Box()
	b.text:SetText(O.Text(q, how, verdict, reason))
	b:SetHeight(math.max(130, (tonumber(b.text:GetStringHeight()) or 60) + 74))
	b:Show()
	if PlaySound and SOUNDKIT and SOUNDKIT.IG_QUEST_LIST_OPEN then PlaySound(SOUNDKIT.IG_QUEST_LIST_OPEN) end
	ns.Log("opportunity", ("Off-plan quest %s (%d) nearby; advised %s: %s"):format(q.n or "?", id, verdict, reason))
end

function O.Answer(choice)
	local c = O.current
	if box then box:Hide() end
	if not c then return end
	O.current = nil
	if choice == "do" then
		ns.char.extraQuests = ns.char.extraQuests or {}
		ns.char.extraQuests[c.id] = true
		if c.q.sl then ns.Guide:SetManual({ mapID = c.q.sl[1], x = c.q.sl[2] / 100, y = c.q.sl[3] / 100, title = c.q.n }) end
		if ns.Pins and ns.Pins.Refresh then ns.Pins.Refresh() end
	elseif choice == "skip" then
		ns.char.oppSkip = ns.char.oppSkip or {}
		ns.char.oppSkip[c.id] = true
	end
	ns.Log("opportunity_answer", ("%s (%d): player chose %s (advice was %s)"):format(c.q.n or "?", c.id, choice, c.verdict))
end

local acc = 0
function O.Tick(elapsed)
	acc = acc + elapsed
	if acc < O.EVERY then return end
	acc = 0
	if not ns.Active() or InCombatLockdown() or UnitIsDeadOrGhost("player") or (box and box:IsShown()) then return end
	if not ns.Focus.Popups() or ns.Focus.Mode() == "all" then return end -- "all" already shows everything
	local id, q, how = O.Find()
	if id then O.Show(id, q, how) end
end

ns:On("CG_READY", function()
	local f = CreateFrame("Frame")
	f:SetScript("OnUpdate", function(_, e) O.Tick(e) end)
end)
