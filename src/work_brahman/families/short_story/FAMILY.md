---
name: short-story
description: Work that waits on pipelines between its steps (wait on CI, do a step, wait on the next pipeline or build, do another, ..., done; a release is the typical one) reports its progress to the owner's chats as one card per story, edited in place. Use for "tell me when it's done", "report the progress", "track this", and whenever an agent starts such work.
---

# Family: short story

A story is one piece of work that waits on pipelines between its steps: wait on one
pipeline, do a step, wait on another, do the next, and so on until it is done. A release is
the typical one (CI green → push → wait on the build → publish → wait until it is live). The
waits are what the owner would otherwise keep asking about. The executor (a Claude Code
session, a script) does the work; the owner reads one card per story in chat (Lark, and
every linked chat) and does not have to ask "is it done yet?". It is short next to the stories of upstream-mr,
which last weeks: a short story lasts minutes to hours.

## Stages

| # | Stage | Leads | Executes | Where | Done when |
|---|---|---|---|---|---|
| 1 | **Start**: name the work and the marks expected | executor | `buddy short start TITLE --mark M …` → the story's number | chat: a new card | the card is in every linked chat; the number is told to the owner in the session |
| 2 | **Mark**: each milestone as it happens | executor | `buddy short mark N MARK [--status done\|doing\|failed\|skipped] [--note …]` | the same card, changed | the mark shows ✅ / ▶️ / ❌ / ⏭ with its time; a step handed to a subagent is marked by the master with `BUDDY_AGENT=<name>` (`doing` when it gives the step to a subagent, `done` when the subagent's report comes back; a subagent runs inside the same session and window, it is not a pys window of its own), so the Lanes show it one level under the session |
| 3 | **Replan**: more marks turn out to be needed | executor | `buddy short plan N MARK …`, or a mark nobody planned (it is added, marked *not planned*) | the same card | the card shows the new marks |
| 4 | **Note**: something worth knowing that is not a mark | executor | `buddy short note N TEXT` | the card's last lines | — |
| 3a | **Fork**: an if/else or a switch on the way | executor | plan it as a mark: `--mark "CI green? yes \| no=fix, rerun"` (2–4 options after `?`, split by `\|`; up to 3 steps after `=`); then `buddy short mark N "CI green?" --took no`, or mark a step under an option (that option is taken), or let the owner pick: `buddy short ask N --fork "CI green?"` | the card: the options under the fork; the taken one with its steps, the others *not taken*; ◀ **here now** on the mark being done (else the next one to do) | the branch is taken; the main line goes on |
| 3b | **Loop**: the same step a few times, with an index | executor | plan it as a mark: `--mark "soak ×3"` (a count; `x3` too) or `--mark "build × linux, mac, win"` (one round per item), 2–9 rounds; then `buddy short mark N build [--status doing]` marks the current round, `--round K` a round by its index, `--status skipped` (no round) skips the rounds left | the card: the loop with ×N and the current round (`build ×3 · 2/3 · mac`), its rounds on one line under it, ◀ on the current round | every round settled: the loop is done (failed if a round failed) |
| 3c | **Open loop**: a retry or a poll, its count unknown ahead | executor | plan it as `--mark "rerun ×?"`; `buddy short mark N rerun --status failed --note …` ends a try and queues the next, `mark N rerun` is a try that worked, `--status doing` starts one more, `--status skipped` gives up | the card: `rerun ×? · try 3`, then one line per try with its time and note (the last 5), ◀ on the current try | a try worked (done), or given up; never more than 20 tries |
| 3d | **Child story**: a step with waits of its own, done by another session | executor of that step | `buddy short start TITLE --parent N:STEP` (a loop's round: `N:STEP:ITEM` or `N:STEP:K`; a fan-out's branch: `N:STEP:BRANCH`; or with `BUDDY_STORY=N:STEP` in the session's environment); plan it with `--mark "build → child"` | the parent card: one line on the step, `→ #13 · 2/5 · freerdp`; the child card: `↑ part of #N …` | the child ends: the step is done or failed with it. One level only, one child per step (a retry is an open loop); ■ Stop on the parent stops its children; `done` on a parent waits for them (exit 2), `done --failed` asks them to stop |
| 3e | **Fan-out**: parallel work, branches that all run at once (ports to Linux, the Mac, Windows) | the coordinator plans it; each branch's session marks its own | plan it as `--mark "port ‖ linux, mac, win"` (ASCII `port \|\| …`), 2–9 branches; then `buddy short mark N port --branch mac [--status doing\|done\|failed\|skipped]`; without `--branch` it is refused, naming the branches; a branch with waits of its own is a child story, `--parent N:port:mac` | the card: `port ‖ 3 · 1/3`, one line per branch with its session and time, ◀ on every branch still open; once settled, the summary `✅ 2 · ❌ 1` | every branch settled (done, failed or skipped): the step is done, the main line goes on. No join rule: the summary is worked out from the branches when shown, never stored; what to do about a failed branch is the next mark (e.g. a fork) |
| 4a | **Ask**: a question only the owner can answer | executor | `buddy short ask N QUESTION [--option LABEL …] [--wait [--timeout S]]` → `question <id>` | the card: ❓ in its title, the question at the top in bold, one button per option | answered: `check` prints `answer <id>: <text>` once; `wait` exits 0 |
| 5 | **Steer**: stop the work, or tell the executor something | you | **■ Stop** or **💬 Reply** under the card; quote the card; `/short N <text>`, `/short N stop`; ■ STOP asks every running story | the card: "Stop asked", "replies not read yet" | the executor's next `buddy short` call prints it (exit 3 for a stop), or sooner if its session was woken (below) |
| 6 | **Listen**: between steps and while waiting | executor | every `mark`/`plan`/`note`/`ask` prints new replies and answers; while waiting on a pipeline, `buddy short check N` every few minutes; on a question, `buddy short wait N [ID] --timeout S` at a safe point | the session | a reply or answer is acted on; a stop ends the work (stage 7, `--failed`) |
| 7 | **End** | executor | `buddy short done N` or `--failed --note why` | the card turns green or red; its buttons go | the owner has the result |
| 8 | **Read** | you | `/short`, `/short all`, `/short N`; the web workbench, level 1: this family is one workflow, each story one run (pick it: its marks in level 2, its card with 💬 Send and ■ Stop in level 3) | chat, web | — |

## Rules

- **The map keeps its shape; only ◀ moves.** A fork is planned with its options, so the
  owner sees from the start what may come and, at any time, where the work is. It stays
  small on purpose: 2–4 options, up to 3 steps under each, then back to the main line; a
  loop has 2–9 rounds, all planned, so its index says how far it is; an open loop (a retry)
  writes each try on its own line, so no try is written over by the next; nothing nests (no fork
  inside a fork or a loop, no loop inside a fork, nothing inside a fan-out's branch). A loop runs
  its rounds one after another; a fan-out runs its branches together, each with its own ◀ (stage
  3e); a fork's options are taken one of, a fan-out's branches all. Work that needs more is more than one
  short story: link it to the step it does (stage 3d), so the cards point at each other.
  Levels come from links, never from nesting, and only one deep (specs/story-levels.md).
- **Marks are a guide, not a contract.** They may come in any order; one that was never
  planned is added where it happens; the plan can grow (`plan`) while the work goes on. A
  mark can come before the work it names is finished (`--status doing`), and be marked again.
- **One card per story**, changed in place: no stream of notices. A card Lark refuses to
  patch (older than 14 days) is left as it is.
- **The number is the handle**: the session that started the story says it to the owner
  ("short story #12"), so either side can refer to it.
- **Only facts**: a mark says what happened (✅ CI green, ❌ login failed), never a guess;
  the session's own reply carries the reasons.
- **The owner is in the loop, not only watching it.** ■ Stop and 💬 Reply sit under a
  running card. The buddy cannot kill a session it did not start, so both are messages to
  the executor, kept in the story file: its next `buddy short` call prints each reply once,
  and exits with code 3 while a stop is asked. Exit 3 means: stop the work at a safe point
  (don't leave a half-pushed release), then `done N --failed --note "stopped by the owner"`.
- **Waking the session is a nudge on top of that.** `start` records the window of the Claude
  Code session it runs in (`buddy short attach N` for a story already running, from inside
  that session; the last to attach has it), and when a reply, an answer or a stop is unread,
  `buddy serve` types one fixed line there: `short story #N has news from the owner: run
  buddy-short check N`. Never the owner's words. Typing is blind, so it only happens when that
  same `claude` process (pid and start time) holds its terminal's foreground and the screen
  shows an idle, empty input box: not a dialog, not a turn running, not a half-written prompt
  (a ghost suggestion counts as one). Otherwise it tries again every few seconds; each piece of
  news is typed once. The story file stays the path that always works: keep calling `check`
  while waiting. A Codex session gets the line through `codex queue` instead, and only while a
  Codex terminal holds it (its daemon has the thread loaded and a terminal runs in its folder):
  with none, Codex would run the turn unattended. Sessions behind the gate are not woken.
- **The window's title names its stories** (pys), short, `<name> [<job>] <state>` (the owner's
  rule, 2026-11-11, about 24 characters: `rdp-rel-g1 #253 #249 busy`): `start` and `attach` put
  the story numbers after the name, newest first, then the session's work words, then `busy`;
  the work words and older numbers are left out when it would grow too long; `done` takes a
  number out again, and `done --free` makes it `<name> free` once none is left. Only numbers: the card has the titles. It is written with `pys title --owner
  <that claude>`, so pys drops it when the session ends (OSC 2 on a pys without `title`); the
  session's own part is read from its agent title. A title the owner set by hand (C-a ,) still wins.
- **A reply is an instruction from the owner**, as if typed into the session: act on it,
  and say on the card what changed (`note`, or a new mark).
- **Ask on the card, not in the terminal**, when only the owner can decide: he follows the
  work from his phone. `ask` puts the question at the top of the card with a button per
  `--option`; his answer is the first press or the first thing he writes (💬, quoting the
  card, `/short N <text>`). While a question is open, what he writes answers the oldest open
  one instead of going to the executor as a reply. An answer to a question already answered,
  or to a story that ended, is ignored. A story that ends with a question open shows it as
  not answered.
- **A question turns the session's tab red** (pys): `ask` also marks the window it runs in, with
  `#N: <the question>` as the reason (`pys attn ask`; a super-private story shows only its number),
  so at the desk he sees which tab asks. Looking at the tab clears it, as any mark; so does his
  answer (within seconds, `buddy serve`) or the story's end, unless the window has another mark by then.
- **Answers are parseable**: `check`, `mark`, `plan`, `note` and `ask` print each new answer
  once as `answer <id>: <text>` (a newline in it written as `\n`). `wait N [ID]` blocks on one
  question (default the last asked) and exits **0** answered (it prints the answer again if a
  `check` already read it), **3** stop asked, **4** still waiting when `--timeout` runs out
  (`--timeout 0` looks once), **2** no such story or question, or it ended unanswered. It reads
  only the story file, every 2 s. Inside a tool call with a time limit, pass `--timeout`
  under that limit and wait again.
- Code only, no tokens: `buddy short` posts and edits cards itself; it does not start an agent.

## The tools a step used (specs/views.md, phase 2)

`buddy-short tools install` adds one PostToolUse hook to `~/.claude/settings.json` (a dated copy first;
`uninstall` takes it out). Claude Code calls it only for `Bash`, `Skill`, `WebSearch`, `WebFetch` and MCP
tools, and `scripts/buddy-short` stops in the shell unless the session has marked a running story
(`short_stories/attached/<session>`). It records, by rules and at $0, only the owner's side: an MCP
server, a skill, his own CLI (under the home folder, or `[views] cli`), the web. Never a built-in.
The name goes onto the step that session is doing (a mark's `tools`); the arguments are copied apart
from the story, in `args/<n>.jsonl` (0600, each value cut to 4 KB, never in the events, so never synced),
shown only behind ⚙ → "🐞 debug: arguments" in the workbench's detail panel. tooluse.py.

## Where it lives

- The board: `$XDG_STATE_HOME/work_brahman/short_stories/<number>.json` (`src/work_brahman/short_stories.py`).
- From another directory or session: `scripts/buddy-short`, installed as `~/.local/bin/buddy-short`
  (loads the buddy's `buddy.env` and `buddy.toml` from `~/.config/brahman/`).
