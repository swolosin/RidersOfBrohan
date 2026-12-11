-- RidersOfBrohan: map helpers - player position, world coordinates, distance/bearing,
-- zone name <-> uiMapID lookup.
--
-- World coordinate convention (WoW): world X grows to the NORTH, world Y grows
-- to the WEST. GetPlayerFacing(): 0 = north, increasing counter-clockwise.
-- So the bearing to a target, counter-clockwise from north, is atan2(dWest, dNorth).
local _, ns = ...

local Map = {}
ns.Map = Map

local atan2, sqrt, pi = math.atan2, math.sqrt, math.pi

-- Pure math (unit-tested outside the game) ----------------------------------
-- returns distance (yards) and bearing (radians CCW from north)
function Map.Vector(px, py, tx, ty)
	local dNorth, dWest = tx - px, ty - py
	return sqrt(dNorth * dNorth + dWest * dWest), atan2(dWest, dNorth)
end

-- angle the arrow should turn (CCW positive), normalised to [-pi, pi]
function Map.Relative(bearing, facing)
	local r = bearing - (facing or 0)
	while r > pi do r = r - 2 * pi end
	while r < -pi do r = r + 2 * pi end
	return r
end

local DIRS = { "N", "NW", "W", "SW", "S", "SE", "E", "NE" }
function Map.Compass(bearing)
	local i = math.floor(((bearing % (2 * pi)) + pi / 8) / (pi / 4)) % 8
	return DIRS[i + 1]
end

-- Game API wrappers --------------------------------------------------------
function Map.PlayerPos()
	local mapID = C_Map.GetBestMapForUnit("player")
	if not mapID then return nil end
	local pos = C_Map.GetPlayerMapPosition(mapID, "player")
	if not pos then return mapID end
	local x, y = pos:GetXY()
	if not x or (x == 0 and y == 0) then return mapID end
	return mapID, x, y
end

-- map position (0-1) -> continentID, worldX(north), worldY(west)
function Map.World(mapID, x, y)
	if not (mapID and x and y and C_Map.GetWorldPosFromMapPos and CreateVector2D) then return nil end
	local ok, cont, vec = pcall(C_Map.GetWorldPosFromMapPos, mapID, CreateVector2D(x, y))
	if not ok or not cont or not vec then return nil end
	local wx, wy = vec:GetXY()
	return cont, wx, wy
end

-- Distance (yards) + bearing from the player to a map point.
-- Returns nil if positions are unknown (instances) or on another continent.
function Map.FromPlayer(mapID, x, y)
	local pMap, px, py = Map.PlayerPos()
	if not px then return nil, "noposition" end
	local pc, pwx, pwy = Map.World(pMap, px, py)
	local tc, twx, twy = Map.World(mapID, x, y)
	if not (pc and tc) then return nil, "noworld" end
	if pc ~= tc then return nil, "continent" end
	local dist, bearing = Map.Vector(pwx, pwy, twx, twy)
	return dist, bearing
end

-- Zone lookup ----------------------------------------------------------------
local byName, scanned

local function Scan()
	scanned = true
	byName = {}
	local zoneType = (Enum and Enum.UIMapType and Enum.UIMapType.Zone) or 3
	for id = 1, 3000 do
		local info = C_Map.GetMapInfo(id)
		if info and info.name and info.mapType == zoneType then
			local key = info.name:lower()
			if not byName[key] then byName[key] = id end
		end
	end
end

function Map.IdByName(name)
	if not name then return nil end
	if not scanned then Scan() end
	return byName[name:lower()]
end

function Map.Name(mapID)
	local info = mapID and C_Map.GetMapInfo(mapID)
	return info and info.name
end

-- The zone-level map containing mapID (walks up through sub-zones / micro-dungeons)
function Map.ZoneOf(mapID)
	local zoneType = (Enum and Enum.UIMapType and Enum.UIMapType.Zone) or 3
	local guard = 0
	while mapID and guard < 10 do
		local info = C_Map.GetMapInfo(mapID)
		if not info then return nil end
		if info.mapType == zoneType then return mapID, info.name end
		mapID, guard = info.parentMapID, guard + 1
	end
end

function Map.FormatDistance(yards)
	if not yards then return "?" end
	if yards >= 1000 then return string.format("%.1fk yd", yards / 1000) end
	return string.format("%d yd", yards)
end
