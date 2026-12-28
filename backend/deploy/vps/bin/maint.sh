#!/usr/bin/env bash
# The owner's daily maintenance (predigol-maint.timer, 05:30 UTC), as the database owner:
#   - odds partitions three months ahead (the worker may not create them: least privilege);
#   - the grants re-applied (idempotent: covers anything a migration added);
#   - retention of operational leftovers ONLY (scripts/db_maintenance.py: old revoked sessions, per-minute
#     request counters) - refused unless a verified backup is younger than 26 h; every removal is recorded;
#   - the names of the search box refreshed (core.search_entries: only its owner may; about three minutes, readers
#     keep the previous rows meanwhile);
#   - Cloudflare's ranges refreshed when the site is behind it (PREDIGOL_CLOUDFLARE=1);
#   - and apart, once all that has said that it is done: of the matches already played, only the last prices (BE-156; FBI_ODDS_SETTLED=last).
#
#   bin/maint.sh            do it
#   bin/maint.sh --dry-run  show what retention would remove
set -Eeuo pipefail
# shellcheck source=bin/lib.sh
. "$(dirname "$0")/lib.sh"
exclusive maint

confirm=--confirm
[[ "${1:-}" == --dry-run ]] && confirm=""
# With `set -E` a trap fires first inside the subshell of a pipeline or of a $(...), and then here again: the owner reads it once (OPS-042).
trap '(( BASHPID != $$ )) || { log "maintenance FAILED"; ping_hc "${HC_PING_MAINT:-}" fail; notify "El mantenimiento de la noche falló. La página sigue igual. Díselo a Seguridad."; }' ERR
ping_hc "${HC_PING_MAINT:-}" start
apply_grants
ops python -m scripts.db_maintenance all $confirm --backups /backups | tee "$STATE/maint.log"
if [[ "${PREDIGOL_CLOUDFLARE:-0}" == 1 && -n "$confirm" ]]; then
  "$(dirname "$0")/cloudflare-ips.sh" trust > /dev/null
  [[ -s /etc/predigol/cloudflare-ranges ]] && "$(dirname "$0")/cloudflare-ips.sh" firewall > /dev/null
fi
trap - ERR
log "maintenance done"
ping_hc "${HC_PING_MAINT:-}"

# On the 2nd of a month this waits for the copies of the day (05:35 UTC) and can take half an hour: more than what the check of the maintenance waits, so it comes after its
# ping and its failure is another one. Any other day, or without the owner's word, a second. A deploy waits for the lock, as for the rest. Its rehearsal is asked for by name.
[[ -n "$confirm" ]] || exit 0
# What goes has to be in a copy that stays a year off the server, the one of the 1st: without it checked there, nothing goes (OPS-042).
year_copy="$(jq -r 'select(.verified_at != null) | .dump // empty' "$STATE/offsite-monthly.json" 2> /dev/null || true)"
ops python -m scripts.db_maintenance prices --confirm --backups /backups --year-copy "$year_copy" | tee "$STATE/prices.log" || {
  log "prices of the matches played FAILED"
  notify "No se pudieron vaciar las cuotas de los partidos ya jugados. No se perdió nada y mañana se intenta otra vez. Díselo a Seguridad."
  exit 1
}
