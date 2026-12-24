#!/usr/bin/env python3
"""rel-mode: record a team's release mode and find its release manager (RM); record the owner's standing yes.

  rel_mode.py set <team> <quick-dev|super-quick-dev|public-release> [--by WHO]
  rel_mode.py go [team] [--words TEXT]    the owner's standing yes for this team's releases
  rel_mode.py go-off [team]               taken back
  rel_mode.py show [team]

`go` is recorded only when a person typed it in this very session: the words must stand in this session's own
transcript, in an entry Claude Code marks as typed by a human. A message from another session, or a session's own
text, is refused. It is a note of what the owner said, never a permission: it changes no setting of Claude Code.

`set` writes the switch (mode, who, when, the mode before) to the state file and prints the team's
RM and the one-line message to send it. `show` lists the current mode of every team (or one); a team
never switched is in quick-dev. No model call: it reads `pys-agents --json` (py-screen, to find the
RM; without it the RM is "not found"), its own state file and, for `go`, this session's transcript.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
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


COVERS = """\
The owner's standing yes for {team} (said {at}, {where}: "{words}").
Covers, for each next release of {team}, without asking again: merge, push and publish to the places it already uses, and
one restart of its own service with the old version ready to go back to. Only when every Linux check of that release and
the privacy scan are green, checked by you just now. A red or a skipped Linux check is not green.
Never covers: deleting, security matters, making something private public, another project's repository, money, logins,
the owner's desktop server while they use it, a public-release (its own go, with the evidence), a check or a permission
that refused. Those go to the owner. Afterwards, tell them what went out and what it changed."""


def transcript(env=os.environ) -> Path | None:
    """This Claude Code session's own transcript."""
    sid = env.get("CLAUDE_CODE_SESSION_ID", "")
    if not sid or not all(c.isalnum() or c == "-" for c in sid):
        return None
    base = Path(env.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
    return next(iter((base / "projects").glob(f"*/{sid}.jsonl")), None)


def _plain(s: str) -> str:
    return " ".join(s.split()).casefold()


def typed(path: Path | None, words: str, within: float = 86400, now: dt.datetime | None = None) -> str:
    """When a person typed `words` in this session ("" when nobody did, within the last day)."""
    if path is None or not _plain(words):
        return ""
    now, last = now or dt.datetime.now(dt.timezone.utc), ""
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            if '"human"' not in line:
                continue
            try:
                j = json.loads(line)
                at = dt.datetime.fromisoformat(j["timestamp"].replace("Z", "+00:00"))
                q = j.get("attachment") or {}
                if j.get("type") == "user" and j["origin"]["kind"] == "human":
                    c = j["message"]["content"]
                elif q.get("type") == "queued_command" and q["origin"]["kind"] == "human":
                    c = q["prompt"]  # typed while the session worked
                else:
                    continue
            except (ValueError, KeyError, TypeError):
                continue
            if not isinstance(c, str):
                c = " ".join(x.get("text", "") for x in c if isinstance(x, dict) and x.get("type") == "text")
            m = re.search(r"<command-name>(.*?)</command-name>.*?<command-args>(.*?)</command-args>", c, re.S)
            if m:  # a typed slash command
                c = f"{m[1]} {m[2]}"
            if _plain(words) in _plain(c) and 0 <= (now - at).total_seconds() < within:
                last = at.strftime("%Y-%m-%dT%H:%MZ")
    return last


def own(run=subprocess.run, env=os.environ) -> tuple[str, str]:
    """(team, name) of the member whose window this is; ("", "") without py-screen."""
    try:
        out = run(["pys-agents", "--json"], capture_output=True, text=True, encoding="utf-8", errors="replace",
                  check=True).stdout
        me = next(a for a in json.loads(out or "[]") if str(a.get("window")) == env.get("PYS_WINDOW", "-"))
        return me.get("group") or "", me.get("name") or ""
    except (OSError, ValueError, StopIteration, subprocess.CalledProcessError):
        return "", ""


def cmd_go(a: argparse.Namespace, run=subprocess.run, env=os.environ, now: dt.datetime | None = None) -> int:
    team, name = own(run, env)
    team = a.team or team
    if not team:
        print("which team? rel_mode.py go <team>", file=sys.stderr)
        return 2
    at = typed(transcript(env), a.words, now=now)
    if not at:
        print(f'not recorded: nobody typed "{a.words}" in this session within the last day. Only the owner\'s own typing '
              "in the RM's or PO's window counts, never a session's message.", file=sys.stderr)
        return 1
    where = f"window {env.get('PYS_WINDOW', '?')}" + (f", {name}" if name else "")
    d = load()
    d[team] = {"mode": DEFAULT} | (d.get(team) or {}) | {"go": {"at": at, "where": where, "words": a.words}}
    save(d)
    print(COVERS.format(team=team, at=at, where=where, words=a.words))
    return 0


def cmd_go_off(a: argparse.Namespace, run=subprocess.run, env=os.environ) -> int:
    team = a.team or own(run, env)[0]
    d = load()
    if not (d.get(team) or {}).pop("go", None):
        print(f"{team or 'this team'}: there was no standing yes")
        return 0
    save(d)
    print(f"{team}: the standing yes is taken back; each release asks the owner again")
    return 0


def cmd_set(a: argparse.Namespace, run=subprocess.run, now: dt.datetime | None = None) -> int:
    at = (now or dt.datetime.now(dt.timezone.utc)).strftime("%Y-%m-%dT%H:%MZ")
    d = load()
    was = (d.get(a.team) or {}).get("mode", DEFAULT)
    go = (d.get(a.team) or {}).get("go")  # another matter: a switch of the mode does not take it back
    d[a.team] = {"mode": a.mode, "by": a.by, "at": at, "was": was} | ({"go": go} if go else {})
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
    print(f"{'TEAM':14} {'MODE':16} {'SINCE':18} {'BY':16} {'WAS':16} STANDING YES")
    for t in teams:
        r = {"mode": DEFAULT, "at": "-", "by": "-", "was": "-"} | (d.get(t) or {})
        print(f"{t:14} {r['mode']:16} {r['at']:18} {str(r['by'])[:16]:16} {r['was']:16} "
              + (f"since {r['go']['at']} ({r['go']['where']})" if r.get("go") else "no: ask per release"))
    return 0


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("set", help="switch a team's mode; prints its RM and the message to send it")
    s.add_argument("team")
    s.add_argument("mode", choices=MODES)
    s.add_argument("--by", default="the owner", help="who asked for the switch (who owns its risk)")
    s.set_defaults(fn=cmd_set)
    g = sub.add_parser("go", help="the owner's standing yes, only when they typed it in this session")
    g.add_argument("team", nargs="?")
    g.add_argument("--words", default="/rel-mode go", help="the owner's exact words, when they said it their own way")
    g.set_defaults(fn=cmd_go)
    g = sub.add_parser("go-off", help="take the standing yes back")
    g.add_argument("team", nargs="?")
    g.set_defaults(fn=cmd_go_off)
    sh = sub.add_parser("show", help="the current modes")
    sh.add_argument("team", nargs="?")
    sh.set_defaults(fn=cmd_show)
    return p


def main(argv: list[str] | None = None) -> int:
    a = parser().parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
