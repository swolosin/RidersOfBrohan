-- WoW: Forever camping facts the coach uses (Modules/Camp.lua). Sources, checked 2026-12-12:
--   Blizzard, "Gather Around the Campfire in World of Warcraft: Forever" (news 24301516): objects at
--     skill 20, buffs, 1-minute sit, shared 1-hour cooldown, 3/5/10 object campfires, exclusions.
--   warcrafttavern.com/forever/guides/camping-objects-buffs: materials, tier 2/3 objects and the
--     dungeon bosses that drop their blueprints, campfire kits (Cooking 1 / 90 / 220).
--   Community guides (conquestcapped, wow-professions, Warcraft Tavern, warcraft.wiki.gg): Lodestone
--     buff, Boosted Rest timing, Cozy Sleeping Bag. Marked "community" below: check them in game (docs/QA/IN_GAME_TEST_PLAN.md).
-- Quests (The Great Outdoors, Camping 101: <profession>) come from RidersOfBrohan_Data, not here.
-- Not found in any source: a "campfire reputation". Nothing here invents one.
local _, ns = ...

ns.Camping = {
	unlockLevel = 4,   -- The Great Outdoors: required level 4, quest level 6 (baked data)
	sitSeconds = 60,   -- sit or craft at the camp this long to get the other objects' buffs
	buffHours = 1,     -- buffs last an hour; all camp objects share a 1-hour cooldown
	campfires = {      -- Cooking; how many camp objects fit around it
		{ name = "Basic Campfire", cooking = 1, slots = 3, wood = "Simple Wood", from = "any Cooking trainer" }, -- each nearby player adds one object (Blizzard 24301516)
		{ name = "Journeyman Campfire", cooking = 90, slots = 5, wood = "Star Wood", from = "blueprint from Lord Serpentis, Wailing Caverns" },
		{ name = "Expert Campfire", cooking = 220, slots = 10, wood = "Thick Logs", from = "blueprint from Slavecrusher Grox, Krol'Dok Stronghold" },
	},
	-- Tier 1, skill 20, taught by the profession's trainer (and the Camping 101 quest).
	-- role: who wants the buff most (caster / melee / any). excl = class buff it doesn't stack with.
	objects = {
		Alchemy        = { name = "Mana Well", buff = "mana every 5 seconds", role = "caster", excl = { "PALADIN", "Blessing of Wisdom" }, mats = "Peacebloom, Empty Vial" },
		Blacksmithing  = { name = "Sharpening Wheel", buff = "Strength", role = "melee", excl = { "SHAMAN", "Strength of Earth Totem" }, mats = "Rough Stone, Copper Bar" },
		Enchanting     = { name = "Enchanted Lute", buff = "armor, all stats and resistances", role = "any", excl = { "DRUID", "Mark of the Wild" }, mats = "Simple Wood, Strange Dust" },
		Engineering    = { name = "Reagent Bot", buff = "a reagent vendor at your camp", role = "any", mats = "Handful of Copper Bolts, Copper Tube" },
		["First Aid"]  = { name = "First Aid Kit", buff = "Stamina", role = "any", excl = { "PRIEST", "Power Word: Fortitude" }, mats = "3 Linen Bandage, Refreshing Spring Water" },
		Fishing        = { name = "Fish Bowl", buff = "8% more stats", role = "any", excl = { "PALADIN", "Blessing of Kings" }, mats = "Raw Brilliant Smallfish, Empty Vial" },
		Herbalism      = { name = "Incense Candle", buff = "Intellect", role = "caster", excl = { "MAGE", "Arcane Intellect" }, mats = "Peacebloom, Silverleaf" },
		-- Camp Tent: no effect if your rested XP is already above 5% of a level (Blizzard 24301516, 21 Oct 2026);
		-- using it gives a 1-hour Boosted Rest debuff before you can get it again (Warcraft Tavern camping guide).
		Leatherworking = { name = "Camp Tent", buff = "rested XP up to 5% of a level (only if you have less saved; then 1 hour before the next)", role = "any", rest = true, mats = "5 Light Leather" },
		Mining         = { name = "Lodestone", buff = "melee attack power (community)", role = "melee", mats = "Rough Stone, Copper Bar" },
		-- Camp Chair: Blizzard names Moonkin Aura; Warcraft Tavern's camping guide adds Leader of the Pack
		-- (community, medium confidence). Both are Druid buffs, so they share the one excl entry.
		Skinning       = { name = "Camp Chair", buff = "2% crit with spells and attacks", role = "any", excl = { "DRUID", "Moonkin Aura or Leader of the Pack" }, mats = "3 Light Leather, 2 Simple Wood" },
		Tailoring      = { name = "Faction Banner", buff = "Spirit for your faction", role = "caster", excl = { "PRIEST", "Divine Spirit" }, mats = "Bolt of Linen Cloth, Coarse Thread" },
	},
	-- Tier 2 (skill 140) and tier 3 (skill 300): blueprints drop in dungeons.
	upgrades = {
		Alchemy        = { { 140, "Fermenter", "Rath'mael, Ruins of Lordaeron" }, { 300, "Alchemy Laboratory", "Ras Frostwhisper, Scholomance" } },
		Blacksmithing  = { { 140, "Anvil", "Gilnid, The Deadmines" }, { 300, "Master Forge", "Golem Lord Argelmach, Blackrock Depths" } },
		Cooking        = { { 140, "Cookie's Feast", "Cookie, The Deadmines" }, { 300, "Iron Oven", "Quartermaster Zigris, Lower Blackrock Spire" } },
		Enchanting     = { { 140, "Arcane Salvager", "Charlga Razorflank, Razorfen Kraul; Rath'mael, Ruins of Lordaeron; or Shade of the Archmage, City of Dalaran" }, { 300, "Arcane Forge", "Nanaya, Shaper's Terrace" } },
		Engineering    = { { 140, "Repair Bot", "Sneed, The Deadmines" }, { 300, "Anarchist's Workbench", "Ezra Grimm, Stratholme" } },
		["First Aid"]  = { { 140, "Toxin Study", "Commander Springvale, Shadowfang Keep" }, { 300, "Plague Doctor's Laboratory", "Doctor Theolen Krastinov, Scholomance" } },
		Fishing        = { { 140, "Fishing Rack", "Gelihast, Blackfathom Deeps" }, { 300, "Fishing Hut", "Jammal'an the Prophet, Temple of Atal'Hakkar" } },
		Herbalism      = { { 140, "Greenhouse", "Shadetooth, Excavation Site: Wetlands" }, { 300, "Seed Hybridizer", "Tendris Warpwood, Dire Maul West" } },
		Leatherworking = { { 140, "Tanning Rack", "Razorclaw the Butcher, Shadowfang Keep" }, { 300, "Sewing Machine", "Vectus, Scholomance" } },
		Mining         = { { 140, "Rock Garden", "Relic Guardian, Excavation Site: Wetlands" }, { 300, "Molten Foundry", "Ambassador Flamelash, Blackrock Depths" } },
		Skinning       = { { 140, "Field Guide", "Lady Anacondra, Wailing Caverns" }, { 300, "Trapper's Workbench", "Houndmaster Loksey, Scarlet Monastery; or The Beast, Upper Blackrock Spire" } },
		Tailoring      = { { 140, "Spinning Wheel", "Unstable Sentinel, City of Dalaran" }, { 300, "Loom", "Baroness Anastari, Stratholme" } },
	},
	-- Cozy Sleeping Bag: warcraft.wiki.gg/wiki/Cozy_Sleeping_Bag and Warcraft Tavern's Cozy Sleeping Bag guide
	-- (read 2026-12-12): 2-hour buff that survives death, 1-hour cooldown, not usable in rested areas,
	-- anyone in your party can lie on your bag. Community sources: UNCONFIRMED until seen in game.
	sleepingBag = { level = 14, chain = "... and that note you found", note = "Cozy Sleeping Bag: sleep in it a minute per stack for 1% more XP from kills and quests, up to 3%, for 2 hours (survives death, 1-hour cooldown, not in cities or inns). Party members can lie on your bag too (community)" },
	casters = { MAGE = true, PRIEST = true, WARLOCK = true, DRUID = true, SHAMAN = true, PALADIN = false, HUNTER = false, WARRIOR = false, ROGUE = false },
}
