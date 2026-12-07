"""Members' books: which are due a save, a crash's tail, and the reminder after a compaction.

The owner, 2026-12-03: "for book, the session may forgot to write, so chief help to notify them auto save, and it
should write when exit, and if crash or some others, a script help to pick the head to last save part, to write
some, and to make the new member to adjust it". Script only (the team rule: automatic work is script only): no
model runs here.

    buddy team books [--due]          every live member: its book's age against its work, ctx, years
    buddy team book-tail <name>       what the transcript holds after the book's last save, as a short draft
                                      for the successor (it reads this, never the raw transcript)
    buddy team book-hook              Claude Code's SessionStart hook (matcher "compact"): a year passed,
                                      write the book now; and the book's head, picked by a script
    buddy team book-hook stop         the Stop hook: at 40, 60 and 80 % of the compaction window, once
                                      each, the member is asked to write its book while it is warm
    buddy team book-hook precompact   the PreCompact hook: the book-tail draft, and what the summary keeps
    buddy team book-hook install|uninstall   all three hooks together

The owner, 2026-12-07: "write book first, and after compaction, read the head part, which get context by a
heuristic script". Every hook prints nothing and exits 0 on any error: a hook never breaks a session.
"""
from __future__ import annotations

import json
import os
import re
import time
from datetime import datetime
from pathlib import Path

from . import teams

DUE_HOURS = 3.0      # the book this far behind the member's last work: save it
CTX_WARN = 40        # % of the window: near the 50 % "too old" line, so the book is written while it is warm
YEARS_WARN = 4       # compactions: one before the 5 that make it too old
FRESH_MIN = 30       # a book saved within this of the member's last work is current: ctx and years don't flag it
MEMBER = re.compile(r"-g\d+$")
NOTABLE = re.compile(r"\bgit\s+(-C\s+\S+\s+)?(commit|push|tag|merge|rebase|cherry-pick|branch\s+release)|"
                     r"\bgh\s+(release|pr)\b|\bbuddy[- ](short|team)\b|\buv\s+publish\b|\btwine\b")
BRIEFS = Path.home() / ".cache" / "rm" / "briefs"


# ── where the book and the transcript are ────────────────────────────────────────────────────

def book_path(state: Path, name: str, cwd: str) -> Path | None:
    """The member's book: the team card's record first, else the project memory's role-*.md that fits the name."""
    r = teams.carrying(state, name)
    if r and r.get("project") and r.get("book"):
        return teams._claude_home() / "projects" / teams._slug(r["project"]) / "memory" / r["book"]
    mem = teams._claude_home() / "projects" / teams._slug(cwd) / "memory" if cwd else None
    books = sorted(mem.glob("role-*.md")) if mem and mem.is_dir() else []
    if not books:
        return None
    lin = teams.lineage(name)
    parts = lin.split("-")
    for want in (f"role-{lin}.md", *(f"role-{'-'.join(parts[i:])}.md" for i in range(1, len(parts)))):
        if (mem / want).exists():
            return mem / want
    return max(books, key=lambda p: p.stat().st_mtime)


def transcript(session_id: str) -> Path | None:
    hits = list((teams._claude_home() / "projects").glob(f"*/{session_id}.jsonl")) if session_id else []
    return max(hits, key=lambda p: p.stat().st_mtime) if hits else None


def session_of(name: str) -> tuple[str, str]:
    """(session id, cwd) of the newest session called `name`, live or not: the session files Claude Code
    keeps (~/.claude/sessions/<pid>.json), then the transcripts' custom titles."""
    best = (0.0, "", "")
    for p in (teams._claude_home() / "sessions").glob("*.json"):
        try:
            s = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if s.get("name") == name and s.get("sessionId"):
            t = transcript(s["sessionId"])
            m = t.stat().st_mtime if t else p.stat().st_mtime
            if m > best[0]:
                best = (m, s["sessionId"], s.get("cwd", ""))
    if best[1]:
        return best[1], best[2]
    needle = f'"customTitle":"{name}"'.encode()
    for t in sorted((teams._claude_home() / "projects").glob("*/*.jsonl"), key=lambda p: -p.stat().st_mtime)[:400]:
        try:
            with t.open("rb") as f:
                if any(needle in line for line in f):
                    return t.stem, ""
        except OSError:
            continue
    return "", ""


# ── books: which are due ─────────────────────────────────────────────────────────────────────

def rows(state: Path) -> list[dict]:
    sessions, windows = teams._sessions(), teams._pys_windows()
    out = []
    for name, s in sorted(sessions.items()):
        if not MEMBER.search(name):
            continue
        t = transcript(s["sessionId"])
        work = t.stat().st_mtime if t else None
        b = book_path(state, name, s.get("cwd", ""))
        saved = b.stat().st_mtime if b and b.exists() else None
        wid = windows.get(s["pid"])
        ctx = teams._ctx(wid) if wid is not None else None
        years = teams._years(s["sessionId"])
        why = []
        if saved is None:
            why.append("no book")
        elif work and work - saved > DUE_HOURS * 3600:
            why.append(f"book {(work - saved) / 3600:.1f}h behind its work")
        fresh = saved is not None and (work is None or work - saved < FRESH_MIN * 60)   # saved since its last work
        if ctx and ctx[0] >= CTX_WARN and not fresh:
            why.append(f"ctx {ctx[0]}%")
        if years is not None and years >= YEARS_WARN and not fresh:
            why.append(f"{years} compactions")
        out.append({"name": name, "wid": wid, "book": str(b) if b else "", "saved": saved, "work": work,
                    "ctx": ctx[0] if ctx else None, "years": years, "due": why})
    return out


def show(state: Path, due_only: bool = False) -> str:
    home = str(Path.home())
    lines = []
    for r in rows(state):
        if due_only and not r["due"]:
            continue
        age = "—" if r["saved"] is None else time.strftime("%m-%d %H:%M", time.localtime(r["saved"]))
        lines.append(f"{'DUE ' if r['due'] else 'ok  '}{r['name']:<28} w{r['wid'] if r['wid'] is not None else '-':<4}"
                     f" saved {age}  ctx {r['ctx'] if r['ctx'] is not None else '?'}%  years {r['years'] if r['years'] is not None else '?'}"
                     f"  {'; '.join(r['due'])}  {r['book'].replace(home, '~')}")
    return "\n".join(lines) or ("no book due" if due_only else "no live member")


# ── book-tail: after a crash, what the book is missing ──────────────────────────────────────

def _ts(d: dict) -> float:
    try:
        return datetime.fromisoformat(d.get("timestamp", "").replace("Z", "+00:00")).timestamp()
    except ValueError:
        return 0.0


def _text(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(c.get("text", "") for c in content if isinstance(c, dict) and c.get("type") == "text")
    return ""


def _owner_words(text: str) -> str | None:
    """The owner's own words in a user turn, or None (tool results, reminders, hook and command echoes)."""
    t = re.sub(r"<system-reminder>.*?</system-reminder>", "", text, flags=re.S).strip()
    if not t or t.startswith(("<", "Caveat:", "[Request interrupted")) or "cross-session-message" in t:
        return None
    return t


def tail(path: Path, since: float) -> dict:
    """What happened after `since` (the book's last save): the owner's words, compaction summaries, notable
    commands (commits, pushes, releases, stories), files written, messages sent, the last words said."""
    said, summaries, commands, files, sent, last = [], [], [], [], [], []
    with path.open(encoding="utf-8", errors="replace") as f:
        for line in f:
            try:
                d = json.loads(line)
            except ValueError:
                continue
            if _ts(d) <= since:
                continue
            msg = d.get("message") or {}
            when = d.get("timestamp", "")[5:16].replace("T", " ") + "Z"   # the transcript's UTC
            if d.get("type") == "user":
                if d.get("isCompactSummary"):
                    summaries.append((when, _text(msg.get("content"))[:4000]))
                elif not d.get("isMeta") and (w := _owner_words(_text(msg.get("content")))):
                    said.append((when, w[:400]))
            elif d.get("type") == "assistant":
                for c in msg.get("content") or []:
                    if not isinstance(c, dict):
                        continue
                    if c.get("type") == "text" and c.get("text", "").strip():
                        last = (last + [(when, c["text"].strip()[:600])])[-3:]
                    elif c.get("type") == "tool_use":
                        n, i = c.get("name", ""), c.get("input") or {}
                        if n == "Bash" and NOTABLE.search(i.get("command", "")):
                            commands.append((when, i["command"].strip().splitlines()[0][:220]))
                        elif n in ("Write", "Edit", "NotebookEdit") and i.get("file_path"):
                            if i["file_path"] not in files:
                                files.append(i["file_path"])
                        elif n == "SendMessage":
                            sent.append((when, f"→ {i.get('to', '?')}: {(i.get('message') or '').strip().splitlines()[0][:200] if i.get('message') else '(subscribe)'}"))
    return {"said": said[-40:], "summaries": summaries[-2:], "commands": commands[-60:], "files": files[-80:],
            "sent": sent[-30:], "last": last}


def draft(name: str, book: Path | None, since: float, t: dict, src: Path) -> str:
    home = str(Path.home())
    when = time.strftime("%Y-%m-%d %H:%M", time.localtime(since)) if since else "never (no book)"
    out = [f"# {name}: what the book is missing (book-tail, {time.strftime('%Y-%m-%d %H:%M')})", "",
           f"A script's draft (`buddy team book-tail`, no model) of the transcript after the book's last save "
           f"({when} local; the times below are UTC). The successor checks it against the files (git log, notes, results), corrects the book "
           f"from it, and never reads the raw transcript.", "",
           f"- book: {str(book).replace(home, '~') if book else '(none found)'}",
           f"- transcript: {str(src).replace(home, '~')}", ""]
    for title, key, fmt in (("The owner's words", "said", "- {0}: {1}"),
                            ("Notable commands (commits, pushes, releases, stories)", "commands", "- {0}: `{1}`"),
                            ("Messages sent", "sent", "- {0}: {1}"),
                            ("Last words said", "last", "- {0}: {1}")):
        if t[key]:
            out += [f"## {title}", ""] + [fmt.format(a, b.replace("\n", " ")) for a, b in t[key]] + [""]
    if t["files"]:
        out += ["## Files written", ""] + [f"- {p.replace(home, '~')}" for p in t["files"]] + [""]
    for when_, s in t["summaries"]:
        out += [f"## Compaction summary ({when_})", "", s, ""]
    if not any(t.values()):
        out += ["Nothing after the last save: the book is current.", ""]
    return "\n".join(out)


def write_tail(state: Path, name: str, out_dir: Path = BRIEFS) -> Path:
    sid, cwd = session_of(name)
    if not sid:
        raise SystemExit(f"no session called {name!r}")
    src = transcript(sid)
    if not src:
        raise SystemExit(f"{name}: no transcript for session {sid}")
    book = book_path(state, name, cwd or "")
    since = book.stat().st_mtime if book and book.exists() else 0.0
    text = draft(name, book, since, tail(src, since), src)
    out_dir.mkdir(parents=True, exist_ok=True)
    stem, n = f"{time.strftime('%Y%m%d')}-{name}-tail", 1
    while (p := out_dir / f"{stem}.v{n}.md").exists():   # a new version beside the old one, never over it
        n += 1
    p.write_text(text, encoding="utf-8")
    return p


# ── the hooks: before (Stop), at (PreCompact) and after (SessionStart compact) a compaction ─────

HOOK_COMMAND = "buddy-team book-hook"
REMINDER = ("A compaction just happened: a year of this member's life (the team rule). Before going on, write or "
            "update your book (role-*.md in this project's memory) from what you know now, while it is warm: "
            "decisions, open work, what you were doing. Write it again before you /exit.")
WINDOW = 400_000     # Claude Code's auto-compaction window for 1M models (its docs); CLAUDE_CODE_AUTO_COMPACT_WINDOW wins
BANDS = (40, 60, 80)  # % of the window: the warm write before "too old" (CTX_WARN), then twice more before ~92 %
HEAD_CAP = 9000      # the SessionStart text stays under Claude Code's 10,000-char field
SUMMARY_CAP = 6000   # the owner's words and notable commands handed to the compaction's summary
STANDING = re.compile(r"^\s*(?:[-*]\s+)?(?:\*\*)?(?:Open|Waiting|Blocked|Next|Traps?|Rules?|Lessons?)\b")
HISTORY = re.compile(r"\(history\)|\bold\b|\barchive", re.I)


def window() -> int:
    try:
        return int(os.environ.get("CLAUDE_CODE_AUTO_COMPACT_WINDOW") or WINDOW)
    except ValueError:
        return WINDOW


def bands_dir() -> Path:
    return Path(os.environ.get("XDG_CACHE_HOME") or "~/.cache").expanduser() / "brahman" / "book-bands"


def context_tokens(path: Path) -> int | None:
    """The context in use: the last main-thread assistant message's usage (input + cache read + cache
    creation), read from the transcript's end (a transcript runs to tens of MB; the end is enough)."""
    size, chunk = path.stat().st_size, 1 << 18
    with path.open("rb") as f:
        while True:
            f.seek(max(0, size - chunk))
            lines = f.read().splitlines()
            for line in reversed(lines[1:] if chunk < size else lines):  # the first may be cut
                if b'"usage"' not in line:
                    continue
                try:
                    d = json.loads(line)
                except ValueError:
                    continue
                if d.get("type") != "assistant" or d.get("isSidechain"):
                    continue
                u = (d.get("message") or {}).get("usage") or {}
                n = sum(int(u.get(k) or 0) for k in ("input_tokens", "cache_read_input_tokens",
                                                     "cache_creation_input_tokens"))
                if n:
                    return n
            if chunk >= size:
                return None
            chunk *= 4


def crossed_at(path: Path, tokens: float) -> float | None:
    """When the context last went over `tokens`: the first main-thread assistant message at or above it since
    the last one below it (read once per mark, so a book saved after that moment counts as current)."""
    at = None
    with path.open(encoding="utf-8", errors="replace") as f:
        for line in f:
            if '"usage"' not in line:
                continue
            try:
                d = json.loads(line)
            except ValueError:
                continue
            if d.get("type") != "assistant" or d.get("isSidechain"):
                continue
            u = (d.get("message") or {}).get("usage") or {}
            n = sum(int(u.get(k) or 0) for k in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"))
            if n and n < tokens:
                at = None
            elif n and at is None:
                at = _ts(d) or None
    return at


def _member(event: dict, state: Path) -> tuple[str, Path | None] | None:
    """(name, book) of the member whose session this is, else None (not a member: no hook does anything)."""
    sid = event.get("session_id", "")
    s = next(((n, x) for n, x in teams._sessions().items() if x.get("sessionId") == sid), None) if sid else None
    if not s or not MEMBER.search(s[0]):
        return None
    return s[0], book_path(state, s[0], event.get("cwd") or s[1].get("cwd", ""))


def _tilde(p) -> str:
    return str(p).replace(str(Path.home()), "~", 1)


def stop(event: dict, state: Path, now: float | None = None) -> str:
    """The Stop hook: once per band (40, 60, 80 % of the compaction window), keep the member working with
    "write your book now", unless the book was saved since the band was crossed. Never twice in a row
    (stop_hook_active). After a compaction the context is small again and the bands ask again."""
    now = time.time() if now is None else now
    sid, tp = event.get("session_id", ""), event.get("transcript_path", "")
    if not sid or not tp or not re.fullmatch(r"[\w-]+", sid):
        return ""
    tokens = context_tokens(Path(tp))
    if not tokens:
        return ""
    w = window()
    pct = 100 * tokens / w
    band = max((b for b in BANDS if pct >= b), default=0)
    f = bands_dir() / f"{sid}.json"
    try:
        st = json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        st = {}
    if not band and not st:
        return ""
    who = _member(event, state)  # a session that is no member keeps no state at all
    if who is None:
        return ""
    name, book = who
    asked = [b for b in st.get("asked", []) if b <= band]  # below a band asked: a compaction, a new year
    crossed = {k: v for k, v in st.get("crossed", {}).items() if int(k) <= band}
    if band and str(band) not in crossed:
        crossed[str(band)] = crossed_at(Path(tp), band * w / 100) or now
    ask = bool(band) and band not in asked and not event.get("stop_hook_active")
    if ask:
        if book and book.exists() and book.stat().st_mtime >= crossed[str(band)]:
            ask = False  # saved since the crossing: current
        asked.append(band)
    new = {"asked": sorted(asked), "crossed": crossed}
    if new != st:
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(new), encoding="utf-8")
    if not ask:
        return ""
    return json.dumps({"decision": "block", "reason": (
        f"Book time ({name}): your context is at {pct:.0f}% of the compaction window ({tokens // 1000}K of "
        f"{w // 1000}K tokens), past the {band}% mark. Write or update your book now "
        f"({_tilde(book) if book else 'role-*.md in this project memory'}) while it is warm: decisions, open work, "
        "traps, what you do next. Then go on. (A script asks this once per mark: 40, 60, 80 %.)")})


def precompact(event: dict, state: Path, out_dir: Path | None = None) -> str:
    """The PreCompact hook, while the whole transcript is still there: the book-tail draft (a new version,
    never over an old one), and on stdout what the compaction's summary must keep."""
    who = _member(event, state)
    tp = Path(event.get("transcript_path") or "")
    if who is None or not tp.is_file():
        return ""
    name, book = who
    since = book.stat().st_mtime if book and book.exists() else 0.0
    t = tail(tp, since)
    out_dir = out_dir or BRIEFS
    out_dir.mkdir(parents=True, exist_ok=True)
    stem, n = f"{time.strftime('%Y%m%d')}-{name}-precompact", 1
    while (p := out_dir / f"{stem}.v{n}.md").exists():
        n += 1
    p.write_text(draft(name, book, since, t, tp), encoding="utf-8")
    lines = [f"Keep in the summary: this member's name ({name}), its book's path "
             f"({_tilde(book) if book else 'none yet'}), the open work, and the owner's last words below. A script's "
             f"draft of what the book is missing is at {_tilde(p)}: after the compaction, fold it into the book.", ""]
    budget = SUMMARY_CAP
    for title, key, fmt in (("The owner's words", "said", "- {0}: {1}"),
                            ("Notable commands", "commands", "- {0}: `{1}`")):
        got = []
        for a, b in reversed(t[key]):  # the newest first, as many as fit
            line = fmt.format(a, b.replace("\n", " "))
            if len(line) + 1 > budget:
                break
            budget -= len(line) + 1
            got.append(line)
        if got:
            lines += [f"## {title}", *reversed(got), ""]
    return "\n".join(lines).strip()


def _section(text: str, title: str) -> list[str]:
    """The lines of a draft's `## <title>…` section."""
    out, on = [], False
    for line in text.splitlines():
        if line.startswith("## "):
            on = line[3:].startswith(title)
        elif on and line.strip():
            out.append(line)
    return out


def _fit(lines: list[str], budget: int, newest_last: bool = False) -> list[str]:
    """As many lines as fit in budget chars (from the end when newest_last)."""
    seq, out = (reversed(lines) if newest_last else lines), []
    for line in seq:
        if len(line) + 1 > budget:
            break
        budget -= len(line) + 1
        out.append(line)
    return list(reversed(out)) if newest_last else out


def head(book: Path, draft_path: Path | None = None, cap: int = HEAD_CAP) -> str:
    """The book's head, by a heuristic (no model): its title; the top chapters in order until their share is
    used, stopping at a history chapter; the standing lines (Open, Waiting, Blocked, Next, Trap, Rule, Lesson)
    from the rest; the PreCompact draft's owner's words and notable commands; and where the rest is."""
    text = book.read_text(encoding="utf-8", errors="replace")
    if text.startswith("---"):
        end = text.find("\n---", 3)
        text = text[end + 4:] if end > 0 else text
    lines = text.strip("\n").splitlines()
    title = next((x for x in lines if x.startswith("# ")), "")
    body = lines[lines.index(title) + 1:] if title else lines
    while body and not body[0].strip():
        body = body[1:]
    chapters, cur = [], []
    for line in body:
        if line.startswith("## ") and cur:
            chapters.append(cur)
            cur = []
        cur.append(line)
    if cur:
        chapters.append(cur)
    closing = (f"This is the head of your book ({_tilde(book)}), picked by a script. Read the rest if you need it"
               + ("; fold the draft into the book." if draft_path else "."))
    extra = []
    if draft_path and draft_path.exists():
        d = draft_path.read_text(encoding="utf-8", errors="replace")
        said, cmds = _fit(_section(d, "The owner's words"), 1200, True), _fit(_section(d, "Notable commands"), 800, True)
        extra = [f"## The draft written at the compaction ({_tilde(draft_path)})", ""]
        extra += (["The owner's words:", *said] if said else []) + (["Notable commands:", *cmds] if cmds else [])
    top, rest, stopped = [], [], False
    budget = cap - len(title) - len(closing) - sum(len(x) + 1 for x in extra) - 1600  # 1,600 for standing lines
    for ch in chapters:
        size = sum(len(x) + 1 for x in ch)
        if stopped or (ch[0].startswith("## ") and HISTORY.search(ch[0]) and top):
            stopped = True
            rest.extend(ch)
        elif size <= budget:
            top.extend(ch)
            budget -= size
        elif not top or budget > 600:  # a part of it, then the cut is said
            part = _fit(ch, budget - 60)
            top.extend(part + ["… (cut here: the rest of this chapter is in the book)"])
            rest.extend(ch[len(part):])
            budget = 0
            stopped = True
        else:
            stopped = True
            rest.extend(ch)
    seen, standing = set(), []
    for line in rest:
        k = line.strip()
        if STANDING.match(line) and k not in seen:
            seen.add(k)
            standing.append(line if len(line) <= 400 else line[:397] + "…")
    standing = _fit(standing, 1600 + max(budget, 0))

    def joined() -> str:
        out = [title, ""] + top
        if standing:
            out += ["", "## Standing lines from the rest of the book (a script's pick)", ""] + standing
        return "\n".join(out + ([""] + extra if extra else []) + ["", closing])
    while len(joined()) >= cap and (standing or len(top) > 1):  # headings and blank lines: trim, the closing stays
        (standing or top).pop()
    text = joined()
    return text if len(text) < cap else text[:cap - len(closing) - 3] + "…\n\n" + closing


def _draft_of(name: str, sid: str) -> Path | None:
    """This session's newest PreCompact draft, if any."""
    hits = sorted(BRIEFS.glob(f"*-{name}-precompact.v*.md"), key=lambda p: p.stat().st_mtime) if BRIEFS.is_dir() else []
    for p in reversed(hits[-5:]):
        if f"{sid}.jsonl" in p.read_text(encoding="utf-8", errors="replace"):
            return p
    return None


def hook(event: dict, state: Path | None = None) -> str:
    """The SessionStart hook (source compact): the reminder, then the book's head, for a member's session."""
    if event.get("source") != "compact":
        return ""
    who = _member(event, state or Path())
    if who is None:
        return ""
    name, book = who
    ctx = REMINDER
    if book and book.exists():
        ctx += "\n\n" + head(book, _draft_of(name, event.get("session_id", "")), HEAD_CAP - len(REMINDER) - 2)
    return json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": ctx}})


HOOKS = {  # event: (matcher or None, the command, timeout in s)
    "SessionStart": ("compact", HOOK_COMMAND, 10),
    "Stop": (None, f"{HOOK_COMMAND} stop", 10),
    "PreCompact": (None, f"{HOOK_COMMAND} precompact", 60),
}


def install(settings_path: Path, remove: bool = False) -> str:
    """Add (or remove) the three book hooks in Claude Code's settings, together; a dated copy first, every time.
    Only our own entries are touched: another hook in the same group stays."""
    import shutil
    d = json.loads(settings_path.read_text(encoding="utf-8")) if settings_path.exists() else {}
    hooks = d.setdefault("hooks", {})
    ours = {c for _, c, _ in HOOKS.values()}
    had = False
    for event, (matcher, command, timeout) in HOOKS.items():
        groups = []
        for g in hooks.get(event, []):
            kept = [x for x in g.get("hooks", []) if x.get("command") not in ours]
            had |= len(kept) != len(g.get("hooks", []))
            if kept:
                groups.append({**g, "hooks": kept})
        if not remove:
            groups.append({**({"matcher": matcher} if matcher else {}),
                           "hooks": [{"type": "command", "command": command, "timeout": timeout}]})
        if groups:
            hooks[event] = groups
        else:
            hooks.pop(event, None)
    if remove and not had:
        return f"no book hooks in {settings_path}"
    if not hooks:
        d.pop("hooks")
    if settings_path.exists():
        stamp, k = time.strftime("%Y%m%d-%H%M%S"), 0
        while (copy := settings_path.with_name(f"{settings_path.name}.before-book-hook-{stamp}"
                                               + (f".{k}" if k else ""))).exists():
            k += 1
        shutil.copy2(settings_path, copy)
    settings_path.parent.mkdir(parents=True, exist_ok=True)
    settings_path.write_text(json.dumps(d, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return (f"{'removed the' if remove else 'updated the' if had else 'added the'} book hooks "
            f"({', '.join(HOOKS)}) in {settings_path}")
