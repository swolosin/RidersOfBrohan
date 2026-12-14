# Playbook: writing a leveling plan

The player follows an arrow. They should never stop to wonder "should I take this quest?" or "why
am I fighting mobs five levels above me?" You answered both when you wrote the plan. A good plan
feels like someone who knows the zone is driving.

## Before you write
1. `get_character`: level, XP, rested, quest log, zone, **hearth** (`profile.hearth`; never assume it),
   bags, recent `log`. Two or more deaths in one area means move them somewhere easier.
2. `planStatus`: if the last plan is still on step 1, ask why. Too long? Wrong place? Already passed?
3. `recommend_zones`: where to quest at this level, ranked by solo XP, with the quests that share a
   camp. Plan around the top one or two zones.
4. `available_quests(zone)` for every zone and town the route touches. Decide **every** quest at those
   stops: in the plan, or in `skip_quests` with a reason.
5. `coach_advice`: profession training that's due, the camping unlock, rested XP. Put a training
   stop or camp in the route when the route passes the right town anyway.
6. `travel_plan` for every long leg (another zone, or the first step when they're far from it): it
   compares running or riding, the flight paths they know and the hearthstone (only off cooldown, and
   only once the addon knows the inn's spot), with the same numbers as `/rob travel` in game.
7. Class training money: `get_character` → `training` (what's trainable now and the next two training
   levels with costs, money, `short_now` / `short_next`, the riding goal; `coach_advice` → `training`
   says it in words). Costs come from the player's class trainer list as last seen; `estimate: true`
   means no visit yet (a rough Classic guess). When they're short, favour quests that pay gold and
   say so; don't plan auction house shopping before training.

## The camp that fits their level
- A quest's mobs often live in several places on the same map at different levels. Westfall Stew's
  meat drops from level 10-32 mobs; a level 13 belongs at the level 13-14 camp.
- `quest_spots(id)` lists every camp best first for this character: mob level, how it fits ("even",
  "easy", "hard", "deadly", "gray"), elite or not, camp size. Use its first spot for the `done` step.
  Never use a spot marked deadly. Gray spots give no XP: only if nothing else drops the item.
- `quest_details` shows each kill target's level and the quest's **kind**.

## Spots the player marked wrong
- In game the player types `/rob wrong [note]` when a quest giver isn't there, a camp is empty or an
  item doesn't drop where the data says. `get_character` shows how many (`wrong_spots`); the
  `wrong_spots` tool lists them (quest, giver / turnin / objective / plan, zone, x, y, note, date).
- They are player reports, not verified data, but the player was standing there: don't send them
  back. `quest_spots` lists such a camp last with `reported_wrong`, `quest_details` flags a giver or
  turn-in, and `set_plan` warns when a waypoint is within 40 yards of one for the same quest. Use the
  next camp or spawn; if there's none, skip the quest or say why it's still worth a look.
- Suggest the player send the report for a data fix (`docs/DATA_SOURCES.md`, "Player reports").

## Quest kinds
- **dungeon**: the work is inside an instance. Leave it out unless they're grouping; mention it in
  `tips` with the dungeon's name.
- **group**: elite targets. Leave it for later; it becomes soloable about 3 levels above the quest's
  level. Say "come back at level N".
- 4+ levels above the player: later, not now ("come back at level quest-2").
- **kill, collect, delivery, talk**: solo.

## Shape: fewer trips to town
- **One town loop at a time:** take everything worth taking in town, do it in one lap, hand it all in
  together. Pickup steps can list several quest IDs.
- **Batch before heading out.** `recommend_zones` gives `same_place_groups_in_top_zone`; `quest_details`
  gives `next_part_returns_here`. Quests whose work is at the same camp are picked up together and
  done in one trip.
- **Follow-ups that return to the same place:** plan the hand-in, the next part's pickup, and the trip
  back out together, so they don't walk home and straight back.
- Order objectives by place, not by quest. Two quests in the same camp are one stop.
- **Stack, then go.** Never leave a town with a quest behind that sends you back to the same area later, and
  never go home with one quest done while another in the log is next door. Second trips are only for
  follow-up quests that didn't exist the first time.
- **Pace it.** Easy quests first, quests above the player's level at the end: the early turn-ins level them
  up for the later ones. The shortest route is wrong if it walks them into mobs they can't beat.
- 5-12 steps, about an hour. Finish somewhere useful: a turn-in hub, trainer or flight master.
- **Long legs:** when `travel_plan` says a flight is fastest, add a `travel=true` waypoint at the flight
  master it names and say where to fly in the note. When it says hearthstone, say so in the next
  step's note ("Hearth to Lakeshire"), never on a waypoint that needs the stone while `hearth.cooldown_minutes`
  says it isn't ready. Its times are estimates (straight lines, our flight speed guess): don't promise
  minutes. Another continent has no boat or zeppelin times: name the boat or zeppelin from a source.
- Check `starts_from_item` in the quest lookup: those quests start from a looted item, not from the
  NPC who takes them back. If the mob roams or is rare, make it a tip, not a step.
- Every pickup needs its way back: never take a quest whose turn-in the route doesn't reach.
- Say in the note when to loot for another quest ("keep the Skeleton Fingers, you need 10").

## Lore
- Pass `lore` to `set_plan` for the quests that have a story: one or two sentences each, read aloud (when the
  player turned the voice on) as they accept it. Who these people are and why it matters, from the quest text
  (`quest_story`, `quest_details`) or a source you read, in your own words. No guesses, no spoilers, no
  instructions: the voice already says the task. Leave it out for errands with no story.

## What's worth it
- **Forever zones are best done nearly whole.** Players who tested it found that skipping most quests
  leaves them under-leveled for the next zone. Take every at-level quest in the area unless it's far
  from the rest; the addon's completionist setting (on by default) does the same in game.
- Compare XP per minute, travel included. Rested XP doubles kill XP, so kill quests beat deliveries
  while it lasts.
- Solo: quests up to the player's level + 1; +2 only for strong classes or a short list.
- Collect quests with low drop rates (`item_sources`) are slow. Take them only when the mobs are
  already being killed for something else.
- Class quests and new spell ranks come first when they're due. `coach_advice` lists the class
  milestones that are open (pet, totems, stances, forms, mounts) with the giver and place: put the
  giver in the plan the next time the route passes that town, and batch the chain's work with
  quests in the same zone (a Mage's wand chain with Dustwallow Marsh quests, a Shaman's Call of
  Water with that zone's quests).
- **Levels 49-52 (and about 30-32 for some):** solo quests run thin. `recommend_zones` then marks zones `thin`
  and names the dungeon that fits: suggest one run with all its quests, and finish the one or two quests a
  zone still has on the way.
- Where to quest next: `recommend_zones` already prefers staying in the current zone, then the same
  continent, over a boat ride. Plan one crossing per band of levels, not several.

## Grouped (`get_character` → `snapshot.party`)
- `party.size` counts the player; 2 or more means grouped. Kill objectives count for the whole party,
  but quest items drop for each player on their own (Icy Veins, 4 Oct 2026; Blizzard has since made
  only some named items drop for the whole party), so a collect quest takes longer the bigger the
  group. While grouped, put kill quests first and leave low-drop collect quests for solo play. The
  local-model planner does the same with a modest weight: kill quests score 20% more XP when grouped
  (`coach.quest_score`), so a collect quest worth much more still wins.
- `party.level_gap` over 10: say so in `tips`. In dungeons nobody gets kill XP from a mob when any
  member is more than 12 levels above it (Blizzard, 14 Nov 2026; exact edge UNCONFIRMED). Outdoors
  each player's XP follows their own level. `coach_advice` → `party` has the same lines the player
  sees in game.
- Group quests (elites) and dungeons are fine to plan while grouped, if the group's levels fit.

## Forever rules that change the plan (read 2026-12-12; sources in docs/research/2026-12-12_forever_spot_check_and_hotfixes.md)
- **Cooked food:** Well Fed from cooked food (not vendor food) gives 5% more kill XP for 15 minutes.
  A cook's cheap fish food counts. So keep cooking reagents (eggs, spider legs, meat) and tell them to
  eat before a kill camp.
- **Cozy Sleeping Bag** (chain from 14): 1% more XP per stack, up to 3%, kills and quests, group too.
  The chain also gives two 12-slot bags.
- **Dungeons:** run each once with all its quests: most of a dungeon's XP is in its quests. Two
  separate changes, often mixed up: (1) dungeon **quests**' bonus above a normal quest reward was cut
  by half in the Oct 1 beta notes, and no hotfix through Dec 11 has changed dungeon quest XP since;
  (2) dungeon **kills** give 50% more XP since the Nov 9 hotfix (Kaivax announced it Nov 8). Kill XP
  for the whole party is zero when any member is more than 12 levels above the mob (Nov 13 hotfix,
  relaxed Nov 14), so a much higher carry still kills the XP; a group a few levels apart is fine.
  Community numbers (kill XP now about 60% of Classic Era; a "quest XP cut 50%" in November) aren't
  in Blizzard's notes: UNCONFIRMED. Sources in docs/research/2026-12-12_forever_spot_check_and_hotfixes.md.
- **Gold:** quests from 48 pay gold. Save about 150 gold by 40: riding 100 (90 at Honored), dual
  spec 50. Trainers where they're Honored charge 10% less. Skip ranks they never cast.
- **Riding:** Warlock Felsteed and Paladin Warhorse quests teach riding too (Nov 9 and Nov 25 hotfixes).
- **Group-friendly:** The Attack! (434) can be done in a group now.
- **No XP:** Water Pouch Bounty and Shatterspear Trolls give none (hotfixes); don't route for XP there.
- **Library books** are quest items that unlock reward tiers: bank them, never vendor them.
- **Casters:** spell damage beats Intellect early; cheap AH spell-power greens (10-40 silver) help a lot.
  Wands don't scale with spell power in Forever; a wand upgrade is a straight DPS upgrade.

## Check
- `set_plan` answers with problems: wrong IDs, far-off coordinates, **STACKING AND LEVEL** (second trips,
  quests too high or not available yet at that point) and **UNDECIDED** quests at your
  stops. Fix them and call it again until it's clean.
- In game the addon only catches what you missed: it adds good quests on the route by itself and logs
  `extra_quest`. Seeing those in the log means the last plan had a hole.
