#!/usr/bin/env python3
"""stale-stories: the running short stories nobody is working on (chief-rounds).

A running short story is STALE when both hold:
  - no event (mark/note/plan) for at least --hours (default 48), and
  - its owner (`who`) is not a live agent in `pys-agents`.

Default: list only (read-only). With --close (only on the owner's word): end each one through
`buddy-short done N --failed --note ...` (the buddy's own command, so the cards update; nothing is deleted, the story
file and its last line stay). --failed because the work did not finish; the note says it is stale, not a failure.
The close log goes to --log (default $CHIEF_ROUNDS_DIR, else ${XDG_STATE_HOME:-~/.local/state}/chief-rounds).

Usage:  python3 -I stale-stories.py [--hours 48] [--close] [--log DIR]
"""
import argparse
import datetime as dt
import glob
import json
import os
import subprocess
import sys

STATE = os.environ.get("XDG_STATE_HOME") or os.path.expanduser("~/.local/state")
STORE = os.path.join(STATE, "work_brahman", "short_stories")


def chief_dir():
    """The chief's folder: rounds.log and the stale-close logs."""
    return os.environ.get("CHIEF_ROUNDS_DIR") or os.path.join(STATE, "chief-rounds")


def run(argv):
    return subprocess.run(argv, capture_output=True, text=True, encoding="utf-8", errors="replace")


def parse(t):
    return dt.datetime.strptime(t, "%Y-%m-%dT%H:%M:%S%z")


def live_names():
    out = run(["pys-agents"]).stdout
    names = set()
    for line in out.splitlines()[1:]:
        names.update(line.split())  # coarse: any word on an agent row (title, NAME column)
    return names


def running_stories():
    now = dt.datetime.now(dt.timezone.utc)
    for f in glob.glob(os.path.join(STORE, "*.json")):
        with open(f, encoding="utf-8") as fh:
            s = json.load(fh)
        if s.get("status") != "running" or s.get("ended"):
            continue
        events = [e for e in (s.get("events") or []) if isinstance(e, dict)]
        times = [parse(e["at"]) for e in events if e.get("at")] + [parse(s["started"])]
        idle_h = (now - max(times)).total_seconds() / 3600
        last = events[-1].get("text", "") if events else ""
        yield {"id": s["id"], "who": s.get("who") or "", "title": s.get("title", ""),
               "idle_h": idle_h, "last": last}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--hours", type=float, default=48.0)
    ap.add_argument("--close", action="store_true", help="end the stale ones (default: list only)")
    ap.add_argument("--log", default=None, help="folder for the dated log (with --close; default: the chief's folder)")
    a = ap.parse_args(argv)
    a.log = a.log or chief_dir()

    live = live_names()
    rows = sorted(running_stories(), key=lambda r: -r["idle_h"])
    stale = [r for r in rows if r["idle_h"] >= a.hours and r["who"] not in live]
    kept = [r for r in rows if r not in stale]

    lines = []
    for r in stale:
        lines.append(f"STALE #{r['id']:<4} idle {r['idle_h']:6.1f}h  who={r['who']} (not live) | {r['title'][:60]}"
                     f" | {r['last'][:100]}")
    for r in kept:
        why = "owner live" if r["who"] in live else f"idle < {a.hours:g}h"
        lines.append(f"keep  #{r['id']:<4} idle {r['idle_h']:6.1f}h  who={r['who']} ({why}) | {r['title'][:60]}")
    print("\n".join(lines) or "no running stories")
    print(f"-- {len(stale)} stale, {len(kept)} kept (threshold {a.hours:g}h)")

    if not a.close or not stale:
        return 0
    os.makedirs(a.log, exist_ok=True)
    path = os.path.join(a.log, "stale-close." + dt.datetime.now().strftime("%Y%m%d-%H%M") + ".txt")
    if os.path.exists(path):
        print(f"refusing to overwrite {path}", file=sys.stderr)
        return 1
    rc = 0
    with open(path, "w", encoding="utf-8") as log:
        log.write("\n".join(lines) + "\n--- closing ---\n")
        for r in stale:
            note = (f"stale, not a failure: closed on the owner's word "
                    f"({dt.date.today().isoformat()}): idle {r['idle_h']:.1f}h, owner {r['who']} not running; "
                    f"the last line above stays the record")
            p = run(["buddy-short", "done", str(r["id"]), "--failed", "--note", note])
            log.write(p.stdout + p.stderr + f"#{r['id']} exit {p.returncode}\n")
            print(f"#{r['id']} exit {p.returncode}")
            rc = rc or p.returncode
    print(f"log: {path}")
    return rc


if __name__ == "__main__":
    sys.exit(main())
