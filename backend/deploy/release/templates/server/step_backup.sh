#!/usr/bin/env bash
# Release __REL__, step 1: a verified backup and the restore test of it (plan UX, section 46: BACKUP -> RESTORE TEST before every release with a
# migration, and before A0 as the reference of the level-4 rollback). Same as F2-F14.
#
# OPS-028 (the owner's word, 22-dec-2026): a release that changes ONLY CODE goes with the last copy already PROVEN to restore, when that copy began at
# most PROVEN_MAX_MIN minutes ago. That day the copy (5 GB) and its test took 67 to 93 of the 71 to 114 minutes of each of the eight releases, and none
# of them changed more than code. Only code: RELEASE.json's own_backup is empty (build_kit.sh lists there the migrations and the files of the server's
# kit - compose, the database's image, its grants, the scripts that run as root - the release changes). Which copy is good is bin/reuse-dump.sh's
# to say, the same judge predigolctl deploy has had since OPS-005: the file the last restore test passed on, whole, of the schema in force. Any "no",
# or a datum that cannot be read, is a copy of its own with its test, as always. PREDEPLOY_REUSE_MAX_MIN in the server's env file wins over the
# limit: 0 switches this off without a release.
set -Eeuo pipefail
D=/root/releases/__STAMP__
DATA=/srv/predigol
JUDGE=/opt/predigol/backend/deploy/vps/bin/reuse-dump.sh
ENV_FILE=/etc/predigol/predigol.env
PROVEN_MAX_MIN=720
cd "$D"
rm -f backup.reused backup.reuse_max_min
date -u +%FT%TZ > backup.started

# The name of the proven copy on stdout and status 0, or the reason there is none and status 1.
proven() {
  local changed limit current
  changed="$(jq -er '.own_backup | if type == "array" then join(" ") else error("no list") end' RELEASE.json 2> /dev/null)" \
    || { echo "RELEASE.json does not say what the release changes besides code"; return 1; }
  [ -z "$changed" ] || { echo "the release changes more than code: $changed"; return 1; }
  limit="$(sed -n 's/^PREDEPLOY_REUSE_MAX_MIN=//p' "$ENV_FILE" 2> /dev/null | tail -n 1 | tr -d "\"' ")" || limit=""
  limit="${limit:-$PROVEN_MAX_MIN}"
  current="$(docker exec -e PGOPTIONS='-c default_transaction_read_only=on -c statement_timeout=20000' predigol-postgres \
    psql -U fbi -d fbi -At -v ON_ERROR_STOP=1 -c 'SELECT version_num FROM public.alembic_version' < /dev/null 2> /dev/null)" \
    || { echo "the schema's revision could not be read"; return 1; }
  echo "$limit" > backup.reuse_max_min
  "$JUDGE" "$DATA/backups/db" "$DATA/state/restore-test.json" "$current" "$(jq -r .latest_migration RELEASE.json)" "$limit"
}

if answer="$(proven)"; then
  echo "$answer" > backup.reused
  echo "no new copy: this release changes only code and goes with $answer, already proven to restore" | tee backup.log
  exit 0
fi
echo "a copy of its own, with its restore test: $answer"
predigolctl backup --label __REL__ > backup.log 2>&1
date -u +%FT%TZ > backup.finished
predigolctl restore-test > restore.log 2>&1
date -u +%FT%TZ > restore.finished
tail -n 20 restore.log
