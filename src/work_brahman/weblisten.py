"""The workbench on more addresses than the loopbacks: `[web] mesh` and `[web] lan` in buddy.toml (the owner,
2026-12-14: "for B, allow listen on multi address, even non local?"; the PO's design v1, built on the chief's).

    [web]
    port = 8787
    mesh = ["192.0.2.7/24", "2001:db8::7/64"]   # an encrypted overlay (tinc, WireGuard, Tailscale): you vouch for it
    lan  = ["198.51.100.7/24"]                   # a plain private link: the page says "this link is not encrypted"

- **The list you write an entry in is the opt-in**: the buddy can't know whether a link is encrypted; you can.
- **Each entry is `address/prefix`**: the address is what is bound, the prefix is **who may connect** (the
  client's address must be inside it). A packet that reaches the address through another interface (the public
  one) from outside the prefix is refused, on every system, with no netmask lookup.
- The two loopbacks are always bound too, as before, on the same port.

Refused (in health's web.listen, the start note and `buddy doctor`):

| Entry | Why |
|---|---|
| 0.0.0.0, ::, any unspecified address, or a prefix as wide as everything | every address, the public one too |
| a public address, or a prefix that reaches public addresses | plain HTTP would carry the key and the cookie in clear (no TLS yet) |
| a loopback | already bound: ignored, a note only |
| any entry while no key slot exists (and the login is on) | fail closed: nothing could log in, so nothing listens |
| no `/prefix`, not a literal address (a host name), an IPv6 link-local one, or listed twice | said with the fix |

"Private" is peer.allowed(ip, "private")'s rule (private, unique-local, link-local, 100.64/10). The no-slot
refusal depends on the moment: it is checked again every RETRY seconds, and at each connection.

Per connection on a listed address (gate()): the client inside that entry's prefix and private (else 403), the
Host header that address's literal (else 421: the DNS-rebinding guard), on Linux a client on this machine must
be the buddy's own user, as on the loopbacks; then the key slot and X-Buddy as everywhere.

An address not here yet (the mesh comes up after the buddy) is never a crash: the entry waits and is bound when
it appears (tried every RETRY seconds); a port another program holds is "taken", tried again too.
"""

from __future__ import annotations

import errno
import ipaddress
import logging
import os
import socket
import socketserver
import sys
import threading
from http.server import ThreadingHTTPServer

log = logging.getLogger("buddy.web")

KINDS = ("mesh", "lan")
RETRY = 30.0  # s: a waiting, taken or (for now) refused entry is tried again
STATES = ("bound", "waiting", "taken", "refused", "ignored")


class Entry:
    """One `address/prefix` of [web] mesh or lan: what it asks for and where it stands."""

    def __init__(self, kind: str, text: str, addr=None, net=None, state: str = "refused", why: str = "",
                 fixed: bool = True):
        self.kind, self.text, self.addr, self.net = kind, text, addr, net
        self.state, self.why = state, why
        self.fixed = fixed  # refused or ignored for good (the config is read at start); False: tried again
        self.server = None

    @classmethod
    def listed(cls, kind: str, addr: str, prefix: int) -> "Entry":
        """An entry the address checks already passed (tests use a loopback this way: 127.0.0.2)."""
        net = ipaddress.ip_network(f"{addr}/{prefix}", strict=False)
        return cls(kind, f"{addr}/{prefix}", ipaddress.ip_address(addr), net, "waiting", "", fixed=False)

    @property
    def host(self) -> str:
        """The address as a Host header carries it, without the port: 192.0.2.7, [2001:db8::7]."""
        return f"[{self.addr}]" if self.addr.version == 6 else str(self.addr)

    def row(self) -> dict:
        return {"addr": str(self.addr) if self.addr is not None else self.text,
                "prefix": self.net.prefixlen if self.net is not None else None,
                "kind": self.kind, "state": self.state, "why": self.why}

    def name(self) -> str:
        return f"{self.kind} {self.text}"


def _private(ip) -> bool:
    from . import peer
    return peer.allowed(str(ip), "private")


def parse(kind: str, raw) -> Entry:
    """One entry, checked on its own (the moment's refusals, no slot and login off, come later: closed())."""
    if not isinstance(raw, str):
        return Entry(kind, repr(raw), why='not a string: write "address/prefix", e.g. "192.0.2.7/24"')
    text = raw.strip()
    if "/" not in text:
        return Entry(kind, text, why=f"no prefix: write {text}/<prefix>, the prefix says who may connect")
    try:
        iface = ipaddress.ip_interface(text)
    except ValueError:
        return Entry(kind, text, why="not an address/prefix (a literal address only, no host name)")
    addr, net = iface.ip, iface.network
    e = Entry(kind, text, addr, net)
    if addr.is_unspecified:
        e.why = "an unspecified address binds every address, the public one too"
    elif addr.is_loopback:
        e.state, e.why = "ignored", "a loopback: always bound already"
    elif not _private(addr):
        e.why = "a public address: plain HTTP would carry the key and the cookie in clear (no TLS yet)"
    elif net.network_address.is_unspecified or not (_private(net.network_address) and _private(net[-1])):
        e.why = f"the prefix /{net.prefixlen} reaches public addresses: write the private network's own prefix"
    elif addr.version == 6 and addr.is_link_local:
        e.why = "an IPv6 link-local address: a browser can't open one (it needs its interface); list the link's own address"
    else:
        e.state, e.fixed = "waiting", False
    return e


def entries(cfg: dict) -> list[Entry]:
    """[web] mesh and lan as the buddy started with them, each parsed; an address listed twice is refused the
    second time."""
    web = cfg.get("web") if isinstance(cfg.get("web"), dict) else {}
    out, seen = [], set()
    for kind in KINDS:
        got = web.get(kind)
        if got is None:
            continue
        if not isinstance(got, list):
            out.append(Entry(kind, repr(got), why=f'[web] {kind} is a list: {kind} = ["192.0.2.7/24"]'))
            continue
        for raw in got:
            e = parse(kind, raw)
            if e.addr is not None and e.state != "ignored":
                if e.addr in seen:
                    e.state, e.fixed, e.why = "refused", True, "listed twice: one entry per address"
                seen.add(e.addr)
            out.append(e)
    return out


def closed(login_off: bool, slots: bool) -> str:
    """Why no listed address may serve right now, or "" (the moment's refusals, fail closed)."""
    if login_off:  # the owner's choice (2026-12-14: "complete disable the auth"): every listed address serves with
        return ""  # no key, still only to clients inside its prefix, with its own Host name (gate())
    if not slots:
        return "no key slot: nothing could log in, so nothing listens (buddy auth new --append <name>)"
    return ""


def gate(entry: Entry, client: str, host_header: str, why_closed: str) -> tuple[int, str] | None:
    """A connection that arrived on a listed address: None to go on (to the key slot), else (code, why)."""
    if why_closed:
        return 403, why_closed
    try:
        ip = ipaddress.ip_address(client.split("%")[0])
    except ValueError:
        return 403, "not from here"
    if getattr(ip, "ipv4_mapped", None):
        ip = ip.ipv4_mapped
    if ip.version != entry.net.version or ip not in entry.net or not _private(ip):
        return 403, "not from here"  # the prefix is not told to whoever is outside it
    from . import webauth
    h = webauth.host_of(host_header)
    try:
        same = ipaddress.ip_address(h[1:-1] if h.startswith("[") and h.endswith("]") else h) == entry.addr
    except ValueError:
        same = False
    if not same:
        return 421, f"use http://{entry.host}:<port>/ (this address answers its own name only)"
    return None


class _Server(ThreadingHTTPServer):
    """One listed address. No reverse-DNS lookup at bind (HTTPServer's getfqdn could hang the start on a
    network without DNS); v6 only on a v6 socket; on Windows, SO_EXCLUSIVEADDRUSE, so no other program can bind
    the same address and port beside it (SO_REUSEADDR there would let one)."""
    allow_reuse_address = sys.platform != "win32"

    def __init__(self, entry: Entry, port: int, handler):
        self.entry = entry
        self.address_family = socket.AF_INET6 if entry.addr.version == 6 else socket.AF_INET
        where = (str(entry.addr), port, 0, 0) if entry.addr.version == 6 else (str(entry.addr), port)
        super().__init__(where, handler)

    def server_bind(self):
        if self.address_family == socket.AF_INET6:
            self.socket.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 1)
        if sys.platform == "win32" and hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = str(self.entry.addr), self.server_address[1]


class Listen:
    """The listed addresses of one workbench: bound when they may be and are here, checked again every RETRY
    seconds (a late address, a port freed, a slot added, the login turned on or off)."""

    def __init__(self, items: list[Entry], port: int, handler, why_closed, tell=None, make=_Server):
        self.items, self.port, self.handler, self.why_closed = items, port, handler, why_closed
        self.tell = tell  # a note to the owner's chats (a late address bound); None: the log only
        self.make = make
        self.stopped = threading.Event()
        self.lock = threading.Lock()
        self.thread = None

    def start(self) -> None:
        for e in self.items:
            if e.fixed:
                (log.info if e.state == "ignored" else log.warning)("web workbench: %s %s: %s", e.state, e.name(), e.why)
        self.tick(first=True)
        if any(not e.fixed for e in self.items):
            self.thread = threading.Thread(target=self._loop, name="web-listen", daemon=True)
            self.thread.start()

    def _loop(self) -> None:
        while not self.stopped.wait(RETRY):
            try:
                self.tick()
            except Exception:  # noqa: BLE001 - the retry must never die; the next tick tries again
                log.exception("web workbench: checking the listed addresses failed")

    def tick(self, first: bool = False) -> None:
        with self.lock:
            why = self.why_closed()
            for e in self.items:
                if e.fixed or self.stopped.is_set():
                    continue
                if why:
                    if e.server:
                        self._close(e)
                        log.warning("web workbench: off %s: %s", e.name(), why)
                    if (e.state, e.why) != ("refused", why) and first:
                        log.warning("web workbench: not on %s: %s", e.name(), why)
                    e.state, e.why = "refused", why
                    continue
                if e.server:
                    continue
                self._bind(e, first)

    def _bind(self, e: Entry, first: bool) -> None:
        was = e.state
        try:
            srv = self.make(e, self.port, self.handler)
        except OSError as x:
            e.state = "taken" if x.errno == errno.EADDRINUSE else "waiting"
            e.why = (f"another program holds {e.host}:{self.port}" if e.state == "taken" else
                     "the address is not on this machine yet" if x.errno == errno.EADDRNOTAVAIL else
                     (x.strerror or str(x))) + f": tried again every {int(RETRY)} s"
            if first or e.state != was:
                log.warning("web workbench: not on %s: %s", e.name(), e.why)
            return
        e.server, e.state, e.why = srv, "bound", ""
        threading.Thread(target=srv.serve_forever, name=f"web-{e.kind}", daemon=True).start()
        log.info("web workbench on http://%s:%d (%s, from %s)", e.host, self.port, e.kind, e.net)
        if not first and self.tell:
            from .text import t
            self.tell(t("web.listen_late", addr=f"{e.host}:{self.port}", kind=e.kind))

    def _close(self, e: Entry) -> None:
        srv, e.server = e.server, None
        srv.shutdown()
        srv.server_close()

    def stop(self) -> None:
        self.stopped.set()
        with self.lock:
            for e in self.items:
                if e.server:
                    self._close(e)

    def rows(self) -> list[dict]:
        return [e.row() for e in self.items]

    def warn(self) -> list[str]:
        """health's warn words: one per state that isn't bound (no address: the short health is public)."""
        return sorted({f"listen_{e.state}" for e in self.items if e.state not in ("bound", "ignored")})

    def not_bound(self) -> list[Entry]:
        return [e for e in self.items if e.state not in ("bound", "ignored")]


def doctor_rows(cfg: dict, login_off: bool, slots: bool) -> list[tuple]:
    """`buddy doctor`: one row per listed entry: refused (why), not here now (a test bind on a free port), or ok."""
    rows = []
    why = closed(login_off, slots)
    for e in entries(cfg):
        if e.state == "ignored":
            rows.append((None, f"web {e.name()}: ignored, {e.why}", f"remove it from [web] {e.kind}"))
        elif e.fixed:
            rows.append((None, f"web {e.name()}: refused: {e.why}", f"fix or remove it in [web] {e.kind}"))
        elif why:
            rows.append((None, f"web {e.name()}: refused now: {why}", ""))
        else:
            try:
                srv = socket.socket(socket.AF_INET6 if e.addr.version == 6 else socket.AF_INET)
                try:
                    srv.bind((str(e.addr), 0))
                finally:
                    srv.close()
                here = True
            except OSError:
                here = False
            rows.append((True if here else None,
                         f"web {e.name()}: " + ("the workbench answers clients in " + str(e.net)
                                                + (" (not encrypted: a plain link)" if e.kind == "lan" else "")
                                                if here else "the address is not on this machine now: the buddy "
                                                "waits for it and binds it when it appears"),
                         "" if here else "bring the link up (the mesh, the interface); nothing to restart"))
    return rows
