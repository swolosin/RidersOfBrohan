"""Compare our quest and creature names with what this PC's game client has seen.

    uv run --directory mcp python ../tools/check_cache.py

The client keeps every quest and creature the server told it about in _forever_/Cache/WDB. That's the
live game's own text, so a different name there is a mistake in our data: correct it in
RidersOfBrohan_Data/Fixes.lua with the build and date this prints. Reads only; nothing leaves the PC
and nothing is written. Play for a while first: it only knows what you've met.
"""
from __future__ import annotations

import re
import struct
import sys
from collections.abc import Iterator
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "mcp"))
from wowguide_mcp import db, wowpaths  # noqa: E402

HEADER = 24  # signature, build, locale, record size, record version, cache version (4 bytes each)


def build(data: bytes) -> int:
    return struct.unpack("<I", data[4:8])[0]


def records(data: bytes) -> Iterator[tuple[int, bytes]]:
    at = HEADER
    while at + 8 <= len(data):
        i, size = struct.unpack("<II", data[at:at + 8])
        if not size or at + 8 + size > len(data):
            return
        yield i, data[at + 8:at + 8 + size]
        at += 8 + size


def compare(data: bytes, names) -> tuple[int, list[tuple[int, str, str]], int]:
    """(same, [(id, our name, the client's text)], not in our data) for names(id) -> our name or None."""
    same, other, unknown = 0, [], 0
    for i, rec in records(data):
        ours = names(i)
        if ours is None:
            unknown += 1
        elif ours.encode() in rec:
            same += 1
        else:
            text = re.findall(rb"[\x20-\x7e\x80-\xff]{4,}", rec)
            other.append((i, ours, text[0].decode("utf-8", "replace")[:80] if text else "?"))
    return same, other, unknown


def main() -> int:
    wow = wowpaths.find_wow()
    files = sorted(Path(wow).glob("Cache/WDB/*")) if wow else []
    if not files:
        print("No game cache found (Cache/WDB in the _forever_ folder). Play first, then run this again.")
        return 1
    _, ns = db._ns()
    bad = 0
    for folder in files:
        if folder.name not in ("enUS", "enGB"):
            print(f"{folder.name}: skipped (our names are English)")
            continue
        for kind, table in (("creature", ns.npcs), ("quest", ns.quests)):
            f = folder / f"{kind}cache.wdb"
            if not f.exists():
                continue
            data = f.read_bytes()
            same, other, unknown = compare(data, lambda i, t=table: t[i].n if t[i] is not None else None)
            print(f"{kind}s, build {build(data)}: {same} the same, {len(other)} different, {unknown} not in our data")
            for i, ours, theirs in other:
                print(f"  {i}: ours {ours!r}, the client's {theirs!r}")
            bad += len(other)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
