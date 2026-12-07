# brahman-buddy 20261207.6

A personal work buddy: Telegram, Lark and Feishu chats driving Claude Code, with scheduled
jobs, short stories (one card per piece of pipeline-bound work) and long stories (an agent
session followed from the phone).

## Install

| You have | Take | Then |
|---|---|---|
| [uv](https://docs.astral.sh/uv/) | PyPI | `uv tool install brahman-buddy`, later `uv tool upgrade brahman-buddy` (or the wheel here: `uv tool install ./brahman_buddy-20261207.6-py3-none-any.whl`); in the first minutes after a release add `--refresh`, since uv keeps PyPI's list of versions for a while |
| nothing, Linux | `buddy-linux-x86_64` (x86-64) or `buddy-linux-arm64` (ARM64) | `chmod +x` it, then run it |
| nothing, Windows | `buddy-windows-x64.exe` (x64) or `buddy-windows-arm64.exe` (ARM64) | run it from a terminal |
| nothing, macOS | `buddy-macos-arm64` (Apple silicon) or `buddy-macos-x86_64` (Intel) | `chmod +x` it; the first run may need System Settings → Privacy & Security → Open Anyway (it is not notarized) |
| a closed or strict network | `brahman-workbench-20261207.6-<platform>` (.tar.gz, or .zip on Windows): the buddy and pys, everything inside | unpack, then `./install.sh` (or `install.ps1`); nothing is downloaded |

Every way needs Claude Code too, installed and logged in. Then: `buddy init`, `buddy service
install --enable`, write to your bot, `buddy allow <the id it tells you>`, `buddy doctor`.

## What is new

(Built first as 20261207.5, which stopped before it was published, at a privacy check on an example
in the code's own text; these changes ship as 20261207.6.)

- **`buddy init` with a Windows workspace**: a folder such as `D:\code\project` broke the settings file it wrote,
  and the buddy could not start. Every setting `init` and `allow` write is now written so it reads back exactly as
  given.
- **The QR step of `buddy init` no longer looks frozen**: scanning a QR code to make the Feishu/Lark app first loaded
  the whole Feishu/Lark kit, which can take a minute or more on Windows, with nothing on the screen. It now loads only
  the small part it needs and shows the QR code at once; if that ever fails, it says it is loading the kit first.
- **`buddy serve` says when it loads the Feishu/Lark kit**: the first start with a Feishu or Lark app could sit
  silent for a minute on Windows while the kit loaded. It now prints a line first, so it never looks hung.
- **The QR step without a network**: when Feishu or Lark could not be reached (no network, a proxy), `buddy init`
  ended with a long error trace. It now says it could not reach them and that you can type the App ID and Secret.

## How it was checked

Each executable was built and then used on its own operating system by this release's
workflow (help, init, allow, doctor, a short story, the service, the status), before the
release was published. `SHA256SUMS` lists every file.
