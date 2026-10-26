#!/usr/bin/env bash
# Point-in-time recovery switched ON (plan S2b), in one run, once the first copies off the server (S2a: bin/r2-setup.sh) are
# proven and the owner has made the second token. It does the part that needs care - the credentials and the one restart of
# PostgreSQL - and stops before the long steps, which are bin/pitr.sh backup full | verify | test.
#
#   bin/pitr-enable.sh /root/r2.env [--check-only]     switch it on
#   bin/pitr-enable.sh --revert                         switch it off again (the repository in the bucket stays)
#
# /root/r2.env is the file r2-setup.sh read (chmod 600, never committed, never pasted in a chat), plus
#   R2_PITR_ACCESS_KEY_ID / R2_PITR_SECRET_ACCESS_KEY   the "PITR" token: Object Read & Write on THIS bucket only
#   R2_PITR_CA_FILE                                     (optional: only a rehearsal's stand-in, a path INSIDE the database container)
#
# What it does, stopping at the first failure and changing nothing before its checks pass:
#   1. refuses to run during a deploy, while a match is in play (PITR_ALLOW_LIVE=<reason> overrides, and is logged), without a
#      verified copy of the newest dump off the server (the net under this restart), without PITR_CIPHER_PASS (it is generated
#      once and kept in the owner's password manager: this script never makes one) or with PITR already on;
#   2. proves the PITR token: writes, reads back byte for byte and deletes an object under pitr/ (--check-only stops here);
#   3. sets PITR_S3_* in predigol.env (the previous file kept as predigol.env.before-pitr-<stamp>; nothing is printed);
#   4. recreates the PostgreSQL container, ONCE (about a minute: the API and the worker reconnect by themselves), and waits for
#      it to be healthy. The same recreation publishes 5432 on 127.0.0.1 only (docker-compose.yml), for the read-only role
#      and the operator's tunnel of later phases: no port is reachable from outside;
#   5. bin/pitr.sh init: the stanza, and `check` - a WAL segment travels to the bucket and is verified there.
# If step 4 or 5 fails the settings are put back and PostgreSQL recreated again: archiving that fails would pile WAL up in
# pg_wal, and a database that cannot archive is worse than one that does not try.
# Why the PITR env is touched only here: compose interpolates it into the container, so a changed PITR_* makes the NEXT
# `predigolctl deploy` recreate PostgreSQL - a restart nobody planned. This script is that restart, planned.
# Exit 0 done, 1 refused or failed (settings restored), 2 usage.
set -Eeuo pipefail
# shellcheck source=bin/lib.sh
. "$(dirname "$0")/lib.sh"

usage() { echo "usage: $0 /root/r2.env [--check-only] | --revert" >&2; exit 2; }
MODE=enable; ENV_FILE=""; CHECK_ONLY=0
while [[ $# -gt 0 ]]; do
  case "$1" in
    --revert) MODE=revert; shift ;;
    --check-only) CHECK_ONLY=1; shift ;;
    -*) usage ;;
    *) [[ -z "$ENV_FILE" ]] || usage; ENV_FILE="$1"; shift ;;
  esac
done
[[ "$MODE" == revert && -z "$ENV_FILE" && $CHECK_ONLY == 0 || "$MODE" == enable && -n "$ENV_FILE" ]] || usage

conf="$PREDIGOL_ENV_FILE"
KEYS=(PITR_S3_BUCKET PITR_S3_ENDPOINT PITR_S3_PORT PITR_S3_REGION PITR_S3_KEY PITR_S3_KEY_SECRET PITR_S3_PATH PITR_S3_URI_STYLE PITR_S3_VERIFY_TLS PITR_S3_CA_FILE)
set_key() {  # set_key NAME VALUE in predigol.env (replace the line, or append it); the file keeps its owner and mode
  local tmp  # (mktemp: mode 0600 - the file holds the database password and the cipher pass)
  tmp="$(mktemp "$conf.new.XXXXXX")"
  K="$1" V="$2" awk 'BEGIN { k = ENVIRON["K"]; v = ENVIRON["V"] } index($0, k "=") == 1 { print k "=" v; done = 1; next } { print } END { if (!done) print k "=" v }' "$conf" > "$tmp"
  cat "$tmp" > "$conf"
  rm -f "$tmp"
}
recreate_postgres() {  # recreate_postgres: the container is rebuilt from the env file as it is NOW; waits until it is healthy
  # lib.sh exported the values this process read at the start, and compose lets the environment win over --env-file: without
  # this the new settings would be ignored and the old ones used.
  unset "${KEYS[@]}"
  compose up -d postgres > /dev/null
  # What runs must be what the file says: a container compose left alone would archive nowhere (or to the old place) and the
  # first sign would be a failing `pitr init` - or, on the way back, a database still pointed at a bucket it should have left.
  local want got
  want="$(sed -n 's/^PITR_S3_BUCKET=//p' "$conf" | tail -n 1)"
  got="$(docker inspect -f '{{range .Config.Env}}{{println .}}{{end}}' predigol-postgres 2> /dev/null | sed -n 's/^PITR_S3_BUCKET=//p' | tail -n 1 || true)"
  [[ "$got" == "$want" ]] || { log "pitr-enable: the PostgreSQL container did not take the settings of predigol.env (its bucket: '${got:-none}', the file's: '${want:-none}')"; return 1; }
  local deadline=$(( $(date +%s) + ${PITR_ENABLE_WAIT:-300} )) st
  while :; do
    st="$(docker inspect -f '{{.State.Status}} {{if .State.Health}}{{.State.Health.Status}}{{end}}' predigol-postgres 2> /dev/null || echo missing)"
    [[ "$st" == "running healthy" ]] && return 0
    (( $(date +%s) < deadline )) || { log "pitr-enable: PostgreSQL is not healthy ($st)"; return 1; }
    sleep "${PITR_ENABLE_POLL:-3}"
  done
}
restore_settings() {  # restore_settings BACKUP_FILE: only PITR_S3_* go back to what they were; everything else in the file stays
  local k line
  for k in "${KEYS[@]}"; do
    line="$(grep -m1 "^$k=" "$1" || true)"
    set_key "$k" "${line#"$k"=}"
  done
}

exclusive deploy 8

# ---- --revert ---------------------------------------------------------------------------------------------------------
if [[ "$MODE" == revert ]]; then
  backup="$(ls "$conf".before-pitr-* 2> /dev/null | sort | tail -n 1 || true)"
  [[ -n "$backup" ]] || { log "pitr-enable --revert: no $conf.before-pitr-* to go back to"; exit 1; }
  log "pitr-enable --revert: PITR_S3_* back to what $(basename "$backup") says; PostgreSQL will be recreated (about a minute)"
  restore_settings "$backup"
  recreate_postgres
  log "pitr-enable --revert: done - WAL archiving is off again (the repository in the bucket was not touched)"
  exit 0
fi

# ---- the checks ---------------------------------------------------------------------------------------------------------
[[ -f "$ENV_FILE" ]] || { echo "$ENV_FILE not found" >&2; exit 2; }
[[ "$(stat -c %a "$ENV_FILE")" == "600" ]] || { echo "$ENV_FILE must be chmod 600" >&2; exit 2; }
if grep -q 'AGE-SECRET-KEY-' "$ENV_FILE"; then
  echo "$ENV_FILE contains an age PRIVATE key (AGE-SECRET-KEY-...): that key must never be on this server. Remove it." >&2
  exit 2
fi
# A file written on Windows has CRLF line endings and perhaps a BOM; neither belongs in a value.
# shellcheck disable=SC1090
. <(sed -e '1s/^\xEF\xBB\xBF//' -e 's/\r$//' "$ENV_FILE")
for v in R2_BUCKET R2_PITR_ACCESS_KEY_ID R2_PITR_SECRET_ACCESS_KEY; do
  [[ -n "${!v:-}" ]] || { echo "$v is missing in $ENV_FILE" >&2; exit 2; }
done
[[ "$R2_BUCKET" =~ ^[a-z0-9][a-z0-9-]{1,61}[a-z0-9]$ ]] || { echo "R2_BUCKET is not a valid bucket name" >&2; exit 2; }
[[ -n "${R2_ENDPOINT:-}" || "${R2_ACCOUNT_ID:-}" =~ ^[0-9a-f]{32}$ ]] || { echo "R2_ACCOUNT_ID must be the 32-character account id" >&2; exit 2; }
for tool in rclone jq; do command -v "$tool" > /dev/null || { echo "$tool is required" >&2; exit 2; }; done
ENDPOINT="${R2_ENDPOINT:-https://$R2_ACCOUNT_ID.r2.cloudflarestorage.com}"
HOST="${ENDPOINT#https://}"; HOST="${HOST%%/*}"

[[ -z "${PITR_S3_BUCKET:-}" ]] || { log "pitr-enable: PITR is already on (PITR_S3_BUCKET=$PITR_S3_BUCKET); --revert first if it is to be redone"; exit 1; }
[[ -n "${PITR_CIPHER_PASS:-}" ]] || { log "pitr-enable: PITR_CIPHER_PASS is empty in predigol.env: it is generated once and kept in the owner's password manager, never made here"; exit 1; }
[[ "$(docker inspect -f '{{.State.Status}}' predigol-postgres 2> /dev/null || echo missing)" == running ]] || { log "pitr-enable: the PostgreSQL container is not running"; exit 1; }
playing="$(psql_q "SELECT count(*) FROM core.fixtures WHERE status_group = 'live' AND kickoff_at > now() - interval '210 minutes'" 2> /dev/null || echo "?")"
if [[ ! "$playing" =~ ^[0-9]+$ ]]; then log "pitr-enable: could not count the matches in play ($playing)"; exit 1; fi
if (( playing > 0 )); then
  if [[ -n "${PITR_ALLOW_LIVE:-}" ]]; then log "pitr-enable: $playing match(es) in play - going on because PITR_ALLOW_LIVE says: $PITR_ALLOW_LIVE"
  else log "pitr-enable: $playing match(es) in play; the restart waits (PITR_ALLOW_LIVE=<reason> to override)"; exit 1; fi
fi
newest="$(ls -t "$DB_BACKUPS"/predigol-*.json 2> /dev/null | head -n 1 || true)"
verified="$(jq -r '.offsite.verified_at // empty' "$newest" 2> /dev/null || true)"
if [[ -z "$verified" ]] || (( $(date +%s) - $(date -d "$verified" +%s 2> /dev/null || echo 0) > 26 * 3600 )); then
  log "pitr-enable: refused - the newest dump has no verified copy off the server from the last 26 h (bin/backup.sh first)"; exit 1
fi
free_gb=$(( $(df -Pk "$PREDIGOL_DATA" | awk 'NR==2 {print $4}') / 1024 / 1024 ))
(( free_gb >= ${PITR_ENABLE_MIN_FREE_GB:-20} )) || { log "pitr-enable: only $free_gb GB free on $PREDIGOL_DATA"; exit 1; }

# ---- the token ------------------------------------------------------------------------------------------------------------
stamp="$(date -u +%Y%m%dT%H%M%SZ)"
# NO_HEAD: rclone 1.60.x (Ubuntu 24.04 ships 1.60.1) asks R2 for HEAD <object>?versionId=... after every upload, because R2's answer to the PUT
# carries a version id; R2 answers that HEAD with 501 NotImplemented, and rclone reports the upload as failed although the object is stored
# (seen on the real bucket, 2026-10-26). With NO_HEAD rclone trusts the 200 of the PUT; what matters is checked below by reading the object back.
export RCLONE_CONFIG_PITRTOKEN_TYPE=s3 RCLONE_CONFIG_PITRTOKEN_PROVIDER=Cloudflare RCLONE_CONFIG_PITRTOKEN_ENV_AUTH=false \
  RCLONE_CONFIG_PITRTOKEN_ACCESS_KEY_ID="$R2_PITR_ACCESS_KEY_ID" RCLONE_CONFIG_PITRTOKEN_SECRET_ACCESS_KEY="$R2_PITR_SECRET_ACCESS_KEY" \
  RCLONE_CONFIG_PITRTOKEN_ENDPOINT="$ENDPOINT" RCLONE_CONFIG_PITRTOKEN_NO_CHECK_BUCKET=true RCLONE_CONFIG_PITRTOKEN_NO_HEAD=true
probe="$(mktemp)"; back="$(mktemp)"
trap 'rm -f "$probe" "$back"' EXIT
head -c 65536 /dev/urandom > "$probe"
remote="PITRTOKEN:$R2_BUCKET/pitr/_probe/pitr-enable-$stamp"
rclone copyto "$probe" "$remote" || { log "pitr-enable FAILED: the PITR token cannot write under pitr/ (nothing was changed)"; exit 1; }
rclone copyto "$remote" "$back" || { log "pitr-enable FAILED: the PITR token cannot read what it wrote (nothing was changed)"; exit 1; }
cmp -s "$probe" "$back" || { log "pitr-enable FAILED: the probe did not come back byte for byte (nothing was changed)"; exit 1; }
rclone deletefile "$remote" || { log "pitr-enable FAILED: the PITR token cannot delete under pitr/ - pgBackRest expires its own copies, so it must (nothing was changed; the probe object pitr/_probe/pitr-enable-$stamp, 64 KiB, stays in the bucket)"; exit 1; }
log "pitr-enable: the PITR token reads, writes and deletes under pitr/ in bucket $R2_BUCKET (credentials not printed)"
if (( CHECK_ONLY )); then log "pitr-enable: --check-only, predigol.env untouched"; exit 0; fi

# ---- the change ---------------------------------------------------------------------------------------------------------------
backup="$conf.before-pitr-$stamp"
cp -p "$conf" "$backup"
put_back() { cat "$backup" > "$conf"; rm -f "$conf".new.*; }  # the file byte for byte as it was before this run
# A write that fails half way (a full disk) must not leave a half-set PITR in the file: the next deploy would start PostgreSQL with it.
trap 'trap - ERR; log "pitr-enable FAILED while writing $conf: putting it back as it was"; put_back; exit 1' ERR
set_key PITR_S3_BUCKET "$R2_BUCKET"
set_key PITR_S3_ENDPOINT "$HOST"
set_key PITR_S3_PORT 443
set_key PITR_S3_REGION auto
set_key PITR_S3_KEY "$R2_PITR_ACCESS_KEY_ID"
set_key PITR_S3_KEY_SECRET "$R2_PITR_SECRET_ACCESS_KEY"
set_key PITR_S3_PATH /pitr
set_key PITR_S3_URI_STYLE path
set_key PITR_S3_VERIFY_TLS y
set_key PITR_S3_CA_FILE "${R2_PITR_CA_FILE:-}"
trap - ERR
log "pitr-enable: predigol.env now archives to $R2_BUCKET/pitr (the previous file is $(basename "$backup")); recreating PostgreSQL"
back_out() { log "pitr-enable FAILED at $1: putting the settings back"; put_back; recreate_postgres || log "pitr-enable: PostgreSQL is NOT healthy after the rollback - look at it now"; exit 1; }
recreate_postgres || back_out "the restart of PostgreSQL"
log "pitr-enable: PostgreSQL healthy again; creating the stanza and checking the archive"
"$KIT/bin/pitr.sh" init || back_out "pitr init (the WAL did not reach the bucket)"
log "pitr-enable DONE: WAL archiving works. Next, one at a time and outside a match: bin/pitr.sh backup full, then verify, then test"
