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

-- QD.loadMs: how long loading the data addon took (it happens at login, before /rob perf can be
-- turned on; /rob perf shows it). Two clock reads, once.
function QD.Load()
	if ROBDB then QD.db = ROBDB return true end
	local clock = type(debugprofilestop) == "function" and debugprofilestop
	local t0 = clock and clock()
	pcall(C_AddOns.LoadAddOn, "RidersOfBrohan_Data")
	QD.loadMs = t0 and clock() - t0 or nil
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
-- A class quest is limited to a few classes; Vile Familiars lists every class but Warlock (who has its own).
function QD.ClassQuests()
	local out = {}
	for _, id in ipairs(QD.Available()) do
		local q = QD.Quest(id)
		if q and q.c and #q.c <= 4 then out[#out + 1] = id end
	end
	return out
end

function QD.AnnounceClassQuests()
	if not (QD.Ready() and ns.Active()) then return end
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
-- Recipes you know come first (the profession window's list, QD.KnownRecipes), and each line says how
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

-- Recipes the profession window lists as learned, per English profession, in ns.char.recipes
-- ({ [prof] = { [recipeID] = true } }). On the retail engine recipes live in C_TradeSkillUI, which only
-- answers while that profession's window is open, so we keep what we saw. The profession comes from the
-- skill line ID (State.SKILL_IDS), never its localized name.
-- UNCONFIRMED: that Forever's C_TradeSkillUI recipe IDs equal our data's recipe spell IDs (they do on
-- retail and Classic); /rob recipes and the snapshot show what we matched.
QD.TRADE_EXTRA = { [40] = "Poisons" } -- skill lines that aren't in State.SKILL_IDS (UNCONFIRMED for Forever)
local function ProfKey(info)
	if type(info) ~= "table" then return nil end
	local ids = ns.State.SKILL_IDS
	for _, id in ipairs({ info.professionID, info.parentProfessionID }) do
		local key = id and (ids[id] or QD.TRADE_EXTRA[id])
		if key then return key end
	end
	return nil
end
QD.ProfKey = ProfKey

-- Read the open profession window: returns the English profession and how many recipes it knows.
function QD.ScanTradeSkill()
	local T = C_TradeSkillUI
	if not (T and T.GetAllRecipeIDs and T.GetRecipeInfo and T.GetBaseProfessionInfo) then return nil end
	local ok, info = pcall(T.GetBaseProfessionInfo)
	local key = ok and ProfKey(info)
	if not key then return nil end
	local ok2, ids = pcall(T.GetAllRecipeIDs)
	if not (ok2 and type(ids) == "table") then return nil end
	local set, n = {}, 0
	for _, id in ipairs(ids) do
		local ok3, r = pcall(T.GetRecipeInfo, id)
		if ok3 and type(r) == "table" and r.learned then set[id] = true n = n + 1 end
	end
	if n == 0 then return nil end -- the list is still loading; TRADE_SKILL_LIST_UPDATE comes back
	ns.char.recipes = ns.char.recipes or {}
	ns.char.recipes[key] = set
	return key, n
end

local scanPending = false
local function ScanSoon()
	if scanPending or not C_Timer then return end
	scanPending = true
	C_Timer.After(0.5, function() scanPending = false ns.Safe("recipes", QD.ScanTradeSkill) end)
end
ns:On("TRADE_SKILL_SHOW", ScanSoon)
ns:On("TRADE_SKILL_LIST_UPDATE", ScanSoon)
ns:On("NEW_RECIPE_LEARNED", function(_, id)
	local T = C_TradeSkillUI
	if not (id and ns.char and T and T.GetProfessionInfoByRecipeID) then return end
	local ok, info = pcall(T.GetProfessionInfoByRecipeID, id)
	local key = ok and ProfKey(info)
	if key and ns.char.recipes and ns.char.recipes[key] then ns.char.recipes[key][id] = true end
end)

-- set of recipe IDs you know in this profession: what the profession window showed (ns.char.recipes)
-- plus C_SpellBook.IsSpellKnown on our data's recipe spells. nil if neither source can tell us.
function QD.KnownRecipes(prof)
	local seen = ns.char and ns.char.recipes and ns.char.recipes[prof]
	local SB = C_SpellBook
	local canAsk = SB and SB.IsSpellKnown and QD.Ready()
	if not (seen or canAsk) then return nil end
	local out = {}
	for id in pairs(seen or {}) do out[id] = true end
	if canAsk then
		for id in pairs(QD.db.recipes and QD.db.recipes[prof] or {}) do
			local ok, known = pcall(SB.IsSpellKnown, id)
			if ok and known then out[id] = true end
		end
	end
	return out
end

-- for the snapshot: { [prof] = sorted recipe IDs the profession window showed as learned }
function QD.RecipesProfile()
	local out = {}
	for prof, set in pairs(ns.char and ns.char.recipes or {}) do
		local ids = {}
		for id in pairs(set) do ids[#ids + 1] = id end
		table.sort(ids)
		out[prof] = ids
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
	if skill and not (ns.char.recipes and ns.char.recipes[prof]) then
		ns.Print(("  Open your %s window once so I know your recipes."):format(prof))
	end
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
