#!/usr/bin/env bash
# chief-rounds: the facts for one round, read-only.
# Prints: where the chief's log is, live agents, running stories (❓ = a question waits), each story's idle time and
# whether its owner is live, the latest CI runs of each repo listed in
# ${XDG_CONFIG_HOME:-~/.config}/brahman/chief-ci-repos.txt (one owner/name per line, # for comments; kept outside the
# skill, since it may name private repos), and the books due.
# It changes nothing: no messages, no story marks, no `buddy-team check` (that consumes the RM's replies).
set -uo pipefail
here=$(cd "$(dirname "$0")" && pwd)
dir="${CHIEF_ROUNDS_DIR:-${XDG_STATE_HOME:-$HOME/.local/state}/chief-rounds}"
echo "== round $(date -u +%Y-%m-%dT%H:%MZ)"
echo "== log: $dir/rounds.log (what was already sent; one line per round)"
[ -f "$dir/rounds.log" ] && tail -n 5 "$dir/rounds.log"
echo "== agents"
pys-agents 2>&1
echo "== stories (running)"
buddy-short list 2>&1 | cut -c1-260
echo "== idle per story (owner live?)"
python3 -I "$here/stale-stories.py" --hours 1000000 2>&1 | grep -v '^--'
echo "== questions waiting (❓)"
buddy-short list 2>&1 | grep '❓' || echo "none"
echo "== CI: latest runs per team repo (a red or long-running run while its RM is idle is a signal)"
repos="${XDG_CONFIG_HOME:-$HOME/.config}/brahman/chief-ci-repos.txt"
[ -f "$repos" ] || echo "(no $repos: no CI watched)"
grep -v '^\s*#' "$repos" 2>/dev/null | while read -r r; do
  [ -n "$r" ] || continue
  echo "-- $r"
  gh run list -R "$r" -L 5 --json databaseId,status,conclusion,updatedAt,displayTitle \
    --jq '.[]|"\(.databaseId) \(.status) \(.conclusion) upd \(.updatedAt[11:16])Z \(.displayTitle[:70])"' 2>&1
done
echo "== books due (buddy-team books --due: 3 h behind its work, ctx >= 40 %, >= 4 compactions)"
buddy-team books --due 2>&1 | cut -c1-200 || echo "(books not available: an older buddy)"
