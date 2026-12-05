# brahman-buddy 20261205.1

A personal work buddy: Telegram, Lark and Feishu chats driving Claude Code, with scheduled
jobs, short stories (one card per piece of pipeline-bound work) and long stories (an agent
session followed from the phone).

## Install

| You have | Take | Then |
|---|---|---|
| [uv](https://docs.astral.sh/uv/) | PyPI | `uv tool install brahman-buddy`, later `uv tool upgrade brahman-buddy` (or the wheel here: `uv tool install ./brahman_buddy-20261205.1-py3-none-any.whl`); in the first minutes after a release add `--refresh`, since uv keeps PyPI's list of versions for a while |
| nothing, Linux | `buddy-linux-x86_64` (x86-64) or `buddy-linux-arm64` (ARM64) | `chmod +x` it, then run it |
| nothing, Windows | `buddy-windows-x64.exe` (x64) or `buddy-windows-arm64.exe` (ARM64) | run it from a terminal |
| nothing, macOS | `buddy-macos-arm64` (Apple silicon) or `buddy-macos-x86_64` (Intel) | `chmod +x` it; the first run may need System Settings → Privacy & Security → Open Anyway (it is not notarized) |
| a closed or strict network | `brahman-workbench-20261205.1-<platform>` (.tar.gz, or .zip on Windows): the buddy and pys, everything inside | unpack, then `./install.sh` (or `install.ps1`); nothing is downloaded |

Every way needs Claude Code too, installed and logged in. Then: `buddy init`, `buddy service
install --enable`, write to your bot, `buddy allow <the id it tells you>`, `buddy doctor`.

## What is new


- **Your own extra spaces.** Spaces beyond the shell's four (the workbench, Remote Desktop, the Terminal, the
  Browser's proxy) are yours to describe: a `[spaces.<name>]` table in your `buddy.toml` (its title, units, port
  and, optionally, its installer as an argument list; see `buddy.example.toml`). `buddy setup --remote` and
  `buddy doctor` use them; an entry that isn't right is left out and `buddy doctor` says why. The buddy itself no
  longer carries another program's services or port.
- **`buddy notify "<title>" --body …`**: any program on this machine hands the buddy one notice, and it goes out like
  any post: the event stream, web push, the Brahman app on the iPhone (the title only), the web chat and the chat
  apps, each as `[notify]` says (off holds it back).
- **`buddy doctor` in a second, not half a minute**: it read one small file (the thread replies Lark or Feishu
  refused) through the module that loads Lark's SDK, about 11,000 modules: most of its time, and minutes on Windows
  under Wine on a busy machine. That file now lives beside the lazy channel, which never loads the SDK; a test keeps
  `doctor --offline` from loading it again.
- **Books kept saved by script**: `buddy team books --due` lists the members whose book is behind their work;
  `buddy team book-tail <name>` drafts what a crashed member's book is missing, for its successor to correct;
  `buddy team book-hook` reminds a member after each compaction (a Claude Code SessionStart hook), and reminders reach
  members through their team's RM. A book saved since the member's last work counts as current: no nagging right
  after a save.
- **The team rule grows** (the rules file `buddy setup` installs):
  - plain tables for the owner, one per role: the PO's product table and the RM's release table, joined on the
    release; every open row says what blocks it, for how long, and how far it is; rows waiting on the owner first;
  - a product owner per product area, like the comps (`buddy team join KIT NAME --role po --area A`): a second po
    with the same area, or with no area, is refused; a po with no area is the team's only po, so give it its area
    first (`buddy team set NAME --area A`). The rel stays one per team;
  - "start" and "resume" are one word for the owner, and the RM or the chief picks the right start point; a book is
    written while its member still runs;
  - other machines over the owner's private mesh: `ssh -n -o BatchMode=yes`, iterate there before a CI round, keep a
    second path open when changing the mesh itself; the machines stay in the owner's own `brahman-team.local.md`.

## How it was checked

Each executable was built and then used on its own operating system by this release's
workflow (help, init, allow, doctor, a short story, the service, the status), before the
release was published. `SHA256SUMS` lists every file.
