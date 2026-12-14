"""wow-forever-guide MCP server.

Lets any MCP-capable AI (ChatGPT desktop, Claude Desktop/Code, Codex, Cursor...) coach a
WoW: Forever player through the RidersOfBrohan addon: read the synced character, look up quest XP
and prices, and write the plan the in-game arrow follows. It never sends input to the game.

Run:  uv run --directory <this folder> wow-forever-guide-mcp          (stdio)
      ... wow-forever-guide-mcp --http 8765                            (streamable HTTP on localhost)
"""
from __future__ import annotations

import argparse
import contextlib
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from mcp.server.mcpserver import Image, MCPServer
from mcp.types import ToolAnnotations

from . import bnet, clients, coach, db, everlook, game, route, travel, wowpaths
from . import lookup as lk  # the module; `lookup` is the tool below

ROOT = Path(__file__).resolve().parents[2]          # repo / package root (has docs/, tools/)
RESEARCH = ROOT / "docs" / "research"
PLAYBOOKS = ROOT / "ai"

# Tool hints for MCP hosts (spec: ToolAnnotations). Hosts such as Codex, Gemini CLI and VS Code use them to
# decide what needs the player's OK, so reads can run without a prompt in a background companion run.
READ = ToolAnnotations(readOnlyHint=True, openWorldHint=False)          # local files and baked data only
READ_WEB = ToolAnnotations(readOnlyHint=True, openWorldHint=True)       # also asks Blizzard's API or EverlookDB
# The three writers only change the addon's own files (Data/Plan.lua, Data/Companion.lua); the game is never touched.
WRITES = ToolAnnotations(readOnlyHint=False, destructiveHint=False, idempotentHint=True, openWorldHint=False)

INSTRUCTIONS = """\
You are coaching a World of Warcraft: Forever player through the RidersOfBrohan addon.

WoW: Forever is Blizzard's 2026 re-release (client 1.60.x, interface 16001): Classic-era content and
quests with Forever-only changes (new quests, recipes, items, mechanics) on a modern retail engine.
NEVER answer from Classic or retail memory - quest XP, NPC spots, recipe levels and items differ.
FASTEST PATH (offline, one call each, small answers):
  answer_context = start here: who and where, plan status, quest log with where to go for each,
  quests to pick up nearby, nearest inn / flight master / repair, best zones, alerts.
  lookup(name or question) = any quest, NPC, item, recipe, zone, dungeon or service ("nearest
  innkeeper", "horde flight master ashenvale"), typos and partial names fine; best = the winner's facts.
  item_info (drops, nodes, uses, keep or sell), zone_info (quests for a level, flight masters, inns),
  quest_details takes quest names too. Every answer's `next` names the tool for more.
Looking things up (call how_to_research for the full playbook: sources, order, citing):
  search_forever_db finds any quest, NPC, item, recipe or zone by name in our offline Forever data
  and gives its id; then the offline tools below. Online: everlook_search / everlook_query
  (EverlookDB, game client data), blizzard_quests (official), get_quest_xp, get_prices (TSM).
  Open web (Wowhead comments, guides, hotfix news) is your own app's web search; source_links gives
  the Wowhead Forever and EverlookDB pages for an id. A page counts only if it is about Forever
  (Wowhead address has /forever/, or it says WoW Forever / build 1.60); Classic or retail pages are
  hints, labelled as such. Give the source for anything the player acts on. Say when something is
  unverified, and never invent ids, coordinates or numbers.

The loop:
1. The player types /rob sync in game (saves their state; the game only writes files on reload/logout).
2. You call get_character. snapshot.planStatus says where they are in the current plan:
   active (step N of M), finished, outleveled (level above the plan's max_level) or none.
   finished/outleveled/none = research and write the next plan without being asked twice.
   You call get_character (level, XP, rested, zone, quest log with objectives and XP, professions,
   bags, spells, talents, recent events, addon errors) - check synced_minutes_ago.
3. Find quest IDs with blizzard_zone_quests / blizzard_quests (official), then get coordinates with
   quest_locations (giver, objective camps, drop mobs, turn-in) - never guess coordinates.
   You decide the fastest next steps and call set_plan with ordered waypoints. Each waypoint:
   {title, zone (exact in-game zone name), x, y (map %), note, and ONE finish condition:
    pickup=<questID or [ids]> (the player has accepted it - ALWAYS use this for "take quest X"
    steps; the player reads and accepts quests by hand, arriving must not advance them),
    done=<questID> (objectives complete), turnin=<questID> (quest handed in), minLevel=<n>,
    or travel=true (pure travel stop, finishes on arrival)}. Every waypoint needs one of these:
    any kill / collect / loot / use-item step MUST be done=<questID> so the arrow only moves on
    when the quest reads complete - never leave an objective step without a condition.
   Also skip_quests {questID: reason} for slow/low-XP/elite quests, sell_plan for items, tips.
4. Tell the player to /reload. The arrow walks them through the waypoints; chat explains each step.

Fast offline data (the same baked Forever data the addon uses - try these before network tools):
  recommend_zones (where to quest at their level, and which quests share a camp), available_quests
  (what this character can pick up, per zone), quest_details (giver, turn-in, objectives with mob
  levels, XP, chain, kind, best spot for their level), quest_spots (every camp, best first for their
  level - use it for "do" waypoints so they never get sent to a camp 5 levels up), find_npc_service (trainers, vendors, flight masters, innkeepers for their
  faction), profession_plan (what to craft next, reagents, where to learn it), gathering_spots
  (herb/ore hotspots for their skill), coach_advice (camping and profession tips the addon gives:
  unlock quest, campfire and camp objects, rested XP, when to train the next profession rank, and class
  training: what it costs now and next and whether their gold covers it). "Can I afford training?":
  get_character's training (copper and gold text, short_now / short_next, the riding goal).
Travel: travel_plan says the fastest sensible way from where the player synced to a zone x/y or a quest's next
  place: run or ride straight there, a flight path they know, or the hearthstone (off cooldown, inn known), with
  rough times. The same planner as /rob travel in game; the times are estimates (its note says which).
Quest story: the addon keeps a quest journal (the quest text the player read, giver, zone, level, when
  accepted and handed in). For "why am I on this chain / how did we get here", call quest_story (the
  chain, part N of M, with each step's text) or quest_history (recent quests), and tell it in your own
  words with the lore.
Wrong spots: when a quest giver isn't there, a camp is empty or an item doesn't drop where the data says,
  the player types /rob wrong [note] in game and the arrow moves on. These are player reports, not data:
  get_character shows the count (wrong_spots tool for the list); quest_spots, quest_details and set_plan
  flag coordinates within 40 yards of one for the same quest. Don't send the player back there; pick another
  camp or spawn, and suggest they report the data fix (docs/DATA_SOURCES.md says how).
Shape the experience: set_focus (map = focus | nearby | all, gathering layer, and the XP
  threshold for quests the addon adds on its own). We don't do interface addons: players keep ElvUI etc.
How the pieces fit (so you can explain or fix any of them):
  the addon (RidersOfBrohan, Lua, in WoW's Interface/AddOns) records the character into its
  SavedVariables file when the player types /rob sync; this MCP server (Python, on the same computer)
  reads that file (get_character) and writes Data/Plan.lua / Data/Companion.lua inside the addon
  folder (set_plan, set_bars, set_focus), which the game loads on /reload. RidersOfBrohan_Data holds
  the baked quest/NPC/item data both sides read. The companion (Start Companion launcher) watches the
  save file and asks whichever AI app the player is signed in to (Claude Code, Codex / ChatGPT,
  Gemini CLI, Grok Build, or a local model) to plan when the player types /rob plan.
  Addons can't reach the internet or other programs; files on disk are the only link.
Setup / install trouble: call system_info first (Windows / macOS / Linux+Wine, the WoW folder it found,
  which of our addons are installed, which AI apps are on the computer and connected). Fix with the
  installer: Install.cmd (Windows), ./Install.command (macOS), ./install.sh (Linux); they all take
  `--wow <folder>` if WoW wasn't found, `--ai` (lists AI apps) and `--connect all` (or an app id). Give OS-specific steps; never assume Windows.
Playbooks (how to reason; read the matching one first): list_research shows them as playbook_*.md -
  playbook_leveling.md (how to write a good plan), playbook_events.md (reacting to the event log),
  playbook_camping.md (Forever's camps: unlock, buffs, rested XP), playbook_professions.md (ranks,
  training stops, gathering while leveling).

In-game commands you can tell the player about: /rob (help), /rob sync, /rob quests (log ranked by XP),
/rob map focus|nearby|all, /rob map herbs on|off, /rob extras on|off, /rob find <service>, /rob recipes,
/rob cleanup [yes] (abandon quests not on the plan), /rob ranks (newest spell ranks on bars),
/rob auto on|off (quest accept/turn-in, vendor sell/repair), /rob panel (companion window),
/rob voice on|off|test (reads quests aloud with the game's text-to-speech), /rob story (the quest's chain), /rob ah (what to post; at the AH it fills in Blizzard's sell form, the player presses Create Auction), /rob skip, /rob next,
/rob wrong [note] (the arrow's spot is wrong: marks it, the arrow moves on; /rob wrong undo|list|clear),
/rob travel (fastest way to the arrow's target: run/ride, known flight paths, hearthstone; on|off for its tip).
The addon accepts/turns in quests and sells junk only after the player opens the NPC window, and
never posts auctions, moves, targets or casts. Don't suggest botting or input automation.
Prefer: quests at or below the player's level, short travel, chains that are already started,
group elites only if the player has a group. Coordinates: only ones you can source.
Routing rules (the player's own): finish zones nearly whole; pick up every quest that is done at the
same place before leaving town (recommend_zones / quest_details show them); send them to the camp
that matches their level (quest_spots), even if another camp is closer; when a quest's next part is
done at the same place, plan for it; dungeon and group (elite) quests only with a group - say so.
Grouped (get_character snapshot.party.size >= 2): kills count for everyone but quest items drop per
player, so prefer kill quests (playbook_leveling.md, "Grouped").
"""

mcp = MCPServer(name="wow-forever-guide", title="WoW: Forever Guide", instructions=INSTRUCTIONS, version="0.1.0")


@mcp.tool(annotations=READ)
def list_characters() -> list[dict]:
    """Characters with RidersOfBrohan data on this PC, newest sync first."""
    import time
    return [{"character": c["character"], "account": c["account"],
             "synced_minutes_ago": round((time.time() - c["mtime"]) / 60, 1)} for c in game.character_files()]


@mcp.tool(annotations=READ)
def get_character(character: str | None = None, include_bags: bool = False, include_spells: bool = False,
                  include_bars: bool = False, include_profile: bool = False) -> dict:
    """The player's synced state: level/XP/rested, zone and position, quest log (objectives, XP each,
    complete flag), professions, money, talents, recent events (quests turned in with XP, deaths,
    level-ups), addon self-test and errors. Bags, spell list and action bars (every slot with its
    spell/macro and keybinds, plus the player's macros) are large - ask for them when needed.
    include_profile adds gear (ilvl, durability), reputations, learned recipes, the bank (as of the
    last time the bank window was open) and every completed quest ID. Always there: race, gender,
    hearth, played time (as of the player's last /played), the completed count, a bank summary and
    logistics (quest log space with what to drop, the flight masters known, and travel: the known flight
    nodes per continent with names and world-yard positions, the inn's spot, the hearthstone cooldown in
    seconds as of the sync and the ground speed; travel_plan uses them), and party (group size,
    raid or not, each member's level and class, the widest level gap, and a note when grouped: prefer
    kill quests, quest items drop per player), training (can they afford it: what's trainable now and
    the next two training levels with costs, money, short_now / short_next, the riding goal; costs from
    the class trainer's list as last seen in game, else a rough estimate flagged estimate), and
    wrong_spots: how many spots the player marked
    with /rob wrong (the full list with include_profile, or the wrong_spots tool). Data is as of the
    last /rob sync (see synced_minutes_ago)."""
    c = game.load_character(character)
    snap = dict(c["snapshot"])
    if not include_bags:
        snap.pop("bags", None)
    if not include_spells:
        snap.pop("spells", None)
    if not include_bars:
        snap.pop("bars", None)
    snap.pop("talentApi", None)
    snap["party"] = coach.party_summary(snap)   # size, raid, member levels/classes, level gap, grouping note
    snap["training"] = coach.training_summary(snap)  # class training due now / next, gold, shortfall, riding goal
    prof = snap.get("profile") or {}
    trav = travel.profile(snap)
    if trav and "rects" in trav:  # zone corners are for travel_plan, not for reading
        prof = dict(prof, logistics=dict(prof["logistics"], travel=dict(trav, rects=f"{len(travel._rows(trav['rects']))} zones (used by travel_plan)")))
        snap["profile"] = prof
    if not include_profile and prof:
        done = prof.get("completed") or []
        bank = prof.get("bank") if isinstance(prof.get("bank"), dict) else None
        snap["profile"] = {"raceName": prof.get("raceName"), "gender": prof.get("gender"), "hearth": prof.get("hearth"),
                           "played": prof.get("played"),
                           "completed_count": len(done) if isinstance(done, list) else None,
                           "bank": {"items": len(bank.get("items") or []), "free": bank.get("free"),
                                    "total": bank.get("total"), "at": bank.get("at")} if bank else None,
                           "logistics": prof.get("logistics")}
    st = c["selftest"] or {}
    c["selftest"] = {"date": st.get("date"), "pass": st.get("pass"), "fail": st.get("fail"),
                     "failed": [r for r in (st.get("results") or []) if not r.get("ok")]}
    c["snapshot"] = snap
    c["journal_quests"] = len(c.pop("journal", None) or {})  # the text is in quest_story / quest_history
    reports = c.pop("wrong_spots", None) or []
    if include_profile:
        c["wrong_spots"] = db.wrong_spot_rows(reports)
    else:
        c["wrong_spots"] = {"count": len(reports), "quests": sorted({r.get("questID") for r in reports if isinstance(r.get("questID"), int)}),
                            "note": "player-reported wrong spots (/rob wrong); the wrong_spots tool lists them"}
    return c


@mcp.tool(annotations=READ)
def get_plan() -> dict:
    """The plan currently in the addon (message, waypoints, tips, skip_quests, sell_plan)."""
    return game.read_plan()


@mcp.tool(annotations=WRITES)
def set_plan(message: str, waypoints: list[dict], tips: list[str] | None = None,
             skip_quests: dict[str, str] | None = None, sell_plan: dict[str, dict] | None = None,
             keep_existing_lists: bool = True, max_level: int | None = None,
             allow_unverified_quests: bool = False, lore: dict[str, str] | None = None) -> str:
    """Write the plan the in-game arrow follows (player must /reload after).

    waypoints: ordered list of {title, zone, x, y, note?, pickup?|done?|turnin?|minLevel?|travel?}.
      zone = exact in-game zone name ("Redridge Mountains"), x/y = map percent 0-100.
      done=<questID> finishes when that quest's objectives are complete (or it leaves the log);
      turnin=<questID> finishes when it's handed in; minLevel=<n> when the player reaches n;
      pickup=<questID or [ids]> finishes once every listed quest is in the log (or already
      turned in) - use it for every quest pick-up step; the player accepts quests by hand.
      travel=true = finishes when they arrive (pure travel only). Exactly one condition is required;
      kill/collect/loot steps must use done=<questID> so they end only when the quest reads complete.
    skip_quests: {"<questID>": "reason"} - never routed to; /rob cleanup offers to abandon them.
    sell_plan: {"<itemID>": {"post": copper_each} | {"vendor": true} | {"keep": true}, "note": "..."}.
      The addon never vendors an item a quest in the log needs, an item that starts a quest, or a
      reagent for a recipe within 100 skill of the character's professions; such vendor marks are warned.
    keep_existing_lists: merge skip_quests/sell_plan/tips into the current ones instead of replacing.
    lore: {"<questID>": "one or two sentences"} for the quests in this plan: who these people are and why it
      matters, read aloud (when /rob voice is on) and shown in the quest story as the player accepts it.
      Your own words, from the quest text (quest_story, quest_details) or a source you read; no guesses,
      no spoilers, no instructions (the voice already says the task). At most 400 characters each.
    max_level: when the player passes this level the addon says the plan is outleveled and asks for a new one.
    Every quest ID is checked against Blizzard's official Forever data when API keys are set up:
    unknown IDs are refused (allow_unverified_quests=True overrides), mismatched titles are warned.
    Waypoints far from where EverlookDB says the giver / objective mobs / turn-in are get a warning:
    fix them with quest_locations. Waypoints within 40 yards of a spot the player marked with
    /rob wrong for the same quest are warned too: move them to another camp or spawn.
    The answer also lists quests the player can pick up AT the plan's stops that the plan doesn't
    mention. Decide every one: add it (pickup/done/turnin steps) or put it in skip_quests, then call
    set_plan again. The player must never be left wondering about a quest giver they walk past."""
    warns: list[str] = []
    if bnet.available():
        game.validate_waypoints([dict(w) for w in waypoints])
        try:
            errs, warns = bnet.check_waypoints(waypoints)
        except Exception as e:  # noqa: BLE001 - Blizzard down / offline: warn, never lose the plan
            errs, warns = [], [f"Blizzard check skipped ({type(e).__name__}: {str(e)[:120]}); quest IDs not verified"]
        if errs and not allow_unverified_quests:
            raise ValueError("Plan refused - fix these quest IDs (use blizzard_zone_quests / blizzard_quests):\n" + "\n".join(errs))
        warns = errs + warns
    with contextlib.suppress(Exception):  # location check is best effort
        warns += everlook.check_waypoints(waypoints)
    with contextlib.suppress(Exception):  # no baked data: nothing to check
        warns += db.item_start_pickups(waypoints) + db.dungeon_steps(waypoints)
    with contextlib.suppress(Exception):  # no character synced yet
        warns += db.sell_plan_conflicts(sell_plan or {}, db.who())
    with contextlib.suppress(Exception):  # no character synced yet: no reports
        warns += db.wrong_spot_warnings(waypoints, game.load_character(None).get("wrong_spots") or [])
    cur = game.read_plan()
    skip = dict(cur["skip_quests"]) if keep_existing_lists else {}
    sell = dict(cur["sell_plan"]) if keep_existing_lists else {}
    skip.update({int(k): v for k, v in (skip_quests or {}).items()})
    sell.update({int(k): v for k, v in (sell_plan or {}).items()})
    tales = dict(cur.get("lore") or {}) if keep_existing_lists else {}
    for k, v in (lore or {}).items():     # re-added last, so the newest survive the cap
        tales.pop(int(k), None)
        tales[int(k)] = v
    for i in route.used(waypoints):       # in the plan now, so no longer skipped
        skip.pop(i, None)
    new_tips = list(tips or [])
    path = game.write_plan({"bars": cur.get("bars"), "macros": cur.get("macros"), "focus": cur.get("focus"), "max_level": max_level, "message": message, "waypoints": waypoints, "tips": new_tips,
                            "skip_quests": {k: (v if isinstance(v, str) else "skip") for k, v in skip.items()},
                            "sell_plan": sell, "lore": tales})
    out = f"Plan written to {path} ({len(waypoints)} waypoints). Tell the player to type /reload in game."
    if warns:
        out += "\nCheck these (Blizzard data):\n" + "\n".join(warns)
    if "hearth" in " ".join([message, *new_tips, *(str(w.get("note") or "") for w in waypoints)]).lower():
        try:
            home = ((game.load_character(None).get("snapshot") or {}).get("profile") or {}).get("hearth")
        except Exception:  # noqa: BLE001
            home = None
        if home:
            out += f"\nThe plan mentions hearthing: this character's hearthstone is set to {home}. Fix the plan if it says otherwise."
    trips: list[str] = []
    with contextlib.suppress(Exception):  # no character synced yet: nothing to check
        trips = route.problems(waypoints, db.who(None))
    if trips:
        out += "\nSTACKING AND LEVEL - fix these and call set_plan again, unless there's a good reason:\n" + "\n".join(trips)
    missed = _undecided(waypoints, skip)
    if missed:
        out += ("\nUNDECIDED quests at this plan's stops - add each one or put it in skip_quests, then call set_plan again:\n"
                + "\n".join(missed))
    return out


def _undecided(waypoints: list[dict], skip: dict) -> list[str]:
    """Quests this character can pick up at the plan's stops that the plan neither does nor skips."""
    try:
        rows = db.undecided_at_stops(db.who(None), waypoints, skip)
    except Exception:  # noqa: BLE001 - location check is best effort
        return []
    return [f"- {q['id']} {q['name']!r} (level {q['level']}, {q['xp']} XP) from {q['giver']} at "
            f"{q['start']['zone']} ({q['start']['x']}, {q['start']['y']}): {q['goal'] or 'talk to ' + str(q['turn_in_to'])}"
            for q in rows]


@mcp.tool(annotations=WRITES)
def set_bars(bars: list[dict] | None = None, macros: list[dict] | None = None) -> str:
    """Propose action-bar placements and macros. Nothing changes until the player types /rob bars
    (preview) then /rob bars yes (applies, out of combat). Keeps the questing plan as is.

    Respect the player's layout: read get_character(include_bars=True) first, keep their
    logic (which bar/keys hold damage vs heals), and place new things in EMPTY slots.
    bars: [{slot: 1-180, spell: "Mind Vision"} | {slot, macro: "<macro name>"}, replace?: true]
      spell = exact spellbook name without rank (highest rank is used). Occupied slots are skipped
      unless replace=true - only use replace when the player asked for that slot.
    macros: [{name (<=16 chars), body (<=255 chars, \n between lines), icon?}] - created or
      updated by name (per character)."""
    cur = game.read_plan()
    if bars is not None:
        cur["bars"] = bars
    if macros is not None:
        cur["macros"] = macros
    path = game.write_plan(cur)
    return f"Bar plan written to {path}. Tell the player: /reload, then /rob bars to preview, /rob bars yes to apply."


@mcp.tool(annotations=WRITES)
def set_focus(map: str | None = None, gather: bool | None = None, opportunities: bool | None = None,
              min_xp_pct: float | None = None) -> str:
    """How busy the in-game map is and which quests the addon may add. Keeps the current plan (player must /reload).
    map: "focus" = only quests in your plan + the quest log (best for max-level efficiency),
         "nearby" = focus + quests within ~400 yards, "all" = every quest (the old Questie view).
    gather: show herb/ore hotspots for the player's skill on the map.
    opportunities: let the addon quietly add good quests that are on the plan's route (it never asks).
    min_xp_pct: a quest is "worth it" from this % of a level (default 4).
    The player can override in game (/rob map ..., /rob extras ...) until they type /rob map ai.
    Added quests show up in the event log (kinds extra_quest / extra_dropped = the player skipped it)."""
    cur = game.read_plan()
    focus = dict(cur.get("focus") or {})
    for k, v in {"map": map, "gather": gather, "opportunities": opportunities, "min_xp_pct": min_xp_pct}.items():
        if v is not None:
            focus[k] = v
    cur["focus"] = game.validate_focus(focus)
    # keep `updated`: a new stamp tells the addon (and the companion) it's a new plan and resets the
    # player's progress through the waypoints; a focus change isn't one (same as set_bars)
    game.write_plan(cur)
    return f"Focus set to {cur['focus']}. Tell the player to /reload."


def _who(character):
    w = db.who(character)
    if not w.get("faction"):
        raise ValueError("No synced character yet - have the player type /rob sync in game.")
    return w


def _skill(character, name):
    p = _who(character)["professions"] or {}
    v = next((v for k, v in p.items() if k.lower().startswith(name.lower())), None)
    return (v.get("rank") or 1) if isinstance(v, dict) else 1


@mcp.tool(annotations=READ)
def available_quests(zone: str | None = None, character: str | None = None, above_level: int = 3) -> list[dict]:
    """Quests the character can pick up right now (their faction, class, race, level, finished
    prerequisites), from the baked Forever data the addon uses. zone = in-game zone name to limit it.
    Each: id, name, level, xp, giver + start location, turn-in, kills/items needed, goal."""
    return db.available_quests(_who(character), zone, above_level)


@mcp.tool(annotations=READ)
def quest_details(quest_ids: list[int | str], character: str | None = None) -> dict:
    """Baked quest data (offline, instant): giver/turn-in with map positions, objectives (with mob
    levels), XP, chain, kind (dungeon / group / kill / collect / delivery / talk), new_in_forever
    (true when Classic Era has no such quest: id above QuestieDB's Classic list). For a synced
    character also best_spot (the objective camp that suits their level, not just the nearest) and
    next_part_returns_here (follow-ups done at the same place). start / end carry reported_wrong and
    wrong_spot_reports lists the player's /rob wrong reports when they marked this quest's spots.
    quest_ids takes ids or quest names (typos are fine): a name gives the copy in the player's log,
    else every same-name quest for their faction (chain parts share names)."""
    w = _maybe_who(character)   # also before the first /rob sync (no saved file yet)
    return _quest_details(quest_ids, w, character)


@mcp.tool(annotations=READ)
def quest_story(quest_id: int | None = None, character: str | None = None) -> dict:
    """Answer "why am I on this quest chain, how did we get here": the quest's chain as this character
    plays it (part N of M, every quest before and after it) with what the player's quest journal kept
    for each step: the quest text they read in game, objective, giver, zone, their level, when they
    accepted and handed it in. quest_id defaults to the newest quest they accepted that's still in
    their log. Tell it as a story in your own words, with lore; don't read the fields out."""
    c = game.load_character(character)
    journal = c.get("journal") or {}
    try:
        w = _who(character)
    except ValueError:
        w = None
    if quest_id is None:
        in_log = set((w or {}).get("in_log") or [])
        open_q = [(e.get("a") or 0, int(k)) for k, e in journal.items()
                  if isinstance(e, dict) and e.get("a") and not e.get("d") and (not in_log or int(k) in in_log)]
        if not open_q:
            raise ValueError("No accepted quest in the journal yet. Give a quest_id, or have the player accept a quest and /rob sync.")
        quest_id = max(open_q)[1]
    got = db.quest_story(int(quest_id), w, journal)
    if got is None:
        raise ValueError(f"No quest {quest_id} in the data or the journal.")
    return got


@mcp.tool(annotations=READ)
def quest_history(limit: int = 25, character: str | None = None, zone: str | None = None) -> list[dict]:
    """The player's quest journal, newest first: every quest they opened, accepted or handed in since
    the journal started (title, zone, level, giver, accepted/handed-in times, whether they read its
    text). zone narrows it. Use quest_story for one quest's chain and text."""
    journal = game.load_character(character).get("journal") or {}
    rows = []
    for k, e in journal.items():
        if not isinstance(e, dict) or (zone and (e.get("z") or "").lower() != zone.lower()):
            continue
        rows.append({"id": int(k), "name": e.get("t"), "zone": e.get("z"), "giver": e.get("g"), "player_level": e.get("lv"),
                     "accepted": e.get("a"), "handed_in": e.get("d"), "read_in_game": bool(e.get("x")), "_seen": e.get("s") or 0})
    rows.sort(key=lambda r: r["_seen"], reverse=True)
    for r in rows:
        r.pop("_seen")
    return rows[:max(1, limit)]


@mcp.tool(annotations=READ)
def quest_spots(quest_id: int, character: str | None = None, limit: int = 4) -> list[dict]:
    """Every place to work on a quest, best first for the character's level: each mob camp or object
    spot with the mob's level, how it plays for them (fit: gray / easy / even / hard / deadly), elite,
    drop vs kill and camp size. Use it so the plan sends them to the camp at their level, not to a
    closer one 5 levels higher. A camp the player marked with /rob wrong carries reported_wrong and is
    listed last: don't send them there."""
    return db.objective_spots(int(quest_id), _who(character), limit)


@mcp.tool(annotations=READ)
def wrong_spots(quest_id: int | None = None, character: str | None = None) -> list[dict]:
    """Spots the player marked in game with /rob wrong, newest first: the quest giver wasn't there,
    the camp was empty, the item didn't drop, or a plan step was wrong. Each: quest, kind (giver /
    turnin / objective / plan), zone and x, y (map %), npc id, the player's note, date, how far
    they stood from it, addon version. They are player reports for this account (all characters),
    not verified data: avoid those coordinates (40 yards, same quest) and suggest the player report
    a data fix. quest_id narrows it to one quest."""
    reports = game.load_character(character).get("wrong_spots") or []
    return db.wrong_spot_rows(reports, int(quest_id) if quest_id is not None else None)


@mcp.tool(annotations=READ)
def coach_advice(character: str | None = None) -> dict:
    """What the in-game coaches would tell this character now (`/rob camp`, `/rob prof`, `/rob class`): the
    camping unlock quest and where it is, their campfire and which camp object each profession can
    build, rested XP and the Camp Tent, profession rank caps and when to train, gathering skills
    behind their level, free profession slots, class quests worth the trip (pet, totems, stances,
    forms) with where they start, and training (`/rob train`: spells trainable now and next with their
    cost, whether their gold covers it, the riding savings goal). Use it before planning a session, and
    add a training or camping stop to the plan when it says one is due."""
    w = _who(character)
    snap = game.load_character(character).get("snapshot") or {}
    return coach.advice(snap, w)


@mcp.tool(annotations=READ)
def recommend_zones(character: str | None = None, limit: int = 6) -> dict:
    """Where the character should quest now: zones ranked by solo quest XP at their level (gray and
    far-too-high quests left out), with how many quests there need a group or a dungeon. Forever
    zones are best done nearly whole, so plan around the top one or two. Also groups the quests they
    can take there by where the work is, so a plan can pick up a whole group before heading out."""
    w = _who(character)
    zones = db.zone_overview(w, limit)
    top = zones[0]["zone"] if zones else None
    batch = []
    if top:
        ids = [q["id"] for q in db.available_quests(w, top, 2, limit=200) if q["kind"] not in ("dungeon", "group")]
        batch = [g for g in db.same_area_groups(ids, w) if len(g) > 1][:6]
    out = {"zones": zones, "same_place_groups_in_top_zone": batch}
    if not zones or zones[0].get("thin"):
        out["note"] = ("Solo quests are thin at this level: no zone has three. Do the ones listed, and suggest a "
                       "dungeon run with all its quests: " + (", ".join(db.dungeons_for(w)) or "see /rob dungeons"))
    return out


@mcp.tool(annotations=READ)
def travel_plan(zone: str | None = None, x: float | None = None, y: float | None = None,
                quest_id: int | None = None, character: str | None = None) -> dict:
    """The fastest sensible way from the player's synced position to a destination: zone + x, y (map percent),
    or quest_id (the turn-in when it's complete, the camp for their level when it's in the log, else the quest
    giver). Compares running or riding straight there (the mount speed the addon saw), flying between the
    flight paths they know (nearest to start and to destination, same continent) and the hearthstone (only off
    cooldown and once the addon knows the inn's spot; then the faster of ground or flight from the inn), exactly
    as /rob travel does in game (same Lua, same numbers, listed in `assumptions`). Returns best, every option
    with minutes, what's missing (inn by name only, no flight paths known there, another continent: no boat
    times) and `lines`, the game's own wording. Times are estimates; say so. Use it for a plan's long legs
    (a travel=true waypoint at the flight master or "hearth to X" in the note) and for "how do I get to ...?"."""
    c = game.load_character(character)
    return travel.plan(c.get("snapshot") or {}, _who(character), zone, x, y, quest_id)


@mcp.tool(annotations=READ)
def find_npc_service(query: str, character: str | None = None, zone: str | None = None) -> list[dict]:
    """Nearest NPCs offering a service, friendly to the character's faction: "herbalism trainer",
    "mage trainer", "flight master", "innkeeper", "repair", "banker", "fishing supplies"...
    Defaults to the character's current zone and position; zone overrides (no position then)."""
    w = _who(character)
    if zone:
        return db.find_service(query, w["faction"], zone)
    return db.find_service(query, w["faction"], db.zone_name(w["mapID"]), w.get("x"), w.get("y"))


@mcp.tool(annotations=READ)
def profession_plan(profession: str, skill: int | None = None, character: str | None = None) -> dict:
    """What to craft next to level a profession: orange/yellow recipes at this skill with reagents and
    where to learn each (trainer / recipe + vendor). skill defaults to the character's current skill.
    Forever differs from Classic (e.g. Minor Healing Potion is First Aid), so always use this, not memory."""
    skill = skill if skill is not None else _skill(character, profession)
    return {"profession": profession, "skill": skill, "craft_next": db.leveling_recipes(profession, skill)}


@mcp.tool(annotations=READ)
def gathering_spots(zone: str, profession: str = "herbalism", skill: int | None = None,
                    character: str | None = None) -> dict:
    """Best herb/ore areas in a zone for a gathering skill (densest nodes that still give skill-ups),
    the same hotspots the in-game map shows. profession: herbalism or mining."""
    kind = "mine" if profession.lower().startswith("min") else "herb"
    skill = skill if skill is not None else _skill(character, "Mining" if kind == "mine" else "Herbalism")
    spots = db.gathering_spots(zone, kind, skill)
    note = None if spots else (f"No {profession} spots in {zone} at skill {skill}: its nodes need more skill, "
                               "or the zone has none. Try a lower-level zone.")
    return {"zone": zone, "skill": skill, "spots": spots, "note": note}


@mcp.tool(annotations=READ_WEB)
def blizzard_quests(quest_ids: list[int]) -> dict:
    """Blizzard's official WoW Forever data for quest IDs (Battle.net API): title, zone, faction,
    level and prerequisite requirements, XP, money, reputation, reward items, quest text.
    null = Blizzard doesn't know that ID in Forever. No NPC/mob locations - use Questie for those."""
    return {str(q): bnet.quest(q) for q in quest_ids}


@mcp.tool(annotations=READ_WEB)
def blizzard_zone_quests(zone: str) -> list[dict]:
    """Every quest Blizzard lists for a zone in WoW Forever (id + title), e.g. "Duskwood".
    Use it to find the right quest IDs before set_plan."""
    return bnet.zone_quests(zone)


@mcp.tool(annotations=READ_WEB)
def quest_locations(quest_ids: list[int]) -> dict:
    """WHERE everything for a quest is in WoW Forever (EverlookDB, current build): giver and
    turn-in NPC with map coords (plus where real players recorded them), objective mobs with their
    densest spawn camp (zone, x, y, spawn count), items to collect with the mobs that drop them
    (chance) and where those spawn, chain (previous/next), levels. Use these coords for waypoints.
    Spawns/drop rates for old content are Classic estimates; Forever can differ."""
    out = {}
    for q in quest_ids[:25]:
        try:
            out[str(q)] = everlook.quest(q)
        except Exception as e:  # noqa: BLE001
            out[str(q)] = {"error": str(e)}
    return out


@mcp.tool(annotations=READ_WEB)
def npc_info(npc_ids: list[int]) -> dict:
    """WoW Forever NPC/mob: name, level, every spawn point, densest camp, top item drops."""
    out = {}
    for n in npc_ids[:25]:
        try:
            v = everlook.npc(n)
        except Exception as e:  # noqa: BLE001 - network trouble is an answer, not a crash
            out[str(n)] = {"error": f"EverlookDB didn't answer: {e}"}
            continue
        if v:
            v = dict(v, camp=everlook._area(v["spawns"]), spawns=v["spawns"][:40])
        out[str(n)] = v
    return out


@mcp.tool(annotations=READ_WEB)
def item_sources(item_ids: list[int]) -> dict:
    """WoW Forever item: which mobs drop it (chance, level, zone), objects/nodes, vendors."""
    out = {}
    for i in item_ids[:25]:
        try:
            out[str(i)] = everlook.item(i)
        except Exception as e:  # noqa: BLE001 - network trouble is an answer, not a crash
            out[str(i)] = {"error": f"EverlookDB didn't answer: {e}"}
    return out


@mcp.tool(annotations=READ)
def search_forever_db(query: str, kind: str | None = None, limit: int = 25) -> dict:
    """Find anything in our offline WoW Forever data by name: quests, NPCs (mobs, trainers, vendors),
    items, recipes and zones. Words from the name, any order and case ("hogger", "linen cloth",
    "westfall stew"); kind = quest | npc | item | recipe | zone narrows it. Gives ids plus where
    (quest giver / NPC spot), level and faction, ready for quest_details, quest_spots, npc_info,
    item_sources or source_links. Try this first; go online only when it comes back empty."""
    if kind and kind not in db.KINDS:
        raise ValueError(f"kind must be one of {', '.join(db.KINDS)}")
    hits = db.search(query, kind, max(1, min(limit, 100)))
    if not hits:   # no name has all the words: allow typos ("linnen", "hoggers", "thunderbluff")
        hits = [{"kind": h["kind"], "id": h["id"], "fuzzy": True, **{f: v for f, v in h["facts"].items() if v not in (None, [], {})}}
                for h in lk.match(query, kind, None, max(1, min(limit, 100))) if h["score"] >= 70]
    note = None if hits else ("Nothing by that name in our Forever data. Try fewer words, everlook_search "
                              "(EverlookDB also has spells and enchants), or a web search with 'WoW Forever'.")
    return {"matches": hits, "note": note, "faction_codes": "A = Alliance, H = Horde, none = both"}


@mcp.tool(annotations=READ_WEB)
def everlook_search(query: str, kind: str | None = None, limit: int = 20) -> dict:
    """EverlookDB's WoW Forever name search (game client data, current build): items, spells, quests,
    NPCs and enchants, with ids and page links. Not fuzzy: use words from the name. kind = item |
    spell | quest | npc | enchant. Use it when search_forever_db has nothing (spells, enchants,
    items no quest uses) or to double-check an id."""
    if kind and kind not in everlook.SEARCH_KINDS:
        raise ValueError(f"kind must be one of {', '.join(everlook.SEARCH_KINDS)}")
    try:
        return {"matches": everlook.search(query, kind, limit), "source": "EverlookDB (everlookdb.com)"}
    except Exception as e:  # noqa: BLE001 - network trouble is an answer, not a crash
        return {"error": f"EverlookDB didn't answer: {e}"}


@mcp.tool(annotations=READ_WEB)
def everlook_query(query: str, limit: int = 50) -> dict:
    """Lists and filters over EverlookDB's WoW Forever tables (items, spells, quests, npcs, enchants)
    in its query language: <table> | where <col> is/has/gt/lt/between/in/like <value> | sort by <col>
    [desc] | top N by <col> | take N | project <col>, <col>. Values with spaces in quotes; combine
    with and/or/not. Examples: 'items | where slot is trinket and quality is rare | top 10 by ilvl',
    'quests | where zone has westfall | sort by level | project name, level, xp, giver',
    'npcs | where teaches has "Bite 6" | project name, level, zone'. A wrong column name comes back
    as an error that says what to write instead."""
    try:
        return everlook.query(query, max(1, min(limit, 200))) | {"source": "EverlookDB (everlookdb.com)"}
    except Exception as e:  # noqa: BLE001
        return {"error": f"EverlookDB didn't answer: {e}"}


@mcp.tool(annotations=READ)
def source_links(kind: str, ids: list[int]) -> dict:
    """Pages for WoW Forever ids, to read with your own web tool or to show the player as the source:
    Wowhead's Forever page (player comments, recent changes) and EverlookDB's page (plus a compact
    .md version). kind = quest | item | npc | spell | object | zone. We link to Wowhead; this server
    doesn't fetch it."""
    if kind not in everlook.WOWHEAD_KINDS:
        raise ValueError(f"kind must be one of {', '.join(everlook.WOWHEAD_KINDS)}")
    return {str(i): everlook.links(kind, i) for i in ids[:50]}


@mcp.tool(annotations=READ)
def how_to_research() -> str:
    """How to look things up for a WoW Forever player: which sources to trust and in what order, when
    to use our offline data and when to search the web, how to tell a page is about Forever and not
    Classic or retail, and how to cite. Read it before researching anything the player will act on."""
    return (PLAYBOOKS / "research.md").read_text(encoding="utf-8")


@mcp.tool(annotations=READ)
def get_quest_xp(quest_ids: list[int]) -> dict:
    """Full Forever XP and quest level for quest IDs: our baked Forever data, overridden by QuestieDB's
    traces of real Forever players when Questie is installed. XP is reduced if the player is well
    above quest level. Each answer says its source."""
    db = _xp_table()
    return {str(q): ({"level": db[q][0], "xp": db[q][1], "source": db[q][2]} if q in db else None) for q in quest_ids}


def _xp_table() -> dict[int, tuple[int, int, str]]:
    out = {q: (lvl, xp, "forever-data") for q, (lvl, xp) in db.quest_xp_all().items()}
    out.update({q: (lvl, xp, "questie-traces") for q, (lvl, xp) in game.quest_xp_db().items()})
    return out


@mcp.tool(annotations=READ)
def best_xp_quests(min_level: int, max_level: int, limit: int = 30) -> list[dict]:
    """Highest-XP quests with quest level in [min_level, max_level], with name, zone, giver and
    whether it's a dungeon quest (use quest_details for coordinates)."""
    table = _xp_table()
    rows = sorted(((xp, q, lvl) for q, (lvl, xp, _) in table.items() if min_level <= lvl <= max_level), reverse=True)
    out = []
    for xp, q, lvl in rows[:limit]:
        s = db.quest_summary(q) or {}
        out.append({"quest_id": q, "level": lvl, "xp": xp, "name": s.get("name"), "giver": s.get("giver"),
                    "zone": (s.get("start") or {}).get("zone"), "dungeon": s.get("dungeon"),
                    "source": table[q][2]})
    return out


@mcp.tool(annotations=READ)
def get_prices(item_ids: list[int]) -> dict:
    """Auction prices from the TradeSkillMaster desktop app's realm data (copper). Needs TSM +
    its desktop app; returns {} otherwise."""
    items, meta = game.tsm_prices()
    out = {}
    for i in item_ids:
        rec = items.get(str(i)) or items.get(f"i:{i}")
        out[str(i)] = None if not rec else {k: v for k, v in rec.items() if v is not None} | {
            "market": game.money(rec.get("marketValue")), "min_buyout": game.money(rec.get("minBuyout"))}
    return {"prices": out, "data": meta}


@mcp.tool(annotations=READ)
def screenshot_game() -> Image:
    """Picture of the WoW window only (not the rest of the desktop). Ask the player first -
    anything on top of the game window (chat apps) is captured too. On macOS/Linux this returns the
    newest in-game screenshot instead (the player presses the game's screenshot key, Print Screen)."""
    if wowpaths.system() != "windows":
        return _latest_game_screenshot()
    script = ROOT / "tools" / "screenshot.ps1"
    out = Path(tempfile.gettempdir()) / "wow_forever_guide_shot.png"
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script), "-Out", str(out)],
                       capture_output=True, text=True, timeout=30, check=False)
    if r.returncode != 0 or not out.exists():
        raise RuntimeError((r.stderr or r.stdout or "screenshot failed").strip().splitlines()[0])
    data = out.read_bytes()
    out.unlink(missing_ok=True)
    return Image(data=data, format="png")


def _latest_game_screenshot(max_age_min: int = 15) -> Image:
    """The game's own screenshot (WoW window only by definition), any OS."""
    shots = sorted((p for p in (game.WOW / "Screenshots").glob("*") if p.suffix.lower() in (".jpg", ".jpeg", ".png", ".tga")),
                   key=lambda p: p.stat().st_mtime) if (game.WOW / "Screenshots").exists() else []
    if not shots or time.time() - shots[-1].stat().st_mtime > max_age_min * 60:
        raise RuntimeError("No recent in-game screenshot. Ask the player to press the game's screenshot key "
                           "(Print Screen) and try again.")
    p = shots[-1]
    fmt = "jpeg" if p.suffix.lower() in (".jpg", ".jpeg") else p.suffix.lower().lstrip(".")
    return Image(data=p.read_bytes(), format=fmt)


@mcp.tool(annotations=READ)
def system_info() -> dict:
    """What this computer is (Windows / macOS / Linux+Wine), where WoW Forever is installed, whether
    our addons are there, where our data lives, and which AI apps are on this computer and whether
    this server is connected to them. Call this first when helping someone set up."""
    info = wowpaths.describe()
    info["repo"] = str(Path(__file__).resolve().parents[2])
    info["ai_apps"] = clients.overview()
    info["connect_ai"] = f"in the repo folder: {clients.installer('--connect all')}   (or an id from ai_apps; --ai to list)"
    return info


@mcp.tool(annotations=READ)
def list_research() -> list[str]:
    """Saved WoW: Forever research notes (routes, quest walkthroughs, class guides, addon API rules)
    and the AI playbooks (playbook_*.md: how to write a plan, how to reason on events)."""
    notes = sorted(p.name for p in RESEARCH.glob("*.md")) if RESEARCH.exists() else []
    books = sorted("playbook_" + p.name for p in PLAYBOOKS.glob("*.md")) if PLAYBOOKS.exists() else []
    return books + notes


@mcp.tool(annotations=READ)
def read_research(name: str, max_chars: int = 40000) -> str:
    """Read one research note or playbook from list_research."""
    name = Path(name).name
    p = (PLAYBOOKS / name[len("playbook_"):]) if name.startswith("playbook_") else (RESEARCH / name)
    if not p.exists():
        raise FileNotFoundError(f"No note '{name}'. Use list_research.")
    return p.read_text(encoding="utf-8")[:max_chars]


def _quest_details(quest_ids: list, w: dict | None, character: str | None) -> dict:
    """quest_details' answer: names resolved to ids, unknown ones say what to try next."""
    log = {}
    if w and any(isinstance(q, str) and not q.strip().isdigit() for q in quest_ids):
        with contextlib.suppress(Exception):
            log = lk.log_by_id(game.load_character(character).get("snapshot") or {})
    out: dict = {}
    for q in quest_ids:
        if isinstance(q, int) or str(q).strip().isdigit():
            got = db.quest_summary(int(q), w)
            out[str(q)] = got if got is not None else {"error": f"no quest {q} in our Forever data",
                                                       "next": "lookup(name) or blizzard_quests([id]) to check the id"}
            continue
        ids = lk.resolve_quests([str(q)], w, log)[str(q)]
        if not ids:
            out[str(q)] = {"error": f"no quest named {q!r} in our Forever data, even allowing typos",
                           "next": "lookup(words from the name), or everlook_search(name, kind='quest')"}
            continue
        for i in ids:
            out[str(i)] = db.quest_summary(i, w) | {"matched_name": str(q)}
        if len(ids) > 1:
            out[str(q)] = {"note": f"{len(ids)} quests share this name (chain parts or faction copies): {ids}. "
                                   "Pick by level, faction and giver."}
    return out


# ---------------------------------------------------------------------------------- fastest paths
def _maybe_who(character: str | None) -> dict | None:
    try:
        return _who(character)
    except (ValueError, FileNotFoundError):
        return None


@mcp.tool(annotations=READ)
def lookup(query: str, kind: str | None = None, zone: str | None = None, faction: str | None = None,
           limit: int = 5, character: str | None = None) -> dict:
    """START HERE for any name or "where is / who drops / what level" question: one offline call over our
    Forever data. Finds quests, NPCs and mobs, items, recipes, zones and dungeons by name with typos,
    partial words, any order, any case, with or without apostrophes ("linnen cloth", "hoggers",
    "morladim", "thunderbluff", "sfk"; "dm" and "st" are ambiguous and list both places). Service questions
    work too: "nearest innkeeper", "horde flight master ashenvale", "herbalism trainer stormwind" (nearest
    first; both factions unless one is named or a character is synced; a name that only shares a service
    word, "Kraul Bat", "Innkeeper Farley", is found by name). Answer: hits [{kind, id, name, level, at: {zone, x, y}}] and, when one
    clearly wins, best = its facts (quest: giver, turn-in, goal, XP, drops for its items, best camp and
    progress for the player; NPC: level, camps, quests it gives, drops; item: where it drops or grows,
    what uses it, keep or sell; zone: quest levels, top quests, flight masters, inns; dungeon: entrance
    zone and its quests). ambiguous = several fit: pick from hits. next = the tool to call for more.
    kind = quest | npc | item | recipe | zone | dungeon narrows it; zone / faction filter."""
    if kind and kind not in (*db.KINDS, "dungeon", "service"):
        raise ValueError(f"kind must be one of {', '.join((*db.KINDS, 'dungeon', 'service'))}")
    w = _maybe_who(character)
    log = {}
    if w:
        with contextlib.suppress(Exception):
            log = lk.log_by_id(game.load_character(character).get("snapshot") or {})
    return lk.lookup(query, kind, zone, faction, max(1, min(limit, 20)), w, log)


@mcp.tool(annotations=READ)
def item_info(items: list[int | str], character: str | None = None) -> dict:
    """Items by id or name (typos fine), offline: which mobs drop them (chance, level, camp), herb or ore
    nodes by zone, objects, the recipe that makes them, quests that need them, recipes that use them,
    and for a synced character keep or sell advice (the same rule the addon's auto-sell uses: quest items
    and reagents within 100 skill are kept) plus the TSM auction price when TSM is installed. For
    "where do I get X", "what is X for", "should I sell X". Vendors and full drop tables: item_sources (online)."""
    w = _maybe_who(character)
    out = {}
    for it in items[:10]:
        iid = int(it) if isinstance(it, int) or str(it).strip().isdigit() else None
        if iid is None:
            hits = [h for h in lk.match(str(it), "item", w, 3) if h["score"] >= 70]
            iid = hits[0]["id"] if hits else None
        got = lk.item_brief(iid, w) if iid is not None else None
        out[str(it)] = got or {"error": f"no item {it!r} in our Forever data",
                               "next": "everlook_search(name, kind='item') (EverlookDB has every item), then item_sources([id])"}
    return out


@mcp.tool(annotations=READ)
def zone_info(zone: str, level: int | None = None, faction: str | None = None, character: str | None = None,
              limit: int = 10) -> dict:
    """A zone at a glance, offline (typos fine): its quest levels, the best quests to take there by XP
    (for a level: within 3 levels of it; a synced character also drops done, in-log and not-for-them
    quests), flight masters and innkeepers (with faction when none is given) and dungeons whose entrance
    is there. level and faction default to the synced character; faction = Alliance | Horde. For "what
    can I do at 23 in Wetlands", "flight paths in Ashenvale", "is Duskwood right for me"."""
    mid = lk.resolve_zone(zone)
    if mid is None:
        raise ValueError(f"No zone {zone!r} in our Forever data. Zone names: Westfall, The Barrens... "
                         "(dungeons: lookup(name, kind='dungeon')).")
    w = _maybe_who(character)
    fac = db.FACTION.get((faction or "").title()) or db.FACTION.get(faction or "") or (w or {}).get("faction")
    lvl = level if level is not None else (w or {}).get("level")
    # the synced character filters (done, in log, class/race) only when the question is about them: another level
    # or another faction gets a neutral view for that level and faction
    mine = w is not None and (level is None or level == w.get("level")) and fac == w.get("faction")
    return lk.zone_brief(mid, lvl, fac, w if mine else None, max(1, min(limit, 30)))


@mcp.tool(annotations=READ)
def answer_context(character: str | None = None, limit: int = 6) -> dict:
    """ONE CALL TO START a conversation or a session: the character (level, XP and rested %, zone and x, y,
    money, bag space, minutes since /rob sync), plan status, the quest log with what's left and where to go
    for each (the camp that fits their level, or the turn-in), quests to pick up nearby, the nearest
    innkeeper / flight master / repair, the best zones for their level, and alerts (stale sync, plan
    finished, addon errors, full bags or log, spots marked wrong). Much smaller than get_character;
    use get_character only for bags, spells, bars, events or the full profile."""
    char = game.load_character(character)
    w = _who(character)
    return lk.context(char, w, max(1, min(limit, 15)))


@mcp.prompt()
def plan_my_session() -> str:
    """Check my character and plan the fastest next leveling steps."""
    return ("Call get_character. Look at my level, XP to next level, rested XP, zone, quest log (XP per quest, "
            "what's complete), recent events and errors. Read playbook_leveling.md, then plan my fastest next 30-60 minutes using real "
            "Forever data (get_quest_xp, Wowhead Forever, research notes), write it with set_plan, and tell me "
            "what to do and to /reload.")


@mcp.prompt()
def research(question: str) -> str:
    """Look something up for my WoW Forever character, the right way."""
    return (f"My question about WoW: Forever: {question}\n\nCall how_to_research first and follow it: our offline "
            "Forever data (search_forever_db and friends) first, then EverlookDB and Blizzard, then the web with "
            "'WoW Forever' in the search. Check every page is about Forever, not Classic or retail. Answer first, "
            "then the source in a few words for anything I'll act on.")


@mcp.resource("rob://playbooks/research", name="research", title="How to research WoW Forever",
              description="Sources, their order, Forever checks and citing.", mime_type="text/markdown")
def research_playbook() -> str:
    return (PLAYBOOKS / "research.md").read_text(encoding="utf-8")


@mcp.resource("rob://skill", name="skill", title="WoW Forever guide skill",
              description="The short guide every AI app gets as a skill file.", mime_type="text/markdown")
def skill_file() -> str:
    return (ROOT / "skills" / "wow-forever-guide" / "SKILL.md").read_text(encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description="wow-forever-guide MCP server")
    ap.add_argument("--http", type=int, metavar="PORT", help="serve streamable HTTP on 127.0.0.1:PORT instead of stdio")
    a = ap.parse_args()
    if a.http:
        mcp.run("streamable-http", host="127.0.0.1", port=a.http)
    else:
        mcp.run("stdio")


if __name__ == "__main__":
    sys.exit(main())
