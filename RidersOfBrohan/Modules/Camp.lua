-- Camping coach: what camping can do for YOU right now, in plain words. Never places or uses
-- anything (that's the player's click); it only reads level, professions, rested XP and quests.
--   Camp.Advice(ctx) -> list of { key, text } (pure, tested)
--   Camp.Context()   -> ctx from the game        Camp.Report() -> /rob camp
--   Camp.Nudge()     -> one line when something new is worth knowing (level up, skill reached)
-- ctx = { level, class, professions = { [name] = { rank } }, restedPct (0-150), quests =
--   DB.CampingQuests(...) result or nil, outdoorsName, outdoorsWhere }
local _, ns = ...
local Camp = {}
ns.Camp = Camp

local function Rank(ctx, prof)
	local p = ctx.professions and ctx.professions[prof]
	return p and (p.rank or 0) or nil
end

function Camp.Advice(ctx)
	local C, out = ns.Camping, {}
	local function add(key, text) out[#out + 1] = { key = key, text = text } end
	local q = ctx.quests
	local level = ctx.level or 1
	if q and not q.unlocked then
		if level >= C.unlockLevel and q.outdoors then
			add("unlock", ("Camping isn't unlocked yet: take |cffffd100The Great Outdoors|r%s. Sitting at a camp gives an hour of buffs."):format(ctx.outdoorsWhere and (" " .. ctx.outdoorsWhere) or ""))
		end
		return out
	end
	-- the campfire itself (Cooking)
	local cooking = Rank(ctx, "Cooking")
	if not cooking then
		add("cooking", "Learn Cooking: every camp starts with a Basic Campfire (Simple Wood + Flint and Tinder).")
	else
		local best, nextFire
		for _, f in ipairs(C.campfires) do
			if cooking >= f.cooking then best = f elseif not nextFire then nextFire = f end
		end
		if best then add("fire", ("Your campfire: %s (%d camp objects around it, %s)."):format(best.name, best.slots, best.wood)) end
		if nextFire and cooking >= nextFire.cooking - 30 then
			add("fire_next", ("At Cooking %d: %s, %d objects (%s)."):format(nextFire.cooking, nextFire.name, nextFire.slots, nextFire.from))
		end
	end
	-- each profession's object
	local caster = C.casters[ctx.class or ""]
	for prof, o in pairs(C.objects) do
		local r = Rank(ctx, prof)
		if r then
			local mine = o.excl and o.excl[1] == ctx.class
			if r >= 20 then
				local course = q and q.course and q.course[prof]
				local tail = mine and (" Your own %s gives the same buff, so it won't stack."):format(o.excl[2]) or ""
				add("obj:" .. prof, ("%s %d: you can build the |cffffd100%s|r (%s; %s)%s%s"):format(prof, r, o.name, o.buff, o.mats,
					course and " - the Camping 101 quest teaches it" or " - your trainer teaches it", tail ~= "" and ("." .. tail) or "."))
			elseif r >= 5 then
				add("soon:" .. prof, ("At %s 20 you can build the %s (%s)."):format(prof, o.name, o.buff))
			end
			for _, u in ipairs(C.upgrades[prof] or {}) do
				if r < u[1] and r >= u[1] - 25 then
					add("up:" .. prof, ("At %s %d: %s - blueprint from %s."):format(prof, u[1], u[2], u[3]))
					break
				end
			end
		end
	end
	-- rested: the Camp Tent tops you up to 5% of a level
	local lw = Rank(ctx, "Leatherworking")
	if lw and lw >= 20 and (ctx.restedPct or 0) < 5 then
		add("tent", "Your rested XP is under 5% of a level: put up your Camp Tent and sit a minute to top it up.")
	elseif (ctx.restedPct or 0) < 5 and level >= 6 and not lw then
		add("rest", "Rested XP is low. An inn fills it while you're logged out; a Leatherworker's Camp Tent tops it up to 5% at camp.")
	end
	if level >= C.sleepingBag.level and level <= 30 then
		add("bag", ("%s - the chain starts with \"%s\"."):format(C.sleepingBag.note, C.sleepingBag.chain))
	end
	-- what to look for in a group camp
	if caster ~= nil then
		add("role", caster and "As a caster, look for camps with a Mana Well, Incense Candle or Faction Banner."
			or "For melee, look for camps with a Sharpening Wheel, Lodestone or Camp Chair.")
	end
	table.sort(out, function(a, b) return a.key < b.key end)
	return out
end

function Camp.Context()
	local QD = ns.QuestData
	local _, class = UnitClass("player")
	local xpMax = UnitXPMax("player")
	local rested = GetXPExhaustion and GetXPExhaustion() or 0
	local ctx = { level = UnitLevel("player"), class = class, professions = ns.State.Professions(),
		restedPct = (xpMax and xpMax > 0) and (rested or 0) / xpMax * 100 or 0 }
	if QD and QD.Ready() and QD.db.DB.CampingQuests then
		local map, x, y = ns.Map.PlayerPos()
		ctx.quests = QD.db.DB.CampingQuests(QD.Who(), QD.Completed(), map, x and x * 100, y and y * 100)
		local q = ctx.quests.outdoors and QD.Quest(ctx.quests.outdoors)
		if q and q.sl then
			local n = q.s and QD.NPC(q.s)
			ctx.outdoorsWhere = ("from %s (%s %.0f, %.0f)"):format(n and n.n or "the camp NPC", ns.Map.Name(q.sl[1]) or "?", q.sl[2], q.sl[3])
		end
	end
	return ctx
end

function Camp.Report()
	local list = Camp.Advice(Camp.Context())
	ns.Print("|cffffff00Camping|r")
	if #list == 0 then ns.Print("Nothing to add right now.") end
	for _, a in ipairs(list) do ns.Print("  " .. a.text) end
end

-- One short line when something new opens up (unlock, a profession reaching 20, a kit upgrade)
function Camp.Nudge()
	if not (ns.char and ns.Active()) then return end
	ns.char.campSaid = ns.char.campSaid or {}
	for _, a in ipairs(Camp.Advice(Camp.Context())) do
		local k = a.key:match("^(%a+)")
		if (k == "unlock" or k == "obj" or k == "fire" or k == "tent") and not ns.char.campSaid[a.key] then
			if a.key ~= "tent" then ns.char.campSaid[a.key] = true end
			ns.Say(a.text, "camp:" .. a.key)
			return a
		end
	end
end

ns:On("PLAYER_LEVEL_UP", function() C_Timer.After(3, function() pcall(Camp.Nudge) end) end)
ns:On("SKILL_LINES_CHANGED", function() C_Timer.After(1, function() pcall(Camp.Nudge) end) end)
ns:On("PLAYER_ENTERING_WORLD", function() C_Timer.After(12, function() pcall(Camp.Nudge) end) end)
