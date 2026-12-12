"""A small JSON file cache shared by the EverlookDB and Battle.net lookups.

    {kind: {key: value}, "_t": {kind: {key: unix time it was stored}}}

Values stay exactly what the site gave (tools/bake_db.py reads everlook_cache.json directly), and the
time stamps sit beside them. A miss (None, e.g. a 404) expires after `miss_ttl` so an id the site
adds later is found; a hit is kept (`hit_ttl` None) unless told otherwise. Entries from before the
stamps existed count as fresh hits and as expired misses.

Safe across threads (MCP tool calls run in worker threads) and across processes (the MCP server
and the companion share the file): saving re-reads the file and merges in only what this process
stored since its last save, then writes a temp file next to it and swaps it in.
"""
from __future__ import annotations

import contextlib
import json
import os
import tempfile
import threading
import time
from pathlib import Path

STAMPS = "_t"


class JsonCache:
    def __init__(self, path: str | os.PathLike, miss_ttl: float = 7 * 86400, hit_ttl: float | None = None):
        self.path = Path(path)
        self.miss_ttl, self.hit_ttl = miss_ttl, hit_ttl
        self._lock = threading.RLock()
        self._data: dict | None = None
        self._dirty: dict[tuple[str, str], tuple[object, float]] = {}

    def _read(self) -> dict:
        try:
            with open(self.path, encoding="utf-8") as f:
                d = json.load(f)
            return d if isinstance(d, dict) else {}
        except (OSError, ValueError):
            return {}

    def data(self) -> dict:
        """The whole cache (read-only use: counts, bulk readers)."""
        with self._lock:
            if self._data is None:
                self._data = self._read()
            return self._data

    def fresh(self, kind: str, key: str) -> tuple[bool, object]:
        """(True, value) when a usable entry is cached, else (False, None)."""
        with self._lock:
            d = self.data()
            table = d.get(kind)
            if not isinstance(table, dict) or key not in table:
                return False, None
            value = table[key]
            stamp = ((d.get(STAMPS) or {}).get(kind) or {}).get(key)
            age = time.time() - stamp if isinstance(stamp, (int, float)) else None
            if value is None:
                ok = age is not None and age < self.miss_ttl
            else:
                ok = age is None or self.hit_ttl is None or age < self.hit_ttl
            return ok, (value if ok else None)

    def put(self, kind: str, key: str, value) -> None:
        now = time.time()
        with self._lock:
            d = self.data()
            d.setdefault(kind, {})[key] = value
            d.setdefault(STAMPS, {}).setdefault(kind, {})[key] = now
            self._dirty[(kind, key)] = (value, now)

    @property
    def dirty(self) -> int:
        return len(self._dirty)

    def save(self) -> None:
        with self._lock:
            if not self._dirty:
                return
            merged = self._read()  # what other processes saved meanwhile
            for (kind, key), (value, stamp) in self._dirty.items():
                table = merged.get(kind)
                if not isinstance(table, dict):
                    table = merged[kind] = {}
                table[key] = value
                merged.setdefault(STAMPS, {}).setdefault(kind, {})[key] = stamp
            self.path.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(prefix=self.path.name + ".", suffix=".tmp", dir=self.path.parent)
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as f:
                    json.dump(merged, f)
                os.replace(tmp, self.path)
            except BaseException:
                with contextlib.suppress(OSError):
                    os.unlink(tmp)
                raise
            self._data = merged
            self._dirty.clear()
