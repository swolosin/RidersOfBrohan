"""How many MCP calls an AI agent needs for 25 everyday player questions, before and after the
fast-path tools (lookup, item_info, zone_info, answer_context, names in quest_details).

Runs every offline call for real against the baked data with a fixture character (level 23 Human
Priest in Duskwood, The Night Watch in the log) and prints a markdown table: calls, of which online,
characters of offline answers (about 4 characters a token). Online calls (EverlookDB, Blizzard, the
web) are counted, not run. "Before" uses the tools as they were (old exact-word search, old zone
ordering of find_npc_service). Results go in docs/research/2026-12-12_mcp_retrieval_audit.md.

    uv run --directory mcp python ../tools/retrieval_audit.py
"""
from __future__ import annotations

import copy
import json
import os
import sys
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "mcp"))
os.environ.setdefault("CG_DB_DIR", os.path.join(ROOT, "RidersOfBrohan_Data"))

from wowguide_mcp import db, game, server  # noqa: E402

CHAR = {"character": "Fixture", "account": "X", "synced_minutes_ago": 3, "errors": [], "selftest": {}, "wrong_spots": [], "log": [],
        "journal": {}, "snapshot": {
            "class": "PRIEST", "race": "Human", "faction": "Alliance", "level": 23, "mapID": 1431, "zone": "Duskwood", "x": 74, "y": 45,
            "xp": 9000, "xpMax": 29400, "rested": 3000, "money": 123456, "bagsFree": 6, "professions": {"First Aid": {"rank": 34}},
            "profile": {"completed": [], "raceName": "Human"}, "planStatus": {"status": "active", "step": 2, "total": 6},
            "quests": [{"id": 56, "title": "The Night Watch", "level": 24, "complete": False,
                        "objectives": [{"text": "Skeletal Warrior slain: 3/8", "done": False, "have": 3, "need": 8},
                                       {"text": "Skeletal Mage slain: 0/6", "done": False, "have": 0, "need": 6}]},
                       {"id": 165, "title": "The Hermit", "level": 25, "complete": True, "objectives": []}]}}


def old_search(query, kind=None, limit=25):
    """search_forever_db before the typo fallback."""
    hits = db.search(query, kind, limit)
    return {"matches": hits, "note": None if hits else "Nothing by that name in our Forever data. Try fewer words...",
            "faction_codes": "A = Alliance, H = Horde, none = both"}


def old_find_service(query, zone=None):
    """find_npc_service before the zone fix: a zone with no position came back in NPC-id order."""
    w = db.who()
    lua, ns = db._ns()
    if not zone:
        return db.find_service(query, w["faction"], db.zone_name(w["mapID"]), w.get("x"), w.get("y"))
    hits = ns.DB.FindService(query, w["faction"], db.zone_id(zone), None, None)
    return [{"npc": hits[i].id, "name": hits[i].npc.n, "at": db._loc(hits[i].npc.c)} for i in range(1, min(5, len(hits)) + 1)]


ONLINE = None   # marks a call that goes online (counted, not run)

# (question, before steps, before answered offline?, after steps, after answered offline?)
# a step is (label, function or ONLINE)
S = server
QUESTIONS = [
    ("Where do I get Linen Cloth?",
     [("search_forever_db('linen cloth')", lambda: old_search("linen cloth")), ("item_sources([2589])", ONLINE)], "no",
     [("lookup('linen cloth')", lambda: S.lookup("linen cloth"))], "yes"),
    ("Where do I get linnen cloth? (typo)",
     [("search_forever_db('linnen cloth') -> empty", lambda: old_search("linnen cloth")), ("search_forever_db('linen')", lambda: old_search("linen")),
      ("item_sources([2589])", ONLINE)], "no",
     [("lookup('linnen cloth')", lambda: S.lookup("linnen cloth"))], "yes"),
    ("What level is Gnarlpine Ambusher?",
     [("search_forever_db('gnarlpine ambusher')", lambda: old_search("gnarlpine ambusher"))], "yes",
     [("lookup('gnarlpine ambusher')", lambda: S.lookup("gnarlpine ambusher"))], "yes"),
    ("Where is Mankrik?",
     [("search_forever_db('mankrik')", lambda: old_search("mankrik"))], "yes",
     [("lookup('mankrik')", lambda: S.lookup("mankrik"))], "yes"),
    ("What quests can I do at 23 in Wetlands?",
     [("available_quests(zone='Wetlands')", lambda: S.available_quests(zone="Wetlands"))], "yes",
     [("zone_info('wetlands', level=23)", lambda: S.zone_info("wetlands", level=23))], "yes"),
    ("Who drops the items for Westfall Stew?",
     [("search_forever_db('westfall stew', kind='quest')", lambda: old_search("westfall stew", "quest")),
      ("quest_details([36, 38])", lambda: S.quest_details([36, 38])), ("item_sources([729, 730, 731])", ONLINE)], "no",
     [("lookup('westfall stew quest')", lambda: S.lookup("westfall stew quest"))], "yes"),
    ("I'm stuck on The Night Watch (by name)",
     [("search_forever_db('the night watch')", lambda: old_search("the night watch")), ("get_character()", lambda: S.get_character()),
      ("quest_details([56])", lambda: S.quest_details([56]))], "yes",
     [("lookup('the night watch')", lambda: S.lookup("the night watch"))], "yes"),
    ("Where's the nearest innkeeper?",
     [("find_npc_service('innkeeper')", lambda: old_find_service("innkeeper"))], "yes",
     [("lookup('nearest innkeeper')", lambda: S.lookup("nearest innkeeper"))], "yes"),
    ("What's the Horde flight path in Ashenvale? (Alliance character)",
     [("find_npc_service('flight master', zone='Ashenvale') -> Alliance, other zones", lambda: old_find_service("flight master", "Ashenvale")),
      ("search_forever_db('wind rider master')", lambda: old_search("wind rider master"))], "partial",
     [("lookup('horde flight master ashenvale')", lambda: S.lookup("horde flight master ashenvale"))], "yes"),
    ("Is Murloc Eye worth selling or keeping?",
     [("search_forever_db('murloc eye')", lambda: old_search("murloc eye")), ("get_prices([730])", lambda: S.get_prices([730])),
      ("everlook_query('... uses of item 730')", ONLINE)], "no",
     [("item_info(['murloc eye'])", lambda: S.item_info(["murloc eye"]))], "yes"),
    ("How do I get to Shadowfang Keep?",
     [("search_forever_db('shadowfang keep') -> empty", lambda: old_search("shadowfang keep")),
      ("search_forever_db('shadowfang')", lambda: old_search("shadowfang")), ("quest_details([1098])", lambda: S.quest_details([1098])),
      ("web search: entrance", ONLINE)], "no",
     [("lookup('shadowfang keep')", lambda: S.lookup("shadowfang keep")), ("web search: entrance coordinates", ONLINE)], "partial"),
    ("Where is Hogger? (typed 'hoggers')",
     [("search_forever_db('hoggers') -> empty", lambda: old_search("hoggers")), ("search_forever_db('hogger')", lambda: old_search("hogger"))], "yes",
     [("lookup('hoggers')", lambda: S.lookup("hoggers"))], "yes"),
    ("Where's Morladim? (no apostrophe)",
     [("search_forever_db('morladim') -> empty", lambda: old_search("morladim")), ("search_forever_db('mor ladim')", lambda: old_search("mor ladim"))],
     "yes", [("lookup('morladim')", lambda: S.lookup("morladim"))], "yes"),
    ("What's in Thunderbluff? (joined words)",
     [("search_forever_db('thunderbluff') -> empty", lambda: old_search("thunderbluff")),
      ("search_forever_db('thunder bluff')", lambda: old_search("thunder bluff"))], "partial",
     [("lookup('thunderbluff')", lambda: S.lookup("thunderbluff"))], "yes"),
    ("What should I do now? (start of a session)",
     [("get_character()", lambda: S.get_character()), ("recommend_zones()", lambda: S.recommend_zones()),
      ("available_quests(zone='Duskwood')", lambda: S.available_quests(zone="Duskwood")), ("quest_details([56, 165])", lambda: S.quest_details([56, 165]))],
     "yes", [("answer_context()", lambda: S.answer_context())], "yes"),
    ("How much XP is Red Silk Bandanas?",
     [("search_forever_db('red silk bandanas')", lambda: old_search("red silk bandanas")), ("get_quest_xp([214])", lambda: S.get_quest_xp([214]))],
     "yes", [("lookup('red silk bandanas')", lambda: S.lookup("red silk bandanas"))], "yes"),
    ("Which quests does Mankrik give?",
     [("search_forever_db('mankrik')", lambda: old_search("mankrik")), ("everlook_query('quests | where giver has mankrik')", ONLINE)], "no",
     [("lookup('mankrik')", lambda: S.lookup("mankrik"))], "yes"),
    ("Where do I train Herbalism?",
     [("find_npc_service('herbalism trainer')", lambda: old_find_service("herbalism trainer"))], "yes",
     [("lookup('herbalism trainer')", lambda: S.lookup("herbalism trainer"))], "yes"),
    ("Where should I level at 23?",
     [("recommend_zones()", lambda: S.recommend_zones())], "yes",
     [("recommend_zones()", lambda: S.recommend_zones())], "yes"),
    ("Where can I find Silverleaf?",
     [("search_forever_db('silverleaf')", lambda: old_search("silverleaf")), ("item_sources([765])", ONLINE),
      ("gathering_spots('Westfall') (zone guessed)", lambda: S.gathering_spots("Westfall"))], "partial",
     [("lookup('silverleaf')", lambda: S.lookup("silverleaf"))], "yes"),
    ("What can I make with Linen Cloth?",
     [("search_forever_db('linen cloth')", lambda: old_search("linen cloth")), ("profession_plan('tailoring', 1)", lambda: S.profession_plan("tailoring", 1)),
      ("everlook_query('... reagent linen cloth')", ONLINE)], "partial",
     [("item_info(['linen cloth'])", lambda: S.item_info(["linen cloth"]))], "yes"),
    ("Where do I turn in The Hermit?",
     [("search_forever_db('the hermit', kind='quest')", lambda: old_search("the hermit", "quest")), ("quest_details([165])", lambda: S.quest_details([165]))],
     "yes", [("lookup('the hermit')", lambda: S.lookup("the hermit"))], "yes"),
    ("Best camp for The Night Watch at my level?",
     [("search_forever_db('the night watch')", lambda: old_search("the night watch")), ("quest_spots(56)", lambda: S.quest_spots(56))], "yes",
     [("quest_details(['The Night Watch'])", lambda: S.quest_details(["The Night Watch"]))], "yes"),
    ("What level are Defias Pillagers and where do they spawn?",
     [("search_forever_db('defias pillager')", lambda: old_search("defias pillager")), ("npc_info([589])", ONLINE)], "partial",
     [("lookup('defias pillager')", lambda: S.lookup("defias pillager"))], "yes"),
    ("Where's a banker in Stormwind?",
     [("find_npc_service('banker', zone='Stormwind City') -> id order", lambda: old_find_service("banker", "Stormwind City"))], "check",
     [("lookup('banker in stormwind')", lambda: S.lookup("banker in stormwind"))], "yes"),
]


def run(steps):
    calls = online = chars = 0
    for _, fn in steps:
        calls += 1
        if fn is ONLINE:
            online += 1
            continue
        chars += len(json.dumps(fn(), default=str))
    return calls, online, chars


def main():
    rows, tot = [], {"bc": 0, "bo": 0, "bs": 0, "ac": 0, "ao": 0, "as": 0, "by": 0, "ay": 0}
    with mock.patch.object(game, "load_character", side_effect=lambda *a, **k: copy.deepcopy(CHAR)), \
         mock.patch.object(game, "tsm_prices", return_value=({}, {})), mock.patch.object(game, "read_plan", return_value=dict(game.EMPTY_PLAN)):
        for i, (q, before, b_ok, after, a_ok) in enumerate(QUESTIONS, 1):
            if b_ok == "check":   # the old zone ordering: did the first answer land in the zone?
                got = before[0][1]()
                b_ok = "yes" if got and (got[0]["at"] or {}).get("zone") == "Stormwind City" else "no"
            bc, bo, bs = run(before)
            ac, ao, as_ = run(after)
            for k, v in (("bc", bc), ("bo", bo), ("bs", bs), ("ac", ac), ("ao", ao), ("as", as_)):
                tot[k] += v
            tot["by"] += b_ok == "yes"
            tot["ay"] += a_ok == "yes"
            rows.append(f"| {i} | {q} | {bc} ({bo} online) | {bs:,} | {b_ok} | {ac} ({ao} online) | {as_:,} | {a_ok} |")
            path = f"*before:* {' -> '.join(s[0] for s in before)}<br>*after:* {' -> '.join(s[0] for s in after)}".replace("|", "\\|")
            rows.append(f"|   | {path} | | | | | | |")
    print("| # | Question | Before: calls | chars | answered offline | After: calls | chars | answered offline |")
    print("|---|---|---|---|---|---|---|---|")
    print("\n".join(rows))
    n = len(QUESTIONS)
    print(f"\n**Totals ({n} questions):** before {tot['bc']} calls ({tot['bo']} online), {tot['bs']:,} chars offline, "
          f"{tot['by']} answered fully offline; after {tot['ac']} calls ({tot['ao']} online), {tot['as']:,} chars, "
          f"{tot['ay']} answered fully offline. Average calls per question: {tot['bc'] / n:.2f} -> {tot['ac'] / n:.2f}.")


if __name__ == "__main__":
    main()
