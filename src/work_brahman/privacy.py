"""A private/public tag on every short and long story, and the page's public view (the owner,
2026-11-14: "don't disturb brahman much: give every short and long story a tag, private or not,
and a UI switch to show them or not; the marking a script that takes the content and returns a
mark, rule-based; the buddy ships a sample and loads the user's own from ~/bin").

- **The tag** is set when a story is saved and its text changed (title, steps, notes, asks):
  `private` (bool), `private_by` (which marker said so, or "hand"), `private_sig` (the text's
  hash, so an unchanged story is not judged again).
- **The marker** is `brahman-privacy-mark`: the owner's own on PATH (or in ~/bin, ~/.local/bin,
  which a systemd unit's PATH may lack) wins; else the shipped sample (privacy_mark.py, rules
  only). JSON in, one word out. Missing, failing, slow (over TIMEOUT) or unclear: **private**.
  A script, $0 (TEAM.md: automatic work is script only).
- **By hand** (`buddy-short private <n> on|off|auto`, `buddy-long private …`): a hand mark wins
  until `auto` gives the story back to the marker.
- **The public view** is a cookie per browser (web.py): private stories, their chat cards and
  threads, and the Setup tab are left out of what the page is sent.
"""

from __future__ import annotations

import hashlib
import re
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

_run = subprocess.run  # bound once: a test that fakes subprocess.run for its own command keeps this one real
NAME = "brahman-privacy-mark"
SAMPLE = Path(__file__).with_name("privacy_mark.py")
TIMEOUT = 2.0
HAND = "hand"


def text_of(kind: str, story: dict) -> str:
    """What a person reads of the story; not its machine fields (who ran it where, chat ids)."""
    parts = [story.get("title", "")]
    if kind == "short":
        parts += [story.get("next_step") or ""]
        for m in story.get("marks", []):
            parts += [m.get("name", ""), m.get("note", ""), m.get("tag", "")]
            parts += [s.get("name", "") + " " + s.get("note", "") for s in m.get("steps", []) if isinstance(s, dict)]
            for key in ("in", "out"):  # --in/--out values: the page's detail shows them (review, 2026-11-14)
                parts += [f"{k}={v}" for k, v in (m.get(key) or {}).items()]
            for r in (m.get("loop") or {}).get("rounds", []):  # a loop's rounds: often rig or host names
                parts += [str(r.get("name", "")), str(r.get("note", ""))]
            for o in (m.get("fork") or {}).get("options", []):
                parts += [str(o.get("name", ""))] + [str(x.get("name", "")) for x in o.get("steps", []) if isinstance(x, dict)]
        for e in story.get("events", []):
            parts += [e.get("text", "")] + [f"{k}={v}" for key in ("in", "out") for k, v in (e.get(key) or {}).items()]
        for q in story.get("questions", []):
            if isinstance(q, dict):
                parts += [q.get("text", "")] + [str(o) for o in q.get("options", [])]
                parts += [str((q.get("answer") or {}).get("text", ""))]
        parts += [str(r.get("text", "")) for r in story.get("replies", [])]
    else:
        parts += [story.get("prompt", ""), story.get("cwd", "")]
        parts += [m.get("text", "") for m in story.get("inbox", [])]
        parts += [e.get("text", "") for e in story.get("events", [])]
    return "\n".join(str(p) for p in parts if p)


def sig(kind: str, story: dict) -> str:
    return hashlib.sha1(text_of(kind, story).encode()).hexdigest()[:16]


def words() -> list[str]:
    from . import notify
    return [str(w) for w in ((notify.config().get("privacy") or {}).get("words") or [])]


def marker() -> tuple[list[str] | None, str]:
    """(the command, its name for private_by): the owner's own first, else the sample. In a one-file
    executable (PyInstaller: sys.frozen) sys.executable is the buddy itself, not a Python, so
    `buddy -I … privacy_mark.py` exits 2 and every story came out private: there the sample runs in this
    process (command None)."""
    home = Path.home()
    path = os.pathsep.join([os.environ.get("PATH", ""), str(home / "bin"), str(home / ".local" / "bin")])
    own = shutil.which(NAME, path=path)
    if own:
        return [own], own.replace(str(home), "~", 1)
    if getattr(sys, "frozen", False):
        return None, "sample"
    return [sys.executable, "-I", "-X", "utf8", str(SAMPLE)], "sample"


def sample():
    """The shipped sample marker as a module: imported by name, so a one-file build bundles it (its
    --collect-data leaves .py files out, so SAMPLE is no file there)."""
    from . import privacy_mark
    return privacy_mark


def judge(kind: str, story: dict, extra: list[str] | None = None) -> tuple[bool, str]:
    """(private, who said so). Fail closed: anything but a clear "public" is private."""
    cmd, who = marker()
    text, said_words = text_of(kind, story), extra if extra is not None else words()
    if cmd is None:  # the sample in this process: the same rules, the same fail-closed answer
        try:
            return bool(sample().why(text, list(said_words))), who
        except Exception as e:  # noqa: BLE001: any failure of the rules means private
            return True, f"{who} (failed: {type(e).__name__}, so private)"
    payload = {"kind": kind, "text": text, "words": said_words, "story": story}
    try:
        p = _run(cmd, input=json.dumps(payload, ensure_ascii=False), capture_output=True,
                 text=True, timeout=TIMEOUT, encoding="utf-8", errors="replace",
                 env={**os.environ, "PYTHONUTF8": "1"})  # the marker is often a Python script
    except (OSError, subprocess.TimeoutExpired) as e:
        return True, f"{who} (failed: {type(e).__name__}, so private)"
    said = (p.stdout.split() or [""])[0].lower()
    if p.returncode != 0 or said not in ("private", "public"):
        return True, f"{who} (failed: exit {p.returncode}, said {said or 'nothing'!r}, so private)"
    return said == "private", who


def tag(kind: str, story: dict) -> None:
    """Before a save: judge again when the text changed, unless marked by hand. A super-private
    story is never judged again: it stays private, whatever the marker or a config default says."""
    if story.get(FIELD):
        story["private"] = True
        return
    if story.get("private_by") == HAND:
        return
    s = sig(kind, story)
    if story.get("private_sig") == s and "private" in story:
        return
    story["private"], story["private_by"] = judge(kind, story)
    story["private_sig"] = s


def by_hand(story: dict, value: str) -> None:
    """on, off or auto. A super-private story is never lowered (ValueError): `done` ends it."""
    if story.get(FIELD):
        raise ValueError(f"#{story.get('id')} is super-private: nothing lowers it (done ends it)")
    if value == "auto":
        story.pop("private_sig", None)
        story["private_by"] = ""
    else:
        story["private"], story["private_by"] = value == "on", HAND


def is_private(story: dict | None) -> bool:
    """A story never judged (from before the tag) counts as private: fail closed."""
    return story is None or story.get("private", True) is not False


def private_ref(state: Path, ref: str) -> bool | None:
    """A story's or a team's ref ("short-story:12", "long-story:3", "team:kit") is private (one that
    isn't found too: fail closed); None: not one of those (a duty's run, a chat). The page, the event
    stream and web push all judge by it."""
    from . import long_stories, short_stories, teams
    kind, _, n = ref.partition(":")
    if kind == "team":
        return is_private(teams.load(state, n))
    if kind not in ("short-story", "long-story"):
        return None
    mod = short_stories if kind == "short-story" else long_stories
    return is_private(mod.load(state, int(n)) if n.isdigit() else None)


# ---- the page's public view: a cookie per browser, at most VIEW_HOURS --------------------------

VIEW_COOKIE = "buddy_view"
VIEW_HOURS = 3


def view_since(cookie_header: str, now: float | None = None) -> float:
    """When this browser's public view began (its cookie), or 0: the private view, his default."""
    import time
    now = now or time.time()
    for part in (cookie_header or "").split(";"):
        k, _, v = part.strip().partition("=")
        if k == VIEW_COOKIE and v.startswith("public-") and v[7:].isdigit():
            since = float(v[7:])
            return since if 0 <= now - since <= VIEW_HOURS * 3600 else 0.0
    return 0.0


def view_cookie(public: bool, now: float | None = None) -> str:
    """Lax, not Strict: a Strict cookie is left off a navigation that starts elsewhere (a new tab, a
    notification's link) but rides every fetch, so the page came up unmarked over filtered data
    (2026-11-14). A cookie knows no port: every page on 127.0.0.1 shares it."""
    import time
    if not public:
        return f"{VIEW_COOKIE}=; SameSite=Lax; Path=/; Max-Age=0"
    return f"{VIEW_COOKIE}=public-{int(now or time.time())}; SameSite=Lax; Path=/; Max-Age={VIEW_HOURS * 3600}"


# ---- by hand, from the command line and the page: stories and teams ------------------------------
# A team has no marker: there are few, and its card is names and windows. Private until marked.

def _edit(state: Path, kind: str, ident: str, fn) -> dict | None:
    """Load a story ("short", "long": its number) or a team ("team": its name) under its lock, let
    fn change it (fn returns False: nothing changed, no save), save it; returns it, or None."""
    from . import long_stories, short_stories, teams
    if kind == "team":
        with teams._locked(state):
            tm = teams.load(state, ident)
            if tm is not None and fn(tm) is not False:
                teams._save(state, tm)
        return tm
    mod = short_stories if kind == "short" else long_stories
    if not str(ident).isdigit():
        return None
    with mod._locked(state, str(ident)):
        story = mod.load(state, int(ident))
        if story is not None and fn(story) is not False:
            mod._save(state, story)  # a story's save judges its privacy again (auto)
    return story


def mark(state: Path, kind: str, ident: str, value: str | None) -> dict | None:
    """Set (on, off, auto; super for a short story: raise_super) or just read the private mark; auto
    is for stories. ValueError: a refusal (super-private is never lowered; super is for short stories)."""
    if value == SUPER:
        if kind != "short":
            raise ValueError("only a short story can be super-private")
        return raise_super(state, int(ident)) if str(ident).isdigit() else None

    def change(rec):
        if not value or (kind == "team" and value == "auto"):
            return False
        if kind == "team":
            rec["private"], rec["private_by"] = value == "on", HAND
        else:
            by_hand(rec, value)
    return _edit(state, kind, ident, change)


def demo(state: Path, kind: str, ident: str, value: str | None) -> dict | None:
    """The ⭐ demo tag (the owner, 2026-11-14: "a demo or presentation tag ... I can switch it on as a
    filter, for quick demos and focused demos"): by hand only, off until set; on, off, or None to read.
    It never makes anything public: the public view still leaves out a private demo."""
    def change(rec):
        if value not in ("on", "off"):
            return False
        rec["demo"] = value == "on"
    return _edit(state, kind, ident, change)


KINDS = {"short-story": "short", "long-story": "long", "team": "team"}  # a run's id prefix → mark()'s kind


def describe(kind: str, rec: dict) -> str:
    name = rec.get("team") if kind == "team" else f"#{rec['id']}"
    star = ", ⭐ demo" if rec.get("demo") else ""
    if rec.get(FIELD):
        return f"{name}: super-private (never lowered){star}"
    return f"{name}: {'private' if is_private(rec) else 'public'} ({rec.get('private_by') or 'not marked yet'}){star}"


# ---- what the public view sends: machine fields out, then one last check (review, 2026-11-14) ------

MACHINE = {"win", "window", "chats", "copies", "pid", "sty", "session_id", "transcript",
           "links"}  # a step's links: a private repo's URL, and visibility is never known here (fails closed)
MD_LINK = re.compile(r"\[([^\]]+)\]\((?:https?://[^)\s]+)\)")
URL = re.compile(r"https?://[^\s)\]>\"']+")
REPO_REF = re.compile(r"\b[\w.-]+/[\w.-]+(?:/[\w.-]+)*([#@])(?=[\w.+-])")  # owner/name#123 → #123, group/proj@sha → @sha (links.py takes both)
REPO_KV = re.compile(r"\brepo=\S+")


def who(by: str) -> str:
    """A step's `by` without the machine: "buddy@host/my-repo:claude-ab12/sub:x" → "my-repo/sub:x"."""
    rest = str(by).split("@", 1)[-1]
    rest = rest.split("/", 1)[1] if "/" in rest else rest
    return re.sub(r":(?:claude|codex)-[0-9a-f]+", "", rest)


def scrub(o):
    """A copy without the fields that name this machine, its windows or its chats; `by` keeps the session only."""
    if isinstance(o, dict):
        return {k: (who(v) if k == "by" and isinstance(v, str) else "…" if k == "repo" and isinstance(v, str) else scrub(v))
                for k, v in o.items() if k not in MACHINE}
    if isinstance(o, list):
        return [scrub(x) for x in o]
    if isinstance(o, str):
        # no link, and no URL or repo name in a value's text either: a repo's visibility is never known here
        # (review, 2026-11-17: `--out log=https://…/secret-repo/…` reached the public view)
        o = MD_LINK.sub(r"\1", o)
        return REPO_KV.sub("repo=…", REPO_REF.sub(r"\1", URL.sub("<link>", o)))
    return o


def leaks(o) -> str:
    """The sample marker's verdict on everything a public answer would carry ("" when clean): a run that
    still holds a home path, this machine's name, an IP, an e-mail or a chat id is not sent at all."""
    return sample().why(json.dumps(o, ensure_ascii=False), words())


# ---- super-private, and the server's view mode (the owner, 2026-12-06) ----------------------------
# A third level for a short story: **super-private**, chosen at its start (`buddy short start …
# --super-private`) or raised to (`buddy short private <n> super`), and never lowered: no `auto`, no
# marker, no click, no cookie and no config default takes it back down; `done` ends the story.
#
# **The view mode** is one setting for the whole server, fixed when `buddy serve` starts: `--view
# public|private|super-private`, else the env BUDDY_VIEW (the flag wins), else public (fail closed); a bad
# value refuses to start. 1. public: no private and no super-private story anywhere; 2. private:
# private ones too; 3. super-private: everything. **Every surface follows it** (the owner's answer A(b), the
# PO's spec v3): the page and its /api, the chat cards (Telegram, Lark, Feishu, the web chat), the
# Lark table, the team card, the event stream, web push and APNs, `/short` in a chat, the stale
# stories' post, a `buddy notify` naming a story, and `buddy short list` when it is not a terminal.
# A browser may narrow the page (the public-view cookie), never widen it.
#
# **Every process uses the server's mode:** a card is drawn by whichever process changes the story
# (`buddy-short` in a terminal as well as `buddy serve`), so the server writes its mode to
# state/view.json (0600) when it starts and touches it every BEAT seconds; any other process reads it
# and takes "public" when the file is missing, unreadable or older than FRESH seconds (no server
# runs). A story above the mode keeps its cards edited to one closed line (closed()), and nothing new
# is drawn for it. The owning session's own commands (mark, note, check, done, show) still print the
# story in full in its terminal: they never leave this machine.

VIEWS = ("public", "private", "super-private")
_RANK = {v: i for i, v in enumerate(VIEWS)}
VIEW_ENV = "BUDDY_VIEW"
VIEW_FILE = "view.json"
BEAT = 15.0  # seconds between the server's touches of state/view.json
FRESH = 60.0  # seconds a view.json without a touch still counts (a restart fits in it)
SUPER = "super-private"  # the level and the view mode's word (the owner, 2026-12-06: "easy to understand")
FIELD = "super"  # the story's own flag: True, never taken back
_serving: str | None = None  # this process's mode, once it is `buddy serve`


def view_of(flag: str | None, env: dict | None = None) -> str:
    """The mode `buddy serve` starts in: the flag, else BUDDY_VIEW, else "public". A bad value
    raises ValueError with the reason: the server refuses to start rather than guess."""
    env = os.environ if env is None else env
    for given, where in ((flag, "--view"), (env.get(VIEW_ENV), VIEW_ENV)):
        if given is None or (where == VIEW_ENV and given == ""):
            continue
        v = str(given).strip().lower()
        if v not in VIEWS:
            raise ValueError(f"{where}={given!r}: the view mode is one of {', '.join(VIEWS)} "
                             "(public only, include private, include super-private)")
        return v
    return "public"


def serve_view(state: Path, mode: str, beat: bool = True) -> None:
    """`buddy serve`: fix this process's mode (once: a second, different one raises) and tell the
    other processes on this machine (state/view.json, 0600, touched every BEAT seconds)."""
    global _serving
    if mode not in VIEWS:
        raise ValueError(f"view mode {mode!r}: one of {', '.join(VIEWS)}")
    if _serving is not None and _serving != mode:
        raise RuntimeError(f"the view mode is fixed at the start ({_serving}); restart the server to change it")
    _serving = mode
    p = Path(state) / VIEW_FILE
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump({"view": mode, "pid": os.getpid()}, f)
    os.chmod(tmp, 0o600)
    tmp.replace(p)
    if beat:
        import threading
        import time

        def touch():
            while True:
                time.sleep(BEAT)
                try:
                    os.utime(p)
                except OSError:
                    pass
        threading.Thread(target=touch, name="view-beat", daemon=True).start()


def served(state: Path | None, now: float | None = None) -> str | None:
    """The server's view mode as this process knows it: its own when it is the server, else the
    running server's (state/view.json, fresh); None when no server runs (or the file is bad)."""
    if _serving is not None:
        return _serving
    if state is None:
        return None
    import time
    p = Path(state) / VIEW_FILE
    try:
        if (now or time.time()) - p.stat().st_mtime > FRESH:
            return None
        v = json.loads(p.read_text(encoding="utf-8")).get("view")
    except (OSError, ValueError, AttributeError):
        return None
    return v if v in VIEWS else None


def ceiling(state: Path | None, now: float | None = None) -> str:
    """The view mode every surface follows here: the server's (served()), else "public" (fail closed)."""
    return served(state, now) or "public"


def level(story: dict | None) -> str:
    """public, private or super. Not found: super (shown nowhere but mode 3; fail closed)."""
    if story is None or story.get(FIELD):
        return SUPER
    return "private" if is_private(story) else "public"


def allows(view: str, lvl: str) -> bool:
    """May a surface in this view mode show something of this level? An unknown mode is public."""
    return _RANK.get(lvl, _RANK[SUPER]) <= _RANK.get(view, 0)


def shown(story: dict | None, view: str) -> bool:
    """The one filter every surface uses (the guard test holds them to it)."""
    return story is not None and allows(view, level(story))


def ref_level(state: Path, ref: str) -> str | None:
    """A run id's level ("short-story:12", "long-story:3", "team:kit"); None: not one of those (a
    duty's run, a chat). On private_ref (one not found is private: fail closed), plus a short
    story's super level; long stories and teams have none (yet)."""
    from . import short_stories
    p = private_ref(state, ref)
    if p is None:
        return None
    kind, _, n = ref.partition(":")
    if kind == "short-story" and n.isdigit() and (short_stories.load(state, int(n)) or {}).get(FIELD):
        return SUPER
    return "private" if p else "public"


def hidden_ref(state: Path, ref: str, view: str | None = None) -> bool:
    """Is this run id above the mode (so no surface may name it)? False for what isn't a story or team."""
    view = ceiling(state) if view is None else view
    if view == SUPER or not ref:  # the widest mode hides nothing: no file read on every poll
        return False
    lvl = ref_level(state, ref)
    return lvl is not None and not allows(view, lvl)


def raise_super(state: Path, number: int) -> dict | None:
    """`buddy short private <n> super`: up to super-private, never back. A child of a step can't
    go alone (its title is on its parent's card: raise the parent), and a story shared with peers
    can't at all (its plan is on their machines). Its children go up with it. Returns the story
    (None: not found); raises ValueError for a refusal. The cards it already has are closed by the
    next draw: it is marked undrawn, so `buddy serve` draws (closes) them even when this terminal
    has no chat."""
    from . import short_stories as shorts
    s = shorts.load(state, number)
    if s is None:
        return None
    up = s.get("parent")
    if up and not (shorts.load(state, up["story"]) or {}).get(FIELD):
        raise ValueError(f"#{number} is a part of #{up['story']}, whose card shows its title: "
                         f"raise #{up['story']} instead (its parts go with it)")
    if str(s.get("who", "")).endswith("/peer story"):
        raise ValueError(f"#{number} is shared with peers (its plan is on their machines): it can't be super-private")

    def lift(rec):
        rec[FIELD] = True
        rec["private"], rec["private_by"] = True, HAND
        if rec.get("chats") or rec.get("copies"):
            rec["undrawn"] = True
    got = _edit(state, "short", str(number), lift)
    for c in shorts.children(got or {}):
        if (shorts.load(state, c) or {}).get(FIELD) is not True:
            _edit(state, "short", str(c), lift)
    return got
