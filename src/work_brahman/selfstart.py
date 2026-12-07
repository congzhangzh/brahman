"""How the buddy starts a piece of itself in a new process, from a Python install or a one-file build.

From a Python install, sys.executable is a Python: a launcher runs as `python -I -X utf8 <launcher>.py <args>`
and the buddy as `python -X utf8 -m work_brahman.cli <args>`. In a one-file build (PyInstaller, sys.frozen)
sys.executable is the buddy itself, which refuses Python's flags (exit 2), and the launchers are no files there
(the build's --collect-data leaves .py files out). So there:

- launcher(module, *args) → `buddy _launch <module> <args>`: cli.main hands that to launch() before anything
  else, which imports the launcher by name (so the build bundles it) and runs its main().
- buddy(*args) → `buddy <args>`: the buddy is its own command.

Before this, a one-file build gave no chat replies on Linux with a systemd user manager (procs' units), ran no
scheduled job, duty or family, started no live long story, and could not install the work space (20261207.1's
executables; the privacy marker had the same cause and was fixed in 20261207.2).
"""

from __future__ import annotations

import sys
from pathlib import Path

LAUNCH = "_launch"  # the hidden first argument: `buddy _launch <module> <args>`
LAUNCHERS = ("unitexec", "longexec")  # procs' unit launcher, a live long story's launcher


def frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def launcher(module: str, *args) -> list[str]:
    """The command that runs work_brahman.<module>.main(*args) in a new process."""
    if module not in LAUNCHERS:
        raise ValueError(f"no launcher {module!r} (one of {', '.join(LAUNCHERS)})")
    if frozen():
        return [sys.executable, LAUNCH, module, *map(str, args)]
    # UTF-8 mode (-I ignores PYTHONUTF8); -I: a launcher is standalone, no package imports, nothing from the cwd
    return [sys.executable, "-I", "-X", "utf8", str(Path(__file__).with_name(f"{module}.py")), *map(str, args)]


def buddy(*args) -> list[str]:
    """The command that runs `buddy <args>` in a new process."""
    if frozen():
        return [sys.executable, *map(str, args)]
    return [sys.executable, "-X", "utf8", "-m", "work_brahman.cli", *map(str, args)]


def launch(args: list[str]) -> int:
    """`buddy _launch <module> <args>`: run that launcher's main() in this process."""
    module, rest = (args[0], args[1:]) if args else ("", [])
    if module == "unitexec":
        from . import unitexec as m
    elif module == "longexec":
        from . import longexec as m
    else:
        print(f"buddy {LAUNCH}: no launcher {module!r} (one of {', '.join(LAUNCHERS)})", file=sys.stderr)
        return 2
    return m.main(*rest)
