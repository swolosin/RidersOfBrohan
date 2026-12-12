# Forever: data spot-check, hotfixes and player advice (read 2026-12-12)

The data check itself is in `docs/QA/spot-check-2026-12-12.md`. This note keeps what the reading
found about how the game plays now, with sources and dates, so the coach and the AI can use it.
Community claims are marked (community); treat them as UNCONFIRMED until seen in game.

## Blizzard hotfixes, Nov 5 to Dec 11 2026 (worldofwarcraft.blizzard.com news 24315281)
- Dungeon creature kills give 50% more XP (Nov 9); no XP from a mob that is trivial to any party member (Nov 13).
- Most quests from level 48 grant gold (Nov 10).
- Summon Felsteed quest teaches riding (Nov 9). Paladin and Warlock Journeyman riding comes from
  "Justice and Retribution", "Judgment and Redemption" or "Dreadsteed of Xoroth" (Nov 25).
- Craftsman's Writs are one-time; new quests "You're Hired!" and "Special Deliveries" (Dec 8).
- Cooking (Dec 1): Skywall Souffle uses Small Egg and Mild Spices; Pincer Bites uses Mild Spices.
  Journeyman Campfire needs Cooking 90. Tanning Rack needs skill 125. Tailoring bag recipes changed.
- Water Pouch Bounty gives no XP; Shatterspear Trolls give no XP.
- The Attack! (434) is group-friendly (Wowhead news).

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
