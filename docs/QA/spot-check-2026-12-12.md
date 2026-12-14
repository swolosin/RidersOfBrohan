# Data spot-check, 2026-12-12

The owner asked for a check of our quest data against known good sources across 1-60, both factions
and the classes. This is what was checked, how, what was wrong and what was fixed. Rerun the
automatic parts with:

    uv run --directory mcp python ../tools/spot_check.py          # our data vs the reference sample
    uv run --directory mcp python ../tools/import_questie_quests.py --report /tmp/left.md

## Sources and how recent they are

| Source | What it gives | Recency | Access |
|---|---|---|---|
| outof.games Forever database (`outof.games/realms/forever/quest/<id>/`) | Required level, giver and ender with coordinates, objectives, XP, previous and next quests | Game data build 1.60.1 (the current client) | Read page by page. Its quest "level" is worked out from reward items and is often wrong, so levels are not taken from it |
| Wowhead Forever (`wowhead.com/forever/quest=<id>`) | Quest level and required level | Live Forever database | Read page by page. No public API |
| QuestieDB Forever quest data (`github.com/Questie/QuestieDB`, `data/Forever/foreverQuestDB.lua`) | Every classic quest: levels, faction, giver, ender, prerequisites (all of / any one of), pick-one lockouts | Updated for Forever; classic quest ids only (up to 9665), nothing Forever-new | Downloaded whole and compared quest by quest |
| Blizzard hotfix posts (news 24315281, Nov 5 to Dec 11 2026) | Rule changes (dungeon XP, riding from class mounts, recipe changes) | Through Dec 11 2026 | Read |

None of these has a public API we can call from the addon or the companion. Wowhead and
outof.games are read by hand (or by an AI with a web browser); QuestieDB is a file.

## The sample (outof.games, 34 quests)

Picked to cover every 10-level band, both factions, class quests, race starts and Forever-new
quests (ids above 10000). Saved in `docs/QA/spot-check-reference.txt`; `tools/spot_check.py`
compares required level, giver, ender, XP and previous/next links.

| Id | Quest | Req. level | Faction | Zone | XP |
|---|---|---|---|---|---|
| 57 | The Night Watch | 18 | Alliance | Duskwood | 2100 |
| 58 | The Night Watch | 18 | Alliance | Duskwood | 2450 |
| 420 | Senir's Observations | - | Alliance | Coldridge Valley | 340 |
| 781 | Attack on Camp Narache | - | Horde | Red Cloud Mesa | 360 |
| 86 | Pie for Billy | 5 | Alliance | Elwynn Forest | 410 |
| 2399 | The Sprouted Fronds | 4 | Alliance | Teldrassil | 85 |
| 6363 | Tal the Wind Rider Master | 10 | Horde | The Barrens | 210 |
| 407 | Fields of Grief | 4 | Horde | Tirisfal Glades | 160 |
| 785 | A Strategic Alliance | - | Both factions | Durotar | 350 |
| 984 | How Big a Threat? | - | Alliance and Horde | Darkshore | 750 |
| 408 | The Family Crypt | 7 | Horde | Tirisfal Glades | 900 |
| 99 | Arugal's Folly | 9 | Horde | Silverpine Forest | 1350 |
| 2138 | Cleansing of the Infected | 10 | Alliance | Darkshore | 1150 |
| 942 | The Absent Minded Prospector | 15 | Alliance | Darkshore | 1550 |
| 4921 | Lost in Battle | 14 | Horde | The Barrens | 1150 |
| 91 | Solomon's Law | 17 | Alliance | Redridge Mountains | 1850 |
| 23 | Ursangous's Paw | 20 | Horde | Ashenvale | 1950 |
| 289 | The Cursed Crew | 22 | Alliance | Wetlands | 1750 |
| 2841 | Rig Wars | 25 | Horde | Gnomeregan | 8200 |
| 1053 | In the Name of the Light | 34 | Alliance | Scarlet Monastery | 15300 |
| 2976 | A Grim Discovery | 37 | Horde | Feralas | 4850 |
| 49 | Sweet Amber | 40 | Alliance | Westfall | 4650 |
| 7731 | Stinglasher | 39 | Horde | Feralas | 4200 |
| 4442 | Purified! | 49 | Alliance | Felwood | 5450 |
| 4642 | Melding of Influences | 48 | Horde | Undercity | 7050 |
| 7488 | Lethtendris's Web | 54 | Alliance | Dire Maul | 20200 |
| 77643 | Spell Research | - | Both factions | - | 85 |
| 89449 | The Radiant Forge | - | Alliance and Horde | - | 1100 |
| 65604 | The Binding | 20 | Horde | Warlock | 1150 |
| 94863 | Taming the Beast | 10 | Alliance | Elwynn Forest | 850 |
| 94500 | Call of Water | 20 | Alliance | Wetlands | 1400 |
| 96658 | Camping 101: Cooking | 4 | Horde | Tirisfal Glades | 270 |
| 93464 | The Visiting Mage | 30 | Alliance and Horde | Swamp of Sorrows | 1450 |
| 1522 | Call of Fire | 10 | Horde | Shaman | 420 |

Result: required level, giver, ender, objectives, coordinates and XP all matched. Wowhead quest
levels matched ours too (spot-checked 58 = 30, 2399 = 10, 785 = 8, 984 = 14).

What the sample found:
* **Forever follow-ups without their first part.** 3 of the 7 Forever-new chains sampled had a
  follow-up with no prerequisite in our data, so the guide offered part 2 before part 1 (The
  Visiting Mage 93464, Keeping the Light On 95613, To the Summit of Eternity 91688). Fixed in
  `RidersOfBrohan_Data/Fixes.lua`.
* **Camping 101 needed the wrong Great Outdoors.** The game takes any one of the seven; we only
  took the local one. Fixed for every Camping 101 quest.
* A Strategic Alliance (785) is a scrapped quest with no giver; the guide already never offers it.

## Full comparison with QuestieDB (4,183 classic quests)

| Check | Differences |
|---|---|
| Quest level | 0 |
| Required level | 0 |
| Giver | 31 |
| Ender | 13 |
| Faction | 14 |

The giver, ender and faction differences are mostly Questie's: some Alliance and Horde copies
are swapped there (A Lesson to Learn 26/27, the Salve via... quests 4103-4112 and 5882-5890,
5237). outof.games agrees with ours on the ones checked, so ours stay.

**Prerequisites were the real problem.** Our data treated every prerequisite list as "all of".
The game has three kinds: all of, any one of, and pick one (taking one locks the others). Example:
The Ashenvale Hunt (6383) wants any one of three breadcrumbs, but we wanted all three, which
can't be done (they lock each other), so Horde players were never offered it or the quests after
it (Ursangous's Paw 23, Shadumbra's Head 24, The Hunt Completed 247).

`tools/import_questie_quests.py` now writes `RidersOfBrohan_Data/QuestieQuests.lua`, taking a
change only where the quest name and giver match ours:

| Change | Quests |
|---|---|
| Any one of (new `preAny` field) | 46 |
| All of, more than we had | 3 |
| Fewer than we had | 9 |
| Prerequisite added where we had none | 7 |
| Pick-one links (new `ex` field) | 242 |
| Left for a person to review (below) | 27 |
| Skipped, name or giver differs | 78 |
| Not in our data | 61 |

`DB.PrereqsDone` checks all of `pre` and any one of `preAny`; `DB.LockedOut` hides a quest when
one it excludes is done or in the log. The route simulation (`docs/QA/route-simulation.md`) still
reaches 60 on all eight starts; Horde routes now pick up the Ashenvale Hunt quests.

## Other checks

* **Class quests.** Paladin "Seeking the Kor Gem" is two quests: 1442 (Alliance, Verigan's Fist
  chain, Darkshore) and 95042 (Undead, Forever, Ashenvale). The class coach text now says so.
* **Warlock mount.** Summon Felsteed now teaches riding too (hotfix Nov 9 2026); the coach says so.
* **Recipes.** The Dec 1 cooking changes (Skywall Souffle, Pincer Bites) are already in our data.
  SAF-T Copper Bomb may be missing Linen Cloth in ours: UNCONFIRMED, check at the trainer.

## In-game tests

Section 3b of `docs/QA/IN_GAME_TEST_PLAN.md` (D1-D4) checks the prerequisite fixes in game.

## Left for review

Quests where Questie and ours disagree in a way the import couldn't settle. Most are Questie's
Alliance/Horde swaps ("name or giver differs"); the "prerequisites differ" rows want a look on
Wowhead or in game.

| Quest | Why | Ours | Questie all of | Questie any of |
|---|---|---|---|---|
| A Lesson to Learn (26) | name or giver differs | [] | [] | [] |
| A Lesson to Learn (27) | name or giver differs | [] | [] | [] |
| Trial of the Lake (28) | prerequisites differ | [27] | [] | [26] |
| Trial of the Lake (29) | prerequisites differ | [26] | [] | [27] |
| Thunderbrew (117) | name or giver differs | [] | [] | [] |
| Oh Brother... (167) | name or giver differs | [] | [] | [] |
| WANTED: Gath'Ilzogg (169) | name or giver differs | [] | [] | [] |
| Look to the Stars (174) | name or giver differs | [] | [] | [] |
| Look to the Stars (175) | name or giver differs | [174] | [] | [174] |
| WANTED: "Hogger" (176) | name or giver differs | [239] | [] | [] |
| Look to the Stars (177) | name or giver differs | [175] | [] | [175] |
| WANTED: Lieutenant Fangore (180) | name or giver differs | [] | [] | [] |
| Look to the Stars (181) | name or giver differs | [177] | [] | [177] |
| Blisters on the Land (275) | name or giver differs | [277] | [] | [277] |
| In Search of the Excavation Team (305) | name or giver differs | [98461] | [] | [] |
| In Search of the Excavation Team (306) | name or giver differs | [305] | [] | [305] |
| Quell the Uprising (387) | name or giver differs | [] | [] | [] |
| WANTED: Maggot Eye (398) | name or giver differs | [] | [] | [] |
| Plea to the Alliance (634) | name or giver differs | [633] | [] | [633] |
| WANTED: Marez Cowl (684) | name or giver differs | [] | [] | [] |
| WANTED: Otto and Falconcrest (685) | name or giver differs | [] | [] | [] |
| Onu is Meditating (961) | name or giver differs | [949] | [] | [] |
| Regthar Deathgate (1361) | name or giver differs | [] | [] | [] |
| Deliver the First Shipment (1425) | name or giver differs | [1398] | [] | [1398] |
| Seeking the Kor Gem (1442) | prerequisites differ | [1654] | [] | [1653] |
| Crashing the Wickerman Festival (1658) | name or giver differs | [] | [] | [] |
| Elanaria (1684) | name or giver differs | [] | [] | [] |
| Report to Jennea (1919) | name or giver differs | [] | [] | [] |
| Journey to the Marsh (1947) | name or giver differs | [] | [] | [] |
| Return to the Marsh (1953) | name or giver differs | [] | [] | [] |
| A Good Head On Your Shoulders (2771) | prerequisites differ | [2764] | [] | [2760] |
| The World At Your Feet (2772) | prerequisites differ | [2764] | [] | [2760] |
| The Mithril Kid (2773) | prerequisites differ | [2764] | [] | [2760] |
| Wild Leather Boots (2851) | prerequisites differ | [2848, 2849, 2850] | [] | [2847] |
| Wild Leather Leggings (2852) | prerequisites differ | [2848, 2849, 2850] | [] | [2847] |
| Wild Leather Boots (2858) | prerequisites differ | [2855, 2856, 2857] | [] | [2854] |
| Wild Leather Leggings (2859) | prerequisites differ | [2855, 2856, 2857] | [] | [2854] |
| Delivery to Magatha Grimtotem (3518) | name or giver differs | [3517] | [] | [3517] |
| The Pledge of Secrecy (3638) | prerequisites differ | [3642, 3640, 3633] | [] | [3526, 3629, 3633, 4181] |
| Jonespyre's Request (3787) | prerequisites differ | [3781] | [] | [3785] |
| Jonespyre's Request (3788) | prerequisites differ | [3781] | [] | [3785] |
| The Eastern Kingdoms (4002) | name or giver differs | [4001] | [] | [4001] |
| Salve via Hunting (4103) | prerequisites differ | [5882] | [] | [4101] |
| Salve via Mining (4104) | prerequisites differ | [5883] | [] | [4101] |
| Salve via Gathering (4105) | prerequisites differ | [5884] | [] | [4101] |
| Salve via Skinning (4106) | prerequisites differ | [5885] | [] | [4101] |
| Salve via Disenchanting (4107) | prerequisites differ | [5886] | [] | [4101] |
| Salve via Hunting (4108) | name or giver differs | [5887] | [] | [4103] |
| Salve via Mining (4109) | name or giver differs | [5888] | [] | [4104] |
| Salve via Gathering (4110) | name or giver differs | [5889] | [] | [4105] |
| Salve via Skinning (4111) | name or giver differs | [5890] | [] | [4106] |
| Salve via Disenchanting (4112) | name or giver differs | [5891] | [] | [4107] |
| Your Place in the World (4641) | name or giver differs | [] | [] | [] |
| Egg Freezing (4734) | prerequisites differ | [4907] | [] | [4810] |
| Fine Gold Thread (4785) | prerequisites differ | [4784] | [] | [4783] |
| Pip Quickwit, At Your Service! (5047) | name or giver differs | [] | [] | [] |
| WANTED: Arnak Grimtotem (5147) | name or giver differs | [] | [] | [] |
| The Great Ezra Grimm (5214) | name or giver differs | [] | [] | [] |
| Return to Chillwind Camp (5226) | name or giver differs | [5225] | [] | [5225] |
| Mission Accomplished! (5237) | name or giver differs | [5226] | [] | [5236] |
| Mission Accomplished! (5238) | name or giver differs | [5236] | [] | [5226] |
| Chastise (5641) | name or giver differs | [] | [] | [] |
| Dark Sacrifice (5644) | name or giver differs | [] | [] | [] |
| Chastise (5645) | name or giver differs | [] | [] | [] |
| Dark Sacrifice (5646) | name or giver differs | [] | [] | [] |
| Chastise (5647) | name or giver differs | [] | [] | [] |
| Touch of Weakness (5658) | name or giver differs | [] | [] | [] |
| Arcane Feedback (5676) | name or giver differs | [] | [] | [] |
| Dark Sacrifice (5679) | name or giver differs | [] | [] | [] |
| Salve via Hunting (5882) | name or giver differs | [4101] | [] | [4102] |
| Salve via Mining (5883) | name or giver differs | [4101] | [] | [4102] |
| Salve via Gathering (5884) | name or giver differs | [4101] | [] | [4102] |
| Salve via Skinning (5885) | name or giver differs | [4101] | [] | [4102] |
| Salve via Disenchanting (5886) | name or giver differs | [4101] | [] | [4102] |
| Salve via Hunting (5887) | prerequisites differ | [4102] | [] | [5882] |
| Salve via Mining (5888) | prerequisites differ | [4102] | [] | [5883] |
| Salve via Gathering (5889) | prerequisites differ | [4102] | [] | [5884] |
| Salve via Skinning (5890) | prerequisites differ | [4102] | [] | [5885] |
| Salve via Disenchanting (5891) | prerequisites differ | [4102] | [] | [5886] |
| Heeding the Call (5923) | name or giver differs | [] | [] | [] |
| Heeding the Call (5925) | name or giver differs | [] | [] | [] |
| Heeding the Call (5926) | name or giver differs | [] | [] | [] |
| Heeding the Call (5927) | name or giver differs | [] | [] | [] |
| Heeding the Call (5928) | name or giver differs | [] | [] | [] |
| Lessons Anew (6126) | name or giver differs | [5926, 5927, 5928] | [] | [] |
| Return to the Crossroads (6386) | name or giver differs | [6385] | [] | [6385] |
| A Smokywood Pastures' Thank You! (6984) | name or giver differs | [6983] | [] | [6983] |
| A Smokywood Pastures' Thank You! (7045) | name or giver differs | [7043] | [] | [7043] |
| WANTED: DWARVES! (7401) | name or giver differs | [] | [] | [] |
| WANTED: ORCS! (7402) | name or giver differs | [] | [] | [] |
| WANTED: MORE DWARVES! (7427) | name or giver differs | [7401] | [] | [] |
| WANTED: MORE ORCS! (7428) | name or giver differs | [7402] | [] | [] |
| Camp Mojache (7492) | name or giver differs | [] | [] | [] |
| Nostro's Compendium (7507) | name or giver differs | [] | [] | [] |
| Imp Delivery (7629) | prerequisites differ | [7625, 7630] | [7564, 7625] | [] |
| WANTED: Vile Priestess Hexx and Her Minions (7861) | name or giver differs | [] | [] | [] |
| The Rage of Mugamba (8044) | name or giver differs | [8043] | [] | [8043] |
| Maelstrom's Wrath (8148) | name or giver differs | [8147] | [] | [8147] |
| Magecraft (8250) | name or giver differs | [] | [] | [] |
| WANTED: Deathclasp, Terror of the Sands (8283) | name or giver differs | [] | [] | [] |
| The Alliance Needs More Light Leather! (8512) | name or giver differs | [8511] | [] | [8511] |
| The Horde Needs More Peacebloom! (8550) | name or giver differs | [8549] | [] | [8549] |
| A Supernatural Device (8922) | prerequisites differ | [84147, 84148, 84149, 84150, 84151, 84152, 84153, 84154, 97447] | [] | [8905, 8906, 8907, 8908, 8909, 8910, 8911, 8912] |
| A Supernatural Device (8923) | name or giver differs | [84155, 84156, 84157, 84158, 84159, 84160, 84161, 84162, 97411] | [] | [8913, 8914, 8915, 8916, 8917, 8918, 8919, 8920] |
| In Search of Anthion (8930) | name or giver differs | [8927] | [] | [8927, 8938, 8939, 8940, 8941, 8942, 8943, 8944] |
