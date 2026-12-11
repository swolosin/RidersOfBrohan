# Playbook: setting up the player's UI (RidersOfBrohan UI)

Tools: `ui_presets`, `ui_schema`, `get_ui`, `get_character`, `set_ui`.

1. **Learn the player**: `get_character(include_bars=True)` gives class, level, spec/talents,
   keybinds and bars; `get_ui()` gives the current layout and their own changes. Ask (or read
   from the conversation) what they do: questing solo, dungeons as healer/tank/DPS, PvP.
2. **Pick the layout** (`ui_presets`):
   - heals in groups -> HEALER (big group frames bottom-centre, dispellable debuffs, HoT marks)
   - tanks -> TANK (threat colours with off-tank awareness, big interrupt cast bar)
   - mage / warlock / caster priest, shaman, druid -> CASTER
   - hunter -> RANGED; warrior, rogue, melee paladin/shaman/druid -> MELEE
   - hybrids: choose what they do in groups; solo levelling is fine on the DPS layout.
3. **Adjust only what has a reason**: screen size (from the snapshot), the player's words
   ("bigger text", "move raid frames left"), accessibility. Never change things they didn't ask
   about just because you prefer them. Keep their keybind logic (e.g. side mouse buttons = heals).
4. **Propose with `set_ui`**: one-line `why`, one short note per change. Then tell the player:
   `/reload`, `/robui setup` to preview, `/robui setup yes` to apply, `/robui reset` to undo.
5. **Never** apply anything yourself, never touch other addons' settings, and don't propose
   changes in the middle of combat-heavy content (it applies only out of combat anyway).

Frame keys for movers: player, target, targettarget, focus, pet, party, raid, playerCastbar,
targetCastbar, actionbars, buffs (more as modules are added; `ui_presets` lists those in use).
