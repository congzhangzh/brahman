"""Members' books: which are due a save, a crash's tail, and the reminder after a compaction.

The owner, 2026-12-03: "for book, the session may forgot to write, so chief help to notify them auto save, and it
should write when exit, and if crash or some others, a script help to pick the head to last save part, to write
some, and to make the new member to adjust it". Script only (the team rule: automatic work is script only): no
model runs here.

    buddy team books [--due]          every live member: its book's age against its work, ctx, years
    buddy team book-tail <name>       what the transcript holds after the book's last save, as a short draft
                                      for the successor (it reads this, never the raw transcript)
    buddy team book-hook              Claude Code's SessionStart hook (matcher "compact"): a year passed,
                                      write the book now
    buddy team book-hook install|uninstall
"""
from __future__ import annotations

import json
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


# ── the reminder after a compaction (Claude Code's SessionStart, source "compact") ───────────

HOOK_COMMAND = "buddy-team book-hook"
REMINDER = ("A compaction just happened: a year of this member's life (the team rule). Before going on, write or "
            "update your book (role-*.md in this project's memory) from what you know now, while it is warm: "
            "decisions, open work, what you were doing. Write it again before you /exit.")


def hook(event: dict) -> str:
    """The SessionStart hook's output: the reminder for a member's session after a compaction, else nothing."""
    if event.get("source") != "compact":
        return ""
    sid = event.get("session_id", "")
    name = next((n for n, s in teams._sessions().items() if s.get("sessionId") == sid), "")
    if not MEMBER.search(name):
        return ""
    return json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": REMINDER}})


def install(settings_path: Path, remove: bool = False) -> str:
    """Add or remove the hook in Claude Code's settings (the owner's file: a dated copy first)."""
    import shutil
    d = json.loads(settings_path.read_text(encoding="utf-8")) if settings_path.exists() else {}
    hooks = d.setdefault("hooks", {})
    before = hooks.get("SessionStart", [])
    kept = [h for h in before if not any(x.get("command") == HOOK_COMMAND for x in h.get("hooks", []))]
    had = len(kept) != len(before)
    if remove and not had:
        return f"no book hook in {settings_path}"
    if not remove:
        kept.append({"matcher": "compact", "hooks": [{"type": "command", "command": HOOK_COMMAND, "timeout": 10}]})
    if kept:
        hooks["SessionStart"] = kept
    else:
        hooks.pop("SessionStart", None)
    if settings_path.exists():
        stamp, k = time.strftime("%Y%m%d-%H%M%S"), 0
        while (copy := settings_path.with_name(f"{settings_path.name}.before-book-hook-{stamp}"
                                               + (f".{k}" if k else ""))).exists():
            k += 1
        shutil.copy2(settings_path, copy)
    settings_path.write_text(json.dumps(d, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return f"{'removed the' if remove else 'updated the' if had else 'added the'} book hook in {settings_path}"
