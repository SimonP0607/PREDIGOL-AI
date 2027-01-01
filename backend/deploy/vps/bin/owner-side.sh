#!/usr/bin/env bash
# What this server leaves for the owner's bot (OPS-052, for UX-603): the row `server` of audit.owner_side, written over. He asks the bot how PrediGol is, and the process
# that answers him cannot see the machine. The hour of the newest copy that is proven off the server, how full the disk is and until what day it lasts, and the failures of
# the last seven days: how many, the longest one in minutes and how many go on. Figures and hours: never a name, nor the text of an alert.
#
#   bin/owner-side.sh [--dry-run]      --dry-run says the row and writes nothing
#
# The monitor runs it once an hour (healthcheck.sh). It writes as the owner of the database, as the register of incidents does. Where the table is not there (migration 0218)
# there is nothing to do. Whatever goes wrong is a line in the log and no more: the bot leaves out what is not said, and what is older than 30 hours.
# State: state/owner-side.json, the row as it was written the last time. While it is recent, the Monday summary of the server is the bot's (weekly-summary.sh).
# Environment (tests): OWNER_SIDE_NOW (epoch), OWNER_SIDE_PSQL (the psql command to use instead of the compose one).
set -Euo pipefail
HERE="$(dirname "$(readlink -f "$0")")"
# shellcheck source=bin/lib.sh
. "$HERE/lib.sh"

DRY=0; [[ "${1:-}" == "--dry-run" ]] && DRY=1
NOW=${OWNER_SIDE_NOW:-$(date +%s)}
since="$(date -u -d "@$(( NOW - 7 * 86400 ))" +%FT%TZ)"

# What failed, and not what is told once because somebody came in or changed something (alerts_lib.sh, _A_ONCE); nor the small ones
FAILURE='(.severity // .sev) as $s | ($s == "SEV1" or $s == "SEV2") and (.key | test("^(ssh[.]login|group[.]admin|host[.]restarted|auth[.](newdevice|privileged|locked))$") | not)'
week="$({ cat "$STATE/incidents.jsonl" 2> /dev/null || true; } | jq -ncR --arg since "$since" "[inputs | fromjson? | select(type == \"object\" and (.key | type) == \"string\" and (.at // \"\") >= \$since) | select($FAILURE)]
  | {faults: (map(select(.event == \"open\")) | length), longest_min: (map(select(.event == \"close\") | .minutes // 0) | max)}" 2> /dev/null)" || week='{}'
open="$(jq -c "[to_entries[] | .value + {key: .key} | select($FAILURE)] | length" "$STATE/alerts.json" 2> /dev/null)" || open=0

read -r free disk < <(df -Pk "$PREDIGOL_DATA" | awk 'NR==2 { gsub("%", ""); print $4, $5 }')
until_day=""
if days="$(restore_days_left $(( free + $(restore_tests_kb) )) 2> /dev/null)"; then until_day="$(date -u -d "@$(( NOW + days * 86400 ))" +%F)"; fi

row="$(jq -nc --arg copy "$(offsite_verified_at)" --argjson disk "${disk:-null}" --arg until "$until_day" --argjson week "${week:-{\}}" --argjson open "${open:-0}" \
  '{backup_at: $copy, disk_pct: $disk, disk_until: $until} + $week + {open: $open} | with_entries(select(.value != null and .value != ""))')" || { log "owner-side: the row could not be made"; exit 1; }
if (( DRY )); then echo "$row"; exit 0; fi

psql_owner() {
  if [[ -n "${OWNER_SIDE_PSQL:-}" ]]; then
    # shellcheck disable=SC2086  # the test's command is several words on purpose
    $OWNER_SIDE_PSQL -X -qAt -v ON_ERROR_STOP=1 "$@"
  else compose exec -T postgres psql -U fbi -d fbi -X -qAt -v ON_ERROR_STOP=1 "$@"; fi
}
# The row travels as a value of psql, which quotes it; the EXECUTE is so that a server without the table does not fail to read the sentence
said="$(psql_owner -v row="$row" -f - 2>&1 << 'SQL'
SET lock_timeout = '3s';
SET statement_timeout = '15s';
SELECT set_config('fbi.owner_side', :'row', false) \g /dev/null
DO $side$ BEGIN
  IF to_regclass('audit.owner_side') IS NOT NULL THEN
    EXECUTE 'INSERT INTO audit.owner_side (part, at, payload) VALUES (''server'', now(), $1)
             ON CONFLICT (part) DO UPDATE SET at = EXCLUDED.at, payload = EXCLUDED.payload' USING current_setting('fbi.owner_side')::jsonb;
  END IF;
END $side$;
SELECT to_regclass('audit.owner_side') IS NOT NULL;
SQL
)" || { log "owner-side: the database did not take it; the next hour tries again"; exit 1; }
if [[ "$(tail -n 1 <<< "$said")" == t ]]; then printf '%s\n' "$row" > "$STATE/owner-side.json.tmp" && mv -f "$STATE/owner-side.json.tmp" "$STATE/owner-side.json"; fi
