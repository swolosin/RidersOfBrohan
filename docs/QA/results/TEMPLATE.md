# In-game test results

Copy this file to `YYYY-MM-DD_<os>_<faction>-<class>-<level>.md` (for example
`2026-12-14_mac_horde-shaman-13.md`) and fill it in. Never put your account name, character name
or realm here: the repo is shared.

- Date:
- Tester:
- Machine and system (Windows 11, macOS 15 on Apple silicon, Linux + Proton...):
- Client build (from `/rob selftest`, "client build"):
- Commit tested (`git rev-parse --short HEAD`):
- Faction, class, level, zone:
- Other addons enabled (Questie, Auctionator, an interface addon...):

## Results

One line per test you ran. Status: pass, fail, skip (and why), or n/a.

| Id | Status | What you saw (required for fail) |
|---|---|---|
| S1 | | |
| S2 | | |
| S3 | | |

## Mob levels that differ from the addon (section 2)

| Mob | Zone | Addon says | Game says |
|---|---|---|---|

## Facts confirmed or corrected

Anything marked UNCONFIRMED in the plan that you checked (profession rank levels, camp buffs, the
Camp Tent's rested top-up, class milestone levels, what the Forever-only class quests give, a
"campfire reputation" if the game has one):

-

## Errors

Paste the `errors` part of `read_state.py` output here if it isn't empty.
