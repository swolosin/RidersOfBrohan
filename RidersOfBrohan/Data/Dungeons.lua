-- RidersOfBrohan: dungeons in WoW: Forever (leveling range / best range)
-- min/max: Warcraft Tavern "WoW Forever Dungeons" guide (warcrafttavern.com/forever/guides/dungeons/,
--   read 2026-12-12), which follows the in-game Looking For Group tool and differs from Blizzard's
--   September numbers. best = our own pick inside that range (ConquestCapped Forever dungeon table).
-- map = the dungeon's instance ID, the same as im on its quests (RidersOfBrohan_Data).
-- "new" = added in Forever. where = how to find it (text only, no verified coords).
-- Forever rules: quests can't be shared; max 5 instance entries per hour. Groups: the Classic
-- Looking For Group tool lists groups and players, but there's no queue, no teleport and the
-- meeting stones don't summon (warcrafttavern.com/forever/news/no-group-finder-or-summoning-stones-in-wow-forever/,
-- 14 Sep 2026) - list yourself there or ask in /4 LookingForGroup, then walk in.
-- XP (re-read 2026-12-12, docs/research/2026-12-12_forever_spot_check_and_hotfixes.md): dungeon quests'
-- bonus above a normal quest was halved in the Oct 1 beta notes and not changed since; kills give 50%
-- more XP since the Nov 9 hotfix; no kill XP for the party when a member is more than 12 levels above
-- the mob (Nov 14; exact edge UNCONFIRMED). So: one run with all its quests, with a group close in level.
local _, ns = ...

ns.Dungeons = {
	{ name = "Hall of Thanes",        map = 3065, min = 13, max = 20, best = { 14, 17 }, new = true, faction = "Alliance", where = "Beneath Ironforge" },
	{ name = "Ragefire Chasm",        map = 389, min = 13, max = 18, best = { 13, 15 }, faction = "Horde", where = "Orgrimmar, Cleft of Shadow" },
	{ name = "Ruins of Lordaeron",    map = 2999, min = 15, max = 22, best = { 17, 19 }, new = true, faction = "Horde", where = "Above the Undercity, Tirisfal Glades" },
	{ name = "Wailing Caverns",       map = 43, min = 15, max = 24, best = { 18, 22 }, where = "The Barrens, SW of the Crossroads" },
	{ name = "The Deadmines",         map = 36, min = 17, max = 26, best = { 18, 22 }, where = "Westfall, Moonbrook" },
	{ name = "Shadowfang Keep",       map = 33, min = 20, max = 30, best = { 22, 25 }, where = "Silverpine Forest, south" },
	{ name = "Blackfathom Deeps",     map = 48, min = 24, max = 32, best = { 23, 26 }, where = "Ashenvale, NW coast" },
	{ name = "The Stockade",          map = 34, min = 24, max = 32, best = { 25, 28 }, faction = "Alliance", where = "Stormwind City, by Warden Thelwater (51, 69)" },
	{ name = "Excavation Site: Wetlands", map = 2998, min = 26, max = 33, best = { 27, 30 }, new = true, where = "Wetlands" },
	{ name = "City of Dalaran",       min = 28, max = 35, best = { 30, 33 }, new = true, where = "Alterac Mountains - needs the key chain first" },
	{ name = "Gnomeregan",            map = 90, min = 29, max = 38, best = { 30, 34 }, where = "Dun Morogh, west" },
	{ name = "Razorfen Kraul",        map = 47, min = 29, max = 38, best = { 29, 33 }, where = "Southern Barrens" },
	{ name = "Scarlet Monastery",     map = 189, min = 30, max = 46, best = { 32, 42 }, where = "Tirisfal Glades, NE (run wing by wing)" },
	{ name = "The Drowned City",      min = 35, max = 42, best = { 37, 40 }, new = true, where = "Stranglethorn Vale" },
	{ name = "Razorfen Downs",        map = 129, min = 37, max = 46, best = { 38, 42 }, where = "Barrens / Thousand Needles border" },
	{ name = "Krol'dok Stronghold",   min = 40, max = 47, best = { 41, 44 }, new = true, where = "Riverglades (road off Redridge, or ship from Steamwheedle Port)" },
	{ name = "Uldaman",               map = 70, min = 41, max = 51, best = { 42, 46 }, where = "Badlands, north" },
	{ name = "Zul'Farrak",            map = 209, min = 44, max = 54, best = { 45, 48 }, where = "Tanaris, NW" },
	{ name = "Maraudon",              map = 349, min = 46, max = 55, best = { 47, 50 }, where = "Desolace, SW" },
	{ name = "Alcaz Prison",          min = 48, max = 55, best = { 50, 53 }, new = true, where = "Alcaz Island, Dustwallow Marsh" },
	{ name = "Sunken Temple",         map = 109, min = 50, max = 60, best = { 51, 54 }, where = "Swamp of Sorrows" },
	{ name = "Blackrock Depths",      map = 230, min = 52, max = 60, best = { 53, 58 }, where = "Blackrock Mountain" },
	{ name = "Blackmaw Hold",         min = 55, max = 60, best = { 57, 60 }, new = true, where = "Azshara" },
	{ name = "Lower Blackrock Spire", map = 229, min = 55, max = 60, best = { 57, 60 }, where = "Blackrock Mountain" },
	{ name = "Dire Maul East",        min = 54, max = 60, best = { 55, 58 }, where = "Feralas, Dire Maul" },
	{ name = "Dire Maul West",        min = 56, max = 60, best = { 57, 60 }, where = "Feralas, Dire Maul" },
	{ name = "Dire Maul North",       min = 56, max = 60, best = { 57, 60 }, where = "Feralas, Dire Maul" },
	{ name = "Shaper's Terrace",      min = 58, max = 60, best = { 58, 60 }, new = true, where = "Un'Goro Crater" },
	{ name = "Stratholme",            min = 58, max = 60, best = { 58, 60 }, where = "Eastern Plaguelands, north (Main Gate or Service Gate)" },
	{ name = "Scholomance",           min = 58, max = 60, best = { 58, 60 }, where = "Western Plaguelands, Caer Darrow" },
	{ name = "Upper Blackrock Spire", min = 59, max = 60, best = { 59, 60 }, where = "Blackrock Mountain (needs the Seal of Ascension)" },
}

function ns.DungeonByMap(id)
	for _, d in ipairs(ns.Dungeons) do
		if id and d.map == id then return d end
	end
end

function ns.DungeonsForLevel(level, faction)
	local out = {}
	for _, d in ipairs(ns.Dungeons) do
		if (not d.faction or d.faction == faction) and level >= d.best[1] and level <= d.best[2] then
			out[#out + 1] = d
		end
	end
	return out
end
