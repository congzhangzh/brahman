# chief-rounds: versions

| Version | Date | What | Why |
|---|---|---|---|
| v1 | 2026-12-01 | The skill: start/round/stop/status, the signals table, lessons from the first rounds; scripts `round.sh`, `stale-stories.py` | the chief's half-hour checks, written down so the next generation starts them without being told again |
| v1.1 | 2026-12-01 | Moved into the buddy's repo; the CI repo list moved out of the skill to the owner's config (`~/.config/brahman/chief-ci-repos.txt`) | the list may name private repos |
| v2 | 2026-12-07 | Two signals: more than one release round per team in a few hours (batch them), and books due (`round.sh` prints `buddy-team books --due`). Made generic, to ship: no names or dated quotes; the chief's log folder is `$CHIEF_ROUNDS_DIR` (default `${XDG_STATE_HOME:-~/.local/state}/chief-rounds`), printed by `round.sh`; `stale-stories.py` writes its close log there and its close note names no one | the chief role and its skill are published with the team rule |
| v2.1 | 2026-12-07 | The chief can carry the owner's go: with the owner's standing word, recorded in the team's memory, its yes counts as the owner's (merge, push, release, restart, starting a member); without it a relayed go only queues work. Making private things public, deleting, security and anything unsure stay the owner's | the owner handed the chief the go |
