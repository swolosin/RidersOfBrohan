-- RidersOfBrohan: gathering data (Herbalism / Mining)
-- Skill requirements are Classic values. Zone brackets are the classic-zone
-- standard routes; Forever's new zones aren't mapped yet - the addon also
-- learns real node positions every time you gather (see Modules\Gathering.lua).
local _, ns = ...

ns.Herbs = {
	{ "Peacebloom", 1 }, { "Silverleaf", 1 }, { "Earthroot", 15 }, { "Mageroyal", 50 },
	{ "Briarthorn", 70 }, { "Stranglekelp", 85 }, { "Bruiseweed", 100 }, { "Wild Steelbloom", 115 },
	{ "Grave Moss", 120 }, { "Kingsblood", 125 }, { "Liferoot", 150 }, { "Fadeleaf", 160 },
	{ "Goldthorn", 170 }, { "Khadgar's Whisker", 185 }, { "Wintersbite", 195 }, { "Firebloom", 205 },
	{ "Purple Lotus", 210 }, { "Arthas' Tears", 220 }, { "Sungrass", 230 }, { "Blindweed", 235 },
	{ "Ghost Mushroom", 245 }, { "Gromsblood", 250 }, { "Golden Sansam", 260 }, { "Dreamfoil", 270 },
	{ "Mountain Silversage", 280 }, { "Plaguebloom", 285 }, { "Icecap", 290 }, { "Black Lotus", 300 },
}

ns.Ores = {
	{ "Copper Vein", 1 }, { "Tin Vein", 65 }, { "Silver Vein", 75 }, { "Iron Deposit", 125 },
	{ "Gold Vein", 155 }, { "Mithril Deposit", 175 }, { "Truesilver Deposit", 230 },
	{ "Dark Iron Deposit", 230 }, { "Small Thorium Vein", 245 }, { "Rich Thorium Vein", 275 },
}

-- skill bracket -> zones (Alliance-friendly / Horde-friendly order mixed; the guide
-- prefers zones on your current continent)
ns.GatherZones = {
	herb = {
		{ 1,   70,  { "Elwynn Forest", "Dun Morogh", "Teldrassil", "Durotar", "Mulgore", "Tirisfal Glades" }, "Peacebloom, Silverleaf, Earthroot; Mageroyal from 50." },
		{ 70,  115, { "Westfall", "Loch Modan", "Darkshore", "The Barrens", "Silverpine Forest" }, "Briarthorn, Bruiseweed, Mageroyal; Stranglekelp along coasts." },
		{ 115, 170, { "Wetlands", "Hillsbrad Foothills", "Redridge Mountains", "Ashenvale", "Stonetalon Mountains", "Duskwood" }, "Wild Steelbloom, Kingsblood, Liferoot (along rivers), Fadeleaf." },
		{ 170, 205, { "Arathi Highlands", "Stranglethorn Vale", "Desolace", "Swamp of Sorrows" }, "Goldthorn, Khadgar's Whisker, Fadeleaf; Wintersbite in Alterac." },
		{ 205, 230, { "Stranglethorn Vale", "The Hinterlands", "Feralas", "Tanaris", "Badlands" }, "Purple Lotus, Firebloom (Tanaris/Badlands), Arthas' Tears." },
		{ 230, 270, { "Feralas", "The Hinterlands", "Un'Goro Crater", "Felwood", "Blasted Lands" }, "Sungrass, Blindweed (Swamp of Sorrows), Gromsblood (Felwood/Blasted), Golden Sansam." },
		{ 270, 300, { "Felwood", "Winterspring", "Eastern Plaguelands", "Western Plaguelands", "Un'Goro Crater", "Silithus" }, "Dreamfoil, Mountain Silversage, Plaguebloom, Icecap (Winterspring)." },
	},
	mine = {
		{ 1,   65,  { "Elwynn Forest", "Dun Morogh", "Durotar", "Mulgore", "Tirisfal Glades", "Teldrassil" }, "Copper veins along hills and caves." },
		{ 65,  125, { "Westfall", "Loch Modan", "Redridge Mountains", "The Barrens", "Silverpine Forest", "Darkshore" }, "Tin from 65; Silver is rare." },
		{ 125, 175, { "Wetlands", "Hillsbrad Foothills", "Arathi Highlands", "Thousand Needles", "Desolace", "Stonetalon Mountains" }, "Iron and Gold." },
		{ 175, 245, { "Badlands", "The Hinterlands", "Tanaris", "Searing Gorge", "Stranglethorn Vale", "Feralas" }, "Mithril; Truesilver from 230." },
		{ 245, 300, { "Un'Goro Crater", "Burning Steppes", "Winterspring", "Eastern Plaguelands", "Felwood", "Silithus" }, "Thorium, Rich Thorium from 275." },
	},
}

-- Profession skill names (enUS) and gathering spell names
ns.GatherSkill = { herb = "Herbalism", mine = "Mining" }
-- The gathering casts by spell ID (locale-proof): one per rank (Apprentice, Journeyman, Expert, Artisan).
-- Classic's IDs; UNCONFIRMED that Forever casts exactly these on a node (2366 is confirmed to exist:
-- selftest 2026-12-05). /rob selftest lists which of them the character knows.
ns.GatherSpellID = {
	[2366] = "herb", [2368] = "herb", [3570] = "herb", [11993] = "herb",
	[2575] = "mine", [2576] = "mine", [3564] = "mine", [10248] = "mine",
}
-- Fallback for a rank whose ID isn't above: the spell's English name. Only works on English clients.
-- Forever names the herb-picking spell (2366) "Herbalism" (selftest 2026-12-05)
ns.GatherSpell = { ["Herb Gathering"] = "herb", ["Herbalism"] = "herb", ["Mining"] = "mine" }

-- "herb" / "mine" / nil for a spell the player cast. name = the client's spell name (fallback only).
function ns.GatherKind(spellID, name)
	return ns.GatherSpellID[spellID] or ns.GatherSpell[name or ""]
end

function ns.GatherBracket(kind, skill)
	local list = ns.GatherZones[kind]
	if not list then return nil end
	for _, b in ipairs(list) do
		if skill >= b[1] and skill < b[2] then return b end
	end
	return list[#list]
end

-- what can I pick at this skill? returns the best (highest) few names
function ns.GatherTargets(kind, skill)
	local src = kind == "mine" and ns.Ores or ns.Herbs
	local out = {}
	for _, e in ipairs(src) do
		if e[2] <= skill and e[2] >= skill - 75 then out[#out + 1] = e[1] end
	end
	return out
end
