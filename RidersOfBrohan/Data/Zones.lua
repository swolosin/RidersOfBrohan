-- RidersOfBrohan: zone data
-- min  = Warcraft Tavern "minimum recommended level" for WoW: Forever
-- max  = upper end of the ConquestCapped Forever route band for that zone
-- hubs = main questing town per faction, x/y in map percent.
--        Hub coordinates are the CLASSIC positions; Forever zones may have been
--        revised. Coordinates are only a fallback: when Questie is loaded the guide
--        points at real quest givers instead. Report a wrong hub to your AI (or open an issue).
-- Zones new in Forever (Zephras Isle, Riverglades, Shen'dralas, Mount Hyjal) have
-- no verified hub yet - the guide uses Questie quest givers there.
local _, ns = ...

local A, H, N = "Alliance", "Horde", "Neutral"

ns.Zones = {
	-- Starting zones (1-12)
	["Elwynn Forest"]       = { min = 1,  max = 12, hubs = { [A] = { "Goldshire", 42.1, 65.9 } } },
	["Dun Morogh"]          = { min = 1,  max = 12, hubs = { [A] = { "Kharanos", 46.8, 52.4 } } },
	["Teldrassil"]          = { min = 1,  max = 12, hubs = { [A] = { "Dolanaar", 55.6, 59.8 } } },
	["Durotar"]             = { min = 1,  max = 12, hubs = { [H] = { "Razor Hill", 52.0, 43.0 } } },
	["Mulgore"]             = { min = 1,  max = 12, hubs = { [H] = { "Bloodhoof Village", 46.5, 60.0 } } },
	["Tirisfal Glades"]     = { min = 1,  max = 12, hubs = { [H] = { "Brill", 61.0, 52.0 } } },
	["Zephras Isle"]        = { min = 1,  max = 12, new = true },

	-- 10-20
	["Westfall"]            = { min = 10, max = 21, hubs = { [A] = { "Sentinel Hill", 56.0, 47.0 } } },
	["Loch Modan"]          = { min = 10, max = 18, hubs = { [A] = { "Thelsamar", 35.0, 48.0 } } },
	["Darkshore"]           = { min = 10, max = 18, hubs = { [A] = { "Auberdine", 37.0, 44.0 } } },
	["The Barrens"]         = { min = 10, max = 25, hubs = { [H] = { "The Crossroads", 52.0, 30.0 } } },
	["Silverpine Forest"]   = { min = 10, max = 20, hubs = { [H] = { "The Sepulcher", 43.0, 41.0 } } },
	["Redridge Mountains"]  = { min = 15, max = 21, hubs = { [A] = { "Lakeshire", 27.0, 45.0 } } },
	["Stonetalon Mountains"]= { min = 15, max = 25, hubs = { [A] = { "Stonetalon Peak", 37.0, 8.0 }, [H] = { "Sun Rock Retreat", 47.0, 61.0 } } },
	["Ashenvale"]           = { min = 18, max = 28, hubs = { [A] = { "Astranaar", 36.0, 50.0 }, [H] = { "Splintertree Post", 73.0, 61.0 } } },

	-- 20-30
	["Wetlands"]            = { min = 20, max = 30, hubs = { [A] = { "Menethil Harbor", 10.0, 60.0 } } },
	["Hillsbrad Foothills"] = { min = 20, max = 30, hubs = { [A] = { "Southshore", 51.0, 58.0 }, [H] = { "Tarren Mill", 62.0, 20.0 } } },
	["Duskwood"]            = { min = 20, max = 30, hubs = { [A] = { "Darkshire", 75.0, 46.0 } } },
	["Thousand Needles"]    = { min = 25, max = 35, hubs = { [H] = { "Freewind Post", 46.0, 51.0 }, [N] = { "Mirage Raceway", 78.0, 77.0 } } },

	-- 30-40
	["Alterac Mountains"]   = { min = 30, max = 40 },
	["Arathi Highlands"]    = { min = 30, max = 40, hubs = { [A] = { "Refuge Pointe", 45.0, 46.0 }, [H] = { "Hammerfall", 73.0, 33.0 } } },
	["Desolace"]            = { min = 30, max = 40, hubs = { [A] = { "Nijel's Point", 66.0, 7.0 }, [H] = { "Shadowprey Village", 25.0, 71.0 } } },
	["Stranglethorn Vale"]  = { min = 30, max = 45, hubs = { [A] = { "Rebel Camp", 38.0, 3.0 }, [H] = { "Grom'gol Base Camp", 32.0, 28.0 }, [N] = { "Booty Bay", 27.0, 77.0 } } },
	["Badlands"]            = { min = 35, max = 45, hubs = { [H] = { "Kargath", 3.0, 47.0 } } },
	["Dustwallow Marsh"]    = { min = 35, max = 45, hubs = { [A] = { "Theramore Isle", 66.0, 49.0 }, [H] = { "Brackenwall Village", 36.0, 31.0 } } },
	["Feralas"]             = { min = 35, max = 50, hubs = { [A] = { "Feathermoon Stronghold", 31.0, 43.0 }, [H] = { "Camp Mojache", 75.0, 44.0 } } },
	["Riverglades"]         = { min = 36, max = 44, new = true },
	["Swamp of Sorrows"]    = { min = 35, max = 45, hubs = { [H] = { "Stonard", 46.0, 55.0 } } },

	-- 40-50
	["Shen'dralas"]         = { min = 35, max = 45, new = true },
	["Tanaris"]             = { min = 40, max = 50, hubs = { [N] = { "Gadgetzan", 51.0, 28.0 } } },
	["The Hinterlands"]     = { min = 40, max = 50, hubs = { [A] = { "Aerie Peak", 14.0, 46.0 }, [H] = { "Revantusk Village", 78.0, 81.0 } } },
	["Searing Gorge"]       = { min = 43, max = 50, hubs = { [N] = { "Thorium Point", 38.0, 27.0 } } },

	-- 45-55
	["Azshara"]             = { min = 45, max = 55, hubs = { [A] = { "Talrendis Point", 11.0, 78.0 }, [H] = { "Valormok", 22.0, 51.0 } } },
	["Felwood"]             = { min = 45, max = 55, hubs = { [A] = { "Talonbranch Glade", 62.0, 24.0 }, [H] = { "Bloodvenom Post", 34.0, 53.0 } } },
	["Blasted Lands"]       = { min = 45, max = 55, hubs = { [N] = { "Nethergarde Keep", 66.0, 19.0 } } },
	["Un'Goro Crater"]      = { min = 48, max = 55, hubs = { [N] = { "Marshal's Refuge", 43.0, 9.0 } } },

	-- 50-60
	["Burning Steppes"]     = { min = 50, max = 60, hubs = { [A] = { "Morgan's Vigil", 84.0, 68.0 }, [H] = { "Flame Crest", 65.0, 24.0 } } },
	["Western Plaguelands"] = { min = 50, max = 60, hubs = { [A] = { "Chillwind Camp", 42.0, 84.0 } } },
	["Eastern Plaguelands"] = { min = 53, max = 60, hubs = { [N] = { "Light's Hope Chapel", 81.0, 58.0 } } },
	["Winterspring"]        = { min = 53, max = 60, hubs = { [N] = { "Everlook", 61.0, 38.0 } } },
	["Silithus"]            = { min = 55, max = 60, hubs = { [N] = { "Cenarion Hold", 51.0, 38.0 } } },
	["Deadwind Pass"]       = { min = 55, max = 60 },
	["Mount Hyjal"]         = { min = 55, max = 60, new = true },
}

-- Race -> starting zone
ns.StartZones = {
	Human = "Elwynn Forest", Dwarf = "Dun Morogh", Gnome = "Dun Morogh", NightElf = "Teldrassil",
	Orc = "Durotar", Troll = "Durotar", Tauren = "Mulgore", Scourge = "Tirisfal Glades", Undead = "Tirisfal Glades",
}

-- Returns name, x, y of the hub for a faction (faction-specific first, then neutral)
function ns.GetHub(zoneName, faction)
	local z = ns.Zones[zoneName]
	if not (z and z.hubs) then return nil end
	local h = z.hubs[faction] or z.hubs.Neutral
	if h then return h[1], h[2] / 100, h[3] / 100 end
end
