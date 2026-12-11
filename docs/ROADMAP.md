# Roadmap: replace Questie with our own data + UI

Goal: one addon that knows everything about the character and guides any class, race and
faction from level 1 to 60: quests (including class and profession quests), professions,
gear, bags, bars and macros. **Questie is removed completely** at the end.

Decisions so far (2026-12-11):
- Look: clean modern (flat icons, thin text, subtle colours, minimal frames).
- Map pins: show **everything** available (filtering is a toggle, not the default).
- Tracker: our own, replacing Blizzard's.
- Scope: all classes, races, factions, levels 1-60, and professions.
- Personal project (owner + one friend). Data: EverlookDB, Blizzard API, open datasets, and
  what the player records. No Wowhead scraping.

---

## 1. Player profile: what the addon knows about you

Live in game, refreshed on events; written to SavedVariables on `/rob sync`. The AI reads all of it.

| Area | Fields | Status |
|---|---|---|
| Identity | name, realm/ruleset, race, class, faction, gender | have (no gender) |
| Progress | level, XP, rested XP, money, played time | have (no played time) |
| Location | zone, subzone, map ID, x/y, hearthstone bind location | have (no hearth) |
| Quests | log with objectives and progress, **all completed quest IDs** | log only. Completed IDs needed (`C_QuestLog.GetAllCompletedQuestIDs`) |
| Professions | both main professions plus cooking, first aid, fishing, skill and max skill, known recipes | skill levels only. Recipes needed |
| Class | spells and ranks, talents, missing spells you could train now | have spells and talents. "Trainable now" needs trainer data |
| Gear | equipped items (slot, item level, stats), weapon skills | needed |
| Bags | contents, free space, bank (when opened), keyring | bags have. Bank needed |
| Bars | action slots, keybinds, macros | have |
| Reputation | factions and standing | needed |
| History | deaths (where, by what), quest timing (XP/min), zones visited | partial (deaths) |
| Settings | questing on/off, auto chores, plan state | have |

## 2. World data: what the addon knows about the game

Built from EverlookDB (crawl), checked against the Blizzard API, baked into compact per-faction
Lua files. Only the player's faction loads.

| Data | Source | Notes |
|---|---|---|
| Quests: id, name, level, required level, faction, race and class masks, profession and skill requirements, chain (previous/next), XP, money, rewards | EverlookDB bulk + quest pages, Blizzard API | crawl running |
| Quest givers and turn-ins (NPC, object or item) with coordinates | EverlookDB (EG Link, player recordings) | |
| Objectives: mobs to kill, items to collect with drop sources and chances, objects to use | EverlookDB | |
| NPC spawns (all points + densest camp) | EverlookDB (classic-db estimates for old content) | |
| Trainers: class, profession, riding; what they teach and at what level or skill | EverlookDB NPC `trains`/`teaches` | |
| Vendors: reagents, recipes, ammo, food and drink | EverlookDB NPC `sells` | |
| Services: flight masters, innkeepers, repair, bank, mailbox | EverlookDB NPC `services` | |
| Gathering nodes: herbs, ore, with skill required | EverlookDB item `node_spots`, object pages | to crawl |
| Recipes: skill-up colours, materials, where learned | EverlookDB spells/items | to crawl |
| Zones: level ranges, flight paths | EverlookDB zones + our Zones.lua | |

## 3. Engines: what turns profile + data into help

- **Availability**: a quest is available when faction, race and class match, your level is in
  range, its prerequisites are in your completed list, it isn't completed, and any profession
  skill requirement is met. This replaces Questie's AvailableQuests.
- **Route and planning** (exists, gets better data): XP per minute, chains, skip list,
  pick-up, done and turn-in steps.
- **Class helper**: spells you can train now, nearest class trainer, class quest chains,
  talent suggestions.
- **Profession helper**: next trainer rank, recipes that still give skill-ups and their
  materials, herb and ore route for your skill, profession quests.
- **Gear and bags**: quest reward picks for your class, upgrades, what to sell, vendor or
  AH (TSM prices), bag space warnings.
- **Bars and macros** (exists): placements and rotation macros per class.

## 4. UI

- World map pins: available "!" (gold normal, separate colours for class and profession
  quests), turn-in "?", objective camps; hover shows XP, level, drop chance, which quest.
- Minimap pins for nearby givers, turn-ins and objective camps.
- Tracker: quests in plan order with progress, XP, distance; click points the arrow.
- Tooltips: "Night Watch: 3/8" on mobs, "Ghoul Fang (80%)" on drops, "needed for X" on items.
- Arrow (exists) reads our data, not Questie.

## 5. AI side (companion + MCP)

- `get_character` returns the full profile from section 1.
- Tools: Blizzard quests, quest locations, NPC info, item sources (exist); add trainers,
  recipes, gathering nodes, gear and upgrade advice.
- Plans checked against real data (exists: IDs + coordinates).

### AI reasoning on events (the main feature)

WoW only writes SavedVariables on reload or logout and only reads files on load, so there are
**two brains**:
- **In-game brain (instant)**: rules + baked data: quest complete → turn-in, quest item
  drops, trainable spells, bag space, pins, arrow, tracker.
- **AI brain (deep, about 1-2 min)**: companion + MCP: reward choice, re-planning, keep, sell
  or AH, profession steps, talents, macros.

Flow:
1. Addon queues notable events: quest accepted or turned in, level up, notable loot, new
   zone, skill-up, trainer visit, death.
2. Out of combat it shows an **"Ask AI"** button (one click = `ReloadUI()` = sync).
3. Companion sees the new snapshot + event queue and reasons with all tools.
4. Answer: Windows toast / companion window right away; plan, tips and bars in game after
   the next reload.

No screen or memory reading: only the SavedVariables handoff.

### Playbook ("skill files" shipped with the addon)

`ai/` folder: how to reason about quests, rewards, professions, class rotations, macros and
gear; always verify against Forever data; which tool for what. Loaded by the companion's
system prompt and usable by any AI (Claude skill, AGENTS.md, ChatGPT instructions). Grows as
features are added.

### AI-driven setup + settings menu

- One clean in-game settings panel (Blizzard Settings API + our own modern frame): every
  module on or off, a few clear options each. No walls of sliders.
- **The AI sets it up**: first run (and any time later) the player's AI asks about their
  goals, then writes a `ui`/`settings` section to the plan file. In game: `/rob setup` previews
  the changes, one click applies them (out of combat), the same pattern as `/rob bars`.
- Profiles per character / class / spec (e.g. Shadow vs Holy), switchable in one click.

## 6b. Replacing ElvUI (later, big)

Goal: the ElvUI look and features, set up by the AI instead of by hand, distributed on
CurseForge like the rest. Modules, roughly in order of value:
1. Action bars (layout, paging, keybind text, cooldown text): builds on Bars.lua
2. Unit frames: player, target, target-of-target, party, raid; cast bars
3. Bags: one combined bag with sorting + item level + "sell / AH / quest" tags from our data
4. Minimap, chat, tooltips, data texts (gold, durability, FPS)
5. Nameplates
6. Skins for Blizzard frames

Each module is optional and replaces the matching ElvUI piece; ElvUI stays installed until
every module the player uses is covered. Owner loves ElvUI's look; it must match or beat
it, and be far simpler to set up.

## 6. Removing Questie (checklist)

Questie is referenced in: `RidersOfBrohan.toc`, `Core.lua`, `Data/Zones.lua`,
`Modules/Automation.lua`, `Modules/Commands.lua`, `Modules/Guide.lua`,
`Modules/QuestieBridge.lua`, `Modules/SelfTest.lua`, `Modules/State.lua`,
`mcp/wowguide_mcp/game.py` (quest XP DB), `mcp/wowguide_mcp/server.py`
(`best_xp_quests`, instructions), `tests/run_tests.py` (contract tests).

- [ ] Guide uses the availability engine + baked data (no `ns.Questie.*`)
- [ ] Quest XP from our data (`game.quest_xp_db` → EverlookDB/Blizzard)
- [ ] `QuestieBridge.lua` deleted; TOC `OptionalDeps` cleaned
- [ ] Self-test and tests rewritten for our data
- [ ] Verified in game with Questie disabled, then uninstalled

## 7. Phases

| # | Phase | Done when |
|---|---|---|
| 1 | Data: finish crawl; add trainers, vendors, services, gathering nodes, recipes; bake per-faction Lua | Data file loads in game; size and memory measured |
| 2 | Profile: completed quests, gear, reputation, recipes, bank, hearth, played time | `/rob sync` shows all of section 1 |
| 2b | Event queue + "Ask AI" button + companion reacts to events; playbook v1 | Turn in a quest, click Ask AI, get reasoned advice |
| 3 | Availability engine + arrow on our data | Arrow works with Questie disabled |
| 4 | Map and minimap pins | All available quests pinned, clean style |
| 5 | Tracker + tooltips | Blizzard tracker replaced; tooltips show progress and drops |
| 6 | Class + profession helpers | Trainer reminders, recipe and skill-up guidance, gathering routes |
| 7 | Remove Questie | Checklist in section 6 complete |
| 8 | Learn-as-you-play | Recorded giver, mob and turn-in spots override estimates |
| 9 | Gear, bags and selling advice | Reward picks + upgrade notes per class |

Shared repo (`wow-forever-guide`) gets each phase when the owner says so.
