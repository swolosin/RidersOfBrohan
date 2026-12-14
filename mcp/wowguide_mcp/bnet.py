"""Battle.net Game Data API client for WoW Forever.

Credentials live in the OS password store under "wow-forever-guide-battlenet"
(account = Client ID, password = Client Secret). Create once (each prompts for the secret):
    Windows  cmdkey /generic:wow-forever-guide-battlenet /user:<CLIENT_ID> /pass
    macOS    security add-generic-password -s wow-forever-guide-battlenet -a <CLIENT_ID> -w
    Linux    secret-tool store --label="WoW guide Battle.net" service wow-forever-guide-battlenet client_id <CLIENT_ID>
or set env vars BNET_CLIENT_ID / BNET_CLIENT_SECRET. The secret is never printed or written.

Forever namespaces are undocumented (community-probed): static-forever-<region>,
dynamic-forever-<region>, profile-forever-<region>.

    python -m wowguide_mcp.bnet probe      # which Forever endpoints answer
"""
from __future__ import annotations

import base64
import ctypes
import ctypes.wintypes as wt
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

from . import wowpaths
from .cache import JsonCache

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


def _run_quiet(cmd: list[str]) -> str | None:
    """Output of a password-store command, or None. Output is never logged or echoed."""
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=15, check=False)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout if r.returncode == 0 else None


def _cred_from_mac() -> tuple[str, str] | None:
    attrs = _run_quiet(["security", "find-generic-password", "-s", CRED_TARGET])
    secret = _run_quiet(["security", "find-generic-password", "-s", CRED_TARGET, "-w"])
    m = re.search(r'"acct"<blob>="([^"]*)"', attrs or "")
    return (m.group(1), secret.rstrip("\n")) if m and secret else None


def _cred_from_linux() -> tuple[str, str] | None:
    out = _run_quiet(["secret-tool", "search", "--unlock", "service", CRED_TARGET])
    if not out:
        return None
    cid = re.search(r"^attribute\.client_id = (.+)$", out, re.M)
    sec = re.search(r"^secret = (.+)$", out, re.M)
    return (cid.group(1).strip(), sec.group(1).strip()) if cid and sec else None


SETUP_HINT = {
    "windows": f"cmdkey /generic:{CRED_TARGET} /user:<CLIENT_ID> /pass",
    "mac": f"security add-generic-password -s {CRED_TARGET} -a <CLIENT_ID> -w",
    "linux": f'secret-tool store --label="WoW guide Battle.net" service {CRED_TARGET} client_id <CLIENT_ID>',
}


def credentials() -> tuple[str, str]:
    cid, sec = os.environ.get("BNET_CLIENT_ID"), os.environ.get("BNET_CLIENT_SECRET")
    if cid and sec:
        return cid, sec
    s = wowpaths.system()
    c = _cred_from_windows() if s == "windows" else _cred_from_mac() if s == "mac" else _cred_from_linux()
    if not c:
        raise RuntimeError(f"No Battle.net API credentials. Run: {SETUP_HINT[s]}")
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


# Cached lookups (quest data is static per game build; unknown ids are asked again after a week) --
CACHE = str(wowpaths.data_dir() / "bnet_cache.json")
_store = JsonCache(CACHE)
_available: bool | None = None


def available() -> bool:
    """Are Battle.net credentials set up? Asked once per process: on macOS / Linux each check runs
    `security` / `secret-tool`, and set_plan asks on every call."""
    global _available
    if _available is None:
        try:
            credentials()
            _available = True
        except RuntimeError:
            _available = False
    return _available


def quest(qid: int) -> dict | None:
    """Blizzard's official Forever record for a quest: title, zone, faction/level/prereq
    requirements, XP, money, reputation, item rewards. None if Blizzard doesn't know the ID."""
    k = str(int(qid))
    ok, value = _store.fresh("quest", k)
    if not ok:
        r = get(f"/data/wow/quest/{k}")
        if r.status_code == 404:
            value = None
        elif r.status_code == 200:
            j = r.json()
            rw = j.get("rewards") or {}
            req = j.get("requirements") or {}
            value = {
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
        _store.put("quest", k, value)
        _store.save()
    return value


def zone_quests(zone: str) -> list[dict]:
    """Every quest Blizzard lists for a zone (id + title)."""
    key = zone.lower()
    ok, quests = _store.fresh("zone", key)
    if not ok:
        ok, areas = _store.fresh("zone", "_areas")
        if not areas:
            areas = {a["name"].lower(): a["id"] for a in get("/data/wow/quest/area/index").json()["areas"]}
            _store.put("zone", "_areas", areas)
        aid = areas.get(key)
        if aid is None:
            raise ValueError(f"unknown zone {zone!r}; Blizzard knows e.g. {sorted(areas)[:10]}")
        qs = get(f"/data/wow/quest/area/{aid}").json().get("quests", [])
        quests = [{"id": q["id"], "title": q["name"]} for q in qs]
        _store.put("zone", key, quests)
        _store.save()
    return quests


def check_waypoints(wps: list[dict]) -> tuple[list[str], list[str]]:
    """(errors, warnings) for the quest IDs a plan uses. Errors = IDs Blizzard doesn't know."""
    errors, warns = [], []
    for i, w in enumerate(wps, 1):
        for k in ("pickup", "done", "turnin"):
            v = w.get(k)
            for qid in (v if isinstance(v, list) else [v] if v is not None else []):
                try:
                    n = int(qid)
                except (TypeError, ValueError):
                    errors.append(f"waypoint {i} ({w.get('title')!r}): {k}={qid!r} is not a quest ID (a whole number)")
                    continue
                try:
                    q = quest(n)
                except (OSError, RuntimeError, ValueError, KeyError) as e:
                    # offline, bad credentials (401), Blizzard down: the check is a help, never a gate
                    warns.append(f"Blizzard check skipped ({type(e).__name__}: {str(e)[:120]}); quest IDs not verified")
                    return errors, warns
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
