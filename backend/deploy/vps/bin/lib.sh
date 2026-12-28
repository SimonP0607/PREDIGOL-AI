#!/usr/bin/env bash
# Shared by the server scripts: where things are, how to reach the stack, how to say something.
# Sourced, never run. Every script that sources it runs with `set -Eeuo pipefail`.

KIT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PREDIGOL_ENV_FILE="${PREDIGOL_ENV_FILE:-/etc/predigol/predigol.env}"
if [[ ! -r "$PREDIGOL_ENV_FILE" ]]; then
  echo "predigol: cannot read $PREDIGOL_ENV_FILE (run as root; see README.md)" >&2
  exit 2
fi
# The application's settings (FBI_*), for the notices below; the containers get them through docker-compose.yml.
PREDIGOL_APP_ENV_FILE="${PREDIGOL_APP_ENV_FILE:-/etc/predigol/app.env}"
set -a
# shellcheck disable=SC1090
. "$PREDIGOL_ENV_FILE"
# shellcheck disable=SC1090
[[ -r "$PREDIGOL_APP_ENV_FILE" ]] && . "$PREDIGOL_APP_ENV_FILE"
set +a
export PREDIGOL_ENV_FILE PREDIGOL_APP_ENV_FILE
PREDIGOL_DATA="${PREDIGOL_DATA:-/srv/predigol}"
STATE="$PREDIGOL_DATA/state"
# Caddy's own authority signs the certificate in internal mode (no domain yet: the IP) and in a *.localhost
# rehearsal; the checks below then trust that root instead of the public ones.
LOCAL_CA="$PREDIGOL_DATA/caddy/data/caddy/pki/authorities/local/root.crt"
uses_local_ca() { [[ "${PREDIGOL_TLS_MODE:-acme}" == internal || "${PREDIGOL_DOMAIN:-}" == *.localhost ]]; }
DB_BACKUPS="$PREDIGOL_DATA/backups/db"
mkdir -p "$STATE" "$DB_BACKUPS"
# The image versions the last deploy started (bin/predigolctl deploy writes them): a reboot or a plain `up`
# starts exactly those, never whatever happens to be tagged "local".
if [[ -r "$STATE/versions.env" ]]; then
  set -a
  # shellcheck disable=SC1091
  . "$STATE/versions.env"
  set +a
fi

# The database image's version: the git tree of deploy/vps/postgres, which changes only when that folder does.
# (A rebuild of unchanged files still yields a new image id - build attestations carry a timestamp - and compose
# would then recreate the container: the database restarted on every deploy. Found by the rehearsal.)
pg_version() { git -C "$KIT/../.." rev-parse --short=12 HEAD:deploy/vps/postgres 2> /dev/null || echo 16; }
export PREDIGOL_PG_VERSION="${PREDIGOL_PG_VERSION:-$(pg_version)}"
export BUILDX_NO_DEFAULT_ATTESTATIONS=1

compose() {
  docker compose --project-directory "$KIT" --env-file "$PREDIGOL_ENV_FILE" -f "$KIT/docker-compose.yml" \
    ${PREDIGOL_COMPOSE_EXTRA:+-f "$PREDIGOL_COMPOSE_EXTRA"} "$@"
}

# One value from the database, read-only, through the postgres container (no port is published), as the owner.
# stdin is /dev/null: `compose exec` would otherwise swallow the rest of a `while read` loop's input (the
# rehearsal caught import.sh comparing ONE table with the manifest instead of all of them).
psql_q() {
  compose exec -T postgres psql -U fbi -d fbi -v ON_ERROR_STOP=1 -qAtX \
    -c "SET default_transaction_read_only = on" -c "$1" < /dev/null | tail -n 1
}

# One line of predigol.env: replaced, or added at the end. The file keeps its owner and its mode, and the value travels in the environment, never on a command line.
set_env_line() {  # <NAME> <value>
  local tmp  # (mktemp: mode 0600 - the file holds every password of the server)
  tmp="$(mktemp "$PREDIGOL_ENV_FILE.new.XXXXXX")"
  K="$1" V="$2" awk 'BEGIN { k = ENVIRON["K"]; v = ENVIRON["V"] } index($0, k "=") == 1 { print k "=" v; done = 1; next } { print } END { if (!done) print k "=" v }' \
    "$PREDIGOL_ENV_FILE" > "$tmp"
  cat "$tmp" > "$PREDIGOL_ENV_FILE"
  rm -f "$tmp"
}

# Where the worker leaves the images of the site (SEG-039), as the user it runs as (uid 1000), and whose files/ the container `media` reads as nobody. Before the containers: a
# folder that is not there when Docker has to mount it is made by Docker, as root, and the worker could not write in it.
media_folder() { install -d -m 0755 -o 1000 -g 1000 "$PREDIGOL_DATA/media" "$PREDIGOL_DATA/media/files"; }

# What a restore test needs on this disk, in KiB: the database once more, and 3 GiB for its journal and for what the server writes meanwhile. A copy just restored is smaller
# than the live one, which keeps the room of what was deleted (52 GiB for 56, on 24-dec-2026). It asked for 1.1 times the database and 5 GiB, 7.6 GiB more than this, and
# when a test does not fit no release with a copy of its own goes out (OPS-034). Nothing at all when the database does not say its size.
restore_need_kb() {
  local bytes
  bytes="$(psql_q "SELECT pg_database_size('fbi')")" || return 1
  [[ "$bytes" =~ ^[0-9]+$ ]] || return 1
  echo $(( bytes / 1024 + 3 * 1024 * 1024 ))
}
# What a restore test (or a PITR one) that is running now holds on this disk, in KiB: a whole database for about an hour, which goes away when it ends (SEG-024).
restore_tests_kb() {
  local box dir kb total=0
  for box in predigol-restore-test predigol-pitr-test; do
    dir="$(docker inspect -f '{{range .Mounts}}{{if eq .Destination "/var/lib/postgresql/data"}}{{.Source}}{{end}}{{end}}' "$box" 2> /dev/null || true)"
    [[ -n "$dir" ]] || continue
    kb="$(du -skx "$dir" 2> /dev/null | cut -f1 || true)"   # (files come and go while it restores)
    total=$(( total + ${kb:-0} ))
  done
  echo "$total"
}
# The room a restore test loses each day, in KiB (OPS-041): what grows for good here - the database and RAW; the copies, the images and the logs rotate - and the
# database once more, because the test puts a second one beside it. Over the last two weeks of the storage report; nothing at all while it knows less than one.
# Only the days it grew (OPS-042): once a month the database gives several gigabytes back (BE-156), and for two weeks that would hide the pace it goes on growing at.
restore_eats_kb() {
  jq -nRr --arg since "$(date -u -d '14 days ago' +%F)" '
    def day: .date | strptime("%Y-%m-%d") | mktime / 86400;
    [inputs | fromjson? | select(type == "object" and (.db_bytes // 0) > 0 and (.date // "") >= $since)] | sort_by(.date)
    | select(length > 1) | select((.[-1] | day) - (.[0] | day) >= 7)
    | [range(1; length) as $i | {days: ((.[$i] | day) - (.[$i - 1] | day)), more: (2 * (.[$i].db_bytes - .[$i - 1].db_bytes) + (.[$i].raw_bytes // 0) - (.[$i - 1].raw_bytes // 0))}]
    | map(select(.more >= 0 and .days > 0)) | if length > 0 then (map(.more) | add) / 1024 / (map(.days) | add) | floor else 0 end' "$STATE/storage/history.jsonl" 2> /dev/null
}
# In how many days a restore test does not fit any more (0: today it does not): restore_days_left <KiB free, with what a running test holds> [KiB it loses a day, for when
# the storage report does not know yet]. Fails, and says nothing, when it cannot tell or when nothing grows.
restore_days_left() {
  local need eats fits
  need="$(restore_need_kb 2> /dev/null)" || return 1
  fits=$(( $1 - need )); if (( fits <= 0 )); then echo 0; return 0; fi
  eats="$(restore_eats_kb || true)"; [[ "$eats" =~ ^[0-9]+$ ]] || eats=${2:-0}
  (( eats > 0 )) || return 1
  echo $(( fits / eats ))
}

# What the worker and the API may do in the database (db/grants.sql), applied as the owner. Idempotent.
# The file travels through stdin, from the checkout: the container's copy is a bind mount of ONE file, which keeps pointing at the
# inode it was started with, and `git checkout` replaces the file (a new inode) - so after a deploy the container still showed the
# grants of the release before and the new ones were not applied (found by the F3 deploy: the referee tables had no grants for the
# API until the file was piped by hand).
apply_grants() {
  compose exec -T postgres psql -U fbi -d fbi -v ON_ERROR_STOP=1 -qX -f - < "$KIT/db/grants.sql" > /dev/null
}

# A one-off command in the backend image, as the database owner (the `ops` service). Never reads stdin.
ops() {
  compose --profile ops run --rm --no-deps -T ops "$@" < /dev/null
}

# The experiments' own container (docker-compose.yml: one CPU and a memory limit of its own), for bin/experiments-run.sh.
experiments() {
  compose --profile ops run --rm --no-deps -T experiments "$@" < /dev/null
}

log() { printf '%s %s\n' "$(date -u +%FT%TZ)" "$*"; }

# A message to the owner's Telegram. The host's alert bot (predigol.env: PREDIGOL_ALERT_BOT_TOKEN and PREDIGOL_ALERT_CHAT_ID, which no
# container receives) comes first; the application's FBI_TELEGRAM_* (app.env) are the fallback.
# HOW IT SPEAKS (OPS-039; the owner, 27-dec-2026: «que hable claro»). What happened and what to do, in words of a person, first; a name of the system, if it helps
# whoever has to look at it, on a line of its own. The bot has its name: no message begins with PrediGol's nor with the server's.
# From 10 p.m. to 7 a.m. in Colombia it arrives without a sound, as the application's own, and is read in the morning. LOUD=1 notify ...: what cannot wait.
# notify_ok: 0 Telegram took the message | 1 it did not answer | 2 no channel is configured (the caller of alerts_lib.sh tries again on its next run).
notify_ok() {
  local token chat hour quiet=()
  if [[ -n "${PREDIGOL_ALERT_BOT_TOKEN:-}" && -n "${PREDIGOL_ALERT_CHAT_ID:-}" ]]; then token=$PREDIGOL_ALERT_BOT_TOKEN; chat=$PREDIGOL_ALERT_CHAT_ID
  elif [[ -n "${FBI_TELEGRAM_BOT_TOKEN:-}" && -n "${FBI_TELEGRAM_CHAT_ID:-}" ]]; then token=$FBI_TELEGRAM_BOT_TOKEN; chat=$FBI_TELEGRAM_CHAT_ID  # a bot and a chat always travel as a pair
  else return 2; fi
  hour="$(TZ=America/Bogota date +%H)"
  if [[ -z "${LOUD:-}" ]] && (( 10#$hour >= 22 || 10#$hour < 7 )); then quiet=(--data-urlencode disable_notification=true); fi
  # The token travels in curl's config on stdin, not on its command line (which `ps` shows to every user).
  printf 'url = "https://api.telegram.org/bot%s/sendMessage"\n' "$token" |
    curl -fsS -m 15 -o /dev/null -K - --data-urlencode "chat_id=${chat}" "${quiet[@]}" \
      --data-urlencode "text=$*" || { log "notify: Telegram did not answer"; return 1; }
}
# For whoever says it once and does not come back to it (a copy that failed, the weekly summary): when Telegram does not answer, it is tried twice more,
# after 10 and 30 seconds. The alerts of alerts_lib.sh use notify_ok: they come back on their own every five minutes. Never fails the caller.
notify() { notify_ok "$@" || (( $? == 2 )) || { sleep 10; notify_ok "$@"; } || { sleep 30; notify_ok "$@"; } || true; }
# Which bot notify_ok would use, for the scripts that tell the owner about it (alert-test.sh, alert-drill.sh): "server" (PREDIGOL_ALERT_* in predigol.env), "app"
# (FBI_TELEGRAM_* in app.env) or nothing at all. The same two tests as notify_ok, in the same order; tests/vps_shell/test_notify.sh keeps the two in step.
alert_channel() {
  if [[ -n "${PREDIGOL_ALERT_BOT_TOKEN:-}" && -n "${PREDIGOL_ALERT_CHAT_ID:-}" ]]; then echo server
  elif [[ -n "${FBI_TELEGRAM_BOT_TOKEN:-}" && -n "${FBI_TELEGRAM_CHAT_ID:-}" ]]; then echo app
  fi
}

# A reason that a session wrote, after a colon: without its last point, and in lower case when it begins with a word and not with a code.
plain() {
  local said="${1%.}"
  [[ ! "$said" =~ ^[[:upper:]][[:lower:]] ]] || said="${said,}"
  printf '%s' "$said"
}
# An hour as the owner reads it, in Colombia: «las 3:00 p. m.», «la 1:05 p. m.».
hour_co() {
  local hour half=a
  hour="$(TZ=America/Bogota date -d "$1" +%-I:%M)" || return 1
  (( 10#$(TZ=America/Bogota date -d "$1" +%H) < 12 )) || half=p
  if [[ "$hour" == 1:* ]]; then echo "la $hour $half. m."; else echo "las $hour $half. m."; fi
}
# And a moment, after «hasta» or «desde»: today, its hour; if not, «mañana a las 3:00 p. m.», «ayer a las …», «el 29 de diciembre a las …».
when_co() {
  local -a months=("" enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre)
  local day today hour
  day="$(TZ=America/Bogota date -d "$1" +%F)" && today="$(TZ=America/Bogota date +%F)" && hour="$(hour_co "$1")" || return 1
  if [[ "$day" == "$today" ]]; then echo "$hour"
  elif [[ "$day" == "$(date -d "$today +1 day" +%F)" ]]; then echo "mañana a $hour"
  elif [[ "$day" == "$(date -d "$today -1 day" +%F)" ]]; then echo "ayer a $hour"
  else echo "el $((10#${day:8:2})) de ${months[$((10#${day:5:2}))]} a $hour"; fi
}
# The same, after a verb: «vence hoy a las 4:45 p. m.»
day_co() { local when; when="$(when_co "$1")" || return 1; if [[ "$when" == la* ]]; then echo "hoy a $when"; else echo "$when"; fi; }
# The newest whole copy of the database on this disk but the one named, as the owner reads it («ayer a las 11:52 p. m.»); nothing when there is none.
other_copy() {
  local file
  while IFS= read -r file; do
    [[ "$(basename "$file" .json)" != "${1:-}" && -e "${file%.json}.dump" ]] || continue
    when_co "$(jq -r .created_at "$file" 2> /dev/null)" 2> /dev/null && return 0
  done < <(find "$DB_BACKUPS" -maxdepth 1 -name 'predigol-*.json' 2> /dev/null | sort -r)
  return 0
}

# Healthchecks.io: ping <url> [fail|start]. Empty url = not configured. Never fails the caller.
ping_hc() {
  local url="${1:-}" kind="${2:-}"
  [[ -n "$url" ]] || return 0
  # Whoever has the address can say that all is well: like the bot's token, it travels on stdin (`ps` and the audit log show a command line; SEG-032).
  printf 'url = "%s"\n' "${url}${kind:+/$kind}" | curl -fsS -m 10 --retry 3 -o /dev/null -K - || log "ping: ${url%%/*}... did not answer"
}

# One at a time: `exclusive deploy` takes $STATE/deploy.lock for the rest of the script, or exits saying another
# run holds it. (A deploy that was still waiting for health once recorded its versions after a newer deploy.)
# A second lock in the same script needs its own descriptor: `exclusive pitr` after `exclusive deploy 8`.
exclusive() {
  local fd="${2:-9}"
  eval "exec $fd> \"\$STATE/\$1.lock\""
  flock -n "$fd" && return 0
  # A switch that is being changed (bin/switch.sh, SEG-034) has the deploy's lock for two or three minutes, and a release may get here in them: it waits for the switch.
  if [[ "$1" == deploy && -e "$STATE/deploy.lock.switch" ]]; then
    log "a switch is being changed: waiting for it"
    if flock -w "${SWITCH_LOCK_SECS:-600}" "$fd"; then return 0; fi
  fi
  log "another $1 is running (lock $STATE/$1.lock)"; exit 1
}

# The dump whose restore test runs right now, or nothing (OPS-036). restore-test.sh writes the name once it has its lock: without the lock it says nothing.
testing_now() { flock -n "$STATE/restore-test.lock" true 2> /dev/null || cat "$STATE/restore-test.now" 2> /dev/null || true; }

# True while a deploy, a rollback or an import runs: the monitor then leaves the containers alone.
deploying() { ! flock -n "$STATE/deploy.lock" true 2> /dev/null; }

# When the newest copy of the database PROVEN off this server was made (UTC, ISO), or nothing at all. backup.sh leaves the proof in
# state/offsite.json once every tier holds the copy with its size checked; the manifests still on this disk are read as well.
# SEG-013: the proof used to live only in the dump's own manifest, which leaves with the dump. With several deploys a day the timer's dump
# rotates out within hours, and then the monitor and the console said that no copy had ever left the server while R2 had every one of them
# (18-22 Dec 2026) - and could not have told that apart from the day the copies really stop. Never fails the caller.
offsite_verified_at() {
  local f
  {
    jq -r '.verified_at // empty' "$STATE/offsite.json" 2> /dev/null || true
    for f in "$DB_BACKUPS"/predigol-*.json; do jq -r '.offsite.verified_at // empty' "$f" 2> /dev/null || true; done
  } | { grep -E '^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$' || true; } | sort | tail -n 1
}
