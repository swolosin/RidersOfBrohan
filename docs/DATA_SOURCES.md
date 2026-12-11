# Data sources & confidence

Read on 2026-12-04.

| Data | Source | Confidence |
|---|---|---|
| Zone level bands, route order 1-60, dungeon levels | conquestcapped.com/guides/wow-forever/wow-forever-leveling/ | Medium — the page's step-by-step route is an interactive tool; zone-level bands only. 31-60 based on the guide, not personally verified. |
| Recommended minimum zone levels | warcrafttavern.com/forever/guides/leveling/ | Good |
| Dungeon list / names | warcrafttavern.com Forever dungeon nav | Good (names), levels from ConquestCapped |
| Hub coordinates | Classic-era positions (Goldshire, Sentinel Hill, ...) | **Unverified for Forever** — only a fallback; Questie NPC data wins when available |
| Herb / ore skill levels and gathering zones | Classic values | Good for classic zones; Forever's new zones not mapped |
| Forever mechanics | ConquestCapped summary: classic XP curve (4,084,700 to 60); dungeon mob XP 60% of Classic (later raised 50% by hotfix?); no dungeon finder; 5 instances/hour; quests not shareable in dungeons; rested doubles kill XP | Medium |

Could not read (HTTP 403): overgear.com Forever 1-60 guide, icy-veins Forever leveling news.

## To improve next
* Verify hub coordinates in game (`/rob way` + report back) and fix `Data/Zones.lua`.
* Hubs + gathering data for Zephras Isle, Riverglades, Shen'dralas, Mount Hyjal.
* Dungeon entrance coordinates for the new Forever dungeons.
