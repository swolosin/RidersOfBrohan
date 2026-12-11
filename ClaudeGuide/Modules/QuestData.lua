-- Bridge to the baked quest database (ClaudeGuideDB, load-on-demand). When it isn't installed
-- everything here stays idle and the guide works as before.
--   ns.QuestData.Ready()          -> true when the data is loaded
--   ns.QuestData.Who()            -> { class, race, faction, level }
--   ns.QuestData.Completed()      -> set of completed quest IDs (cached; refreshed on turn-in)
--   ns.QuestData.Available()      -> list of quest IDs you can pick up now
--   ns.QuestData.InLog()          -> { [questID] = { complete = bool } }
local _, ns = ...
local QD = {}
ns.QuestData = QD

local cache = {}

function QD.Load()
	if CGDB then QD.db = CGDB return true end
	local load = (C_AddOns and C_AddOns.LoadAddOn) or LoadAddOn
	if load then pcall(load, "ClaudeGuideDB") end
	QD.db = CGDB
	return QD.db ~= nil
end

function QD.Ready() return QD.db ~= nil and QD.db.DB ~= nil end

function QD.Who()
	local raceName = UnitRace("player")
	local _, class = UnitClass("player")
	local fac = UnitFactionGroup("player")
	return { class = class, race = raceName, faction = fac == "Horde" and "H" or "A", level = UnitLevel("player") }
end

function QD.Completed()
	if cache.completed then return cache.completed end
	local set = {}
	local Q = C_QuestLog
	if Q and Q.GetAllCompletedQuestIDs then
		local ok, ids = pcall(Q.GetAllCompletedQuestIDs)
		if ok and type(ids) == "table" then for _, id in ipairs(ids) do set[id] = true end end
	end
	cache.completed = set
	return set
end

function QD.InLog()
	if cache.inLog then return cache.inLog end
	local out = {}
	for _, q in ipairs(ns.State and ns.State.Quests() or {}) do
		if q.id then out[q.id] = { complete = q.complete or q.done or false, title = q.title } end
	end
	cache.inLog = out
	return out
end

function QD.Available()
	if not QD.Ready() then return {} end
	if cache.available then return cache.available end
	cache.available = QD.db.DB.Available(QD.Who(), QD.Completed(), QD.InLog(), { above = 3 })
	return cache.available
end

function QD.Quest(id) return QD.Ready() and QD.db.DB.Quest(id) or nil end
function QD.NPC(id) return QD.Ready() and QD.db.DB.NPC(id) or nil end
function QD.Item(id) return QD.Ready() and QD.db.DB.Item(id) or nil end

function QD.Invalidate(what)
	if what then cache[what] = nil else cache = {} end
	cache.available = nil
	ns:Fire("CG_QUESTDATA_CHANGED")
end

ns:On("CG_READY", function() QD.Load() end)
ns:On("QUEST_TURNED_IN", function(_, id) if cache.completed and id then cache.completed[id] = true end QD.Invalidate("inLog") end)
ns:On("QUEST_ACCEPTED", function() QD.Invalidate("inLog") end)
ns:On("QUEST_REMOVED", function() QD.Invalidate("inLog") end)
ns:On("QUEST_LOG_UPDATE", function() cache.inLog = nil end)
ns:On("PLAYER_LEVEL_UP", function() QD.Invalidate() end)

-- Class quests: tell the player once when one becomes available (level-ups, login).
function QD.ClassQuests()
	local out = {}
	for _, id in ipairs(QD.Available()) do
		local q = QD.Quest(id)
		if q and q.c then out[#out + 1] = id end
	end
	return out
end

function QD.AnnounceClassQuests()
	if not QD.Ready() then return end
	ns.char.classQuestsSeen = ns.char.classQuestsSeen or {}
	local seen = ns.char.classQuestsSeen
	for _, id in ipairs(QD.ClassQuests()) do
		if not seen[id] then
			seen[id] = true
			local q = QD.Quest(id)
			local giver = q.s and QD.NPC(q.s)
			local where = q.sl and ns.Map and ns.Map.Name and ns.Map.Name(q.sl[1])
			ns.Print(("|cffffd100Class quest available:|r %s (level %s)%s%s"):format(q.n, tostring(q.l or "?"),
				giver and giver.n and (" from " .. giver.n) or "", where and (" in " .. where) or ""))
		end
	end
end

ns:On("CG_READY", function() C_Timer.After(8, function() ns.Safe("class quests", QD.AnnounceClassQuests) end) end)
ns:On("PLAYER_LEVEL_UP", function() C_Timer.After(3, function() ns.Safe("class quests", QD.AnnounceClassQuests) end) end)
