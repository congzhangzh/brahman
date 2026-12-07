"""Make the Feishu/Lark app by scanning a QR code, instead of clicking through the developer
console (optional: `buddy init` still takes an App ID and Secret typed in; the owner,
2026-11-12: "build feishu part first, but it's optional").

Underneath it is the Lark SDK's app registration (lark_oapi.scene.registration.register_app),
an OAuth 2.0 Device Authorization Grant (RFC 8628) against accounts.feishu.cn
/oauth/v1/app/registration: `begin` gives a device code and a link; the owner opens the link (or
scans it as a QR code) in Feishu/Lark and confirms; the SDK polls until the App ID and Secret
come back, with the owner's open_id. A Lark tenant switches to accounts.larksuite.com by itself
(tenant_brand), so one scan serves both. `addons` asks for what the buddy needs (install.SCOPES,
the message event, the card callback) at creation; whether the platform grants them at once or
only requests them, and whether events come set to the long connection, a real run tells:
`buddy doctor` checks the scopes afterwards.

The QR code is drawn in the terminal by `segno` (a dependency since 2026-11-13, the owner: "no QR
code drawn, segno needs to be a dependency"); the link is printed under it too, to open instead.

Only the registration module is loaded, not the whole SDK (2026-12-07): `import lark_oapi` runs the
package's __init__, which loads about 11,000 modules (8.65 s on the Linux host; a minute or more on
Windows with Defender scanning every file of a one-file unpack), and the QR step printed nothing
meanwhile, so it looked frozen. registration() loads the two parent packages without running their
__init__ (a module made from the spec, never executed), then the registration module itself: 4
modules, 0.19 s. If that fails (a future SDK that needs its package's __init__), it says so in a
line and loads the whole kit, the old way.
"""

from __future__ import annotations

from collections.abc import Callable

from .feishu_lazy import KIT_LINE  # the same line as buddy serve's (a light module: no SDK)

NAME = "brahman buddy"
DESC = "A personal buddy: chats, short and long stories (work_brahman)"
EVENTS = ["im.message.receive_v1"]  # messages reach the buddy (feishu.py listen)
CALLBACKS = ["card.action.trigger"]  # button presses: asks, ■ Stop
ACCOUNTS = {"feishu": "https://accounts.feishu.cn", "lark": "https://accounts.larksuite.com"}


def addons(scopes: list[str]) -> dict:
    return {"scopes": {"tenant": list(scopes)}, "events": {"items": {"tenant": list(EVENTS)}},
            "callbacks": {"items": list(CALLBACKS)}}


REGISTRATION = "lark_oapi.scene.registration"


def _narrow():
    """lark_oapi.scene.registration without running lark_oapi's __init__ (see the module's doc).
    sys.modules is left as it was: the stand-in parents must never be found by a later
    `import lark_oapi`, which would get an empty package."""
    import importlib
    import importlib.util
    import sys
    if "lark_oapi" in sys.modules:  # the whole kit is loaded already: nothing to save
        return importlib.import_module(REGISTRATION)
    before = set(sys.modules)
    try:
        for parent in ("lark_oapi", "lark_oapi.scene"):
            spec = importlib.util.find_spec(parent)  # lark_oapi.scene's: through the stand-in above it
            if spec is None or spec.submodule_search_locations is None:
                raise ImportError(f"no package {parent}")
            sys.modules[parent] = importlib.util.module_from_spec(spec)  # its __init__ never runs
        return importlib.import_module(REGISTRATION)
    finally:
        for name in set(sys.modules) - before:
            if name == "lark_oapi" or name.startswith("lark_oapi."):
                del sys.modules[name]


def registration(out: Callable[[str], None] = print):
    """The SDK's registration module, fast (_narrow); if that fails, the whole kit, after a line
    that says why this can take a while (never silent)."""
    try:
        return _narrow()
    except Exception:  # noqa: BLE001 - the full import below is the fallback
        out(KIT_LINE)
        import lark_oapi.scene.registration as full  # also what PyInstaller follows to bundle the module
        return full


OPEN = {"feishu": "https://open.feishu.cn", "lark": "https://open.larksuite.com"}


def encode_addons(addons: dict) -> str:
    """JSON -> gzip -> base64url without padding: the launcher page's form (as lark_oapi's
    registration and the official lark-cli encode it)."""
    import base64
    import gzip
    import json
    raw = json.dumps(addons, ensure_ascii=False, separators=(",", ":")).encode()
    return base64.urlsafe_b64encode(gzip.compress(raw, mtime=0)).decode().rstrip("=")


def enable_url(domain: str, app_id: str, scopes: list[str] = (), events: list[str] = (),
               callbacks: list[str] = ()) -> str:
    """The scan-to-enable link for an app that exists already (the owner, 2026-11-12: "choose a
    ready-to-use bot and check its permissions, as the Feishu CLI supports"): the developer
    console opens on that app with only these scopes, events and callbacks to turn on. The
    contract is the official lark-cli's (cmd/event/console_url.go): {open}/page/launcher?
    clientID=<app>&addons=<encoded>, clientID in camelCase, tenant and user always arrays."""
    import urllib.parse
    addons = {}
    if scopes:
        addons["scopes"] = {"tenant": list(scopes), "user": []}
    if events:
        addons["events"] = {"items": {"tenant": list(events), "user": []}}
    if callbacks:
        addons["callbacks"] = {"items": list(callbacks)}
    q = {"clientID": app_id} | ({"addons": encode_addons(addons)} if addons else {})
    return f"{OPEN[domain]}/page/launcher?{urllib.parse.urlencode(q)}"


def qr_text(url: str) -> str:
    """The link as a QR code for a terminal, or "" when segno can't draw it (an env without it)."""
    try:
        import segno
    except ImportError:
        return ""
    import io
    out = io.StringIO()
    try:
        segno.make(url, error="l").terminal(out=out, compact=True)
    except Exception:  # an older segno: the link alone still works
        return ""
    return out.getvalue()


def scan(brand: str, scopes: list[str], out: Callable[[str], None] = print,
         register=None) -> dict:
    """Show the QR code, wait for the owner's scan, return {app_id, secret, domain, open_id}.
    brand: "feishu" or "lark", where to start (a Lark tenant is switched to by itself). Raises
    RuntimeError with what to do when it is refused, expires or fails."""
    reg = registration(out)
    register = register or reg.register_app
    AppAccessDeniedError, AppExpiredError, RegisterAppError = (  # the classes register_app itself raises
        reg.AppAccessDeniedError, reg.AppExpiredError, reg.RegisterAppError)

    def on_qr(info: dict) -> None:
        minutes = max(1, int(info.get("expire_in", 600)) // 60)
        drawn = qr_text(info["url"])
        out((drawn + "\n" if drawn else "") + f"Scan it with {brand.capitalize()} (or open the link and "
            f"confirm), within {minutes} minutes:\n  {info['url']}")
        if not drawn:
            out("  (no QR code drawn: this environment lacks segno; open the link on this machine)")

    def on_status(info: dict) -> None:
        if info.get("status") == "domain_switched":
            out("a Lark tenant: going on with Lark (open.larksuite.com)")

    try:
        got = register(on_qr, on_status_change=on_status, source="brahman-buddy",
                       domain=ACCOUNTS["lark" if brand == "lark" else "feishu"], lark_domain=ACCOUNTS["lark"],
                       app_preset={"name": NAME, "desc": DESC}, addons=addons(scopes))
    except AppAccessDeniedError as e:
        raise RuntimeError(f"refused in {brand.capitalize()} ({e}); type the App ID and Secret instead") from e
    except AppExpiredError as e:
        raise RuntimeError("the QR code expired before it was confirmed; run it again") from e
    except RegisterAppError as e:
        raise RuntimeError(f"the app could not be made this way ({e}); type the App ID and Secret instead") from e
    except OSError as e:  # requests' errors are OSErrors: no network, a proxy, a timeout (a traceback before)
        raise RuntimeError(f"could not reach {brand.capitalize()} to make the app ({e.__class__.__name__}: {e}); "
                           "check the network, or type the App ID and Secret instead") from e
    user = got.get("user_info") or {}
    return {"app_id": got["client_id"], "secret": got["client_secret"],
            "domain": "lark" if user.get("tenant_brand") == "lark" else ("lark" if brand == "lark" else "feishu"),
            "open_id": user.get("open_id", "")}
