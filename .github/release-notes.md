# brahman-buddy 20261207.3

A personal work buddy: Telegram, Lark and Feishu chats driving Claude Code, with scheduled
jobs, short stories (one card per piece of pipeline-bound work) and long stories (an agent
session followed from the phone).

## Install

| You have | Take | Then |
|---|---|---|
| [uv](https://docs.astral.sh/uv/) | PyPI | `uv tool install brahman-buddy`, later `uv tool upgrade brahman-buddy` (or the wheel here: `uv tool install ./brahman_buddy-20261207.3-py3-none-any.whl`); in the first minutes after a release add `--refresh`, since uv keeps PyPI's list of versions for a while |
| nothing, Linux | `buddy-linux-x86_64` (x86-64) or `buddy-linux-arm64` (ARM64) | `chmod +x` it, then run it |
| nothing, Windows | `buddy-windows-x64.exe` (x64) or `buddy-windows-arm64.exe` (ARM64) | run it from a terminal |
| nothing, macOS | `buddy-macos-arm64` (Apple silicon) or `buddy-macos-x86_64` (Intel) | `chmod +x` it; the first run may need System Settings → Privacy & Security → Open Anyway (it is not notarized) |
| a closed or strict network | `brahman-workbench-20261207.3-<platform>` (.tar.gz, or .zip on Windows): the buddy and pys, everything inside | unpack, then `./install.sh` (or `install.ps1`); nothing is downloaded |

Every way needs Claude Code too, installed and logged in. Then: `buddy init`, `buddy service
install --enable`, write to your bot, `buddy allow <the id it tells you>`, `buddy doctor`.

## What is new

- **Chat replies from the Linux executable running as a service**: with a systemd user manager, the buddy runs
  every child (each chat turn of Claude or Codex, each job) as a unit, and in the standalone executable that unit
  could not start, so no chat got an answer. It starts now.
- **Scheduled jobs, duties and families in the standalone executables**: on every system, a job's schedule or
  "run now" started a command the executable refused, so nothing scheduled ran. The executable now starts itself.
- **Live long stories in the standalone executables**: a long story's live session never started there (the same
  cause). It starts now.
- **Remote setup from the standalone executables**: `buddy setup --remote install work` ran a command the executable
  refused, and the line for a device's ssh key named a folder that exists only while the executable runs. Both name the
  executable itself now.
- **A chief on a team card is a chief**: `buddy team join … --role chief` puts the owner's chief of staff on a
  team's card under its own role, after the others; before, the role was refused and a chief could only join as a
  comp.
- **The chief can carry the owner's go**: with the owner's standing word, its yes counts as theirs (making private
  things public, deletions and security still go to the owner).

## How it was checked

Each executable was built and then used on its own operating system by this release's
workflow (help, init, allow, doctor, a short story, the service, the status), before the
release was published. `SHA256SUMS` lists every file.
