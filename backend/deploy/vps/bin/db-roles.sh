#!/usr/bin/env bash
# The roles that sign in and that a release adds to a database that already exists (SEG-020: predigol_messenger). `predigolctl deploy` and bin/import.sh run it before
# the grants that name them. Idempotent, and it restarts nothing: PostgreSQL's container does not carry these passwords.
#
#   bin/db-roles.sh [--check-only]
#
#   1. db/roles.sql, as the superuser, through the socket inside the container: the owner of the database may not create a role;
#   2. a role without a line in predigol.env gets one, with a password made here: nobody types it or sees it;
#   3. a role that does not come in with the password of the file is given it, and it is proven that it does then.
# The four roles the server was born with are not touched here: their passwords are bin/rotate-db-passwords.sh's business.
# Exit 0 they come in with the password of the file, 1 they do not (it says which, never a value), 2 usage.
set -Eeuo pipefail
# shellcheck source=bin/lib.sh
. "$(dirname "$(readlink -f "$0")")/lib.sh"
# shellcheck source=bin/db_roles_lib.sh
. "$KIT/bin/db_roles_lib.sh"

ADDED=(predigol_messenger)
CHECK_ONLY=0
case "${1:-}" in
  "") ;;
  --check-only) CHECK_ONLY=1 ;;
  *) echo "usage: $0 [--check-only]" >&2; exit 2 ;;
esac
say() { log "db-roles: $*"; }

command -v python3 > /dev/null || { say "python3 is required"; exit 1; }
if (( ! CHECK_ONLY )); then
  { echo "SET client_min_messages = warning;"; cat "$KIT/db/roles.sql"; } | super > /dev/null || { say "db/roles.sql could not be applied"; exit 1; }
fi
for role in "${ADDED[@]}"; do
  name="${DB_ROLE_LINE[$role]}"
  value="${!name:-}"
  if [[ -z "$value" ]]; then
    if (( CHECK_ONLY )); then say "$name is empty in $(basename "$PREDIGOL_ENV_FILE")"; exit 1; fi
    value="$(new_password)"
    set_env_line "$name" "$value"
    say "$name was empty: a new password is in $(basename "$PREDIGOL_ENV_FILE")"
  fi
  if signs_in "$role" "$value"; then continue; fi
  if (( CHECK_ONLY )); then say "$role does not come in with the password of $(basename "$PREDIGOL_ENV_FILE")"; exit 1; fi
  printf "ALTER ROLE %s PASSWORD '%s';\n" "$role" "$(verifier <<< "$value")" | super > /dev/null || { say "the database did not take the password of $role"; exit 1; }
  signs_in "$role" "$value" || { say "$role does not come in with the password it was just given"; exit 1; }
  say "$role has the password of $(basename "$PREDIGOL_ENV_FILE")"
done
say "every role that is added comes in with its password"
