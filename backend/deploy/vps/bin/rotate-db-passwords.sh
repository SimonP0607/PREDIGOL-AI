#!/usr/bin/env bash
# New passwords for the five roles of the database that sign in (postgres, fbi, predigol_worker, predigol_api, predigol_messenger), in one run. Nobody types them or sees them: they are made here, they
# are written only in predigol.env, and the database gets just their SCRAM verifiers.
#
#   bin/rotate-db-passwords.sh [--check-only] [--keep-postgres]
#   bin/rotate-db-passwords.sh --from-file        no new ones and no restart: the roles get the passwords predigol.env HAS. A recovery to a moment before a rotation
#                                                 brings the roles back with the old ones, and nobody can sign in (bin/pitr.sh recover does this by itself)
#
# When: one of them was seen where it should not be, or as a planned change. Away from matches: PostgreSQL stops for about a minute and then the API for about 15
# seconds, as in a deploy.
#
# What it does, changing nothing before its checks pass:
#   1. refuses to run during a deploy, with a match in play (ROTATE_ALLOW_LIVE=<reason> overrides, and is logged), while a one-off command uses the database, or when
#      the network path does not ask for a password (nothing could be proven);
#   2. gives the five roles their new verifiers in ONE transaction, through the socket inside the container;
#   3. writes the five lines of predigol.env;
#   4. recreates PostgreSQL. Its container carries four of them too (read only when the data folder is new): its recipe has changed, and the next deploy would
#      restart it without anybody having planned it. --keep-postgres leaves that restart to bin/pitr-enable.sh, when that is what comes next;
#   5. recreates who signs in with them: the API, the worker and the messenger. One-off commands (ops, experiments) read the file every time;
#   6. proves it: each new password signs in over the network and each old one is refused.
# If anything from 2 to 6 fails, or the run is cut short, the old verifiers and the old file go back and the services are recreated again. A terminal that goes away
# does not stop it: what it said is also in $PREDIGOL_DATA/state/rotate-db-passwords.log. It says names, never a value.
# Afterwards: bin/secrets-export.sh --off-server (the owner's sealed copy of the secrets is of the old ones; the backup of the night sends the new one too).
# Exit 0 done, 1 refused or failed (everything as it was), 2 usage.
set -Eeuo pipefail
# shellcheck source=bin/lib.sh
. "$(dirname "$(readlink -f "$0")")/lib.sh"
# shellcheck source=bin/db_roles_lib.sh
. "$KIT/bin/db_roles_lib.sh"

usage() { echo "usage: $0 [--check-only] [--keep-postgres] | --from-file" >&2; exit 2; }
CHECK_ONLY=0 KEEP_POSTGRES=0 FROM_FILE=0
for arg in "$@"; do
  case "$arg" in
    --check-only) CHECK_ONLY=1 ;;
    --keep-postgres) KEEP_POSTGRES=1 ;;
    --from-file) FROM_FILE=1 ;;
    *) usage ;;
  esac
done
(( ! FROM_FILE || $# == 1 )) || usage

conf="$PREDIGOL_ENV_FILE"
declare -A OLD=() NEW=() OLD_VERIFIER=() NEW_VERIFIER=()
trap '' PIPE   # a terminal that goes away must not kill it half way: writing to it fails, and `say` does not mind
exec 3>&1      # the terminal, also for what is said from a trap that fires inside a command whose output goes to /dev/null
say() {
  local line
  line="$(log "rotate-db-passwords: $*")"
  printf '%s\n' "$line" 2> /dev/null >&3 || true
  printf '%s\n' "$line" >> "$STATE/rotate-db-passwords.log" || true
}

verifiers() { super <<< "SELECT rolname, rolpassword FROM pg_authid WHERE rolname IN ($(printf "'%s'," "${DB_ROLES[@]}" | sed 's/,$//')) ORDER BY 1"; }

give() {  # give <associative array role -> verifier>: every role at once, or none
  local -n verifiers=$1
  local role
  {
    echo "BEGIN;"
    for role in "${DB_ROLES[@]}"; do printf "ALTER ROLE %s PASSWORD '%s';\n" "$role" "${verifiers[$role]}"; done
    echo "COMMIT;"
  } | super > /dev/null
}

recreate() {  # recreate <service>...: from the file as it is NOW
  # lib.sh exported the values this process read at the start, and compose lets the environment win over --env-file.
  unset "${DB_ROLE_LINE[@]}"
  compose up -d --no-build --no-deps "$@" > /dev/null
  local deadline=$(( $(date +%s) + ${ROTATE_WAIT:-300} )) service state
  for service in "$@"; do
    while :; do
      state="$(docker inspect -f '{{.State.Status}} {{if .State.Health}}{{.State.Health.Status}}{{end}}' "predigol-$service" 2> /dev/null || echo missing)"
      [[ "$state" != "running healthy" ]] || break
      (( $(date +%s) < deadline )) || { say "$service is not healthy ($state)"; return 1; }
      sleep "${ROTATE_POLL:-3}"
    done
  done
}

# ---- the checks ---------------------------------------------------------------------------------------------------------
[[ -n "${ROTATE_LOCK_HELD:-}" ]] || exclusive deploy 8   # (bin/pitr.sh recover holds it already)
command -v python3 > /dev/null || { say "python3 is required"; exit 1; }
for role in "${DB_ROLES[@]}"; do
  name="${DB_ROLE_LINE[$role]}"
  OLD[$role]="${!name:-}"
  [[ -n "${OLD[$role]}" ]] || { say "$name is empty in $(basename "$conf")"; exit 1; }
done
if (( FROM_FILE )); then
  astray=()
  for role in "${DB_ROLES[@]}"; do signs_in "$role" "${OLD[$role]}" || astray+=("$role"); done
  (( ${#astray[@]} )) || { say "--from-file: the roles already come in with the passwords of $(basename "$conf"), nothing was touched"; exit 0; }
  say "--from-file: these do not come in with the password of $(basename "$conf"): ${astray[*]}. All of them get what it says"
  for role in "${DB_ROLES[@]}"; do NEW_VERIFIER[$role]="$(verifier <<< "${OLD[$role]}")"; done
  give NEW_VERIFIER || { say "--from-file FAILED: the database did not take them, the roles are as they were"; exit 1; }
  for role in "${DB_ROLES[@]}"; do signs_in "$role" "${OLD[$role]}" || { say "--from-file FAILED: $role still does not come in"; exit 1; }; done
  say "--from-file DONE: every role comes in with the passwords of $(basename "$conf"); the services connect again by themselves"
  exit 0
fi
playing="$(psql_q "SELECT count(*) FROM core.fixtures WHERE status_group = 'live' AND kickoff_at > now() - interval '210 minutes'" 2> /dev/null || echo "?")"
[[ "$playing" =~ ^[0-9]+$ ]] || { say "could not count the matches in play ($playing)"; exit 1; }
if (( playing > 0 )); then
  [[ -n "${ROTATE_ALLOW_LIVE:-}" ]] || { say "$playing match(es) in play; it waits (ROTATE_ALLOW_LIVE=<reason> to override)"; exit 1; }
  say "$playing match(es) in play - going on because ROTATE_ALLOW_LIVE says: $ROTATE_ALLOW_LIVE"
fi
busy="$(docker ps --format '{{.Names}}' < /dev/null | grep -E -- '-(ops|experiments|task|lab-gate)-run-|^predigol-(ops|experiments|task|lab-gate)' | paste -sd' ' - || true)"
[[ -z "$busy" ]] || { say "a one-off command is using the database ($busy): run this when it ends"; exit 1; }
had="$(verifiers)"
while IFS='|' read -r role value; do [[ -z "$role" ]] || OLD_VERIFIER[$role]=$value; done <<< "$had"
for role in "${DB_ROLES[@]}"; do
  [[ "${OLD_VERIFIER[$role]:-}" == 'SCRAM-SHA-256$'* ]] || { say "the role $role has no SCRAM password in the database (predigolctl db-roles gives it one)"; exit 1; }
  ! signs_in "$role" "not-the-password-$RANDOM$RANDOM" || { say "the network path lets $role in with any password: nothing here could be proven"; exit 1; }
  signs_in "$role" "${OLD[$role]}" || { say "$role does not come in with the password of $(basename "$conf"): the file and the database do not agree, look at that first"; exit 1; }
done
say "the five roles come in with the passwords of $(basename "$conf"), and with no other"
if (( CHECK_ONLY )); then say "--check-only, nothing was touched"; exit 0; fi

# ---- the change ---------------------------------------------------------------------------------------------------------
for role in "${DB_ROLES[@]}"; do
  NEW[$role]="$(new_password)"
  # shellcheck disable=SC2034  # `give` reads it by the name of the array
  NEW_VERIFIER[$role]="$(verifier <<< "${NEW[$role]}")"
done
SERVICES=(api worker messenger)
backup="$conf.before-rotate-$(date -u +%Y%m%dT%H%M%SZ)"
cp -p "$conf" "$backup"
STEP="the roles"
undo() {
  # With `set -E` the trap fires first INSIDE the subshell of a pipeline or of a $(...), and then here again: the work is done once, by the main shell.
  (( BASHPID == $$ )) || exit 1
  trap - ERR
  trap '' INT TERM HUP
  set +e
  local bad=0
  say "FAILED at $STEP: putting everything back as it was"
  [[ "$(verifiers)" == "$had" ]] || give OLD_VERIFIER \
    || { bad=1; say "the roles could NOT be put back: look at it now ($(basename "$backup") has the passwords they had)"; }
  { [[ -s "$backup" ]] && cat "$backup" > "$conf"; } || { bad=1; say "$(basename "$conf") could NOT be put back: look at it now (it is $(basename "$backup"))"; }
  rm -f "$conf".new.*
  if (( ! KEEP_POSTGRES )); then recreate postgres || { bad=1; say "PostgreSQL is NOT healthy after going back: look at it now"; }; fi
  recreate "${SERVICES[@]}" || { bad=1; say "a service is NOT healthy after going back: look at it now"; }
  if (( ! bad )); then rm -f "$backup"; say "back to the passwords of before"; fi
  exit 1
}
trap undo ERR INT TERM HUP
give NEW_VERIFIER
STEP="$(basename "$conf")"
for role in "${DB_ROLES[@]}"; do set_env_line "${DB_ROLE_LINE[$role]}" "${NEW[$role]}"; done
if (( ! KEEP_POSTGRES )); then
  STEP="the restart of PostgreSQL"
  recreate postgres
fi
STEP="the restart of the API, the worker and the messenger"
recreate "${SERVICES[@]}"
STEP="the proof"
for role in "${DB_ROLES[@]}"; do
  signs_in "$role" "${NEW[$role]}"
  if signs_in "$role" "${OLD[$role]}"; then say "the old password of $role still works"; false; fi
done
trap - ERR INT TERM HUP
rm -f "$backup"   # besides the dead passwords it held every other secret of the file, alive
"$KIT/bin/config-baseline.sh" || say "the configuration baseline was not taken (the rotation itself is done): predigolctl config-baseline"
if (( KEEP_POSTGRES )); then say "PostgreSQL still has to be recreated: bin/pitr-enable.sh now, before any deploy"; fi
say "DONE: the new passwords come in and the old ones do not. Next: bin/secrets-export.sh --off-server"
