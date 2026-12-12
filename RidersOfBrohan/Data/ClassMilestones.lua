-- Class milestones the class coach uses (Modules/ClassCoach.lua): the class quests worth stopping
-- for, and short pacing notes per class. Quest names were matched against the baked WoW: Forever
-- quest data (RidersOfBrohan_Data) on 2026-12-12; levels and rewards were checked against
-- conquestcapped's "WoW Forever Class Quests Guide" and Warcraft Tavern's "Druid Cat Form Quests Guide".
-- Rewards marked forever = true are Forever-only quests whose reward no source we could read names,
-- so the coach only says "class quest" for them. Everything here is UNCONFIRMED for Forever until
-- the in-game test plan checks it (docs/QA/IN_GAME_TEST_PLAN.md, section "Class").
--   level  = when the quest opens        quests = names of the quests that start it (any one)
--   reward = what the chain gives        why    = why it's worth the trip, in one line
local _, ns = ...

ns.ClassMilestones = {
	WARLOCK = {
		{ level = 10, quests = { "The Slaughtered Lamb", "Gan'rul's Summons", "Halgar's Summons", "Gakin's Summons" }, reward = "your Voidwalker",
			why = "a pet that tanks for you - kills get safer and you rest less" },
		{ level = 20, quests = { "Devourer of Souls", "Gakin's Summons" }, reward = "your Succubus",
			why = "more pet damage for solo questing" },
		{ level = 30, quests = { "Seeking Strahad" }, reward = "your Felhunter",
			why = "dispels and interrupts, best against casters" },
		{ level = 40, quests = { "Summon Felsteed" }, reward = "your Felsteed mount",
			why = "a free mount, and the quest teaches the riding skill too (Blizzard hotfixes Nov 9 and Dec 8 2026: if riding didn't stick, just mount up once)" },
	},
	DRUID = {
		{ level = 10, quests = { "Heeding the Call", "The Great Ursera Spirit" }, reward = "Bear Form",
			why = "lets you tank and take hits while you level" },
		{ level = 16, quests = { "A Lesson to Learn" }, reward = "Aquatic Form",
			why = "fast swimming and water breathing for underwater quests" },
		{ level = 14, quests = { "Lessons Anew" }, reward = "Cure Poison",
			why = "saves you potions and trips against poisonous mobs" },
		{ level = 20, quests = { "The Great Cat Spirit" }, reward = "Cat Form, with Claw, Prowl and Rip",
			why = "in Forever Cat Form comes from this quest chain, not the trainer - your main solo damage form" },
	},
	HUNTER = {
		{ level = 10, quests = { "Taming the Beast", "Training the Beast", "The Hunter's Path" }, reward = "Tame Beast and your first pet",
			why = "the pet does much of your damage and holds mobs off you" },
	},
	SHAMAN = {
		{ level = 4, quests = { "Call of Earth" }, reward = "your Earth totem",
			why = "you need it for Stoneskin and Earthbind" },
		{ level = 10, quests = { "Call of Fire" }, reward = "your Fire totem",
			why = "opens Searing Totem, extra damage on every pull" },
		{ level = 20, quests = { "Call of Water" }, reward = "your Water totem",
			why = "Healing Stream and Mana Spring cut your downtime" },
		{ level = 30, quests = { "Call of Air" }, reward = "your Air totem",
			why = "opens Windfury and Grace of Air totems" },
	},
	WARRIOR = {
		{ level = 10, quests = { "A Warrior's Training", "Veteran Uzzek", "Speak with Dillinger", "Muren Stormpike", "Elanaria" }, reward = "Defensive Stance",
			why = "Taunt and Sunder Armor - you need it to tank dungeons" },
		{ level = 20, quests = { "Speak with Ruga", "Yorus Barleybrew" }, reward = "a class quest chain with a gear reward",
			why = "worth doing while you're in the area" },
		{ level = 30, quests = { "The Islander" }, reward = "Berserker Stance",
			why = "Intercept, Whirlwind and Berserker Rage" },
	},
	PALADIN = {
		{ level = 12, quests = { "The Symbol of Life", "Tome of Divinity", "A Lesson in Divinity" }, reward = "Redemption",
			why = "lets you bring dead party members back" },
		{ level = 20, quests = { "The Tome of Valor" }, reward = "Verigan's Fist (a two-handed mace)",
			why = "a strong weapon for the 20s" },
		{ level = 25, quests = { "Seeking the Kor Gem" }, reward = "a class quest", forever = true,
			why = "Alliance paladins: a step of the Verigan's Fist chain (from 20). Undead paladins get a Forever version at 25 in Ashenvale - check what it gives" },
		{ level = 30, quests = { "A Strange Artifact" }, reward = "a class quest", forever = true,
			why = "a Forever paladin quest - check what it gives" },
		-- Alliance: The Tome of Nobility (Stormwind). Forsaken paladins: Report to Danitha -> A Paladin's Steed
		-- (Bandarion Keep, Tirisfal), from the baked quest data (EverlookDB build 71309, 2026-12-11).
		{ level = 40, quests = { "The Tome of Nobility", "Report to Danitha", "A Paladin's Steed" }, reward = "Summon Warhorse",
			why = "a free mount, and it teaches Apprentice riding (Blizzard hotfix Dec 8 2026: if riding didn't stick, just mount up once)" },
	},
	ROGUE = {
		{ level = 20, quests = { "Mathias and the Defias", "The Shattered Salute" }, reward = "Poisons",
			why = "you can't use poisons until you finish the chain (it ends with an elite tower around 24)" },
	},
	MAGE = {
		{ level = 20, quests = { "Research Access" }, reward = "a class quest", forever = true,
			why = "a Forever mage quest - check what it gives" },
		{ level = 26, quests = { "High Sorcerer Andromath", "Speak with Deino" }, reward = "a class quest chain with a robe reward",
			why = "worth doing while you're in the capital" },
		{ level = 30, quests = { "Journey to the Marsh" }, reward = "a choice of three wands",
			why = "the chain runs in Dustwallow Marsh; batch it with your quests there" },
	},
	PRIEST = {
		{ level = 10, quests = { "Desperate Prayer", "Divine Grace", "Confounding Flash", "Starshards", "Hex of Weakness", "Touch of Weakness" },
			reward = "your first racial priest spell", why = "a spell only priests of your race get" },
		{ level = 20, quests = { "Arcane Feedback", "Chastise", "Contingency Plan", "Elune's Grace", "Shadowguard", "Dark Sacrifice" },
			reward = "your second racial priest spell", why = "a spell only priests of your race get" },
	},
}

-- One line each, said once at the level shown. Classic advice; holds for Forever unless the
-- in-game test says otherwise.
ns.ClassPace = {
	WARRIOR = { { 1, "Warriors heal only by eating: buy food with every town visit, and use First Aid bandages between pulls." } },
	ROGUE   = { { 1, "Rogues heal only by eating: keep food and bandages. Pick fights one at a time." } },
	HUNTER  = { { 10, "Feed your pet to keep it happy - an unhappy pet does less damage. Keep your ammo topped up." } },
	MAGE    = { { 4, "Conjure your own water and food: it saves money every trip." },
	            { 20, "Teleport to your capital trains at 20 - you can skip the walk home to train." } },
	WARLOCK = { { 6, "Life Tap turns health into mana; use it, then eat. Your pet tanks so you rest less." } },
	PRIEST  = { { 1, "Wand damage saves mana: get a wand early (Enchanting or the AH) and finish mobs with it." } },
	SHAMAN  = { { 1, "Drop totems only for longer fights - each one costs mana you'd rather spend on healing." } },
	DRUID   = { { 10, "Shift to Bear Form for pulls of two or more, and heal yourself between fights." } },
	PALADIN = { { 1, "Paladins have little downtime: Seal, Judgement, heal when low, and keep your Blessing up." } },
}
