"""The quick start's fix step on the server (specs/quick-start.v1.md, the owner's choice A, 2026-11-24):
`buddy setup --remote <verb> [<space>]`, one fixed script, never a shell.

    buddy setup --remote check [SPACE]      each space: its units, port, state and the one fix line
    buddy setup --remote install [SPACE]    what is missing, from this checkout's own installers
    buddy setup --remote start [SPACE]      `systemctl --user enable --now` for each unit not running
    buddy setup --remote restart SPACE      `systemctl --user restart` (one space, named: never all)
    buddy setup --remote line               the key line it is meant for, to copy (never added here)

The spaces built in are the shell's (shell/web/spaces.js SPACE_INFO; test_remote_setup keeps them
equal): work (the workbench), desktop (Remote Desktop), terminal (the Terminal and its login front),
browser (the Browser's proxy). Any other space (another program's own web page that the shell shows)
is the owner's own, never built in: a `[spaces.<name>]` table in buddy.toml gives its title, units,
port and, optionally, its installer (see `spaces`). SPACE defaults to all of them, except for restart.

Under a forced command (`restrict,command="<abs>/buddy setup --remote" <key>`) sshd puts what the
client asked for in $SSH_ORIGINAL_COMMAND: it is split on white space and must be exactly a verb and
at most one space (an optional leading `buddy setup --remote` is allowed); anything else is refused
before any command runs, so `;`, `$()`, backticks, quotes, redirections and options never reach one.
Every command here is a fixed argument list (no shell). It changes only the owner's own user (the
unit files, `systemctl --user`, the config folder): no sudo, and the model is never called. Each verb
is idempotent and prints one JSON object (UTF-8): {"verb", "space", "ok", "rows": [...]}; exit 0
when every row is ok, 1 when one is not, 2 when refused. No key, path or host is printed or logged.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import socket
import subprocess
import sys
from pathlib import Path

from . import selfstart

# The spaces built in, the shell's SPACE_INFO: units and default ports (test_remote_setup compares them)
SPACES = {
    "work": {"title": "the workbench", "units": ["buddy.service"], "port": 8787},
    "desktop": {"title": "Remote Desktop", "units": ["rdp-wasm.service"], "port": 3397},
    "terminal": {"title": "the Terminal", "units": ["brahman-terminal.service"], "port": 7681},
    "browser": {"title": "the Browser's proxy", "units": ["brahman-socks.service"], "port": 1080},
}
VERBS = ("check", "install", "start", "restart", "line")
NAME = re.compile(r"[a-z][a-z0-9-]{0,23}\Z")  # an owner's space: a short lowercase word
UNIT = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.@-]{0,79}\.service\Z")  # never a leading -: an option
PREFIX = ("buddy", "setup", "--remote")
ROOT = Path(__file__).resolve().parents[2]  # src/work_brahman/remote_setup.py → the buddy's own checkout
SHELL = "brahman-shell"  # the shell's checkout, when it sits beside the buddy's


def shell_checkout(cfg: dict | None, root: Path = ROOT) -> tuple[Path | None, str]:
    """Where the shell's installers (the Terminal, the Browser's proxy) are, and why the owner's setting
    was left out ("" when it wasn't):

        [shell]
        checkout = "~/projects/brahman-shell"   # the shell's checkout, wherever it is

    else a `brahman-shell` folder beside the buddy's checkout, else none: those spaces are then "not here"."""
    sh = (cfg or {}).get("shell")
    v = sh.get("checkout") if isinstance(sh, dict) else None
    why = ""
    if v is not None:
        if not isinstance(v, str) or not v.strip():
            why = "checkout is not a path"
        elif (p := Path(v).expanduser()).is_dir():
            return p, ""
        else:
            why = f"{v} is not a folder"
    beside = root.parent / SHELL
    return (beside if beside.is_dir() else None), why


def spaces(cfg: dict | None) -> tuple[dict, list[tuple[str, str]]]:
    """The spaces built in, then the owner's own from buddy.toml, and the owner's entries left out (name, why):

        [spaces.<name>]                       # a short lowercase word, not a built-in space's
        title = "my notes"                    # what the check calls it
        units = ["notes-web.service"]         # its systemd user units
        port = 8800                           # where it listens on 127.0.0.1
        install = ["bash", "/abs/path/install-units.sh"]   # optional: its own installer, an argument list

    An entry that isn't exactly that is left out (and named by the doctor), so a typo never runs anything."""
    out = {name: dict(s) for name, s in SPACES.items()}
    bad = []
    own = (cfg or {}).get("spaces")
    if own is None:
        return out, bad
    if not isinstance(own, dict):
        return out, [("spaces", "not a table of [spaces.<name>]")]
    for name, s in own.items():
        why = _wrong(name, s)
        if why:
            bad.append((str(name), why))
        else:
            out[name] = {"title": s["title"], "units": list(s["units"]), "port": s["port"]} | (
                {"install": list(s["install"])} if "install" in s else {})
    return out, bad


def _wrong(name, s) -> str:
    """Why an owner's [spaces.<name>] entry can't be used ("" when it can)."""
    keys = {"title", "units", "port", "install"}
    if name in SPACES:
        return "a built-in space's name"
    if not NAME.match(str(name)):
        return "the name is not a short lowercase word"
    if not isinstance(s, dict):
        return "not a table"
    if set(s) - keys:
        return "unknown keys: " + ", ".join(sorted(set(s) - keys))
    if not isinstance(s.get("title"), str) or not s["title"].strip() or "\n" in s["title"]:
        return "title: one line of text"
    units = s.get("units")
    if not isinstance(units, list) or not units or not all(isinstance(u, str) and UNIT.match(u) for u in units):
        return "units: a list of unit names ending in .service"
    if type(s.get("port")) is not int or not 0 < s["port"] < 65536:
        return "port: a number 1-65535"
    cmd = s.get("install", ["-"])
    if not isinstance(cmd, list) or not cmd or not all(isinstance(w, str) and w for w in cmd):
        return "install: a list of words (an argument list, no shell)"
    return ""


class Refused(ValueError):
    """A request that is not one verb and at most one space: nothing runs."""


def parse(words: list[str], known=SPACES) -> tuple[str, str]:
    """(verb, space or "") from the words asked for, a space one of `known`; Refused for anything else."""
    if tuple(words[:3]) == PREFIX:
        words = words[3:]
    if not words:
        raise Refused(f"no verb: one of {', '.join(VERBS)}")
    if len(words) > 2:
        raise Refused("too many words: a verb and at most one space")
    verb, space = words[0], (words[1] if len(words) == 2 else "")
    if verb not in VERBS:
        raise Refused(f"unknown verb: one of {', '.join(VERBS)}")
    if space and space not in known:
        raise Refused(f"unknown space: one of {', '.join(known)}")
    if verb == "restart" and not space:
        raise Refused(f"restart needs one space: {', '.join(known)}")
    if verb == "line" and space:
        raise Refused("line takes no space")
    return verb, space


def request(argv: list[str], env, known=SPACES) -> tuple[str, str]:
    """The request: $SSH_ORIGINAL_COMMAND under a forced command, else the arguments. Under a forced
    command that names a verb itself (a key pinned to `check`), the client may only ask for that."""
    pinned = parse(argv, known) if argv else None
    if "SSH_ORIGINAL_COMMAND" in env:
        asked = env["SSH_ORIGINAL_COMMAND"].split()
        if not asked and pinned:
            return pinned
        got = parse(asked, known)
        if pinned and got != pinned:
            raise Refused("this key is pinned to another request")
        return got
    if pinned is None:
        raise Refused(f"no verb: one of {', '.join(VERBS)}")
    return pinned


def _run(cmd: list[str], timeout: float = 60) -> tuple[int, str]:
    """A fixed argument list, no shell; (exit code, its output, UTF-8). Tests replace it."""
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False,
                           encoding="utf-8", errors="replace", env={**os.environ, "PYTHONUTF8": "1"})
        return p.returncode, (p.stdout + p.stderr).strip()
    except (OSError, subprocess.TimeoutExpired) as e:
        return 127, type(e).__name__


def _listening(port: int) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.5):
            return True
    except OSError:
        return False


class Server:
    """What one request looks at and does; run and listening are swapped in tests."""

    def __init__(self, cfg: dict | None = None, run=_run, listening=_listening, home: Path | None = None,
                 root: Path = ROOT, shell: Path | None = None):
        self.run, self.listening = run, listening
        self.shell, self.shell_bad = (shell, "") if shell else shell_checkout(cfg, root)
        self.home = home or Path.home()
        self.spaces, self.bad = spaces(cfg)
        self.ports = {name: s["port"] for name, s in self.spaces.items()}
        port = ((cfg or {}).get("web") or {}).get("port")
        if isinstance(port, int):
            self.ports["work"] = port  # the buddy's own [web] port

    # -- looking ---------------------------------------------------------------------------------
    def unit(self, name: str) -> dict:
        code, out = self.run(["systemctl", "--user", "show", name, "-p", "LoadState", "-p", "ActiveState",
                              "-p", "UnitFileState"], 15)
        if code != 0:
            return {"unit": name, "installed": False, "active": "unknown", "enabled": "unknown", "systemd": False}
        props = dict(line.split("=", 1) for line in out.splitlines() if "=" in line)
        return {"unit": name, "installed": props.get("LoadState") == "loaded",
                "active": props.get("ActiveState", "unknown"), "enabled": props.get("UnitFileState", "") or "unknown",
                "systemd": True}

    def check(self, space: str) -> dict:
        s = self.spaces[space]
        units = [self.unit(u) for u in s["units"]]
        port = self.ports[space]
        up = self.listening(port)
        if not all(u["systemd"] for u in units):
            fix = "no systemd user manager answers here: start the space's program by hand"
        elif not all(u["installed"] for u in units):
            fix = ("installed by the RDP kit, not by the buddy: its own install" if space == "desktop"
                   else f"buddy setup --remote install {space}")
        elif not all(u["active"] == "active" for u in units):
            fix = f"buddy setup --remote start {space}"
        elif not up:
            fix = f"buddy setup --remote restart {space}"
        else:
            fix = ""
        return {"space": space, "title": s["title"], "units": units, "port": port, "listening": up,
                "ok": not fix, "fix": fix}

    # -- doing -------------------------------------------------------------------------------------
    def _installers(self, space: str) -> list[list[str]] | None:
        """The checkout's own installer for a space (None: not here, or not the buddy's to install)."""
        if space == "work":
            return [selfstart.buddy("service", "install")]  # a one-file build: `buddy service install`
        if "install" in self.spaces[space]:  # the owner's own space: its installer from buddy.toml
            return [self.spaces[space]["install"]]
        if space in ("terminal", "browser"):
            name = "brahman-terminal" if space == "terminal" else "brahman-socks"
            script = self.shell / ("terminal" if space == "terminal" else "browser") / name if self.shell else None
            return [["bash", str(script), "install"]] if script and script.is_file() else None
        return None  # desktop: the RDP kit's

    def _login(self, space: str) -> list[str] | None:
        """The space's login file, made once (`<name> setup` is idempotent): the Terminal and the proxy."""
        if space not in ("terminal", "browser"):
            return None
        name = "brahman-terminal" if space == "terminal" else "brahman-socks"
        script = self.home / ".local" / "share" / name / name
        return ["bash", str(script), "setup"] if script.is_file() else None

    def install(self, space: str) -> dict:
        before = self.check(space)
        did, ok = [], True
        if not all(u["installed"] for u in before["units"]):
            steps = self._installers(space)
            if steps is None:
                return before | {"did": [], "ok": False, "fix": (
                    "installed by the RDP kit, not by the buddy: its own install" if space == "desktop"
                    else "its installer isn't in this checkout: install it where the project is" if space in SPACES
                    else f"no install in its [spaces.{space}] in buddy.toml: install it by hand, or add one")}
            for cmd in steps:
                code, _ = self.run(cmd, 120)
                did.append({"step": "install", "ok": code == 0})
                ok = ok and code == 0
            if ok:
                self.run(["systemctl", "--user", "daemon-reload"], 30)
        if ok and (login := self._login(space)):
            code, _ = self.run(login, 30)
            did.append({"step": "login file", "ok": code == 0})
            ok = code == 0
        after = self.check(space)
        installed = all(u["installed"] for u in after["units"])
        return after | {"did": did or [{"step": "nothing to install", "ok": True}],
                        "ok": ok and installed,
                        "fix": after["fix"] if installed or not ok else f"buddy setup --remote install {space}"}

    def start(self, space: str) -> dict:
        before = self.check(space)
        did, ok = [], True
        for u in before["units"]:
            if not u["installed"]:
                ok = False
                continue
            if u["active"] != "active":
                code, _ = self.run(["systemctl", "--user", "enable", "--now", u["unit"]], 60)
                did.append({"step": f"enable --now {u['unit']}", "ok": code == 0})
                ok = ok and code == 0
        after = self.check(space)
        return after | {"did": did or [{"step": "already running" if ok else "not installed", "ok": ok}],
                        "ok": ok and all(u["active"] == "active" for u in after["units"])}

    def restart(self, space: str) -> dict:
        before = self.check(space)
        missing = [u["unit"] for u in before["units"] if not u["installed"]]
        if missing:
            return before | {"did": [], "ok": False}
        code, _ = self.run(["systemctl", "--user", "restart", *self.spaces[space]["units"]], 90)
        after = self.check(space)
        return after | {"did": [{"step": "restart", "ok": code == 0}],
                        "ok": code == 0 and all(u["active"] == "active" for u in after["units"])}


def line(env) -> str:
    """The key line's options, for `<options> <the device's public key>`: the buddy command found on
    PATH (its wrapper, ~/.local/bin/buddy), by its absolute path. A one-file build is that command itself:
    its sys.prefix is the folder it unpacks to for this run only, gone after it."""
    if selfstart.frozen():
        return f'restrict,command="{Path(sys.executable).absolute()} setup --remote"'
    venv = Path(sys.prefix).resolve()
    outside = os.pathsep.join(d for d in (env.get("PATH") or "").split(os.pathsep)  # not the venv's own entry
                              if d and not Path(d).resolve().is_relative_to(venv))  # point: `uv run` puts it first
    found = shutil.which("buddy", path=outside)
    cmd = str(Path(found).absolute()) if found else str(ROOT / "scripts" / "buddy")
    return f'restrict,command="{cmd} setup --remote"'


def _out(doc: dict) -> None:
    sys.stdout.buffer.write((json.dumps(doc, ensure_ascii=False) + "\n").encode("utf-8"))
    sys.stdout.flush()


def main(argv: list[str], env=os.environ, cfg: dict | None = None, server: Server | None = None) -> int:
    srv = server or Server(cfg)  # only reads the config: nothing runs before the request is parsed
    try:
        verb, space = request(argv, env, srv.spaces)
    except Refused as e:
        _out({"verb": None, "space": None, "ok": False, "refused": str(e), "rows": []})
        return 2
    if verb == "line":
        sys.stdout.buffer.write((line(env) + "\n").encode("utf-8"))
        return 0
    rows = [getattr(srv, verb)(name) for name in ([space] if space else list(srv.spaces))]
    ok = all(r["ok"] for r in rows)
    _out({"verb": verb, "space": space or None, "ok": ok, "rows": rows})
    return 0 if ok else 1


def doctor_rows(cfg: dict | None = None, server: Server | None = None) -> list[tuple]:
    """For buddy doctor: one row per space, ⚠️ when it isn't running (a stopped space never stops the
    buddy, so never ❌), with its fix; the JSON form carries the whole check. An owner's [spaces.<name>]
    entry that was left out gets a ⚠️ row saying why."""
    srv = server or Server(cfg)
    rows = [(None, f"space · [spaces.{name}] in buddy.toml left out: {why}", "fix it or remove it")
            for name, why in srv.bad]
    if srv.shell_bad:
        rows.insert(0, (None, f"space · [shell] checkout in buddy.toml left out: {srv.shell_bad}", "fix it or remove it"))
    for name in srv.spaces:
        c = srv.check(name)
        state = ("running, port %d" % c["port"]) if c["ok"] else ", ".join(
            f"{u['unit']} {u['active'] if u['installed'] else 'not installed'}" for u in c["units"]) + (
            "" if c["listening"] else f", port {c['port']} closed")
        rows.append((True if c["ok"] else None, f"space · {c['title']} ({name}): {state}", c["fix"], c))
    return rows
