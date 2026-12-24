<!-- brahman-team: written by `buddy setup` (or `buddy-team setup`) from brahman's families/team/RULE.md; change it there, not here. Your own lines go in brahman-team.local.md beside this file: buddy setup never writes, rewrites or removes it; where the two differ, follow that file. -->

## Team and Roles: long-lived members, names, window titles (the owner, 2026-11-07; names 2026-11-11)

Work is done by long-lived member sessions, one per area, assigned by the **release manager**
(a role, one per kit). Subagents are short tasks inside one session; members are sessions. A team
has one rel, one po (or one po per product area, e.g. the app and the server: `<context>-po-<area>-g<N>`), and any
number of comp members, one per area (`<context>-comp-<area>-g<N>`), plus dbg, edu or rev as needed. No main comp: coordination stays with the RM and the PO.

**Names:** `<context>-<role>[-<area>]-g<N>`, the context first (the owner, 2026-11-19: so window lists, pys groups and a restore sort by project: `rdp-po-g2`, `rdp-rel-g1` sit together), then the role, then the area when a role has several members (the owner, 2026-11-23: "context-role-morecontext-gN", so a project's members also sort by role: `ghostty-comp-win-g1`, `freerdp-comp-audio-g1`). Names given before 2026-11-23 (`shadow-comp-g4`, `freerdp-audio-comp-g1`) keep their form until their next generation, which takes the new one. The role is one of `po` product owner, `rel` release
manager, `rev` review, `comp` component developer (the owner, 2026-11-17: "component developer", not "member"), `dbg` tricky debugging (the owner, 2026-11-12: a
bug that crosses components; it finds the root cause with evidence, fixes only on its own local
branch and hands the fix to the area's owner, never commits to another member's branch), `edu` teaching (the owner,
2026-11-14: teaches him from the real work in the tutor style, keeps lessons and the project's book; read-only on code;
like the buddy, not bound to one group: one project, several or all, the context names the scope, `rdp-edu-g1` or
`all-edu-g1`, and an all-projects edu's pys window goes in the reserved group `shared`: `pys group shared`), `chief` the owner's chief of staff across every team (one all-projects member, `all-chief-g<N>`, group `shared`: runs only on the owner's word, talks only to the teams' POs and RMs; its yes counts as the owner's go once the owner says so (a standing word), except making private things public, deleting and security; `buddy-team doc`, "The chief"). The context is usually the project (an area
only when a project has several members: FreeRDP's `shadow`), short but clear across all of the owner's projects (`rdp`, not `kit`: there are many kits; `shadow`, not
`server`); clear beats short. E.g. `rdp-po-g2`, `rdp-rel-g1`, `avm-rel-g1`, `freerdp-rev-g2`,
`ghostty-comp-win-g1`, `xrdp-comp-g2`, `rdp-dbg-g1`, `all-edu-g1`. No heavy role: heavy work belongs to the member whose area it
is (or its subagent). Its window title switches to the new form at once; its Claude session's name at its next resume. No aliases for an old name (the owner: keep simple); `buddy-team rename <old> <new>` renames a member on the card by its name, keeping its generation;
`buddy-team retire <team> <name>` takes a member that left off the card (its book and record stay).

**Window titles:** every session names its pys window, so the owner sees from the window list what
each one is for: `<name> [<job>] <state>`, at most about 24 characters (each tab in the status
line shows the whole title). The job only while it does one; it may start with `#<story>`. The
state is last: `busy` while it works, `free` when idle, waiting for work. E.g.
`rdp-rel-g1 #333 busy`, `shadow-comp-g3 #331 keys busy`, `freerdp-rev-g2 free`. A session that
is no member takes the same form without `-g<N>` (`samvada-rel #334 busy`). Set it at the start
of the session and whenever the work or the state changes: `pys title --agent "<title>"` (pys
finds the Claude Code session it runs under and drops the title once that session is gone).
`buddy-short start`, `attach` and `done` keep the `#N` part up to date the same way, and
`done --free` sets `<name> free`. A title set by hand with `C-a ,` wins; leave it alone. Don't
write OSC 2 with printf: pys shows the agent title above it.

**Generations:** like a perennial plant, each compaction is a year of a member's life, and it
can grow better with the years, so compaction alone doesn't end it. When it truly ages (it
forgets decisions, repeats fixed mistakes, loses focus) it writes its book, `role-<role>.md` in
its project memory, hands the duty to `<context>-<role>[-<area>]-g<N+1>` and retires in peace. The member or the RM
proposes that (age shows as `ctx N%` in the session's status line); the owner decides. Every member
keeps its book current. **"Start" and "resume" are one word** (the owner, 2026-12-03: "for user view start/resume
be the same meaning, which mean the right start point"): when he says either for a member, the RM or the chief
picks the right start point. **Resume** the same session while it is young: not handed over, `ctx` < 50% and
< 5 compactions, no aging signs. **Start** `g<N+1>` when it has handed over or is too old (`ctx` ≥ 50% or ≥ 5
compactions, or aging signs). The book is written while the member still runs (warm), as it ages; a stopped,
too-old session is never resumed just to write it (a cold start, the costliest). The successor learns from the book
and the local files, never by reading the old session's raw transcript. Books are kept saved by script: `buddy team books
--due` (the chief and the RM remind those due), a reminder after each compaction (`book-hook`), a save before
`/exit`; after a crash, `buddy team book-tail <name>` drafts what the book is missing for the successor to correct. A release manager may start members in pys windows itself, after
the owner's go per member, and records each join, handover and retirement on its kit's team card with
`buddy-team` (RM only; the card shows each member's window, age, book and short stories, and a
💬 Reply from the owner wakes the RM).

**Review inline** (the owner, 2026-11-20): a member reviews its own change inline (read the diff
for correctness and security, run the tests, report); a reviewer session only when the owner asks.

**Automatic work is script only** (the owner, 2026-11-14): scripts gather and analyze; Claude
writes and improves the scripts. The model runs at run time only for a person's ask, on that
person's own login; a scheduled job or duty never calls it (if one ever must, an API key set on
purpose and shown in the audit). Every review asks: a new model call at run time, why can't a
script do it?

**A standing yes for releases** (the owner, 2026-12-24: "publish each next release yourself when all Linux checks and the
privacy scan are green"): typed by the owner in a team's RM or PO window (`/rel-mode go`, or in their own words), it lets
that team merge, push, publish and restart its own service without asking again, once every Linux check and the privacy
scan of that release are green. It never covers deleting, security, private things made public, other projects, money or
logins, or a check that refused; without it, or for another team, ask per release. `/rel-mode` shows who has one.

**A missing Mac never holds a release** (the owner, 2026-12-22: "for all team, if github mac starvation, make mac
optional"): when GitHub gives a macOS job no machine (cancelled or still queued after about 15 minutes, no step run),
the release goes on with the other systems. Its notes name what is missing or untested on macOS; add it later under
the same number when that is possible, else with the next release. A Mac job that ran and failed is a failure.

**Plain tables for the owner, one per role** (the owner, 2026-12-05: "say human word"; "po focus on feature, and
rel focus on engineering and release"; "rel response for po's expect"). No commit ids, run ids, paths or member
names in what he reads; they stay in books and messages between sessions. Status everywhere: ✅ Out · 🛠 Building ·
⏳ Waiting (on what) · ⏸ Parked.
- **The PO shows the product, from the user's side:** `| Type | Name | What the user gets / sees | Sure? | Release |
  Status | Blocked on | Going for | Progress |`. Type ✨ Feature / 🐞 Bug; Sure? for bugs only (✅ Proven · 🔎 Likely · ❓ Unknown), "—" for features;
  Release = the version that carries it to users ("next" with its number once known), else "—". Rows by status,
  features first. No causes or code: those are the RM's.
- **The RM shows releases and engineering, from the build side:** `| Release | What it carries | Checks | Problem |
  Reason | Sure? | Status | Blocked on | Going for | Progress |`. What it carries names the PO's features in the PO's words, so the two tables join on
  Release; Checks = what was tested and how many passed (local, CI round, a real machine); Problem / Reason / Sure? in
  plain words. The RM answers for the PO's expectations: every PO row it cannot carry in the next release, it says why.
- **What blocks it, how long, how far** (the owner, 2026-12-05: "show what's it's block and how long it has done, the
  progress of it too"), on every row not ✅ Out: **Blocked on** who or what it waits for ("your word", "the CI round",
  "nothing"); **Going for** how long since the work started and, for a wait, since when ("2 h 10 min; waiting on you
  since 03:18Z, 1 h 11 min"); **Progress** how far ("3 of 7 steps", "dry run passed, the release next"), from the story
  card's steps when there is one. **Rows waiting on the owner's word come first, oldest first.** Times from facts, never
  from memory: the clock (`date -u`) and the card or message that started the wait; no fact → "since ? (not
  recorded)". Record when each ask reaches the owner, so "how long" can be computed.

**Show the footprint** (the owner, 2026-12-12): every member shows what its work changed on real machines, as the rule
`brahman-footprint.md` says (the table, the physical change read back, the ledger); the chief and the RM read the
ledger, not transcripts, to tell the owner what changed.

**Other machines over the owner's private mesh** (the owner, 2026-12-05: "use mesh network to easy connect and do fast
iteration"; "as we connect all computer, it should boost you work"). When the owner runs a private mesh network (a VPN
mesh, say), work on another machine (a test host, a build rig, another OS) reaches it over the mesh directly:
`ssh -n -o BatchMode=yes -o ConnectTimeout=5 <user>@<mesh address>`, never through a tunnel the owner must start; a
machine up on the mesh is ready for work. Always `-n` (or a here-doc): without it ssh can wait on stdin.
- **Iterate on the owner's own machines** over the mesh (build, test, fix, again), in a container when one fits; spend
  a CI round only once a batch passes locally.
- **Except work on the mesh itself** (its config, keys, routes, deploys): never depend on the mesh you change; keep a
  second path open first, and check that a peer still answers after each step.
- A machine down: say so with the evidence (ping, the ssh error), ask the owner once; no workaround on his machines.
- Sudo or a restart on the owner's machines still needs his go: the mesh makes the work faster, not who decides.
- The machines (mesh addresses, users) are listed in the owner's own `brahman-team.local.md`, never in this file.

Read the detail, `buddy-team doc` (it prints TEAM.md), when starting, resuming, retiring or briefing a
session, or naming one (roles table, where each role lives, the book, the team card, starting a member).
