"""A folder of JSON records (`<number>.json`), parsed once and kept in memory, so a look every few
seconds costs a stat per file, not a parse of every story there ever was (2026-12-24: with 773 short
stories, `buddy serve` read and parsed 5 MB several times every 5 s, a third of a core around the clock).

A record is parsed again when its file changed: its time, size or inode. The writers replace a file
whole (write a .tmp, then rename), so a new content is a new inode. **What comes back is shared: read
it, never change it.** Whoever changes a record loads its own copy under its lock (short_stories._change).
CHECK (on in the tests, conftest.py) holds every reader to that.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

CHECK = False
_KEPT: dict[str, dict[str, tuple[tuple, dict]]] = {}  # folder → file → (its stamp, the record)


def _stamp(path: str) -> tuple:
    st = os.stat(path)
    return st.st_mtime_ns, st.st_size, st.st_ino


def _get(path: str, kept: dict, name: str) -> dict:
    stamp = _stamp(path)  # before the read: a change in between is read again next time
    had = kept.get(name)
    if had and had[0] == stamp:
        if CHECK and json.loads(Path(path).read_text(encoding="utf-8")) != had[1] and _stamp(path) == stamp:
            raise AssertionError(f"a shared record was changed in memory: {path}")
        return had[1]
    rec = json.loads(Path(path).read_text(encoding="utf-8"))
    kept[name] = (stamp, rec)
    return rec


def numbered(folder: Path) -> list[dict]:
    """Every <number>.json of the folder, by number. Shared: never change one."""
    base = str(folder)
    kept = _KEPT.setdefault(base, {})
    names = sorted((n for n in os.listdir(base) if n.endswith(".json") and n[:-5].isdigit()), key=lambda n: int(n[:-5]))
    out = [_get(os.path.join(base, n), kept, n) for n in names]
    if len(kept) > len(names):  # a file that went
        for n in set(kept) - set(names):
            kept.pop(n, None)
    return out


def one(folder: Path, number: int) -> dict | None:
    """One record, or None when it isn't there. Shared: never change it."""
    base, name = str(folder), f"{number}.json"
    try:
        return _get(os.path.join(base, name), _KEPT.setdefault(base, {}), name)
    except FileNotFoundError:
        return None
