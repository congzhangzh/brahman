# brahman-buddy 20261224.2

A personal work buddy: Telegram, Lark and Feishu chats driving Claude Code, with scheduled
jobs, short stories (one card per piece of pipeline-bound work) and long stories (an agent
session followed from the phone).

## Install

| You have | Take | Then |
|---|---|---|
| [uv](https://docs.astral.sh/uv/) | PyPI | `uv tool install brahman-buddy`, later `uv tool upgrade brahman-buddy` (or the wheel here: `uv tool install ./brahman_buddy-20261224.2-py3-none-any.whl`); in the first minutes after a release add `--refresh`, since uv keeps PyPI's list of versions for a while |
| nothing, Linux | `buddy-linux-x86_64` (x86-64) or `buddy-linux-arm64` (ARM64) | `chmod +x` it, then run it |
| Linux on RISC-V 64 | PyPI, with uv | `apt install gcc libc6-dev` (one dependency is compiled), then `uv tool install brahman-buddy`; tried under emulation only, and Claude Code has no riscv64 build, so no agent runs there |
| nothing, Windows | `buddy-windows-x64.exe` (x64) or `buddy-windows-arm64.exe` (ARM64) | run it from a terminal |
| nothing, macOS | `buddy-macos-arm64` (Apple silicon) or `buddy-macos-x86_64` (Intel) | `chmod +x` it; the first run may need System Settings → Privacy & Security → Open Anyway (it is not notarized) |
| a closed or strict network | `brahman-workbench-20261224.2-<platform>` (.tar.gz, or .zip on Windows): the buddy and pys, everything inside | unpack, then `./install.sh` (or `install.ps1`); nothing is downloaded |

Every way needs Claude Code too, installed and logged in. Then: `buddy init`, `buddy service
install --enable`, write to your bot, `buddy allow <the id it tells you>`, `buddy doctor`.

## What is new

- **An update gets through on a slow or broken line**: a download that was cut off goes on where it stopped, and all of
  it is fetched while the buddy works on. Only then is the old version replaced, offline, in a second. In a terminal
  Ctrl+C stops `buddy update` as long as nothing is changed. (Seen on a real Mac at 6 KB/s, where it had given up.) This
  helps from the next update on: the one to this version is still done by the version you have.
- **The page no longer stalls for some seconds once a minute** when there are many run records: a finished day's records
  are read once, not all of them every minute.
- **A standing yes for a team's releases** (the rel-mode skill): the owner types `/rel-mode go` in the window of a team's
  release manager, or says it in their own words, and that team publishes each next release by itself once every Linux
  check and the privacy scan are green. It is recorded only when a person typed it in that very session, it is a note
  and not a permission, and it never covers deleting, security or making something private public. `go off` ends it.

## How it was checked

Each executable was built and then used on its own operating system by this release's
workflow (help, init, allow, doctor, a short story, the service, the status), before the
release was published. `SHA256SUMS` lists every file.
