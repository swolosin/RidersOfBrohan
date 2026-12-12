# WoW: Forever camping, leveling and QA: research notes (2026-12-12)

What was read for the QA cycle and rewrite, what it says, and how sure we are. Code that uses these
facts names this file. "UNCONFIRMED" means no source we could read states it for Forever; the
in-game test plan (`docs/QA/IN_GAME_TEST_PLAN.md`) has a test for each.

## The client

- Version 1.60.1, builds 71091-71309 seen, `## Interface: 16001`. Game type `camelot` (alias
  `forever`), mainline family. Earlier notes: `2026-12-09_forever_addon_dev_rules.md`.
- Retail-era (Midnight) API on Classic content: `C_Map`, `C_QuestLog`, `C_Container`, `C_Spell`,
  `C_Timer`. Removed globals need their `C_*` replacements (the addon checks for both, for example
  `State.lua` bag functions).
- Midnight's restrictions apply: some values are "secret" in combat (guard with `issecretvalue`
  where a value can be one), and the combat log is restricted. The addon reads no combat data.
- SavedVariables reach disk only on `/reload`, logout or quit. That's why `/rob sync` reloads.
- Platforms: Blizzard ships Forever for Windows and macOS. Linux players use Wine, Lutris,
  Steam/Proton or Bottles. `wowpaths.py` handles all of them.

## Camping (new in Forever)

Sources, both read in full:
1. Blizzard, "Gather Around the Campfire in World of Warcraft: Forever", news article 24301516
   (worldofwarcraft.blizzard.com/en-us/news/24301516).
2. warcrafttavern.com/forever/guides/camping-objects-buffs.

What they say:
- Camping unlocks with a quest. Our baked data has **The Great Outdoors** once per starting area
  (95998 Elwynn, 96604 Durotar, 96605 Mulgore, 96606 Teldrassil, 96607 Tirisfal, 96608 Dun
  Morogh, 96101 a neutral area), level 6, required level 4. After it come **Camping 101:
  <Profession>** quests, one per profession.
- Everything starts at a campfire. Basic Campfire needs Cooking 1 and holds 3 camp objects.
  Journeyman Campfire (Cooking 90, Star Wood; blueprint from Lord Serpentis in Wailing Caverns)
  holds 5. Expert Campfire (Cooking 220, Thick Logs; blueprint from Slavecrusher Grox in Krol'Dok
  Stronghold) holds 10. The blueprint drops are from warcrafttavern only.
- Each profession builds one object at skill 20 (tier 1). Tier 2 needs skill 140, tier 3 skill
  300, with blueprints from dungeon bosses (warcrafttavern lists which; `Data/Camping.lua` has them).
- Sit at a camp for 1 minute to get the other objects' buffs for an hour. All camp objects share a
  1-hour cooldown.
- Buffs, and the class buff each one doesn't stack with: First Aid Kit (Stamina; Power Word:
  Fortitude), Fish Bowl (8% stats; Blessing of Kings), Mana Well (mana regeneration; Blessing of
  Wisdom), Sharpening Wheel (Strength; Strength of Earth Totem), Enchanted Lute (Mark of the Wild),
  Reagent Bot (a reagent vendor), Incense Candle (Intellect; Arcane Intellect), Camp Tent (rested XP
  up to 5% of a level), Camp Chair (2% crit; Moonkin Aura), Faction Banner (Spirit; Divine Spirit).
- The Mining object's buff (Lodestone) comes from community guides only: UNCONFIRMED.
- A sleeping-bag chain starts with "... and that note you found" (79007 Horde, 79008 Alliance;
  level 22, required level 14 in our data). Its reward details come from community guides:
  UNCONFIRMED.
- **"Campfire reputation":** no source mentions one. Nothing in the addon invents it. If the game
  shows something like it, the in-game plan asks the tester to write down its exact name.

## Leveling, quest kinds and routing

- Mob levels: QuestieDB (GPL-3.0, github.com/Questie/QuestieDB), `data/Forever/foreverNpcDB.lua`:
  fields name, min/max health, **minLevel, maxLevel, rank** (1 elite, 2 rare elite, 3 boss, 4 rare).
  Its levels are Classic-derived. EverlookDB's NPC records carry the Forever client's own numbers
  (`game_client.level`, `maxlevel`, `classification`) and Classic ones (`classic_db.lvl`, `rank`);
  `tools/bake_db.py` prefers the client's. EverlookDB couldn't be reached from the cloud machine used
  for this work, so the shipped `NPCLevels.lua` is QuestieDB-only until the next bake on a machine
  that has the EverlookDB cache.
- Gray level (no XP), Classic formula: 0 up to level 5; level - floor(level/10) - 5 up to 39;
  level - floor(level/5) - 1 from 40. Used for "no XP" warnings.
- Quest kinds the guide uses: **dungeon** (the quest's objectives are inside an instance), **group**
  (elite targets, or every useful drop comes from elites), and solo kinds (kill, collect, delivery,
  talk). Group quests become soloable about 3 levels above the quest's level.
- Steve's playtesting (16:08Z message): most zones want near-completionist questing; batch quests
  from a hub before heading out; pick the camp at your level on the same map (Westfall Stew's meat
  drops from level 10-32 mobs, and the old code picked a level 30 camp for a level 13); take the
  follow-up that returns to the same camp before leaving it.

## Professions

- Ranks and trainer levels used by the profession coach are Classic Era: Apprentice cap 75,
  Journeyman 150 (level 10, skill 50), Expert 225 (level 20, skill 125), Artisan 300 (level 35,
  skill 200). Blizzard hasn't published Forever's: UNCONFIRMED.
- Secondary skills past 225 come from books or quests in Classic (the coach names them). UNCONFIRMED
  that Forever keeps the same vendors and quests.
- Skinning skill needed for a mob, Classic: (level - 10) x 10 up to level 20, level x 5 above.

## QA practice for a game addon

- Addons can't be driven by a test harness inside the client, and scripted play is botting. The
  standard practice (Questie, Auctionator, ElvUI): pure functions tested outside the game with a Lua
  runtime and a stubbed API, luacheck for globals and typos, CI on each platform, and a written
  in-game checklist for releases. Our plan: `docs/QA/QA_PLAN.md`.
- Line endings and file-name case matter across platforms: macOS file systems are usually case-
  insensitive but Linux (Wine) ones aren't, and a byte-order mark at the top of a TOC file hides its
  first `##` line. The lint checks both.

## Could not read

- EverlookDB (blocked by the cloud machine's network proxy). Its NPC JSON layout comes from the
  existing `everlook.py` code and its cache format.

## Addendum: leveling logistics (read 2026-12-12)

Sources: foreverwow.com "Leveling to 60 in WoW Forever" (updated 14 Oct 2026), wowforeverleveling.com
"18 habits" (affiliate site for RestedXP, numbers community-reported), gfinityesports.com "free
RestedXP alternatives for Forever".

* XP per level is the same as Classic. A September table claiming shorter bars was withdrawn.
* Dungeon XP: 1 Oct (beta notes), dungeon quests' bonus above a normal reward cut 50%; 8 Oct, dungeon
  kill XP up about 20%; 9 Nov hotfix, dungeon kill XP up 50% more (confirmed in Blizzard's hotfix notes,
  re-read 2026-12-12; see the spot-check note's "Dungeon XP recheck"). Blizzard's stated aim: a good
  dungeon group levels about as fast as the best questing.
* Group XP (8 Oct): the XP penalty for gray mobs now uses each player's own level. In dungeons a member
  far above the mobs cancels kill XP for everyone: since 14 Nov only when that member is more than 12
  levels above the mob (Kaivax via warcrafttavern.com, 15 Nov 2026; it was 5 levels from 13 Nov). So a
  much higher friend still can't boost you, but a mixed group a few levels apart is fine.
* Rested XP doubles kill XP only, not quest turn-ins. Crafted food gives a small XP bonus (about 5%
  kill XP for 15 minutes per Warcraft Tavern, lost on death: UNCONFIRMED). The Legacy perk Well Rested
  raises the rested cap.
* Forever routes are built around a full quest log (one source says 40 slots: UNCONFIRMED; the addon
  reads the size from `C_QuestLog.GetMaxNumQuestsCanAccept` and test R7 records it). That's why the
  addon now warns at 2 free slots and names gray / too-high / dungeon quests to drop (`/rob log`), and
  Opportunity stops adding extras to a nearly full log.
* "Take every flight path the first time you pass it" and "set your hearth to the hub you'll come back
  to" are the most repeated time-savers. The addon learns your flight paths from the flight map and the
  flight master you talk to, and says so when you pass one you don't have (`/rob flights`).
* Free route addons players use instead of RestedXP: FlowUp, OpenXP, Alenya's Guides, Nutri (RestedXP
  engine), Questie. The main complaint about RestedXP is the price and paywalls.
