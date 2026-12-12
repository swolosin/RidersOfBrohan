-- Profession ranks and leveling rules the profession coach uses (Modules/Professions.lua).
-- These are Classic Era numbers. WoW: Forever runs Classic content, but Blizzard hasn't published
-- its profession ranks, so every number here is UNCONFIRMED for Forever until the in-game test plan
-- checks it (docs/QA/IN_GAME_TEST_PLAN.md, section "Professions").
-- Names are the English client's; on other locales the coach finds nothing and stays quiet.
local _, ns = ...

ns.ProfessionRules = {
	maxPrimary = 2,
	primary = { Alchemy = true, Blacksmithing = true, Enchanting = true, Engineering = true, Herbalism = true,
		Leatherworking = true, Mining = true, Skinning = true, Tailoring = true },
	secondary = { Cooking = true, Fishing = true, ["First Aid"] = true },
	gathering = { Herbalism = true, Mining = true, Skinning = true },
	-- cap = the skill this rank lets you reach; level and skill = what the next trainer asks for
	ranks = {
		{ name = "Apprentice", cap = 75,  level = 1,  skill = 0 },
		{ name = "Journeyman", cap = 150, level = 10, skill = 50 },
		{ name = "Expert",     cap = 225, level = 20, skill = 125 },
		{ name = "Artisan",    cap = 300, level = 35, skill = 200 },
	},
	-- secondary skills: Expert and Artisan don't come from the trainer in Classic
	special = {
		Cooking = {
			Expert = "buy the Expert Cookbook (Shandrina in Ashenvale, Wulan in Desolace)",
			Artisan = "do Dirge Quikcleave's quest in Gadgetzan, Tanaris",
		},
		Fishing = {
			Expert = "buy Expert Fishing - The Bass and You from Old Man Heming in Booty Bay",
			Artisan = "do Nat Pagle's quest in Dustwallow Marsh",
		},
		["First Aid"] = {
			Expert = "buy Expert First Aid - Under Wraps (Deneb Walker in Arathi Highlands, Balai Lok'Wein in Dustwallow Marsh)",
			Artisan = "do the triage quest in Theramore (Alliance) or Hammerfall (Horde)",
		},
	},
	near = 15,            -- warn this many points before a cap
	gatherPerLevel = 5,   -- rule of thumb: herb and ore nodes in at-level zones want about 5 x your level
	gatherSlack = 40,     -- ... and we only speak up when you're this far behind it
}

-- Skinning: the skill a mob of this level needs (Classic formula)
function ns.ProfessionRules.SkinSkill(mobLevel)
	if mobLevel <= 10 then return math.max(1, (mobLevel - 10) * 10 + 1) end
	if mobLevel <= 20 then return (mobLevel - 10) * 10 end
	return mobLevel * 5
end
