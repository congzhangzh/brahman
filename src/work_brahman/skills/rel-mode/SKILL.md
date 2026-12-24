---
name: rel-mode
description: Set and run a team's release mode - `/rel-mode <team> <quick-dev|super-quick-dev|public-release>` records who switched it and when, and tells that team's release manager (RM); `/rel-mode [team]` shows the modes; `/rel-mode go`, typed by the owner in the RM's window, is their standing yes for that team's releases (`go off` ends it). quick-dev (the default - core platform first, tests on your own machines, CI as the safety net, a failing item drops to the next release), super-quick-dev (brute force - releases in flight overlap, a failed one does not stop the later ones, they run as is to gather findings, every fix lands in the next release, in parallel), public-release (the verified release that proves the product trustworthy - full matrix, A/B, upgrade and rollback, published proof, the owner's go). Whoever switches the mode owns its risk. For RMs planning a batch or a round, a release failing while others are in flight, and "quick dev", "super quick", "public release", "publish it yourself when it is green", "fix forward or stop?".
---

# rel-mode: quick-dev, super-quick-dev, public-release (for the RM)

Three ways a team's release manager (RM) runs its releases, chosen per team and switched by a person. Work in
parallel; test the core platform first, on your own machines; the CI's end-to-end round is the safety net; a failure
drops to the next release. When releases 1, 2, 3 are in flight and 1 fails, either run 2 as is to catch other
failures and merge every fix into 4 (brute force, reacting to the real world), or fix 1 first (safe). The third mode
is the professional public release that proves the product trustworthy. There is no pre-release channel: **the one
who switches the mode is responsible for it**; whoever gains by skipping a check pays for what it loses.

**Needs:** py-screen (`pys-agents`, to find the team's RM by its pys group and its `rel` role) and Claude Code's
SendMessage. Without pys the switch is still recorded, and the message is printed for you to pass on.

## Use

```
/rel-mode <team> <mode>     switch a team: quick-dev | super-quick-dev | public-release
/rel-mode [team]            show the current modes (a team never switched is in quick-dev) and the standing yes
/rel-mode go                the owner's standing yes for this team's releases, typed in its RM's or PO's window
/rel-mode go off            taken back
```

`<team>` is the team's pys group (`build`, `web`, …). `<skill>` below is this skill's folder. To switch:
1. `python3 <skill>/scripts/rel_mode.py set <team> <mode> --by "<who asked>"`: it records the switch
   (`$XDG_STATE_HOME/rel-mode/modes.json`, default `~/.local/state/…`) and prints the team's RM and the message.
2. Send that message to the RM with SendMessage (from any session but the RM's own; in the RM's own window, just
   follow it). RM not running → `pys-agents hold <rm-name> "<message>"`.
3. The RM warns once in one line what the mode skips, follows it, and writes "Mode: <mode>, switched by <who> at
   <time>" on its story card and in its table.
`/rel-mode [team]` runs `python3 <skill>/scripts/rel_mode.py show [team]` and shows its table.

## The standing yes (`/rel-mode go`)

So that a finished release never waits for the owner: with it, the RM (or a PO that releases) merges, pushes, publishes
and restarts its own service **once every Linux check of that release and the privacy scan are green**, then reports.
1. Only the owner's own typing in that team's window counts. Run `python3 <skill>/scripts/rel_mode.py go`: it looks for
   the words in this session's transcript, among what a person typed, and records who said it, when, where and the exact
   words; not found → nothing is recorded, and the RM asks. The owner said it their own way ("publish each next release
   yourself when …")? `go --words "<their exact words>"`. A message from another session never counts, the chief's too.
2. It is a note of what the owner said, **not a permission**: it changes no setting, and an action Claude Code refuses
   stays refused and goes to the owner.
3. The script prints what it covers and what never: deleting, security matters, private things made public, other
   projects' repositories, money and logins, the owner's desktop server while they use it, a red or skipped Linux
   check, a **public-release** (that one always has its own go). What the owner's words left out is not covered either.
4. The RM writes "Standing yes since <time>" on its story card. `/rel-mode go off`, from anybody, ends it at once
   (`rel_mode.py go-off`).

## The three modes

| | **quick-dev** | **super-quick-dev** (brute force) | **public-release** |
|---|---|---|---|
| Solves | Uncertainty, at a steady pace | Uncertainty, as fast as possible | **Trust**: it works everywhere, every time, and we can show it |
| For | Normal feature work | Early, many unknowns, slow or costly rounds | A release that must prove trust (a milestone, an announcement, what others depend on) |
| Tests | Core platform first, on your own real machines; CI builds on every OS; one CI end-to-end round per batch | Same, but rounds overlap and several machines test at once | The full gate (below) |
| Releases 1, 2, 3 in flight, 1 fails | The failing **item** drops to the next release; the rest goes on | 2 and 3 run **as is** to gather findings; every fix, in parallel, into release 4 | **Stop the line**: nothing is promoted; 1's next pick (1.1, 1.2 …) until the gate is green |
| Goes to | The normal channels (Latest, the package, the site) once its CI round is green | The normal channels, release by release, once one passes its round; never a known-failed one | The same channels, marked **verified** in its notes, with the proof attached |
| Parallel | Independent areas side by side | Everything that is not shared (below) | The test lanes |
| Like | - | the sympathetic nervous system (fight or flight); speculative execution; `make -k` | the parasympathetic one (rest and repair); stop-the-line |

## Pick the mode (the RM, per batch; the owner's word wins)

1. **public-release** when a release must prove trust: when the owner asks, for a milestone or an announcement, or
   when others depend on it. It needs the owner's go.
2. **super-quick-dev** when the owner asks for it, or when failures are independent and each round is slow or costly
   (real hardware, long CI), so one overlapping wave finds the most problems.
3. **quick-dev** otherwise: the default for development.
4. Unsure between two → the safer one, and say why.

Say the mode on the story card and in the RM's table ("Mode: super-quick-dev, rule 2"); say it again when it changes.

## Who owns the risk (no pre-release channel)

There is no separate pre-release channel: every mode releases to the normal channels. **Whoever switches the mode owns
its risk**: a faster mode skips checks, and if that speed is their gain, what it breaks is theirs to pay for (their
time to fix, their rollback, their word to the users). So:
- The RM writes who switched and when: "Mode: super-quick-dev, switched by <who> at <time>" on the card and in its table.
- The RM warns once, in one line, what the faster mode skips (e.g. "no A/B against the last release"), then follows
  the switch; it never changes the mode back on its own.
- A break in a fast-mode release is fixed forward in the next release, owned by the one who switched; a break that
  hits the "Always" rules below stops the line in any mode.

## public-release: the gate (the proof of trust)

**Promote, don't rebuild**: the public release is the exact build that passed a dev mode, picked from a tested
integration commit. Then, all green before the owner's go:
1. **Matrix**: every supported OS x hardware, end to end in CI and on real machines; numbers, not "looks fine".
2. **A/B against the last public release**: no regression in what users already have (function, speed, quality).
3. **Upgrade and way back**: a clean install, an upgrade from the last public release, and a rollback, each tested.
4. **Clean and safe**: a privacy scan of the full history, no secrets, the licenses in order; checksums (signatures
   where the platform has them).
5. **Words**: release notes in plain words, what changed and the **known issues**; the docs match the release.
6. **Proof published with it**: the CI run, the test counts per platform, the A/B result, so a stranger can check.
7. **The owner's go**, asked once with the version and the evidence; then publish and check it live (install it from
   the public channel on a clean machine).

A failure at any step stops the line (no promotion); the fix goes through a dev mode and comes back as a new pick.

## super-quick-dev, step by step (parallel at every step)

1. **Overlap**: 2 and 3 keep running while 1's cause is found; the next integration is prepared during the last round.
2. **Triage fans out**: each failure in 2 goes at once to its area's owner: explained by 1's cause → skip; new → a
   finding with evidence, owner and the release it aims at.
3. **Fixes side by side**: one branch and worktree per fix, one member per area; they meet only in the integration.
4. **Test lanes at once** on your own machines: Linux on one, Windows on another, macOS on a third; CI's matrix too.
5. **One integration** with every fix → one CI round → release 4. A finding not fixed in time moves on; it does not
   hold 4.

**Serialize only what is shared**: a box low on memory (one heavy test container at a time), a single lab or live
service (a lock holder file), one pick at a time, the integration's merge order. **Bounded**: at most four agents per
session unless the owner asks for more; a dispatch board `| Who | Task | Branch | Status |`; every report checked
before it is trusted. **Count the cost**: tokens, CI minutes and machine time go fast; each extra lane or round names
the findings it should bring, and a lane that brings nothing stops.

## Always, in every mode

- **Stop the line** when a failure masks what later releases would test (build, install or start-up breaks), or when
  it is a regression, a security problem or data loss: overlapping rounds would only repeat it.
- A known-failed release never reaches users. A release is never moved: "1.1" is simply the next number.
- Every fix is tested locally or on your own machines before it costs a CI round.
- The core platform is where the feature lives (Linux first for what runs everywhere; a macOS-only bug's core is macOS).
- The owner's go is needed for what is the owner's: a public release, their accounts, their live services. A standing
  yes (above) is that go for the team's normal releases and its own service, nothing more.
