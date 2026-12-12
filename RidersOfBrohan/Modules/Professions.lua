-- Profession coach: when to train the next rank, when a gathering skill has fallen behind your
-- level, and which slots are still free. Reads skills and level only; never trains or crafts.
--   Prof.Advice(ctx) -> list of { key, text } (pure, tested)
--   Prof.Context()   -> ctx from the game        Prof.Report() -> /rob prof
--   Prof.Nudge()     -> one line when something new is worth doing (level up, skill change)
-- ctx = { level, professions = { [name] = { rank, max } } }
local _, ns = ...
local Prof = {}
ns.Professions = Prof

local function RankFor(max)
	local R = ns.ProfessionRules.ranks
	for i, r in ipairs(R) do
		if max <= r.cap then return i, R[i + 1] end
	end
	return #R, nil
end

function Prof.Advice(ctx)
	local P, out = ns.ProfessionRules, {}
	local function add(key, text, once) out[#out + 1] = { key = key, text = text, once = once } end
	local level, profs = ctx.level or 1, ctx.professions or {}
	local primaries = 0
	for name, p in pairs(profs) do
		if P.primary[name] then primaries = primaries + 1 end
		if P.primary[name] or P.secondary[name] then
			local rank, max = p.rank or 0, p.max or 0
			local _, nextRank = RankFor(max)
			if nextRank and max > 0 and rank >= max - P.near then
				local how = P.special[name] and P.special[name][nextRank.name]
				local where = how and ("To go past %d, %s"):format(max, how)
					or ("Train %s %s at your trainer"):format(nextRank.name, name)
				local needLevel = P.gathering[name] and nextRank.gatherLevel or nextRank.level
				if level < needLevel then
					add("cap:" .. name, ("%s %d/%d: it can't go past %d until level %d, when you can learn %s."):format(name, rank, max,
						max, needLevel, nextRank.name), "cap:" .. name .. ":" .. max)
				elseif rank >= nextRank.skill then
					add("train:" .. name, ("%s %d/%d: %s%s."):format(name, rank, max, where,
						rank >= max and " - you get no more skill-ups until you do" or ""), "train:" .. name .. ":" .. max)
				end
			end
		end
	end
	-- gathering that has fallen behind the zones you level in
	local skin = profs.Skinning and profs.Skinning.rank
	if skin and level >= 12 then
		local need = P.SkinSkill(level)
		if skin < need - 10 then
			add("behind:Skinning", ("Skinning %d: mobs at your level (%d) need %d. Skin everything you kill, and lower-level beasts first."):format(skin, level, need), "behind:Skinning:" .. math.floor(level / 5))
		end
	end
	for _, name in ipairs({ "Herbalism", "Mining" }) do
		local r = profs[name] and profs[name].rank
		local want = level * P.gatherPerLevel
		if r and level >= 15 and r < want - P.gatherSlack then
			add("behind:" .. name, ("%s %d: nodes in zones at your level want about %d. Gather everything on your route for a while; Gathering focus (/rob herb or /rob mine) points at the ones you can pick."):format(name, r, want), "behind:" .. name .. ":" .. math.floor(level / 5))
		end
	end
	-- free slots
	if not profs["First Aid"] and level >= 6 then
		add("firstaid", "Learn First Aid: bandages heal you between fights for free, from cloth that humanoids drop.")
	end
	if level >= 5 and primaries < P.maxPrimary then
		add("slot", ("You have %d free profession slot%s. For gold while leveling, gathering pays best: Skinning with Herbalism or Mining."):format(P.maxPrimary - primaries, P.maxPrimary - primaries == 1 and "" or "s"))
	end
	table.sort(out, function(a, b) return a.key < b.key end)
	return out
end

function Prof.Context()
	return { level = UnitLevel("player"), professions = ns.State.Professions() }
end

function Prof.Report()
	local list = Prof.Advice(Prof.Context())
	if #list == 0 then ns.Print("Professions: nothing to do right now.") return end
	ns.Print("Professions:")
	for _, a in ipairs(list) do ns.Print("  " .. a.text) end
	ns.Print("Ranks are Classic numbers; Forever hasn't published its own (see the in-game test plan).")
end

-- one new line at a time; each piece of advice is said once (per rank cap, per 5 levels behind)
function Prof.Nudge()
	if not (ns.char and ns.db and ns.Active()) or ns.db.profNudges == false then return end
	ns.char.profSaid = ns.char.profSaid or {}
	for _, a in ipairs(Prof.Advice(Prof.Context())) do
		if a.once and not ns.char.profSaid[a.once] then
			ns.char.profSaid[a.once] = true
			ns.Say(a.text, "prof:" .. a.key, true)
			return a
		end
	end
end

ns:On("PLAYER_LEVEL_UP", function() C_Timer.After(4, function() pcall(Prof.Nudge) end) end)
ns:On("SKILL_LINES_CHANGED", function() C_Timer.After(2, function() pcall(Prof.Nudge) end) end)
