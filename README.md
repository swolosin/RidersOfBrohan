# Riders of Brohan

**An AI leveling coach for World of Warcraft: Forever.** An arrow over your head, a plan written for
your character, and an AI that studies how you play and works out the fastest way to 60.

Plug in the AI you already pay for, signed in with your normal subscription (no API keys): Claude
(Desktop or Code), ChatGPT desktop / Codex, Gemini CLI, Grok Build, Grok Bot, GitHub Copilot, Cursor, or a
**free model running on your own PC** with LM Studio, Ollama or llama.cpp.
Works on **Windows, macOS and Linux**.

> ### The deal
> This is supposed to be **fun**. Use AI with it, on it, to change it, to make it yours.
> Fork it, break it, rebuild it better, and send the good stuff back.
> Every quest you play, every fix you send and every idea you share makes it smarter for the next rider.
> Let's ride this thing into the future together, and have a blast doing it.
>
> No "don't you dare look inside" here. It's GPL-3.0: free to use, study, change and share, forever.
> Your AI is welcome to read every line. That's the point.

---

## What it does

| | |
|---|---|
| **Arrow + plan** | An arrow above your character walks you through your plan step by step: pick up, kill, loot, hand in, travel. Steps finish themselves when the quest says so. |
| **Your AI writes the plan** | Type `/rob sync`. Your AI reads your level, quests, bags, talents and zone, checks real Forever quest data, and writes the fastest next steps. `/reload` and go. |
| **Hands-off companion** | Optional app that runs next to the game. Finish a plan and a fresh one shows up a minute later. |
| **Any brain** | Claude, ChatGPT / Codex, Gemini, Grok, Copilot, Cursor or a local model, each with its own sign-in. The installer connects the ones it finds. Local models only choose and order quests; every coordinate comes from our quest data, so a small model can't send you into a lake. |
| **The camp at your level** | Many quests' mobs live in several camps on the same map at different levels. The arrow picks the one that fits you (a level 13 on Westfall Stew gets the boars and vultures at its level, not the level 30 mobs that drop the same meat) and says the mob's level. |
| **Fewer trips to town** | Before you walk out, it reminds you to pick up the other quests done at the same camp. At a turn-in, it tells you when the next part sends you straight back. |
| **Knows a group quest when it sees one** | Elite and dungeon quests are called what they are and left for later ("come back at level 18") instead of getting you killed. |
| **Quest log and flight paths** | When your quest log is nearly full it says so once and names the quests worth dropping (it never abandons anything). Walk past a flight master whose path you don't have and it tells you to grab it (after you've opened a flight map once on that continent, so it knows the paths you already have). `/rob log`, `/rob flights`. |
| **Travel planner** | When the arrow's next target is far away (about 1,500 yards or more), one line says the fastest sensible way there if it saves at least 2 minutes: run or ride straight there, a flight path you know, or your hearthstone (only when it's off cooldown, and only once it knows where your inn is). `/rob travel` shows every option with rough times; the times are estimates (`docs/ARCHITECTURE.md`, "Travel planner"). |
| **Camping, Forever's new system** | `/rob camp`: how to unlock camping, your campfire, the camp object your profession can build and its buff, and when a Camp Tent tops up your rested XP. |
| **Profession coach** | `/rob prof`: when to train the next rank, when a gathering skill has fallen behind your level, free profession slots. |
| **Class coach** | `/rob class`: the class quests worth the trip (your pet, totems, stances, forms, mounts), where they start, and short class pacing tips. |
| **Training budget** | Reads your class trainer's list when you open it (never buys). On level-up: "New spells at your trainer: about X" and whether your gold covers it; at the auction house one gentle note when buying could leave too little for training. `/rob train`: now, next two levels, gold, shortfall, the riding goal, nearest trainer. Before your first visit the costs are a rough Classic guess. |
| **Party coach** | `/rob party`, and once per session when you group: kills count for the whole party but quest items drop per player, so favour kill quests while grouped; a warning when someone is more than 10 levels from you (dungeon kills give no XP when a member is more than 12 levels above the mob). The AI sees the party too and ranks kill quests a little higher when you're grouped. |
| **Companion window** | A small window you can drag anywhere: the guide's notes (instead of chat), lore for the zone or town you're in, what the things in your bags are for ("keep it, a quest needs it", "learn Cooking: cooked food gives 5% more kill XP"), your next wand and when the detour for a better one pays, and free upgrades like bigger bags. `/rob panel`. |
| **Quests read aloud** | `/rob voice on`: when you open a quest, the game's own text-to-speech reads it, the quest giver's words in a voice that fits them (a woman's voice for a woman) and the rest in a narrator voice you pick. The first time you enter a zone or town it tells its story, your AI's answers to `/rob ask` are read out after the `/reload`, and your AI can add a line of lore to each quest in its plan. When you accept and walk off, it tells you your task, where the quest sits in its chain ("part 2 of 3, before this you did The Night Watch") and who takes it back; when you're done, where to hand it in. Off by default. |
| **A quest journal your AI can read** | Every quest you open, accept and hand in is kept with its text. `/rob story` shows the chain and how you got here; ask your AI "why am I doing this?" and it tells the story with the lore (`quest_story`). |
| **No quest homework** | The plan already decided which quests are worth it. If it missed a good one on your way, it quietly joins the route. No pop-ups, no asking. |
| **A map that isn't a mess** | Map modes: **focus** (only your plan), **nearby**, or **all**. Your AI can switch them for you. |
| **The NPC is the truth** | If a quest giver turns out not to have the quest, the arrow says so once and moves on. Quests that start from a dropped item are never sent to an NPC. |
| **Wrong spot? Say so** | `/rob wrong` when the quest giver isn't there, the camp is empty or the item doesn't drop: the spot is marked for all your characters, the arrow moves to the next camp, and your AI sees the reports (`wrong_spots`). `/rob wrong undo` takes it back. |
| **New in Forever** | Quests Classic Era doesn't have say "(new in Forever)" on the quest tooltip line, and your AI sees `new_in_forever` on them. "Changed in Forever" has no offline signal, so it isn't tagged. |
| **Checks its own speed** | `/rob perf on` times the addon's own work per module and event handler; `/rob perf` shows the busiest. Off by default and costs nothing when off. |
| **Auction house maths** | At the auction house, a short list shows what beats the vendor after the 5% cut, and what your quests still need. Click an item and the sell window is filled in: amount and price, matched to the cheapest listing. You press Create Auction. (Needs TradeSkillMaster or Auctionator for prices.) |
| **Gathering** | Herb and ore hotspots for your skill level on the map; every node you gather is remembered. |
| **Your own quest database** | Every Forever quest, NPC, trainer, vendor, herb and ore spot and recipe, built in. No Questie needed. `/rob find innkeeper`, `/rob recipes`. |
| **Chores, the allowed way** | Once *you* open the window: accept/turn in quests, sell junk, repair, swap new spell ranks onto your bars. It never sells what a quest in your log needs, an item that starts a quest, a reagent your professions will want in the next 100 skill points, or something the auction house pays more for, and it only hands in quests that are in your log (repeatable hand-ins are left to you). Hold Shift to do it yourself. |
| **Plays nice with other addons** | At login it checks whether Questie, Leatrix Plus, AutoTurnIn, RestedXP, Zygor or Guidelime also accept, turn in, sell or repair for you, and if two addons would do the same chore it says so once, with the command to switch ours off (`/rob clash` to check again). It never changes their settings. |
| **Busy camp? Move on** | Forever's layers are crowded. If your kill or loot counts haven't moved for 8 minutes while you're at the camp, it says the camp looks busy and offers `/rob skip` so you can do your next step and come back. `/rob busy off` to silence it. |

**Your AI can look things up.** It searches the Forever data by name (any quest, NPC, item, recipe or
zone), asks EverlookDB and Blizzard's API, and uses your AI app's web search for Wowhead comments, guides
and hotfix news. It checks a page is about Forever, not Classic or retail, and says where each fact came
from.

It never presses keys, moves you, targets, casts, or buys or posts on the auction house. It can fill in a
form; the click is always yours. No botting, ever.

## Get started

1. **Download** this repo (green **Code** button → **Download ZIP**, or `git clone`) and unzip it anywhere
   outside the game folder.
2. **Install.** With WoW closed, run `Install.cmd` on Windows, `Install.command` on macOS (right-click → Open
   the first time; on macOS Sequoia and later: System Settings > Privacy & Security > Open Anyway, or
   `bash Install.command` in Terminal) or `./install.sh` on Linux. It finds WoW, installs the addons and offers to connect
   the AI apps on your computer (run it again with `--connect all` any time).
3. **Play.** Start WoW, type `/rob`, then `/rob sync` and ask your AI to *"plan my session"*.

Full steps for every system and AI app: **[SETUP.md](SETUP.md)**.

**First time playing with it?** Ten quick steps that show you everything:
[docs/QA/IN_GAME_TEST_PLAN.md](docs/QA/IN_GAME_TEST_PLAN.md). Tell us what felt wrong.

## Talk to your AI while you play

| How | What you do |
|---|---|
| **In its own app** | Type `/rob sync` in game, then just ask: "what next?", "what do I do with this?", "why am I on this quest?" |
| **From inside the game** | With **Start Companion** running: `/rob ask <question>`, wait for the notification, `/reload`. The answer is in chat, and read aloud with `/rob voice on`. |
| **An app that can't connect to your PC, but can run commands on it** (Grok Bot) | `Guide Tool.cmd` gives it the same tools as commands. See [SETUP.md](SETUP.md), section 2. |
Want an AI to do the setup for you? Point Claude Code, Codex, Gemini CLI, Grok Build, Cursor or similar at this repo and say
*"set this up for me"*. **[AGENTS.md](AGENTS.md)** tells it how.

## Use a model on your own PC

Free, private, no account. With [Ollama](https://ollama.com):

```
ollama pull qwen3:8b
uv run --directory mcp wow-forever-guide-companion --backend ollama --model qwen3:8b --save
```

With llama.cpp: `llama-server -m your-model.gguf -c 8192 --jinja`, then `--backend llamacpp --save`.
With LM Studio or another OpenAI-style server: `--backend local --url http://localhost:1234 --save`.

Check it with `--test-ai`, then use **Start Companion** as usual. `/rob plan` and `/rob ask` work the same way.
The model shares your graphics card with the game: around 8B fits a 12 GB card, go smaller if the game stutters.
Local support is new and bigger AIs still write smarter routes, so tell us which models work well for you.

## How it works

```
 You play ──/rob sync──▶ game saves your state ──▶ AI reads it (MCP tools)
    ▲                                                    │
    └──── /reload ◀── arrow follows the new plan ◀── AI writes your plan
```

- **Two addons:** `RidersOfBrohan` (guide) and `RidersOfBrohan_Data` (Forever quest data). Keep whatever
  interface you like: ElvUI, Blizzard's, anything.
- **MCP server** (`mcp/`): the bridge any MCP-capable AI uses to read your character and write your plan:
  quest data, XP, NPC services, profession plans, gathering spots, map focus. Most questions take one
  offline call: `answer_context` to start, `lookup` for anything by name (typos fine). Full tool list
  below.
- **Companion** (`Start Companion`): runs the AI in the background with whichever app you're signed in
  to: Claude Code, Codex (ChatGPT plan), Gemini CLI, Grok Build, a local model (Ollama, llama.cpp,
  LM Studio), or an OpenAI API key as a last resort.

WoW addons can't touch the internet, so the game and the AI only talk through saved files. That's
Blizzard's design, and it keeps your account safe.

## MCP tools

What your AI can call. Offline unless marked online.

| Tool | What it does |
|---|---|
| `answer_context` | one call to start: level, XP and rested, zone and position, quest log with where to go, quests nearby, nearest inn / flight master / repair, best zones, alerts |
| `lookup` | any quest, NPC, item, recipe, zone, dungeon or service by name (typos fine), with its facts in the same call |
| `item_info` | items by id or name: who drops them, herb or ore zones, vendors, what uses them, keep or sell |
| `zone_info` | a zone at a glance: quest levels, best quests by XP for your level, flight masters, inns |
| `list_characters` | characters with synced data on this PC, newest first |
| `get_character` | the synced state: level, XP, rested, zone, quests with XP, professions, bags, spells, talents, party, training, recent events, addon errors |
| `get_plan`, `set_plan` | read or write the arrow's plan; you `/reload` after a write |
| `set_bars` | propose bar placements and macros; nothing changes until you type `/rob bars yes` |
| `set_focus` | map mode, gathering spots and whether the addon may add quests (keeps the plan; `/reload`) |
| `available_quests` | quests you can pick up now (faction, class, race, level, prerequisites done) |
| `quest_details` | giver, turn-in, objectives, mob camps, XP, `new_in_forever` (takes names too) |
| `quest_spots` | every place to work on a quest, best first for your level |
| `quest_story` | why you're on a chain and how you got here, from your quest journal |
| `quest_history` | your quest journal, newest first |
| `wrong_spots` | spots you marked with `/rob wrong` |
| `coach_advice` | what `/rob camp`, `/rob prof`, `/rob class`, `/rob party` and `/rob train` would tell you now |
| `recommend_zones` | where to quest now: zones ranked by solo quest XP at your level |
| `travel_plan` | fastest way to a zone x/y or a quest: run or ride, known flight paths, hearthstone (same planner as `/rob travel`) |
| `find_npc_service` | nearest NPCs for a service: "herbalism trainer", "innkeeper", "flight master"... |
| `profession_plan` | what to craft next to level a profession, with reagents and where to learn recipes |
| `gathering_spots` | best herb or ore areas in a zone for your skill |
| `get_quest_xp`, `best_xp_quests` | real Forever quest XP and level; highest-XP quests in a level range |
| `search_forever_db` | plain list of name matches with ids in the Forever data |
| `get_prices` | auction prices (needs TradeSkillMaster and its desktop app) |
| `screenshot_game` | a picture of the WoW window only (Windows); on macOS/Linux the newest in-game screenshot |
| `system_info` | which system this is, where WoW is, whether the addons are installed, which AI apps are connected |
| `list_research`, `read_research` | saved Forever notes and playbooks: routes, walkthroughs, class notes |
| `source_links` | the Wowhead Forever and EverlookDB pages for an id, to read or cite |
| `how_to_research` | which sources to trust, when to search the web, how to tell a page is about Forever |
| `everlook_search`, `everlook_query` | online: EverlookDB's Forever search and lists ("rare trinkets by item level") |
| `quest_locations`, `npc_info`, `item_sources` | online: where quest NPCs, mobs and drops are (EverlookDB) |
| `blizzard_quests`, `blizzard_zone_quests` | online: Blizzard's official Forever quest data by id, or every quest Blizzard lists for a zone |

## Commands

**Start here:** `/rob next` (what now), `/rob skip` (not this one), `/rob wrong` (nobody there), `/rob voice on`
(quests and lore read aloud), `/rob ask <question>` (your AI), `/rob off` (silence). The rest is extra.

| Command | What it does |
|---|---|
| `/rob`, `/rob help` | the few commands you need, every command |
| `/rob sync` | save your state for your AI (also runs `/rob selftest`; reloads UI) |
| `/rob plan` | ask the companion for a new plan (syncs; `/reload` when it's ready) |
| `/rob ask <question>` | ask your AI; the answer appears after the next `/reload` |
| `/rob questing on\|off` | questing mode: off hides the arrow and the guidance; on re-syncs and finds your place in the plan |
| `/rob next`, `/rob skip` | repeat the current step, skip it for 5 minutes |
| `/rob wrong [note]` | the arrow's spot is wrong (quest giver not there, empty camp, item doesn't drop): marks it for all your characters and the arrow moves to the next spot; your AI sees the reports. `/rob wrong undo` reverts the last one, `list` shows them, `clear` empties |
| `/rob level`, `/rob herb`, `/rob mine` | leveling mode, herbalism or mining mode |
| `/rob way [zone] x y [title]`, `/rob clear` | point the arrow anywhere, clear it |
| `/rob map focus\|nearby\|all\|ai` | how busy the map is (`ai`: let your AI choose) |
| `/rob map herbs on\|off` | herb and ore hotspots on the map |
| `/rob extras on\|off\|ai` | quietly add good quests that are on your way |
| `/rob find <what>` | nearest trainer, vendor, flight master, innkeeper... |
| `/rob recipes [profession]` | what to craft next: recipes you know first, reagents you carry, how many you can make, where to learn the rest (open your profession window once so it knows your recipes) |
| `/rob quests` | your quest log ranked by XP |
| `/rob cleanup` / `/rob cleanup yes` | list / abandon quests that aren't on your plan |
| `/rob ranks [on\|off]` | put the newest spell ranks on your bars now; on/off for doing it by itself |
| `/rob bars` / `/rob bars yes` | preview the AI's bar and macro plan (empty slots only) / apply it |
| `/rob auto on\|off` | all chores at once: quest turn-in, selling, repair, spell ranks (hold Shift at an NPC to do it yourself) |
| `/rob autoquest on\|off`, `/rob autoaccept on\|off`, `/rob autosell on\|off`, `/rob autorepair on\|off` | one chore at a time: turn-in, accept, sell greys and the plan's vendor items, repair |
| `/rob clash` | other addons doing the same chores as ours (quest accept / turn-in, selling, repair) and how to switch ours off |
| `/rob busy on\|off` | the "camp looks busy" reminder when a kill or collect quest shows no progress for 8 minutes |
| `/rob route`, `/rob dungeons` | leveling route and dungeons for your level |
| `/rob camp` | camping: unlock quest, your campfire and camp objects, rested XP |
| `/rob log` | quest log space and which quests are worth dropping (gray, too high, dungeon) |
| `/rob flights [on\|off]` | flight masters you haven't talked to in this zone, hearthstone and its cooldown; on/off for the "you're passing one" reminder |
| `/rob travel [on\|off]` | fastest way to the arrow's target: run or ride, a flight path you know, or your hearthstone; on/off for the one-line tip when a new target is far |
| `/rob prof` | professions: training due, skills behind your level, free slots |
| `/rob class` | class quests worth the trip and where they start, class pacing tips |
| `/rob train` | class training: what's trainable now and the next two training levels, their cost, your gold and shortfall, the riding savings goal, the nearest class trainer |
| `/rob party` | what grouping changes: shared kills, per-player quest drops, level gaps and XP |
| `/rob completionist on\|off` | take every at-level quest in your area (on, the default) or only the best XP |
| `/rob ah` | what's worth selling (at the auction house the list opens by itself; click an item and the form is filled in) |
| `/rob panel [on\|off\|chat on\|chat off\|reset]` | the companion window: show/hide, also print in chat, move it back |
| `/rob tracker on\|off`, `/rob pins on\|off` | our quest tracker, our map pins |
| `/rob voice on\|off\|test\|stop` | read quests aloud (`/rob voice voices`, `narrator <n>`, `male <n>`, `female <n>`, `acted on\|off`, `speed <-10..10>`, `volume <0..100>`, `read open\|read accept`, `chain on\|off`, `done on\|off`, `lore on\|off`) |
| `/rob story [questID]` | the quest's chain and how you got here, from your quest journal |
| `/rob arrow lock\|unlock\|reset\|hide\|show\|scale <n>` | the arrow: lock it (shift-drag to move when unlocked), reset, hide, size 0.4 to 3 |
| `/rob chat on\|off`, `/rob banner on\|off`, `/rob pin on\|off` | chat coaching, the banner, Blizzard's own map pin |
| `/rob on`, `/rob off` | switch the whole guide on or off |
| `/rob status` | mode, whether Questie and Auctionator are ready, the current goal |
| `/rob selftest` | check everything works |
| `/rob perf on\|off\|reset` | time the addon's own work (off by default, no cost when off); `/rob perf` shows the busiest modules and handlers |
| `/rob debug` | toggle debug output |

## Make it better

Seriously: use AI to hack on this. Open the repo in your favorite AI coding tool and go.
**[CONTRIBUTING.md](CONTRIBUTING.md)** has the (short) ground rules, and
**[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)** explains how the pieces fit.

```
uv run --directory mcp python ../tests/run_all.py     # all checks: lint + every test suite
```

The same checks run on Windows, macOS and Linux for every push. Testing in the game itself follows
**[docs/QA/IN_GAME_TEST_PLAN.md](docs/QA/IN_GAME_TEST_PLAN.md)**; the whole QA cycle is in
**[docs/QA/QA_PLAN.md](docs/QA/QA_PLAN.md)**.

## Credits

Quest, NPC, item and recipe data comes from **[EverlookDB](https://everlookdb.com)**, which combines the
WoW Forever client and Blizzard's Game Data API, EG Link (CC BY 4.0), classic-db / CMaNGOS (GPL-3.0),
AllTheThings (MIT) and its players' sightings. Mob levels also come from **[QuestieDB](https://github.com/Questie/QuestieDB)**
(GPL-3.0). See [RidersOfBrohan_Data/NOTICE.md](RidersOfBrohan_Data/NOTICE.md).

Fan project; not affiliated with Blizzard Entertainment. World of Warcraft is a trademark of Blizzard
Entertainment, Inc.

## License

[GPL-3.0](LICENSE). Free to use, study, change and share, as long as what you share stays free too.
