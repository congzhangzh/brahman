#!/usr/bin/env python3
"""rel-mode: record a team's release mode and find its release manager (RM).

  rel_mode.py set <team> <quick-dev|super-quick-dev|public-release> [--by WHO]
  rel_mode.py show [team]

`set` writes the switch (mode, who, when, the mode before) to the state file and prints the team's
RM and the one-line message to send it. `show` lists the current mode of every team (or one); a team
never switched is in quick-dev. No model call: it reads `pys-agents --json` (py-screen, to find the
RM; without it the RM is "not found") and its own state file.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import subprocess
import sys
from pathlib import Path

MODES = ("quick-dev", "super-quick-dev", "public-release")
DEFAULT = "quick-dev"


def state_path(env=os.environ) -> Path:
    base = env.get("XDG_STATE_HOME") or str(Path.home() / ".local" / "state")
    return Path(base) / "rel-mode" / "modes.json"


def load(path: Path | None = None) -> dict:
    try:
        d = json.loads((path or state_path()).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return d if isinstance(d, dict) else {}


def save(d: dict, path: Path | None = None) -> None:
    p = path or state_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(p)


def rm_of(team: str, run=subprocess.run) -> str | None:
    """The running RM of a team: the agent in pys group <team> whose role is `rel`."""
    try:
        out = run(["pys-agents", "--json"], capture_output=True, text=True,
                  encoding="utf-8", errors="replace", check=True).stdout
        agents = json.loads(out or "[]")
    except (OSError, ValueError, subprocess.CalledProcessError):
        return None
    for ag in agents:
        name = ag.get("name") or ""
        if ag.get("group") == team and "rel" in name.split("-")[:-1]:
            return name
    return None


def message(team: str, mode: str, by: str, at: str, was: str) -> str:
    return (f"Mode: {mode} for team {team}, switched by {by} at {at} (was {was}). "
            f"Follow the rel-mode skill for {mode}; warn once in one line what it skips, then follow it; "
            f"record it on the story card and in your table.")


def cmd_set(a: argparse.Namespace, run=subprocess.run, now: dt.datetime | None = None) -> int:
    at = (now or dt.datetime.now(dt.timezone.utc)).strftime("%Y-%m-%dT%H:%MZ")
    d = load()
    was = (d.get(a.team) or {}).get("mode", DEFAULT)
    d[a.team] = {"mode": a.mode, "by": a.by, "at": at, "was": was}
    save(d)
    rm = rm_of(a.team, run)
    print(f"{a.team}: {was} -> {a.mode}  (by {a.by}, {at})")
    print(f"RM: {rm or 'not found running (send it later: pys-agents hold <rm-name> \"<message>\")'}")
    print(f"message: {message(a.team, a.mode, a.by, at, was)}")
    return 0


def cmd_show(a: argparse.Namespace) -> int:
    d = load()
    teams = [a.team] if a.team else sorted(d)
    if not teams:
        print(f"no team has switched yet: every team is in {DEFAULT}")
        return 0
    print(f"{'TEAM':14} {'MODE':16} {'SINCE':18} {'BY':16} WAS")
    for t in teams:
        r = {"mode": DEFAULT, "at": "-", "by": "-", "was": "-"} | (d.get(t) or {})
        print(f"{t:14} {r['mode']:16} {r['at']:18} {str(r['by'])[:16]:16} {r['was']}")
    return 0


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("set", help="switch a team's mode; prints its RM and the message to send it")
    s.add_argument("team")
    s.add_argument("mode", choices=MODES)
    s.add_argument("--by", default="the owner", help="who asked for the switch (who owns its risk)")
    s.set_defaults(fn=cmd_set)
    sh = sub.add_parser("show", help="the current modes")
    sh.add_argument("team", nargs="?")
    sh.set_defaults(fn=cmd_show)
    return p


def main(argv: list[str] | None = None) -> int:
    a = parser().parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
