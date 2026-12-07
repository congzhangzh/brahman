# brahman-buddy 20261207.2

A personal work buddy: Telegram, Lark and Feishu chats driving Claude Code, with scheduled
jobs, short stories (one card per piece of pipeline-bound work) and long stories (an agent
session followed from the phone).

## Install

| You have | Take | Then |
|---|---|---|
| [uv](https://docs.astral.sh/uv/) | PyPI | `uv tool install brahman-buddy`, later `uv tool upgrade brahman-buddy` (or the wheel here: `uv tool install ./brahman_buddy-20261207.2-py3-none-any.whl`); in the first minutes after a release add `--refresh`, since uv keeps PyPI's list of versions for a while |
| nothing, Linux | `buddy-linux-x86_64` (x86-64) or `buddy-linux-arm64` (ARM64) | `chmod +x` it, then run it |
| nothing, Windows | `buddy-windows-x64.exe` (x64) or `buddy-windows-arm64.exe` (ARM64) | run it from a terminal |
| nothing, macOS | `buddy-macos-arm64` (Apple silicon) or `buddy-macos-x86_64` (Intel) | `chmod +x` it; the first run may need System Settings → Privacy & Security → Open Anyway (it is not notarized) |
| a closed or strict network | `brahman-workbench-20261207.2-<platform>` (.tar.gz, or .zip on Windows): the buddy and pys, everything inside | unpack, then `./install.sh` (or `install.ps1`); nothing is downloaded |

Every way needs Claude Code too, installed and logged in. Then: `buddy init`, `buddy service
install --enable`, write to your bot, `buddy allow <the id it tells you>`, `buddy doctor`.

## What is new

- **Before you upgrade:** with no view mode set, the buddy now shows public stories only, on the page and in the chats.
  To keep seeing private stories as before, start it with `--view private` (or `BUDDY_VIEW=private` in its service).
- **The buddy stands on its own**: the shell's installers for the Terminal and the Browser's proxy are found through
  `[shell] checkout` in your `buddy.toml`, or a `brahman-shell` folder beside the buddy's own; a setting that isn't a
  folder is left out and `buddy doctor` says why.
- **Super-private short stories and the server's view mode**: `buddy short start … --super-private` (or
  `buddy short private <n> super-private` for a running one) makes a story that nothing lowers again: no `auto`, no
  marker, no click, no cookie. `buddy serve --view public|private|super-private` (or `BUDDY_VIEW`; the flag wins)
  fixes what every surface shows while it runs: the page, the chat cards, the Lark table, the team card, push and the
  event stream. **Unset means public only**: set `--view private` to keep seeing private stories as before. A story
  above the mode shows nowhere, not even its number; its old cards are edited to one closed line. The page says its
  mode in the header; a browser can narrow it, never widen it. `buddy short show <n>` and `buddy short stop <n>` work
  from the terminal at every level.
- **The keep-warm skill** (`skills/keep-warm/`): keeps idle Claude Code sessions' prompt caches warm by pinging each
  one only when its cache is about to expire, never waking it to work. A script reads `pys-agents --json` and the
  sessions' transcripts and says who is due and when to look again; the agent sends the pings and schedules the next
  check. It needs py-screen, and says so when it isn't there.
- **The rel-mode skill** (`skills/rel-mode/`): a team's release mode, `quick-dev` (the default), `super-quick-dev`
  (brute force: releases in flight overlap, every fix lands in the next one) or `public-release` (the full gate that
  proves trust). `/rel-mode <team> <mode>` records who switched it and when (they own its risk) and tells the team's
  release manager; `/rel-mode [team]` shows the modes.
- **The chief role and the chief-rounds skill** (`skills/chief-rounds/`): the team rule gains `chief`, the owner's
  chief of staff across every team (`buddy-team doc`, "The chief"): it runs only on the owner's word, talks only to the
  teams' POs and RMs, never gives the owner's go, puts what waits on the owner first with how long, and grows by need.
  `/chief-rounds` checks every live team every half hour while the owner is away (stuck members, stalled stories, red
  CI runs, more than one release round per team, books due). The CI repos come from your own
  `~/.config/brahman/chief-ci-repos.txt`; the chief's log goes to `$CHIEF_ROUNDS_DIR` (default
  `~/.local/state/chief-rounds`).
- **The standalone executables marked every story private** (Linux, Windows, macOS): the shipped privacy rules could
  not run inside a one-file build, and a rule that fails counts as private, so with the new public-only default
  `buddy short list`, the page and the chats showed no stories. The executables now run the same rules inside the
  buddy; your own `brahman-privacy-mark` is used as before. `buddy doctor` now runs the privacy marker once and
  says plainly when it fails (every story would be private) or calls even a plain text private.

## How it was checked

Each executable was built and then used on its own operating system by this release's
workflow (help, init, allow, doctor, a short story, the service, the status), before the
release was published. `SHA256SUMS` lists every file.
