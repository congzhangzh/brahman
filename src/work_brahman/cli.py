"""buddy init | buddy allow ID | buddy config | buddy doctor | buddy service install
| buddy serve | buddy job NAME | buddy jobs | buddy duty NAME | buddy ask QUESTION KEY=LABEL…
| buddy bitable | buddy stories | buddy family NAME
| buddy short start|attach|mark|plan|note|ask|wait|check|done|list | buddy long hook|list
| buddy team new|join|handover|retire|leave|show|check|list

Secrets come from the environment only: FEISHU_APP_ID + FEISHU_APP_SECRET for the app on
buddy.toml's `domain`, LARK_APP_ID + LARK_APP_SECRET for a Lark app beside a Feishu one,
TELEGRAM_BOT_TOKEN for Telegram (any of them, or all), BUDDY_ALLOWED_IDS; the .env
next to buddy.toml fills in what the environment lacks. Everything else comes from buddy.toml:
-c, else ~/.config/brahman/buddy.toml ($XDG_CONFIG_HOME/brahman; install.py), the one place.
"""

import argparse
import json
import logging
import os
import sys
import threading
import time
import tomllib
from pathlib import Path

from . import asks, configure, health, install, long_live, long_stories as longs, portable, procs, selfstart, short_stories as shorts, teams, text, topics, update
from .bot import Bot, Sessions
from .channel import QUOTA, Linked, outcome, post_all
from .duties import DUTIES
from .engine import ClaudeCode, long_engines
from .families import FAMILIES
from .runs import VERSION, from_env, tail
from .scheduler import Scheduler
from .telegram import Telegram
from .web import CHAT, Web, WebChat, WebRelay

log = logging.getLogger("buddy")
_SERVE_LOCK: list = []  # the open lock file of `buddy serve` (portable.hold), kept for its life


def feishu_domain(cfg: dict):
    from .feishu import DOMAINS  # Lark's SDK takes 1.5 s to import (30 s under Wine): only when used
    return DOMAINS[cfg.get("domain", "feishu")]



def _update(args, state: Path, cfg: dict) -> int:
    """`buddy update`: the workbench's Updates card in a terminal (update.py). Exit 0 done or nothing to do,
    1 not done, 2 can't be done this way, 10 (--check) there is a newer release."""
    text.set_language(cfg.get("buddy", {}).get("language"))
    t = text.t
    if args.auto_check:
        update.remember(state, auto=args.auto_check == "on")
        print(t(f"update.auto_{args.auto_check}"))
        return 0
    have = update.mine()
    try:
        if args.back:
            want = update.back_to(state)
            if not want:
                print(t("update.no_back"), file=sys.stderr)
                return 2
            print(t("update.back_ask", have=have, v=want))
        else:
            new = update.look(state)
            print(t("update.have", v=have))
            if not new:
                print(t("update.newest"))
                return 0
            want = new["version"]
            print(t("update.newer", v=want) + "".join(f"\n  · {x}" for x in new["notes"]) + f"\n  {update.RELEASES}/tag/v{want}")
            if args.check:
                return 10
        spec = update.prepare(state, want, (cfg.get("web") or {}).get("port"), back=args.back, serving=False)
        print(t("update.stops") if spec["restart"] else t("update.no_service"))
        if not args.yes:
            if not sys.stdin.isatty():
                print(t("update.say_yes"), file=sys.stderr)
                return 2
            if input(t("update.sure") + " [y/N] ").strip().lower() not in ("y", "yes"):
                return 1
        code = update.start(state, spec, wait=True)
    except update.Refused as e:
        print(t(e.key, **{"why": "", "command": ""} | e.kw), file=sys.stderr)
        return 2
    last = update._json(state / "update" / "last.json")
    if code or not last.get("ok"):
        print(t(last.get("key") or "update.failed", why=last.get("why", ""), command="") + " "
              + t("update.untouched" if last.get("untouched") else "update.undone" if last.get("undone") else "update.broken"),
              file=sys.stderr)
        return 1
    print(t("update.done", v=last["version"]))
    return 0


def _state_dir() -> Path:
    return Path(os.environ.get("XDG_STATE_HOME", "~/.local/state")).expanduser() / "work_brahman"


def _private(state: Path) -> None:
    """The state folder holds the chats, the runs and terminal captures: the user's own (0700)."""
    try:
        state.mkdir(parents=True, exist_ok=True)
        state.chmod(0o700)
    except OSError:
        pass


def _status(config: str | None) -> int:
    """`buddy` on its own: what needs fixing, the page, the stories running; quick, offline."""
    path = install.config_path(config)
    if not path.exists():
        print(f"buddy {VERSION}: not set up yet (no {path})\n\n{install.START}")
        return 0
    rows = install.checks(path, offline=True)
    cfg = tomllib.loads(path.read_text(encoding="utf-8"))
    text.set_language(cfg.get("buddy", {}).get("language"))
    state = Path(os.environ.get("XDG_STATE_HOME", "~/.local/state")).expanduser() / "work_brahman"
    ok = sum(r[0] is True for r in rows)
    print(f"buddy {VERSION} · {path}")
    print(f"✅ {ok} of {len(rows)} checks ok" + ("" if ok == len(rows) else "; the rest:"))
    for r in rows:
        if r[0] is not True:
            print(install.line(*r))
    if port := cfg.get("web", {}).get("port"):
        print(f"\nworkbench: http://127.0.0.1:{port}/")
    view = "super-private" if sys.stdout.isatty() else None  # a terminal sees all; piped, the view mode's
    running = [s for s in shorts.shown(state, view) if s["status"] == "running"]
    print(f"\nshort stories running: {len(running)}" + (" (buddy short list)" if running else ""))
    for line in shorts.board(state, view=view).splitlines()[:5] if running else []:
        print("  " + (line if len(line) <= 100 else line[:99] + "…"))
    if len(running) > 5:
        print(f"  … {len(running) - 5} more")
    print(f"long stories: {len(longs.all_stories(state))} (buddy long list)")
    print("\nhelp: buddy --help · buddy <command> --help · /help in the chat")
    return 1 if any(r[0] is False for r in rows) else 0


def _pairs(items: list[str] | None) -> dict:
    """--out sha=95a300f --out run=41368640012 → {"sha": ..., "run": ...}; a bare value is a "ref"."""
    out = {}
    for x in items or []:
        k, eq, v = x.partition("=")
        out[k.strip() if eq else "ref"] = (v if eq else k).strip()
    return out


def _auth(args) -> int:
    """buddy auth new|list|remove: the owner's own shell only (the trust root is the first SSH key, webauth.owner_dir):
    a restricted key's forced command or a session behind the gate gets no slot."""
    from . import webauth
    if os.environ.get("SSH_ORIGINAL_COMMAND") is not None or os.environ.get("BUDDY_GATE"):
        print("buddy auth runs only in the owner's own shell on this machine (not through a forced-command key, "
              "not behind the gate)", file=sys.stderr)
        return 2
    try:
        if args.action == "list":
            rows = webauth.slots()
            for r in rows:
                print(f"{r['name']:<24} {r['at']}  {r['note']}" + ("" if r["ok"] else "  (not one SHA-256 line: opens nothing)"))
            if not rows:
                print("no key slot: buddy auth new --append <name> (the web page then asks for it)")
            return 0
        if args.action == "remove":
            gone = webauth.remove_slot(args.name)
            if gone is None:
                print(f"no slot {args.name} (buddy auth list)", file=sys.stderr)
                return 2
            print(f"slot {args.name} retired (kept as {gone.name}, never read): its secret stops now")
            return 0
        if args.replace_all:
            secret, p, gone = webauth.replace_all(args.replace_all, args.note)
            print(f"retired every slot ({len(gone)} file(s) kept as .bak-…); every device sets up again")
        else:
            secret, p, kept = webauth.add_slot(args.append or args.replace, args.note, replace=bool(args.replace))
            if kept:
                print(f"the old secret of {p.stem} stops now (kept as {kept.name}, never read)")
    except ValueError as e:
        print(e, file=sys.stderr)
        return 2
    print(f"slot {p.stem}: wrote {p} (only the secret's SHA-256, 0600)")
    print("its secret, shown this once: put it in that device's profile (or type it once in its browser), nowhere else:")
    print(secret)
    return 0


def _start_notes(state: Path, channels: list, chats: list[str], w, port) -> None:
    """At serve's start, beside the web (never before it): What's new, the was-down notice and the heartbeat,
    the [::1] notice. Each chat call has its timeout; an app that can't be reached is said once (reach.py)."""
    try:  # What's new (changes.py): the first start of a new version posts its notes once, following [notify]
        from . import changes
        said = changes.announce_once(state, channels, chats)
        if said:
            log.info("version %s: %s", changes.version(), said)
    except Exception:  # noqa: BLE001 - notes never stop the buddy
        log.exception("what's new: the announcement failed")
    try:  # down for a while (not a restart): say when, so he resends what got no answer (alive.py)
        from . import alive
        if said := alive.start(state, channels, chats):
            log.info("was down: %s", said)
    except Exception:  # noqa: BLE001 - the heartbeat never stops the buddy
        log.exception("alive: the heartbeat failed to start")
    if w is not None:
        try:  # another program on [::1]:<port>: say it once
            from .web import loopback6_notice
            loopback6_notice(state, channels, chats, w.server, int(port))
        except Exception:  # noqa: BLE001 - a notice never stops the buddy
            log.exception("the [::1] notice failed")
        try:  # [web] mesh / lan (weblisten.py): an entry not bound at start is said once; a late one when it binds
            w.tell = lambda md: post_all(channels, chats, md, title="buddy")
            if w.listen and (missing := w.listen.not_bound()):
                post_all(channels, chats, text.t("web.listen_not", rows="\n".join(
                    f"- {e.name()}: {e.state}, {e.why}" for e in missing)), title="buddy")
        except Exception:  # noqa: BLE001 - a notice never stops the buddy
            log.exception("the listed addresses' notice failed")


def _short(args, state: Path, channels: list, chats: list[str]) -> int:
    """buddy short start|ask|mark|plan|note|done: change the story, print its title and news."""
    a = args.action
    if a == "start":
        t = shorts.start(state, channels, chats, args.title, args.mark, who=args.who, note=args.note,
                         parent=args.parent or os.environ.get("BUDDY_STORY", ""), by=shorts.executor(),
                         team=", ".join(teams.of_session(state, _session_name())),
                         super_private=getattr(args, "super_private", False))
        if w := _window():
            shorts.hold(state, t["id"], w)
            shorts.retitle(state, w)
        print(t["id"])
        from . import privacy  # above the view mode: no card on purpose
        return 0 if t["copies"] or not channels or not privacy.shown(t, privacy.ceiling(state)) else 1
    if a == "ask":
        if not (args.question or args.fork):
            print("ask needs a question, or --fork NAME", file=sys.stderr)
            return 2
        t, q = shorts.ask(state, channels, args.number, args.question, args.option, fork=args.fork)
        if q is None:
            print(f"no short story #{args.number}" if t is None
                  else f"short story #{args.number} has ended: nobody would answer", file=sys.stderr)
            return 2
        print(shorts.title(t))
        print(f"question {q['id']}")
        shorts.flag_tab(state, args.number, q, _window())
        if args.wait:
            return _wait(state, args.number, q["id"], args.timeout)
        return _news(state, args.number)
    if a == "stop":  # ■ Stop from this terminal: the way to steer a story that has no card
        t = shorts.ask_stop(state, channels, args.number, where="terminal", who=_session_name())
        if t is None:
            print(f"no short story #{args.number}", file=sys.stderr)
            return 2
        print(shorts.title(t))
        print("stop asked" if t.get("stop") else f"short story #{args.number} has ended")
        return 0
    inputs = outputs = found = None
    if a == "mark":  # only mark has --in/--out (eff4688 read them for done, note and plan too, and broke them)
        from . import links as L
        inputs, outputs = _pairs(args.inputs), _pairs(args.outputs)
        # at mark time, kept (links.py); --in and --out apart, so run=111 in and run=222 out never share a link
        got_in, hint_in = L.resolve(inputs or {}, os.getcwd(), beside=outputs)
        got_out, hint_out = L.resolve(outputs or {}, os.getcwd(), beside=inputs)
        found = {"in": got_in, "out": got_out}
        for hint in dict.fromkeys(h for h in (hint_in, hint_out) if h):
            print(hint, file=sys.stderr)
        for which, got in found.items():  # the full URL: a terminal (and pys) makes it clickable
            for k, u in got.items():
                print(f"🔗 {which} {k}: {u}")
    from . import notify
    spent = _step_cost(state, args, notify.config()) if a == "mark" else None  # [views.prices] from the live buddy.toml
    t = (shorts.mark(state, channels, args.number, args.name, status=args.status, note=args.note,
                     took=args.took, round=args.round, branch=args.branch, by=shorts.executor(),
                     inputs=inputs, outputs=outputs, win=_pys_window(), links=found, cost=spent)
         if a == "mark" else
         shorts.plan(state, channels, args.number, args.marks) if a == "plan" else
         shorts.note(state, channels, args.number, args.text) if a == "note" else
         shorts.finish(state, channels, args.number, failed=args.failed, note=args.note))
    if t is None:
        print(f"no short story #{args.number}", file=sys.stderr)
        return 2
    if a == "done" and t.get("window") and t["status"] != "running":  # its window drops it from its title
        shorts.retitle(state, t["window"], free=args.free)
    if a == "done":
        shorts.unflag_tabs(state)
    print(shorts.title(t))
    return _news(state, args.number) if a != "done" else 0

def _session_name() -> str:
    """The name of the Claude Code session this command runs under (claude --name), or ""."""
    pid = _claude_pid()
    p = teams._claude_home() / "sessions" / f"{pid}.json" if pid else None
    try:
        return json.loads(p.read_text(encoding="utf-8")).get("name", "") if p else ""
    except (OSError, ValueError):
        return ""


def _team(args, state: Path, channels: list, chats: list[str], opts: dict) -> int:
    """buddy team new|join|handover|rename|merge|set|retire: record it, redraw the card(s)."""
    a = args.action
    if a == "new":
        tm = teams.new(state, channels, chats, args.team, args.rel, area=args.area,
                       project=args.project, book=args.book, opts=opts)
        print(f"team {tm['team']}: RM {args.rel}")
    elif a == "join":
        teams.join(state, channels, args.team, args.name, role=args.role, area=args.area,
                   project=args.project, book=args.book, opts=opts)
        print(f"team {args.team}: {args.name} joined as {args.role} ({teams.lineage_of(state, args.name)})")
    elif a == "handover":
        out = teams.handover(state, channels, args.old, args.new, note=args.note, opts=opts)
        print(f"{args.old} → {args.new} on {', '.join(x['team'] for x in out) or 'no team'}")
    elif a == "rename":
        out = teams.rename(state, channels, args.old, args.new, opts=opts)
        print(f"{args.old} → {args.new} (same generation) on {', '.join(x['team'] for x in out) or 'no team'}")
    elif a == "merge":
        out = teams.merge(state, channels, args.dup, args.name, opts=opts)
        print(f"{args.dup} merged into {args.name}; redrawn on {', '.join(x['team'] for x in out) or 'no team'}")
    elif a == "set":
        out = teams.set_(state, channels, args.name, role=args.role, area=args.area, project=args.project,
                         book=args.book, opts=opts)
        print(f"{args.name}: set; redrawn on {', '.join(x['team'] for x in out) or 'no team'}")
    elif a == "retire":
        teams.retire(state, channels, args.team, args.name, note=args.note, opts=opts)
        print(f"team {args.team}: {args.name} retired from the card")
    return 0


def _news(state: Path, number: int, seen: set | None = None) -> int:
    """Tell the executor what the owner said on the card: each reply and each answer once,
    then the stop request (exit 3) if there is one. An answer is one line to parse,
    `answer <question>: <text>` (a newline in it written as \\n); seen collects their ids."""
    stop, replies, answered = shorts.news(state, number)
    for r in replies:
        print(f"💬 reply from the owner ({r['where']}, {r['at'][11:16]}): {r['text']}")
    for q in answered:
        print(_answer_line(q))
        if seen is not None:
            seen.add(q["id"])
    if stop:
        print(f"■ stop asked from {stop['where']} at {stop['at'][11:16]}: stop the work, then "
              f"`buddy-short done {number} --failed --note \"stopped by the owner\"`")
        return 3
    return 0


def _quiet(ch, cfg: dict, state: Path, prefix: str):
    """A Feishu/Lark channel as [notify] says (notify.py): its message calls counted, and what it
    would send on its own held back unless notify = ends or all."""
    from . import notify
    app = notify.app_of(prefix, cfg.get("domain", "feishu"))
    ch.counter = lambda: notify.count(state, app)
    return notify.wrap(ch, cfg, prefix, cfg.get("domain", "feishu"))


def _window() -> dict | None:
    """Where the agent session this command runs under can be woken, or None. Claude Code: its
    pys or screen window, none for a headless turn or behind the gate; `started` tells that
    process from a later one with the same pid, and `session` picks the pys server. Codex: its
    thread ($CODEX_THREAD_ID), which `codex queue` reaches (long_stories._wake_codex)."""
    term, pid = _terminal(), _claude_pid()
    if not pid and (thread := os.environ.get("CODEX_THREAD_ID")):  # Codex: reached by its thread, not a window
        return {"engine": "codex", "thread": thread, "tag": shorts.executor()["tag"]}
    p = portable.process(pid) if pid and term["mux"] else None
    if not p or p["tty"].strip("?") == "":
        return None
    return {**term, "session": os.environ.get("PYS_SESSION", "") if term["mux"] == "pys" else "",
            "pid": pid, "started": p["started"], "tag": shorts.executor()["tag"]}


def _pys_window() -> dict | None:
    """The pys window this mark comes from, for the Lanes' attach: {window, pid, started}, or None."""
    w = _window()
    if not w or w.get("mux") != "pys" or not w.get("window"):
        return None
    return {"window": str(w["window"]), "pid": w["pid"], "started": w["started"]}


def _terminal() -> dict:
    """The window this hook's session runs in: pys ($PYS_WINDOW) first, the owner's own
    multiplexer, then GNU screen ($STY, $WINDOW), else none."""
    if os.environ.get("PYS_WINDOW"):
        return {"mux": "pys", "sty": "", "window": os.environ["PYS_WINDOW"]}
    sty = os.environ.get("STY", "")
    return {"mux": "screen" if sty else "", "sty": sty, "window": os.environ.get("WINDOW", "") if sty else ""}


def _claude_pid() -> int | None:
    """The `claude` process this hook runs under: the nearest ancestor of that name."""
    # Windows: parent() takes a Toolhelp snapshot, not os.getppid, which needs PssCaptureSnapshot (Wine
    # lacks it: it crashed `buddy short start` there)
    if portable.WINDOWS:
        up = portable.parent(os.getpid())
        if up is None:
            return None
        pid = up[0]
    else:
        pid = os.getppid()
    for _ in range(12):
        up = portable.parent(pid)  # /proc on Linux, ps on macOS
        if up is None:
            return None
        if up[1] == "claude":
            return pid
        pid = up[0]
        if pid <= 1:
            return None
    return None


def _step_cost(state: Path, args, cfg: dict) -> dict | None:
    """A step this Claude session ends (done, failed, skipped): its cost since its own "doing" (cost.py)."""
    sid = os.environ.get("CLAUDE_CODE_SESSION_ID", "")
    if not sid or args.status not in ("done", "failed", "skipped"):
        return None
    try:
        from . import cost
        s = shorts.load(state, args.number)
        m = shorts._find(s, args.name) if s else None
        doing = [e for e in (s or {}).get("events", []) if m and e.get("step") == m.get("id")
                 and e.get("status") == "doing" and f":claude-{sid[:8]}" in (e.get("by") or "")]
        if not doing:
            return None
        start = time.mktime(time.strptime(doing[-1]["at"][:19], "%Y-%m-%dT%H:%M:%S"))
        return cost.between(cost.transcript(sid), start, time.time(), (cfg.get("views") or {}).get("prices"))
    except Exception:  # noqa: BLE001 - a cost never stops a mark
        log.exception("step cost")
        return None


def _story_private(state: Path, kind: str, ident, value: str | None, tag: str = "private") -> int:
    """`buddy-short private|demo <n> [on|off|auto]`, the same for long stories, and
    `buddy-team private|demo <team> [on|off]` (privacy.py)."""
    from . import privacy
    try:
        rec = (privacy.mark if tag == "private" else privacy.demo)(state, kind, str(ident), value)
    except ValueError as e:  # super-private is never lowered; a part, a peer story can't be raised
        print(e, file=sys.stderr)
        return 2
    if rec is None:
        print(f"no {'team ' + str(ident) if kind == 'team' else f'{kind} story #{ident}'}", file=sys.stderr)
        return 2
    print(privacy.describe(kind, rec))
    return 0


def run_long_hook(state: Path, channels: list, chats: list[str], engine: str = "claude-code") -> int:
    """One hook event (JSON on stdin) for the long story of this session. Claude Code: only
    sessions started with BUDDY_LONG set have one. Codex: sessions `buddy-long codex` registered
    (its hooks run in Codex's daemon, not under the terminal). scripts/buddy-long checks first."""
    try:
        e = json.loads(sys.stdin.read() or "{}")
    except ValueError:
        return 0  # never break the session over a hook
    sid, event = e.get("session_id", ""), e.get("hook_event_name", "")
    if engine == "codex":
        return _codex_hook(state, channels, chats, e, sid, event)
    if not os.environ.get("BUDDY_LONG") and longs.by_session(state, sid) is None:
        return 0  # a session with no story (scripts/buddy-long lets a story's session through by its marker)
    if event == "SessionStart":
        title = os.environ.get("BUDDY_LONG", "")
        longs.attach(state, channels, chats, session_id=sid, cwd=e.get("cwd", ""),
                     transcript=e.get("transcript_path", ""), title="" if title == "1" else title,
                     pid=_claude_pid(), source=e.get("source", "startup"), **_terminal())
    elif event == "UserPromptSubmit":
        longs.busy(state, sid, e.get("prompt", ""))
    elif event == "Stop":
        said = longs.last_message(e.get("transcript_path", ""))
        handed = longs.turn(state, channels, sid, said)
        if handed:  # what the owner wrote while it worked: it carries on with that
            print(json.dumps({"decision": "block", "reason": handed}, ensure_ascii=False))
    elif event == "Notification":
        longs.waiting(state, channels, sid, e.get("message", ""))
    elif event == "SessionEnd":
        longs.detach(state, channels, sid, e.get("reason", ""))
    return 0


PERMISSION_WAIT = {True: 45, False: 540}  # seconds: a terminal holds it (its own dialog waits) / none does


def _codex_hook(state: Path, channels: list, chats: list[str], e: dict, sid: str, event: str) -> int:
    if event == "SessionStart":
        if longs.by_session(state, sid) is None and (r := longs.claim(state, e.get("cwd", ""))):
            longs.attach(state, channels, chats, session_id=sid, cwd=e.get("cwd", ""),
                         transcript=e.get("transcript_path", ""), title=r["title"], pid=r["pid"],
                         sty=r["sty"], window=r["window"], source=e.get("source", "startup"), engine="codex")
        elif (story := longs.by_session(state, sid)) and (r := longs.claim(state, e.get("cwd", ""))):
            longs.attach(state, channels, chats, session_id=sid, cwd=e.get("cwd", ""),  # codex resume
                         transcript=e.get("transcript_path", ""), title=story["title"], pid=r["pid"],
                         sty=r["sty"], window=r["window"], source="resume", engine="codex")
    elif event == "UserPromptSubmit":
        longs.busy(state, sid, e.get("prompt", ""))
    elif event == "Stop":
        longs.turn(state, channels, sid, e.get("last_assistant_message") or "")
    elif event == "PermissionRequest":
        story = longs.by_session(state, sid)
        if story:
            tool = e.get("tool_name", "")
            what = (e.get("tool_input") or {}).get("description") or json.dumps(e.get("tool_input") or {})[:1500]
            said = longs.permission(state, channels, chats, sid, tool=tool, what=what,
                                    wait=PERMISSION_WAIT[longs.held(story)])
            if said:
                print(json.dumps({"hookSpecificOutput": {"hookEventName": "PermissionRequest",
                                  "decision": {"behavior": said} | ({"message": "denied by the owner from his phone"}
                                                                   if said == "deny" else {})}}))
    elif event == "Interrupt":
        if story := longs.by_session(state, sid):
            longs._change(state, story["id"], lambda s: s.update(state="idle"))
    elif event == "SessionEnd":
        longs.detach(state, channels, sid, e.get("reason", ""))
    return 0


def _answer_line(q: dict) -> str:
    return f"answer {q['id']}: " + q["answer"]["text"].replace("\\", "\\\\").replace("\n", "\\n")


WAIT_POLL = 2  # seconds between reads of the story file while waiting: a local file, no chat


def _wait(state: Path, number: int, question: int | None, timeout: float | None) -> int:
    """Block until the owner answers (exit 0, the answer printed), a stop is asked (3), the
    story ends or has no such question (2), or timeout seconds pass (4: still waiting; 0
    looks once). Replies that come meanwhile are printed as they come."""
    deadline = None if timeout is None else time.monotonic() + timeout
    while True:
        story = shorts.load(state, number)
        qs = story.get("questions", [])
        q = next((q for q in qs if q["id"] == question), None) if question else (qs[-1] if qs else None)
        if q is None:
            print(f"no question {question or ''} on short story #{number}".replace("  ", " "), file=sys.stderr)
            return 2
        if story["status"] != "running" and not q["answer"]:
            print(f"short story #{number} ended with question {q['id']} not answered", file=sys.stderr)
            return 2
        seen = set()
        code = _news(state, number, seen)
        q = next(x for x in shorts.load(state, number)["questions"] if x["id"] == q["id"])
        if q["answer"] and q["id"] not in seen:  # answered before: read by an earlier check
            print(_answer_line(q))
        if code or q["answer"]:
            return code
        if deadline is not None and time.monotonic() >= deadline:
            print(f"question {q['id']}: still waiting")
            return 4
        time.sleep(WAIT_POLL if deadline is None else max(0, min(WAIT_POLL, deadline - time.monotonic())))


def _utf8() -> None:
    """✅ and Chinese on every output: Windows writes a pipe or a file in its ANSI code page
    (cp1252 has no ✅), so a redirected `buddy doctor` would crash there. A console is fine."""
    for stream in (sys.stdout, sys.stderr):
        if (getattr(stream, "encoding", "") or "").lower().replace("-", "") != "utf8":
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except (AttributeError, ValueError):
                pass


def _relaunch() -> int:
    """Windows: start again in Python's UTF-8 mode. Without it, Python 3.12 reads and writes
    every text file in the ANSI code page (cp1252), and a story with ⏳ in it can't be saved;
    the mode makes files and pipes UTF-8 for the buddy and every library it uses, as on Linux.
    A frozen build (PyInstaller) has the mode built in, and never comes here."""
    import subprocess
    try:
        return subprocess.call([sys.executable, "-X", "utf8", "-m", "work_brahman", *sys.argv[1:]],
                               env={**os.environ, "BUDDY_COMMAND": os.path.abspath(sys.argv[0])})
    except KeyboardInterrupt:  # Ctrl+C reached the child too; it says what it stopped
        return 130


def main() -> int:
    if sys.argv[1:2] == [selfstart.LAUNCH]:  # a launcher, started by the buddy itself (selfstart: one-file builds)
        return selfstart.launch(sys.argv[2:])
    if os.name == "nt" and not sys.flags.utf8_mode and not getattr(sys, "frozen", False):
        return _relaunch()
    _utf8()
    ap = argparse.ArgumentParser(prog="buddy", epilog=install.START,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("-c", "--config", default=None,
                    help="default: ~/.config/brahman/buddy.toml ($XDG_CONFIG_HOME/brahman), its secrets in buddy.env beside it")
    sub = ap.add_subparsers(dest="cmd", metavar="<command>")
    t = sub.add_parser("init", help="set the buddy up: language, a chat (Telegram and/or Lark), workspace",
                       description="Write ~/.config/brahman/buddy.toml and buddy.env (chmod 600). Asks for "
                       "what no flag gives, unless --yes. Never writes over a setup: --force keeps backups.")
    t.add_argument("--language", choices=["zh-CN", "en"], help="what the buddy says in the chats (default zh-CN)")
    t.add_argument("--workspace", help="the folder chat turns run in (default ~)")
    t.add_argument("--telegram-token", help="the token @BotFather gives you for a new bot (/newbot)")
    t.add_argument("--lark-app-id", help="a Lark (international, open.larksuite.com) self-built app's "
                   "App ID, cli_... (the README says how to make one)")
    t.add_argument("--lark-app-secret", default="", help="that app's App Secret")
    t.add_argument("--feishu-app-id", help="a Feishu (China, open.feishu.cn) self-built app's App ID")
    t.add_argument("--feishu-app-secret", default="", help="that app's App Secret")
    for brand in ("lark", "feishu"):
        t.add_argument(f"--{brand}-scan", action="store_true",
                       help=f"make the {brand.capitalize()} app by scanning a QR code (optional; instead of its App ID)")
    t.add_argument("--port", type=int, default=8787, help="the web workbench's port")
    t.add_argument("--yes", action="store_true", help="ask nothing: flags and defaults only")
    t.add_argument("--force", action="store_true", help="start over; the old files are kept as backups")
    t = sub.add_parser("setup", help="the platform around the buddy: its skills, the working rules; pys checked",
                       description="Agent skills into ~/.claude/skills, the working rules into "
                       "~/.claude/rules/brahman-*.md, and a check for pys (the terminal multiplexer, "
                       "installed and set up on its own: never by this). A dry run unless --yes; run it "
                       "again any time: what is ours is kept current, what you changed is left alone, and "
                       "what it leaves alone is a warning with a hint.")
    t.add_argument("--yes", action="store_true", help="do it (without: say what it would do)")
    t.add_argument("--without", action="append", metavar="RULE", help="leave a rules file out, and keep it "
                   "out (e.g. brahman-git-roles); may be given more than once")
    t.add_argument("--no-pys", action="store_true", help="don't look for pys")
    t.add_argument("--link", action="store_true", help="development, in a checkout: each rules file a symlink to the "
                   "checkout's own source, so an edit reaches every session at once (without: copies)")
    t.add_argument("--remote", nargs="*", metavar="VERB [SPACE]",
                   help="the quick start's fix step (remote_setup.py): check, install, start or restart the "
                        "shell's spaces (work, personal, desktop, terminal, browser), JSON out; `line` prints the "
                        "forced-command key line it is meant for. Under that line it reads $SSH_ORIGINAL_COMMAND "
                        "and refuses anything but one verb and one space")
    auth = sub.add_parser("auth", help="the owner's key slots, like ZFS / LUKS key slots: one secret per device or "
                                       "browser, each the login for the workbench, the event stream, the terminal, "
                                       "the Browser and other local pages (webauth.py; ~/.config/brahman/owner.d)")
    asub = auth.add_subparsers(dest="action", required=True)
    t = asub.add_parser("new", help="a new secret in a slot, printed once (only its SHA-256 is kept)")
    how = t.add_mutually_exclusive_group(required=True)
    how.add_argument("--append", metavar="NAME", help="a new slot (a name in use is refused: --replace)")
    how.add_argument("--replace", metavar="NAME", help="a new secret for that slot: its old one stops at once")
    how.add_argument("--replace-all", metavar="NAME", dest="replace_all",
                     help="every slot retired, then this one alone: every device sets up again (a leak)")
    t.add_argument("--note", default="", help="one line: what or where it is (\"John's browser, Chrome on the Air\")")
    asub.add_parser("list", help="the slots: name, when made, note (never a hash or a secret)")
    t = asub.add_parser("remove", help="retire one slot (a lost device): its secret stops at once")
    t.add_argument("name")
    peer = sub.add_parser("peer", help="pass git bundles between two brahmans with one shared secret "
                                       "(BRAHMAN_PEER_SECRET); a restricted environment only (peer.py)")
    psub = peer.add_subparsers(dest="action", required=True)
    t = psub.add_parser("serve", help="receive bundles into the inbox; nothing is applied or run")
    t.add_argument("--bind", default="", help="where to listen (default peers.toml's, else 127.0.0.1; a LAN, VPN or tunnel address only)")
    t.add_argument("--port", type=int, default=0, help="default peers.toml's, else 8790")
    t = psub.add_parser("send", help="make a git bundle of a range and send it, signed")
    t.add_argument("url", help="a peer's name from peers.toml, or its address, e.g. http://192.0.2.2:8790")
    t.add_argument("repo", help="the repository to bundle")
    t.add_argument("range", help='what to bundle, as git bundle create takes it, e.g. "main..my-fix" or "my-fix"')
    t.add_argument("--note", default="", help="what it is and where to look (a share, a PR)")
    t.add_argument("--name", default="", help="who sends it (default this machine's short name)")
    psub.add_parser("inbox", help="what came, newest first")
    t = psub.add_parser("event", help="send one story event to a peer, signed (specs/multi-brahman.md); kept here too")
    t.add_argument("url", help="a peer's name from peers.toml, or its address")
    t.add_argument("--story", required=True, help="<machine>#<number>, e.g. a#12")
    t.add_argument("--step", required=True)
    t.add_argument("--what", required=True, choices=["plan", "start", "mark", "note", "done", "fail", "answer"])
    t.add_argument("--text", default="")
    t.add_argument("--by", default="", help="where it runs: <machine>/<session>")
    t.add_argument("--bundle", default="", help="a bundle sent before, by its inbox name")
    t.add_argument("--name", default="", help="who sends it (default peers.toml's name)")
    t = psub.add_parser("story", help="one story on every machine: start, mark, show, list, sync "
                                      "(specs/multi-brahman.md)")
    ssub = t.add_subparsers(dest="story_action", required=True)
    s = ssub.add_parser("start", help="a story here; its card in your chats; the plan to every peer")
    s.add_argument("title")
    s.add_argument("--step", action="append", required=True, help="<name> (this machine's) or <name>@<machine>; in order")
    s = ssub.add_parser("mark", help="this machine's step moved; sent to every peer, the card moves")
    s.add_argument("story", help="<machine>#<number>, e.g. linux-host#12")
    s.add_argument("step")
    s.add_argument("--status", default="done", choices=["doing", "done", "failed", "skipped"])
    s.add_argument("--note", default="")
    s.add_argument("--by", default="", help="<machine>/<session> (default this machine and session)")
    s = ssub.add_parser("show", help="the whole story, as this machine has it")
    s.add_argument("story")
    ssub.add_parser("list", help="the stories this machine has")
    s = ssub.add_parser("sync", help="catch up with every peer, both ways (after being away)")
    s.add_argument("peers", nargs="*", help="only these peers")
    t = psub.add_parser("events", help="the story events kept here, in the order they came")
    t.add_argument("--story", default="")
    t = psub.add_parser("log", help="the peer log: received, refused, sent, checks")
    t.add_argument("--last", type=int, default=50)
    psub.add_parser("doctor", help="check the secret, where serve listens, and every peer (a signed ping both ways)")
    t = psub.add_parser("setup", help="the peers as instructions: ~/.claude/rules/brahman-peers.md (and a block in Codex's AGENTS.md): off by default")
    g = t.add_mutually_exclusive_group(required=True)
    g.add_argument("--instructions", action="store_true", help="turn it on: peers.toml (never the secret) as instructions")
    g.add_argument("--off", action="store_true", help="turn it off: the block is taken out")
    t.add_argument("--dry-run", action="store_true", help="print the block, change nothing")
    t = sub.add_parser("scan", help="add a Feishu or Lark app by scanning a QR code: written, paired and "
                                    "linked in one step, on a buddy already set up")
    t.add_argument("brand", choices=["feishu", "lark"])
    g = t.add_mutually_exclusive_group()
    g.add_argument("--new", action="store_const", const="new", dest="use", help="a new app (the QR code)")
    g.add_argument("--current", action="store_const", const="current", dest="use",
                   help="the app this buddy uses now: check its scopes, a QR code to turn on what is missing")
    g.add_argument("--app", metavar="APP_ID", help="another app you have (its Secret is asked, hidden)")
    t.add_argument("--yes", action="store_true", help="replace an app that is set already without asking")
    t.add_argument("--restart", action="store_true", help="restart the buddy afterwards without asking")
    t = sub.add_parser("allow", help="pair an id the bot told you (tg:..., ou_...): it may use the bot")
    t.add_argument("id")
    t.add_argument("--chat", default="", help="its chat, for Lark (oc_...); a Telegram DM's is its id")
    t.add_argument("--name", default="buddy", help="the service's name, for the restart hint")
    t = sub.add_parser("push", help="web push: test sends one notification to every subscribed browser")
    t.add_argument("action", choices=["test"])
    sub.add_parser("tui", help="doctor, config, peers and the peer log in one terminal screen "
                              "(the workbench's Setup tab is the same)")
    t = sub.add_parser("config", help="a menu to change the setup: language, chats, tokens, pairing, port")
    t.add_argument("--offline", action="store_true", help="after saving, check without calling the chat apps")
    t.add_argument("--name", default="buddy", help="the service to restart after saving")
    t = sub.add_parser("doctor", help="what works, what is missing, and how to fix it (exit 1 on a ❌)")
    t.add_argument("--offline", action="store_true", help="don't call the chat apps")
    t.add_argument("--json", action="store_true", help="the rows as JSON, for scripts and cron")
    t.add_argument("--peers", action="store_true", help="also the peer checks (buddy peer doctor)")
    t.add_argument("--name", default="buddy", help="the service's name")
    t = sub.add_parser("update", help="look for a newer release and install it, after you say yes")
    g = t.add_mutually_exclusive_group()
    g.add_argument("--check", action="store_true", help="only look: installed, newest, what is new (exit 10 when there is a newer one)")
    g.add_argument("--back", action="store_true", help="one step back, to the version that ran before the last update")
    g.add_argument("--auto-check", choices=["on", "off"], help="buddy serve looks once a day by itself (off by default); "
                   "it never installs by itself")
    t.add_argument("--yes", action="store_true", help="don't ask")
    t = sub.add_parser("service", help="keep `buddy serve` running (systemd on Linux, launchd on macOS, the "
                                       "Startup folder on Windows): install, status, restart, uninstall")
    t.add_argument("action", choices=["install", "status", "restart", "uninstall"],
                   help="status exits 0 when it runs, 3 when not; uninstall keeps the file as a backup")
    t.add_argument("--name", default="buddy", help="the unit's name (default buddy.service)")
    t.add_argument("--enable", action="store_true", help="also enable and start it")
    t.add_argument("--dry-run", action="store_true", help="print the unit, write nothing")
    t.add_argument("--force", action="store_true", help="replace a unit; the old one is kept as a backup")
    t = sub.add_parser("serve", help="answer chat messages on every configured channel")
    t.add_argument("--view", default=None, metavar="MODE", help="the view mode, fixed while it runs: public (only "
                   "public stories, the default), private (also private ones), super-private (also super-private ones); "
                   "else $BUDDY_VIEW; every surface follows it: the page, the chat cards, the Lark table, push")
    sub.add_parser("jobs", help="list scheduled jobs")
    job = sub.add_parser("job", help="run one job and post the result")
    job.add_argument("name")
    duty = sub.add_parser("duty", help="run one check of a duty and post what changed")
    duty.add_argument("name")
    duty.add_argument("--act", default="", help="what an answer asked for, e.g. 'draft <PR key>'")
    ask = sub.add_parser("ask", help="ask your chats a question with buttons; the first answer wins")
    ask.add_argument("question")
    ask.add_argument("options", nargs="+", metavar="KEY=LABEL")
    t = sub.add_parser("notify", help="one notice from another program on this machine, posted like any post: "
                       "the event stream, web push, the iPhone app, the web chat and the chat apps, each as [notify] says")
    t.add_argument("title", help="its first line, e.g. '📦 backup finished'")
    t.add_argument("--body", default="", help="the text under it (markdown); the title alone when empty")
    sub.add_parser("bitable", help="sync runs, asks, PRs, threads to the Lark Base now; print its link")
    stories = sub.add_parser("stories", help="every upstream MR story, and whose turn it is")
    stories.add_argument("--json", action="store_true")
    family = sub.add_parser("family", help="post a family's scheduled message (the monthly report, ...)")
    family.add_argument("name")
    family.add_argument("--print", action="store_true", help="print it here instead of posting")
    short = sub.add_parser("short", help="a short story: work that waits on pipelines between its steps, "
                                         "one card in your chats, changed as it goes")
    tsub = short.add_subparsers(dest="action", required=True)
    tsub.add_parser("tool-hook", help="Claude Code's PostToolUse hook (scripts/buddy-short): the owner's own tools "
                                      "a step used, by name (tooluse.py)")
    t = tsub.add_parser("tools", help="install or remove the tool hook in ~/.claude/settings.json (a dated copy first)")
    t.add_argument("what", choices=["install", "uninstall"])
    t.add_argument("--settings", default=str(Path.home() / ".claude" / "settings.json"))
    t = tsub.add_parser("demo", help="⭐ tag a story for demos: the workbench's ⭐ Demo filter shows only these")
    t.add_argument("number", type=int)
    t.add_argument("value", nargs="?", choices=["on", "off"], help="none: show it")
    t = tsub.add_parser("private", help="mark a story private or public by hand (auto: back to the marker); "
                                        "super-private: shown only where the server runs in view mode super-private, "
                                        "and never lowered (privacy.py)")
    t.add_argument("number", type=int)
    t.add_argument("value", nargs="?", choices=["on", "off", "auto", "super-private"], help="none: show it")
    t = tsub.add_parser("show", help="one story's card, in full, in this terminal (any privacy level); needs no chat")
    t.add_argument("number", type=int)
    t = tsub.add_parser("stop", help="ask a story's executor to stop, as ■ Stop on its card does")
    t.add_argument("number", type=int)
    t = tsub.add_parser("start", help="a new short story; prints its number")
    t.add_argument("title")
    t.add_argument("--mark", action="append", default=[], help="a mark expected (repeat, in order); "
                   "a fork: \"CI green? yes | no=fix, rerun\" (2-4 options, up to 3 steps each); "
                   "a loop: \"soak ×3\" or \"build × linux, mac, win\" (2-9 rounds); "
                   "an open loop, a retry: \"rerun ×?\" (one line per try, up to 20); "
                   "a fan-out, parallel work: \"port ‖ linux, mac, win\" or \"port || …\" (2-9 branches at once)")
    t.add_argument("--who", default="", help="who does the work, e.g. the session's name")
    t.add_argument("--note", default="")
    t.add_argument("--parent", default="", help="a child story of that step: \"12:build\", or \"12:build:mac\" "
                   "for a loop's round or a fan-out's branch (default: $BUDDY_STORY); one level, one child per step")
    t.add_argument("--super-private", action="store_true", help="super-private from the start: no card, page, table "
                   "or push shows it unless the server runs in view mode super-private; never lowered (privacy.py)")
    t = tsub.add_parser("mark", help="a mark happened (added if it was not planned)")
    t.add_argument("number", type=int)
    t.add_argument("name")
    t.add_argument("--status", default="done", choices=shorts.STATUSES)
    t.add_argument("--note", default="")
    t.add_argument("--took", help="for a fork: the option it went down")
    t.add_argument("--round", type=int, help="for a loop: the round, from 1 (default: the current one)")
    t.add_argument("--branch", help="for a fan-out (\"port ‖ linux, mac, win\"): the branch, by its name (needed)")
    t.add_argument("--in", dest="inputs", action="append", metavar="KEY=VALUE",
                   help="what the step used: a SHA, a run id, an artefact (repeat it)")
    t.add_argument("--out", dest="outputs", action="append", metavar="KEY=VALUE",
                   help="what the step made: a SHA, a run id, a release (repeat it)")
    t = tsub.add_parser("plan", help="more marks expected")
    t.add_argument("number", type=int)
    t.add_argument("marks", nargs="+")
    t = tsub.add_parser("note", help="a line on the card that is not a mark")
    t.add_argument("number", type=int)
    t.add_argument("text")
    t = tsub.add_parser("ask", help="a question for the owner on the card; prints `question <id>`")
    t.add_argument("number", type=int)
    t.add_argument("question", nargs="?", default="", help="the question (with --fork: the fork's name)")
    t.add_argument("--option", action="append", default=[], help="a button to answer with (repeat)")
    t.add_argument("--fork", default="", help="a fork's name: its options are the buttons, the answer the branch")
    t.add_argument("--wait", action="store_true", help="block until it is answered, as `wait` does")
    t.add_argument("--timeout", type=float, help="with --wait: give up after this many seconds (exit 4)")
    t = tsub.add_parser("wait", help="block until a question is answered (0), a stop is asked (3), "
                                     "or --timeout seconds pass (4); needs no chat")
    t.add_argument("number", type=int)
    t.add_argument("question", type=int, nargs="?", help="its id (default: the last one asked)")
    t.add_argument("--timeout", type=float, help="seconds; 0 looks once; default: wait for ever")
    t = tsub.add_parser("done", help="the short story ended")
    t.add_argument("number", type=int)
    t.add_argument("--failed", action="store_true")
    t.add_argument("--note", default="")
    t.add_argument("--free", action="store_true", help="the window's title says `<name> free` "
                                                      "when no story of it is left")
    t = tsub.add_parser("check", help="stop asked? replies not read yet? (exit 3: stop); needs no chat")
    t.add_argument("number", type=int)
    t = tsub.add_parser("attach", help="run inside a session: type a note there when a reply comes "
                                       "(start does it for a new story); needs no chat")
    t.add_argument("number", type=int)
    t = tsub.add_parser("list", help="the short stories still running (--all: every one)")
    t.add_argument("--all", action="store_true")
    team = sub.add_parser("team", help="a team: one live card per kit, a row per long-lived member; "
                                       "the RM runs it (specs/team.md)")
    msub = team.add_subparsers(dest="action", required=True)
    t = msub.add_parser("new", help="a team, its rel (the RM) and its card")
    t.add_argument("team")
    t.add_argument("--rel", required=True, metavar="NAME",
                   help="the session carrying its RM (claude --name), e.g. freerdp-rel-g1")
    t = msub.add_parser("join", help="a member joins the team, keyed by its lineage (the name without -g<N>): "
                                     "new, a retired lineage's next generation, or one another team has")
    t.add_argument("team")
    t.add_argument("name", help="the session carrying it (claude --name)")
    t.add_argument("--role", default="comp", choices=[k for k in teams.KINDS if k != "rel"],
                   help="a po per area (one with no area is the team's only po); any number of comp, rev, dbg, edu, chief (a comp per area)")
    for t in (msub.choices["new"], msub.choices["join"]):
        t.add_argument("--area", default="", help="what it owns, in a few words (a comp's area)")
        t.add_argument("--project", default="", help="its repository (its book is in that project's memory)")
        t.add_argument("--book", default="", help="the book's file name (default role-<lineage>.md)")
    t = msub.add_parser("handover", help="the old generation retires, the new one carries the member "
                                         "(a rel's or a po's too), on every team naming it")
    t.add_argument("old")
    t.add_argument("new")
    t.add_argument("--note", default="")
    t = msub.add_parser("rename", help="the live generation's new name, the same generation, on whichever team "
                                       "(names: <context>-<role>-g<N>); no alias for the old one")
    t.add_argument("old")
    t.add_argument("new")
    t = msub.add_parser("merge", help="fold a retired duplicate (its lineage) into the live member NAME, its "
                                      "history kept; NAME may then take a name from it (rename)")
    t.add_argument("dup", help="the duplicate's lineage (retired, on no team)")
    t.add_argument("name", help="the live member's name")
    t = msub.add_parser("set", help="correct a member's role, area, project or book")
    t.add_argument("name")
    t.add_argument("--role", default="", choices=["", *teams.KINDS])
    t.add_argument("--area", default="")
    t.add_argument("--project", default="")
    t.add_argument("--book", default="")
    t = msub.add_parser("retire", help="off this team's card, the record kept; on no team any more, its "
                                       "generation retires (not a team's rel: hand it over)")
    t.add_argument("team")
    t.add_argument("name")
    t.add_argument("--note", default="")
    t = msub.add_parser("show", help="the card's text, looked at now (exact ctx); needs no chat")
    t.add_argument("team")
    t = msub.add_parser("check", help="the owner's replies on the card, each once; needs no chat")
    t.add_argument("team")
    msub.add_parser("list", help="every team, one line each")
    t = msub.add_parser("demo", help="⭐ tag a team for demos (the workbench's ⭐ Demo filter)")
    t.add_argument("team")
    t.add_argument("value", nargs="?", choices=["on", "off"], help="none: show it")
    t = msub.add_parser("private", help="mark a team's card private or public on the workbench page "
                                        "(private until marked; the public view hides it)")
    t.add_argument("team")
    t.add_argument("value", nargs="?", choices=["on", "off"], help="none: show it")
    msub.add_parser("doc", help="print TEAM.md: the team rule's detail (roles, books, generations, the card)")
    t = msub.add_parser("books", help="every live member's book against its work, ctx and years (books.py); "
                                      "--due: only those to save now")
    t.add_argument("--due", action="store_true")
    t = msub.add_parser("book-tail", help="after a crash: the transcript after the book's last save, as a short "
                                          "draft in ~/.cache/rm/briefs/ for the successor (no model)")
    t.add_argument("name", help="the member's session name, e.g. freerdp-po-g6")
    t = msub.add_parser("book-hook", help="Claude Code's book hooks for members: none = SessionStart (after a "
                                          "compaction: the reminder and the book's head), stop = at 40/60/80 %% of "
                                          "the compaction window write the book, precompact = the draft and what "
                                          "the summary keeps; install|uninstall all three in ~/.claude/settings.json")
    t.add_argument("what", nargs="?", choices=["install", "uninstall", "stop", "precompact"])
    t.add_argument("--settings", default=str(Path.home() / ".claude" / "settings.json"))
    t = msub.add_parser("setup", help="install the team rule (names, window titles, generations): "
                                      "~/.claude/rules/brahman-team.md, and a managed block in "
                                      "~/.codex/AGENTS.md unless a generator copies the rules file there")
    t.add_argument("--dry-run", action="store_true", help="print the plan and the rule, change nothing")
    t.add_argument("--uninstall", action="store_true", help="delete the rules file and remove exactly the block")
    t.add_argument("--agent", choices=("claude", "codex", "all"), default="all")
    long = sub.add_parser("long", help="a long story: one agent session mirrored to a thread in your chats")
    lsub = long.add_subparsers(dest="action", required=True)
    t = lsub.add_parser("hook", help="a hook event on stdin (scripts/buddy-long hook)")
    t.add_argument("--engine", default="claude-code", choices=longs.ENGINES)
    t = lsub.add_parser("register", help="this terminal's Codex is a long story (scripts/buddy-long codex)")
    t.add_argument("--pid", type=int, required=True)
    t.add_argument("--title", default="")
    lsub.add_parser("list", help="every long story")
    t = lsub.add_parser("demo", help="⭐ tag a long story for demos (the workbench's ⭐ Demo filter)")
    t.add_argument("number", type=int)
    t.add_argument("value", nargs="?", choices=["on", "off"], help="none: show it")
    t = lsub.add_parser("private", help="mark a long story private or public by hand (auto: back to the marker)")
    t.add_argument("number", type=int)
    t.add_argument("value", nargs="?", choices=["on", "off", "auto"], help="none: show it")
    for name, helptext in (("status", "who holds a long story's session, and what applies now"),
                           ("handover", "the buddy lets go of the session, kept for your terminal"),
                           ("takeback", "the buddy holds the session again (a live process)"),
                           ("take", "hand over and print the folder and session id (scripts/buddy-long take)")):
        t = lsub.add_parser(name, help=helptext)
        t.add_argument("number", type=int)
    t = sub.add_parser("procs", help="the buddy's children under one umbrella (buddy.slice): list them, or kill them all")
    t.add_argument("action", nargs="?", choices=["list", "kill"], default="list")
    topic = sub.add_parser("topic", help="topics: conversations beside the main one")
    tosub = topic.add_subparsers(dest="action", required=True)
    t = tosub.add_parser("close", help="close topics: the web drops their tabs, Telegram closes "
                         "its forum topics (Lark threads stay); nothing is deleted")
    t.add_argument("ids", nargs="+", help="topic ids, e.g. t4 t6")
    args = ap.parse_args()
    if args.cmd is None:  # `buddy` on its own: where things stand
        return _status(args.config)
    if args.cmd == "peer":  # its own port and inbox: no channel, no buddy state
        from . import peer
        return peer.main(args)
    if args.cmd == "scan":  # setting up: a Feishu/Lark app by QR code, paired and linked (scan.py)
        from . import scan
        return scan.run(install.config_path(args.config), args.brand, yes=args.yes, restart=True if args.restart else None,
                        use="app" if args.app else args.use, app_id=args.app or "")
    if args.cmd == "push":  # one test notification to every subscribed browser (sent on purpose)
        from . import webpush
        st = Path(os.environ.get("XDG_STATE_HOME", "~/.local/state")).expanduser() / "work_brahman"
        if not webpush.subs(st):
            print("no browser subscribed: [notify] webpush = \"ends\", restart the buddy, then 🔔 in the workbench",
                  file=sys.stderr)
            return 2
        r = webpush.send(st, "brahman · push test", "If you see this, web push works.", "http://127.0.0.1:8787/")
        print(f"sent to {r['sent']} browser(s); failed {r['failed']}; dropped {r['dropped']} (gone)")
        return 0 if r["failed"] == 0 and r["sent"] else 1
    if args.cmd == "tui":  # setting up, in one screen: no channel, no buddy state
        from . import buddy_tui
        return buddy_tui.run(install.config_path(args.config))
    if args.cmd == "setup" and args.remote is not None:  # the quick start's fix step: no channel, no state
        from . import remote_setup
        path = install.config_path(args.config)
        cfg = tomllib.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        return remote_setup.main(args.remote, os.environ, cfg)
    if args.cmd == "update":  # no channel; the state folder only for what it remembers
        path = install.config_path(args.config)
        cfg = tomllib.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        return _update(args, _state_dir(), cfg)
    if args.cmd in ("init", "allow", "config", "doctor", "service", "setup"):  # setting up: no channel, no state
        from . import workbench
        return {"init": install.init, "allow": install.allow, "config": configure.config,
                "doctor": install.doctor, "service": install.service, "setup": workbench.setup}[args.cmd](args)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    args.config = str(install.config_path(args.config))
    install.load_env(Path(args.config))
    cfg = tomllib.loads(Path(args.config).read_text(encoding="utf-8")) if Path(args.config).exists() else {}
    text.set_language(cfg.get("buddy", {}).get("language"))
    jobs = cfg.get("jobs", {})
    state = Path(os.environ.get("XDG_STATE_HOME", "~/.local/state")).expanduser() / "work_brahman"
    _private(state)
    from . import reach
    reach.state = state  # a chat app that can't be reached is kept there, said once (reach.py)
    if args.cmd == "serve":  # one buddy per state: a second would fight the first for the chats
        from . import privacy
        try:  # the view mode (privacy.py) first: a bad value refuses to start, before any lock or card
            view = privacy.view_of(getattr(args, "view", None))
        except ValueError as e:
            print(f"buddy serve: {e}", file=sys.stderr)
            return 2
        lock = state / "serve.lock"
        held = portable.hold(lock)
        if held is None:
            pid = portable.holder(lock)
            print(f"buddy serve is already running{f' (pid {pid})' if pid else ''}: a second one would fight it "
                  f"for the same chats and state.\n  see it: systemctl --user status buddy   (or {lock}.pid)",
                  file=sys.stderr)
            return 3
        _SERVE_LOCK.append(held)  # held until this process ends
        privacy.serve_view(state, view)  # every other process here follows it (state/view.json)
        log.info("view mode: %s (fixed until the next start)", view)
        if portable.WINDOWS:  # its log is the cmd.exe window there: a turn's traceback scrolled away
            from logging.handlers import RotatingFileHandler
            h = RotatingFileHandler(state / "buddy.log", maxBytes=1_000_000, backupCount=3, encoding="utf-8")
            h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
            logging.getLogger().addHandler(h)  # beside the window: a "buddy 出错" in chat has its traceback here
    # web push (webpush.py): a pseudo-chat beside the owner's chats, always: [notify] webpush is
    # followed live (notify.watch), off by default, so turning it on needs no restart
    # the event stream (events.py): its own pseudo-chat and [notify] events, before web push's, so the
    # browsers' push of an event carries the stream's id
    # APNs (apns.py): the owner's own apps, after web push, the same decision and id; off by default
    from . import apns, events, notify, webpush
    notify.watch(Path(args.config))
    push_on = True
    linked = Linked(list(cfg.get("me", {}).get("chats", [])) + [events.CHAT, webpush.CHAT, apns.CHAT])  # this order (test_events)
    home = linked.chats[0] if linked.chats else ""  # where a job or duty without chat_id posts
    duties = {name: DUTIES[name]({"chat_id": home} | d, state)
              for name, d in cfg.get("duties", {}).items() if name in DUTIES}
    families = {name: f(state, cfg) for name, f in FAMILIES.items()}

    if args.cmd == "stories":  # read-only, needs no channel
        if args.json:
            print(json.dumps({n: f.stories() for n, f in families.items()}, indent=1, ensure_ascii=False))
        else:
            print(families["upstream-mr"].markdown("all"))
        return 0
    if args.cmd == "family" and args.print:
        if args.name not in families:
            print(f"no family {args.name!r} (known: {', '.join(families)})", file=sys.stderr)
            return 2
        print(families[args.name].scheduled())
        return 0
    if args.cmd == "procs":  # the umbrella (procs.py): needs no channel
        if not procs.configure(state):
            print("no systemd user manager here: the children run as process groups of `buddy serve`")
            return 1
        if args.action == "kill":
            n = procs.kill_all()
            print(f"stopped {procs.SLICE}: {n} running")
            return 0
        rows = procs.listing()
        for m in rows:
            tag = m.get("tag") or {}
            what = (f"long #{tag['story']}" if "story" in tag else tag.get("key") or tag.get("chat") or "")
            print(f"{'▶ running' if m['running'] else '  ended  '}  {m['unit']:<28} {m['kind']:<5} "
                  f"{m['started']}  rc={m.get('rc', '-')}  {what}")
        print(f"{sum(m['running'] for m in rows)} running, {len(rows)} on record; "
              f"`buddy procs kill` stops them all ({procs.SLICE})")
        return 0
    if args.cmd == "short" and args.action == "tool-hook":  # every PostToolUse of an attached session: no chat calls
        from . import tooluse
        try:
            event = json.loads(sys.stdin.read() or "{}")
        except ValueError:
            return 0
        said = tooluse.hook(state, event, cfg)
        if os.environ.get("BUDDY_HOOK_DEBUG"):
            print(said, file=sys.stderr)
        return 0
    if args.cmd == "short" and args.action == "tools":  # the owner's settings file only
        from . import tooluse
        print(tooluse.install(Path(args.settings), remove=args.what == "uninstall"))
        return 0
    if args.cmd in ("short", "long") and args.action in ("private", "demo"):  # the story file only: no chat calls
        return _story_private(state, args.cmd, args.number, args.value, args.action)
    if args.cmd == "long" and args.action == "list":  # read-only, needs no channel
        print(longs.board(state))
        return 0
    if args.cmd == "long" and args.action == "status":  # read-only, needs no channel
        print(long_live.status(state, args.number))
        return 0
    if args.cmd == "long" and args.action == "register":  # before codex starts: no chat calls
        longs.register(state, pid=args.pid, cwd=os.getcwd(), title=args.title or os.path.basename(os.getcwd()),
                       sty=os.environ.get("STY", ""), window=os.environ.get("WINDOW", ""))
        return 0
    team_opts = teams.settings(cfg)
    if args.cmd == "auth":  # the key slots' files only: no state, no chat
        return _auth(args)
    if args.cmd == "team" and args.action == "doc":  # the package's own TEAM.md: no state, no chat
        from . import team_setup
        print(team_setup.doc(), end="")
        return 0
    if args.cmd == "team" and args.action == "setup":  # the instruction files only: no state, no chat
        from . import team_setup
        agents = team_setup.AGENTS if args.agent == "all" else (args.agent,)
        return team_setup.run(agents, dry_run=args.dry_run, uninstall=args.uninstall)
    if args.cmd == "team" and args.action in ("private", "demo"):  # the team file only: no chat calls
        return _story_private(state, "team", args.team, args.value, args.action)
    if args.cmd == "team" and args.action in ("books", "book-tail", "book-hook"):  # books.py: no chat calls
        from . import books
        if args.action == "books":
            print(books.show(state, due_only=args.due))
        elif args.action == "book-tail":
            print(books.write_tail(state, args.name))
        elif args.what in ("install", "uninstall"):
            print(books.install(Path(args.settings).expanduser(), remove=args.what == "uninstall"))
        else:  # a hook itself: never break the session over it (nothing printed, exit 0)
            try:
                run = {"stop": books.stop, "precompact": books.precompact}.get(args.what or "", books.hook)
                out = run(json.loads(sys.stdin.buffer.read().decode("utf-8", "replace") or "{}"), state)
            except Exception:  # noqa: BLE001
                out = ""
            if out:
                print(out)
        return 0
    if args.cmd == "team" and args.action in ("show", "check", "list"):  # the team files only: no chat calls
        if args.action == "list":
            print(teams.board(state))
            return 0
        if args.action == "show":
            out = teams.show(state, args.team, team_opts)
            print(out if out else f"no team {args.team!r}", file=sys.stdout if out else sys.stderr)
            return 0 if out else 2
        fresh = teams.news(state, args.team)
        if fresh is None:
            print(f"no team {args.team!r}", file=sys.stderr)
            return 2
        for r in fresh:
            print(f"💬 reply from the owner ({r['where']}, {r['at'][11:16]}): {r['text']}")
        return 0
    if args.cmd == "short" and args.action == "list":  # read-only, needs no channel
        # a terminal sees every level; piped to another program, only what the view mode shows
        print(shorts.board(state, everything=args.all, view="super-private" if sys.stdout.isatty() else None))
        return 0
    if args.cmd == "short" and args.action == "show":  # one story, in full, here: no chat calls
        s = shorts.load(state, args.number)
        if s is None:
            print(f"no short story #{args.number}", file=sys.stderr)
            return 2
        from . import privacy
        print(f"{shorts.title(s)}  [{privacy.level(s)}]\n\n{shorts.markdown(s)}")
        return 0
    if args.cmd == "short" and args.action == "check":  # polled while waiting: no chat calls
        if shorts.load(state, args.number) is None:
            print(f"no short story #{args.number}", file=sys.stderr)
            return 2
        return _news(state, args.number)
    if args.cmd == "short" and args.action == "attach":  # the story file only: no chat calls
        if shorts.load(state, args.number) is None:
            print(f"no short story #{args.number}", file=sys.stderr)
            return 2
        if not (w := _window()):
            print(f"no Claude Code session in a pys or screen window here: short story #{args.number} "
                  "keeps to `check`", file=sys.stderr)
            return 2
        shorts.hold(state, args.number, w)
        shorts.retitle(state, w)
        print(f"short story #{args.number}: {w['mux']} window {w['window']}, claude {w['pid']}")
        return _news(state, args.number)
    if args.cmd == "short" and args.action == "wait":  # blocks on a file: no chat calls
        if shorts.load(state, args.number) is None:
            print(f"no short story #{args.number}", file=sys.stderr)
            return 2
        return _wait(state, args.number, args.question, args.timeout)
    if args.cmd == "jobs":
        for name, j in jobs.items():
            print(f"{name}\t{j.get('prompt', '')[:70]}")
        return 0

    engine = ClaudeCode(**cfg.get("claude", {}))
    channels = []
    if os.environ.get("FEISHU_APP_ID"):
        from .feishu_lazy import LazyFeishu as Feishu  # Lark's SDK only when a call needs it (3.3 s to import)
        channels.append(_quiet(Feishu(os.environ["FEISHU_APP_ID"], os.environ["FEISHU_APP_SECRET"],
                                      cfg.get("domain", "feishu")), cfg, state, ""))
    if os.environ.get("LARK_APP_ID"):  # a Lark app beside a Feishu one: its ids are lark:...
        if os.environ.get("FEISHU_APP_ID") and cfg.get("domain", "feishu") == "lark":
            print("LARK_APP_ID is a second Lark app: FEISHU_APP_ID is already on domain = \"lark\" "
                  "(set domain = \"feishu\" if that one is Feishu)", file=sys.stderr)
            return 2
        from .feishu_lazy import LazyFeishu as Feishu
        channels.append(_quiet(Feishu(os.environ["LARK_APP_ID"], os.environ.get("LARK_APP_SECRET", ""),
                                      "lark", prefix="lark:"), cfg, state, "lark:"))
    if os.environ.get("TELEGRAM_BOT_TOKEN"):  # [notify] telegram, off by default like every app (notify.py)
        channels.append(notify.Quiet(Telegram(os.environ["TELEGRAM_BOT_TOKEN"], state), notify.mode(cfg, "telegram"), "telegram"))
    gated = bool(os.environ.get("BUDDY_GATE"))
    apps = len(channels)  # the chat apps set up; none is a normal install: web only (the owner, 2026-11-22)
    if push_on and (channels or not gated):  # web push to the owner's subscribed browsers ([notify] webpush
        # live, off by default) and the event stream, with or without a chat app; but a session behind the
        # gate (no chat token, on purpose) stays with none, so its cards are left undrawn for buddy serve
        channels.append(events.channel(cfg, state))
        channels.append(webpush.channel(cfg, state))
        channels.append(apns.channel(cfg, state))
    if not channels and args.cmd == "short" and gated:
        # Behind the gate (a session in its sandbox): no chat tokens here, on purpose. The story
        # file is written all the same, and `buddy serve` draws its card (shorts.redraw).
        try:
            return _short(args, state, [], linked.of(home))
        except ValueError as e:
            print(e, file=sys.stderr)
            return 2
    if not channels:  # behind the gate only: everywhere else the stream and web push are channels
        print("no channel behind the gate: this command needs buddy serve's chats (TELEGRAM_BOT_TOKEN, "
              "LARK_APP_ID/LARK_APP_SECRET or FEISHU_APP_ID/FEISHU_APP_SECRET), which the gate hides",
              file=sys.stderr)
        return 2
    workspace = os.path.expanduser(cfg.get("workspace", "~"))

    if args.cmd == "topic" and args.action == "close":
        bad = 0
        for tid in args.ids:
            tp = topics.close(state, tid)
            if tp is None:
                print(f"{tid}: no such topic", file=sys.stderr)
                bad = 1
                continue
            shut = [chat for chat, handle in tp["threads"].items()
                    for c in channels if c.owns(chat) and hasattr(c, "close_topic") and c.close_topic(chat, handle)]
            print(f"{tid} closed ({tp['name']}){': ' + ', '.join(shut) if shut else ''}")
        return bad

    if args.cmd == "serve":
        # BUDDY_ALLOWED_OPEN_IDS is the older, Lark-only name; both are read.
        ids = os.environ.get("BUDDY_ALLOWED_IDS", "") + "," + os.environ.get("BUDDY_ALLOWED_OPEN_IDS", "")
        allowed = {x.strip() for x in ids.split(",") if x.strip()}
        commands = {name: c for d in [*duties.values(), *families.values()]
                    for name, c in d.commands().items()}
        port = cfg.get("web", {}).get("port")
        if not apps:  # no Telegram, Lark or Feishu: the workbench is where cards, asks and answers go
            log.info("no chat app: web only%s", f" (http://127.0.0.1:{port}/)" if port else
                     ": and no [web] port either, so nothing reaches the owner")
        chat = None
        if port and linked.chats:  # the web joins my chats: same session, mirrored both ways
            chat = WebChat(state)
            channels.append(notify.Quiet(chat, notify.mode(cfg, "web"), "web"))  # [notify] web; the page keeps chat itself
            linked.chats.append(CHAT)
            allowed.add(CHAT)  # the person at this machine; the server only listens on 127.0.0.1
        from . import feishu_lazy  # the long connection loads Lark's whole SDK: a line first, never silent
        feishu_lazy.say_loading = lambda line: print(line, file=sys.stderr, flush=True)
        # Every child under one umbrella (procs.py, specs/umbrella.md): a restart kills none
        if procs.configure(state):
            log.info("children run as units in %s; %d old run folders dropped", procs.SLICE, procs.clean())
        scheduler = Scheduler(cfg, str(Path(args.config).resolve()), state)
        scheduler.start()
        families["short-story"].channels = channels  # /short N <text> changes the cards
        families["team"].channels = channels  # /team NAME <text>, and the looker's redraws
        # A long story may write ([long]); the chat and duties stay as [claude]. Its sessions run
        # behind the gate, in its sandbox, with the buddy's own .env hidden from them.
        long = long_engines(cfg, env_file=install.env_file(Path(args.config).resolve()))
        shorts.start_drawer(state, channels)  # cards of stories marked from inside the sandbox
        teams.start_looker(state, channels, team_opts)  # team cards on a change; the RM woken on a reply
        long_live.start_pump(state, channels, long)  # the buddy's live sessions: their events, their hand-overs
        families["long-story"].connect(channels, long, linked, workspace)  # /newlong
        from . import bot as _bot
        _bot.NAME = str((cfg.get("buddy") or {}).get("name") or "")  # which buddy answers, in error replies
        bot = Bot(channels, engine, Sessions(state / "sessions.json"), workspace, allowed, commands,
                  state, linked, scheduler)
        bot.long_engines = long
        bot.team_opts = team_opts
        health.commit()  # what this process was started from, before the folder can move on (the Updates card)
        update.start_looking(state)  # a newer release, once a day and only while the owner's switch is on (update.py)
        # The web first (the owner, 2026-11-26: on a limited network the buddy "hung and no serve"): nothing
        # before it talks to a chat app, and the start-time posts run beside it, each call with its timeout
        w = None
        if port:  # the workbench, on the loopbacks only (127.0.0.1 and ::1)
            w = Web(int(port), state, bot, scheduler, cfg, home, chat, families, Path(args.config))
            w.start()
        threading.Thread(target=_start_notes, args=(state, channels, list(linked.chats), w, port),
                         name="start-notes", daemon=True).start()
        from . import others  # another buddy on the same Feishu/Lark bot: looked for once, said once
        others.tell = lambda md: post_all(channels, list(linked.chats), md, title="buddy")
        others.check_start(channels, list(linked.chats))
        adopted = procs.adopt(bot.adopted)  # what the last instance left running: delivered when it ends
        if adopted:
            log.info("adopted %d runs from the last instance: %s", len(adopted), ", ".join(adopted))
        if "bitable" in cfg and os.environ.get("FEISHU_APP_ID"):  # the Lark Base workbench
            feishu_lazy.loading_kit()
            from .bitable import Bitable
            Bitable(os.environ["FEISHU_APP_ID"], os.environ["FEISHU_APP_SECRET"],
                    feishu_domain(cfg), state, cfg).start()
        bot.serve()
        return 0

    if cfg.get("web", {}).get("port") and linked.chats:
        # The web chat lives in `buddy serve`; this process posts to it through the outbox.
        channels.append(notify.Quiet(WebRelay(state), notify.mode(cfg, "web"), "web"))  # [notify] web
        linked.chats.append(CHAT)

    if args.cmd == "bitable":
        if not os.environ.get("FEISHU_APP_ID"):
            print("the Base needs FEISHU_APP_ID/FEISHU_APP_SECRET", file=sys.stderr)
            return 2
        from .bitable import Bitable
        b = Bitable(os.environ["FEISHU_APP_ID"], os.environ["FEISHU_APP_SECRET"], feishu_domain(cfg), state, cfg)
        print(f"{b.sync()} rows sent; {b.url()}")
        return 0

    if args.cmd == "long" and args.action in ("handover", "takeback", "take"):
        try:
            if args.action == "handover":
                print(long_live.handover(state, channels, args.number) or "ok")
            elif args.action == "takeback":
                story = longs.load(state, args.number) or {}
                engines = long_engines(cfg, env_file=install.env_file(Path(args.config).resolve()))
                print(long_live.takeback(state, channels, args.number,
                                         longs.pick(engines, "claude-code", story.get("mode"))) or "ok")
            else:
                cwd, sid = long_live.take(state, channels, args.number)
                print(f"{cwd}\n{sid}")
        except ValueError as e:
            print(e, file=sys.stderr)
            return 2
        return 0
    if args.cmd == "long":  # the hook: post to the story's threads, never fail the session
        try:
            return run_long_hook(state, channels, linked.of(home), args.engine)
        except Exception:
            logging.exception("long story hook failed")
            return 0

    if args.cmd == "team":
        try:
            return _team(args, state, channels, linked.of(home), team_opts)
        except ValueError as e:  # a rule broken: a second RM, a name reused, no such role
            print(e, file=sys.stderr)
            return 2

    if args.cmd == "short":
        try:
            return _short(args, state, channels, linked.of(home))
        except ValueError as e:  # a fork that breaks the rules, an option it doesn't have
            print(e, file=sys.stderr)
            return 2

    if args.cmd == "ask":  # try the buttons: the answer shows up in every chat and in asks/
        options = [o.split("=", 1) for o in args.options]
        if any(len(o) != 2 for o in options):
            print("options look like KEY=LABEL, e.g. A='keep ours'", file=sys.stderr)
            return 2
        a = asks.create(state, channels, linked.of(home), args.question, title=text.t("ask.title"),
                        options=options)
        print(f"ask {a['id']} posted to {', '.join(a['copies']) or 'no chat'}")
        return 0 if a["copies"] else 1

    if args.cmd == "notify":  # another local program's notice (#605): a post, so [notify] rules
        from . import privacy, webpush
        ref = webpush.where("post", args.title)[0]  # "#12" in the title: short story 12, as web push reads it
        if ref and privacy.hidden_ref(state, ref):
            print(f"not posted: {ref} is above the view mode ({privacy.ceiling(state)})", file=sys.stderr)
            return 0
        why: dict = {}
        posted = post_all(channels, linked.of(home), args.body or args.title, title=args.title, why=why)
        print("handed to " + (", ".join(c for c, ok in posted.items() if ok) or "no chat")
              + "".join(f"; {c}: {w}" for c, w in why.items()))
        return 0 if outcome(posted, why) != "failed" else 1

    if args.cmd == "duty":
        return run_duty(duties, args.name, channels, state, linked, args.act)

    if args.cmd == "family":
        return run_family(families, args.name, cfg.get("families", {}).get(args.name, {}),
                          channels, state, linked, home)

    j = jobs.get(args.name)
    if j is None:
        print(f"no job {args.name!r} in {args.config}", file=sys.stderr)
        return 2
    chats = linked.of(j.get("chat_id") or home)
    if not any(c.owns(chat) for chat in chats for c in channels):
        print(f"no configured channel for {chats!r}", file=sys.stderr)
        return 2
    run = from_env(state, "job", args.name)
    r = engine.run(j["prompt"], cwd=os.path.expanduser(j.get("cwd", workspace)))
    run.step("agent", engine="claude-code", session_id=r.session_id, ok=r.ok, denied=r.denied,
             cost=r.cost)
    note = text.t("denied", tools=", ".join(r.denied)) if r.denied else ""
    if r.ok:
        posted = post_all(channels, chats, r.text, title=text.workflow(args.name),
                          subtitle=text.stamp("day_date_time"), note=note)
    else:  # a failure asks what to do; ↻ runs the job again through `buddy serve`
        a = asks.create(state, channels, chats, r.text, title=text.t("ask.job_failed", name=text.workflow(args.name)),
                        options=[["retry", text.t("ask.run_again")], ["leave", text.t("btn.leave")]],
                        then={"retry": ["job", args.name]}, run=run.id, failed=True, note=note)
        posted = {c: c in a["copies"] for c in chats}
    run.step("post", chats=posted, ok=all(posted.values()))
    if r.ok:
        run.finish("ok", result=tail(r.text))
    else:
        run.finish("timeout" if r.text.startswith("timed out") else "failed",
                   error=r.text[:300], output=tail(r.detail))
    return 0 if r.ok else 1


def run_family(families: dict, name: str, fcfg: dict, channels: list, state: Path,
               linked: Linked, home: str) -> int:
    """Post a family's scheduled message, with a run record like a duty's."""
    f = families.get(name)
    if f is None:
        print(f"no family {name!r} (known: {', '.join(families)})", file=sys.stderr)
        return 2
    run = from_env(state, "family", name)
    chats = linked.of(fcfg.get("chat_id") or home)
    if not any(c.owns(chat) for chat in chats for c in channels):
        print(f"no configured channel for {chats!r}", file=sys.stderr)
        run.finish("failed", error=f"no channel for {chats}")
        return 2
    markdown = f.scheduled()
    run.step("render", chars=len(markdown))
    why = {}
    posted = post_all(channels, chats, markdown, title=text.workflow(name), subtitle=text.stamp("day_date"), why=why)
    status = outcome(posted, why)
    run.step("post", chats=posted, ok=status == "ok", **({"missed": why} if why else {}))
    run.finish(status, result=tail(markdown))
    return 0 if status != "failed" else 1


def run_duty(duties: dict, name: str, channels: list, state: Path, linked: Linked,
             act: str = "") -> int:
    """One check, or what an answer asked for (act); post only when there is something to say.

    A duty may leave questions in d.offers: (markdown, title, options, then). They are
    posted as asks after its message; `buddy serve` runs what the answer asks for.
    """
    d = duties.get(name)
    if d is None:
        print(f"no duty {name!r} under [duties] in buddy.toml (known: {', '.join(DUTIES)})", file=sys.stderr)
        return 2
    run = from_env(state, "duty", name)
    chats = linked.of(d.chat_id)
    if act:
        try:
            changes = d.act(act)
        except Exception as e:  # a git or forge error: say it, keep the black box
            changes = f"⚠️ {act}: {e}"
            run.finish("failed", error=str(e)[:300], output=tail(str(e)))
        run.step("act", act=act, said=changes[:200])
    else:
        if hasattr(d, "channels"):  # a duty that edits cards (stale-stories) gets the chat channels
            d.channels = channels
        changes, _ = d.tick()
        run.step("check", changes=changes.count("\n- ") + changes.startswith("- "), **getattr(d, "last", {}))
    for markdown, title, options, then in getattr(d, "offers", []):
        same = asks.still_open(state, title)
        if same:  # asked before and not answered yet: that card stands, no second one
            run.step("ask", ask=same["id"], title=title, again=True)
            continue
        a = asks.create(state, channels, chats, markdown, title=title, options=options, then=then, run=run.id)
        run.step("ask", ask=a["id"], title=title)
    if not changes:
        if run.rec["status"] == "running":
            run.finish("ok", result="no changes")
        return 0
    if not any(c.owns(chat) for chat in chats for c in channels):
        print(f"no configured channel for {chats!r}", file=sys.stderr)
        run.finish("failed", error=f"no channel for {chats}")
        return 2
    why = {}
    posted = post_all(channels, chats, changes, title=text.workflow(name), subtitle=text.stamp("day_time"),
                      note="" if act else getattr(d, "note", ""), why=why)
    status = outcome(posted, why)
    run.step("post", chats=posted, ok=status == "ok", **({"missed": why} if why else {}))
    if run.rec["status"] == "running":
        run.finish(status, result=tail(changes))
    return 0 if run.rec["status"] in ("ok", QUOTA) else 1


if __name__ == "__main__":
    sys.exit(main())
