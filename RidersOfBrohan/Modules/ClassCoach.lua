-- Class coach: the class quests worth a trip (pets, totems, stances, forms) and short pacing notes.
-- Never takes a quest or travels; it only reads level, class and quest state.
--   ClassCoach.Advice(ctx) -> list of { key, text } (pure, tested)
--   ClassCoach.Context()   -> ctx from the game     ClassCoach.Report() -> /rob class
--   ClassCoach.Nudge()     -> one line on level-up when a milestone opens or is close
-- ctx = { class, level, status = { [i] = DB.NamedQuests(...) result for milestone i } }
-- Without status (no data addon) every milestone counts as not started and has no giver.
local _, ns = ...
local CC = {}
ns.ClassCoach = CC

CC.SOON = 2    -- mention a milestone this many levels before it opens

function CC.Advice(ctx)
	local out = {}
	local function add(key, text) out[#out + 1] = { key = key, text = text } end
	local level = ctx.level or 1
	for i, m in ipairs((ns.ClassMilestones or {})[ctx.class or ""] or {}) do
		local st = ctx.status and ctx.status[i]
		-- a quest of another faction or race: not for this character
		if not (st and not st.exists) and not (st and (st.done or st.inLog)) then
			if level >= m.level then
				local where = st and st.where
				add(("due:%02d"):format(m.level), ("Class quest (level %d): %s - %s. %s"):format(m.level, m.reward, m.why,
					where and ("Take \"" .. (st.name or m.quests[1]) .. "\" " .. where .. ".")
					or "Ask your class trainer where it starts."))
			elseif level >= m.level - CC.SOON then
				add(("soon:%02d"):format(m.level), ("At level %d: %s from a class quest (%s)."):format(m.level, m.reward, m.why))
			end
		end
	end
	for i, p in ipairs((ns.ClassPace or {})[ctx.class or ""] or {}) do
		if level >= p[1] then add(("pace:%d"):format(i), p[2]) end
	end
	return out
end

function CC.Context()
	local QD = ns.QuestData
	local _, class = UnitClass("player")
	local ctx = { class = class, level = UnitLevel("player") }
	if QD and QD.Ready() and QD.db.DB.NamedQuests then
		ctx.status = {}
		local who, done, log = QD.Who(), QD.Completed(), QD.InLog()
		for i, m in ipairs((ns.ClassMilestones or {})[class or ""] or {}) do
			local st = QD.db.DB.NamedQuests(who, done, log, m.quests)
			local q = st.avail and QD.Quest(st.avail)
			if q then
				st.name = q.n
				local n = q.s and QD.NPC(q.s)
				local map = q.sl and ns.Map.Name(q.sl[1])
				st.where = ("from %s%s"):format(n and n.n or "your class trainer",
					map and (" (%s %.0f, %.0f)"):format(map, q.sl[2], q.sl[3]) or "")
			end
			ctx.status[i] = st
		end
	end
	return ctx
end

function CC.Report()
	local list = CC.Advice(CC.Context())
	ns.Print("|cffffff00Class|r")
	if #list == 0 then ns.Print("Nothing class-specific right now.") end
	for _, a in ipairs(list) do ns.Print("  " .. a.text) end
end

-- One line on level-up: a milestone that just opened (or is still waiting), else one that's close.
function CC.Nudge()
	if not (ns.char and ns.Active()) then return end
	ns.char.classSaid = ns.char.classSaid or {}
	local said = ns.char.classSaid
	local level = UnitLevel("player")
	for _, a in ipairs(CC.Advice(CC.Context())) do
		local key = a.key .. "@" .. level
		local kind = a.key:match("^(%a+)")
		-- due: once per level until started; soon and pace: once ever
		local once = kind == "due" and key or a.key
		if not said[once] then
			said[once] = true
			ns.Say(a.text, "class:" .. a.key)
			return a
		end
	end
end

ns:On("PLAYER_LEVEL_UP", function() C_Timer.After(5, function() pcall(CC.Nudge) end) end)
ns:On("PLAYER_ENTERING_WORLD", function() C_Timer.After(15, function() pcall(CC.Nudge) end) end)
