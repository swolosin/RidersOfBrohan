# MCP retrieval audit: how many calls an agent needs (2026-12-12)

The owner asked: "Find better ways to retrieve information to help the user, optimal ways." This note
looks at the MCP server from a connected agent's side (Claude, ChatGPT/Codex, Gemini, Copilot, a local
model): 25 questions players really ask, the tool calls an agent needs for each, and what changed.

Reproduce: `uv run --directory mcp python ../tools/retrieval_audit.py`. It runs every offline call for
real against the baked data, with a fixture character (level 23 Human Priest in Duskwood, The Night
Watch 3/8 in the log, The Hermit ready to hand in). Online calls (EverlookDB, Blizzard, web) are
counted, not run. "Before" replays the tools as they were, including the old exact-word
`search_forever_db` and the old zone ordering of `find_npc_service`.

How to read the numbers:
- **calls** is what the agent has to make, each a round trip through the model (the expensive part).
- **chars** is the size of the offline answers only (about 4 characters a token). Online answers
  aren't counted, so "before" sizes are low wherever it went online. The fixture's `get_character`
  is tiny; a real one (bags, spells, 40 log events, talents, profile) is several times larger, so
  questions 7 and 15 understate the before cost.
- **answered offline**: yes = the question is answered from our data with no online call;
  partial = only part of it, or the agent has to guess (a zone, an id, a spelling).

## Before: what an agent had to do

Totals: **53 calls for 25 questions (2.12 a question), 9 of them online; 14 answered fully offline.**

The gaps, biggest first:
1. **Names with typos or other spellings found nothing.** `search_forever_db` needs every word as an
   exact substring: "linnen cloth", "hoggers", "morladim" (no apostrophe) and "thunderbluff" all came
   back empty, so the agent had to guess another spelling (questions 2, 12, 13, 14). Question words
   ("where do I get...") also broke it, because every word had to be in the name.
2. **A name gave an id, not an answer.** Search hits carry the place and level, but "who drops it",
   "what XP", "which quests does this NPC give", "where do I turn it in" each needed a second call,
   often online (`item_sources`, `npc_info`, `everlook_query`) although our offline data already
   holds drops with chances, camps and giver/turn-in links (1, 6, 16, 17, 22, 24).
3. **No offline answer for item questions.** Nothing exposed what an item is for (quests, recipes)
   or the addon's own keep/sell rule (`DB.KeepReason`), so "sell or keep?" needed three calls and
   still ended in a guess (10, 21). Herbs and ores didn't say which zones have the nodes (20).
4. **Starting a session took four calls** and the biggest answer of all (`get_character` +
   `recommend_zones` + `available_quests` + `quest_details`), question 15.
5. **Bug: `find_npc_service(query, zone=...)` ignored the zone.** With a zone and no position the Lua
   sorts by distance, all distances are infinite, so it fell back to NPC-id order: "flight master in
   Ashenvale" answered Stranglethorn first (9). It also only searched the character's own faction,
   and without a synced character it refused, so "Horde flight master" or "banker in Stormwind" for
   someone not synced had no tool.
6. **Dungeons weren't searchable.** "Shadowfang Keep" matched nothing (dungeons aren't zones in our
   data), so "how do I get to SFK" went straight to the web (11).
7. **Same-name quests** (chain parts "The Night Watch" 56/57/58, "Westfall Stew" 36/38) needed the
   agent to read `get_character` to see which one the player has (7).
8. `available_quests` returns every field of every quest (5 kB for Wetlands at 23) when the question
   only needs names, levels, XP and the giver's spot (5).

Data finding (not fixed here, the bake is generated): several items' `o` (objects) lists are the same
12 coordinates named like the item: Linen Cloth, Silverleaf, Silver Bar, Light Leather, Refreshing
Spring Water, Shiny Red Apple, Earthroot. They look like one container's spots copied to every item
it can hold. The new tools leave out a spot named like the item when 3+ items list it; a real
container (Linen Cloth's "Hidden Strongbox") stays. Worth a look in `tools/bake_db.py`
(`object_spots`).

## What changed

New module `mcp/wowguide_mcp/lookup.py` (offline, on db.py's index; nothing goes online) and four tools:

- **`lookup(query, kind?, zone?, faction?, limit=5)`**: one call for any name or "where is / who
  drops / what level" question. Matching forgives one or two typos a word, adjacent swaps, partial
  words, plurals, joined words ("thunderbluff"), apostrophes and accents, word order and case, and
  ignores question words. Dungeons are searchable by name and short name ("sfk", "brd"); "dm" (The
  Deadmines or Dire Maul) and "st" (Sunken Temple or Stranglethorn Vale) come back ambiguous with both.
  Service questions route to the service search with the zone and faction read from the question
  ("horde flight master ashenvale", "nearest innkeeper", "herbalism trainer"); a name that only shares
  a service word ("Kraul Bat", "Darrowshire Spirit", "Innkeeper Farley") is matched by name first and
  wins when it fits well. Services from another zone come your continent first and say they are not
  ordered by distance (cycle 7). Answer: `hits`
  (kind, id, name, level, `at: {zone, x, y}`), `best` (the winner's facts) when one clearly wins,
  `each` (a short brief per copy) for same-name quests, `ambiguous` when several fit, `next` = the
  tool to call for more. With a synced character, the quest in their log wins and comes with its
  progress and the camp for their level.
- **`item_info(items)`**: ids or names; drops (chance, level, main camp), herb/ore zones by node count,
  objects, the recipe that makes it, quests that need it, recipes that use it, keep or sell for the
  character (the addon's `DB.KeepReason`), TSM price when installed.
- **`zone_info(zone, level?, faction?)`**: quest levels, the best quests for a level by XP (compact),
  flight masters and innkeepers (both factions, labelled, when none is known), dungeons there. Works
  without a synced character.
- **`answer_context()`**: one small call to start: who and where, XP and rested %, plan status, the
  quest log with what's left and where to go (camp for their level, or the turn-in), quests to pick
  up nearby, nearest inn / flight master / repair, best zones, alerts (stale sync, finished plan,
  addon errors, full bags or log, spots marked wrong).
- `quest_details` takes quest names (typos fine); unknown ids and names answer with `next` instead of
  `null`. `search_forever_db` falls back to the typo matching when its exact search is empty (helps
  apps and local models that only know that tool).
- Fixed: `db.find_service` with a zone and no position puts that zone's NPCs first (`find_npc_service`).
- Fixed: `quest_details` crashed before the first `/rob sync` (no saved file raises `FileNotFoundError`,
  it only caught `ValueError`); it now answers without a character, as the new tools do.
- Docs: "Start here" in `skills/wow-forever-guide/SKILL.md`, the FASTEST PATH paragraph in the
  server instructions, `ai/research.md`, SETUP.md tool table, README, AGENTS.md. The companion's
  tool list and the local models' `ASK_TOOLS` include the new tools.

UNCONFIRMED: the dungeon entrance zones are Classic knowledge (the instance ids and names were
checked against the quests that carry them in our data); the answer says so and gives no entrance
coordinates. Forever-only instances (ids 2832, 2856, 2875, 2959, 2998, 2999, 3065) have no confirmed
name and aren't in the dungeon list.

## After

Totals: **26 calls for 25 questions (1.04 a question), 1 online (a dungeon entrance needs the web);
24 answered fully offline.** Offline answer size fell from about 40.6k to 29.4k characters even
though the "before" side leaves out its 9 online answers.

## Both, question by question

| # | Question | Before: calls | chars | answered offline | After: calls | chars | answered offline |
|---|---|---|---|---|---|---|---|
| 1 | Where do I get Linen Cloth? | 2 (1 online) | 359 | no | 1 (0 online) | 1,774 | yes |
|   | *before:* search_forever_db('linen cloth') -> item_sources([2589])<br>*after:* lookup('linen cloth') | | | | | | |
| 2 | Where do I get linnen cloth? (typo) | 3 (1 online) | 2,857 | no | 1 (0 online) | 1,775 | yes |
|   | *before:* search_forever_db('linnen cloth') -> empty -> search_forever_db('linen') -> item_sources([2589])<br>*after:* lookup('linnen cloth') | | | | | | |
| 3 | What level is Gnarlpine Ambusher? | 1 (0 online) | 226 | yes | 1 (0 online) | 419 | yes |
|   | *before:* search_forever_db('gnarlpine ambusher')<br>*after:* lookup('gnarlpine ambusher') | | | | | | |
| 4 | Where is Mankrik? | 1 (0 online) | 213 | yes | 1 (0 online) | 972 | yes |
|   | *before:* search_forever_db('mankrik')<br>*after:* lookup('mankrik') | | | | | | |
| 5 | What quests can I do at 23 in Wetlands? | 1 (0 online) | 5,322 | yes | 1 (0 online) | 1,991 | yes |
|   | *before:* available_quests(zone='Wetlands')<br>*after:* zone_info('wetlands', level=23) | | | | | | |
| 6 | Who drops the items for Westfall Stew? | 3 (1 online) | 2,160 | no | 1 (0 online) | 3,100 | yes |
|   | *before:* search_forever_db('westfall stew', kind='quest') -> quest_details([36, 38]) -> item_sources([729, 730, 731])<br>*after:* lookup('westfall stew quest') | | | | | | |
| 7 | I'm stuck on The Night Watch (by name) | 3 (0 online) | 2,739 | yes | 1 (0 online) | 1,374 | yes |
|   | *before:* search_forever_db('the night watch') -> get_character() -> quest_details([56])<br>*after:* lookup('the night watch') | | | | | | |
| 8 | Where's the nearest innkeeper? | 1 (0 online) | 1,157 | yes | 1 (0 online) | 269 | yes |
|   | *before:* find_npc_service('innkeeper')<br>*after:* lookup('nearest innkeeper') | | | | | | |
| 9 | What's the Horde flight path in Ashenvale? (Alliance character) | 2 (0 online) | 1,004 | partial | 1 (0 online) | 374 | yes |
|   | *before:* find_npc_service('flight master', zone='Ashenvale') -> Alliance, other zones -> search_forever_db('wind rider master')<br>*after:* lookup('horde flight master ashenvale') | | | | | | |
| 10 | Is Murloc Eye worth selling or keeping? | 3 (1 online) | 172 | no | 1 (0 online) | 1,281 | yes |
|   | *before:* search_forever_db('murloc eye') -> get_prices([730]) -> everlook_query('... uses of item 730')<br>*after:* item_info(['murloc eye']) | | | | | | |
| 11 | How do I get to Shadowfang Keep? | 4 (1 online) | 1,122 | no | 2 (1 online) | 810 | partial |
|   | *before:* search_forever_db('shadowfang keep') -> empty -> search_forever_db('shadowfang') -> quest_details([1098]) -> web search: entrance<br>*after:* lookup('shadowfang keep') -> web search: entrance coordinates | | | | | | |
| 12 | Where is Hogger? (typed 'hoggers') | 2 (0 online) | 546 | yes | 1 (0 online) | 1,026 | yes |
|   | *before:* search_forever_db('hoggers') -> empty -> search_forever_db('hogger')<br>*after:* lookup('hoggers') | | | | | | |
| 13 | Where's Morladim? (no apostrophe) | 2 (0 online) | 898 | yes | 1 (0 online) | 991 | yes |
|   | *before:* search_forever_db('morladim') -> empty -> search_forever_db('mor ladim')<br>*after:* lookup('morladim') | | | | | | |
| 14 | What's in Thunderbluff? (joined words) | 2 (0 online) | 2,171 | partial | 1 (0 online) | 446 | yes |
|   | *before:* search_forever_db('thunderbluff') -> empty -> search_forever_db('thunder bluff')<br>*after:* lookup('thunderbluff') | | | | | | |
| 15 | What should I do now? (start of a session) | 4 (0 online) | 10,262 | yes | 1 (0 online) | 2,530 | yes |
|   | *before:* get_character() -> recommend_zones() -> available_quests(zone='Duskwood') -> quest_details([56, 165])<br>*after:* answer_context() | | | | | | |
| 16 | How much XP is Red Silk Bandanas? | 2 (0 online) | 337 | yes | 1 (0 online) | 1,215 | yes |
|   | *before:* search_forever_db('red silk bandanas') -> get_quest_xp([214])<br>*after:* lookup('red silk bandanas') | | | | | | |
| 17 | Which quests does Mankrik give? | 2 (1 online) | 213 | no | 1 (0 online) | 972 | yes |
|   | *before:* search_forever_db('mankrik') -> everlook_query('quests \| where giver has mankrik')<br>*after:* lookup('mankrik') | | | | | | |
| 18 | Where do I train Herbalism? | 1 (0 online) | 1,151 | yes | 1 (0 online) | 958 | yes |
|   | *before:* find_npc_service('herbalism trainer')<br>*after:* lookup('herbalism trainer') | | | | | | |
| 19 | Where should I level at 23? | 1 (0 online) | 921 | yes | 1 (0 online) | 921 | yes |
|   | *before:* recommend_zones()<br>*after:* recommend_zones() | | | | | | |
| 20 | Where can I find Silverleaf? | 3 (1 online) | 678 | partial | 1 (0 online) | 1,431 | yes |
|   | *before:* search_forever_db('silverleaf') -> item_sources([765]) -> gathering_spots('Westfall') (zone guessed)<br>*after:* lookup('silverleaf') | | | | | | |
| 21 | What can I make with Linen Cloth? | 3 (1 online) | 2,924 | partial | 1 (0 online) | 1,476 | yes |
|   | *before:* search_forever_db('linen cloth') -> profession_plan('tailoring', 1) -> everlook_query('... reagent linen cloth')<br>*after:* item_info(['linen cloth']) | | | | | | |
| 22 | Where do I turn in The Hermit? | 2 (0 online) | 1,215 | yes | 1 (0 online) | 1,140 | yes |
|   | *before:* search_forever_db('the hermit', kind='quest') -> quest_details([165])<br>*after:* lookup('the hermit') | | | | | | |
| 23 | Best camp for The Night Watch at my level? | 2 (0 online) | 1,187 | yes | 1 (0 online) | 1,054 | yes |
|   | *before:* search_forever_db('the night watch') -> quest_spots(56)<br>*after:* quest_details(['The Night Watch']) | | | | | | |
| 24 | What level are Defias Pillagers and where do they spawn? | 2 (1 online) | 222 | partial | 1 (0 online) | 667 | yes |
|   | *before:* search_forever_db('defias pillager') -> npc_info([589])<br>*after:* lookup('defias pillager') | | | | | | |
| 25 | Where's a banker in Stormwind? | 1 (0 online) | 557 | yes | 1 (0 online) | 475 | yes |
|   | *before:* find_npc_service('banker', zone='Stormwind City') -> id order<br>*after:* lookup('banker in stormwind') | | | | | | |

**Totals (25 questions):** before 53 calls (9 online), 40,613 chars offline, 14 answered fully offline; after 26 calls (1 online), 29,441 chars, 24 answered fully offline. Average calls per question: 2.12 -> 1.04.

## Still open
- Dungeon entrances: no coordinates in our data. A baked, sourced entrance table (EverlookDB areatrigger
  or zone data) would make question 11 fully offline.
- Vendors that sell an item: our items have drops and objects, not vendors. `item_info` says so and
  points at `item_sources` (EverlookDB).
- Phonetic misspellings two or more edits away ("nite watch" for "night watch") aren't matched; the
  answer says nothing fits and suggests other words.
- Question 19 (where to level) was already one call; `answer_context` also carries the top three zones.
