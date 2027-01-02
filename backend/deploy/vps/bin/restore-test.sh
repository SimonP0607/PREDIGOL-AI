#!/usr/bin/env bash
# Proof that the newest dump restores, every night when it has just been made (bin/backup.sh, OPS-049): into a THROWAWAY PostgreSQL container with no network, never the
# live server (a restore test on the live server once held it for five hours and stopped the capture).
#
#   bin/restore-test.sh [DUMP_NAME]          (default: the newest predigol-*.dump, unless it is the one that passed within the day: see below)
#
# Checks: the file's sha256 is the one recorded at backup time; pg_restore succeeds; the schema revision comes
# back; every key table holds exactly what the backup counted in the dump's own snapshot (OPS-038; the two counts of a manifest
# are then the same, and one from before has two: between the smaller and the larger, OPS-011); every schema and every append-only trigger the backup named came back (AD-A07). The result goes to $PREDIGOL_DATA/state/restore-test.json. Exit 0 passed, 1 failed.
set -Eeuo pipefail
# shellcheck source=bin/lib.sh
. "$(dirname "$0")/lib.sh"
exclusive restore-test

NAME="${1:-$(find "$DB_BACKUPS" -maxdepth 1 -name 'predigol-*.dump' -printf '%f\n' | sort -r | head -n 1)}"
NAME="${NAME%.dump}"
DUMP="$DB_BACKUPS/$NAME.dump"
MANIFEST="$DB_BACKUPS/$NAME.json"
[[ -f "$DUMP" && -f "$MANIFEST" ]] || { log "restore-test: no dump with its manifest ($NAME)"; exit 1; }
# Nobody named one, and the newest has already passed within the day and is still the same file: there is nothing to prove again (OPS-042). On Monday 28 Dec 2026 the weekly
# test began two minutes after a deploy had proved that very dump, and the deploy waited 45 minutes for it. To test it all the same: by its name.
if (( $# == 0 )) && jq -e --arg dump "$NAME" --argjson since "$(( $(date +%s) - 86400 ))" \
     '.dump == $dump and .passed == true and ((.failures // []) | length == 0) and (.tested_at | fromdateiso8601) >= $since' "$STATE/restore-test.json" > /dev/null 2>&1 \
   && [[ "$(sha256sum "$DUMP" | cut -d' ' -f1)" == "$(jq -r .sha256 "$MANIFEST")" ]]; then
  log "restore-test: the newest copy, $NAME, passed at $(jq -r .tested_at "$STATE/restore-test.json") and has not changed: nothing to prove again"
  ping_hc "${HC_PING_RESTORE_TEST:-}"
  exit 0
fi
echo "$NAME" > "$STATE/restore-test.now"   # which one, for as long as this holds its lock: a copy that ends meanwhile leaves it alone (lib.sh, testing_now)
BOX="predigol-restore-test"
RESULT="$STATE/restore-test.json"
LOW="$STATE/restore-test.low" WATCH=""
failures=()
fail() { failures+=("$1"); log "  FAIL $1"; }
# -v: the postgres image declares its data folder a VOLUME, so `docker rm -f` alone left every restored copy behind as
# an anonymous volume - seven of them, 78 GB, 40 % of the server's disk between 9 and 13 Oct 2026.
cleanup() { [[ -z "$WATCH" ]] || kill "$WATCH" 2> /dev/null || true; docker rm -f -v "$BOX" > /dev/null 2>&1 || true; }
trap cleanup EXIT

ping_hc "${HC_PING_RESTORE_TEST:-}" start
started=$(date +%s)
log "restore-test $NAME"
want_sha="$(jq -r .sha256 "$MANIFEST")"
got_sha="$(sha256sum "$DUMP" | cut -d' ' -f1)"
[[ "$want_sha" == "$got_sha" ]] || fail "sha256 differs from the backup's record"

# The restored copy needs about the live database's size on this disk: skip (and say so) rather than fill it.
free_now() { df -Pk /var/lib/docker | awk 'NR==2 {print $4}'; }
need_kb="$(restore_need_kb)"
free_kb="$(free_now)"
if (( free_kb < need_kb )); then
  log "restore-test SKIPPED: $(( free_kb / 1048576 )) GB free, $(( need_kb / 1048576 )) GB needed"
  jq -n --arg dump "$NAME" --arg at "$(date -u +%FT%TZ)" '{dump: $dump, tested_at: $at, passed: null, skipped: "not enough disk"}' > "$RESULT"
  notify "No se pudo probar la última copia de seguridad: falta sitio en el disco. La copia está hecha. Díselo a Seguridad."
  exit 0
fi

cleanup
pw="$(openssl rand -hex 16)"
# OPS-051: a server that goes away with its test keeps no journal of what pg_restore loads and indexes: nobody will recover it, and it was half of everything the test wrote on
# the disk where the live database is (7.4 GB for a copy of 2.3; now 3.7). What it restores and what is compared afterwards are the same.
NO_JOURNAL=(-c wal_level=minimal -c max_wal_senders=0 -c max_wal_size=4GB -c maintenance_work_mem=256MB)
docker run -d --name "$BOX" --network none --shm-size 256m -e POSTGRES_PASSWORD="$pw" -e POSTGRES_DB=restore \
  -v "$DB_BACKUPS:/backups:ro" postgres:16-alpine "${NO_JOURNAL[@]}" > /dev/null
ready=0
for _ in $(seq 1 90); do
  # The image starts a temporary server to initialise, then the real one: wait for the real one.
  if docker exec "$BOX" pg_isready -U postgres -d restore -q 2> /dev/null &&
     docker logs "$BOX" 2>&1 | grep -q "PostgreSQL init process complete"; then ready=1; break; fi
  sleep 2
done
(( ready )) || fail "the throwaway server did not start"
q() { docker exec "$BOX" psql -U postgres -d restore -qAtX -v ON_ERROR_STOP=1 -c "$1"; }

# The live database is on this disk too, and stops when it is full: with less than 6 GiB left the test gives up, whoever is filling it (OPS-034).
watch_disk() {
  local left
  while sleep "${RESTORE_TEST_LOOK:-5}" && kill -0 "$$" 2> /dev/null; do
    left="$(free_now)"
    if (( ${left:-0} < 6 * 1024 * 1024 )); then echo "${left:-0}" > "$LOW"; docker kill "$BOX"; return; fi
  done
}
if [[ ${#failures[@]} -eq 0 ]]; then
  rm -f "$LOW"
  watch_disk > /dev/null 2>&1 < /dev/null 9>&- &   # (without the lock of this test: it must not outlive it)
  WATCH=$!
  if docker exec "$BOX" pg_restore -U postgres -d restore --no-owner --no-privileges --jobs=2 \
       "/backups/$NAME.dump" > "$STATE/restore-test.log" 2>&1; then
    log "  pg_restore ok"
  elif [[ -s "$LOW" ]]; then
    fail "stopped with $(( $(< "$LOW") / 1048576 )) GB left on the disk, where the live database is too"
  else
    fail "pg_restore failed (see $STATE/restore-test.log)"
  fi
  kill "$WATCH" 2> /dev/null || true
  WATCH=""
fi
if [[ ${#failures[@]} -eq 0 ]]; then
  want_rev="$(jq -r .alembic_revision "$MANIFEST")"
  got_rev="$(q "SELECT version_num FROM public.alembic_version")"
  if [[ "$want_rev" == "$got_rev" ]]; then log "  revision $got_rev"; else fail "revision $got_rev, expected $want_rev"; fi
  while IFS=$'\t' read -r table lo hi; do
    # OPS-011: the bounds are the smaller and the larger of the two counts. A table can LOSE rows while the dump runs (a purge, a
    # prune: core.fixture_events went 3279639 -> 3279638 on 19 Nov 2026) and "between 3279639 and 3279638" failed a good restore.
    if [[ "$lo" =~ ^[0-9]+$ && "$hi" =~ ^[0-9]+$ ]] && (( hi < lo )); then swap=$lo; lo=$hi; hi=$swap; fi
    n="$(q "SELECT count(*) FROM $table")"
    if (( n < lo || n > hi )); then fail "$table: $n rows, expected between $lo and $hi"; else log "  $table: $n rows"; fi
  done < <(jq -r '.counts_before | to_entries[] | [.key, .value] | @tsv' "$MANIFEST" |
           while IFS=$'\t' read -r t lo; do printf '%s\t%s\t%s\n' "$t" "$lo" "$(jq -r --arg t "$t" '.counts_after[$t]' "$MANIFEST")"; done)
  # AD-A07: every schema and every append-only trigger the backup named came back. A manifest written before this check existed has
  # no "catalog": nothing more is checked for it.
  if jq -e '.catalog | type == "object"' "$MANIFEST" > /dev/null 2>&1; then
    got_schemas="$(q "SELECT nspname FROM pg_namespace ORDER BY 1")"
    got_triggers="$(q "SELECT n.nspname || '.' || c.relname || ':' || t.tgname FROM pg_trigger t JOIN pg_class c ON c.oid = t.tgrelid
                       JOIN pg_namespace n ON n.oid = c.relnamespace WHERE NOT t.tgisinternal AND t.tgname LIKE '%append_only%' ORDER BY 1")"
    lost_schemas="$(comm -23 <(jq -r '.catalog.schemas[]' "$MANIFEST" | sort -u) <(printf '%s\n' "$got_schemas" | sort -u) | paste -sd, -)"
    lost_triggers="$(comm -23 <(jq -r '.catalog.append_only[]' "$MANIFEST" | sort -u) <(printf '%s\n' "$got_triggers" | sort -u) | paste -sd, -)"
    if [[ -n "$lost_schemas" ]]; then fail "schemas missing after the restore: $lost_schemas"
    else log "  schemas: $(jq -r '.catalog.schemas | length' "$MANIFEST") back"; fi
    if [[ -n "$lost_triggers" ]]; then fail "append-only triggers missing after the restore: ${lost_triggers:0:300}"
    else log "  append-only triggers: $(jq -r '.catalog.append_only | length' "$MANIFEST") back"; fi
  else
    log "  (the manifest names no schemas: a backup from before AD-A07)"
  fi
fi
seconds=$(( $(date +%s) - started ))
passed=$([[ ${#failures[@]} -eq 0 ]] && echo true || echo false)
jq -n --arg dump "$NAME" --arg at "$(date -u +%FT%TZ)" --argjson seconds "$seconds" --argjson passed "$passed" \
  --args '{dump: $dump, tested_at: $at, seconds: $seconds, passed: $passed, failures: $ARGS.positional}' \
  "${failures[@]}" > "$RESULT"
if [[ "$passed" == true ]]; then
  log "restore-test PASSED in ${seconds}s"
  ping_hc "${HC_PING_RESTORE_TEST:-}"
else
  log "restore-test FAILED: ${failures[*]}"
  ping_hc "${HC_PING_RESTORE_TEST:-}" fail
  before="$(other_copy "$NAME")"
  if [[ -n "$before" ]]; then notify "La última copia de seguridad no pasó su prueba. La anterior es de $before y sigue guardada. Díselo a Seguridad."$'\n'"$NAME: ${failures[*]}"
  else LOUD=1 notify "La copia de seguridad no pasó su prueba, y en el servidor no hay otra. Díselo a Seguridad ahora."$'\n'"$NAME: ${failures[*]}"; fi
  exit 1
fi
