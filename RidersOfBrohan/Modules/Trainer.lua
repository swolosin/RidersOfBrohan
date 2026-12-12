-- Class trainer budget: what your next training costs, whether your gold covers it, and the riding goal.
-- Read-only: when YOU open your class trainer we read its list (never buy) and keep it per character in
-- ns.char.training; level-ups and the auction house then say what training will cost.
--   Pure (tested, also loaded by mcp/wowguide_mcp/coach.py): Trainer.Parse, Budget, AtLevel, Riding,
--   LevelUpLine, AHLine, Advice, PickTrainer, IsClassTrainer, FormatMoney.
--   Game: Trainer.Scan (TRAINER_SHOW / TRAINER_UPDATE), Trainer.Report (/rob train), Trainer.Profile (AI).
-- ns.char.training = { seenAt, seenLevel, class, hidesUnavailable, trainerType,
--   trainer = { npc, mapID, x, y }, levels = { { level, cost, count, names = { ... } }, ... } }
-- levels is a list sorted by level (so the AI's SavedVariables reader gets a plain list).
local _, ns = ...
local Trainer = {}
ns.Trainer = Trainer

Trainer.NEXT = 2       -- training levels to look ahead
Trainer.MAX_LEVEL = 60 -- class trainers stop teaching here
Trainer.NAMES = 8      -- spell names kept per level (the rest are counted)
Trainer.RIDING_SKILL = 762 -- Riding's skill line ID in Classic; UNCONFIRMED for Forever (/rob selftest shows it)

-- Rough cost of one even level's new spells, in copper, used ONLY until you open your class trainer
-- once. UNCONFIRMED: our own round numbers from memory of Classic Era trainer prices (a few silver
-- early, a few gold in the 40s, more than 10 gold in the late 50s); Forever's trainers may charge
-- differently and the trainer list replaces this as soon as you see it. Classic trainers add spells on
-- even levels, also UNCONFIRMED for Forever (some classes get odd-level spells too).
Trainer.ESTIMATE = {
	[2] = 10, [4] = 100, [6] = 300, [8] = 500, [10] = 800, [12] = 1500, [14] = 2500, [16] = 3500,
	[18] = 5000, [20] = 8000, [22] = 10000, [24] = 12000, [26] = 15000, [28] = 18000, [30] = 22000,
	[32] = 26000, [34] = 30000, [36] = 35000, [38] = 40000, [40] = 50000, [42] = 55000, [44] = 60000,
	[46] = 70000, [48] = 80000, [50] = 90000, [52] = 100000, [54] = 110000, [56] = 120000, [58] = 130000,
	[60] = 140000,
}

-- Money --------------------------------------------------------------------------------------
-- "1g 20s", "35s", "7c": plain text, the same in every language, for the AI and the tests.
function Trainer.FormatMoney(copper)
	copper = math.max(0, math.floor(tonumber(copper) or 0))
	local g, s, c = math.floor(copper / 10000), math.floor(copper / 100) % 100, copper % 100
	local parts = {}
	if g > 0 then parts[#parts + 1] = g .. "g" end
	if s > 0 then parts[#parts + 1] = s .. "s" end
	if c > 0 and g == 0 then parts[#parts + 1] = c .. "c" end
	return #parts > 0 and table.concat(parts, " ") or "0c"
end

-- In game: the client's own coin text (its language) when it has one, else ours.
function Trainer.Coin(copper)
	local C = C_CurrencyInfo
	if C and C.GetCoinText then
		local ok, s = pcall(C.GetCoinText, math.max(0, math.floor(tonumber(copper) or 0)), " ")
		if ok and type(s) == "string" and s ~= "" then return s end
	end
	return Trainer.FormatMoney(copper)
end
local Coin = function(c) return Trainer.Coin(c) end

-- Trainer list -> cache -----------------------------------------------------------------------
-- services = { { name, sub, kind, cost, level } } as the trainer window lists them. kind is the
-- client's category token ("available", "unavailable", "used", "header"), not display text. Spells you
-- know ("used") and headers are left out. Returns the levels list (see the top of the file).
function Trainer.Parse(services)
	local by = {}
	for _, s in ipairs(services or {}) do
		if s.kind ~= "used" and s.kind ~= "header" and (s.level or 0) > 0 then
			local e = by[s.level]
			if not e then e = { level = s.level, cost = 0, count = 0, names = {} } by[s.level] = e end
			e.cost, e.count = e.cost + math.max(0, s.cost or 0), e.count + 1
			if s.name and #e.names < Trainer.NAMES then
				e.names[#e.names + 1] = (s.sub and s.sub ~= "") and (s.name .. " (" .. s.sub .. ")") or s.name
			end
		end
	end
	local out = {}
	for _, e in pairs(by) do out[#out + 1] = e end
	table.sort(out, function(a, b) return a.level < b.level end)
	return out
end

local function Even(l) return l % 2 == 0 end

-- What training costs from the cache (or the estimate when there is none):
-- { now = { cost, count, estimate }, next = { { level, cost, count, estimate } }, cached = bool }.
-- now = everything up to your level; next = the next n training levels. Where the cache can't see
-- (no visit, the trainer's "unavailable" filter was off, or past the last level it lists) the next
-- levels come from Trainer.ESTIMATE, flagged estimate = true.
function Trainer.Budget(cache, level, n)
	n = n or Trainer.NEXT
	local levels = cache and cache.levels
	local cached = type(levels) == "table" and #levels > 0
	local out = { now = { cost = 0, count = 0 }, next = {}, cached = cached }
	if cached then
		for _, e in ipairs(levels) do
			if e.level <= level then
				out.now.cost, out.now.count = out.now.cost + (e.cost or 0), out.now.count + (e.count or 0)
			elseif #out.next < n then
				out.next[#out.next + 1] = { level = e.level, cost = e.cost or 0, count = e.count or 0 }
			end
		end
	elseif Trainer.ESTIMATE[level] then
		out.now = { cost = Trainer.ESTIMATE[level], count = 0, estimate = true }
	end
	-- past the last level the list shows (or with no list), the estimate fills the remaining slots
	if #out.next < n then
		local l = level + 1
		for _, e in ipairs(cached and levels or {}) do if e.level >= l then l = e.level + 1 end end
		while #out.next < n and l <= Trainer.MAX_LEVEL do
			if Even(l) and Trainer.ESTIMATE[l] then out.next[#out.next + 1] = { level = l, cost = Trainer.ESTIMATE[l], count = 0, estimate = true } end
			l = l + 1
		end
	end
	return out
end

-- Does the cache list spells for exactly this level? -> cost, count (nil when it doesn't).
function Trainer.AtLevel(cache, level)
	for _, e in ipairs(cache and cache.levels or {}) do
		if e.level == level then return e.cost or 0, e.count or 0 end
	end
end

-- Does the cache see past your level? (else the estimate fills in)
local function SeesAhead(cache, level)
	if not (cache and type(cache.levels) == "table") or cache.hidesUnavailable then return false end
	for _, e in ipairs(cache.levels) do if e.level > level then return true end end
	return false
end

-- Riding ---------------------------------------------------------------------------------------
-- The next riding goal for you: rank = your Riding skill (nil or 0 = none). -> goal or nil.
function Trainer.Riding(rank, class)
	for _, g in ipairs(ns.Upgrades and ns.Upgrades.riding or {}) do
		if (rank or 0) < g.skill and not (g.noFor and g.noFor[class or ""]) then return g end
	end
end

-- Lines ----------------------------------------------------------------------------------------
local function Plural(n, one, many) return n == 1 and one or many end
local GUESS = " (a rough Classic guess until you open your class trainer once)"

-- On level-up: a line when the cache lists spells at this level, or (with no view ahead) on an even level.
function Trainer.LevelUpLine(cache, level, money)
	local cost, count
	local b = Trainer.Budget(cache, level)
	if Trainer.AtLevel(cache, level) then
		cost, count = b.now.cost, b.now.count
	elseif not SeesAhead(cache, level - 1) and Even(level) and Trainer.ESTIMATE[level] then
		cost = (b.cached and b.now.cost or 0) + Trainer.ESTIMATE[level]
	end
	if not cost or cost <= 0 then return nil end
	local guess = not Trainer.AtLevel(cache, level)
	local what = count and count > 0 and (" (%d %s)"):format(count, Plural(count, "spell", "spells")) or ""
	local line = ("New spells at your trainer%s: about %s%s."):format(what, Coin(cost), guess and GUESS or "")
	if (money or 0) >= cost then
		return line .. (" Your %s covers it."):format(Coin(money))
	end
	return line .. (" You have %s: %s short, so hold off on the auction house."):format(Coin(money or 0), Coin(cost - (money or 0)))
end

-- What training to keep money for: now if anything is due, else the next level within `within` levels.
-- -> cost, level, estimate (nil when nothing is close).
function Trainer.Due(b, level, within)
	if b.now.cost > 0 and not b.now.estimate then return b.now.cost, level, false end
	local n = b.next[1]
	if n and n.level <= level + (within or 2) then return n.cost, n.level, n.estimate end
	if b.now.cost > 0 then return b.now.cost, level, true end
end

-- At the auction house: one gentle note when a purchase could leave too little for training.
-- Says nothing when you have at least twice what the training costs.
function Trainer.AHLine(b, money, level)
	local need, at, guess = Trainer.Due(b, level)
	if not need or need <= 0 or (money or 0) >= 2 * need then return nil end
	local when = at <= level and "now" or ("at level " .. at)
	if (money or 0) < need then
		return ("Training %s costs about %s%s and you have %s: buy only what you need here."):format(when, Coin(need), guess and " (rough guess)" or "", Coin(money or 0))
	end
	return ("Keep about %s for training %s%s: up to %s is free to spend here."):format(Coin(need), when, guess and " (rough guess)" or "", Coin(money - need))
end

-- The budget in a few lines (for /rob train and the AI's coach_advice). ctx = { budget, money, level,
-- riding = goal or nil }. -> list of { key, text }.
function Trainer.Advice(ctx)
	local out = {}
	local function add(key, text) out[#out + 1] = { key = key, text = text } end
	local b, money, level = ctx.budget, ctx.money or 0, ctx.level or 1
	if b.now.cost > 0 and not b.now.estimate then
		add("now", ("Trainable now: %d %s, about %s."):format(b.now.count, Plural(b.now.count, "spell", "spells"), Coin(b.now.cost)))
	elseif b.now.estimate then
		add("now", ("Level %d spells: about %s%s."):format(level, Coin(b.now.cost), GUESS))
	elseif b.cached then
		add("now", "Nothing new to train right now.")
	end
	local ahead = 0
	for _, n in ipairs(b.next) do
		ahead = ahead + n.cost
		add("next:" .. n.level, ("Level %d: %s%s."):format(n.level,
			n.count > 0 and ("%d %s, about %s"):format(n.count, Plural(n.count, "spell", "spells"), Coin(n.cost)) or ("about " .. Coin(n.cost)),
			n.estimate and " (rough Classic guess, UNCONFIRMED for Forever)" or ""))
	end
	local nowCost = b.now.cost
	local total = nowCost + ahead
	if money < nowCost then
		add("gold", ("Gold: %s, %s short for what's trainable now."):format(Coin(money), Coin(nowCost - money)))
	elseif money < total then
		add("gold", ("Gold: %s. Enough for now; %s more for the next %d training %s."):format(Coin(money), Coin(total - money), #b.next, Plural(#b.next, "level", "levels")))
	else
		add("gold", ("Gold: %s, enough for now and the next %d training %s."):format(Coin(money), #b.next, Plural(#b.next, "level", "levels")))
	end
	local r = ctx.riding
	if r then
		local spare = money - total
		add("riding", ("Riding at %d: %s, %s at Honored with your capital (%s). %s"):format(r.lvl, Coin(r.cost), Coin(r.honored), r.note,
			spare >= r.cost and "You already have it after training."
			or spare <= 0 and ("Training comes first; save %s on top of it."):format(Coin(r.cost))
			or ("After training you'd have %s toward it, %s to go."):format(Coin(spare), Coin(r.cost - spare))))
	end
	return out
end

-- Trainers --------------------------------------------------------------------------------------
-- "MAGE" -> "Mage": the class trainers' tr field in the data addon.
function Trainer.ClassName(token)
	token = tostring(token or "")
	return token:sub(1, 1):upper() .. token:sub(2):lower()
end

-- Is the open trainer your class trainer? Locale-proof: no display text is matched against English.
-- tradeskill = IsTradeskillTrainer(); npc = the data addon's service record for the NPC (or nil);
-- skillLines / bookLines = the trainer services' skill line names and your spellbook's tab names, both
-- in the client's language. A known NPC decides by its exact class (weapon masters, riding and pet
-- trainers list other or several names); an unknown NPC counts when a service's skill line is one of
-- your spellbook tabs (UNCONFIRMED: true for Classic trainers, in-game test TR1 checks Forever's).
function Trainer.IsClassTrainer(tradeskill, npc, class, skillLines, bookLines)
	if tradeskill then return false end
	if npc and npc.tr then return npc.tr == Trainer.ClassName(class) end
	local tabs = {}
	for _, n in ipairs(bookLines or {}) do tabs[n] = true end
	for _, s in ipairs(skillLines or {}) do if tabs[s] then return true end end
	return false
end

-- The nearest of your class's trainers: hits = DB.FindService results; dist(npc) -> yards or nil.
function Trainer.PickTrainer(hits, class, dist)
	local want, best, bestD = Trainer.ClassName(class), nil, nil
	for _, h in ipairs(hits or {}) do
		local n = h.npc
		if n and n.tr == want and n.c then
			local d = dist and dist(n) or nil
			if d == nil and h.dist and h.dist < math.huge then d = h.dist end
			if not best or (d and (not bestD or d < bestD)) then best, bestD = h, d end
		end
	end
	return best, bestD
end

-- Game side -------------------------------------------------------------------------------------
local QD = function() return ns.QuestData end

local function NpcRecord(id)
	local qd = QD()
	return id and qd and qd.Ready() and qd.db.services and qd.db.services[id] or nil
end

local function BookLines()
	local out, SB = {}, C_SpellBook
	if not (SB and SB.GetNumSpellBookSkillLines and SB.GetSpellBookSkillLineInfo) then return out end
	-- line 1 is General (UNCONFIRMED on Forever); the rest are your class's tabs
	for line = 2, (SB.GetNumSpellBookSkillLines() or 0) do
		local info = SB.GetSpellBookSkillLineInfo(line)
		if type(info) == "table" and info.name then out[#out + 1] = info.name end
	end
	return out
end

function Trainer.ReadServices()
	local list, skills = {}, {}
	for i = 1, (GetNumTrainerServices and GetNumTrainerServices() or 0) do
		local name, sub, kind = GetTrainerServiceInfo(i)
		local cost = GetTrainerServiceCost and GetTrainerServiceCost(i) or 0
		local level = GetTrainerServiceLevelReq and GetTrainerServiceLevelReq(i) or 0
		list[#list + 1] = { name = name, sub = sub, kind = kind, cost = cost, level = level }
		local line = GetTrainerServiceSkillLine and GetTrainerServiceSkillLine(i)
		if line then skills[#skills + 1] = line end
	end
	return list, skills
end

-- The trainer window is open: if it's your class trainer, cache its list. Never buys anything.
function Trainer.Scan()
	if not ns.char then return end
	local _, class = UnitClass("player")
	local npcID = ns.Guide and ns.Guide.NpcFromGUID and ns.Guide.NpcFromGUID(UnitGUID("npc"))
	local services, skills = Trainer.ReadServices()
	local tradeskill = IsTradeskillTrainer and IsTradeskillTrainer() or false
	if not Trainer.IsClassTrainer(tradeskill, NpcRecord(npcID), class, skills, BookLines()) then return false end
	local hides = false
	if GetTrainerServiceTypeFilter then
		local ok, shown = pcall(GetTrainerServiceTypeFilter, "unavailable")
		hides = ok and shown == false
	end
	local ttype
	if C_Trainer and C_Trainer.GetTrainerType then
		local ok, t = pcall(C_Trainer.GetTrainerType)
		ttype = ok and t or nil
	end
	local mapID, x, y = ns.Map.PlayerPos()
	local prev = ns.char.training
	ns.char.training = {
		seenAt = time(), seenLevel = UnitLevel("player"), class = class, hidesUnavailable = hides, trainerType = ttype,
		trainer = { npc = npcID, mapID = mapID, x = x and math.floor(x * 1000) / 10, y = y and math.floor(y * 1000) / 10 },
		levels = Trainer.Parse(services),
	}
	local b = Trainer.Budget(ns.char.training, UnitLevel("player"))
	local sig = b.now.count .. ":" .. b.now.cost
	if not prev or prev.sig ~= sig then
		ns.Log("training", ("class trainer: %d trainable for %s%s"):format(b.now.count, Trainer.FormatMoney(b.now.cost),
			b.next[1] and (", next level %d for %s"):format(b.next[1].level, Trainer.FormatMoney(b.next[1].cost)) or ""))
	end
	ns.char.training.sig = sig
	return true
end

local open, queued = false, false
local function ScanSoon()
	if queued then return end
	queued = true
	-- the list fills in a moment after the window opens; buying a spell fires TRAINER_UPDATE
	C_Timer.After(0.3, ns.Guard("trainer", function() queued = false if open then Trainer.Scan() end end))
end
ns:On("TRAINER_SHOW", function() open = true ScanSoon() end)
ns:On("TRAINER_UPDATE", function() if open then ScanSoon() end end)
ns:On("TRAINER_CLOSED", function() open = false end)

function Trainer.RidingRank()
	local S = C_SkillInfo
	if not (S and S.GetSkillLineInfoByID) then return nil end
	local ok, a = pcall(S.GetSkillLineInfoByID, Trainer.RIDING_SKILL)
	return ok and type(a) == "table" and a.rank or nil
end

function Trainer.Context()
	local level = UnitLevel("player")
	local _, class = UnitClass("player")
	local cache = ns.char and ns.char.training
	return { level = level, money = GetMoney(), budget = Trainer.Budget(cache, level), cache = cache,
		riding = Trainer.Riding(Trainer.RidingRank(), class), class = class }
end

-- Nearest class trainer from the data addon (faction-friendly, as FindService filters) -> npc, yards
function Trainer.Nearest(class)
	local qd = QD()
	if not (qd and qd.Ready() and qd.db.DB.FindService) then return nil end
	local mapID, x, y = ns.Map.PlayerPos()
	local hits = qd.db.DB.FindService("trainer", qd.Who().faction, mapID, x and x * 100, y and y * 100)
	local best, d = Trainer.PickTrainer(hits, class, function(n) return (ns.Map.FromPlayer(n.c[1], n.c[2] / 100, n.c[3] / 100)) end)
	return best and best.npc, d
end

local function Ago(t)
	local s = math.max(0, time() - (t or 0))
	if s < 3600 then return ("%d min ago"):format(math.floor(s / 60)) end
	if s < 86400 then return ("%d h ago"):format(math.floor(s / 3600)) end
	return ("%d days ago"):format(math.floor(s / 86400))
end

-- /rob train
function Trainer.Report()
	local ctx = Trainer.Context()
	local c = ctx.cache
	if c and c.seenAt then
		ns.Print(("|cffffff00Training|r (from your class trainer's list, %s at level %d)"):format(Ago(c.seenAt), c.seenLevel or 0))
	else
		ns.Print("|cffffff00Training|r (no visit yet: costs are a rough Classic guess, UNCONFIRMED for Forever; open your class trainer once and I'll use its prices)")
	end
	for _, a in ipairs(Trainer.Advice(ctx)) do ns.Print("  " .. a.text) end
	if c and c.hidesUnavailable then
		ns.Print("  Your trainer window hides spells you can't learn yet, so later levels are guesses. Tick \"Unavailable\" in its filter to see them.")
	end
	local npc, d = Trainer.Nearest(ctx.class)
	if npc then
		ns.Print(("  Nearest %s trainer: |cffffd100%s|r - %s %.0f, %.0f%s (|cffffff00/rob find %s trainer|r to point the arrow)"):format(
			Trainer.ClassName(ctx.class), npc.n or "?", ns.Map.Name(npc.c[1]) or "?", npc.c[2], npc.c[3],
			d and (" (" .. ns.Map.FormatDistance(math.floor(d)) .. ")") or "", Trainer.ClassName(ctx.class):lower()))
	elseif c and c.trainer and c.trainer.mapID and c.trainer.x then
		ns.Print(("  Your last class trainer: %s %.0f, %.0f."):format(ns.Map.Name(c.trainer.mapID) or "?", c.trainer.x, c.trainer.y))
	end
end

-- For the snapshot (the AI): the cache plus the budget worked out at sync time.
function Trainer.Profile()
	local ctx = Trainer.Context()
	local b, c = ctx.budget, ctx.cache or {}
	local ahead = 0
	for _, n in ipairs(b.next) do ahead = ahead + n.cost end
	return {
		seenAt = c.seenAt, seenLevel = c.seenLevel, hidesUnavailable = c.hidesUnavailable, trainerType = c.trainerType,
		trainer = c.trainer, levels = c.levels, ridingRank = Trainer.RidingRank(),
		nowCost = b.now.cost, nowCount = b.now.count, nowEstimate = b.now.estimate or false, next = b.next,
		money = ctx.money, shortNow = math.max(0, b.now.cost - ctx.money), shortNext = math.max(0, b.now.cost + ahead - ctx.money),
		riding = ctx.riding and { level = ctx.riding.lvl, cost = ctx.riding.cost, honored = ctx.riding.honored, name = ctx.riding.name } or nil,
	}
end

-- Reminders ---------------------------------------------------------------------------------------
ns:On("PLAYER_LEVEL_UP", function(_, level)
	C_Timer.After(3, ns.Guard("trainer level-up", function()
		if not (ns.Active() and ns.char) then return end
		level = tonumber(level) or UnitLevel("player")
		local line = Trainer.LevelUpLine(ns.char.training, level, GetMoney())
		if line then
			ns.Say(line, "train:level:" .. level)
			ns.Log("training", line)
		end
	end))
end)

-- Auction house: at most one note per visit (on open, or when a purchase takes you below training money).
local ahOpen, ahNoted = false, false
local function AHCheck(crossing)
	if not (ahOpen and not ahNoted and ns.Active() and ns.char) then return end
	local ctx = Trainer.Context()
	local need = Trainer.Due(ctx.budget, ctx.level)
	if crossing and not (need and ctx.money < need) then return end
	local line = Trainer.AHLine(ctx.budget, ctx.money, ctx.level)
	if line then
		ahNoted = true
		ns.Say(line, "train:ah:" .. ctx.level .. (crossing and ":below" or ""))
	end
end
ns:On("AUCTION_HOUSE_SHOW", function()
	ahOpen, ahNoted = true, false
	C_Timer.After(1, ns.Guard("trainer ah", function() AHCheck(false) end))
end)
ns:On("AUCTION_HOUSE_CLOSED", function() ahOpen = false end)
ns:On("PLAYER_MONEY", function() if ahOpen then ns.Safe("trainer ah", AHCheck, true) end end)
