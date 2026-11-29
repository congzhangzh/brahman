# brahman-buddy 20261129.1

A personal work buddy: Telegram, Lark and Feishu chats driving Claude Code, with scheduled
jobs, short stories (one card per piece of pipeline-bound work) and long stories (an agent
session followed from the phone).

## Install

| You have | Take | Then |
|---|---|---|
| [uv](https://docs.astral.sh/uv/) | PyPI | `uv tool install brahman-buddy`, later `uv tool upgrade brahman-buddy` (or the wheel here: `uv tool install ./brahman_buddy-20261129.1-py3-none-any.whl`); in the first minutes after a release add `--refresh`, since uv keeps PyPI's list of versions for a while |
| nothing, Linux | `buddy-linux-x86_64` (x86-64) or `buddy-linux-arm64` (ARM64) | `chmod +x` it, then run it |
| nothing, Windows | `buddy-windows-x64.exe` (x64) or `buddy-windows-arm64.exe` (ARM64) | run it from a terminal |
| nothing, macOS | `buddy-macos-arm64` (Apple silicon) or `buddy-macos-x86_64` (Intel) | `chmod +x` it; the first run may need System Settings → Privacy & Security → Open Anyway (it is not notarized) |
| a closed or strict network | `brahman-workbench-20261129.1-<platform>` (.tar.gz, or .zip on Windows): the buddy and pys, everything inside | unpack, then `./install.sh` (or `install.ps1`); nothing is downloaded |

Every way needs Claude Code too, installed and logged in. Then: `buddy init`, `buddy service
install --enable`, write to your bot, `buddy allow <the id it tells you>`, `buddy doctor`.

## What is new

## 20261129.1

- **Parallel steps in a short story, the fan-out** (the owner, 2026-11-27: "parallel work like porting to
  Windows/Linux/Mac is so common"): `--mark "port ‖ linux, mac, win"` (or `||`) starts 2-9 branches at once, each
  with its own status, note, time and session; `buddy short mark N port --branch mac`. The step is done once every
  branch is settled, and the card sums them up (`✅ 2 · ❌ 1`); a ◀ on each open branch; a branch with waits of its
  own is a child story (`--parent N:port:mac`). The rules file `buddy setup` installs says it in one line.
  - **Across machines:** `--mark "port ‖ linux@linux, mac@mac"` gives each branch its own owner machine; only the
    owner writes its branch, and every machine shows the same card, whatever order the events arrive in.
  - **Lanes:** each branch is a bar named `port ‖ mac` in its own session's lane, under a `‖` row with ⑂ where the
    branches split and ⑃ once every branch is settled.
  - **The team card:** a member working on a branch shows it while it is open, `#N ▶ port:mac`.
- **`buddy token` is removed** (the owner, 2026-11-26: "Yes, remove them"): the event stream's device tokens are
  gone, so a script that runs `buddy token` now fails. A native client (the shell's notifications) reads
  `GET /api/events` with its own key slot's secret instead (`buddy auth new --append <name>`). A leftover
  `device-tokens.json` is read by nothing, and `buddy doctor` says to remove it.
- **Fixed: a story shared between machines could show two different cards.** Each step is now folded in its owner's
  order, not in the order its events arrived, so a replay after being away gives every machine the same card.

## How it was checked

Each executable was built and then used on its own operating system by this release's
workflow (help, init, allow, doctor, a short story, the service, the status), before the
release was published. `SHA256SUMS` lists every file.
