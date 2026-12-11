# ElvUI study: skins (design notes, no code copied)

Source: local ElvUI v16.01 (Forever), Game/Shared/Skins (118 files) + Modules/Skins (toolkit).

## Toolkit ideas to rebuild (our own code)
- Metatable-injected frame API: SetTemplate (1px solid fill+edge, Default/Transparent/ClassColor),
  CreateBackdrop (child one level below), StripTextures (clear/kill/alpha0, recurse Inset/NineSlice),
  SetInside/SetOutside (pixel-scaled), StyleButton (hover white 30%, pushed gold 30%), font registry.
- Registry of templated frames + fonts so colour/media changes repaint everything.
- Widget handlers: frame/portrait frame, button (hide ~45 named art regions, accent border on hover,
  idempotent), close button (custom X), arrows (one texture rotated by name), old + Trim scroll bars,
  tabs (re-centre text after Blizzard re-anchors; guard against loops), large side tabs (Forever),
  edit box, dropdown, checkbox (hook Set*Texture), radio, status bars, icon crop (~8%),
  item button, Forever icon-mask removal, quality border -> 1px coloured backdrop border.
- Overlay button over protected buttons instead of touching them.
- Load system: callbacks for existing frames + queue keyed by addon name, one ADDON_LOADED handler
  registered at file load. Forever: most core frames live in load-on-demand Blizzard_UIPanels_Game.
- Taint rules: only hooksecurefunc/HookScript; idempotent handlers; alpha 0 instead of Hide where
  Blizzard calls SetShown; skip secure buttons in combat; check IsForbidden + secret values;
  ClearAllPoints instead of reading secret anchor points; skin recycled ScrollBox rows via Update hooks.

## Forever specifics
Character frame is two-pane with large side tabs + scroll-box stats + separate Blizzard_Statistics;
own talent frame template (PlayerSpells) with TabSystem spec tabs; professions book with side tabs
(2 primary + 3 secondary panels); bank with side page tabs + bag-slot purchase (no TabSystem);
LFG/PVP redesign with side tabs; mail uses method hooks; world map tracking dropdowns; item icon mask.

## Style
Backdrop 0.1 solid; transparent 0.06 @ 0.8; black 1px border; accent = class colour on hover borders,
scroll thumbs, close X; PT Sans Narrow 12 + Expressway numbers; parchment removed (white text on dark);
all Blizzard art stripped; quality = 1px coloured border; whole-pixel spacing.

## First 15 frames
popups/menus, tooltip, character, bags, quest log+dialog, gossip, merchant, loot, spellbook+talents,
world map, mail, trainer+professions, trade+taxi, friends/LFG/who, settings+Edit Mode dialogs; then AH, bank.
