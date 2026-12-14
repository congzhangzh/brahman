# brahman-buddy 20261214.2

A personal work buddy: Telegram, Lark and Feishu chats driving Claude Code, with scheduled
jobs, short stories (one card per piece of pipeline-bound work) and long stories (an agent
session followed from the phone).

## Install

| You have | Take | Then |
|---|---|---|
| [uv](https://docs.astral.sh/uv/) | PyPI | `uv tool install brahman-buddy`, later `uv tool upgrade brahman-buddy` (or the wheel here: `uv tool install ./brahman_buddy-20261214.2-py3-none-any.whl`); in the first minutes after a release add `--refresh`, since uv keeps PyPI's list of versions for a while |
| nothing, Linux | `buddy-linux-x86_64` (x86-64) or `buddy-linux-arm64` (ARM64) | `chmod +x` it, then run it |
| nothing, Windows | `buddy-windows-x64.exe` (x64) or `buddy-windows-arm64.exe` (ARM64) | run it from a terminal |
| nothing, macOS | `buddy-macos-arm64` (Apple silicon) or `buddy-macos-x86_64` (Intel) | `chmod +x` it; the first run may need System Settings → Privacy & Security → Open Anyway (it is not notarized) |
| a closed or strict network | `brahman-workbench-20261214.2-<platform>` (.tar.gz, or .zip on Windows): the buddy and pys, everything inside | unpack, then `./install.sh` (or `install.ps1`); nothing is downloaded |

Every way needs Claude Code too, installed and logged in. Then: `buddy init`, `buddy service
install --enable`, write to your bot, `buddy allow <the id it tells you>`, `buddy doctor`.

## What is new

- **One switch turns the workbench's login off**: `login = "off"` under `[web]` in buddy.toml, and the
  workbench, its terminals and the event stream ask for no key slot, from the next request on (no restart).
  Only the exact word `off` does it; anything else, no line, or an unreadable file keeps the login on, the
  default for new installs. The page shows a 🔓 *login off* chip, `buddy doctor` warns (on Windows and macOS any
  program on the machine can then open the workbench), and the Host and X-Buddy checks stay.
- **"Not the owner secret" says where the buddy looks**: the page now names the folder this buddy reads its key
  slots from and the slots in it (names only), and `buddy serve` says the same at start. A key made by
  `buddy auth` under another config folder (another `XDG_CONFIG_HOME`) was the likely cause of a fresh key
  being refused.
- **The workbench on a mesh or LAN address too**: `[web] mesh = ["<address>/<prefix>"]` (an encrypted overlay you
  vouch for) and `[web] lan = [...]` (a plain private link: the page says "this link is not encrypted") bind
  those addresses beside the loopbacks. The prefix says who may connect (403 outside it), the browser must use
  the address itself (421 for any other name), then the key slot as always. Public or unspecified addresses,
  entries without a prefix, and every entry while no key slot exists (with the login on) are refused, with the
  reason in `buddy doctor`, the start note and health's `web.listen`; an address that comes up after the buddy
  is bound when it appears. Restart after changing the lists. With `login = "off"` the listed addresses ask for
  no key either: any machine inside a listed prefix opens the workbench and its terminals (`buddy doctor` says
  so); the prefix and Host checks stay.

(Built first as 20261214.1, stopped before it was published: the login switch now covers the listed addresses too.)

## How it was checked

Each executable was built and then used on its own operating system by this release's
workflow (help, init, allow, doctor, a short story, the service, the status), before the
release was published. `SHA256SUMS` lists every file.
