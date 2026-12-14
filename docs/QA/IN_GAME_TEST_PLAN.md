# In-game and on-machine test plan

For a person at a Windows PC or a Mac with WoW: Forever, and for the coding agent who reads the
results afterwards. The overall cycle is in `QA_PLAN.md`; this file is the part that needs the game.

Each test has an id, what to do, and what you should see. Tick it, or write what happened instead.
Copy `docs/QA/results/TEMPLATE.md` to a new file first and fill it in as you go.

**Rules while testing:** play normally. The addon never moves, targets, casts or buys for you, and a
test that seems to need that is a bug in this plan.

**Release** marks the tests a release needs (QA_PLAN.md, "Entry and exit"). The others are for
the change you're testing.

## First time? These ten steps (about 20 minutes)

1. Close WoW completely and start it again (new addon files load only at game start). Log in: no error popup.
2. `/rob`: a short "Start here" list. `/rob selftest`: note any FAIL line ("Questie not loaded" is fine).
3. Follow the arrow to one quest, take it, do it, hand it in. Did it ever send you somewhere silly?
4. Type `/rob wrong` at a spot that's empty, then `/rob wrong undo`: the arrow moves on, then comes back.
5. `/rob voice on`, then open and accept a quest: the quest is read, then your task and who takes it back.
6. Cross into a zone or town you haven't been in since: its name and a few lines of lore, once.
7. Visit your class trainer (tick "Unavailable" in its filter), close it, `/rob train`: the spells and cost match the window.
8. Open any flight map, then `/rob flights`: no path you already have is listed as missing.
9. `/rob panel`: the companion window shows, drags and hides.
10. `/rob off`: silence. `/rob on`: back. Then `/rob sync`, and send what you noticed.

The rest of this file is the full list, for a release or for checking one feature.

## 0. Before you start (on the machine)

| Id | Do | Expect |
|---|---|---|
| M1 release | Windows: double-click `Install.cmd`. macOS: right-click `Install.command` > Open (the first time macOS asks). Linux: `./install.sh`. WoW must be closed. | It finds the game's `_forever_` folder by itself and prints "installed" for both addons. On a second run it adds "(kept your current plan)" when you have one. Its last line asks you to restart WoW and tick both Riders of Brohan addons. |
| M2 | `uv run --directory mcp python ../tests/run_all.py` | "All checks passed." (luacheck shows up only if it's installed.) |
| M3 | `uv run --directory mcp python ../tools/install.py --check` | Reports the WoW folder, both addons present, no changes made. |
| M4 release | Start the companion launcher for your system (`Start Companion.cmd`, `Start Companion.command`, `start-companion.sh`). | A window that says it's watching for `/rob plan`. macOS: no "unidentified developer" block after the first right-click > Open. |
| M5 | Note the client build: log in, then the WoW launcher's version, or `/rob selftest` (S2). | Write it in the results file. Our TOC says Interface 16001 (builds 71091-71309 when this plan was written). |

## 1. Smoke (every release, every client patch)

| Id | Do | Expect |
|---|---|---|
| S1 release | Log in with addons enabled. | No Lua error popup. `/rob` prints the short "Start here" list; `/rob help` prints every command, including `/rob camp` and `/rob prof`. |
| S2 release | `/rob selftest` | Every line `ok`, or a reason you can explain (Questie and Auctionator lines are fine to fail if you don't use them). New lines: **mob levels data** says thousands of NPCs and "Young Wolf = 1-1"; **camping** shows unlocked true or false and a tip count; **profession coach** shows a tip count. |
| S3 release | `/rob sync` (reloads the UI), then on the machine `python -I tools/read_state.py` (needs lupa, or run it with `uv run --directory mcp python -I ../tools/read_state.py`). | JSON with your character, `selftest`, and an empty or explainable `errors` list. Attach the `errors` part to the results file if it's not empty. |
| S4 | Enter combat (fight anything) for 30 seconds with the arrow showing. | No error, no "action blocked" message, the arrow keeps pointing. |
| S5 | Enter a dungeon or a battleground and leave again. | No Lua error inside (the client gives no map position in most instances, so the arrow may hide). It points again once you're outside. |
| S6 release | With Cooking learned (any skill under 90), carry a Small Spider Leg or a Small Egg and a grey item. Open a vendor with `/rob auto on`. | The grey is sold. The leg or egg stays, and chat says "Kept, not sold: ... (Cooking: <recipe> (skill N))". |
| S7 release | Carry an item a quest in your log needs (for example scales for a "collect 25" quest), then open a vendor. | It isn't sold, and the kept line says "<quest> needs it". |
| S8 | Talk to an NPC who takes a repeatable hand-in (cloth, scales, tokens) for a quest that is NOT in your log. | Nothing is handed in. Chat says "<quest> isn't in your quest log (a repeatable hand-in?), so I left it to you." A quest that IS in your log still turns in by itself. |
| S9 | A white item the plan marks vendor (`sell_plan`) that the auction house pays more for (needs Auctionator or TSM prices). | It's kept, with "the auction house pays about X more". Anything not worth the trip is still sold. |

## 2. Mob levels (after a re-bake, and once per release on each faction)

Our mob levels come from EverlookDB where it had them and from QuestieDB (Classic numbers) otherwise.
Forever may have retuned some. Target each mob and compare its level with the addon's.

| Id | Do | Expect |
|---|---|---|
| L1 release | Alliance, Westfall: target a Fleshripper, a Young Goretusk and a Defias Pillager. Hover the arrow's note or run `/rob next` while on Westfall Stew (38). | The level the note gives ("Fleshripper, level 13-14") matches the target frame. Write down any that differ, with the mob name and its real level. |
| L2 release | Horde, The Barrens: target a Zhevra Runner, Zhevra Charger and Zhevra Courser. | Same comparison. The data says 13-14, 17-18 and 20-21. |
| L3 | Any zone: target 5 more mobs that quests send you to, including one elite (gold dragon on the portrait). | Levels match; the elite is called a group quest by the guide (R4). |
| L4 | A Forever-only zone or quest (Zephras Isle, Riverglades, Shen'dralas, Mount Hyjal, or a new quest in an old zone): follow the arrow to a quest mob whose note says "about level N". | The real level is within about 3 of N. Write down the mob, its real level and the N the note gave: these feed the next data fix. |

## 3. Routing (the camp that fits your level, not the one 5 levels higher)

| Id | Do | Expect |
|---|---|---|
| R1 release | Alliance level 12-14 with Westfall Stew (38) in the log. Stand at Sentinel Hill. | The arrow goes to a camp of mobs at or near your level (Fleshripper, Young Goretusk), not to the level 30+ mobs that also drop the meat. The note names the mob and says "your level" or "easy". |
| R2 release | Horde level 13 with The Zhevra (845). | The arrow goes to Zhevra Runners (13-14), not Coursers (20-21). Level up past 17 (or test on a higher character): it moves to the Chargers once they're the better fit. |
| R3 | Pick up a quest 4+ levels above you (any). | The guide calls it "later" and says "come back at level N" (N = quest level minus 2). It isn't the arrow's target. |
| R4 | Have a quest whose targets are elites, at its level. | The guide calls it a group quest. 3+ levels above the quest's level, it treats it as soloable again. |
| R5 | Have a dungeon quest in the log (any instance quest). | The guide calls it a group/dungeon quest and doesn't point at it. `/rob dungeons` lists the dungeon. |
| R6 | Alliance level 14: ask your AI app (MCP connected) which zones to quest in; it uses `recommend_zones`. Horde level 14: same. | Alliance gets Westfall, Loch Modan or Darkshore near the top; Horde gets no Alliance zones. |

| R7 | Fill your quest log to 2 slots from full, with one gray quest in it. Accept one more. | One line: "Quest log N/M. Worth dropping: <the gray quest> (...)". `/rob log` lists more, gray first. Nothing is abandoned for you. Write down M (the log size the client reports). |
| R8 | Walk within about 250 yards of a flight master you've never talked to (a new character's first town). | One line: "Flight master <name> is N yd <direction> and you don't have this flight path yet". Talk to them, open the map, walk off and back: no second line. `/rob flights` counts it. |
| R9 | On a character that already knows several flight paths (made before this version), open any flight map, then `/rob flights`. | The count includes the paths you already had, not only the one you're standing at. If it doesn't, the flight map's node states differ from retail's (0/1/2): write down what `/rob flights` says. |
| R10 | A character that has never opened a flight map since this version: walk past a flight master, then `/rob flights`. Then open any flight map and walk past one you really don't have. | No flight-master line before the map was opened; `/rob flights` says "Open any flight map on this continent once". After opening one: the line comes only for a path you don't have, and only on that continent (the other continent stays quiet until you open a map there). Write down what `state`/`isUndiscovered` look like for a known path and an unknown one (UNCONFIRMED: without isUndiscovered, state 2 counts as unknown). `/rob selftest` "quest log and flight paths" shows the log size: write it down (UNCONFIRMED: Forever's cap or the engine's 35). |
| R11 | Open your bank, close it, type `/played`, then `/rob sync` and ask the AI what's in your bank and how long you've played. | The AI names bank items and the played time. Nothing extra appeared in chat before you typed `/played` yourself. UNCONFIRMED: the bank tab container IDs (if the bank shows empty to the AI, note it). |
| R12 release | With the arrow on a quest objective (any kill or collect quest with two or more camps), type `/rob wrong camp empty`. | One chat line: "Marked wrong: the objective spot of <quest> (<zone> x, y) - the arrow moves on. /rob wrong undo reverts it." The arrow now points at another camp (not the same one within about 40 yards). `/rob wrong list` shows it with the note and today's date. |
| R13 | `/rob wrong undo`, then `/rob wrong` again, then `/rob sync`, and ask your AI for `wrong_spots` (or run `read_state.py`). | Undo puts the first camp back. After the sync the AI lists the report: quest, kind objective, zone, x, y, how far you stood from it, addon version. `quest_spots` for that quest lists that camp last with reported_wrong. |
| R14 | Point the arrow at a turn-in (finish a quest) or a quest giver (a pickup), type `/rob wrong`. Log in an alt of the same faction near the same quest. | The turn-in or giver moves to another spawn of that NPC if our data has one; if not, the turn-in says "Return to the quest giver" with no arrow and the pickup is no longer offered. The alt sees the same (reports are account-wide). UNCONFIRMED: the map size the client gives (`/dump RidersOfBrohan.WrongSpots.MapSize(1436)` for Westfall) - write the two numbers down; nil means reports fall back to 1.2% of the map = 40 yards. |
| R15 | On an AI plan step, `/rob wrong step is wrong`. Then `/rob wrong clear`. | The plan moves to the next step at once; undo would bring the step back. `/rob wrong clear` says how many it cleared. A manual `/rob way` target or a route "Travel to" goal says "Nothing to mark". |
| T1 | Set your hearthstone at an innkeeper, then `/rob sync` (or `/dump RidersOfBrohan.char.bind`). | `bind` has the inn's name, a map and x/y at the innkeeper, how = innkeeper. UNCONFIRMED: that Forever sends `HEARTHSTONE_BOUND`; if bind is empty, write it down. |
| T2 | Hearth somewhere (any inn), wait 10 seconds after you arrive, `/dump RidersOfBrohan.char.bind`. | how = hearth and x/y where you landed. Seen working 2026-12-13 (build 71346, spell 8690). |
| T3 release | Point the arrow at something across the zone or 2 zones away (`/rob way Redridge Mountains 30 60` from Stormwind with flight paths known), then `/rob travel`. | "Travel to ...": yards away, "Fastest: ..." and the other ways with rough times. With the hearthstone on cooldown it says "ready in N min" and doesn't pick it. A target on another continent says no boat times, only the hearthstone; with no timed way it says why (no Hearthstone, inn not placed, inn on another continent, or on cooldown). One line came by itself when the target was set (if a flight or hearth saved 2+ minutes); `/rob travel off` stops it. |
| T4 (UNCONFIRMED) | Ride your mount for a few seconds (not on a flight), then `/rob selftest`. | The "travel planner" line says ground speed above 7 yd/s with "(mount seen)": 60% mount about 11.2, 100% about 14. If it stays 7.0 while mounted, Forever's `GetUnitSpeed` differs: write down what it shows. |
| T5 (UNCONFIRMED) | Time one flight with a stopwatch, from pressing the destination to landing, and note the two flight masters. | Write down the seconds. The planner assumes 32 yd/s over the straight line x 1.25 plus 30 s; the result decides `L.TRAVEL.fly`. |

## 3b. Quest prerequisites (data spot-check, 2026-12-12)

| Id | Do | Expect |
|---|---|---|
| D1 release | Horde 20+, finish only one of the Ashenvale Hunt breadcrumbs (235, 742 or 6382). Go to Splintertree Post. | The guide offers The Ashenvale Hunt (6383). Before this fix it never did. |
| D2 | Have one of those breadcrumbs in your log. | The guide stops offering the other two (you can only take one). Tell us if the game actually lets you take a second. |
| D3 | Alliance in Swamp of Sorrows: finish Draenethyst Crystals (1389). | Only after that, the guide offers The Visiting Mage (93464). If the game offers it earlier, report it. |
| D4 | Finish The Great Outdoors in one starting area, then visit another starting area's camping trainer. | That area's Camping 101 quests are offered too (the game says "finish one of"). |

## 3c. Data integrity (sweep and chest-spot repair, 2026-12-12)

| Id | Do | Expect |
|---|---|---|
| D-INT-1 | Horde shaman 40+, at Pyrewood or wherever "With Wind Beneath Your Wings" (79365) starts. | Our data says required level 100, so the guide never offers it (UNCONFIRMED). Write down the level the game asks for: it goes into Fixes.lua. |
| D-INT-2 | With Herbalism, Dun Morogh, Coldridge Valley: show gathering spots on the map (`/rob map herbs on`). Then any starting zone. | No Silverleaf or Earthroot pin by the campfire chest at 26,51 (those spots were chest spawns). The pins left sit on herbs; write down any that never have one. |
| D-INT-3 | Horde, Mulgore: Gathering Leather (768) in the log. | The arrow sends you to mobs that drop Light Leather, never to a chest. Same for a cloth donation quest (A Donation of Wool, 7791/7792/7802). |
| D-INT-4 | Dwarf shaman level 4: Call of Earth (94375). | The giver arrow points in Dun Morogh (our spot). Write down the giver's name: our data names the Durotar NPC (5891), which Forever may have copied for dwarves (UNCONFIRMED). |
| D-INT-5 | Take a kill quest whose id is above 9665 (MCP quest_details shows new_in_forever), mouse over a target mob. A Classic kill quest too. | The Forever quest's tooltip line ends in "(new in Forever)"; the Classic one has no mark. Off while Questie is loaded (Questie draws these lines). |

## 4. Fewer trips to town (batching and follow-ups)

| Id | Do | Expect |
|---|---|---|
| B1 release | In a quest hub, pick up one quest whose work is out of town, but leave a second quest from the same hub that's done at the same camp. Walk toward the door. | Before you leave, a line: "Before you head out, pick up <quest> from <NPC> ... it's done at the same place as <first quest>", and the arrow points at that giver first. Once you're at the camp it doesn't ask again. |
| B2 | Note the distance it asks you to walk back for the pickup. | Within about 200 yards. If it sends you much further, or never triggers in a hub where it should, write the hub name and both quests: the thresholds (`Guide.BATCH_GIVER`, `Guide.BATCH_TRIP`) were set from map maths, not tested in game. |
| B3 release | Turn in a quest whose next part is done at the same place (Northshire: Investigate Echo Ridge (15) then Skirmish at Echo Ridge (21); Tirisfal: Rude Awakening (363) then The Mindless Ones (364)). | At the turn-in the guide says the next part sends you back where you just were, so you know to take it now. |
| B4 | Completionist on (`/rob completionist on`, the default). Stand in a hub with several at-level quests. | Short at-level quests in this area are kept ("part of finishing this area"). `/rob completionist off`: only the best XP ones are kept. |

## 5. Camping (Forever's new system)

Facts are from Blizzard's article (news 24301516) and warcrafttavern; see
`docs/research/2026-12-12_forever_camping_and_leveling.md`. There is no "campfire reputation" in any
source; if you find one in game, write down exactly what the game calls it.

| Id | Do | Expect |
|---|---|---|
| C1 release | A level 3 character: `/rob camp`. | Nothing about camping yet (unlock needs level 4). |
| C2 release | Level 4-6, camping not unlocked: `/rob camp`. | It names The Great Outdoors and where to get it (your race's starting area). Check that the NPC and place are right. |
| C3 | After The Great Outdoors: `/rob camp` with Cooking learned. | "Your campfire: Basic Campfire (3 camp objects ...)". At Cooking 60-89 it also names the Journeyman Campfire and Lord Serpentis (Wailing Caverns). |
| C4 | A profession at skill 20+ (any of the ten): `/rob camp`. | It names that profession's camp object, its buff and materials, and Camping 101 or the trainer. Build the object: does the game's buff match the text? If your class has the buff it doesn't stack with (for example a Mage and the Incense Candle), it says so. |
| C5 | Sit at a camp for a minute. | You get the other objects' buffs for an hour (game behavior; note if it differs). |
| C6 | Leatherworking 20+, rested XP under 5% of a level: `/rob camp`. | It suggests the Camp Tent. Put it up and sit: does rested XP rise to 5% of a level? Write the before and after numbers. |
| C7 | Level 14-30: `/rob camp`. | It mentions the sleeping bag chain ("... and that note you found", quests 79007 Horde / 79008 Alliance). Check the quest exists for your faction. |
| C8 | Level up or gain a profession point to 20. | One short chat line about the new camping option, once, not every login. |

## 6. Professions

Ranks and trainer levels come from one community source (Icy Veins' Forever overview): crafting
Journeyman 150 at level 10, Expert 225 at 20, Artisan 300 at 35; gathering (Herbalism, Mining,
Skinning) Journeyman at any level, Expert at 10, Artisan at 25. They're UNCONFIRMED: this section
confirms them. P9 is the one most likely to differ.

| Id | Do | Expect |
|---|---|---|
| P1 release | `/rob prof` on a character with professions. | One line per useful tip. No tip for a profession that's nowhere near its cap. |
| P2 release | A profession within 15 points of its cap, character below the next rank's level. | "it can't go past N until level L, when you can learn <rank>". Visit the trainer: does the trainer agree on the level? |
| P3 | Same, at or above that level. | "Train <rank> <profession> at your trainer". For Cooking, Fishing or First Aid at 225, it names the book or quest instead. Check that the vendor or quest giver it names exists on Forever. |
| P4 | Skinning well below your level (for example 60 at level 24). | It says what skill your level's mobs need (24 needs 120). Try skinning an at-level beast: does the game agree? |
| P5 | Herbalism or Mining far below 5 x your level. | It suggests gathering on your route and Gathering focus (`/rob herb` or `/rob mine`). |
| P6 | One or zero primary professions at level 5+. | It says how many slots are free and suggests a gathering pair. |
| P7 | Get a skill point that reaches a cap. | One chat line, once per cap. |
| P8 | `/rob selftest`, "professions" line. | Says which API the client has (`GetSkillLineInfo` or `GetProfessions`) and lists your skills with rank/max. Write the API name in the results: it decides how the coach reads skills. |
| P9 | A gatherer at level 10-19 near Herbalism, Mining or Skinning 125+, then at 25-34 near 200+. Visit that trainer. | The trainer offers Expert from level 10 and Artisan from level 25 (the coach says the same). If the trainer asks for 20 or 35, write it down: that's the Classic rule and the data needs changing. |
| P10 | Open each crafting profession's window once, then `/rob recipes <profession>` and `/rob sync`. | Before opening: "Open your <profession> window once so I know your recipes". After: recipes you know say "you know it" (UNCONFIRMED: the window's recipe IDs equal our data's spell IDs; if a recipe you know isn't marked, write its name). |
| P11 | Herbalism or Mining: `/rob selftest`, line "gathering spells known", then gather a node. | It lists the gathering spell IDs you know (one per rank). If it says none is known, write down the spell name the game shows in your spellbook: Forever's IDs differ. The node shows up in `/rob herb` / `/rob mine` afterwards. |

## 7. Class quests and pacing

Milestone levels and rewards (`RidersOfBrohan/Data/ClassMilestones.lua`) are matched to quest names
in the baked Forever data and checked against two community guides. They're UNCONFIRMED until this
section passes. Three Forever-only class quests (Mage "Research Access", Paladin "Seeking the Kor Gem"
and "A Strange Artifact") have no reward in any source we could read: write down what they give.
Druid Cat Form at 20 comes from "The Great Cat Spirit" in Forever, not the trainer.

| Id | Do | Expect |
|---|---|---|
| K1 release | A level 8-9 Warlock, Hunter or Druid: `/rob class`. | "At level 10: <pet / Tame Beast / Bear Form> from a class quest". |
| K2 release | Same class at 10 or more, quest not taken: `/rob class`. | "Class quest (level 10): ..." with the quest's name, the giver and where. Go there: is the giver right, and is the quest offered? |
| K3 | Take the quest, then `/rob class` again. | That milestone is gone from the list. |
| K4 | Level up past a milestone level without taking it. | One chat line about it after the level-up, once per level. |
| K5 | A Shaman at 4, 10, 20 and 30 (or any class at its milestone levels). | The level in the coach matches the level the game offers the quest at. Write down any that differ. |
| K6 | Any of the three Forever-only class quests above, and a Druid's Cat Form chain at 20. | Write down what it rewards; it feeds `Data/ClassMilestones.lua`. |
| K7 | A Mage at 20: `/rob class`. | The pace line says Teleport trains at 20. Check at your trainer. |

## 7b. Companion window

| Id | Do | Expect |
|---|---|---|
| W1 release | Log in. | The Riders of Brohan window is on the right of the screen. Guide lines appear there, not in chat. |
| W2 | Drag its title bar somewhere else, `/reload`. | It stays where you put it. `/rob panel reset` then `/reload` puts it back. |
| W3 | Click a section title (Now, Here, Quest story, Bags, Upgrades). | The section folds and stays folded after `/reload`. |
| W4 | `/rob panel` twice. | Hidden (guide lines go back to chat), then shown. `/rob panel chat on`: lines in both. |
| W5 | Walk into Loch Modan's Stonewrought Dam, or any capital. | "Here" shows a line of lore about the place. Write down any that read wrong. |
| W6 | Loot a Small Egg or a spider part with no Cooking. | "Bags" says what it's for (a quest, or "learn Cooking: cooked food gives 5% more kill XP"). |
| W7 | A priest, mage or warlock around level 13 with a starter wand. | "Upgrades" names a better wand, where it comes from, and whether going out of your way for it pays. A warrior sees no wand advice. |
| W8 | Track a faction in the reputation window. | "Here" shows your standing and how far to the next one. |

## 7c. Quest voice and journal

The voice uses the game's text-to-speech (the voices Windows or macOS gives the client). `/rob selftest`
line "text to speech" says whether this client has it and which call works: write that line in the results.

| Id | Do | Expect |
|---|---|---|
| V1 release | `/rob voice test`. | You hear a short line. If not, `/rob selftest` and copy the "text to speech" line. On Windows, check Settings > Time & language > Speech has a voice. |
| V2 release | `/rob voice on`, talk to a quest giver and open a quest. | It reads the quest's title, then its text. Close the window without accepting: it stops. |
| V3 release | Open a quest that's part of a chain (The Night Watch in Duskwood, the Northshire chain) and accept it. | After the text, as you walk off: "Your task: ...", "This is part N of M in its chain. Before this ...", "Hand it in to ...". Check the part numbers against Wowhead. |
| V4 | Finish a quest's objectives. | One line: "<quest> is done. Take it back to <NPC>." |
| V5 | Hand in a quest. | It reads the completion text. |
| V5a release | `/rob voice voices`. Then open a quest from a female quest giver and one from a male quest giver (any zone). | The list marks voices (male) / (female); write down the names it shows and any it doesn't mark. The title is in the narrator's voice; the female giver's text in a female voice, the male giver's in a male voice. `/rob voice test` plays narrator, then male, then female. |
| V5b | `/rob voice male <n>`, `/rob voice female <n>`, `/rob voice narrator <n>` from that list, then `/rob voice acted off`. | Each pick sticks (`/rob voice` prints narrator and quest-giver voices). Acted off: everything in the narrator's voice. `/rob voice female 0` goes back to picking by name. |
| V6 | `/rob voice voices`, `/rob voice narrator 2`, `/rob voice speed 3`, `/rob voice volume 50`. | The voice, speed and volume change. `/rob voice stop` stops it at once. |
| V7 | `/rob story` after accepting a chain quest. | The chain line, the goal, "How you got here:" with the earlier quests and a line of their text. The window's "Quest story" section shows the same. |
| V8 | With Forever TTS (VoiceOver) or SpeakStone also enabled: open and accept a quest. | You hear the quest text once (theirs), then our chain lines. Write down the folder name of the voice addon you have (`/rob selftest` line "text to speech" names it if we noticed it). |
| V9 | `/rob voice off`. | Silence. The journal still fills (`/rob story` still works). |
| V9a | Voice on: fly or walk into a zone or town you haven't heard about yet. Leave and come back. | Its name and lore, once, after whatever is being read. Not in a fight or on a flight. `/rob voice lore off` stops it. |
| V9b | Voice on: `/rob ask tell me about the Night Watch`, wait for the notification, `/reload`. | The answer is printed and read aloud ("Your AI says: ..."). |
| V9c | Ask your AI for a plan (it can add lore per quest), `/reload`, voice on, accept a quest from the plan. | One or two sentences of lore first, then your task. `/rob story` shows them too. |
| V10 | Voice on: open a quest, and while it reads, open another quest (or close and reopen). | The new quest is read from its title; no line of it is skipped. |
| V11 | Voice on, ideally on a laggy connection: open a quest and accept it at once. | The reading carries on after the window closes; declining a quest still stops it (within about 1.5 s). |

## 7d. Other addons' chores and busy camps

`Modules/Clash.lua` reads other addons' saved settings to tell whether they do our chores too. The
option names come from their public source and are UNCONFIRMED on the builds Forever players run:
write down what `/rob selftest` line "other automation addons" says for each addon you have.

| Id | Do | Expect |
|---|---|---|
| O1 release | Leatrix Plus with "Automate quests" ticked and our `/rob autoquest on`. Log in (or `/reload`) and wait 10 seconds. | One chat line: "Other addons do the same chores as ours (quest turn-in: Leatrix Plus ...)" naming `/rob autoquest off`. Untick theirs, `/reload`: no line. |
| O2 | Leatrix Plus "Sell junk automatically" on, our `/rob autosell on`. `/rob clash`. | The line lists vendor selling: Leatrix Plus and `/rob autosell off`. Open a vendor once: write down whether both sold (any "item is locked" or missing-item errors). |
| O3 | Questie with Auto Complete on (Questie options > Auto), or AutoTurnIn / RestedXP if you use them. `/rob clash`. | The addon is named for quest turn-in without "(maybe)". With their option off it isn't named. If it says "(maybe)" or "(settings not readable)" in `/rob selftest`, write down the addon's version: its option name differs from the one we read. |
| O4 | Zygor or Guidelime loaded. `/rob clash`. | Named as "(maybe)" for quest turn-in (we can't read their settings). Write down whether they really auto turn in, and where the option is. |
| O5 | None of those addons, or our `/rob auto off`. `/rob clash`. | "No other addon is doing our quest or vendor chores." Nothing printed at login. |
| Y1 release | A kill or collect quest as the arrow's goal, at a camp where other players take every spawn. Stay within about 150 yards of the arrow's spot for 8 minutes without getting a kill or loot that counts. | One line: "No progress on <quest> for 8 minutes: the camp looks busy. Try your next step and come back (/rob skip parks it for 5 minutes)." Only once for that quest this session. `/rob skip` sends the arrow elsewhere. |
| Y2 | Same camp, but get a count every few minutes, or walk away and come back. | No line while counts go up; time spent away from the camp doesn't count. Write down if 8 minutes feels too short or too long on a busy layer (`Crowded.WAIT`, UNCONFIRMED). |
| Y3 | `/rob busy off`, repeat Y1. | No line. `/rob busy on` brings it back. |

## 7e. Grouping (party coach, `Modules/Party.lua`; new file, so restart the game once)

Needs a friend. The coach's facts: quest items drop per player while kills count for the party (Icy
Veins, 4 Oct 2026, beta; that kills are shared is standard WoW, UNCONFIRMED for Forever), and dungeon
kills give the party no XP when a member is more than 12 levels above the mob (Blizzard, 14 Nov 2026;
"more than 12" vs "12 or more" UNCONFIRMED).

| Id | Do | Expect |
|---|---|---|
| G1 release | Join a party. | Within a few seconds one guide line: kill objectives count for everyone, quest items drop per player, favour kill quests. Someone else joining or leaving doesn't repeat it; after `/reload` it comes once more. |
| G2 | A party member more than 10 levels from you (above or below). | A second line naming the gap and "only mobs of level N or higher count" in dungeons. Exactly 10 apart: no such line. |
| G3 | `/rob party` solo, in a party, and after converting to a raid. | "You're solo", then "Party of N, levels ...", then "Raid of N" with the same advice lines. |
| G4 release | Grouped: `/rob sync`, then `python tools/read_state.py` (or ask your AI for `get_character`). | `party` has size (counting you), raid true/false, each other member's level and class token, `level_gap`, and a note. No names anywhere in it. |
| G5 (UNCONFIRMED) | Both take the same kill quest and the same collect quest; kill the mobs together. | Write down: does one kill count for both of you? Does each quest item go to one player only? It decides whether the coach and the AI's kill-quest preference stay. |
| G6 (UNCONFIRMED) | In a dungeon with a member 12 levels above a mob, then 13 above. | Write down whether anyone got XP at 12 and at 13. `Party.DUNGEON_TRIVIAL` is 12 ("more than 12"). |

## 7f. Class training budget (`Modules/Trainer.lua`; new file, so restart the game once)

Read-only: the addon reads the trainer window you open and never buys. `GetTrainerServiceInfo`'s order
(name, "available" / "unavailable" / "used", icon, level, rank, category) comes from Blizzard's own trainer
window on Forever (build 71346). UNCONFIRMED until this section passes: that an unknown trainer's service skill lines equal your spellbook tab names, Riding's skill
line ID (762), and the rough per-level estimate used before your first visit (Classic numbers).

| Id | Do | Expect |
|---|---|---|
| TR1 release | Open your class trainer (tick "Unavailable" in its filter so later spells show), close it, then `/rob train`. | "Training (from your class trainer's list, 0 min ago at level N)", "Trainable now: K spells, about X" matching the window's total for spells you can learn now, "Level N+1/N+2: ..." for the next training levels with their costs, your gold, the riding line, and the nearest trainer of your class (not a weapon master, not the other faction's). Nothing was bought. |
| TR2 | Open a profession trainer (First Aid, Cooking, any), then `/rob train`. | Still the class trainer's numbers (or the "no visit yet" guess): the profession list was not taken. `/rob selftest` "trainer api" says the last visit's level count. |
| TR3 | Untick "Unavailable" in the trainer filter, reopen the trainer, `/rob train`. | A line saying later levels are guesses and how to see them; next levels say "rough Classic guess". |
| TR4 | Level up on a level your trainer list has spells for (or, with no visit yet, an even level). | One chat line a few seconds after the level-up: "New spells at your trainer (K spells): about X." and "Your Y covers it" or "Z short". Odd level with nothing listed: no line. Compare X with the trainer window. |
| TR5 | With less than twice the cost of your next training in your bags, open the auction house. Then buy something cheap that takes you below it. | One line at most per visit: "Keep about X for training ..." on opening, or "Training ... buy only what you need here." after the purchase. Nothing is blocked. With plenty of gold: no line. |
| TR6 | `/rob sync`, then ask your AI "can I afford training?" (or `read_state.py`). | `get_character` → `training` has the same now / next costs, `short_now`, `short_next` and the riding goal; `coach_advice` → `training` has the `/rob train` lines. `/rob selftest` "trainer api": write down the trainer type number and the riding skill (nil before riding, 75 after Apprentice). |
| TR7 (UNCONFIRMED) | Compare the costs in the window at several levels with `Trainer.ESTIMATE` in `Modules/Trainer.lua` (and note whether any class gets spells on odd levels). | Write the real per-level totals in the results file: they replace the estimate table. |
| TR8 | Buy every spell your class trainer offers (with "Unavailable" ticked), close it, `/rob train`. | "Nothing new to train right now." and the next levels; never "a rough Classic guess until you open your class trainer". |
| TR9 | With "Unavailable" unticked, visit the trainer, gain two levels without going back, then `/rob train`. | The now line counts those levels: "Level(s) N-M spells: about X (a rough Classic guess: your trainer's list showed nothing past level K)", plus any unbought spells from the list. Not "Nothing new". |
| TR10 (UNCONFIRMED) | `/rob selftest`, "trainer api" line, before and after learning Apprentice Riding. | The riding skill reads a number (0 or nil before, 75 after). If it says nil after learning, skill line 762 is wrong on Forever: `/rob train`'s riding line then says it couldn't read your Riding skill. Write the real number down. |
| TR11 | Inside an instance (no map position), `/rob train`. | "A <Class> trainer: ..." (not "Nearest"), one on your continent when the game knows it. |

## 7g. Performance (`/rob perf`, the caches, SavedVariables caps)

Compare with the addon disabled (AddOns list, untick both Riders of Brohan addons) where a row asks.
The profiler is session only: `/reload` turns it off. Its times include nested calls, so module totals
can add up to more than the real time. UNCONFIRMED until this section passes: the stack format the
profiler reads module names from (handlers show as the bare event name when it can't tell), and that
the cached camp choice (kept until you move 40 yards) never sends you somewhere visibly worse.

| Id | Do | Expect |
|---|---|---|
| PF1 | `/rob perf` before turning it on. | "Profiler off", plus "Quest data addon loaded in N ms at login". Write N down (a few hundred ms at most on a normal PC). |
| PF2 | `/rob perf on`, quest 10 minutes (a kill quest with looting, a turn-in, a zone change), then `/rob perf`. | A module list and a handler list. The busiest handler's average stays under ~2 ms, and the total ms/s in the first line stays under ~1. Write down the top three lines. |
| PF3 | With the profiler on, stand still at a camp for 2 minutes, then `/rob perf`. | `tick` grows by about one call every 2 seconds, but its time barely moves (it rests while you stand still), and `recompute` grows by only a few calls. |
| PF4 | `/rob perf on`, `/rob selftest`. Then `/rob perf off`, `/rob selftest` again. | The first report has a "profiler" line with the summary; the second has none. After `off`, `/rob perf` still shows the old numbers until `/rob perf reset`. |
| PF5 | Framerate: in a busy town and at a quest camp, watch the FPS (Ctrl+R or Game Menu > Options > Display) for 30 s with the addons on, then off (untick, restart). | No visible difference (within 1-2 FPS). Note both numbers. |
| PF6 | Memory: `/run UpdateAddOnMemoryUsage() print(GetAddOnMemoryUsage("RidersOfBrohan"))` twice, 60 s apart while running around with the arrow up (and once for `RidersOfBrohan_Data`). | The guide's number (KB) climbs slowly between garbage collections, not by megabytes a minute; the data addon's stays flat. Write down all three numbers. |
| PF7 | Long session: after 2+ hours of play, log out and look at the size of `WTF\Account\<account>\SavedVariables\RidersOfBrohan.lua` and the per-character `RidersOfBrohan.lua`. | The character file stays well under 1 MB; the account file grows only with gathered nodes (300 per map at most). A login after that has no longer loading screen than before. |
| PF8 | Fight a pack while a quest completes (loot fills bags). | The arrow still switches to the turn-in. No hitch when combat ends (the character snapshot waits for combat to end). |

## 7h. A new character's first minutes, and /rob off (from the end-to-end session, 2026-12-12)

| Id | Do | Expect |
|---|---|---|
| E1 release | Make a new level 1 character and log in with the guide window shown (the default). | One welcome line in chat that says tips show in the guide window and names `/rob help`. In the window, "New quest nearby: ..." comes before "<NPC> should be right here", and turning in a quest and picking up the next from the same NPC names that NPC once. |
| E2 | Level from 2 to 5 in the starting zone, with no money and no trainer visit yet. | "Level 2! 1-12: ..." once (the route note shows again only when the route moves on, at 13). No "New spell ranks are probably waiting"; on even levels one trainer line that ends "You have no money yet." An Orc warrior is told about Simple Parchment as a class quest, not Vile Familiars. |
| E3 release | `/rob off`, then gain a level, change zone, open a vendor with grey items, learn a new rank at the trainer that's on your bars. Then `/rob on` and change zone. | While off: nothing in chat or the window but "Disabled.", greys aren't sold, the bar keeps the old rank. After `/rob on` and the zone change, the bar shows the new rank ("Updated 1 bar slot(s)..."). |
| E4 | `/rob arrow reset` | The arrow goes back above your character where a fresh install puts it, not lower. |

## 8. Companion and AI (on the machine)

| Id | Do | Expect |
|---|---|---|
| A1 release | `/rob plan`, wait for the companion's notice, `/reload`. | A new plan; the arrow follows it. No quest in it is 4+ levels above you, a dungeon or an elite group quest (unless you asked). |
| A2 | Ask your AI app (with the MCP server connected) "where should I do Westfall Stew at level 13?" | It calls `quest_spots` and names an at-level camp with the mob's level. |
| A3 | Ask "which zones should I quest in?" | It calls `recommend_zones`; the zones fit your faction and level. |
| A5 | Accept a few quests of one chain, `/rob sync`, then ask your AI "why am I on this quest chain, how did we get here?" (or `/rob ask` the same). | It calls `quest_story` and tells the chain as a story, using the quest text you read in game. |
| A4 | A local model (Ollama or llama.cpp) as the companion's AI: `--test-ai`, then `/rob plan`. | A plan that groups quests done at the same place. |
| A6 | The installer with `--ai` (`Install.cmd --ai`, `./Install.command --ai`, `./install.sh --ai`), then `--connect <your app>` for each AI app you have; restart the app. | `--ai` lists your apps; after connecting, the app shows the `wow-forever-guide` tools and "check my Riders of Brohan setup" makes it call `system_info`, which lists the app as connected. The app's other settings are unchanged. |
| A7 (UNCONFIRMED backends) | For each of Codex, Gemini CLI and Grok Build you're signed in to: `wow-forever-guide-companion --backend <codex/gemini/grok> --force --once`. | A new plan written and a notice, no API key asked for. If it fails, paste the companion window's last lines into `docs/QA/results/`. |
| A8 | In your connected AI app ask: "where is Mankrik?", "what drops Linen Cloth in Forever?", "best rare trinkets I can use at 40?" and "any recent Forever hotfix to the Deadmines?" | First two: it calls `search_forever_db` (then `npc_info` / `item_sources`) and gives a spot with the source. Third: `everlook_query`. Fourth: its own web search, with Wowhead `/forever/` or a Forever news page as the source, not a Classic Era page. |
| A9 | After `--connect`, look for the skill: Claude Code `/skills` (or `~/.claude/skills/wow-forever-guide`), Codex `~/.agents/skills`, Gemini `~/.gemini/skills`. Then ask a WoW Forever question without naming the addon. | The skill folder is there and the app uses it (it names WoW Forever and our tools). `--disconnect` removes it. |
| A10 | After T1 (inn placed) and with a few flight paths known: `/rob sync`, then ask your AI "how do I get to <a quest's camp two zones away> fastest?" | It calls `travel_plan` and names the same fastest way as `/rob travel` with the arrow on that spot (flight masters, or the hearthstone with its cooldown), and says the times are estimates. |
| A13 | `/rob sync`, then in your connected AI app start a new chat with "what should I do now?" | It calls `answer_context` once (not `get_character` plus several lookups) and names your next step with a place (zone and x, y) from your quest log or a quest nearby. |
| A13a (UNCONFIRMED) | Grok Bot with "Execution on this computer" on Ask every time: the prompt in SETUP.md section 2. | It asks to run `Guide Tool.cmd`, then names your level, zone and quests. Write down what it asked for and anything it couldn't do. |
| A14 | Ask with a typo or no apostrophe: "where do I get linnen cloth?", "where's morladim?", "horde flight master in ashenvale", "how do I get to shadowfang keep?" | One `lookup` call each. Linen: mobs with drop chance and camp. Mor'Ladim: the Duskwood elite. Flight master: Ashenvale wind rider masters only. Shadowfang Keep: says the entrance is in Silverpine Forest (UNCONFIRMED for Forever) and gives no made-up coordinates. Check one place in game. |
| A15 | Ask "should I sell <an item in your bags>?" for a quest item and for a cloth you don't use. | It calls `item_info`: keep for the quest item or a reagent of your profession, sell for the other, with the AH price if TSM is installed. |

## 9. Every platform

Run S1-S3 and M1/M4 on each system you have. Note anything specific:

| Id | Do | Expect |
|---|---|---|
| X1 release | Windows 10/11. | M1-M4 and S1-S3 pass. |
| X2 release | macOS (Apple silicon or Intel). | M1-M4 and S1-S3 pass; launchers open after right-click > Open. |
| X3 | Linux with Wine, Lutris, Steam/Proton or Bottles. | The installer finds WoW inside the prefix. |
| X4 | A non-English client (if you have one). | No errors. Profession and camping tips stay quiet (they read English skill names); routing still works. |
| X5 | A non-English client with Herbalism or Mining: gather a few nodes, finish a kill objective of a quest. | Nodes are recorded (gathering spells match by ID), and the map pins and arrow drop a kill objective once it's done. |

## Reporting

Fill in the results file and commit it on a branch, or paste it to Claude Code with the output of
`read_state.py`. For each failure give: the test id, what you did, what you saw, your level, class,
faction and zone, and a screenshot if the screen shows it (macOS: Cmd+Shift+4; in game: Print Screen,
saved in the game's `Screenshots` folder).
