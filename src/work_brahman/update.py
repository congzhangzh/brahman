"""The buddy's own updates: look for a newer release, and install it when the owner presses (the owner, 2026-12-23:
"auto update detect optional, and default is off; user can enable it"; only a press updates).

- **Look.** One plain read of PyPI's public page of this package, and, when it names a newer release, of that
  release's CHANGES.md on GitHub. Nothing about this machine is sent; the two places see an internet address, as
  with any web page. By itself only when the owner turned the switch on (at the start, then once a day); the button
  and `buddy update --check` look once. While the switch is off nothing here contacts anybody.
- **The press** hands the work to a program of its own (this file, copied, run by the Python underneath: the buddy's
  own files are replaced and its service restarts on the way). In this order, and any failure stops it there:
    1. the wheel is downloaded (cut off, it goes on where it stopped) and has the SHA-256 PyPI gives;
    2. PyPI's attestation (Sigstore) proves that this very file was built by OUR repository's release workflow
       (REPO and WORKFLOW below are written here, never taken from the answer). The check is PyPA's own tool, at a
       fixed version, with the packages it needs as they were on a fixed day;
    3. uv installs the release into a folder of the work's own, a trial: that fetches every package it needs, and what
       it wrote must be byte for byte the checked wheel's. On a slow line 1 to 3 take long; the buddy just goes on;
    4. the program as it is now is copied aside (about 15 MB): the way back needs no network;
    5. uv installs the release in the program's place, offline, from what the trial fetched: under a second; the files
       are compared again;
    6. the service restarts and the new process must answer on its page within a minute, and still be the same
       process a moment later. If anything from 5 on fails, the copy goes back in place and is started again.
- **What it is not:** the check proves who built the file, not that the code is good, and it covers this package, not
  the packages it depends on (uv checks those against PyPI's hashes, as always).
- **Installed another way** (pip, pipx, a standalone file, the offline bundle, a source folder, or uv with options of
  one's own), and on Windows, where a running program's files can't be replaced: nothing is touched; it says what to run.

This file runs alone (`python -I update.py <spec.json>`): only the standard library at the top; the buddy's other
modules are imported inside the functions that serve the page.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import tomllib
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

PACKAGE, WHEEL = "brahman-buddy", "brahman_buddy"
REPO, WORKFLOW = "congzhangzh/brahman", "release.yml"
INDEX = f"https://pypi.org/pypi/{PACKAGE}/json"
PROVENANCE = f"https://pypi.org/integrity/{PACKAGE}/{{version}}/{{file}}/provenance"
NOTES = f"https://raw.githubusercontent.com/{REPO}/v{{version}}/src/work_brahman/CHANGES.md"
RELEASES = f"https://github.com/{REPO}/releases"
FILES = "https://files.pythonhosted.org/"
# The attestation check: PyPA's tool at a fixed version, its dependencies as of a fixed day, on a fixed Python
CHECKER = ["--python", "3.14", "--exclude-newer", "2026-12-24T00:00:00Z", "pypi-attestations==0.0.32"]

VERSION = re.compile(r"(\d{8})\.(\d{1,4})\Z")  # a release, never a .dev or rc
DAY = 86400
BACK_IN = 60      # seconds the new process has to answer after the restart
STILL = 5         # and it must still be that same process this much later (not a crash loop)
STARTS = 20       # seconds the work has to take its lock; from then on the lock alone says whether it runs
FETCHING = 7200   # seconds a download may take: a line of 6 KB/s was seen (2026-12-24), 20 min for our file alone
SILENT = 60       # and this long without a byte is a cut line: it is asked again, from where it stopped
AGAIN = 6         # times in a row without anything new, then it gives up
SLOW_LINE = {"UV_HTTP_TIMEOUT": str(SILENT), "UV_HTTP_RETRIES": "10"}  # the same for uv's own downloads
PASS_ENV = ("PATH", "HOME", "LANG", "XDG_RUNTIME_DIR", "DBUS_SESSION_BUS_ADDRESS", "XDG_CACHE_HOME", "XDG_DATA_HOME",
            "UV_CACHE_DIR", "UV_PYTHON_INSTALL_DIR", "SSL_CERT_FILE", "SSL_CERT_DIR", "TMPDIR",
            "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "NO_PROXY", "http_proxy", "https_proxy", "all_proxy", "no_proxy")


class Refused(Exception):
    """Why nothing was changed. `key` is the page's text for it (text.py update.*)."""

    def __init__(self, key: str, **kw):
        super().__init__(key + (f": {kw}" if kw else ""))
        self.key, self.kw = key, kw


def order(v: str) -> tuple[int, int] | None:
    m = VERSION.match(v or "")
    return (int(m[1]), int(m[2])) if m else None


# ---- reading the public pages -----------------------------------------------------------------------------------------

class _SameHost(urllib.request.HTTPRedirectHandler):
    """A redirect may only stay on https and on the host that was asked."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        from urllib.parse import urlsplit
        a, b = urlsplit(req.full_url), urlsplit(newurl)
        if b.scheme != "https" or b.hostname != a.hostname:
            raise Refused("update.net", why=f"{a.hostname} sent it elsewhere")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _more(url: str, body: bytearray, most: int, timeout: float) -> None:
    """Read the page into `body`, on from what it holds. What came before a line broke stays in it."""
    from http.client import HTTPException
    had = {"Range": f"bytes={len(body)}-"} if body else {}
    req = urllib.request.Request(url, headers={"User-Agent": PACKAGE, "Accept": "*/*"} | had)
    try:
        with urllib.request.build_opener(_SameHost).open(req, timeout=timeout) as r:
            if body and r.status != 206:  # it sends the whole file again
                body.clear()
            told, start = r.headers.get("Content-Length") or "", len(body)
            while len(body) <= most and (chunk := r.read1(65536)):
                body += chunk
    except HTTPException as e:
        raise OSError(str(e) or type(e).__name__) from None
    if len(body) > most or (told.isdigit() and int(told) != len(body) - start):
        raise OSError("too long, or cut short")


def fetch(url: str, most: int, timeout: float = 15, patient: bool = False, sleep=time.sleep) -> bytes:
    """GET one public https page, at most `most` bytes. No cookie, no account, nothing that names this machine.
    patient: a big file on a slow or broken line: asked again from where it stopped, as long as more of it comes."""
    if not url.startswith("https://"):
        raise Refused("update.net", why="not https")
    body, nothing, end = bytearray(), 0, time.monotonic() + FETCHING
    while True:
        had = len(body)
        try:
            _more(url, body, most, timeout)
            return bytes(body)
        except (OSError, ValueError) as e:  # URLError, a timeout, TLS: all OSError
            nothing = 0 if len(body) > had else nothing + 1
            no = isinstance(e, urllib.error.HTTPError) and e.code < 500  # an answer, not a broken line
            if not patient or no or len(body) > most or nothing >= AGAIN or time.monotonic() > end:
                raise Refused("update.net", why=str(getattr(e, "reason", "") or e)[:200]) from None
            sleep(min(2 ** nothing, 30))


def newest(get=fetch) -> dict:
    """The newest release on PyPI: {version, file, url, sha256}, each part checked for its form."""
    try:
        d = json.loads(get(INDEX, 8_000_000))
        v = d["info"]["version"]
        name = f"{WHEEL}-{v}-py3-none-any.whl"
        u = next(x for x in d["urls"] if x["filename"] == name)
        out = {"version": v, "file": name, "url": u["url"], "sha256": u["digests"]["sha256"]}
        good = (order(v) and not d["info"].get("yanked") and not u.get("yanked") and out["url"].startswith(FILES)
                and out["url"].endswith("/" + name) and re.fullmatch(r"[0-9a-f]{64}", out["sha256"]))
    except Refused:
        raise
    except (ValueError, KeyError, TypeError, StopIteration):
        good = None
    if not good:
        raise Refused("update.odd")
    return out


def headlines(md: str, have: str, new: str, most: int = 6) -> list[str]:
    """What is new in the releases after `have` up to `new`: the bold start of each point, as plain text."""
    out = []
    for part in re.split(r"(?m)^## ", md)[1:]:
        v = part.partition("\n")[0].strip()
        if order(v) and (order(have) or (0, 0)) < order(v) <= order(new):
            out += [re.sub(r"[`*]", "", " ".join(m.split()))[:160] for m in re.findall(r"(?ms)^- \*\*(.+?)\*\*", part)]
    return out[:most]


# ---- how this buddy is installed ------------------------------------------------------------------------------------

def _receipt(prefix: Path) -> dict:
    try:
        return tomllib.loads((prefix / "uv-receipt.toml").read_text(encoding="utf-8")).get("tool", {})
    except (OSError, ValueError):
        return {}


def installed(prefix: Path | None = None) -> dict:
    """{kind, command, …}. kind "uv" is the one the button replaces; for any other, `command` is what to run."""
    from . import changes
    prefix = Path(prefix or sys.prefix)
    if getattr(sys, "frozen", False):
        return {"kind": "file", "command": RELEASES}
    if changes.version() == changes.DEV:
        return {"kind": "source", "command": "git pull --ff-only"}
    tool = _receipt(prefix)
    if tool:
        reqs = tool.get("requirements") or []
        plain = (len(reqs) == 1 and reqs[0].get("name") == PACKAGE and not set(reqs[0]) - {"name", "specifier"}
                 and not tool.get("constraints") and not tool.get("overrides") and not tool.get("options"))
        bins = {str(Path(e["install-path"]).parent) for e in tool.get("entrypoints", []) if e.get("install-path")}
        if not plain or len(bins) != 1:  # from a file or a git, with extras or an index of their own: theirs to run
            return {"kind": "uv-own", "command": f"uv tool upgrade {PACKAGE}"}
        python = str(tool.get("python") or f"{sys.version_info[0]}.{sys.version_info[1]}")
        if sys.platform == "win32":
            return {"kind": "windows", "command": f'uv tool install --python {python} "{PACKAGE}>={{version}}"'}
        return {"kind": "uv", "command": f"uv tool upgrade {PACKAGE}", "prefix": str(prefix), "bin": bins.pop(),
                "python": python}
    if "pipx" in prefix.parts:
        return {"kind": "pipx", "command": f"pipx upgrade {PACKAGE}"}
    return {"kind": "pip", "command": f"{Path(sys.executable).name} -m pip install -U {PACKAGE}"}


def mine() -> str:
    """The installed release; for a source folder, the newest release its CHANGES.md knows."""
    from . import changes
    v = changes.version()
    return v if v != changes.DEV else (changes.released() or ("", ""))[0]


# ---- what it remembers: <state>/update/ --------------------------------------------------------------------------------

def folder(state: Path) -> Path:
    d = state / "update"
    d.mkdir(parents=True, exist_ok=True, mode=0o700)
    return d


def _json(p: Path) -> dict:
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _write(p: Path, d: dict) -> None:
    tmp = p.with_name(f".{p.name}.{os.getpid()}.tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    tmp.replace(p)


def memory(state: Path) -> dict:
    return _json(state / "update" / "memory.json")


def remember(state: Path, **kw) -> dict:
    d = memory(state) | kw
    _write(folder(state) / "memory.json", d)
    return d


def look(state: Path, get=fetch, now: float | None = None) -> dict | None:
    """Look once. The newer release ({version, notes, …}), or None when this one is the newest."""
    have, new = mine(), newest(get)
    if order(have) and order(new["version"]) <= order(have):
        remember(state, looked=now or time.time(), found=None)
        return None
    try:
        new["notes"] = headlines(get(NOTES.format(version=new["version"]), 2_000_000).decode("utf-8", "replace"),
                                 have, new["version"])
    except Refused:  # the notes are a courtesy: the page links the release
        new["notes"] = []
    remember(state, looked=now or time.time(), found=new)
    return new


def found(state: Path) -> dict | None:
    """The newer release the last look saw, if it is still newer than what runs."""
    f = memory(state).get("found")
    ok = isinstance(f, dict) and order(f.get("version", "")) and order(f["version"]) > (order(mine()) or (0, 0))
    return f if ok else None


def waiting(state: Path) -> str:
    """The version for the page's quiet mark: found, and not put off with "Later"."""
    f = found(state)
    return f["version"] if f and memory(state).get("later") != f["version"] else ""


def running(state: Path, now: float | None = None) -> str:
    """The version being installed now, "" for none: the work holds a lock for its whole life, so one that
    died (a power cut) never looks like one that runs."""
    d = state / "update"
    r = _json(d / "running.json")
    if not r:
        return ""
    if not 0 <= (now or time.time()) - r.get("at", 0) < STARTS:
        try:
            import fcntl
            with open(d / "lock", "a", encoding="utf-8") as f:
                fcntl.flock(f, fcntl.LOCK_SH | fcntl.LOCK_NB)  # free: nothing runs (closing lets go of it)
            return ""
        except ImportError:  # Windows: nothing is ever installed from here
            return ""
        except OSError:
            pass
    return str(r.get("version", ""))


def back_to(state: Path) -> str:
    """The version one step back, when its copy is here."""
    b = _json(state / "update" / "back.json")
    here = installed()
    v = str(b.get("version", ""))
    ok = here["kind"] == "uv" and b.get("prefix") == here["prefix"] and (state / "update" / "back" / "bin").is_dir()
    return v if ok and order(v) and v != mine() else ""


def start_looking(state: Path, get=fetch, every: float = 600, first: float = 60) -> None:
    """`buddy serve`'s thread. Off (the default): it reads one small local file now and then, and contacts nobody."""
    import logging
    import threading
    log = logging.getLogger("buddy.update")

    def loop():
        fresh = True  # just started: look unless it was within the last hour
        time.sleep(first)
        while True:
            try:
                m = memory(state)
                age = time.time() - float(m.get("looked") or 0)
                if m.get("auto") is True and (age > DAY or age < 0 or (fresh and age > 3600)):
                    if new := look(state, get):
                        log.info("a newer release: %s", new["version"])
                fresh = False
            except Refused as e:
                remember(state, looked=time.time())  # no network: silent, again tomorrow
                log.info("the look for a newer release: %s", e)
            except Exception:
                log.exception("the look for a newer release failed")
            time.sleep(every)
    threading.Thread(target=loop, name="update-look", daemon=True).start()


# ---- the press ------------------------------------------------------------------------------------------------------

def own_unit() -> str:
    """The systemd user service this process runs in ("" when it is in none)."""
    try:
        last = Path("/proc/self/cgroup").read_text(encoding="utf-8").strip().rsplit("/", 1)[-1]
    except OSError:
        return ""
    return last if re.fullmatch(r"[A-Za-z0-9_.@-]+\.service", last) and not last.startswith("user@") else ""


def restart_command(serving: bool) -> list[str]:
    """How the buddy's service restarts; [] when it runs in none. serving: asked by `buddy serve` itself."""
    from . import install
    if install.MACOS:
        # launchd tells a job its own label; a buddy started in a terminal has the terminal's, or "0"
        job = os.environ.get("XPC_SERVICE_NAME", "") if serving else install.label("buddy")
        mine = job.startswith(install.label("")) if serving else install.service_file("buddy").exists()
        return ["launchctl", "kickstart", "-k", f"gui/{os.getuid()}/{job}"] if mine else []
    unit = own_unit() if serving else "buddy.service" if install.service_file("buddy").exists() else ""
    return ["systemctl", "--user", "restart", unit] if unit else []


def _base_python() -> str:
    """The Python under the tool's environment: it stays while the environment is replaced."""
    return os.path.realpath(getattr(sys, "_base_executable", "") or sys.executable)


def prepare(state: Path, version: str, port: int | None, back: bool = False, serving: bool = True) -> dict:
    """Check that this press can be done, and write down everything the work needs. Refused: nothing was touched."""
    here = installed()
    if here["kind"] != "uv":
        raise Refused(f"update.how.{here['kind']}", command=here["command"].replace("{version}", version))
    if running(state):
        raise Refused("update.busy")
    uv = shutil.which("uv") or next((str(p) for p in (Path.home() / ".local/bin/uv", Path.home() / ".cargo/bin/uv")
                                     if p.is_file()), "")
    if not uv and not back:
        raise Refused("update.no_uv", command=here["command"])
    if back:
        if back_to(state) != version:
            raise Refused("update.stale")
        new = {"version": version}
    else:
        new = found(state)
        if not new or new["version"] != version:  # the page was older than the last look
            raise Refused("update.stale")
    restart = restart_command(serving)
    if serving and not restart:  # started by hand in a terminal: nobody would start it again
        raise Refused("update.by_hand")
    return {"new": new, "have": mine(), "back": back, "uv": uv, "prefix": here["prefix"], "bin": here["bin"],
            "python": here["python"], "folder": str(folder(state)), "restart": restart, "port": port if restart else None,
            "env": {k: os.environ[k] for k in PASS_ENV if k in os.environ} | {"PYTHONUTF8": "1"}}


def _to_its_end(cmd: list[str], env: dict) -> int:
    """Run the work and wait. Ctrl+C here must not end it half way (subprocess.run would kill it): the work itself
    hears Ctrl+C, stops while nothing is changed, and ignores it after that; this only goes on waiting."""
    sys.stdout.flush()  # in a pipe too, what was said before comes first
    p = subprocess.Popen(cmd, env=env)
    while True:
        try:
            return p.wait()
        except KeyboardInterrupt:
            continue


def start(state: Path, spec: dict, wait: bool = False, run=subprocess.run) -> int:
    """Run the work beside the buddy, so that the service's restart does not end it. wait: in this terminal, till its end."""
    d = folder(state)
    for old in d.glob("work-*"):  # of an update that was cut off (prepare() saw that none runs)
        shutil.rmtree(old, ignore_errors=True)
    work = Path(tempfile.mkdtemp(prefix="work-", dir=d))
    shutil.copyfile(Path(__file__), work / "update.py")
    _write(work / "spec.json", spec)
    cmd = [_base_python(), "-I", "-X", "utf8", str(work / "update.py"), str(work / "spec.json")]
    _write(d / "running.json", {"version": spec["new"]["version"], "at": time.time()})
    if wait:
        return _to_its_end(cmd, spec["env"])
    if spec["restart"][:1] == ["systemctl"]:
        r = run(["systemd-run", "--user", "--collect", "--quiet", "--unit=buddy-update", *cmd], capture_output=True, text=True,
                encoding="utf-8", errors="replace", timeout=30, check=False, stdin=subprocess.DEVNULL)
        if r.returncode:
            (d / "running.json").unlink(missing_ok=True)
            raise Refused("update.busy" if "already" in r.stderr else "update.helper", why=r.stderr.strip()[:200])
    else:  # launchd ends its job's process group: a session of its own outlives the restart
        subprocess.Popen(cmd, env=spec["env"], start_new_session=True, stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


# ---- the work: a program of its own from here on (no other module of the buddy) ------------------------------------------

def check_file(wheel: Path, new: dict, spec: dict, get=fetch, run=subprocess.run) -> None:
    """The wheel is the one our release workflow built, or Refused."""
    data = wheel.read_bytes()
    if hashlib.sha256(data).hexdigest() != new["sha256"]:
        raise Refused("update.sum")
    raw = get(PROVENANCE.format(version=new["version"], file=new["file"]), 2_000_000)
    try:
        # every bundle must hold a signature: the tool below loops over them, and says OK to an empty list
        by = [(b["publisher"], b["attestations"]) for b in json.loads(raw)["attestation_bundles"]]
        ours = bool(by) and all(isinstance(a, list) and a and (p["kind"], p["repository"], p["workflow"]) ==
                                ("GitHub", REPO, WORKFLOW) for p, a in by)
    except (ValueError, KeyError, TypeError):
        ours = False
    if not ours:
        raise Refused("update.sign", why="not published by our release workflow")
    prov = wheel.with_name("provenance.json")
    prov.write_bytes(raw)
    r = run([spec["uv"], "tool", "run", "--no-config", *CHECKER, "verify", "pypi", "--repository",
             f"https://github.com/{REPO}", "--provenance-file", str(prov), str(wheel)],
            env=spec["env"] | SLOW_LINE, capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=FETCHING, check=False)
    if r.returncode != 0:
        raise Refused("update.sign", why=((r.stderr or r.stdout).strip().splitlines() or ["no answer"])[-1][:200])


def same_files(wheel: Path, prefix: Path) -> None:
    """What uv installed is the checked wheel, byte for byte (its RECORD is uv's own to write)."""
    site = next(iter(sorted(prefix.glob("lib/python*/site-packages"))), None)
    if site is None:
        raise Refused("update.differs", why="no site-packages")
    with zipfile.ZipFile(wheel) as z:
        for n in z.namelist():
            if n.endswith("/") or n.endswith(".dist-info/RECORD"):
                continue
            f = site / n
            if not f.resolve().is_relative_to(site.resolve()) or not f.is_file() or f.read_bytes() != z.read(n):
                raise Refused("update.differs", why=n[:120])


def swap(prefix: Path, other: Path) -> None:
    """Put the copy `other` in the program's place; what was there moves to `other`. Undone if a step fails."""
    aside = prefix.with_name(f".{prefix.name}.aside")
    if aside.exists() and not prefix.exists():  # a swap that was cut off (a power cut): the only good one
        aside.rename(prefix)
    if aside.exists():
        shutil.rmtree(aside)
    if prefix.exists():
        prefix.rename(aside)
    try:
        shutil.move(str(other), str(prefix))
    except OSError:
        if prefix.exists():
            shutil.rmtree(prefix, ignore_errors=True)
        if aside.exists():
            aside.rename(prefix)
        raise
    if aside.exists():
        shutil.move(str(aside), str(other))


def relink(prefix: Path) -> None:
    """The program's commands (~/.local/bin/buddy, …) exist again: an install that failed may have removed them."""
    for e in _receipt(prefix).get("entrypoints", []):
        link, to = Path(e.get("install-path", "")), prefix / "bin" / str(e.get("name", ""))
        if link.name and to.is_file() and not link.exists():
            link.unlink(missing_ok=True)  # a link to nowhere
            link.symlink_to(to)


def _instance(port: int) -> str:
    """Which `buddy serve` answers on this machine's page ("" for none). Straight to it, past any proxy."""
    import http.client
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=3)
    try:
        c.request("GET", "/api/health")
        return str(json.loads(c.getresponse().read(100_000)).get("instance") or "")
    except (OSError, ValueError, http.client.HTTPException, AttributeError):
        return ""
    finally:
        c.close()


def restart(spec: dict, before: str, run=subprocess.run, ask=_instance, sleep=time.sleep) -> bool:
    """Restart the service; True once another process answers and is still the same a moment later."""
    if spec["restart"][0] == "systemctl":  # after a crash loop systemd refuses every start, the old version's too
        run([*spec["restart"][:2], "reset-failed", spec["restart"][-1]], env=spec["env"], capture_output=True, check=False, timeout=30)
    r = run(spec["restart"], env=spec["env"], capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=120, check=False)
    if r.returncode:
        return False
    if not spec["port"]:
        return True
    end = time.monotonic() + BACK_IN
    while time.monotonic() < end:
        new = ask(spec["port"])
        if new and new != before:
            sleep(STILL)
            return ask(spec["port"]) == new
        sleep(1)
    return False


def _install(spec: dict, wheel: Path, run=subprocess.run, trial: Path | None = None) -> None:
    """uv installs the release and its files are the checked wheel's. trial: into that folder, everything fetched;
    else in the program's place, offline: only what the trial left in uv's cache."""
    prefix = trial / "tools" / PACKAGE if trial else Path(spec["prefix"])
    env = spec["env"] | SLOW_LINE | {"UV_TOOL_DIR": str(prefix.parent), "UV_TOOL_BIN_DIR": str(trial / "bin") if trial else spec["bin"]}
    # >= and not ==: an exact version would pin the owner, and `uv tool upgrade` would never move again
    r = run([spec["uv"], "tool", "install", "--no-config", *(["--refresh-package", PACKAGE] if trial else ["--offline"]),
             "--python", spec["python"], f"{PACKAGE}>={spec['new']['version']}"], env=env, capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=FETCHING if trial else 600, check=False)
    if r.returncode:
        raise Refused("update.uv", why=((r.stderr or r.stdout).strip().splitlines() or ["?"])[-1][:200])
    same_files(wheel, prefix)


def work(spec: dict, here: Path, get=fetch, run=subprocess.run, ask=_instance, sleep=time.sleep, say=print,
         no_way_out=lambda: None) -> dict:
    """The whole update (or the step back). Returns what is written as last.json: {ok, version, from, why, …}.
    no_way_out: called when the program is about to be replaced: from there on Ctrl+C is not heard."""
    base, prefix, new = Path(spec["folder"]), Path(spec["prefix"]), spec["new"]
    out = {"version": new["version"], "from": spec["have"], "back": spec["back"], "ok": False}
    copy, before = base / "back", ask(spec["port"]) if spec["port"] else ""

    def undo() -> bool:
        """The version from before, in its place and running again."""
        swap(prefix, copy)
        relink(prefix)
        shutil.rmtree(copy, ignore_errors=True)  # the failed one: not a step anybody should go back to
        (base / "back.json").unlink(missing_ok=True)
        return not spec["restart"] or restart(spec, ask(spec["port"]) if spec["port"] else "", run, ask, sleep)

    if spec["back"]:
        no_way_out()
        swap(prefix, copy)
        relink(prefix)
        say(f"{new['version']} is back in place")
        if spec["restart"] and not restart(spec, before, run, ask, sleep):
            swap(prefix, copy)
            relink(prefix)
            again = restart(spec, "", run, ask, sleep)
            return out | {"key": "update.no_start", "undone": again}
        _write(base / "back.json", {"version": spec["have"], "prefix": str(prefix)})
        return out | {"ok": True}

    try:
        say(f"downloading {new['file']}")
        wheel = here / new["file"]
        wheel.write_bytes(get(new["url"], 200_000_000, SILENT, True))
        say("checking its sum and its signature")
        check_file(wheel, new, spec, get, run)
        say("fetching the packages it needs (Ctrl+C stops it here; nothing is changed yet)")
        _install(spec, wheel, run, trial=here)
        no_way_out()
        (base / "back.json").unlink(missing_ok=True)  # first: a half made copy is never offered as a step back
        if copy.exists():
            shutil.rmtree(copy)
        shutil.copytree(prefix, copy, symlinks=True)
        # written before anything is replaced: after a power cut in the middle the way back is known
        _write(base / "back.json", {"version": spec["have"], "prefix": str(prefix)})
    except KeyboardInterrupt:
        return out | {"key": "update.stopped", "untouched": True}
    except subprocess.TimeoutExpired:
        return out | {"key": "update.slow", "untouched": True}
    except Refused as e:
        return out | {"key": e.key, **e.kw, "untouched": True}
    except (OSError, zipfile.BadZipFile) as e:
        return out | {"key": "update.failed", "why": str(e)[:200], "untouched": True}
    try:
        say(f"installing {new['version']}")
        _install(spec, wheel, run)
        if spec["restart"]:
            say("restarting the buddy")
            if not restart(spec, before, run, ask, sleep):
                raise Refused("update.no_start")
    except Exception as e:  # noqa: BLE001 - whatever it was: the old version goes back
        say("it failed: the version from before goes back")
        key, kw = (e.key, e.kw) if isinstance(e, Refused) else ("update.failed", {"why": str(e)[:200]})
        try:
            return out | {"key": key, **kw, "undone": undo()}
        except OSError as e2:
            return out | {"key": key, **kw, "undone": False, "undo": str(e2)[:200]}
    return out | {"ok": True}


def main(argv: list[str]) -> int:
    import fcntl
    import signal
    signal.signal(signal.SIGHUP, signal.SIG_IGN)  # a closed terminal: it goes on to its end
    signal.signal(signal.SIGINT, signal.default_int_handler)  # Ctrl+C: only until the program is being replaced
    p = Path(argv[0])
    spec = json.loads(p.read_text(encoding="utf-8"))
    os.environ.update(spec["env"])  # started by systemd: the buddy's proxy and certificates, for fetch() too
    base = Path(spec["folder"])
    with open(base / "lock", "a", encoding="utf-8") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            print("another update is running", file=sys.stderr)
            return 1
        try:
            out = work(spec, p.parent, no_way_out=lambda: signal.signal(signal.SIGINT, signal.SIG_IGN))
        except (Exception, KeyboardInterrupt) as e:  # noqa: BLE001
            out = {"version": spec["new"]["version"], "from": spec["have"], "back": spec["back"], "ok": False,
                   "key": "update.failed", "why": f"{type(e).__name__}: {e}"[:200]}
        _write(base / "last.json", out | {"at": time.time()})
        (base / "running.json").unlink(missing_ok=True)
    shutil.rmtree(p.parent, ignore_errors=True)  # its own copy, the spec and the wheel
    print(("done: " if out["ok"] else "not done: ") + json.dumps(out, ensure_ascii=False))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
