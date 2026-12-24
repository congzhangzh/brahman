"""The workbench's meter: how much of the last days' work was digital, and how much human.

Counted from the records the buddy already keeps, never estimated:

- **digital**: what agents and the buddy did. A run that worked (an agent turn, a post, an
  act; a check that found nothing does not count), a short story's mark, a long story's turn.
- **human**: what the owner decided or said. A chat message, an ask answered (not one STOP
  closed), a short story's reply or stop, a long story's message, start, or Allow / Deny.

Neither side is the goal: the meter shows the mix, part digital and part human. The page
shows two windows (2026-11-10, the owner: "the last 7 days, and all of it"): the last DAYS
days, which rise and fall with the work, and everything since the first record.
"""

import json
import time
from pathlib import Path

from . import long_stories as longs, short_stories as shorts

DAYS = 7
WORKED = {"agent", "post", "act", "render"}  # steps that mean a run did something
_KEPT: dict[str, tuple[int, list[tuple[str, bool, bool]]]] = {}  # a day's folder → (its mtime, what its runs say)


def _day(folder: Path) -> list[tuple[str, bool, bool]]:
    """(started, did it work, is it a chat message) per run of one day. A day is read again only when its folder
    changed: every write of a record is a rename into it (runs.py), so that moves the folder's time. 2026-12-24:
    11,600 records were read twice a minute, 144 MB from the disk, and the page's answer waited 7-14 s for them."""
    stamp = folder.stat().st_mtime_ns  # before the read: a change in between is read again next time
    had = _KEPT.get(str(folder))
    if had and had[0] == stamp:
        return had[1]
    out = []
    for f in folder.glob("*.json"):
        try:
            r = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        out.append((r.get("started", ""), bool({s.get("step") for s in r.get("steps", [])} & WORKED), r.get("kind") == "chat"))
    if time.time_ns() - stamp > 2_000_000_000:  # a folder written just now may change again within the same clock tick
        _KEPT[str(folder)] = (stamp, out)
    return out


def meter(state: Path, days: int | None = DAYS) -> dict:
    """The counts since `days` ago (None: since the first record); "since" is where the
    window starts: the first record's time for all of it."""
    since = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(time.time() - days * 86400)) if days else ""
    first = ""
    digital = human = 0
    for d in sorted((state / "runs").glob("*")):
        if d.name < since[:10] or not d.is_dir():
            continue
        for started, worked, chat in _day(d):
            if started < since:
                continue
            first = min(first or started, started or first)
            digital += worked
            human += chat  # a message the owner sent
    for f in (state / "asks").glob("*.json") if (state / "asks").exists() else []:
        try:
            a = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if a.get("answer") and not a["answer"].get("stopped") and a["answer"].get("at", "") >= since:
            human += 1
    for s in shorts.shown(state):  # the view mode's: the page's meter counts no hidden work
        first = min(first or s["started"], s["started"]) if s["started"] >= since else first
        digital += sum(1 for m in s["marks"] if (m.get("at") or "") >= since)
        human += sum(1 for r in s.get("replies", []) if r["at"] >= since)
        human += bool(s.get("stop") and s["stop"]["at"] >= since)
    for s in longs.all_stories(state):
        for e in s.get("events", []):
            if e["at"] >= since:
                digital += e["step"] == "turn"
                human += e["step"] in ("say", "new", "decide")
    total = digital + human
    return {"digital": digital, "human": human, "days": days, "since": since or first,
            "digital_pct": round(100 * digital / total) if total else 0,
            "human_pct": 100 - round(100 * digital / total) if total else 0}
