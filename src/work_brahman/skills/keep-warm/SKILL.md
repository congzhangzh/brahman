---
name: keep-warm
description: Keep idle Claude Code sessions' prompt caches warm by pinging each one only when its cache is about to expire (not on a fixed timer, never waking it to work). A script finds who is due; the agent sends one short SendMessage to each, logs it, and schedules the next check at the exact time the next session falls due. Use for "/keep-warm", "keep the build team alive", "ping them to keep the cache", "keep warm while I'm away", and to stop or show it. Args: [--group G]... [--name N]... [--all] [--ttl 60] [--lead 20] [--rewarm] | stop | status.
---

# keep-warm: ping as needed to keep the cache warm

**Needs:** py-screen (`pys-agents`, to see which sessions are idle and where their transcripts are), and Claude
Code's SendMessage (the ping) and CronCreate / CronList / CronDelete (the next check). Without pys the script says
so and exits 0: there is nothing to keep warm.

## Why and how it works

A Claude Code session's prompt cache lives for a **TTL** (often 1 hour) after its last model call. When a paused
session is resumed after that, its whole context is written to the cache again at full price; within the TTL it is
read from the cache at a fraction of the price. A **ping** (one cross-session message) makes the session run one
short turn, which renews its cache for another TTL. So a ping is *needed* only when a session is idle and its cache is
about to expire: not before (a wasted turn), not after (the cache is gone and the ping pays the full rebuild).

`scripts/keep_warm.py due` decides that from facts: `pys-agents --json` (who is idle) and the time of each session's
last model reply in its transcript. Verdicts: **DUE** (idle ≥ ttl − lead min: ping now), **warm** (not yet),
**cold** (≥ ttl: skipped unless `--rewarm`), **busy** (its own work keeps it warm), **self** (never).

Cost: each ping is one small turn in that session, reading its context from the cache. Keep warm only the sessions
the owner will come back to: a session that has handed its work to a successor needs no ping.

## Start (or one tick): `/keep-warm --group build` (or `--name a --name b`, or `--all`)

`<skill>` below is this skill's folder (where this SKILL.md is).

1. `python3 <skill>/scripts/keep_warm.py due <scope>`
2. For each name under "due now": `SendMessage(to=<name>, message=<the ping text it prints>)`. Nothing else in the
   message; never a task, never a question.
3. `python3 <skill>/scripts/keep_warm.py log "<scope>: pinged <names> | cold <names>"`
4. If it prints a **next check**: first remove any pending keep-warm job (`CronList`, then `CronDelete` each job
   whose prompt starts with `/keep-warm`), then `CronCreate(cron=<the "cron, local" it prints>, recurring=false,
   prompt="/keep-warm <the same scope args>")`. One pending job at a time; each tick schedules the next. If it prints
   "none", schedule nothing: the chain ends by itself.
5. Say one line to the owner only on the first start, on `stop`, or when something is wrong (a send fails, a session
   refuses, a rate limit). A tick that only pinged is silent.

## `stop`: `CronList`, `CronDelete` every job whose prompt starts with `/keep-warm`, log "stopped", one line to the owner.

## `status`: run `due <scope>` (the scope from the pending job's prompt, `CronList`), show its table and the next check.

## Rules

- **The owner's ask only.** Run it when the owner asks (or on a pending tick of a chain the owner started). Jobs are
  session-only: they end when this session ends.
- **Never wake a session to work.** The ping says: no work, no reply, not the owner's message. If a pinged session
  starts working anyway, tell the owner; don't ping it again.
- **A known catch: voice hooks.** A cross-session message is a turn in the receiver, so a Stop hook that checks
  "did this turn speak?" (a voice tutor's, say) can ask it to speak. The ping text tells it not to speak. If a pinged
  session speaks anyway, tell the owner: the clean fix is in that hook (skip its check for peer messages).
- **Cold sessions** are not pinged by default: the cache is already gone. `--rewarm` only on the owner's word
  ("warm them up again").
- The ping log: `$XDG_STATE_HOME/keep-warm/pings.log` (default `~/.local/state/keep-warm/pings.log`).
