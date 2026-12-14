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
        self._seen: tuple[int, int] | None = None  # the file as we last read or wrote it

    def _read(self) -> dict | None:
        """The file's contents; {} when there is no file; None when it exists but can't be read
        right now (locked by the other process mid-swap on Windows, cut short): callers then keep
        what they have rather than treat the cache as empty."""
        try:
            with open(self.path, encoding="utf-8") as f:
                d = json.load(f)
            return d if isinstance(d, dict) else None
        except FileNotFoundError:
            return {}
        except (OSError, ValueError):
            return None

    def _stamp(self) -> tuple[int, int] | None:
        try:
            st = os.stat(self.path)
            return st.st_mtime_ns, st.st_size
        except OSError:
            return None

    def data(self) -> dict:
        """The whole cache (read-only use: counts, bulk readers)."""
        with self._lock:
            if self._data is None:
                self._data = self._read() or {}
                self._seen = self._stamp()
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
            # What other processes saved meanwhile: re-read only when the file changed since we last
            # saw it (the crawl cache is large and the server saves after every miss). An unreadable
            # file merges into what we hold in memory, never into an empty cache.
            current = self._data if self._data is not None else {}
            if self._data is None or self._stamp() != self._seen:
                fresh = self._read()
                merged = fresh if fresh is not None else json.loads(json.dumps(current))
                if fresh is not None and self._data is not None:
                    for kind, table in self._data.items():
                        if isinstance(table, dict) and not isinstance(merged.get(kind), dict):
                            merged[kind] = {}
            else:
                merged = current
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
            self._seen = self._stamp()
            self._data = merged
            self._dirty.clear()
