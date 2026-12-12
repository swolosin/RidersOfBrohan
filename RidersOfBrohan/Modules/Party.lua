-- Party coach: what changes when you quest in a group. Never invites, loots or targets; it only
-- reads the group's size, levels and classes (State.Party) and says a line once per session.
--   Party.Advice(ctx)  -> list of { key, text } (pure, tested; the MCP coach uses it too)
--   Party.Context()    -> ctx from the game        Party.Report() -> /rob party
--   Party.Nudge()      -> says each line at most once per session, when the group changes
-- ctx = { level, size, raid, members = { { level, class }, ... } } (State.Party plus your level)
--
-- Facts (read 2026-12-12):
-- * Killing a quest mob counts for the whole party, but quest items drop for each player on their
--   own, so a group of N needs N times the drops (Icy Veins, "WoW Forever players are leveling solo
--   because grouping slows quests down", 4 Oct 2026, beta). Blizzard's hotfixes since launch make
--   only some named items drop for the whole party (Nov 6-17 2026, news 24315281), no general rule.
--   That kill objectives are shared in a party is standard WoW, not restated for Forever: UNCONFIRMED.
-- * Dungeon kills give no XP to anyone in the party when a member is more than 12 levels above the
--   mob (Kaivax, "Player Level Dungeon XP Adjustment - November 14", via Warcraft Tavern and Icy
--   Veins, 15 Nov 2026). Icy Veins also words it "12 or more": the exact edge is UNCONFIRMED.
--   Outdoors each player's gray-mob penalty uses their own level (beta notes, 8 Oct 2026).
local _, ns = ...
local P = {}
ns.Party = P

P.GAP = 10              -- warn about XP when a member is more than this many levels from you
P.DUNGEON_TRIVIAL = 12  -- Blizzard Nov 14 2026: no party XP when a member is > this above the mob

-- The member furthest from your level: gap (signed, member minus you) and that member, or nil.
function P.WidestGap(ctx)
	local level, best, who = ctx.level or 1, 0, nil
	for _, m in ipairs(ctx.members or {}) do
		if m.level and math.abs(m.level - level) > math.abs(best) then best, who = m.level - level, m end
	end
	return who and best or nil, who
end

function P.Advice(ctx)
	local out = {}
	if (ctx.size or 1) < 2 then return out end
	local function add(key, text) out[#out + 1] = { key = key, text = text } end
	add("loot", "Grouped: kill objectives count for everyone, but quest items drop for each player separately, "
		.. "so collect quests take longer the more of you there are. Favour kill quests while grouped; "
		.. "do the collect quests solo.")
	local gap = P.WidestGap(ctx)
	if gap and math.abs(gap) > P.GAP then
		local high = math.max(ctx.level or 1, (ctx.level or 1) + gap)
		add("gap", ("%s In dungeons a mob gives nobody XP when anyone in the party is more than %d levels above it "
			.. "(Blizzard, Nov 14), so with a level %d along only mobs of level %d or higher count. "
			.. "Outdoors each of you gets XP by your own level.")
			:format(gap > 0 and ("A party member is %d levels above you."):format(gap)
				or ("You are %d levels above a party member."):format(-gap),
				P.DUNGEON_TRIVIAL, high, math.max(1, high - P.DUNGEON_TRIVIAL)))
	end
	return out
end

function P.Context()
	local party = ns.State.Party()
	party.level = UnitLevel("player")
	return party
end

function P.Report()
	local ctx = P.Context()
	ns.Print("|cffffff00Party|r")
	if (ctx.size or 1) < 2 then ns.Print("  You're solo: every quest item that drops is yours.") return end
	local levels = {}
	for _, m in ipairs(ctx.members) do levels[#levels + 1] = tostring(m.level or "?") end
	ns.Print(("  %s of %d, levels %s."):format(ctx.raid and "Raid" or "Party", ctx.size, table.concat(levels, ", ")))
	for _, a in ipairs(P.Advice(ctx)) do ns.Print("  " .. a.text) end
end

-- once per session for each line (not saved: a new session is a new reminder)
local said = {}
function P.Nudge()
	local new = {}
	for _, a in ipairs(P.Advice(P.Context())) do
		if not said[a.key] then
			said[a.key] = true
			ns.Say(a.text, "party:" .. a.key)
			new[#new + 1] = a
		end
	end
	return new
end

-- several roster events arrive together when a group forms; answer the last one
local pending = false
ns:On("GROUP_ROSTER_UPDATE", function()
	if pending then return end
	pending = true
	C_Timer.After(3, function()
		pending = false
		if ns.Active() then ns.Safe("party", P.Nudge) end
	end)
end)
