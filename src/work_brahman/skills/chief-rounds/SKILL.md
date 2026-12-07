---
name: chief-rounds
description: For the chief role (all-chief-g<N>, the owner's chief of staff across all teams). Start, stop or show the recurring chief rounds that check every live team every half hour while the owner is away - find what is stuck (an idle member, a stalled story, a red CI run nobody saw), answer the POs' and RMs' questions, coordinate between teams, and put what only the owner can decide on the owner's story card. Gives the owner's go only under the owner's standing word. Use for "/chief-rounds", "loop check all our teams", "check every half hour while I'm away", "chief rounds", and for one round when the round's cron fires. Args: [interval, default 30m] [--story N] | round | stop | status.
---

# chief-rounds: the chief's half-hour rounds

The owner leaves for hours and wants the teams to keep moving: someone checks every team at least every 45 minutes,
helps the POs and RMs decide, and coordinates between them. This skill holds that service and its guide, so the next
generation of the chief starts it without the owner explaining it again. It runs in this session only (session
cron): the session must stay open. `<skill>` below is this skill's folder.

**What the chief is** (the team rule's detail, `buddy-team doc`, section "The chief"): it works only on the owner's
word; these rounds are that word, given to run while the owner is away. It reads every team's cards, stories, windows
and CI; it talks only to a team's **PO or RM**, never to a member. **It carries the owner's go only under the
owner's standing word**, recorded in the team's memory ("the chief's yes is my yes"): then its own yes counts as the
owner's go for a merge, a push, a release, a restart, starting a member. Without that word, a go it relays only queues
work, and the owner types the go in the doing member's own window. Either way, making anything private public,
deleting, security, and anything it is unsure of go back to the owner. It never edits code or a product's files
itself, and never runs `buddy-team check` (that consumes the owner's replies, which are the RM's to read).

**Needs:** py-screen (`pys-agents`, `pys capture`, `pys title`), the buddy (`buddy-short`, `buddy-team`), `gh` for
the CI, and Claude Code's CronCreate and SendMessage.

## Arguments

`/chief-rounds [interval] [--story N]`, all optional; `/chief-rounds round` = one round now;
`/chief-rounds stop`; `/chief-rounds status`.

| Arg | Default | Meaning |
|---|---|---|
| interval | `30m` | must divide the hour (45 does not: its gaps would be 45 and 15); "at least every 45 min" → 30m |
| `--story N` | a new story | reuse a running story (e.g. after a session restart) |

## Start

1. **Story** (the owner's card, with ■ Stop and 💬 Reply), unless `--story N`:
   `n=$(buddy-short start "Chief rounds every <interval> while the owner is away: help POs/RMs decide and coordinate" --who <session> --mark rounds | tail -1)`,
   then `buddy-short mark $n rounds --status doing --note "<the owner's ask, the date>"`. With `--story N`:
   `buddy-short attach N`.
2. **Schedule**: `CronCreate`, `recurring: true`, minutes off :00/:30 (e.g. `7,37 * * * *` for 30m), prompt (with
   this skill's real folder in place of `<skill>`):
   ```
   chief-rounds round (story #<n>). Read <skill>/SKILL.md and follow its "Round" section.
   ```
   One job only: `CronList` first, and replace an older chief job (`CronDelete`) rather than stack a second.
   Say plainly: it stops when this session closes, and expires after 30 days; a restart is
   `/chief-rounds --story <n>`.
3. **Book**: the job id, the story and the date in the chief's book (its project memory).
4. **Round 1 now**: don't wait for the first fire.

## Round

1. **Title** `pys title --agent "all-chief-g<N> #<n> busy"`.
2. **Mailbox**: `buddy-short check <n>`. Exit 3 = the owner asked to stop → `CronDelete` the job,
   `buddy-short done <n> --failed --note "stopped by the owner"`, say so, end. Any reply of the owner's is an
   instruction: do it (within the rules above) and `buddy-short note` what changed.
3. **Facts**: `<skill>/scripts/round.sh` (agents, stories, idle times, ❓, CI runs, books due). Its first lines name
   the chief's log (`rounds.log` in `$CHIEF_ROUNDS_DIR`, default `${XDG_STATE_HOME:-~/.local/state}/chief-rounds`):
   read it for what was already sent: **each point once**.
4. **Signals** (act only on these; a quiet round sends nothing):

   | Signal | Check | Act |
   |---|---|---|
   | A CI run red or stalled while its RM sits idle | `gh run view <id> -R <repo> --json status,conclusion,jobs` | tell the RM: run id, finish time, failed jobs |
   | A live member idle | `pys capture <win>` (read its last lines): often idle **by plan**, waiting on the RM's round | only if it waits on nobody: ask its RM what is next |
   | A story whose owner is live, no event > 3h | the owner's window and the CI: is it working? | working → ask the owner to bring the card up to date (no block); else ask what blocks it |
   | A question to me, a ❓ on a card, a decision a PO/RM may make by its own rules | its book, the PO's return list, BACKLOG | answer with facts and a recommendation |
   | Two teams needing the same thing (a machine, memory, a release, a person) | `free -g`, the windows | tell both POs/RMs; the order is theirs |
   | Something only the owner can decide: a go, push, release, a package upload, a new member, deletion, money, security | the team's memory for the owner's recorded **standing word** (e.g. `standing-go-<date>.md`) | decide when the owner's standing word covers it, and log it; otherwise put it on the owner's card: `buddy-short note <n>`. Making private things public, deletion and security always go on the card |
   | More than one release round per team within a few hours, with no live break for users (the round's CI list) | the runs' titles: one release/integration round per fix? | raise it once with that team's RM: batch, test locally, then one integration, one CI round and one release for the batch; infra cancels: `gh run rerun --failed`. Batching wins over releasing fast; only a live break for users goes alone |
   | A book due (the round's "books due" lines: 3 h behind its work, ctx ≥ 40 %, ≥ 4 compactions) | its line | tell the member's RM which are due (or the PO/RM itself when it is the one due): "save your book"; once per member per day; **only while it is busy (warm)**: an idle member's cache has cooled, and waking it just to write is a cold start, the costliest; its next real turn saves it |
   | A story whose owner is not running, idle ≥ 48h | `<skill>/scripts/stale-stories.py` (lists only) | close only on the owner's word: `--close` |

   Address: `pys-agents to <name>` → `SendMessage` to that address; answer a message by its `from=`. The first line
   of a message says what it is about ("Chief round N (<time>Z) → <name>: …"); facts with ids, then "your call";
   "no reply needed" when it is so.
5. **Record**: one line in the chief's `rounds.log` (UTC time, seen, sent), and
   `buddy-short note <n> "round <time>Z: <one line>"` (facts only, no guesses).
6. **Close**: title `… #<n> free`; one or two sentences for the owner, in the way the session's own rules ask (a
   voice, the owner's languages): what the round did, what waits for the owner. Lead with what waits for the owner,
   oldest first, with how long.

## Stop / status

- `stop`: `CronDelete` the job; `buddy-short done <n> --note "<rounds run, what was sent, what waits for the owner>"`;
  title `all-chief-g<N> free`; the book.
- `status`: `CronList` (job, next run), the story, the last line of `rounds.log`.

## Lessons from the first rounds

- **Usage limits pause every session at once** (twice in one night, 30 min to 3 h). Queued fires then arrive
  together: run **one** round for them, and say "paused by the usage limit", not "stuck".
- **An idle RM that says it is "watching" a run can miss its end** (once red for 20 min). Always look at
  the CI runs, not only the windows.
- **Idle is often by plan**: read the member's window before asking. Ask a PO/RM once; don't repeat.
- **Card hygiene is a real service**: stories closed in a session but never marked, or cards with no mark
  for hours while work goes on. The owner's board should show only live work, and where it really is.
- **Sessions in "prompting" mode** may hold a cross-session message for their user's approval: a sent message is
  not a read one.
- Never print secrets or key files; answer "where is X" with paths and how it works, not its content.

## Files

- `scripts/round.sh`: the round's facts, read-only. The repos whose CI is watched come from the owner's config,
  `${XDG_CONFIG_HOME:-~/.config}/brahman/chief-ci-repos.txt` (one `owner/name` per line, `#` for comments; never in
  this folder: it may name private repos; add a team's kit repo when that team is live).
- `scripts/stale-stories.py`: stale stories (lists; `--close` only on the owner's word, with a dated log beside
  `rounds.log`).
- `$CHIEF_ROUNDS_DIR` (default `${XDG_STATE_HOME:-~/.local/state}/chief-rounds`): the chief's `rounds.log` and the
  stale-close logs.
- History in `NOTES.md` beside this file.
