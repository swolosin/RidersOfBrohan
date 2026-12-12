-- Next-upgrade data for the companion window.
-- Wands: ConquestCapped "WoW Forever Wand Progression" (Sibop, 04 Dec 2026), read 2026-12-12.
-- Community source: DPS and drop rates are UNCONFIRMED until seen in game. In Forever wands don't
-- gain damage from spell power, so a wand's DPS is the whole story. Mage, Priest and Warlock only.
-- kind: quest | craft (Enchanting, also on the AH) | world (random drop, AH) | dungeon | rare (rare mob)
-- f: "A"/"H" for one faction only. cls: one class only.
local _, ns = ...

ns.Upgrades = {
	wandClasses = { MAGE = true, PRIEST = true, WARLOCK = true },
	wands = {
		{ n = "Novice's Practice Wand", lvl = 1, dps = 4.0, kind = "craft", src = "an enchanter makes it" },
		{ n = "Dowsing Rod", lvl = 4, dps = 4.2, kind = "quest", src = "quest A Magical Affront, Zephras Isle" },
		{ n = "Lesser Magic Wand", lvl = 5, dps = 11.3, kind = "craft", src = "Enchanting, or the auction house" },
		{ n = "Wisesight Wand", lvl = 7, dps = 8.8, kind = "rare", src = "rare Nightscreech, Teldrassil" },
		{ n = "Elven Wand", lvl = 7, dps = 9.4, kind = "quest", src = "quest Bashal'Aran, Darkshore", f = "A" },
		{ n = "Shadow Wand", lvl = 9, dps = 10.4, kind = "world", src = "random drop, or the auction house" },
		{ n = "Windbough Wand", lvl = 10, dps = 7.2, kind = "quest", src = "quest Boughs in the Wind, Zephras Isle", f = "A" },
		{ n = "Riptear's Spare Arm", lvl = 10, dps = 9.4, kind = "quest", src = "quest Rear Guard Patrol, Tirisfal Glades", f = "H" },
		{ n = "Greater Magic Wand", lvl = 13, dps = 17.5, kind = "craft", src = "Enchanting, or the auction house" },
		{ n = "Moongazer's Wand", lvl = 14, dps = 14.4, kind = "rare", src = "rare Lady Moongazer, Darkshore" },
		{ n = "Spark of the People's Militia", lvl = 9, dps = 12.8, kind = "quest", src = "quest The People's Militia (level 17), Westfall", f = "A" },
		{ n = "Deepblaze", lvl = 9, dps = 18.5, kind = "quest", src = "quest Old Ironforge Incursion (level 16), The Hall of Thanes", f = "A" },
		{ n = "Skycaller", lvl = 16, dps = 21.6, kind = "world", src = "random drop, or the auction house" },
		{ n = "Cookie's Stirring Rod", lvl = 17, dps = 22.3, kind = "dungeon", src = "Cookie, The Deadmines" },
		{ n = "Firebelcher", lvl = 18, dps = 23.2, kind = "dungeon", src = "Deviate Faerie Dragon, Wailing Caverns" },
		{ n = "Sizzle Stick", lvl = 15, dps = 17.7, kind = "quest", src = "quest Deviate Eradication (level 21), Wailing Caverns" },
		{ n = "Branding Rod", lvl = 10, dps = 21.6, kind = "quest", src = "quest Isha Awak (level 27), The Barrens", f = "H" },
		{ n = "Spellcrafter Wand", lvl = 17, dps = 20.3, kind = "quest", src = "quest Retrieval for Mauren (level 26), Stormwind", f = "A" },
		{ n = "Thunderwood", lvl = 22, dps = 27.1, kind = "world", src = "random drop, or the auction house" },
		{ n = "Gravestone Scepter", lvl = 18, dps = 29.0, kind = "quest", src = "quest Blackfathom Villainy (level 27), Blackfathom Deeps" },
		{ n = "Lesser Mystic Wand", lvl = 26, dps = 25.4, kind = "craft", src = "Enchanting, or the auction house" },
		{ n = "Gyromatic Icemaker", lvl = 26, dps = 30.4, kind = "dungeon", src = "rare trash drop, Gnomeregan" },
		{ n = "Wand of Mana Concentration", lvl = 27, dps = 31.2, kind = "dungeon", src = "Arcanic Enigma, City of Dalaran" },
		{ n = "Starfaller", lvl = 29, dps = 32.9, kind = "world", src = "random drop, or the auction house" },
		{ n = "Mage's Wand", lvl = 30, dps = 37.2, kind = "quest", src = "class quest Mage's Wand, Dustwallow Marsh (pick a school)", cls = "MAGE" },
		{ n = "Greater Mystic Wand", lvl = 30, dps = 29.0, kind = "craft", src = "Enchanting 175, or the auction house" },
		{ n = "Necrotic Wand", lvl = 30, dps = 33.2, kind = "dungeon", src = "Azshir the Sleepless, Scarlet Monastery Graveyard" },
		{ n = "Unstable Power Core", lvl = 24, dps = 29.7, kind = "quest", src = "quest Source of Power (level 33), City of Dalaran", f = "H" },
		{ n = "Captain Rackmore's Tiller", lvl = 30, dps = 29.7, kind = "quest", src = "quest Claim Rackmore's Treasure! (level 36), Desolace" },
		{ n = "Freezing Shard", lvl = 34, dps = 35.8, kind = "dungeon", src = "rare trash drop, Razorfen Downs" },
		{ n = "Touch of the Depths", lvl = 35, dps = 37.1, kind = "dungeon", src = "rare trash drop, The Drowned City" },
		{ n = "Twisted Nether Wand", lvl = 37, dps = 34.0, kind = "craft", src = "Enchanting, or the auction house" },
		{ n = "Plaguerot Sprig", lvl = 37, dps = 39.4, kind = "dungeon", src = "Plaguemaw the Rotting, Razorfen Downs" },
		{ n = "White Obsidian Wand", lvl = 39, dps = 41.5, kind = "dungeon", src = "Obsidian Sentinel, Uldaman" },
		{ n = "Dudd's Second-Favorite Wand", lvl = 32, dps = 35.7, kind = "quest", src = "quest Partial Mystical Notes (level 40), Booty Bay" },
		{ n = "Neophyte's Wand", lvl = 36, dps = 32.8, kind = "quest", src = "quest Saving Sunnyglade (level 40), Riverglades", f = "A" },
		{ n = "Master Hunter's Wand", lvl = 28, dps = 34.7, kind = "quest", src = "quest Big Game Hunter (level 43), Stranglethorn Vale" },
		{ n = "Peacekeeper Wand", lvl = 43, dps = 45.5, kind = "dungeon", src = "Ruuzlu, Zul'Farrak" },
		{ n = "Dreambough Wand", lvl = 43, dps = 39.2, kind = "craft", src = "Enchanting, or the auction house" },
		{ n = "Wand of Allistarj", lvl = 45, dps = 48.4, kind = "world", src = "random drop, or the auction house" },
		{ n = "Noxious Shooter", lvl = 46, dps = 50.0, kind = "dungeon", src = "Noxxion, Maraudon" },
		{ n = "Tidesong Wand", lvl = 47, dps = 51.0, kind = "dungeon", src = "Tidemistress Ca'zass, Alcaz Prison" },
		{ n = "Pyric Caduceus", lvl = 48, dps = 52.5, kind = "dungeon", src = "Pyromancer Loregrain, Blackrock Depths" },
		{ n = "Lesser Eternal Wand", lvl = 49, dps = 45.8, kind = "craft", src = "Enchanting 245, or the auction house" },
		{ n = "Woestave", lvl = 50, dps = 51.3, kind = "quest", src = "quest Blood of Morphaz (level 52), Felwood, then the Sunken Temple" },
		{ n = "Rod of Corrosion", lvl = 51, dps = 55.0, kind = "dungeon", src = "Shade of Eranikus, Sunken Temple" },
		{ n = "Wand of Eternal Light", lvl = 52, dps = 55.7, kind = "dungeon", src = "Secret Safe, Blackrock Depths" },
		{ n = "Lethtendris's Wand", lvl = 53, dps = 56.8, kind = "dungeon", src = "Lethtendris, Dire Maul East" },
		{ n = "Felflick's Fire Flicker", lvl = 54, dps = 51.3, kind = "quest", src = "quest A Revenge Now Bitter (level 58), Mount Hyjal" },
		{ n = "Skul's Ghastly Touch", lvl = 55, dps = 59.7, kind = "dungeon", src = "Skul, Stratholme" },
		{ n = "Brilliant Wand", lvl = 55, dps = 59.6, kind = "craft", src = "Enchanting (formula for Merchant's Favor), or the auction house" },
		{ n = "Greater Eternal Wand", lvl = 55, dps = 53.3, kind = "craft", src = "Enchanting 275, or the auction house" },
		{ n = "Bonecreeper Stylus", lvl = 57, dps = 62.6, kind = "dungeon", src = "Darkmaster Gandling, Scholomance" },
		{ n = "Ritssyn's Wand of Bad Mojo", lvl = 58, dps = 63.9, kind = "dungeon", src = "Baron Rivendare, Stratholme" },
		{ n = "Stormrager", lvl = 56, dps = 62.7, kind = "quest", src = "group quest in the Eastern Plaguelands (level 60)" },
		{ n = "Sparklance Wand", lvl = 58, dps = 64.1, kind = "dungeon", src = "Bolt, The Shaper's Terrace" },
	},
	-- Mage's Wand reward names, so an equipped one is recognised.
	alias = { ["Icefury Wand"] = "Mage's Wand", ["Ragefire Wand"] = "Mage's Wand", ["Nether Force Wand"] = "Mage's Wand" },
	-- Free bag space and trinkets any class can pick up (ConquestCapped tips, 09 Dec 2026; community).
	freebies = {
		{ lvl = 1, text = "Free backpack slots: attach an authenticator to your account and turn on phone notifications for 4 more slots." },
		-- Sleeping Bag chain: ConquestCapped said two 12-slot bags; Warcraft Tavern's Cozy Sleeping Bag guide
		-- (read 2026-12-12) names one. Low-medium confidence: UNCONFIRMED. The chain runs through Stonetalon,
		-- Loch Modan and Arathi (30-40 zone) per warcraft.wiki.gg, so it's a careful trip at 14.
		{ lvl = 14, text = "The Cozy Sleeping Bag chain starts at 14: a 12-slot bag on the way (maybe two) and up to 3% more XP for 2 hours after a nap. It visits Arathi, so go carefully or wait a few levels." },
		{ lvl = 55, text = "A late-50s quest chain in Tanaris gives a 16-slot bag." },
		{ lvl = 56, text = "Mount Hyjal's Top of the Post chain gives an 18-slot bag and a run-speed trinket." },
	},
	-- Gold goals while leveling (ConquestCapped tips, 09 Dec 2026; riding costs: Warcraft Tavern riding
	-- guide, read 2026-12-12 - Apprentice 100 g with the first mount free from "Learning to Ride",
	-- Journeyman 1000 g plus a 200 g swift mount, 10% off both at Honored). UNCONFIRMED in game.
	gold = {
		{ lvl = 30, by = 40, need = 1500000, text = "Save about 150 gold by 40: riding is 100 (90 at Honored with your capital; the first mount is free from the Learning to Ride quest) and dual spec 50." },
		{ lvl = 50, by = 60, need = 12000000, text = "Save about 1200 gold for 60: Journeyman riding is 1000 and a swift mount 200 (10% off both at Honored with your capital)." },
	},
	-- The same riding costs as structured goals for /rob train (Modules/Trainer.lua), in copper.
	-- skill = your Riding skill once it's learned (Classic 75 / 150; UNCONFIRMED for Forever).
	-- noFor: classes whose level 40 mount quest teaches Apprentice riding (Data/ClassMilestones.lua).
	riding = {
		{ lvl = 40, skill = 75, cost = 1000000, honored = 900000, name = "Apprentice riding",
			note = "the first mount is free from the Learning to Ride quest", noFor = { PALADIN = true, WARLOCK = true } },
		{ lvl = 60, skill = 150, cost = 12000000, honored = 10800000, name = "Journeyman riding and a swift mount",
			note = "1000 g training plus a 200 g swift mount" },
	},
}
