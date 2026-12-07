# Team and roles: long-lived members, generations, books (the owner, 2026-11-07)

The detail behind the team rule in the global instructions, which `buddy-team setup` installs
from brahman (the owner, 2026-11-11: "make it global instruction and install by brahman"). Read it
when starting, resuming, retiring or briefing a session. Moved here from the owner's template repo
(`claude_md/global/team.md`); brahman keeps it from now on. Change the rule in `RULE.md` (this
detail here), then run `buddy-team setup` again.

**Where the rule lives (the owner, 2026-11-14: "not rewrite the global CLAUDE.md, but extend it
with an xxx.d or rules"):** brahman's own file, never a block inside the owner's.
- **Claude Code:** `~/.claude/rules/brahman-team.md` (`$CLAUDE_CONFIG_DIR/rules/`), loaded in
  every project; setup writes it whole, `--uninstall` deletes it. CLAUDE.md keeps one pointer
  line to it ("every rule keeps a line here").
- **Codex** has no rules folder (✅ 0.167: only `AGENTS.md` or `AGENTS.override.md` in
  `~/.codex`). Where AGENTS.md is generated from CLAUDE.md plus `~/.claude/rules/*.md` (the
  owner's `make-agents-md.sh`), setup leaves it alone and says if it is out of date; rebuild it
  after setup. Anywhere else, setup keeps the rule there as a managed `brahman-team` block.

## The shape

The owner's words: "prefer reuse session, like a team, we work together for a long time, know each
other, have professional parts, a stable relationship, and dynamic by release manager".

- **Members** are long-lived sessions, one per area. **Names (the owner, 2026-11-11):**
  `<context>-<role>[-<area>]-g<N>` (the owner, 2026-11-23: "context-role-morecontext-gN": the area after the role, so a project's members sort by role; names given before keep their form until their next generation): the context is usually the project, an area only when a project has several members (FreeRDP: `shadow`, `freerdp` for review), short but clear across all of the owner's projects (`rdp`, not
  `kit`: there are many kits; `shadow`, not `server`: xrdp is a server too); clear beats short; the role is
  one of:

  | Prefix | Role | Examples |
  |---|---|---|
  | `po` | product owner (priorities, the private plan) | `rdp-po-g2` |
  | `rel` | release manager, one per kit | `rdp-rel-g1`, `avm-rel-g1`, `samvada-rel-g1` |
  | `rev` | review: upstream PRs, the MR loop | `freerdp-rev-g2` |
  | `comp` | component developer (the owner, 2026-11-17: "for the role, member is not a good word; I prefer component developer"; "member" stays the word for any long-lived team session) | `shadow-comp-g3` (FreeRDP's shadow server, encoders, sesman, the hosts), `freerdp-web-comp-g9`, `xrdp-comp-g2`, `avm-comp-g1` |
  | `dbg` | tricky debugging across components: the root cause with evidence (A/B, bisect, logs), the fix on its own local branch, handed to the area's owner (never a commit to another member's branch) | `rdp-dbg-g1` |
  | `edu` | teaching: teaches the owner from the real work in the tutor style (diagnose the gap, the why, one check question, the next step), keeps the lessons and the project's book (the chronicle); read-only on code, never in another member's branch. Like the buddy, not bound to one group (the owner, 2026-11-14: "for edu roles it's like the brahman, no need to restrict to the group; sometimes one all-in-one edu is acceptable too"): one project, several or all; the context names the scope, and an all-projects edu's pys window goes in the reserved group `shared` (`pys group shared`; every group's team shows it as "(shared)") | `rdp-edu-g1`, `all-edu-g1` |
  | `chief` | the owner's chief of staff across every team: one all-projects member, runs only on the owner's word, talks to the teams' POs and RMs; its yes is the owner's go once the owner hands it over (see "The chief" below) | `all-chief-g1` |

  Short context words, so `<name> [<job>] <state>` (e.g. `shadow-comp-g3 #331 keys busy`) fits a pys title (~24 characters; when a clear name is longer, the work part shrinks) (the
  team block, "Window titles"). All the area's work goes to its member, whatever the topic.
  **No heavy role** (the owner, 2026-11-11): heavy work (an integration's build and ctest, containers)
  belongs to the member whose area it is, handed to its own subagent; the machine's one heavy
  job at a time still holds. **Renaming** (the owner, 2026-11-19: the context first): a live
  member's window title takes the new form at once, its Claude session's name at its next resume
  (`claude --name <new>`), and the RM renames it on the card with `buddy-team rename <old> <new>`,
  which keeps its generation and its history. No alias for an old name.
- **Many comps per team, one per area** (the PO, 2026-11-20: the RDP kit holds shadow, audio, web,
  SDL …): a team has one rel, one po (or one po per product area, e.g. the app and the server, each
  `<context>-po-<area>-g<N>`; a po with no area is the team's only po), and any number of comp members, one per area
  (`<context>-comp-<area>-g<N>`, e.g. `ghostty-comp-win-g1`; before 2026-11-23 the area came first: `freerdp-audio-comp-g1`), plus dbg, edu or rev as needed. **No
  main comp**: coordination stays with the RM and the PO. On the card a member is keyed by its
  **lineage**, its name without `-g<N>` (`freerdp-audio-comp`), unique across every team; its role
  and area are fields. A member that left is retired from the card (`buddy-team retire <kit> <name>`):
  its book and record stay, and its lineage may come back as the next generation.
- **Review inline** (the owner, 2026-11-20: "multiple roles waste token too much"): a member reviews
  its own change inline (reads the diff for correctness and security, runs the tests, reports what it
  checked); a reviewer session (`rev`) only when the owner asks.
- **The release manager (RM)** is a role too, one per kit (`app-release-kit`, `lib-release-kit`,
  `tool-release-kit` …). It assigns work by area, picks releases, pins, runs the rounds, and
  owns the integration branch (see git-flow.md, "The release kit coordinates a release bump").
- A long session answers better because it knows the code, the history and the owner; an old one is
  noisy and loses focus. The rules below keep both sides.

## Automatic work is script only (the owner, 2026-11-14)

A rule for every role. Scripts gather the information and scripts analyze it; Claude writes the
scripts and improves them. The model runs at run time only for a person's ask (a chat turn, a long
story, "why did last night's build fail?"), on that person's own login. A scheduled job or a duty never calls the
model. If automatic work ever needs one, it uses an API key, set on purpose in config and shown
in the audit, never someone's subscription login. The owner's reason: "Anthropic is a good
company; save them and support them."

- **Building:** a new duty, timer or loop starts as a script. A script finds only what its rules
  look for. When a miss matters, the person asks, or a rule is added: Claude improves the
  script, not the run.
- **Reviewing:** one line on every review checklist: *a new model call at run time: why can't a
  script do it?*
- First applied: a personal program's daily watch now reads free feeds by rules, at $0 a run;
  its scheduled brief is numbers only, and the model answers only the owner's asks.

## Generations

The owner's picture: a child is born and grows up, carries the duty and makes life better; when he is
old he gets peace, the sun and his freedom; he writes a book for his son so the son grows up fast
and strong; the duty must pass to the next generation, because the old one has too much noise.

| Stage | When | What happens |
|---|---|---|
| Born | No live member owns the area | The RM asks the owner, then starts it with a brief (below) |
| Grown | Most of its life | Its area's work goes to it. After a crash or reboot it is resumed (`claude --resume <name>`), same name |
| Grown older | Each compaction is a year of its life | Still the same member, resumed as before. Like a perennial plant it may bloom more beautifully with the years than in its first: compaction alone ends nothing |
| Old | It forgets earlier decisions, repeats a fixed mistake or loses focus, beyond what its book can carry | Not resumed again: it writes the last chapter of its book, and the next generation takes the duty |
| Retired | After the handover | Set its title `<name> free`, no new work, closed after the owner's ok. The transcript stays (brahman-backup) |

**Who decides a handover.** A session can't always see its own age, least of all after a
compaction. The owner (2026-11-07): "like some multi-year plant, compaction like one year of life, and maybe more beautiful than the first generations; so this is decided by itself, the release manager and me". So: the member says so when it notices (it can't recall a decision, it repeats a fixed
mistake, its status line shows a high `ctx`); the RM watches its members and proposes; the owner decides,
because a successor needs his go to start and a retiree his ok to close. **Where to read the age:**
Claude Code's status line shows `ctx N% of <window>` at the bottom of each session's pane (the
template's statusline.sh); the RM reads a member's with `pys capture <wid>` (the line with `ctx`).

**"Start" or "resume": one word for the owner, the right start point** (the owner, 2026-12-03, typed in the
RM's window, then confirmed in the chief's: "talk with chief, I want to add rules about the meaning of start or
resume … resume if young or start if it's hand over or too old, when start for too old, write /update book from
local but not raw token"; "for user view start/resume be the same meaning, which mean the right start point, no
different on his word"). He never has to pick between the two; the RM or the chief picks, the same way:

| The member | Do | How |
|---|---|---|
| Young: not handed over, `ctx` < 50% of its window and < 5 compactions, no aging signs | **Resume** the same session, same name | `claude --resume <session-id> --name <name>`, plus a short brief of what changed since |
| Handed over (its book has a handover chapter) | **Start** `g<N+1>` | a brief that points at the book |
| Too old: `ctx` ≥ 50% or ≥ 5 compactions, or it forgets decisions / repeats a fixed mistake | **Start** `g<N+1>` from its book | if it still runs, it writes or updates its book first, from its own live knowledge and the local files (warm, cheap); if it has stopped, it is **not** woken for that (a cold start reloads its whole context with no cache: the costliest start, the owner, 2026-12-03), and the successor starts from the book as it is plus the local files (git log, briefs, notes, results) |

**Write the book warm** (the owner, 2026-12-03: "when you start and resume old to write book first? that will be a
cold start, which need more resource"): every member keeps its book current anyway, and writes its handover chapter
while it still runs, at the moment the RM or it sees it aging. Never resume a stopped, too-old session just to write.

**Keeping books saved, by script** (the owner, 2026-12-03: "the session may forgot to write, so chief help to notify
them auto save, and it should write when exit, and if crash … a script help to pick … from the last save part, to
write some, and to make the new member to adjust it"):

- **Reminders:** `buddy team books --due` lists each live member whose book is more than 3 h behind its work, or
  whose ctx is ≥ 40 % or whose compactions are ≥ 4 (just before the too-old line). The RM runs it and tells each
  of its members due one line: save your book. The chief's rounds run it too and, since the chief talks only to a
  team's PO or RM, tell the RM which of its members are due (and a due PO or RM itself).
- **Before a compaction, while it is warm** (the owner, 2026-12-07: "better to write book first, and after compaction,
  read the head part, which get context by a heuristic script"): three Claude Code hooks, installed and removed together
  with `buddy team book-hook install` (or `uninstall`; a dated copy of settings.json each time). All three are scripts,
  no model, and a hook that fails says nothing and lets the session go on.
  - **Stop:** when a member's context passes 40 %, 60 % and 80 % of the compaction window (the size Claude Code compacts
    at, 400K tokens unless `CLAUDE_CODE_AUTO_COMPACT_WINDOW` says otherwise), the member is asked once per mark to write
    its book now, before it goes idle; not if the book was saved since it passed that mark. After a compaction the marks
    ask again.
  - **PreCompact:** just before the compaction, while the whole transcript is still there, the `book-tail` draft is
    written (`~/.cache/rm/briefs/<date>-<name>-precompact.vN.md`, never over an older one), and the summary is told to
    keep the member's name, its book's path, the open work and the owner's last words.
  - **After a compaction** (SessionStart, matcher `compact`): the reminder that a year has passed, then **the head of
    the book**, picked by a script: the title, the top chapters until a history chapter (so keep the newest chapter on
    top of the book), the standing lines from the rest (Open, Waiting, Blocked, Next, Trap, Rule, Lesson) and the
    draft's owner's words; under 9,000 characters. The member reads the rest of its book when it needs it, and folds
    the draft in.
- **On exit:** a member writes its book before `/exit`; the RM or the chief closes a member only when `books` shows
  its book newer than its last work.
- **After a crash** (or a stop without a book): `buddy team book-tail <name>` reads the old transcript by script (no
  model) from the book's last save to the end, and writes a short draft in `~/.cache/rm/briefs/<date>-<name>-tail.vN.md`:
  the owner's words, commits, pushes and releases, files written, messages sent, compaction summaries, the last words.
  The successor reads that draft (a few hundred lines at most), checks it against the files, and corrects the book.

The successor learns from the book and the files, **never by reading the old session's raw transcript**
(the owner: "from local but not raw token"): a transcript is the noise the generation change leaves behind,
and reading it costs as many tokens as the old age it replaces. Age comes from `pys-agents --json`
(`context_tokens`, `compactions`) or the status line. Say which one you chose and why in one line ("resumed
freerdp-po-g6: 258k, 2 compactions, young").

Names show the generation: `<context>-<role>[-<area>]-g<N>` (e.g. `xrdp-comp-g2`, `ghostty-comp-win-g1`). The RM ages and hands over the same
way; its book is the kit's project memory.

## The chief

One all-projects member, `all-chief-g<N>`, in the reserved pys group `shared` (like an all-projects edu): the owner's
chief of staff across every team. It belongs to no team: it keeps no product's code, and it is started the way a member is,
by an RM on the owner's go.

- **It runs only on the owner's word.** The owner talks to it, or leaves a standing word for a while: the
  `chief-rounds` skill checks every live team every half hour while the owner is away. While the owner is away it
  coordinates; while the owner is back it only records and answers.
- **It talks only to a team's PO or RM**, never to a member. It reads every team's cards, stories, windows and CI,
  answers their questions with facts and a recommendation, tells two teams when they need the same thing (a machine, a
  release, a person; the order is theirs), and tells an RM which of its members' books are due.
- **The owner may hand it the go.** With the owner's standing word, recorded in the team's memory ("the chief's yes
  is my yes"), a go the chief gives itself counts as the owner's: a merge, a push, a release, a restart, starting a
  member. Without that word, a go it relays only queues work, and the owner types the go in the doing member's own
  window. Either way, these go back to the owner: making anything private public, deleting, security, and anything
  the chief is unsure of. It never edits code or a product's files itself, and never runs `buddy-team check` (the
  owner's replies there are the RM's to read).
- **What waits on the owner comes first**, oldest first, with how long ("waiting on you since 03:18Z, 1 h 11 min"),
  then the rest. Times come from the clock and the card or message that started the wait, never from memory; no fact
  → "since ? (not recorded)". The same as the Blocked on / Going for / Progress columns of the PO's and RM's tables.
- **It grows by need.** It starts with what exists: the cards, "Waiting for you", the team cards, a long story,
  SendMessage. An ability is added the first time the owner really needs it, in the smallest form that does the job (a
  script when a script can do it), and written into its book. Nothing is planned ahead: no framework, no card type, no
  config of its own.

## Where each role lives

A session's memory folder is fixed by the folder it starts in, so a role's home decides what it
remembers and with whom it shares memory.
- **Release manager:** its kit's folder (e.g. `~/projects/app-release-kit`).
- **Members:** their area's repo (e.g. `~/projects/xrdp`, `~/projects/FreeRDP`).
- **Product owner:** its own private plan repo (e.g. `~/projects/app-product-plan`, no remote),
  not the kit's folder (the kit is public and its memory is the RM's) and not one code repo (an
  all-in-one, cross-platform product spans them all). If products split later, each product's PO
  lives with its own private plan. (the owner, 2026-11-07: "good for all in one cross platform product".)
  An implementation-first project that is itself the MVP (e.g. this buddy's own live repo, private) keeps its PO in
  its own repo: there the plan and the code are both private and grow together. (the owner, 2026-11-07: "for
  implement first project like this one, stay in the private implement and try repo, as itself is mvp".)
- Moving a role's home is a generation change: the book is copied to the new memory folder (the
  old copy stays) and the next generation starts there.

## The book

`role-<lineage>.md` (the default; `--book` names another) in that project's memory folder (`~/.claude/projects/<project>/memory/`), with
a pointer line in its MEMORY.md, so any session in that repo loads the pointer. It holds: what the
role owns; the owner's standing rules for it; open items with SHAs; its harnesses and where their
evidence lives; the traps it fell into. The member keeps it current all its life. The successor
reads it first and checks in with the RM before working.

## The team card (`buddy-team`)

One live card per kit in the owner's chats (Telegram and web while Lark is over its quota), one row per
member, by role (RM, PO, comp, rev, dbg, edu), then area: the name, its area, its pys window, its age
(years = compactions, and ctx now, ⚠️ from 60 %), its book, its running short stories, and the last
handovers. It only records; it never starts or stops a session. **Only the RM writes it**. A member
is found by its name (its live generation's); a member on several teams (a PO across kits) has one
history, and its handover is run by the RM of the team it joined first, the other RMs told by
SendMessage.

```bash
buddy-team new <kit> --rel <name> --project <kit folder> [--book role-release-manager.md]
buddy-team join <kit> <name> --role comp --area "<what it owns>" --project <repo>   # po, comp, rev, dbg, edu
buddy-team join <kit> <name> --role po                 # a member another kit has already: its live name
buddy-team handover <old> <new>                        # the next generation; the same for the RM itself
buddy-team rename <old> <new>                          # the same generation, a new name, on whichever team
buddy-team set <name> --role <role> --area "<area>"    # correct a role or an area
buddy-team merge <dup lineage> <name>                  # a retired duplicate of the same member folds into
                                                       # it, history kept; then rename may take its name
buddy-team retire <kit> <name> --note "<why>"          # off the card, its record kept; on no team any
                                                       # more, its generation retires (a later join of
                                                       # <lineage>-g<N+1> is its next generation)
buddy-team show <kit>                                  # exact ctx, now; list: every team
buddy-team check <kit>                                 # the owner's replies on the card, each once
```

The records of before 2026-11-20 (keyed by a role word: `comp`, `rel`, global across teams, so one
team couldn't hold two comps) were converted once when the buddy first loaded them: each became
`members/<lineage>.json` with its role (an old RM → rel; an old member's guessed from its name: check
it with `buddy-team show`, correct it with `set`), and the old files stay in `roles.pre-lineage/`.

When the owner replies on the card (💬 Reply, quoting it, `/team <kit> <text>`), the RM's window gets
`team <kit> has news from the owner: run buddy-team check <kit>`. A reply is a request: starting,
handing over or retiring still needs his go in the RM's session.

## Starting a member (the RM)

Ask the owner first, per member: the project, the name, the brief, the permission mode. Then:

```bash
cd ~/projects/<repo> && pys new -- bash                  # a window in that repo; prints its wid
pys send <wid> --enter "claude --name <context>-<role>[-<area>]-g<N> --permission-mode auto 'Read ~/.cache/rm/briefs/<date>-<name>.v<N>.md and start. You were started by the release manager <rm name> on the owner'\''s go.'"
```

- The window is a shell first, so it stays when Claude exits, like his other windows.
- The brief is a versioned file in `~/.cache/rm/briefs/` (goal, base and branch, done-criteria,
  who to report to, the rules), never a long shell argument. For a successor, the brief points
  at the role's book.
- Once it runs, the RM records it: `buddy-team join <kit> <name> --role <role> --area <area> …`; at a
  handover, `buddy-team handover <old> <new>` (the card's handover line names the book).
- Members report to the RM with SendMessage, set their pys title (`pys title --agent "<title>"`),
  never pick a release or push an integration branch, and need the owner's go to publish as usual.
- First member started this way: `xrdp-cq` (2026-11-07, pys window 12, auto mode).
