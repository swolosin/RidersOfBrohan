# Playbook: camping (WoW: Forever)

Forever added camps: a campfire plus up to 10 objects that players build with their professions.
Sitting at a camp gives an hour of buffs. Sources and confidence are in
`docs/research/2026-12-12_forever_camping_and_leveling.md`; facts the addon uses are in
`RidersOfBrohan/Data/Camping.lua`. `coach_advice` gives this character's camping tips.

## What to tell the player, and when
- **Not unlocked, level 4+:** the quest is The Great Outdoors in their race's starting area. Add it
  to the plan the next time the route passes there; it's short and opens the rest.
- **The campfire:** Cooking 1 builds a Basic Campfire (3 objects). Cooking 90 and a blueprint from
  Lord Serpentis (Wailing Caverns) give 5; Cooking 220 and a blueprint from Slavecrusher Grox
  (Krol'Dok Stronghold) give 10.
- **Their own object:** at skill 20 each profession builds one (Camping 101 quest or the trainer).
  Name it and its buff. If their class already has that buff (a Mage and the Incense Candle, a
  Priest and the First Aid Kit), say that it won't stack.
- **Rested XP:** a Leatherworker's Camp Tent tops rested XP up to 5% of a level. Worth it before a
  long kill session; an inn still fills more while they're logged out.
- **Buffs:** sit for 1 minute; the buffs last an hour; all camp objects share a 1-hour cooldown. So a
  camp is a start-of-session stop, not something to build at every quest hub.
- **Group camps:** casters want a Mana Well, Incense Candle or Faction Banner; melee want a
  Sharpening Wheel, Lodestone or Camp Chair.

## Don't
- Don't invent a "campfire reputation". No source mentions one. If the player asks about it, say no
  source we have describes one and ask what the game calls it.
- Don't promise tier 2 or tier 3 objects without the blueprint's dungeon boss.
- Mining's Lodestone buff and the sleeping-bag chain's rewards come from community guides only: say
  they're unconfirmed.
