-- The companion window: one movable box instead of chat lines. Sections:
--   Now       the guide's latest lines (what ns.Say used to print), newest first
--   Here      a line of lore for the zone or subzone you're in, and your watched reputation
--   Bags      what the items you carry are for (keep for a quest, a recipe that still levels you)
--   Upgrades  your next wand (casters), free bags and trinkets, gold goals
-- /rob panel toggles it; drag the title to move; click a section title to fold it.
-- Only reads the game (zone text, bags, equipped wand, reputation). Never acts.
local _, ns = ...
local P = {}
ns.Panel = P

P.FEED_MAX = 8
P.feed = {}

-- Pure parts (tested) ----------------------------------------------------------------------

function P.Push(feed, msg, now, max)
	table.insert(feed, 1, { t = now or 0, text = tostring(msg) })
	while #feed > (max or P.FEED_MAX) do table.remove(feed) end
	return feed
end

local function Find(name)
	local U = ns.Upgrades
	if not (U and name) then return nil end
	name = U.alias[name] or name
	for _, w in ipairs(U.wands) do if w.n == name then return w end end
end
P.FindWand = Find

local EASY = { quest = true, craft = true, world = true }

-- The level a wand is really in reach: its required level, or for a quest reward the quest's level
-- minus 2 (a quest of level 16 rewarding a level 9 wand isn't one to do at 10).
function P.WandLevel(w)
	local ql = tonumber(w.src and w.src:match("%(level (%d+)%)"))
	return math.max(w.lvl, ql and ql - 2 or 0)
end

-- class "PRIEST", level, faction "A"/"H", name of the wand you wear (or nil).
-- Returns { cur = wand or nil, now = best easy wand you can use now, drop = a better dungeon/rare
-- drop, soon = the next one within 4 levels } (each only when it beats what you have), or nil.
function P.NextWand(class, level, faction, curName)
	local U = ns.Upgrades
	if not (U and U.wandClasses[class or ""]) then return nil end
	local cur = Find(curName)
	local have = cur and cur.dps or 0
	local function ok(w) return (not w.f or w.f == faction) and (not w.cls or w.cls == class) end
	local now, drop, soon
	for _, w in ipairs(U.wands) do
		local at = P.WandLevel(w)
		if ok(w) and w.dps > have * 1.05 and w ~= cur then
			if at <= level then
				if EASY[w.kind] then
					if not now or w.dps > now.dps then now = w end
				elseif not drop or w.dps > drop.dps then drop = w end
			elseif at <= level + 4 and (not soon or w.dps > soon.dps or (w.dps == soon.dps and at < P.WandLevel(soon))) then
				soon = w
			end
		end
	end
	local best = math.max(have, now and now.dps or 0)
	if drop and drop.dps < best * 1.15 then drop = nil end
	if soon and soon.dps < best * 1.10 then soon = nil end
	return { cur = cur, curName = curName, now = now, drop = drop, soon = soon }
end

local function Gain(w, have)
	if have and have > 0 then return (" (+%d%%)"):format(math.floor((w.dps / have - 1) * 100 + 0.5)) end
	return ""
end

function P.WandLines(r)
	if not r then return {} end
	local out, have = {}, r.cur and r.cur.dps
	if r.cur then out[#out + 1] = ("Your wand: %s, %.1f DPS."):format(r.cur.n, r.cur.dps)
	elseif r.curName then out[#out + 1] = ("Your wand: %s (not in my list, so I can't compare it)."):format(r.curName)
	else out[#out + 1] = "No wand on. Wands are usable from level 1 and save mana on every kill." end
	if r.now then out[#out + 1] = ("Now: %s, %.1f DPS%s: %s."):format(r.now.n, r.now.dps, Gain(r.now, have), r.now.src) end
	if r.drop then out[#out + 1] = ("Dungeon drop: %s, %.1f DPS%s: %s."):format(r.drop.n, r.drop.dps, Gain(r.drop, have), r.drop.src) end
	if r.soon then out[#out + 1] = ("At %d: %s, %.1f DPS%s: %s."):format(P.WandLevel(r.soon), r.soon.n, r.soon.dps, Gain(r.soon, have), r.soon.src) end
	if r.now or r.drop or r.soon then
		out[#out + 1] = "A wand on your route is free. Going out of your way pays when it's about 30% more than yours, since you wand the end of every fight."
	elseif r.cur then
		out[#out + 1] = "Nothing much better for your level yet."
	end
	return out
end

-- entries = { { itemID, name, count, ahGain } }, keep(itemID) -> kind, why, uses(itemID) -> DB.ItemUses,
-- profs = { [name] = skill }. Returns up to max notes.
function P.BagNotes(entries, keep, uses, profs, max)
	local out, seen = {}, {}
	for _, e in ipairs(entries) do
		if not seen[e.itemID] then
			seen[e.itemID] = true
			local name = e.name or ("item " .. e.itemID)
			local kind, why = nil, nil
			if keep then kind, why = keep(e.itemID) end
			if kind then
				out[#out + 1] = ("%s: keep, %s."):format(name, why)
			elseif uses then
				local u = uses(e.itemID)
				for _, r in ipairs(u and u.recipes or {}) do
					if r.prof == "Cooking" and not (profs and profs.Cooking) then
						out[#out + 1] = ("%s: a cooking reagent. Learn Cooking: cooked food gives 5%% more kill XP."):format(name)
						break
					end
				end
			end
			if e.ahGain and e.ahGain > 0 and not kind then
				out[#out + 1] = ("%s: the auction house pays about %s more than a vendor."):format(name, ns.Money and ns.Money(e.ahGain) or tostring(e.ahGain))
			end
		end
		if #out >= (max or 6) then break end
	end
	return out
end

function P.Freebies(level)
	local out = {}
	for _, f in ipairs(ns.Upgrades and ns.Upgrades.freebies or {}) do
		if f.lvl <= level + 2 and f.lvl >= level - 12 then out[#out + 1] = f.text end
	end
	for _, g in ipairs(ns.Upgrades and ns.Upgrades.gold or {}) do
		if level >= g.lvl and level < g.by then out[#out + 1] = g.text end
	end
	return out
end

local STANDING = { "Hated", "Hostile", "Unfriendly", "Neutral", "Friendly", "Honored", "Revered", "Exalted" }
function P.RepLine(name, standing, lo, hi, value)
	if not name then return nil end
	local label = STANDING[standing or 0] or "?"
	if hi and lo and hi > lo then
		return ("%s: %s, %d / %d."):format(name, label, (value or lo) - lo, hi - lo)
	end
	return ("%s: %s."):format(name, label)
end

-- ctx = { feed, lore, loreWhere, rep, bags, wand, free } -> { { key, title, lines } }
function P.Sections(ctx)
	local s = {}
	local now = {}
	for i, f in ipairs(ctx.feed or {}) do if i <= 5 then now[#now + 1] = f.text end end
	if #now == 0 then now[1] = "Nothing new. I'll put the guide's notes here as you play." end
	s[#s + 1] = { key = "now", title = "Now", lines = now }
	local here = {}
	if ctx.lore then here[#here + 1] = (ctx.loreWhere and (ctx.loreWhere .. ": ") or "") .. ctx.lore end
	if ctx.rep then here[#here + 1] = ctx.rep end
	if #here > 0 then s[#s + 1] = { key = "here", title = "Here", lines = here } end
	if ctx.story and #ctx.story > 0 then s[#s + 1] = { key = "story", title = "Quest story", lines = ctx.story } end
	if ctx.bags and #ctx.bags > 0 then s[#s + 1] = { key = "bags", title = "Bags", lines = ctx.bags } end
	local up = {}
	for _, l in ipairs(ctx.wand or {}) do up[#up + 1] = l end
	for _, l in ipairs(ctx.free or {}) do up[#up + 1] = l end
	if #up > 0 then s[#s + 1] = { key = "up", title = "Upgrades", lines = up } end
	return s
end

-- Game side ---------------------------------------------------------------------------------

local function DBReady()
	local QD = ns.QuestData
	return QD and QD.Ready() and QD.db and QD.db.DB
end

local function Profs()
	local out = {}
	for name, p in pairs(ns.State and ns.State.Professions and ns.State.Professions() or {}) do out[name] = p.rank end
	return out
end

local function BagEntries()
	local list = {}
	if not (ns.State and ns.State.EachBagItem) then return list end
	ns.State.EachBagItem(function(_, _, itemID, count, link)
		list[#list + 1] = { itemID = itemID, count = count, name = link and link:match("%[(.-)%]") }
	end)
	return list
end

function P.Context()
	local ctx = { feed = P.feed }
	-- Lore is keyed by English names: the zone comes from the map ID, the subzone text is
	-- the client's own (so subzone lore only matches on English clients).
	if ns.LoreFor then ctx.lore, ctx.loreWhere = ns.LoreFor(ns.Map.CurrentZone(), GetSubZoneText()) end
	local f = C_Reputation.GetWatchedFactionData()
	if f and f.name then
		ctx.rep = P.RepLine(f.name, f.reaction, f.currentReactionThreshold, f.nextReactionThreshold, f.currentStanding)
	end
	local DB = DBReady()
	if DB and DB.KeepReason and ns.Automation and ns.Automation.KeepContext then
		local kc = ns.Automation.KeepContext()
		ctx.bags = P.BagNotes(BagEntries(), function(id) return DB.KeepReason(id, kc) end, DB.ItemUses, Profs())
	end
	local level = UnitLevel and UnitLevel("player") or 1
	local _, class = UnitClass("player")
	local faction = (UnitFactionGroup and UnitFactionGroup("player") == "Horde") and "H" or "A"
	local link = GetInventoryItemLink and GetInventoryItemLink("player", 18)
	local cur = link and link:match("%[(.-)%]")
	ctx.wand = P.WandLines(P.NextWand(class, level, faction, cur))
	ctx.free = P.Freebies(level)
	if ns.Narrator and ns.Narrator.PanelStory then ctx.story = ns.Narrator.PanelStory() end
	return ctx
end

-- Frame --------------------------------------------------------------------------------------
local frame, pool = nil, {}
local LINE_GAP = 3

local function Settings() return ns.db.panel end

local function Build()
	local cfg = Settings()
	frame = CreateFrame("Frame", "RidersOfBrohanPanel", UIParent)
	frame:SetSize(cfg.width or 300, 60)
	frame:SetPoint(cfg.point or "RIGHT", UIParent, cfg.point or "RIGHT", cfg.x or -30, cfg.y or 120)
	frame:SetMovable(true)
	frame:SetClampedToScreen(true)
	frame:EnableMouse(true)
	frame:RegisterForDrag("LeftButton")
	frame:SetScript("OnDragStart", function(self) self:StartMoving() end)
	frame:SetScript("OnDragStop", function(self)
		self:StopMovingOrSizing()
		local point, _, _, x, y = self:GetPoint()
		cfg.point, cfg.x, cfg.y = point, math.floor(x + 0.5), math.floor(y + 0.5)
	end)
	local bg = frame:CreateTexture(nil, "BACKGROUND")
	bg:SetAllPoints()
	bg:SetColorTexture(0.04, 0.04, 0.05, 0.72)
	local bar = frame:CreateTexture(nil, "BORDER")
	bar:SetPoint("TOPLEFT") bar:SetPoint("TOPRIGHT") bar:SetHeight(18)
	bar:SetColorTexture(0.35, 0.27, 0.12, 0.6)
	frame.title = frame:CreateFontString(nil, "OVERLAY", "GameFontNormal")
	frame.title:SetPoint("TOPLEFT", 6, -3)
	frame.title:SetText("Riders of Brohan")
	local close = CreateFrame("Button", nil, frame, "UIPanelCloseButton")
	close:SetSize(20, 20)
	close:SetPoint("TOPRIGHT", 1, 1)
	close:SetScript("OnClick", function() P.Set(false) end)
end

local function Line(i)
	if pool[i] then return pool[i] end
	local b = CreateFrame("Button", nil, frame)
	b.text = b:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
	b.text:SetPoint("TOPLEFT")
	b.text:SetJustifyH("LEFT")
	b.text:SetJustifyV("TOP")
	b.text:SetWordWrap(true)
	b:SetScript("OnClick", function(self)
		if self.section then
			local closed = Settings().closed
			closed[self.section] = not closed[self.section] or nil
			P.Render()
		end
	end)
	pool[i] = b
	return b
end

function P.Render()
	local cfg = ns.db and Settings()
	if not (cfg and cfg.shown) then if frame then frame:Hide() end return end
	if not frame then Build() end
	local width = (cfg.width or 300) - 12
	local y, n = -22, 0
	for _, sec in ipairs(P.Sections(P.Context())) do
		n = n + 1
		local h = Line(n)
		local folded = cfg.closed[sec.key]
		h.section = sec.key
		h.text:SetFontObject("GameFontNormalSmall")
		h.text:SetWidth(width)
		h.text:SetText((folded and "+ " or "- ") .. sec.title)
		h:ClearAllPoints()
		h:SetPoint("TOPLEFT", frame, "TOPLEFT", 6, y)
		h:SetSize(width, 14)
		h:Show()
		y = y - 14 - LINE_GAP
		if not folded then
			for _, text in ipairs(sec.lines) do
				n = n + 1
				local l = Line(n)
				l.section = nil
				l.text:SetFontObject("GameFontHighlightSmall")
				l.text:SetWidth(width - 8)
				l.text:SetText(text)
				local sh = l.text.GetStringHeight and l.text:GetStringHeight()
				local hgt = math.max(12, type(sh) == "number" and sh or 12)
				l:ClearAllPoints()
				l:SetPoint("TOPLEFT", frame, "TOPLEFT", 14, y)
				l:SetSize(width - 8, hgt)
				l:Show()
				y = y - hgt - LINE_GAP
			end
		end
	end
	for i = n + 1, #pool do pool[i]:Hide() end
	frame:SetHeight(-y + 4)
	frame:Show()
end

-- ns.Say hands its line here first. True = shown in the window, so don't print it in chat too.
function P.Take(msg)
	local cfg = ns.db and Settings()
	if not (cfg and cfg.shown) then return false end
	P.Push(P.feed, msg, GetTime and GetTime() or 0)
	P.Soon()
	return not cfg.chatToo
end

function P.Set(on)
	Settings().shown = on and true or false
	P.Render()
end

local pending
function P.Soon()
	if pending then return end
	pending = true
	C_Timer.After(0.4, function() pending = false ns.Safe("panel", P.Render) end)
end

-- A line in the feed when you loot something worth knowing about, once per item per 10 minutes.
local lootSeen = {}
-- CHAT_MSG_LOOT also carries other players' loot. Our own lines use these client strings
-- ("You receive loot: %s" in English, translated on other clients), so build the match
-- patterns from them instead of looking for the English words.
local selfLoot
local function SelfLootPatterns()
	if selfLoot then return selfLoot end
	selfLoot = {}
	for _, key in ipairs({ "LOOT_ITEM_SELF", "LOOT_ITEM_SELF_MULTIPLE", "LOOT_ITEM_PUSHED_SELF",
		"LOOT_ITEM_PUSHED_SELF_MULTIPLE", "LOOT_ITEM_CREATED_SELF", "LOOT_ITEM_CREATED_SELF_MULTIPLE" }) do
		local fmt = _G[key]
		if type(fmt) == "string" then
			local pat = fmt:gsub("([%(%)%.%+%-%*%?%[%]%^%$])", "%%%1"):gsub("%%s", ".+"):gsub("%%d", "%%d+")
			selfLoot[#selfLoot + 1] = "^" .. pat
		end
	end
	if #selfLoot == 0 then selfLoot[1] = "^You receive" end
	return selfLoot
end

function P._resetLoot() selfLoot = nil end -- tests switch the client strings

function P.IsOwnLoot(msg)
	if type(msg) ~= "string" then return false end
	for _, pat in ipairs(SelfLootPatterns()) do if msg:find(pat) then return true end end
	return false
end

function P.OnLoot(msg)
	if not P.IsOwnLoot(msg) then return end
	local id = tonumber(msg:match("|Hitem:(%d+)"))
	local DB = id and DBReady()
	if not (DB and DB.KeepReason and ns.Automation) then return end
	local now = GetTime and GetTime() or 0
	if lootSeen[id] and now - lootSeen[id] < 600 then return end
	local name = msg:match("%[(.-)%]")
	local notes = P.BagNotes({ { itemID = id, name = name } }, function(i) return DB.KeepReason(i, ns.Automation.KeepContext()) end, DB.ItemUses, Profs(), 1)
	if notes[1] then
		lootSeen[id] = now
		P.Push(P.feed, notes[1], now)
		P.Soon()
	end
end

ns:On("CG_READY", function() P.Render() end)
for _, e in ipairs({ "ZONE_CHANGED", "ZONE_CHANGED_INDOORS", "ZONE_CHANGED_NEW_AREA", "BAG_UPDATE_DELAYED",
	"PLAYER_EQUIPMENT_CHANGED", "UPDATE_FACTION", "PLAYER_LEVEL_UP", "QUEST_LOG_UPDATE", "QUEST_ACCEPTED", "SKILL_LINES_CHANGED" }) do
	ns:On(e, function() if ns.db and Settings().shown then P.Soon() end end)
end
ns:On("CHAT_MSG_LOOT", function(_, msg) P.OnLoot(msg) end)
