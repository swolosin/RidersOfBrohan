# Playbook: professions while leveling

Most players level professions alongside questing. The cost of getting it wrong is small but
annoying: a skill stuck at its cap for ten levels, or herbs in every zone they can't pick. Facts
the addon uses are in `RidersOfBrohan/Data/Professions.lua`; `coach_advice` gives this character's
tips, and `profession_plan` / `gathering_spots` give recipes and nodes.

Rank numbers come from Icy Veins' Forever professions overview (one community source, checked
2026-12-12). Blizzard hasn't published them, so say "probably" until the in-game test plan confirms
them.

## Ranks
| Rank | Skill cap | Skill needed | Crafting level | Gathering level (Herbalism, Mining, Skinning) |
|---|---|---|---|---|
| Apprentice | 75 | - | - | - |
| Journeyman | 150 | 50 | 10 | - |
| Expert | 225 | 125 | 20 | 10 |
| Artisan | 300 | 200 | 35 | 25 |

Gathering opening earlier is a Forever change: a level 12 herbalist can already train Expert.

Cooking, Fishing and First Aid past 225 need a book or a quest, not the trainer (the coach names
them). Artisan for those needs level 35.

## When to put a training stop in the plan
- A skill within about 15 points of its cap, and the player meets the next rank's level: add the
  trainer to the route the next time it passes a capital or a town with that trainer
  (`find_npc_service`).
- Below the level: tell them when it opens ("at level 20 you can train Expert") so they don't waste
  materials at the cap.

## Gathering while leveling
- Skinning needs (level - 10) x 10 for mobs up to 20 and level x 5 above. A skinner who falls behind
  can't skin what they kill: tell them to skin everything and some lower beasts.
- Herbalism and Mining: nodes in at-level zones want about 5 x the player's level. Well behind that,
  suggest gathering on the route for a while; the addon's Gathering focus (`/rob herb`, `/rob mine`)
  shows nodes they can pick.
- Two gathering skills pay best while leveling (Skinning with Herbalism or Mining). Crafting pays off
  later; suggest it only if they ask or already have one.
- First Aid is free healing between fights: always worth having.

## Camping
At skill 20 every profession builds a camp object (see `playbook_camping.md`). Mention it the first
time a skill reaches 20.
