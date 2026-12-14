-- RidersOfBrohan: leveling route for WoW: Forever
-- Source: ConquestCapped "WoW Forever Leveling" route bands, cross-checked with
-- the Warcraft Tavern Forever zone table (see docs/DATA_SOURCES.md). Dungeon ranges in the notes
-- follow Data/Dungeons.lua (Warcraft Tavern dungeon guide, read 2026-12-12).
-- Each step: level band, zones in preferred order, and a coaching note.
-- "@start" means the race's own starting zone.
local _, ns = ...

local shared3060 = {
	{ min = 30, max = 35, zones = { "Arathi Highlands", "Stranglethorn Vale", "Desolace", "Alterac Mountains", "Thousand Needles" },
	  note = "30-35: Arathi + northern Stranglethorn. Watch for City of Dalaran (Alterac Mountains, best 30-33) and Gnomeregan / Razorfen Kraul groups." },
	{ min = 35, max = 40, zones = { "Stranglethorn Vale", "Riverglades", "Dustwallow Marsh", "Desolace" },
	  note = "35-40: Riverglades (new, 35-44) is strong. Save Shen'dralas (via Desolace) for 40: its quests are mostly level 42-43. The Drowned City (Stranglethorn) is best at 37-40." },
	{ min = 40, max = 45, zones = { "Riverglades", "Shen'dralas", "Badlands", "Swamp of Sorrows", "Dustwallow Marsh", "Tanaris", "Feralas" },
	  note = "40-45: finish Riverglades / Shen'dralas, then Tanaris or Feralas. Krol'dok Stronghold (in Riverglades, best 41-44) is reached by the road off Redridge or a ship from Steamwheedle Port." },
	{ min = 45, max = 50, zones = { "Tanaris", "Feralas", "The Hinterlands", "Searing Gorge" },
	  note = "45-50: Tanaris / Feralas / Hinterlands. Zul'Farrak 45-48 once. Solo quests thin out from 49 to 52: run Maraudon (47-50, Desolace) with all its quests. Quests from 48 start paying gold too." },
	{ min = 50, max = 55, zones = { "Un'Goro Crater", "Felwood", "Azshara", "Blasted Lands", "Burning Steppes" },
	  note = "50-55: Un'Goro + Felwood; until 53 solo quests are thin, so fit a dungeon in. Alcaz Prison (Dustwallow, best 50-53) and Sunken Temple (51-54, with a class quest at 50) fit here." },
	{ min = 55, max = 60, zones = { "Western Plaguelands", "Eastern Plaguelands", "Winterspring", "Mount Hyjal", "Silithus", "Burning Steppes" },
	  note = "55-60: Plaguelands, Winterspring, and Mount Hyjal (new; its quests are level 56-60). BRD and Dire Maul East pay well; Blackmaw Hold (Azshara) / LBRS at 57+, Stratholme / Scholomance at 58+." },
}

ns.Routes = {
	Alliance = {
		{ min = 1,  max = 12, zones = { "@start", "Elwynn Forest", "Dun Morogh", "Teldrassil", "Zephras Isle" },
		  note = "1-12: finish your starting zone. Grab the free 6-slot bag quest there." },
		{ min = 12, max = 18, zones = { "Westfall", "Loch Modan", "Darkshore" },
		  note = "12-18: Westfall (humans), Loch Modan (dwarves/gnomes) or Darkshore (night elves). Hall of Thanes (14-17, under Ironforge) is a great dungeon stop." },
		{ min = 18, max = 21, zones = { "Redridge Mountains", "Westfall" },
		  note = "18-21: Redridge, then finish Westfall and run the Deadmines (18-22)." },
		{ min = 21, max = 25, zones = { "Wetlands" },
		  note = "21-25: Wetlands from Menethil Harbor. Pick up the Excavation Site quests. Blackfathom Deeps 23-26." },
		{ min = 24, max = 28, zones = { "Duskwood", "Ashenvale" },
		  note = "24-27: Duskwood or Ashenvale. Collect Stockade quests in Stormwind." },
		{ min = 27, max = 30, zones = { "Wetlands", "Hillsbrad Foothills", "Duskwood" },
		  note = "27-30: back to Wetlands, then Hillsbrad (boat Menethil -> Southshore). Excavation Site: Wetlands dungeon 27-30." },
	},
	Horde = {
		{ min = 1,  max = 12, zones = { "@start", "Durotar", "Mulgore", "Tirisfal Glades", "Zephras Isle" },
		  note = "1-12: finish your starting zone. Grab the free 6-slot bag quest there." },
		{ min = 12, max = 16, zones = { "The Barrens", "Silverpine Forest" },
		  note = "12-16: The Barrens around the Crossroads, or Silverpine if you're Undead. Ragefire Chasm 13-15 once." },
		{ min = 16, max = 21, zones = { "The Barrens", "Silverpine Forest" },
		  note = "16-21: Northern Barrens. Detour to the Ruins of Lordaeron dungeon (17-19) above the Undercity." },
		{ min = 21, max = 25, zones = { "The Barrens", "Stonetalon Mountains" },
		  note = "21-25: finish the Barrens, then about 3 levels in Stonetalon. Wailing Caverns (best 18-22)." },
		{ min = 25, max = 28, zones = { "Ashenvale", "Hillsbrad Foothills" },
		  note = "25-28: Ashenvale from Splintertree Post. Blackfathom Deeps fits here." },
		{ min = 28, max = 30, zones = { "Thousand Needles", "Hillsbrad Foothills" },
		  note = "28-30: Thousand Needles from Freewind Post. Razorfen Kraul optional." },
	},
}

for _, faction in pairs({ "Alliance", "Horde" }) do
	for _, step in ipairs(shared3060) do table.insert(ns.Routes[faction], step) end
end

-- Route step for a level (highest step whose band contains the level)
function ns.GetRouteStep(faction, level)
	local route = ns.Routes[faction] or ns.Routes.Alliance
	local best
	for _, step in ipairs(route) do
		if level >= step.min and level <= step.max then best = step end
	end
	return best or route[#route]
end
