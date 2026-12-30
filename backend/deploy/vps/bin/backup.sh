#!/usr/bin/env bash
# Daily backup of the database: one consistent pg_dump, verified, described, rotated, and - when configured -
# encrypted and copied off the server. The RAW store is not in it: it is append-only evidence, copied off the
# server as it is by bin/raw-sync.sh.
#
#   bin/backup.sh [--label NAME]
#
# The dump is written by pg_dump INSIDE the postgres container straight to the backups folder (bind-mounted at
# /backups): nothing streams through docker. Then:
#   - pg_restore --list reads the whole table of contents back;
#   - sha256 and size go into <name>.json, with the schema revision and the row counts of the key tables
#     in the very snapshot the dump is taken from (a restore must give those counts back: bin/restore-test.sh),
#     and every schema and append-only trigger of the database (AD-A07: the restore test proves each came back);
#   - only then is the file renamed from .partial to .dump.
# The copy of the night, the one with no label, is then restored for real (OPS-049).
# Exit 0 good, 1 failed (the partial file is removed, the previous dumps are untouched).
set -Eeuo pipefail
# shellcheck source=bin/lib.sh
. "$(dirname "$0")/lib.sh"
exclusive backup

LABEL=""
while [[ $# -gt 0 ]]; do
  case "$1" in
    --label) LABEL="-${2//[^A-Za-z0-9_-]/}"; shift 2 ;;
    *) echo "usage: $0 [--label NAME]" >&2; exit 2 ;;
  esac
done

KEY_TABLES=(core.fixtures core.fixture_results core.fixture_events core.fixture_live_states
  market.odds_snapshots market.final_prematch_odds market.historical_odds market.market_consensus
  raw.ingestion_payloads picks.picks picks.pick_results auth.users)

# AD-A07: every schema and every append-only trigger, so that the restore test can prove each came back - a new schema of the plan
# (news, say) is in the dump because pg_dump is given no list of schemas, and this is the proof that it is. One line of JSON; null when
# the database cannot answer (the manifest then says nothing, and the restore test checks nothing more than before).
catalog() {
  psql_q "SELECT jsonb_build_object(
    'schemas', (SELECT coalesce(jsonb_agg(nspname ORDER BY nspname), '[]'::jsonb) FROM pg_namespace
                 WHERE nspname NOT IN ('pg_catalog', 'information_schema') AND nspname NOT LIKE 'pg_toast%' AND nspname NOT LIKE 'pg_temp%'),
    'append_only', (SELECT coalesce(jsonb_agg(n.nspname || '.' || c.relname || ':' || t.tgname ORDER BY 1), '[]'::jsonb)
                      FROM pg_trigger t JOIN pg_class c ON c.oid = t.tgrelid JOIN pg_namespace n ON n.oid = c.relnamespace
                     WHERE NOT t.tgisinternal AND t.tgname LIKE '%append_only%'))"
}

# OPS-038: the dump, and the rows of the key tables in the dump's OWN snapshot (one line of JSON). They were counted before and after it,
# and a table that loses rows in those seconds can be, in the dump, below both counts: on 27 Dec 2026 a good copy failed its restore test
# for one row of core.fixture_events, and the deploy it was for stopped after 100 minutes. One session does it all: it exports its snapshot,
# counts, and starts pg_dump on that snapshot from inside the container (it waits idle while pg_dump works: no timeout may end it).
# SHELL_ERROR is pg_dump's own answer (psql 16), and the division by zero is how a script of psql ends with an error.
dump_and_count() {
  local parts=() t
  for t in "${KEY_TABLES[@]}"; do parts+=("'$t', (SELECT count(*) FROM $t)"); done
  compose exec -T postgres psql -U fbi -d fbi -v ON_ERROR_STOP=1 -qAtX <<SQL
SET idle_in_transaction_session_timeout = 0;
BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;
SELECT pg_export_snapshot() AS snapshot \gset
SELECT json_build_object($(IFS=,; echo "${parts[*]}"));
\setenv DUMP_SNAPSHOT :snapshot
\! pg_dump -U fbi -d fbi --snapshot="\$DUMP_SNAPSHOT" --format=custom --compress=6 --file="/backups/$NAME.dump.partial"
\if :SHELL_ERROR
SELECT 1/0 AS pg_dump_failed;
\endif
COMMIT;
SQL
}

# What the owner reads when it fails (OPS-039): what was lost, which copy there is, and whom to tell. Without another one on this disk it cannot wait.
say_it_failed() {
  local before what="La copia de seguridad de hoy falló."
  case "$LABEL" in "") ;; -pre-deploy*) what="Falló la copia de seguridad de antes de publicar un cambio, y el cambio no salió." ;; *) what="Una copia de seguridad falló." ;; esac
  before="$(other_copy "$NAME")"
  if [[ -n "$before" ]]; then notify "$what La anterior es de $before y sigue guardada. Díselo a Seguridad."
  else LOUD=1 notify "$what En el servidor no hay otra. Díselo a Seguridad ahora."; fi
}

STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
NAME="predigol-${STAMP}${LABEL}"
PARTIAL="$DB_BACKUPS/$NAME.dump.partial"
AGE_FILE="$DB_BACKUPS/$NAME.dump.age"
# The encrypted copy is removed on failure too: it is as big as the dump and would otherwise stay until the next disk cleanup.
# By the script itself and not by the subshell of a pipeline or of a $(...), where `set -E` fires it too: one message, and nothing removed under whoever still writes it.
trap '(( BASHPID != $$ )) || { rm -f "$PARTIAL" "$AGE_FILE" "$DB_BACKUPS/$NAME.json.up" "$DB_BACKUPS/$NAME.json.new" "$STATE"/offsite*.json.new; log "backup FAILED"; ping_hc "${HC_PING_BACKUP:-}" fail; say_it_failed; }' ERR

ping_hc "${HC_PING_BACKUP:-}" start
log "backup $NAME: counting and dumping, in one snapshot"
revision="$(psql_q "SELECT version_num FROM public.alembic_version")"
cat_json="$(catalog)"
jq -e 'type == "object"' <<< "${cat_json:-null}" > /dev/null 2>&1 || cat_json=null
started=$(date +%s)
counted="$(dump_and_count || exit 1)"
seconds=$(( $(date +%s) - started ))
jq -e 'type == "object" and length > 0 and all(.[]; type == "number")' <<< "$counted" > /dev/null
compose exec -T postgres pg_restore --list "/backups/$NAME.dump.partial" > /dev/null
sha="$(sha256sum "$PARTIAL" | cut -d' ' -f1)"
bytes="$(stat -c %s "$PARTIAL")"
version="$(compose exec -T postgres pg_dump --version | tr -d '\r')"
mv "$PARTIAL" "$DB_BACKUPS/$NAME.dump"
chmod 600 "$DB_BACKUPS/$NAME.dump"
cat > "$DB_BACKUPS/$NAME.json" <<JSON
{"name": "$NAME", "file": "$NAME.dump", "created_at": "$(date -u +%FT%TZ)", "seconds": $seconds,
 "bytes": $bytes, "sha256": "$sha", "alembic_revision": "$revision", "pg_dump": "$version",
 "counts_before": $counted, "counts_after": $counted, "catalog": $cat_json}
JSON
log "backup $NAME: $bytes bytes in ${seconds}s, sha256 ${sha:0:16}, revision $revision"

# Off the server, encrypted with the owner's age public key (the private key never touches this machine), then CHECKED
# there (each object exists with the size just written) before anything local may be rotated out.
#
# The bucket keeps three tiers, each under its own prefix with its own bucket lock and lifecycle rule (the owner sets
# them in R2; README, "Copias fuera del servidor"):
#   dumps/daily/    every dump that goes off the server (the timer's; a deploy's only by label, see below);
#   dumps/weekly/   the timer's dump of a Sunday;
#   dumps/monthly/  the timer's dump of the 1st of a month.            (bin/offsite-tiers.sh decides, from the name alone)
# Nothing in this script ever deletes anything there: the lock would refuse it, and the lifecycle rule ages the copies
# out by itself. The remote must be the bucket itself (r2:<bucket>): the locks are by prefix from the bucket's root.
#
# SEG-005: the dumps a DEPLOY takes (label pre-deploy-*, auto-*, ...) stay on this server: they are there to go back after a
# bad deploy, the timer's dump of the same day is the off-server copy, and with several deploys a day each copy would be
# 4 GB more, locked 14 days in the bucket. Labels matching BACKUP_OFFSITE_LABELS (an extended regex on the label without its
# dash; by default r2-*, manual*, offsite*) and every dump of the timer (no label) do go. A skipped dump is marked, so that
# the rotation does not keep it waiting for a copy that is not coming.
offsite=0
offsite_wanted=0
if [[ -n "${BACKUP_RCLONE_REMOTE:-}" && -n "${BACKUP_AGE_RECIPIENT:-}" ]]; then
  offsite=1
  if [[ -z "$LABEL" || "${LABEL#-}" =~ ${BACKUP_OFFSITE_LABELS:-^(r2-|manual|offsite)} ]]; then offsite_wanted=1; fi
fi
if (( offsite && ! offsite_wanted )); then
  jq --arg at "$(date -u +%FT%TZ)" '. + {offsite: {skipped: "deploy dump: stays on the server; the daily timer dump goes off it", at: $at}}' \
    "$DB_BACKUPS/$NAME.json" > "$DB_BACKUPS/$NAME.json.new"
  mv "$DB_BACKUPS/$NAME.json.new" "$DB_BACKUPS/$NAME.json"
  log "off-server copy not made for $NAME (a deploy's dump, label ${LABEL#-}); the timer's daily dump is the one copied"
elif (( offsite )); then
  mapfile -t tiers < <("$KIT/bin/offsite-tiers.sh" "$NAME")
  age -r "$BACKUP_AGE_RECIPIENT" -o "$AGE_FILE" "$DB_BACKUPS/$NAME.dump"
  age_bytes="$(stat -c %s "$AGE_FILE")"
  # The encrypted file's own hash goes into the manifest the bucket receives: whoever downloads the copy (the restore drill,
  # r2-setup.sh) can prove it is bit for bit what was uploaded BEFORE decrypting it, which needs the private key.
  age_sha="$(sha256sum "$AGE_FILE" | cut -d' ' -f1)"
  tiers_json="$(printf '%s\n' "${tiers[@]}" | jq -R . | jq -sc .)"
  jq --arg remote "$BACKUP_RCLONE_REMOTE/dumps/daily/$NAME.dump.age" --argjson bytes "$age_bytes" --arg sha "$age_sha" \
    --argjson tiers "$tiers_json" '. + {offsite: {remote: $remote, bytes: $bytes, age_sha256: $sha, tiers: $tiers}}' \
    "$DB_BACKUPS/$NAME.json" > "$DB_BACKUPS/$NAME.json.up"
  for tier in "${tiers[@]}"; do
    dest="$BACKUP_RCLONE_REMOTE/dumps/$tier"
    rclone copyto --immutable --s3-chunk-size 32M --s3-upload-concurrency 4 "$AGE_FILE" "$dest/$NAME.dump.age"
    remote_bytes="$(rclone lsjson "$dest/$NAME.dump.age" | jq -r '.[0].Size // -1')"
    if [[ "$remote_bytes" != "$age_bytes" ]]; then
      log "off-server copy NOT verified in $tier ($remote_bytes bytes there, $age_bytes here)"; false
    fi
    # The manifest travels with it: a restore on another machine compares its counts with these.
    rclone copyto --immutable "$DB_BACKUPS/$NAME.json.up" "$dest/$NAME.json"
    log "copied off the server to $dest/ (age-encrypted, $age_bytes bytes, checked)"
  done
  # Only now, with every tier in place and its size checked, is the copy "verified" - rotate-dumps.sh looks for this mark.
  jq --arg at "$(date -u +%FT%TZ)" '.offsite.verified_at = $at' "$DB_BACKUPS/$NAME.json.up" > "$DB_BACKUPS/$NAME.json.new"
  mv "$DB_BACKUPS/$NAME.json.new" "$DB_BACKUPS/$NAME.json"
  # The proof outlives the dump (SEG-013): this manifest rotates out with it, state/offsite.json stays until the next copy replaces it.
  jq '{dump: .name} + .offsite + {dump_sha256: .sha256, alembic_revision}' "$DB_BACKUPS/$NAME.json" > "$STATE/offsite.json.new"
  mv "$STATE/offsite.json.new" "$STATE/offsite.json"
  # And the one kept for a year, until the next: what is emptied once a month has to be in it (BE-156, bin/maint.sh).
  if [[ " ${tiers[*]} " == *" monthly "* ]]; then cp "$STATE/offsite.json" "$STATE/offsite-monthly.json.new"; mv "$STATE/offsite-monthly.json.new" "$STATE/offsite-monthly.json"; fi
  rm -f "$AGE_FILE" "$DB_BACKUPS/$NAME.json.up"
else
  log "NOTE: no off-server copy configured (BACKUP_RCLONE_REMOTE + BACKUP_AGE_RECIPIENT): this dump exists only here"
fi

# Rotation on this server (bin/rotate-dumps.sh): the newest BACKUP_KEEP_DAILY dumps, the newest of each of the last
# BACKUP_KEEP_DAILY days and of each of the last BACKUP_KEEP_WEEKLY ISO weeks. With an off-server copy configured, a
# dump whose copy was never checked is KEPT - until a newer dump has been copied, and for the newest BACKUP_KEEP_UNVERIFIED
# (6) only: it may be the only one, but the disk is not unlimited.
# The dump the last restore test passed on stays whatever else rotates (OPS-005): never a proved dump out for an unproved one.
# So does the one being tested right now (OPS-036). It is read BEFORE the proved one: a test that ends in between has already written its result.
testing="$(testing_now)"
proved="$(jq -r 'select(.passed == true and ((.failures // []) | length == 0)) | .dump // empty' "$STATE/restore-test.json" 2> /dev/null || true)"
rotated="$("$KIT/bin/rotate-dumps.sh" "$DB_BACKUPS" "${BACKUP_KEEP_DAILY:-3}" "${BACKUP_KEEP_WEEKLY:-2}" "$offsite" "${BACKUP_KEEP_UNVERIFIED:-6}" "$proved" "$testing")"
while IFS= read -r line; do [[ -n "$line" ]] && log "$line"; done <<< "$rotated"

# Off the server there is no retention loop any more: the bucket's lifecycle rules age the copies out (daily 15 days,
# weekly 57, monthly 396) and its locks forbid anything else. What this script CAN do is notice that a rule is missing:
# a copy far past its tier's keep is a copy R2 would bill for, for ever. A warning only; the backup itself succeeded.
if (( offsite && offsite_wanted )); then
  stale_check() {  # stale_check TIER DAYS
    local n
    n="$(rclone lsf --use-server-modtime --min-age "${2}d" --include 'predigol-*.dump.age' "$BACKUP_RCLONE_REMOTE/dumps/$1/" 2> /dev/null | wc -l || true)"
    if (( n > 0 )); then
      log "WARNING off-server: $n copy(ies) in dumps/$1/ older than ${2} days - is the lifecycle rule missing?"
      notify "Fuera del servidor quedan copias más viejas de lo que deberían. No se pierde nada. Díselo a Seguridad."$'\n'"R2, dumps/$1/: $n de más de ${2} días"
    fi
  }
  stale_check daily $(( ${BACKUP_REMOTE_DAYS:-14} + 4 ))
  stale_check weekly $(( 7 * (${BACKUP_REMOTE_WEEKS:-8} + 1) + 4 ))
  stale_check monthly $(( 31 * (${BACKUP_REMOTE_MONTHS:-12} + 1) + 4 ))
  # The secrets of the server, sealed for the owner, when they have changed (OPS-047): with a copy of the database and without them, a new server has to be given every key
  # again, and the point-in-time copies cannot be read at all. A failing one never fails the backup.
  if [[ -z "$LABEL" ]]; then
    "$KIT/bin/secrets-export.sh" --off-server < /dev/null || {
      log "WARNING off-server: the sealed secrets did NOT go"
      notify "Las claves del servidor cambiaron y su copia cifrada no pudo salir. No se pierde nada: se intenta otra vez mañana. Si vuelve a pasar, díselo a Seguridad."$'\n'"secrets-export.sh --off-server"
    }
  fi
  # Once a week, on the Sunday copy: the locks still refuse a delete and an overwrite (bin/r2-lock-check.sh). Its verdict
  # lands in state/lock-check.json, which healthcheck.sh reads; a failing check never fails the backup.
  if [[ -z "$LABEL" && " ${tiers[*]} " == *" weekly "* ]]; then
    "$KIT/bin/r2-lock-check.sh" || { log "WARNING off-server: the bucket-lock check FAILED"; LOUD=1 notify "Las copias de fuera del servidor se podrían borrar: su candado no respondió bien. Díselo a Seguridad ahora."$'\n'"r2-lock-check.sh"; }
  fi
fi
trap - ERR
ping_hc "${HC_PING_BACKUP:-}"

# OPS-049: the copy of the night is restored that same night, as soon as it is made, and not one night a week: by its own unit, so with its priority, its lock and its notice to
# the owner, and nothing of it fails the copy. The release that comes the next morning then goes with a copy already proven (OPS-028) instead of making and testing its own, an
# hour and a half with the page being read. If a test runs already, it is of a copy just made: that one will do.
if [[ -z "$LABEL" ]] && command -v systemctl > /dev/null && systemctl cat predigol-restore-test.service > /dev/null 2>&1; then
  if ! flock -n "$STATE/restore-test.lock" true; then log "the restore test of $NAME: another one is running, not started"
  elif systemctl start --no-block predigol-restore-test.service; then log "the restore test of $NAME has been started"
  else log "WARNING the restore test of $NAME could not be started"; fi
fi
