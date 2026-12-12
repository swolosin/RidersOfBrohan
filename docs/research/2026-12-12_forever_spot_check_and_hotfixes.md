# Forever: data spot-check, hotfixes and player advice (read 2026-12-12)

The data check itself is in `docs/QA/spot-check-2026-12-12.md`. This note keeps what the reading
found about how the game plays now, with sources and dates, so the coach and the AI can use it.
Community claims are marked (community); treat them as UNCONFIRMED until seen in game.

## Blizzard hotfixes, Nov 5 to Dec 11 2026 (worldofwarcraft.blizzard.com news 24315281)
- Dungeon creature kills give 50% more XP (Nov 9). Nov 13: no XP for the whole party from a mob 5+ levels
  below any member. Relaxed Nov 14: XP is cancelled only when a party member is more than 12 levels
  above the mob (Kaivax, "Player Level Dungeon XP Adjustment - November 14", via
  warcrafttavern.com/forever/news/dungeon-kill-experience-changed-again-in-wow-forever/, 15 Nov 2026).
- Most quests from level 48 grant gold (Nov 10).
- Summon Felsteed quest teaches riding (Nov 9). Paladin and Warlock Journeyman riding comes from
  "Justice and Retribution", "Judgment and Redemption" or "Dreadsteed of Xoroth" (Nov 25).
- Craftsman's Writs are one-time (were daily); Expert writs need character level 20, Artisan 35; new quests
  "You're Hired!" and "Special Deliveries" (Dec 8).
- Cooking (Dec 1): Skywall Souffle uses Small Egg and Mild Spices; Pincer Bites uses Mild Spices.
  Journeyman Campfire needs Cooking 90. Tanning Rack needs skill 125. Tailoring bag recipes changed.
- Water Pouch Bounty gives no XP; Shatterspear Trolls give no XP.
- The Attack! (434) is group-friendly (Wowhead news).

## Added 2026-12-12 (second pass): hotfixes, riding, dungeons
Each line names its source; read 2026-12-12.
- Dec 1 hotfixes (warcrafttavern.com "Stamina Now Grants More Health Per Point", quoting Blizzard):
  Stamina gives 15 health per point above 20 (was 10); bandages, food and healing potions heal 25% more;
  all outdoor enemies deal 20% more damage; enemies in level 50+ dungeons deal 10% more.
- Dec 8 hotfixes (warcrafttavern.com "Craftsman's Writs & Pet Adjustments"): Paladins and Warlocks who
  didn't learn Apprentice riding with their level 40 class mount get it by mounting that mount once.
- Dec 9 hotfixes (us.forums.blizzard.com thread 2403040, post 22): Warchief's Blessing, Might of
  Stormwind and Rallying Cry of the Dragonslayer now work in all six capitals (Orgrimmar, Undercity,
  Thunder Bluff, Stormwind, Ironforge, Darnassus). Warchief's Blessing and Might of Stormwind no longer
  apply in Durotar, The Barrens, Elwynn Forest, Westfall or Redridge Mountains.
- Riding (warcrafttavern.com/forever/guides/riding/): Apprentice at 40, 100 g training; the racial
  trainer's "Learning to Ride" quest gives the first mount free (Skyborne learn from Genn Fairweather on
  Zephras Isle, baked quest 97205). Journeyman at 60, 1000 g, swift mount 200 g; Honored with your faction
  takes 10% off training and mounts. Paladins and Warlocks get riding from their class mount quests;
  Forsaken paladins: "Report to Danitha" -> "A Paladin's Steed" (baked quests 97022, 94971).
- Dungeons (warcrafttavern.com/forever/guides/dungeons/): ranges follow the in-game Looking For Group
  tool, not Blizzard's September list. New-dungeon zones: The Drowned City in Stranglethorn Vale,
  Krol'dok Stronghold in Riverglades, City of Dalaran in Alterac Mountains, Blackmaw Hold in Azshara,
  Shaper's Terrace in Un'Goro Crater. Endgame: Dire Maul East 54-60, West and North 56-60, Stratholme
  and Scholomance 58-60, UBRS 59-60. All in `Data/Dungeons.lua`.
- Grouping (warcrafttavern.com/forever/news/no-group-finder-or-summoning-stones-in-wow-forever/, 14 Sep
  2026): Forever has the Classic Looking For Group tool (lists groups, doesn't form them, no teleport);
  meeting stones don't summon; Ritual of Summoning is the only summon.
- Sunken Temple class quests: level 52 quests, required level 50, about 12,400 XP each in the baked data
  (e.g. Blood of Morphaz, Voodoo Feathers, A Better Ingredient). A community claim, not re-read here, says every class gets
  one except Horde paladins and Alliance shamans (the new Forever combinations): UNCONFIRMED.
- Druids: the "Moonglade" class quest at 10 is done with Teleport: Moonglade (baked quests 5921, 5922,
  94913, 94914, one per druid race including both Skyborne).
- Camping (Blizzard news 24301516, 21 Oct 2026): a Basic Campfire holds three objects, each added by a
  different nearby player; the Camp Tent does nothing if your rested XP is already above 5% of a level.
  Warcraft Tavern's camping guide: the tent leaves a 1-hour Boosted Rest debuff; the Camp Chair doesn't
  stack with Moonkin Aura or Leader of the Pack; Arcane Salvager blueprint also from Rath'mael (Ruins of
  Lordaeron) and Shade of the Archmage (City of Dalaran); Trapper's Workbench also from The Beast (UBRS).
- Cozy Sleeping Bag (warcraft.wiki.gg/wiki/Cozy_Sleeping_Bag; Warcraft Tavern guide): 2-hour buff,
  survives death, 1-hour cooldown, not usable in rested areas, party members can lie on your bag. Warcraft
  Tavern names one 12-slot bag on the chain (ConquestCapped said two): UNCONFIRMED.
- Zones: Riverglades 35 (Warcraft Tavern; Icy Veins 35-45), Shen'dralas 40 (Warcraft Tavern; quests
  accept at 35 but are level 42-43 in the baked data), Mount Hyjal 60 per Warcraft Tavern and Icy Veins
  but its quests require 54-57 and are level 56-60 in the baked data, so the addon keeps 55. Skyborne
  (High Order = Alliance, Windshaper = Horde) start on Zephras Isle, 1-12 (Blizzard news 24302071, 22 Sep).

## Dungeon XP recheck and grouping (read 2026-12-12)
The playbook said "dungeon kills give 50% more XP since Nov 9" while the Oct 1 beta notes halved the
dungeon-quest bonus. Both are true; they are different numbers:
- Quests: "Dungeon quests now reward 50% less extra experience beyond normal quest values" (Blizzard,
  "WoW Forever Beta Development Notes", us.forums.blizzard.com thread 2360696, Oct 1 2026). Base quest
  XP unchanged (Icy Veins, 4 Oct 2026). No hotfix on Blizzard's Forever hotfix page (news 24315281, Nov
  6 to Dec 11) changes dungeon quest XP.
- Kills: Oct 8 beta notes, about 20% more; Nov 9 hotfix "Experience rewarded for all enemy kills in
  dungeons increased by 50%" (news 24315281; Kaivax announced it Nov 8, quoted by warcrafttavern.com
  "Experience from Dungeon Kills Increased", 8 Nov 2026). Icy Veins' Nov 9 hotfix article lists only
  the kill buff.
- Party rule: Nov 13 hotfix, zero kill XP for the whole party when the mob is trivial to any member;
  Nov 14, only when a member is more than 12 levels above the mob (Kaivax, via Warcraft Tavern and Icy
  Veins, 15 Nov 2026). Icy Veins also writes "12 or more": the exact edge is UNCONFIRMED.
- Community only, UNCONFIRMED: guided.news says the Nov 8 buff took kill XP from 40% to 60% of Classic
  Era values; MassivelyOP (10 Nov 2026) says that week also cut dungeon quest XP by 50%, which isn't in
  Blizzard's Nov 9 notes and looks like the Oct 1 beta change retold.
- Grouping: quest items drop for each player, not shared, while Blizzard won't add shared tagging
  outside a group; a beta system spreads drops more evenly in a party but doesn't raise drop rates
  (Icy Veins, "WoW Forever players are leveling solo because grouping slows quests down", 4 Oct 2026).
  Since launch Blizzard made some named items drop for the whole party (Nov 6 "some quest item drops
  in Riverglades", Nov 9, 10, 13 and 17: named items such as Deadwood Key and the Depleted Crystal
  Heart; Nov 17 the "Powering the Pylons" objective is shared), never as a general rule. That a kill
  counts for every party member's kill objective is standard WoW, not restated for Forever: UNCONFIRMED.
  Used by `Modules/Party.lua` and `coach.quest_score`.

## Leveling advice
- ConquestCapped "WoW Forever Tips and Tricks" (Sibop, 09 Dec 2026): cooked food +5% kill XP for 15
  min; Cozy Sleeping Bag +1%/stack up to 3% (kills and quests, group); Camp Tent rested top-up; run each
  dungeon once with its quests; save 150 gold by 40 (riding 100, 90 at Honored; dual spec 50);
  trainers 10% cheaper at Honored; quests from 48 pay gold; check AH before vendoring reagents; any
  character can disenchant from level 1; wand to finish mobs at 10-20% health; spell damage over
  Intellect for casters; free bags (authenticator +4, Sleeping Bag chain 2x12, Tanaris late-50s 16,
  Mount Hyjal "Top of the Post" 18 plus a run-speed trinket); library books: bank them.
- MMOGah "Don't rush to 60: 10 things" (23 Nov 2026): bank alt with Enchanting; keep shadow gems
  (community guess about Jewelcrafting); run each dungeon once (Legacy Points); Sunken Temple class
  quest gives all three rewards; healers get groups fast; dual spec at 40 for 50 gold; save ~100 gold
  for riding at 40; skip unused ranks; cheap AH spell-power items for casters; Legacy panel at 25,
  "Talented" moves the first talent point earlier; exploring a whole zone gives a Legacy Point.
- PC Tech Magazine (14 Oct 2026, beta): crafted food XP bonus; Well Rested and Talented legacy perks;
  Hunter fastest, Warrior and Priest slowest in beta.
- Le Prestore "Advanced leveling tips" (2 Nov 2026): measure XP per hour over a 10-15 minute loop;
  plan weapon-upgrade windows; pre-made dungeon groups. Generic.
- Warcraft Tavern cooking guide (Dec 2026): Expert Cooking from a book (Shandrina, Ashenvale;
  Wulan, Desolace); Artisan from Dirge Quikcleave, Gadgetzan, level 35.

## Wands (ConquestCapped "Wand Progression", 04 Dec 2026)
56 wands by level with source (quest, dungeon boss, world drop, Enchanting). Forever changes: wands
don't gain damage from spell power; half a second standing still before a wand fires; Wand
Specialization is 13% / 25%; usable from level 1. Used for the companion's next-upgrade notes
(`RidersOfBrohan/Data/Wands.lua`), each wand checked against our item and quest data.

## Not reachable
Blizzard's own Forever forum threads came back as Classic or Season of Discovery threads in search;
nothing Forever-specific worth keeping there today.
