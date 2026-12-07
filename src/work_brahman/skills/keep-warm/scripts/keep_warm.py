#!/usr/bin/env python3
"""keep-warm: which idle Claude Code sessions need a ping now to keep their prompt cache warm.

A session's prompt cache lives for a TTL (often 1 hour) after its last model call. A ping (one
cross-session message) makes the session run one short turn, which reads its context from the
cache and renews it. A ping is only *needed* when the cache is about to expire: this script finds
those sessions, so the agent pings exactly them, and says when the next check is due.

  keep_warm.py due  [--group G]... [--name N]... [--all] [--ttl 60] [--lead 20] [--rewarm] [--json]
  keep_warm.py log  <text>        append one dated line to the ping log

Verdicts per session: DUE (idle, last call ttl-lead..ttl min ago: ping now), warm (not yet),
cold (older than ttl: the cache is gone already; a ping rebuilds it at full price, so only with
--rewarm), busy (working: its own calls keep it warm), self (this window: never).
Read-only except `log`. No model call: it reads `pys-agents --json` (py-screen) and the tails of
the sessions' transcripts. Without pys it says so and exits 0.
"""
from __future__ import annotations

import argparse
import datetime as dt
import glob
import json
import os
import subprocess
import sys
from pathlib import Path

PING = ("Keep-warm ping: no work and no reply needed; stay as you are. This is not the owner's "
        "message: do not speak it aloud or call a voice tool for it (if a hook asks, answer "
        "'keep-warm ping' and stop).")
TAIL = 512 * 1024  # bytes of a transcript's end read for its last reply
MIN_GAP = 5  # minutes: the next check is never sooner


def log_path(env=os.environ) -> Path:
    base = env.get("XDG_STATE_HOME") or str(Path.home() / ".local" / "state")
    return Path(base) / "keep-warm" / "pings.log"


def agents(run=subprocess.run) -> list[dict] | None:
    """The agents pys knows (`pys-agents --json`), or None when pys is not installed here."""
    try:
        out = run(["pys-agents", "--json"], capture_output=True, text=True,
                  encoding="utf-8", errors="replace", check=True).stdout
    except FileNotFoundError:
        return None
    return json.loads(out or "[]")


def claude_home(env=os.environ) -> Path:
    return Path(env.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")


def last_call(session: str, home: Path | None = None) -> tuple[dt.datetime | None, str]:
    """Time of the session's last model reply (the last cache renewal), from its transcript."""
    if not session:
        return None, "no session"
    files = glob.glob(str((home or claude_home()) / "projects" / "*" / f"{session}.jsonl"))
    if not files:
        return None, "no transcript"
    f = max(files, key=os.path.getmtime)
    with open(f, "rb") as fh:
        fh.seek(0, os.SEEK_END)
        size = fh.tell()
        fh.seek(max(0, size - TAIL))
        lines = fh.read().decode("utf-8", "replace").splitlines()
    for line in reversed(lines):
        if '"assistant"' not in line:
            continue
        try:
            rec = json.loads(line)
        except ValueError:
            continue
        if isinstance(rec, dict) and rec.get("type") == "assistant" and rec.get("timestamp"):
            return dt.datetime.fromisoformat(rec["timestamp"].replace("Z", "+00:00")), "transcript"
    return dt.datetime.fromtimestamp(os.path.getmtime(f), dt.timezone.utc), "file time"


def in_scope(ag: dict, groups: list[str], names: list[str], everyone: bool) -> bool:
    return everyone or ag.get("group") in groups or ag.get("name") in names


def verdict(state: str, age: float | None, ttl: int, lead: int, rewarm: bool, me: bool) -> str:
    if me:
        return "self"
    if state != "idle":
        return "busy"
    if age is None:
        return "cold"
    if age >= ttl:
        return "DUE" if rewarm else "cold"
    return "DUE" if age >= ttl - lead else "warm"


def plan(rows_in: list[dict], now: dt.datetime, *, me: str = "", groups=(), names=(), everyone=False,
         ttl: int = 60, lead: int = 20, rewarm: bool = False, last=None) -> dict:
    """The verdicts and the next check, from the agents' rows (pys-agents) and last(session)."""
    last = last or last_call
    rows, nxt = [], []
    for ag in rows_in:
        if not in_scope(ag, list(groups), list(names), everyone):
            continue
        when, src = last(ag.get("session", ""))
        age = (now - when).total_seconds() / 60 if when else None
        v = verdict(ag.get("state", ""), age, ttl, lead, rewarm, str(ag.get("window")) == str(me) and me != "")
        if v == "warm":
            nxt.append(when + dt.timedelta(minutes=ttl - lead))
        if v == "DUE":  # after the ping its cache is renewed now
            nxt.append(now + dt.timedelta(minutes=ttl - lead))
        rows.append({"window": ag.get("window"), "name": ag.get("name", ""), "group": ag.get("group", ""),
                     "state": ag.get("state", ""), "context_k": round((ag.get("context_tokens") or 0) / 1000),
                     "age_min": None if age is None else round(age), "source": src, "verdict": v})
    at = max(min(nxt), now + dt.timedelta(minutes=MIN_GAP)) if nxt else None
    loc = at.astimezone() if at else None
    return {"now_utc": now.strftime("%Y-%m-%dT%H:%MZ"), "ttl_min": ttl, "lead_min": lead, "sessions": rows,
            "due": [r["name"] for r in rows if r["verdict"] == "DUE"],
            "next_check_utc": at.strftime("%Y-%m-%dT%H:%MZ") if at else None,
            "next_check_cron_local": f"{loc.minute} {loc.hour} {loc.day} {loc.month} *" if loc else None,
            "ping": PING}


def show(res: dict) -> str:
    out = [f"now {res['now_utc']}  ttl {res['ttl_min']} min, ping when idle >= {res['ttl_min'] - res['lead_min']} min",
           f"{'WIN':>4}  {'NAME':28} {'STATE':6} {'CTX':>5}  {'IDLE':>8}  VERDICT"]
    for r in res["sessions"]:
        idle = "?" if r["age_min"] is None else f"{r['age_min']} min"
        out.append(f"{str(r['window']):>4}  {r['name'][:28]:28} {r['state'][:6]:6} {r['context_k']:>4}k  {idle:>8}  {r['verdict']}")
    out.append(f"due now: {', '.join(res['due']) or 'none'}")
    out.append(f"next check: {res['next_check_utc'] or 'none (nothing left to keep warm)'}"
               + (f"  (cron, local: {res['next_check_cron_local']})" if res["next_check_cron_local"] else ""))
    out.append(f"ping text: {res['ping']}")
    return "\n".join(out)


def due(a: argparse.Namespace, run=subprocess.run, now: dt.datetime | None = None) -> int:
    rows = agents(run)
    if rows is None:
        print("keep-warm needs py-screen (pys-agents) to see the sessions: not installed here, nothing to do "
              "(uv tool install py-screen)")
        return 0
    res = plan(rows, now or dt.datetime.now(dt.timezone.utc), me=os.environ.get("PYS_WINDOW", ""),
               groups=a.group, names=a.name, everyone=a.all, ttl=a.ttl, lead=a.lead, rewarm=a.rewarm)
    print(json.dumps(res, ensure_ascii=False, indent=1) if a.json else show(res))
    return 0


def log(a: argparse.Namespace) -> int:
    p = log_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "a", encoding="utf-8") as fh:
        fh.write(f"{dt.datetime.now(dt.timezone.utc):%Y-%m-%dT%H:%MZ} {' '.join(a.text)}\n")
    print(p)
    return 0


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("due", help="which sessions need a ping now")
    d.add_argument("--group", action="append", default=[], help="a pys group (repeatable)")
    d.add_argument("--name", action="append", default=[], help="a session name (repeatable)")
    d.add_argument("--all", action="store_true", help="every agent but this window")
    d.add_argument("--ttl", type=int, default=60, help="cache lifetime in minutes (default 60)")
    d.add_argument("--lead", type=int, default=20, help="ping this many minutes before expiry (default 20)")
    d.add_argument("--rewarm", action="store_true", help="also ping cold sessions (rebuilds their cache)")
    d.add_argument("--json", action="store_true")
    d.set_defaults(fn=due)
    lg = sub.add_parser("log", help="append one line to the ping log")
    lg.add_argument("text", nargs="+")
    lg.set_defaults(fn=log)
    return p


def main(argv: list[str] | None = None) -> int:
    p = parser()
    a = p.parse_args(argv)
    if a.cmd == "due" and not (a.all or a.group or a.name):
        p.error("say whom: --group G, --name N or --all")
    if a.cmd == "due" and not 0 < a.lead < a.ttl:
        p.error("--lead must be between 0 and --ttl")
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
