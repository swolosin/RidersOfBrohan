-- Bridge to the baked quest database (RidersOfBrohan_Data, load-on-demand). When it isn't installed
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
	if ROBDB then QD.db = ROBDB return true end
	pcall(C_AddOns.LoadAddOn, "RidersOfBrohan_Data")
	QD.db = ROBDB
	return QD.db ~= nil
end

function QD.Ready() return QD.db ~= nil and QD.db.DB ~= nil end

function QD.Who()
	local raceName = ns.State.RaceName() -- English, like the quest data's race lists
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

-- true when the quest starts from a looted item, so nobody hands it out
function QD.FromItem(q) return QD.Ready() and QD.db.DB.StartItem and QD.db.DB.StartItem(q) ~= nil or false end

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

-- /rob find <what>: nearest friendly service NPC (trainer, vendor, flight master...) -> arrow.
function QD.Find(query)
	if not QD.Ready() or not QD.db.DB.FindService then
		ns.Print("Needs the RidersOfBrohan data addon (RidersOfBrohan_Data).")
		return
	end
	local mapID, x, y = ns.Map.PlayerPos()
	local hits = QD.db.DB.FindService(query, QD.Who().faction, mapID, x and x * 100, y and y * 100)
	if #hits == 0 then ns.Print("Nothing found for '" .. query .. "'. Try e.g. herbalism trainer, flight master, innkeeper, mage trainer.") return end
	for i = 1, math.min(3, #hits) do
		local n = hits[i].npc
		ns.Print(("%d. %s%s - %s %.0f, %.0f"):format(i, n.n, n.t and (" <" .. n.t .. ">") or "", ns.Map.Name(n.c[1]) or "?", n.c[2], n.c[3]))
	end
	local best = hits[1].npc
	ns.Guide:SetManual({ mapID = best.c[1], x = best.c[2] / 100, y = best.c[3] / 100, title = best.n })
	return hits
end

-- /rob recipes <profession>: what to craft next to level it, with reagents and where to learn it.
-- Recipes you know come first (C_SpellBook.IsSpellKnown on the recipe's spell), and each line says how
-- many of each reagent you carry and how many you can make now.

-- "2x Peacebloom (have 5), 1x Empty Vial (have 0) - can make 0" (pure: names and counts are functions)
function QD.RecipeLine(r, nameOf, countOf)
	local mats, can = {}, math.huge
	for _, re in ipairs(r.rec.re or {}) do
		local have = countOf(re[1]) or 0
		can = math.min(can, math.floor(have / math.max(re[2], 1)))
		mats[#mats + 1] = ("%dx %s (have %d)"):format(re[2], nameOf(re[1]) or ("item " .. re[1]), have)
	end
	if #mats == 0 then return "no reagents listed" end
	return ("%s - can make %d"):format(table.concat(mats, ", "), can)
end

function QD.ItemCount(id)
	if not (C_Item and C_Item.GetItemCount) then return 0 end
	local ok, n = pcall(C_Item.GetItemCount, id)
	return ok and n or 0
end

-- set of recipe spell IDs you know in this profession (nil if the client can't tell us)
function QD.KnownRecipes(prof)
	local SB = C_SpellBook
	if not (SB and SB.IsSpellKnown and QD.Ready()) then return nil end
	local out = {}
	for id in pairs(QD.db.recipes and QD.db.recipes[prof] or {}) do
		local ok, known = pcall(SB.IsSpellKnown, id)
		if ok and known then out[id] = true end
	end
	return out
end
local PROFS = { "Alchemy", "Blacksmithing", "Cooking", "Enchanting", "Engineering", "Leatherworking", "Tailoring", "First Aid", "Mining", "Poisons" }

function QD.ProfessionName(text)
	text = strtrim(tostring(text or "")):lower()
	if text == "" then return nil end -- ("alchemy"):find("") is 1: every profession would match
	for _, p in ipairs(PROFS) do
		if p:lower() == text or p:lower():find(text, 1, true) == 1 then return p end
	end
end

function QD.Recipes(text)
	if not QD.Ready() or not QD.db.DB.LevelingRecipes then ns.Print("Needs the RidersOfBrohan data addon (RidersOfBrohan_Data).") return end
	local prof = QD.ProfessionName(text)
	if not prof then
		-- no argument: every crafting profession you have
		local any
		for _, p in ipairs(PROFS) do
			if ns.State.Skill(p) and p ~= "Mining" then any = true QD.Recipes(p) end
		end
		if not any then ns.Print("Usage: /rob recipes alchemy (or any crafting profession)") end
		return
	end
	local skill, maxSkill = ns.State.Skill(prof)
	local DB = QD.db.DB
	local list = DB.LevelingRecipes(prof, skill or 1, QD.KnownRecipes(prof), 4)
	ns.Print(("%s %s: craft these to level up"):format(prof, skill and (skill .. "/" .. (maxSkill or "?")) or "(not learned)"))
	if #list == 0 then ns.Print("  Nothing orange or yellow at this skill - check the trainer for new ranks.") return end
	for _, r in ipairs(list) do
		local line = QD.RecipeLine(r, DB.ItemName, QD.ItemCount)
		local col = r.color == "orange" and "|cffff8040" or "|cffffff00"
		ns.Print(("  %s%s|r - %s (%s)"):format(col, r.rec.n, line, r.known and "you know it" or ("learn it: " .. DB.RecipeSource(r.rec))))
	end
	if skill and maxSkill and skill >= maxSkill - 5 and maxSkill < 300 then
		ns.Print("  You're near your cap - train the next rank (/rob find " .. prof:lower() .. " trainer).")
	end
end
