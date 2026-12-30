#!/usr/bin/env bash
# Point-in-time recovery (PITR) with pgBackRest: WAL archived continuously, encrypted, to S3-compatible storage
# (Cloudflare R2), plus base backups - so the database can be put back as it was at any moment of the retention
# window, not only at the last nightly dump.
#
#   bin/pitr.sh init                 once, after PITR_* is set in the env file and the stack is up: stanza + check
#   bin/pitr.sh backup [full]        (predigol-pitr.timer, daily) full on Sundays, when none exists or when asked, else diff
#   bin/pitr.sh verify               (weekly) every backup and WAL file in the repository re-read and checked
#   bin/pitr.sh test                 (monthly) a REAL restore to a restore point, in a throwaway container: the
#                                    revision and the key tables' rows must land where the database was
#   bin/pitr.sh status               what the repository holds (JSON)
#   bin/pitr.sh whole                whether the repository has everything from the newest copy on (healthcheck.sh, when something failed since)
#   bin/pitr.sh mark NAME            a moment to come back to by its name, SEEN to be off this server (before something that may go wrong)
#   bin/pitr.sh restore --time "2026-10-08 12:00:00+00" | --name NAME
#                                    restore into a NEW throwaway server (port 127.0.0.1:55432) to inspect or copy
#                                    data from; the live database is never touched (README: "Recuperación")
#   bin/pitr.sh recover --confirm [--time T | --name NAME]
#                                    DISASTER RECOVERY on THIS server (a lost or broken database, a new server after
#                                    losing the old one): the stack is stopped, the current data folder MOVED aside
#                                    (pgdata.before-recover-<stamp>, never deleted), the repository's copy restored
#                                    into a new one - to the end of the archived WAL, or to T / NAME - and the stack
#                                    started again; a FULL backup then starts the new timeline's window.
#
# Results go to $PREDIGOL_DATA/state/pitr-*.json; failures ping Healthchecks.io (HC_PING_PITR) and Telegram.
# Exit 0 good, 1 failed, 3 PITR not configured.
set -Eeuo pipefail
# shellcheck source=bin/lib.sh
. "$(dirname "$0")/lib.sh"

[[ -n "${PITR_S3_BUCKET:-}" ]] || { log "pitr: not configured (PITR_S3_BUCKET is empty)"; exit 3; }
PG=predigol-postgres
# The database's image (a new server after a loss has no container yet: the one compose builds).
IMAGE="$(docker inspect -f '{{.Config.Image}}' "$PG" 2> /dev/null || echo "predigol-postgres:$PREDIGOL_PG_VERSION")"
BOX=predigol-pitr-test
VOL=predigol-pitr-test-data
pgbr() { docker exec -u postgres "$PG" predigol-pitr "$@"; }
sql() { docker exec -u postgres "$PG" psql -d fbi -qAtX -v ON_ERROR_STOP=1 -c "$1"; }

KEY_TABLES=(core.fixtures core.fixture_results core.fixture_events market.odds_snapshots market.final_prematch_odds
  models.predictions picks.picks raw.ingestion_payloads auth.users)
counts() {
  local parts=() t
  for t in "${KEY_TABLES[@]}"; do parts+=("'$t', (SELECT count(*) FROM $t)"); done
  sql "SELECT json_build_object($(IFS=,; echo "${parts[*]}"))"
}

cmd_init() {
  if pgbr info --output=json | jq -e '.[0].status.code == 0' > /dev/null 2>&1; then
    log "pitr: stanza already exists"
  else
    pgbr stanza-create
  fi
  pgbr check
  log "pitr: WAL archiving works; first full backup next: bin/pitr.sh backup"
}

cmd_backup() {  # [full]
  exclusive pitr
  local type=diff
  if [[ "${1:-}" == full || "$(date -u +%u)" == 7 ]] \
      || ! pgbr info --output=json | jq -e '.[0].backup | map(select(.type == "full")) | length > 0' > /dev/null; then
    type=full
  fi
  # (once: under `set -E` the subshell of a pipeline fires it too)
  trap '(( BASHPID != $$ )) || { log "pitr backup FAILED"; ping_hc "${HC_PING_PITR:-}" fail; notify "Falló la copia continua, la que permite volver a un minuto exacto. La copia diaria va aparte. Díselo a Seguridad."; }' ERR
  ping_hc "${HC_PING_PITR:-}" start
  local started=$SECONDS
  log "pitr: $type backup"
  pgbr backup --type="$type"
  pgbr info --output=json > "$STATE/pitr-info.json"
  jq -n --arg at "$(date -u +%FT%TZ)" --arg type "$type" --argjson seconds $(( SECONDS - started )) \
    --slurpfile info "$STATE/pitr-info.json" \
    '{backed_up_at: $at, type: $type, seconds: $seconds,
      backups: ($info[0][0].backup | length),
      oldest_restore_point: ($info[0][0].backup[0].timestamp.start // null),
      archive_max: ($info[0][0].archive[0].max // null)}' > "$STATE/pitr-backup.json"
  trap - ERR
  log "pitr: $type backup done in $(( SECONDS - started ))s"
  ping_hc "${HC_PING_PITR:-}"
}

cmd_verify() {
  exclusive pitr
  local rc=0 started=$SECONDS
  pgbr verify > "$STATE/pitr-verify.log" 2>&1 || rc=$?
  jq -n --arg at "$(date -u +%FT%TZ)" --argjson ok "$([[ $rc == 0 ]] && echo true || echo false)" \
    --argjson seconds $(( SECONDS - started )) '{verified_at: $at, passed: $ok, seconds: $seconds}' > "$STATE/pitr-verify.json"
  if (( rc )); then
    log "pitr verify FAILED (see $STATE/pitr-verify.log)"
    notify "La copia continua no pasó su revisión. La copia diaria va aparte. Díselo a Seguridad."
    return 1
  fi
  log "pitr verify passed"
}

# OPS-043. With its queue full (archive-push-queue-max, 4 GiB: from 6 to 13 hours of a store that does not answer) pgBackRest DROPS what is in it and tells PostgreSQL that it is
# archived. Nothing fails from then on - not `pgbackrest check` either - and no moment after the hole can be reached until there is a new copy. So the repository is asked,
# segment by segment.

# The newest copy: its name, the folder of its journal in the repository and the first segment it needs. Nothing when there is none, or it has errors.
newest_copy() {
  pgbr info --output=json | jq -r '.[0] | select(.status.code == 0) | .archive as $a | .backup[-1] | select(. != null and .error != true) | . as $b
    | [$b.label, ($a[] | select(.database.id == $b.database.id) | .id), $b.archive.start] | join(" ")'
}
is_wal() { [[ "$1" =~ ^[0-9A-F]{24}$ ]]; }
# How many segments go from one to the other, both counted: 16 MB each, 256 to a "log" (the middle eight digits).
wal_from_to() { echo $(( (16#${2:8:8} - 16#${1:8:8}) * 256 + 16#${2:16:8} - 16#${1:16:8} + 1 )); }
# How many of them the repository has; a failure when it does not answer. (A name of digits alone would be compared as a number, and 24 digits do not fit in one: hence the "".)
wal_kept() {  # wal_kept FOLDER FROM TO
  local log
  for (( log = 16#${2:8:8}; log <= 16#${3:8:8}; log++ )); do
    pgbr repo-ls "archive/predigol/$1/${2:0:8}$(printf '%08X' "$log")" || exit 1
  done | cut -c1-24 | sort -u | awk -v a="$2" -v b="$3" '($0 "") >= (a "") && ($0 "") <= (b "") { n++ } END { print n + 0 }'
}

# Whether the repository has them all, from the newest copy to the last one that PostgreSQL calls archived. 0 it does, 1 there is a hole, 4 nobody answers now.
cmd_whole() {
  local set id from last have want
  read -r set id from < <(newest_copy 2> /dev/null) || true
  last="$(sql "SELECT substr(last_archived_wal, 1, 24) FROM pg_stat_archiver" 2> /dev/null)" || last=""
  is_wal "${from:-}" && is_wal "$last" && [[ "${last:0:8}" == "${from:0:8}" ]] || { log "pitr whole: the repository or the database does not say (${set:-no copy}, ${last:-no segment})"; return 4; }
  if [[ "$last" < "$from" ]]; then last="$from"; fi
  want="$(wal_from_to "$from" "$last")"
  have="$(wal_kept "$id" "$from" "$last")" || { log "pitr whole: the repository does not answer"; return 4; }
  (( have == want )) || { log "pitr whole: a HOLE - $have of the $want segments from the copy $set to $last"; return 1; }
  log "pitr whole: everything from the copy $set to $last is there ($want segments)"
}

# A moment to come back to by its name (restore --name, recover --confirm --name), and SEEN to be off this server before this says so: the newest copy and every segment from
# it to that moment. Any doubt is a failure. Neither does it answer for a copy that nobody has restored for real in 45 days (cmd_test, once a month).
cmd_mark() {  # NAME
  local name="${1:-}" tested set id from wal said have want deadline
  [[ "$name" =~ ^[A-Za-z0-9._-]{1,60}$ ]] || { echo "usage: pitr.sh mark NAME (letters, digits, points and dashes; 60 at most)" >&2; exit 2; }
  tested="$(jq -r 'select(.passed == true) | .tested_at // empty' "$STATE/pitr-test.json" 2> /dev/null || true)"
  [[ -n "$tested" ]] && (( $(date +%s) - $(date -u -d "$tested" +%s 2> /dev/null || echo 0) <= 45 * 86400 )) \
    || { log "pitr mark: no restore of the continuous copy has passed in 45 days"; return 1; }
  read -r set id from < <(newest_copy 2> /dev/null) || true
  is_wal "${from:-}" || { log "pitr mark: the repository does not say which copy to start from"; return 1; }
  wal="$(sql "SELECT pg_walfile_name(pg_create_restore_point('$name'))")" || { log "pitr mark: the database did not write the moment down"; return 1; }
  is_wal "$wal" && [[ "${wal:0:8}" == "${from:0:8}" ]] || { log "pitr mark: that moment (${wal:-?}) does not follow from the copy $set ($from)"; return 1; }
  # It closes the segment in use, and waits until that one is in the repository.
  said="$(pgbr check 2>&1)" || { log "pitr mark: the journal does not reach the repository: ${said##*$'\n'}"; return 1; }
  want="$(wal_from_to "$from" "$wal")"
  deadline=$(( SECONDS + ${PITR_MARK_SECS:-60} ))
  until have="$(wal_kept "$id" "$from" "$wal")" && [[ "$have" == "$want" ]]; do
    (( SECONDS < deadline )) || { log "pitr mark: the repository has ${have:-none} of the $want segments from the copy $set to that moment"; return 1; }
    sleep 2
  done
  # (Which copy it follows from: a later one never goes through that moment, and by its name alone pgBackRest starts from the latest.)
  jq -nc --arg at "$(date -u +%FT%TZ)" --arg name "$name" --arg set "$set" --arg wal "$wal" '{at: $at, name: $name, set: $set, wal: $wal}' >> "$STATE/pitr-moments.jsonl"
  log "pitr mark: $name is off this server: the copy $set and everything up to $wal ($want segments)"
}
# The options to go to a moment by its name, one per line: from the copy it follows from, when cmd_mark wrote it down.
by_name() {
  printf '%s\n' --type=name "--target=$1"
  jq -r --arg n "$1" 'select(.name == $n) | "--set=" + .set' "$STATE/pitr-moments.jsonl" 2> /dev/null | tail -n 1
}

wait_promoted() {
  local deadline=$(( SECONDS + ${1:-3600} ))
  while (( SECONDS < deadline )); do
    if [[ "$(docker exec -u postgres "$BOX" psql -qAtX -c 'SELECT pg_is_in_recovery()' 2> /dev/null)" == f ]]; then return 0; fi
    [[ "$(docker inspect -f '{{.State.Status}}' "$BOX" 2> /dev/null)" == running ]] || return 1
    sleep 5
  done
  return 1
}

# A repository behind its own CA (PITR_S3_CA_FILE, a path inside the database container): the same file for a
# restore container, copied out of the database container (running or not) or left at $STATE/pitr-ca.crt.
ca_mount() {
  [[ -n "${PITR_S3_CA_FILE:-}" ]] || return 0
  docker cp "$PG:$PITR_S3_CA_FILE" "$STATE/pitr-ca.crt" > /dev/null 2>&1 || true
  [[ -s "$STATE/pitr-ca.crt" ]] || { log "pitr: PITR_S3_CA_FILE is set: put that CA at $STATE/pitr-ca.crt"; exit 1; }
  env+=(-v "$STATE/pitr-ca.crt:$PITR_S3_CA_FILE:ro")
}

throwaway() {  # throwaway <pgbackrest restore options...>: restore into a new volume and start a server on it
  docker rm -f "$BOX" > /dev/null 2>&1 || true
  docker volume rm -f "$VOL" > /dev/null 2>&1 || true
  local env=() v
  for v in $(compgen -v PITR_); do env+=(-e "$v"); done
  ca_mount
  docker run -d --init --name "$BOX" --network "${PITR_TEST_NETWORK:-bridge}" "${env[@]}" -v "$VOL:/var/lib/postgresql/data" \
    ${PITR_TEST_PUBLISH:+-p "$PITR_TEST_PUBLISH"} \
    --entrypoint sh "$IMAGE" -c '
      set -e
      predigol-entrypoint true
      su-exec postgres pgbackrest --stanza=predigol restore --archive-mode=off --target-action=promote "$@"
      exec su-exec postgres postgres -c listen_addresses="*"
    ' sh "$@" > /dev/null
  # (The options reach the inner shell as ARGUMENTS, not pasted into its script: a time target has a space in it -
  # "2026-10-08 12:00:00+00" - and pasted it became two words, which pgbackrest refuses: "command does not allow parameters".)
}

# A restore needs the database's size again on this disk, plus room to breathe (PITR_TEST_MARGIN_GB, default 5): the live database lives on
# it too, and stops when it is full. The size is what the live one says or, when it does not answer (one restores because it broke), its
# folder's; on a server that has neither there is nothing to compare with. Leaves $need and $free (KB); false when it does not fit.
fits() {
  local bytes
  bytes="$(sql "SELECT pg_database_size('fbi')" 2> /dev/null)" || bytes=""
  [[ "$bytes" =~ ^[0-9]+$ ]] || bytes="$(du -s -B1 "$PREDIGOL_DATA/pgdata" 2> /dev/null | cut -f1)" || bytes=""
  [[ "$bytes" =~ ^[0-9]+$ ]] || bytes=0
  need=0; (( bytes == 0 )) || need=$(( bytes * 12 / 10 / 1024 + ${PITR_TEST_MARGIN_GB:-5} * 1024 * 1024 ))
  free=$(df -Pk "$PREDIGOL_DATA" | awk 'NR==2 {print $4}')
  (( free >= need ))
}

cmd_test() {
  exclusive pitr
  local stamp name before after failures=() started=$SECONDS need free
  stamp="$(date -u +%Y%m%dT%H%M%SZ)"; name="predigol-pitr-test-$stamp"
  if ! fits; then
    log "pitr test SKIPPED: $(( free / 1024 / 1024 )) GB free, $(( need / 1024 / 1024 )) GB needed"
    jq -n --arg at "$(date -u +%FT%TZ)" '{tested_at: $at, passed: null, skipped: "not enough disk"}' > "$STATE/pitr-test.json"
    notify "No se pudo probar la copia continua: falta sitio en el disco. La copia está hecha. Díselo a Seguridad."
    return 0
  fi
  trap 'docker rm -f "$BOX" > /dev/null 2>&1 || true; docker volume rm -f "$VOL" > /dev/null 2>&1 || true' RETURN
  ping_hc "${HC_PING_PITR_TEST:-}" start
  log "pitr test: restore point $name"
  before="$(counts)"
  docker exec -u postgres "$PG" psql -d fbi -qAtX -c "SELECT pg_create_restore_point('$name')" > /dev/null
  after="$(counts)"
  docker exec -u postgres "$PG" psql -d fbi -qAtX -c "SELECT pg_switch_wal()" > /dev/null
  pgbr check > /dev/null   # waits until the WAL holding the restore point is in the repository
  log "pitr test: restoring into a throwaway server"
  throwaway --type=name "--target=$name"
  if wait_promoted "${PITR_TEST_TIMEOUT:-5400}"; then
    log "  recovered to $name and promoted"
  else
    failures+=("the throwaway server did not recover (docker logs $BOX)")
    docker logs --tail 40 "$BOX" > "$STATE/pitr-test.log" 2>&1 || true
  fi
  if (( ${#failures[@]} == 0 )); then
    local want got t lo hi n
    want="$(sql "SELECT version_num FROM public.alembic_version")"
    got="$(docker exec -u postgres "$BOX" psql -d fbi -qAtX -c "SELECT version_num FROM public.alembic_version")"
    [[ "$want" == "$got" ]] || failures+=("revision $got, expected $want")
    for t in "${KEY_TABLES[@]}"; do
      lo="$(jq -r --arg t "$t" '.[$t]' <<< "$before")"; hi="$(jq -r --arg t "$t" '.[$t]' <<< "$after")"
      n="$(docker exec -u postgres "$BOX" psql -d fbi -qAtX -c "SELECT count(*) FROM $t")"
      if (( n < lo || n > hi )); then failures+=("$t: $n rows, expected $lo..$hi"); else log "  $t: $n rows"; fi
    done
  fi
  local passed; passed=$([[ ${#failures[@]} -eq 0 ]] && echo true || echo false)
  jq -n --arg at "$(date -u +%FT%TZ)" --arg target "$name" --argjson passed "$passed" \
    --argjson seconds $(( SECONDS - started )) --args \
    '{tested_at: $at, target: $target, passed: $passed, seconds: $seconds, failures: $ARGS.positional}' \
    "${failures[@]}" > "$STATE/pitr-test.json"
  if [[ "$passed" == true ]]; then
    log "pitr test PASSED in $(( SECONDS - started ))s"
    ping_hc "${HC_PING_PITR_TEST:-}"
  else
    log "pitr test FAILED: ${failures[*]}"
    ping_hc "${HC_PING_PITR_TEST:-}" fail
    notify "La copia continua no pasó su prueba. La copia diaria va aparte. Díselo a Seguridad."$'\n'"${failures[*]}"
    return 1
  fi
}

cmd_restore() {
  local target=()
  case "${1:-}" in
    --time) target=(--type=time "--target=${2:?time}") ;;
    --name) mapfile -t target < <(by_name "${2:?name}") ;;
    *) echo "usage: pitr.sh restore --time 'YYYY-MM-DD HH:MM:SS+00' | --name NAME" >&2; exit 2 ;;
  esac
  # Plain assignments, not a prefix of the call: a prefix is undone when `throwaway` returns, and wait_promoted (and the lines below)
  # would then look at - and tell the owner to remove - the container of `pitr test`, not this one.
  BOX=predigol-pitr-restore
  VOL=predigol-pitr-restore-data
  exclusive pitr   # a release, whose own restore test needs as much disk again, waits for this one
  docker rm -f "$BOX" > /dev/null 2>&1 || true   # the copy of an earlier `restore`: this one takes its place, and its room
  docker volume rm -f "$VOL" > /dev/null 2>&1 || true
  local need free
  fits || { log "pitr restore: $(( free / 1024 / 1024 )) GB free, $(( need / 1024 / 1024 )) GB needed: nothing was started, and the live database is as it was"; exit 1; }
  PITR_TEST_PUBLISH="127.0.0.1:55432:5432" throwaway "${target[@]}"
  if wait_promoted 7200; then
    log "restored and promoted: docker exec -it -u postgres $BOX psql -d fbi   (or 127.0.0.1:55432)"
    log "when done: docker rm -f $BOX && docker volume rm $VOL"
  else
    log "restore did not finish: docker logs $BOX"; exit 1
  fi
}

cmd_recover() {
  local target=() confirm=0 stamp aside v env=()
  while [[ $# -gt 0 ]]; do
    case "$1" in
      --time) target=(--type=time "--target=${2:?time}" --target-action=promote); shift 2 ;;
      --name) mapfile -t target < <(by_name "${2:?name}"); target+=(--target-action=promote); shift 2 ;;
      --confirm) confirm=1; shift ;;
      *) echo "usage: pitr.sh recover --confirm [--time 'YYYY-MM-DD HH:MM:SS+00' | --name NAME]" >&2; exit 2 ;;
    esac
  done
  (( confirm )) || { log "recover REPLACES this server's database with the repository's copy: add --confirm"; exit 2; }
  exclusive deploy 8
  exclusive pitr
  # The folder of the database that is here stays (moved aside), so the one that comes needs its room besides: seen before the site stops, not half way.
  local need free
  fits || { log "recover: $(( free / 1024 / 1024 )) GB free, $(( need / 1024 / 1024 )) GB needed: nothing was touched. Make room, or move $PREDIGOL_DATA/pgdata to another disk with the stack stopped"; exit 1; }
  stamp="$(date -u +%Y%m%dT%H%M%SZ)"
  aside=""
  # A recovery is what one does at the worst moment: if it stops half way, ONE message says where everything is.
  trap 'rc=$?; trap - ERR; (( BASHPID == $$ )) || exit "$rc"
    log "recover FAILED (exit $rc). Nothing was deleted. The stack was stopped for this: predigolctl up starts it again."
    [[ -z "$aside" ]] || log "recover: the database folder that was here is $aside; to go back to it: rm -rf $PREDIGOL_DATA/pgdata && mv $aside $PREDIGOL_DATA/pgdata && predigolctl up"
    LOUD=1 notify "La recuperación de la base no acabó y la página está parada. No se borró nada. Díselo a Seguridad ahora."
    exit "$rc"' ERR
  log "recover: stopping the stack"
  compose stop > /dev/null 2>&1 || true
  docker image inspect "$IMAGE" > /dev/null 2>&1 || compose build postgres
  if [[ -d "$PREDIGOL_DATA/pgdata" ]] && [[ -n "$(ls -A "$PREDIGOL_DATA/pgdata" 2> /dev/null)" ]]; then
    aside="$PREDIGOL_DATA/pgdata.before-recover-$stamp"
    mv "$PREDIGOL_DATA/pgdata" "$aside"
    log "recover: the current data folder is kept at $aside (delete it yourself once satisfied)"
  fi
  install -d -m 0700 -o 70 -g 70 "$PREDIGOL_DATA/pgdata"
  for v in $(compgen -v PITR_); do env+=(-e "$v"); done
  ca_mount
  log "recover: restoring from the repository ${target[*]:-(to the end of the archived WAL)}"
  # The rehearsal's S3 stand-in is a service of the stack itself: it must be up for the restore to reach it.
  if compose config --services 2> /dev/null | grep -qx s3; then compose up -d s3 > /dev/null; fi
  docker run --rm --init --network "${PITR_TEST_NETWORK:-bridge}" "${env[@]}" \
    -v "$PREDIGOL_DATA/pgdata:/var/lib/postgresql/data" --entrypoint sh "$IMAGE" -c '
      set -e
      predigol-entrypoint true
      su-exec postgres pgbackrest --stanza=predigol restore "$@"
    ' sh "${target[@]}"
  log "recover: starting the database (it replays the archived WAL, then opens on a new timeline)"
  compose up -d postgres > /dev/null
  local deadline=$(( SECONDS + 7200 ))
  until [[ "$(docker exec -u postgres "$PG" psql -qAtX -c 'SELECT pg_is_in_recovery()' 2> /dev/null)" == f ]]; do
    (( SECONDS < deadline )) || { log "recover: the database did not finish recovering (docker logs $PG)"; exit 1; }
    sleep 5
  done
  log "recover: database open - revision $(sql "SELECT version_num FROM public.alembic_version"), timeline $(sql "SELECT timeline_id FROM pg_control_checkpoint()")"
  # A role that a release added after that moment is not in this database: it is made again, before anybody asks for its password.
  "$KIT/bin/db-roles.sh" || log "recover: WARNING - the messenger may not get in: predigolctl db-roles"
  unset POSTGRES_MESSENGER_PASSWORD   # (read from the file from here on: it may have just been made)
  # The roles come back with the passwords they had at that moment; after a rotation nobody could sign in with the ones of the env file.
  ROTATE_LOCK_HELD=1 "$KIT/bin/rotate-db-passwords.sh" --from-file \
    || log "recover: WARNING - the API and the worker may not get in: predigolctl rotate-db-passwords --from-file"
  apply_grants || log "recover: WARNING - what each role may do was not applied: predigolctl grants"
  compose up -d --no-build > /dev/null
  log "recover: stack started; a full backup starts the new timeline's window"
  trap - ERR
  cmd_backup full
  "$KIT/bin/healthcheck.sh" || true
}

case "${1:-}" in
  init) cmd_init ;;
  backup) shift; cmd_backup "$@" ;;
  verify) cmd_verify ;;
  test) cmd_test ;;
  status) pgbr info --output=json | jq . ;;
  whole) cmd_whole ;;
  mark) shift; cmd_mark "$@" ;;
  restore) shift; cmd_restore "$@" ;;
  recover) shift; cmd_recover "$@" ;;
  *) sed -n '2,22p' "$0"; exit 2 ;;
esac
