# brahman-buddy 20261224.1

A personal work buddy: Telegram, Lark and Feishu chats driving Claude Code, with scheduled
jobs, short stories (one card per piece of pipeline-bound work) and long stories (an agent
session followed from the phone).

## Install

| You have | Take | Then |
|---|---|---|
| [uv](https://docs.astral.sh/uv/) | PyPI | `uv tool install brahman-buddy`, later `uv tool upgrade brahman-buddy` (or the wheel here: `uv tool install ./brahman_buddy-20261224.1-py3-none-any.whl`); in the first minutes after a release add `--refresh`, since uv keeps PyPI's list of versions for a while |
| nothing, Linux | `buddy-linux-x86_64` (x86-64) or `buddy-linux-arm64` (ARM64) | `chmod +x` it, then run it |
| Linux on RISC-V 64 | PyPI, with uv | `apt install gcc libc6-dev` (one dependency is compiled), then `uv tool install brahman-buddy`; tried under emulation only, and Claude Code has no riscv64 build, so no agent runs there |
| nothing, Windows | `buddy-windows-x64.exe` (x64) or `buddy-windows-arm64.exe` (ARM64) | run it from a terminal |
| nothing, macOS | `buddy-macos-arm64` (Apple silicon) or `buddy-macos-x86_64` (Intel) | `chmod +x` it; the first run may need System Settings → Privacy & Security → Open Anyway (it is not notarized) |
| a closed or strict network | `brahman-workbench-20261224.1-<platform>` (.tar.gz, or .zip on Windows): the buddy and pys, everything inside | unpack, then `./install.sh` (or `install.ps1`); nothing is downloaded |

Every way needs Claude Code too, installed and logged in. Then: `buddy init`, `buddy service
install --enable`, write to your bot, `buddy allow <the id it tells you>`, `buddy doctor`.

## What is new

- **Check for updates and install one from the page**: the What's new tab has an Updates card with "Check for updates",
  what is new, "Update now", "Later", and one step back to the version that ran before. "Look for updates
  automatically" is off unless you turn it on; then the buddy looks once a day, puts a quiet mark on the tab, and
  never installs by itself. No update check happens unless you turn it on or press the button; the look is a plain
  read of PyPI (and of GitHub for the notes), which see your internet address and nothing else.
- **Only a file our own release workflow signed is installed**: its SHA-256 and its PyPI attestation are checked before
  anything is replaced. If the new version does not answer within a minute, the old one comes back by itself.
- **`buddy update`** does the same in a terminal: `--check`, `--back`, `--auto-check on|off`; it asks once (`--yes`: not).
  A buddy installed by `uv tool install` updates itself on Linux and macOS; for pip, pipx, a standalone file, the
  offline bundle and Windows it shows what to run, and touches nothing.
- **The buddy uses much less processor time** with many stories: a story, a chat and a session are read again only when
  their file changed, and the team card asks for the windows once instead of once per team.
- **Linux on RISC-V 64**: `uv tool install brahman-buddy` is now tried there for each release, under emulation. It
  needs a C compiler (one dependency is built during the install), and Claude Code has no riscv64 build yet, so
  the buddy cannot run an agent on such a machine: short stories work, answers from Claude do not.

## How it was checked

Each executable was built and then used on its own operating system by this release's
workflow (help, init, allow, doctor, a short story, the service, the status), before the
release was published. `SHA256SUMS` lists every file.
