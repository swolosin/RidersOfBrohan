-- RidersOfBrohan: /rob selftest - checks every game API the addon depends on, in the
-- live client, and saves the report for the AI tools (read after /rob sync).
local _, ns = ...

local T = {}
ns.SelfTest = T

function T.Run()
	local results = {}
	local function check(name, ok, detail)
		results[#results + 1] = { name = name, ok = ok and true or false, detail = detail and tostring(detail) or nil }
	end
	local function try(name, fn)
		local ok, a, b = xpcall(fn, ns.Traceback)
		if not ok then check(name, false, "ERROR " .. tostring(a)) return end
		check(name, a, b)
	end

	try("client build", function()
		local v, build, _, iface = GetBuildInfo()
		return true, ("%s (%s) interface %s"):format(tostring(v), tostring(build), tostring(iface))
	end)

	-- events that couldn't be registered
	check("events registered", #ns.badEvents == 0, #ns.badEvents > 0 and table.concat(ns.badEvents, ", ") or nil)

	-- position & map
	local mapID, x, y
	try("player map", function()
		mapID, x, y = ns.Map.PlayerPos()
		return mapID ~= nil, ("%s %s"):format(tostring(mapID), tostring(ns.Map.Name(mapID)))
	end)
	try("player position", function() return x ~= nil, x and ("%.1f, %.1f"):format(x * 100, y * 100) or "nil (instance?)" end)
	try("zone of map", function()
		local z, name = ns.Map.ZoneOf(mapID)
		return z ~= nil, ("%s %s"):format(tostring(z), tostring(name))
	end)
	try("world coords", function()
		local c, wx, wy = ns.Map.World(mapID, x, y)
		return c ~= nil, ("continent %s  %.0f, %.0f"):format(tostring(c), wx or 0, wy or 0)
	end)
	try("facing", function()
		local f = GetPlayerFacing and GetPlayerFacing()
		return f ~= nil, f and ("%.2f rad"):format(f)
	end)

	-- zone names in our data vs the client's names
	try("zone names", function()
		local missing = {}
		for name in pairs(ns.Zones) do
			if not ns.Map.IdByName(name) then missing[#missing + 1] = name end
		end
		table.sort(missing)
		return #missing == 0, #missing > 0 and ("unknown to client: " .. table.concat(missing, ", ")) or "all resolve"
	end)
	try("zone map ids", function()
		local parts = {}
		for _, n in ipairs({ "Elwynn Forest", "Westfall", "Redridge Mountains", "Wetlands", "Duskwood" }) do
			parts[#parts + 1] = n .. "=" .. tostring(ns.Map.IdByName(n))
		end
		return true, table.concat(parts, " ")
	end)

	-- waypoint / arrow
	try("arrow texture", function() return ns.Arrow.textureOK ~= false, "SetTexture returned " .. tostring(ns.Arrow.textureOK) end)
	try("texture rotation", function() return ns.Arrow.CanRotate(), nil end)
	try("blizzard waypoint api", function()
		local ok = UiMapPoint and C_Map.SetUserWaypoint and C_SuperTrack and C_SuperTrack.SetSuperTrackedUserWaypoint
		local can = mapID and C_Map.CanSetUserWaypointOnMap and C_Map.CanSetUserWaypointOnMap(mapID)
		return ok and true or false, "can set on this map: " .. tostring(can)
	end)

	-- quests & professions
	try("quest log api", function()
		local qs = ns.State.Quests()
		return true, ("C_QuestLog, %d quests read"):format(#qs)
	end)
	try("professions", function()
		local p, list = ns.State.Professions(), {}
		for name, v in pairs(p) do list[#list + 1] = ("%s %s/%s"):format(name, tostring(v.rank), tostring(v.max)) end
		table.sort(list)
		return true, "C_SkillInfo: " .. (#list > 0 and table.concat(list, ", ") or "none found")
	end)
	try("gathering spell names", function()
		local name = C_Spell.GetSpellName
		local h, m = name(2366), name(2575)
		return h ~= nil and m ~= nil, ("2366=%s 2575=%s (matched by ID; names are only a fallback)"):format(tostring(h), tostring(m))
	end)
	-- which gathering spell IDs this character knows (UNCONFIRMED: Forever's IDs, Data/Gathering.lua)
	try("gathering spells known", function()
		local known, ids = {}, {}
		for id in pairs(ns.GatherSpellID) do ids[#ids + 1] = id end
		table.sort(ids)
		for _, id in ipairs(ids) do
			if C_SpellBook.IsSpellKnown(id) then known[#known + 1] = ("%d %s (%s)"):format(id, ns.GatherSpellID[id], tostring(C_Spell.GetSpellName(id))) end
		end
		local p = ns.State.Professions()
		local expect = p.Herbalism or p.Mining
		return #known > 0 or not expect, #known > 0 and table.concat(known, ", ")
			or (expect and "you have a gathering profession but none of its spell IDs is known: the IDs differ on Forever" or "no gathering profession")
	end)
	-- leveling coach data and Forever's camping (added 2026-12-12; see docs/QA/IN_GAME_TEST_PLAN.md)
	try("mob levels data", function()
		local QD = ns.QuestData
		if not (QD and QD.Ready()) then return false, "quest data not loaded" end
		local n = 0
		for _ in pairs(QD.db.npcLevels or {}) do n = n + 1 end
		local lo, hi = QD.db.DB.MobLevel(299)   -- Young Wolf, Elwynn Forest: level 1 in Classic
		return n > 0, ("%d NPCs with levels; Young Wolf = %s-%s"):format(n, tostring(lo), tostring(hi))
	end)
	try("camping", function()
		local ctx = ns.Camp.Context()
		local q = ctx.quests
		if not q then return false, "quest data not loaded" end
		return true, ("unlocked=%s, The Great Outdoors=%s, rested %.1f%%, %d tip(s)"):format(tostring(q.unlocked),
			tostring(q.outdoors), ctx.restedPct or 0, #ns.Camp.Advice(ctx))
	end)
	try("profession coach", function()
		local list = ns.Professions.Advice(ns.Professions.Context())
		return true, ("%d tip(s)%s"):format(#list, list[1] and (": " .. list[1].text) or "")
	end)
	-- class trainer reading (Trainer.lua; in-game tests TR1-TR6). Only reads: never BuyTrainerService.
	try("trainer api", function()
		local have = GetNumTrainerServices and GetTrainerServiceInfo and GetTrainerServiceCost and GetTrainerServiceLevelReq
		local c = ns.char and ns.char.training
		return have and true or false, ("IsTradeskillTrainer=%s C_Trainer.GetTrainerType=%s coin text=%s riding skill %d=%s; last visit: %s"):format(
			tostring(IsTradeskillTrainer ~= nil), tostring(C_Trainer ~= nil and C_Trainer.GetTrainerType ~= nil),
			tostring(C_CurrencyInfo ~= nil and C_CurrencyInfo.GetCoinText ~= nil), ns.Trainer.RIDING_SKILL, tostring(ns.Trainer.RidingRank()),
			c and c.seenAt and ("level %s, %d level(s) listed, trainer type %s"):format(tostring(c.seenLevel), #(c.levels or {}), tostring(c.trainerType)) or "none")
	end)
	try("bags", function()
		local free, total = ns.State.BagSpace()
		return total > 0, ("%d/%d free"):format(free, total)
	end)

	-- Questie
	local loader = _G.QuestieLoader
	check("questie loaded", loader ~= nil)
	check("quest locations ready (" .. ns.QuestLoc.Source() .. ")", ns.QuestLoc.Ready())
	if loader then
		try("questie modules", function()
			local missing = {}
			local want = {
				{ "QuestieDB", "GetQuest" }, { "DistanceUtils", "GetNearestSpawnForQuest" },
				{ "DistanceUtils", "GetNearestFinisherOrStarter" }, { "ZoneDB", "GetUiMapIdByAreaId" },
				{ "AvailableQuests", "__availableQuests" },
			}
			for _, w in ipairs(want) do
				local m = loader:ImportModule(w[1])
				if not (m and m[w[2]]) then missing[#missing + 1] = w[1] .. "." .. w[2] end
			end
			return #missing == 0, #missing > 0 and ("missing " .. table.concat(missing, ", ")) or nil
		end)
		try("questie available quests", function()
			local set = loader:ImportModule("AvailableQuests").__availableQuests or {}
			local n = 0
			for _ in pairs(set) do n = n + 1 end
			local list = ns.QuestLoc.AvailableQuests(UnitLevel("player"))
			return true, ("%d in Questie, %d usable for your level"):format(n, #list)
		end)
		try("questie locates log quests", function()
			local found, missing = 0, {}
			for _, q in ipairs(ns.State.Quests()) do
				if ns.QuestLoc.NearestForQuest(q.id) then found = found + 1 else missing[#missing + 1] = q.title end
			end
			return #missing == 0, ("%d located%s"):format(found, #missing > 0 and ("; no location: " .. table.concat(missing, ", ")) or "")
		end)
	end

	-- New features: spell ranks, window automation, quest XP, talents
	check("action bar api", (GetActionInfo and PlaceAction and ClearCursor and C_Spell.PickupSpell) and true or false)
	try("spell ranks", function()
		local best, n = ns.Ranks.BestKnown(), 0
		for _ in pairs(best) do n = n + 1 end
		local stale = ns.Ranks.Upgrade(true)
		return n > 0, ("%d ranked spells known, %d bar slot(s) on an old rank"):format(n, #stale)
	end)
	check("quest dialog api", (AcceptQuest and CompleteQuest and GetQuestReward and C_GossipInfo and C_GossipInfo.SelectActiveQuest) and true or false)
	try("quest xp from client", function()
		local list = ns.Automation.QuestXP()
		local top = list[1]
		return GetQuestLogRewardXP ~= nil, top and ("top: %s %d XP"):format(top.title or top.id, top.xp) or "log empty"
	end)
	try("quest log and flight paths", function()
		local L, n = ns.Logistics, 0
		for _ in pairs(ns.char.flights or {}) do n = n + 1 end
		local max = L.LogMax()
		-- UNCONFIRMED: whether the reported size is Forever's cap or the engine's 35 (test R7)
		return max ~= nil, ("log size %s (UNCONFIRMED as Forever's cap), %d quests in it; %d flight master(s) known%s; taxi API %s"):format(
			tostring(max), #ns.State.Quests(), n, (type(ns.char.flightsSeeded) == "table" and next(ns.char.flightsSeeded)) and "" or " (no flight map opened yet)",
			tostring(C_TaxiMap ~= nil and C_TaxiMap.GetAllTaxiNodes ~= nil))
	end)
	try("travel planner", function()
		local L = ns.Logistics
		local b, cd = L.Bind(), L.HearthCooldown()
		local speed, mounted = L.GroundSpeed()
		-- UNCONFIRMED: GetUnitSpeed while mounted, the Hearthstone spell ID and HEARTHSTONE_BOUND (tests T1-T4)
		return C_Container ~= nil and C_Container.GetItemCooldown ~= nil and GetUnitSpeed ~= nil and IsMounted ~= nil,
			("hearth %s (%s), cooldown %s; ground speed %.1f yd/s%s; %d flight node(s) placed"):format(
			tostring(b and b.n), b and b.x and ("spot from " .. tostring(b.how)) or "spot unknown",
			cd == nil and "no hearthstone" or L.Duration(cd), speed, mounted and " (mount seen)" or " (walking)", #L.KnownNodes())
	end)
	try("talents (C_Traits)", function()
		local t = ns.State.Talents()
		return true, ("%d talent(s) read"):format(#t)
	end)

	-- quest narration (C_VoiceChat text-to-speech) and the journal; achievements are a probe only
	try("text to speech", function()
		local N = ns.Narrator
		local has = C_VoiceChat and C_VoiceChat.SpeakText
		local m, f = 0, 0
		for _, v in ipairs(N.Voices()) do
			local s = N.GuessSex(v.name)
			if s == 2 then m = m + 1 elseif s == 3 then f = f + 1 end
		end
		return has and true or false, ("SpeakText=%s, %d voice(s) (%d male, %d female by name), %s%s%s"):format(tostring(has ~= nil),
			#N.Voices(), m, f, N.api and "spoke OK" or "not tried yet (/rob voice test)",
			N.apiError and (", last error: " .. N.apiError) or "", N.OtherVoice() and (", " .. N.OtherVoice() .. " loaded") or "")
	end)
	try("quest journal", function()
		local n, withText = 0, 0
		for _, e in pairs(ns.char.journal or {}) do n = n + 1 if e.x then withText = withText + 1 end end
		return true, ("%d quest(s), %d with text"):format(n, withText)
	end)
	check("achievement api", true, ("GetAchievementInfo=%s C_AchievementInfo=%s"):format(tostring(_G.GetAchievementInfo ~= nil), tostring(_G.C_AchievementInfo ~= nil)))
	check("auctionator api", _G.Auctionator and _G.Auctionator.API and _G.Auctionator.API.v1 and true or false)
	try("other automation addons", function() return ns.Clash.SelfTest() end)
	check("tomtom", _G.TomTom ~= nil, _G.TomTom and (_G.TomTom._claudeGuide and "RidersOfBrohan stand-in" or "real TomTom") or "none")

	try("single-button assistant", function()
		local a = ns.State.Assisted()
		return true, a.exists and ("in client, available=" .. tostring(a.available) .. (a.reason and (" (" .. tostring(a.reason) .. ")") or "")) or "not in this client"
	end)
	try("action bars + keybinds", function()
		local s = ns.Bars.Snapshot()
		return #s.slots > 0, #s.slots .. " slots, " .. #s.macros .. " macros"
	end)
	try("current goal", function()
		ns.Guide:Recompute()
		local c = ns.Guide.current
		return c ~= nil, c and ("%s: %s"):format(tostring(c.kind), tostring(c.title))
	end)
	-- one line from the profiler, only while /rob perf is on (it has nothing to say otherwise)
	if ns.Perf and ns.Perf.on then check("profiler", true, ns.Perf.Summary()) end
	local nerr = 0
	for _ in pairs(ns.char.errors) do nerr = nerr + 1 end
	check("captured errors", nerr == 0, nerr .. " distinct")

	local pass, fail = 0, 0
	for _, r in ipairs(results) do if r.ok then pass = pass + 1 else fail = fail + 1 end end
	ns.char.selftest = { date = date("%Y-%m-%d %H:%M:%S"), version = ns.version, pass = pass, fail = fail, results = results }
	return results, pass, fail
end

function T.Print()
	local results, pass, fail = T.Run()
	ns.Print(("Self-test: |cff00ff00%d passed|r, %s"):format(pass, fail > 0 and ("|cffff5555" .. fail .. " failed|r") or "0 failed"))
	for _, r in ipairs(results) do
		if not r.ok then ns.Print("  |cffff5555FAIL|r " .. r.name .. (r.detail and (": " .. r.detail:match("^[^\n]*")) or "")) end
	end
	ns.Print("Type |cffffff00/rob sync|r so your AI can read the full report.")
end
