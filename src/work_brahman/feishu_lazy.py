"""The Lark/Feishu channel without Lark's SDK until a call needs it.

Importing `lark_oapi` loads about 10,800 modules: 3.3 s on this machine (2026-11-14, cProfile),
paid by every `buddy-short` command, mark and tool hook, since cli built the channel up front. Most
of them never talk to Lark: with [notify] off for Lark and Feishu (the default) a card is kept back
before any call. So the channel answers what needs no SDK itself (name, prefix, owns) and builds
the real Feishu (feishu.py) on the first attribute that needs it.

The file of refused thread replies lives here too, for the same reason: `buddy doctor` reads it, and
importing it from feishu.py loaded the whole SDK for one small JSON file (2026-12-05: 17 of doctor
--offline's 18 s here; 181 s under Wine at a load of 18, over the Wine test's 120 s).
"""

from __future__ import annotations

import json
from collections.abc import Callable

KIT_LINE = "Loading the Feishu/Lark kit (the first time on Windows can take a minute)…"
say_loading: Callable[[str], None] | None = None  # set by buddy serve: KIT_LINE before the slow first load
_said = False


def loading_kit() -> None:
    """Call before a load of Lark's whole SDK: says KIT_LINE once, when this process asked for it
    (buddy serve) and the SDK isn't loaded yet, so a slow first load (a minute or more on Windows
    with Defender scanning a one-file unpack) never looks like a hang (2026-12-07)."""
    global _said
    import sys
    if say_loading is None or _said or "lark_oapi" in sys.modules:
        return
    _said = True
    say_loading(KIT_LINE)


def _threads_file():
    from pathlib import Path
    import os
    return Path(os.environ.get("XDG_STATE_HOME", "~/.local/state")).expanduser() / "work_brahman" / "threads.json"


def threads_refused(app_id: str, name: str, code) -> None:
    """Keep that this app's thread replies were refused, and with which code (doctor reads it)."""
    import time
    f = _threads_file()
    try:
        data = json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    if app_id in data:
        return
    data[app_id] = {"app": name, "code": code, "at": time.strftime("%Y-%m-%d %H:%M")}
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(data, indent=1), encoding="utf-8")


def threads_refusals() -> dict:
    try:
        return json.loads(_threads_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


class LazyFeishu:
    def __init__(self, app_id: str, app_secret: str, domain: str = "feishu", prefix: str = ""):
        object.__setattr__(self, "_args", (app_id, app_secret, domain, prefix))
        object.__setattr__(self, "_real", None)
        object.__setattr__(self, "name", "feishu" if domain == "feishu" else "lark")
        object.__setattr__(self, "prefix", prefix)
        object.__setattr__(self, "counter", None)

    def owns(self, chat: str) -> bool:  # the same rule as Feishu.owns
        return chat.startswith(self.prefix + "oc_")

    @property
    def loaded(self) -> bool:
        return self._real is not None

    def _get(self):
        if self._real is None:
            loading_kit()
            from .feishu import Feishu
            app_id, secret, domain, prefix = self._args
            real = Feishu(app_id, secret, domain, prefix=prefix)
            real.counter = self.counter
            object.__setattr__(self, "_real", real)
        return self._real

    def __setattr__(self, key, value):  # counter (cli._quiet) and anything set later reach the real one too
        object.__setattr__(self, key, value)
        if self._real is not None:
            setattr(self._real, key, value)

    def __getattr__(self, key):  # only for what this class doesn't have: the SDK's calls
        if key.startswith("__"):
            raise AttributeError(key)
        return getattr(self._get(), key)
