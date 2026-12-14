<!-- brahman-footprint: written by `buddy setup`. Your own lines go in brahman-footprint.local.md beside this file: buddy setup never writes, rewrites or removes it; where the two differ, follow that file. -->

# Footprint: show where the work turns physical (from brahman-buddy; `buddy setup` keeps it current)

Installed by `buddy setup` into `~/.claude/rules/`. Edit it freely: once you change it, setup
leaves it alone for good; `buddy setup --without brahman-footprint` never installs it.
Claude Code loads this file together with your own `CLAUDE.md`: they are combined, not ranked,
so where the two disagree Claude may follow either. To change what this says, edit this file
or leave it out, rather than contradicting it elsewhere.

An agent's work is words until it touches a machine; from then on it is physical: a file on a disk, a rule in a
kernel, a service that comes back at boot, a branch others can see. The owner must always be able to answer, without
asking an agent: **what changed, where, will it still be there after a reboot, and how do I put it back.** Otherwise
they lose control of how their machines work, and nobody can save the situation when something breaks (the owner,
2026-12-12: "if not do this, I may lose the control … we will crash some day from virtual to physical").

## What counts

Anything that leaves the conversation and the uncommitted working tree:

| Kind | Examples |
|---|---|
| **file** | a config, script, binary, key or data file written, edited, moved or deleted outside the repo you work in; any file on another machine; a backup you made |
| **service** | a systemd / launchd / Windows service started, stopped, restarted, enabled, disabled, installed |
| **schedule** | crontab, systemd timer, launchd agent, Task Scheduler, an autostart entry; an agent's own cron, loop or wake-up |
| **kernel / net** | firewall rules (iptables, nft, pf, Windows firewall), sysctl and `/proc/sys`, routes, interfaces, MTU, addresses, kernel modules |
| **package / binary** | a package or tool installed, a binary replaced, a driver |
| **account / permission** | users, groups, sudoers, ownership or modes outside the repo, `authorized_keys`, a token |
| **process / container** | anything left running after the turn (background jobs, `nohup`, containers, VMs); a process killed, yours or by accident |
| **git / outward** | commits on a shared branch, pushes, branches, tags, releases, a PR / MR / issue comment, a published page, a message or card |

Not a footprint: reading; edits inside a repo before they are committed (the diff shows them); scratch files of the
task in its own temp folder (name the folder once).

## Show it

At the end of every turn that left one, a plain table, one row per footprint, grouped by machine:

```
| Machine | Kind | What (path · unit · rule) | Before → After | Survives reboot? | Undo |
```

- **Before → After:** read the state before you change it; that read is the Before.
- **Survives reboot?** is the physical boundary, so be exact:
  - *live only*: kernel or process state nobody puts back (a rule added by hand, a `/proc/sys` write, a route, a
    running process): gone at reboot;
  - *re-applied by X*: live state a file on disk puts back at every start: name the file and who runs it; that file
    is the real footprint;
  - *on disk*: a file, an enabled unit, a crontab line: stays until removed;
  - *outside*: pushed, published, sent: cannot be fully taken back (say so).
- **Undo:** the exact command or the backup to restore, or "cannot (outside)".
- Nothing left: say **"no footprint"** in one line, so silence never has to be guessed.
- **A mistake is a footprint too** (a process a too-wide `pkill` killed, a file a tool removed, a claim that turned
  out wrong): show it with its repair, never hide it.

## The core part is the physical change itself, not its description

Under the table, show the change as it now exists on the machine, **read back after the change**, so it shows what
is there, not what you meant to write (the owner, 2026-12-12: "the core part is physical side change, but not the
descript"):

- a file: `diff -u <backup> <file>` or `git diff`, only the changed hunks;
- a firewall rule: the line as the kernel lists it (`iptables -S`, `nft list ruleset`);
- a sysctl: its value before and after;
- a schedule: the crontab line, `systemctl cat <timer>`, the plist, the scheduled task's action;
- a service: `systemctl cat <unit>` for a new or changed unit, then `is-enabled` / `is-active`;
- code: the hunks that decide the behaviour, with `file:line`; never the whole diff, never nothing.

One sentence may say what it does; prose never stands in for the lines.

## Keep the ledger

Append each footprint **as it happens** (a crash, a compaction or a new generation must not lose it) to the owner's
footprint ledger, one file per day, one line each:

```
- HH:MMZ · <session> · <machine> · <kind> · <what> · <before → after> · <survives> · undo: <how>
```

The owner's own `brahman-footprint.local.md` names where the ledger lives. A correction is a new line that says which
earlier line was wrong; never rewrite the record. No secrets or key material in it. The chief and the release
managers read the ledger, not transcripts, to tell the owner what changed.

## Before a footprint

- Read the current state first; for a risky change, copy the target beside it (`<file>.bak-<YYYYMMDD>`) and name the
  copy in Undo.
- A change to the path you reach the machine by (network, ssh, firewall, a VPN): open a second path first and check it
  after.
- The footprint shows what was done; it never replaces the owner's go for sudo, restarts, reboots, new schedules,
  deletions or anything outward.
