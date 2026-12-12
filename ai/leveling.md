# Playbook: writing a leveling plan

The player follows an arrow. They should never stop to wonder "should I take this quest?" - you
answered that when you wrote the plan. A good plan feels like someone who knows the zone is driving.

## Before you write
1. `get_character`: level, XP, rested, quest log, zone, **hearth** (`profile.hearth` - never assume it),
   bags, recent `log`. Look at deaths: two or more in one area means move them somewhere easier.
2. `planStatus`: if the last plan is still on step 1, ask why. Too long? Wrong place? Already passed?
3. `available_quests(zone)` for every zone and town the route touches. Decide **every** quest at those
   stops: in the plan, or in `skip_quests` with a reason.

## Shape
- **One town loop at a time:** take everything worth taking in town, do it in one lap, hand it all in
  together. Pickup steps can list several quest IDs.
- Order objectives by place, not by quest. Two quests in the same camp are one stop.
- 5-12 steps, about an hour. Finish somewhere useful: a turn-in hub, trainer or flight master.
- Check `starts_from_item` in the quest lookup: those quests start from a looted item, not from the
  NPC who takes them back. If the mob roams or is rare, make it a tip, not a step.
- Every pickup needs its way back: never take a quest whose turn-in the route doesn't reach.
- Say in the note when to loot for another quest ("keep the Skeleton Fingers, you need 10").

## What's worth it
- Compare XP per minute, travel included. Rested XP doubles kill XP, so kill quests beat deliveries
  while it lasts.
- Solo: quests up to the player's level + 1; +2 only for strong classes or a short list. No elites or
  dungeon quests without a group (mention them in `tips`).
- Collect quests with low drop rates (`item_sources`) are slow. Take them only when the mobs are
  already being killed for something else.
- Class quests and new spell ranks come first when they're due.

## Check
- `set_plan` answers with problems: wrong IDs, far-off coordinates, and **UNDECIDED** quests at your
  stops. Fix them and call it again until it's clean.
- In game the addon only catches what you missed: it adds good quests on the route by itself and logs
  `extra_quest`. Seeing those in the log means the last plan had a hole.
