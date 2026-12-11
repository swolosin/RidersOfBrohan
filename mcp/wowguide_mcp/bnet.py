"""Battle.net Game Data API client for WoW Forever.

Credentials live in Windows Credential Manager (generic credential
"wow-forever-guide-battlenet": user = Client ID, password = Client Secret), created with
    cmdkey /generic:wow-forever-guide-battlenet /user:<CLIENT_ID> /pass
or in env vars BNET_CLIENT_ID / BNET_CLIENT_SECRET. The secret is never printed or written.

Forever namespaces are undocumented (community-probed): static-forever-<region>,
dynamic-forever-<region>, profile-forever-<region>.

    python -m wowguide_mcp.bnet probe      # which Forever endpoints answer
"""
from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import os
import sys
import base64
import json
import time
import urllib.error
import urllib.parse
import urllib.request

CRED_TARGET = "wow-forever-guide-battlenet"
REGION = os.environ.get("BNET_REGION", "us")
_token: dict = {}


def _cred_from_windows() -> tuple[str, str] | None:
    if sys.platform != "win32":
        return None

    class CREDENTIAL(ctypes.Structure):
        _fields_ = [("Flags", wt.DWORD), ("Type", wt.DWORD), ("TargetName", wt.LPWSTR),
                    ("Comment", wt.LPWSTR), ("LastWritten", wt.FILETIME),
                    ("CredentialBlobSize", wt.DWORD), ("CredentialBlob", ctypes.POINTER(ctypes.c_ubyte)),
                    ("Persist", wt.DWORD), ("AttributeCount", wt.DWORD), ("Attributes", ctypes.c_void_p),
                    ("TargetAlias", wt.LPWSTR), ("UserName", wt.LPWSTR)]

    advapi = ctypes.windll.advapi32
    pcred = ctypes.POINTER(CREDENTIAL)()
    if not advapi.CredReadW(CRED_TARGET, 1, 0, ctypes.byref(pcred)):  # 1 = CRED_TYPE_GENERIC
        return None
    try:
        c = pcred.contents
        blob = ctypes.string_at(c.CredentialBlob, c.CredentialBlobSize)
        # cmdkey stores the password as UTF-16LE
        secret = blob.decode("utf-16-le") if b"\x00" in blob else blob.decode()
        return c.UserName, secret
    finally:
        advapi.CredFree(pcred)


def credentials() -> tuple[str, str]:
    cid, sec = os.environ.get("BNET_CLIENT_ID"), os.environ.get("BNET_CLIENT_SECRET")
    if cid and sec:
        return cid, sec
    c = _cred_from_windows()
    if not c:
        raise RuntimeError(f"No Battle.net API credentials. Run: cmdkey /generic:{CRED_TARGET} /user:<CLIENT_ID> /pass")
    return c


def token() -> str:
    if _token.get("exp", 0) > time.time() + 60:
        return _token["access"]
    cid, sec = credentials()
    req = urllib.request.Request("https://oauth.battle.net/token", data=b"grant_type=client_credentials",
                                 headers={"Authorization": "Basic " + base64.b64encode(f"{cid}:{sec}".encode()).decode(),
                                          "Content-Type": "application/x-www-form-urlencoded"})
    with urllib.request.urlopen(req, timeout=20) as r:
        j = json.loads(r.read())
    _token.update(access=j["access_token"], exp=time.time() + j.get("expires_in", 3600))
    return _token["access"]


class Resp:
    def __init__(self, status_code: int, text: str):
        self.status_code, self.text = status_code, text

    def json(self):
        return json.loads(self.text)


def get(path: str, namespace: str = "static", **params) -> Resp:
    ns = namespace if "-" in namespace else f"{namespace}-forever-{REGION}"
    q = urllib.parse.urlencode({"namespace": ns, "locale": "en_US", **params})
    req = urllib.request.Request(f"https://{REGION}.api.blizzard.com{path}?{q}",
                                 headers={"Authorization": f"Bearer {token()}"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return Resp(r.status, r.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        return Resp(e.code, e.read().decode("utf-8", "replace"))


# Cached lookups (quest data is static per game build) -----------------------------------
CACHE = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "WoWForeverGuide", "bnet_cache.json")
_cache: dict | None = None


def _load() -> dict:
    global _cache
    if _cache is None:
        try:
            with open(CACHE, encoding="utf-8") as f:
                _cache = json.load(f)
        except (OSError, ValueError):
            _cache = {}
    return _cache


def _save() -> None:
    os.makedirs(os.path.dirname(CACHE), exist_ok=True)
    tmp = CACHE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(_cache, f)
    os.replace(tmp, CACHE)


def available() -> bool:
    try:
        credentials()
        return True
    except RuntimeError:
        return False


def quest(qid: int) -> dict | None:
    """Blizzard's official Forever record for a quest: title, zone, faction/level/prereq
    requirements, XP, money, reputation, item rewards. None if Blizzard doesn't know the ID."""
    c = _load().setdefault("quest", {})
    k = str(int(qid))
    if k not in c:
        r = get(f"/data/wow/quest/{k}")
        if r.status_code == 404:
            c[k] = None
        elif r.status_code == 200:
            j = r.json()
            rw = j.get("rewards") or {}
            req = j.get("requirements") or {}
            c[k] = {
                "id": j["id"], "title": j.get("title"), "zone": (j.get("area") or {}).get("name"),
                "category": (j.get("category") or {}).get("name"),
                "description": (j.get("description") or "")[:600],
                "faction": (req.get("faction") or {}).get("name"),
                "min_level": req.get("min_character_level"), "max_level": req.get("max_character_level"),
                "requires_quests": [q.get("id") for q in (req.get("quests") or []) if isinstance(q, dict)],
                "xp": rw.get("experience"), "money_copper": (rw.get("money") or {}).get("value"),
                "reputation": [{"faction": (x.get("reward") or {}).get("name"), "value": x.get("value")}
                               for x in rw.get("reputations") or []],
                "items": [((x.get("item") or {}).get("name")) for x in (rw.get("items") or {}).get("items", [])],
                "choice_items": [((x.get("item") or {}).get("name")) for x in (rw.get("items") or {}).get("choice_of", [])],
            }
        else:
            raise RuntimeError(f"Blizzard API {r.status_code} for quest {k}: {r.text[:120]}")
        _save()
    return c[k]


def zone_quests(zone: str) -> list[dict]:
    """Every quest Blizzard lists for a zone (id + title)."""
    c = _load().setdefault("zone", {})
    key = zone.lower()
    if key not in c:
        areas = c.get("_areas")
        if not areas:
            areas = {a["name"].lower(): a["id"] for a in get("/data/wow/quest/area/index").json()["areas"]}
            c["_areas"] = areas
        aid = areas.get(key)
        if aid is None:
            raise ValueError(f"unknown zone {zone!r}; Blizzard knows e.g. {sorted(areas)[:10]}")
        qs = get(f"/data/wow/quest/area/{aid}").json().get("quests", [])
        c[key] = [{"id": q["id"], "title": q["name"]} for q in qs]
        _save()
    return c[key]


def check_waypoints(wps: list[dict]) -> tuple[list[str], list[str]]:
    """(errors, warnings) for the quest IDs a plan uses. Errors = IDs Blizzard doesn't know."""
    errors, warns = [], []
    for i, w in enumerate(wps, 1):
        for k in ("pickup", "done", "turnin"):
            v = w.get(k)
            for qid in (v if isinstance(v, list) else [v] if v is not None else []):
                q = quest(int(qid))
                if q is None:
                    errors.append(f"waypoint {i} ({w.get('title')!r}): {k}={qid} is not a quest Blizzard knows in Forever")
                    continue
                title = (w.get("title") or "") + " " + (w.get("note") or "")
                if q["title"] and q["title"].lower() not in title.lower():
                    warns.append(f"waypoint {i}: {k}={qid} is {q['title']!r} ({q['zone']}) - title/note doesn't mention it")
    return errors, warns


PROBES = [
    ("static", "/data/wow/quest/index"),
    ("static", "/data/wow/quest/56"),          # The Night Watch (classic id)
    ("static", "/data/wow/quest/96139"),       # The Valor Family (Forever id)
    ("static", "/data/wow/quest/area/index"),
    ("static", "/data/wow/quest/category/index"),
    ("static", "/data/wow/item/2589"),         # Linen Cloth
    ("static", "/data/wow/creature/46"),       # Murloc Forager
    ("static", "/data/wow/creature-family/index"),
    ("static", "/data/wow/playable-class/index"),
    ("static", "/data/wow/spell/589"),         # Shadow Word: Pain
    ("static", "/data/wow/talent-tree/index"),
    ("static", "/data/wow/journal-instance/index"),
    ("dynamic", "/data/wow/connected-realm/index"),
    ("dynamic", "/data/wow/auctions/commodities"),
    ("dynamic", "/data/wow/token/index"),
]


def probe() -> None:
    token()
    print(f"token OK (region {REGION})")
    for ns, path in PROBES:
        try:
            r = get(path, ns)
            body = r.text
            hint = ""
            if r.status_code == 200:
                j = r.json()
                keys = [k for k in j if k != "_links"][:8]
                hint = f"keys={keys}"
                for k in ("name", "title"):
                    if isinstance(j.get(k), str):
                        hint += f" {k}={j[k]!r}"
                if isinstance(j.get("auctions"), list):
                    hint += f" auctions={len(j['auctions'])}"
            else:
                hint = body[:80].replace("\n", " ")
            print(f"{r.status_code}  {ns:7} {path:38} {hint}")
        except Exception as e:  # noqa: BLE001
            print(f"ERR  {ns:7} {path:38} {type(e).__name__}: {e}"[:160])


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "probe":
        probe()
    else:
        print(__doc__)
