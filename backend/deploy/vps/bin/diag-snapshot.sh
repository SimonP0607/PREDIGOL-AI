#!/usr/bin/env bash
# diag-snapshot.sh - what the account predigol-diag reads of the server (SEG-025; S4, piece P4). Run by root every minute (predigol-diag-snapshot.timer).
#
# That account never runs a command on the server: it READS what this script wrote. Everything below is made by root, passed through bin/diag-sanitize (no e-mails,
# no public addresses, no keys, no passwords), and put in $DIAG_DIR/snapshots with the group predigol-diag able to read it and nobody but root able to change it.
# bin/predigol-diag-shell is the program that shows it.
#
#   status.txt     containers, restarts, load, failed units, timers          | quick: every minute
#   health.txt     the last verdict of the health check                      |
#   versions.txt   what runs: backend, web, database image, migration, kernel|
#   deploys.txt    the release that runs now and the last ones               |
#   deploys/RELEASE.txt  each of the last eight, step by step: what the chain wrote and the end of what each of its steps wrote (again while it moves)
#   alerts.txt     the alerts that are open now                              |
#   incidents.txt  the last events of the incident register                  |
#   logs/SERVICE.log  postgres api worker messenger web caddy + access (Caddy's access log, compacted): the last 48 h, 20 MB at most per file
#   logs/kit.log   what the units of the kit wrote (copies, PITR, maintenance...), without the routine of the health check    | full: every 5 minutes
#   disk.txt       space, the biggest folders, docker                        | full: every 5 minutes
#   backups.txt    local dumps, the restore test, the off-server copy, PITR  |
#   config.txt     the names of the settings (SET / EMPTY), the value of those that are a plain word as the worker runs with them (bin/diag-measure says which), and
#                  the baseline of the alert "the configuration changed"
#   access.txt     who can sign in and how: the keys by fingerprint, what each may run, and what sshd allows
#
#   bin/diag-snapshot.sh [--full] [--only NAME]       --full: do the five-minute sections too | --only: just that one (status, health, ...)
#
# One run at a time (a lock); each section is written to a temporary file and moved into place, so the reader never sees half a file; a section that could not be
# made keeps its previous content under one line that says so (and how old it is: the reader sees that too). Exit 0 always, unless the folders cannot be made.
# Environment (tests): PREDIGOL_DIAG_DIR, PREDIGOL_DIAG_GROUP, PREDIGOL_DIAG_SANITIZE, PREDIGOL_DIAG_SECRET_FILES, ACCESS_LOG, RELEASES, DIAG_KEYS, SNAP_NOW (epoch).
set -Eeuo pipefail
HERE="$(dirname "$(readlink -f "$0")")"
# shellcheck source=bin/lib.sh
. "$HERE/lib.sh"
umask 027
export LC_ALL=C   # the comparisons of time stamps below are plain string comparisons

DIAG_DIR="${PREDIGOL_DIAG_DIR:-/var/lib/predigol-diag}"
DIAG_GROUP="${PREDIGOL_DIAG_GROUP:-predigol-diag}"
SANITIZE="${PREDIGOL_DIAG_SANITIZE:-$HERE/diag-sanitize}"
SNAP="$DIAG_DIR/snapshots"
PRIV="$DIAG_DIR/private"
export PREDIGOL_DIAG_SALT_FILE="${PREDIGOL_DIAG_SALT_FILE:-$PRIV/ip-salt}"
ACCESS_LOG="${ACCESS_LOG:-$PREDIGOL_DATA/caddy/data/access.log}"
SERVICES="postgres api worker messenger web caddy"
RELEASES="${RELEASES:-/root/releases}"
RELEASES_KEPT=8
DIAG_KEYS="${DIAG_KEYS:-/root/.ssh/authorized_keys /etc/ssh/predigol-diag.keys}"
LOG_KEEP_SECS=$((48 * 3600))
LOG_MAX_BYTES=$((20 * 1024 * 1024))
LOG_BATCH_LINES=200000
LOG_TAIL_LINES=20000
FULL_EVERY=290
NOW="${SNAP_NOW:-$(date +%s)}"
BACKEND_DIR="$(cd "$KIT/../.." && pwd)"
WEB_DIR="${PREDIGOL_WEB_SRC:-/opt/predigol/web}"

want_full=0
only=""
while (( $# > 0 )); do
  case "$1" in
    --full) want_full=1 ;;
    --only) only="${2:-}"; shift ;;
    *) echo "usage: diag-snapshot.sh [--full] [--only NAME]" >&2; exit 2 ;;
  esac
  shift
done

# --- folders: root writes, the group reads ------------------------------------------------------------------------------------------------
GROUP_ARGS=()
if getent group "$DIAG_GROUP" > /dev/null 2>&1; then GROUP_ARGS=(-g "$DIAG_GROUP"); fi
install -d -m 0750 -o root "${GROUP_ARGS[@]}" "$DIAG_DIR"
install -d -m 2750 -o root "${GROUP_ARGS[@]}" "$SNAP" "$SNAP/logs" "$SNAP/deploys"
install -d -m 0700 -o root -g root "$PRIV" "$PRIV/cursors"
# install -m 2750 does not always keep the setgid bit on a directory that exists already
chmod g+s "$SNAP" "$SNAP/logs" "$SNAP/deploys" 2> /dev/null || true

exec 9> "$STATE/diag-snapshot.lock"
flock -n 9 || { log "diag-snapshot: the previous run is still going"; exit 0; }

# --- helpers ------------------------------------------------------------------------------------------------------------------------------
stamp() { date -u -d "@$NOW" +%FT%TZ; }
age_min() { echo $(( (NOW - $(stat -c %Y "$1" 2> /dev/null || echo "$NOW")) / 60 )); }
newtmp() { mktemp "$SNAP/.${1//\//-}.XXXXXX"; }   # in the same place, so that mv is atomic

# Publish a finished temporary file: readable by the group, the owner root.
publish() {  # tmp dest
  chmod 0640 "$1"
  if (( ${#GROUP_ARGS[@]} )); then chgrp "$DIAG_GROUP" "$1"; fi
  mv -f "$1" "$2"
}

# render NAME FUNCTION: the output of FUNCTION, sanitized, becomes snapshots/NAME.txt. A failure keeps the previous text under one line about it.
render() {
  local name=$1 fn=$2 out="$SNAP/$1.txt" tmp err rc=0 reason prev
  tmp=$(newtmp "$name"); err=$(newtmp "$name.err")
  { "$fn" 2> "$err"; } | "$SANITIZE" > "$tmp" || rc=$?
  if (( rc == 0 )); then
    publish "$tmp" "$out"
  else
    reason=$(head -n 1 "$err" | head -c 200 | "$SANITIZE" 2> /dev/null || true)
    prev=""
    # the previous text, without the failure line an earlier run put on top of it
    [[ -r "$out" ]] && prev=$(grep -v '^# COULD NOT BE REFRESHED' "$out" || true)
    { printf '# COULD NOT BE REFRESHED at %s (exit %s): %s\n' "$(stamp)" "$rc" "${reason:-no message}"; printf '%s\n' "$prev"; } > "$tmp"
    publish "$tmp" "$out"
    log "diag-snapshot: $name could not be refreshed (exit $rc)"
  fi
  rm -f "$err" "$tmp" 2> /dev/null || true
}

# One value from the database, read-only, in the postgres container, with a time limit. Empty when it cannot be read.
pg() {
  timeout 15 docker exec -i predigol-postgres psql -U fbi -d fbi -v ON_ERROR_STOP=1 -qAtX \
    -c "SET default_transaction_read_only = on" -c "$1" < /dev/null 2> /dev/null | tail -n 1 || true
}

# --- the sections -------------------------------------------------------------------------------------------------------------------------
sec_status() {
  echo "# written $(stamp) UTC on $(hostname); server time zone $(cat /etc/timezone 2> /dev/null || echo '?')"
  echo "uptime: $(uptime -p 2> /dev/null || echo '?'); load average: $(cut -d' ' -f1-3 /proc/loadavg 2> /dev/null || echo '?')"
  free -m 2> /dev/null | sed -n '1,2p' || true
  echo
  echo "containers (name | state | status | image):"
  timeout 20 docker ps -a --filter 'name=^predigol-' --format '{{.Names}} | {{.State}} | {{.Status}} | {{.Image}}' 2> /dev/null | sort || echo "(docker did not answer)"
  echo
  echo "restarts and start time (a count that grows is a restart loop):"
  local svc now
  local -a names
  read -r -a names <<< "$SERVICES"
  now=$(timeout 10 docker inspect -f '{{.Name}} restarts={{.RestartCount}} started={{.State.StartedAt}} oom_killed={{.State.OOMKilled}} exit_code={{.State.ExitCode}}' "${names[@]/#/predigol-}" 2> /dev/null || true)
  for svc in $SERVICES; do grep "^/predigol-$svc " <<< "$now" || echo "/predigol-$svc: no such container"; done
  echo
  echo "units that failed:"
  systemctl --failed --no-legend --plain --no-pager 2> /dev/null | sed 's/^/  /' | grep . || echo "  none"
  echo "timers of the kit (next | left | last | passed | unit):"
  systemctl list-timers 'predigol-*' --no-legend --plain --no-pager 2> /dev/null | sed 's/^/  /' || true
  if [[ -e /var/run/reboot-required ]]; then echo "reboot required: yes"; else echo "reboot required: no"; fi
  if deploying; then echo "a deploy, a rollback or an import is running now"; else echo "no deploy is running"; fi
}

sec_health() {
  if [[ -r "$STATE/health.json" ]]; then
    echo "# the verdict of the health check, $(age_min "$STATE/health.json") min old"
    jq . "$STATE/health.json"
  else
    echo "no health verdict yet"
  fi
}

sec_versions() {
  echo "what the last deploy started (state/versions.env):"
  sed 's/^/  /' "$STATE/versions.env" 2> /dev/null || echo "  (none yet)"
  echo
  echo "checkouts on the server (commit, date, subject; files changed locally):"
  local d
  for d in "$BACKEND_DIR" "$WEB_DIR"; do
    printf '  %s: ' "$(basename "$d")"
    git -C "$d" log -1 --format='%h %cI %s' 2> /dev/null | head -c 200 || echo "(not a checkout)"
    printf '     local changes: %s\n' "$(git -C "$d" status --porcelain --untracked-files=no 2> /dev/null | wc -l | tr -d ' ')"
  done
  echo
  echo "database: migration $(pg 'select version_num from alembic_version'); $(pg 'show server_version')"
  echo "images in use:"
  timeout 10 docker ps --filter 'name=^predigol-' --format '  {{.Names}} {{.Image}}' 2> /dev/null | sort || true
  echo "kernel: $(uname -r); $(. /etc/os-release 2> /dev/null && echo "${PRETTY_NAME:-?}"); docker $(timeout 10 docker version --format '{{.Server.Version}}' 2> /dev/null || echo '?')"
}

sec_deploys() {
  local r n=0
  echo "releases, newest first (what the chain wrote of each; the last lines of the newest one):"
  while IFS= read -r r; do
    [[ -n "$r" ]] || continue
    n=$((n + 1))
    if [[ -s "$RELEASES/$r/chain.status" ]]; then echo "  $r: $(tr '\n' ' ' < "$RELEASES/$r/chain.status" | head -c 200)"; else echo "  $r: no status yet (running, or it never started)"; fi
    (( n > 1 )) || tail -n 6 "$RELEASES/$r/chain.log" 2> /dev/null | cut -c1-240 | sed 's/^/      /' || true
  done < <(ls -1t "$RELEASES" 2> /dev/null | head -n 12 || true)
  (( n > 0 )) || echo "  none"
  echo "one of the last $RELEASES_KEPT, step by step: deploys NAME, or deploys COMMIT"
  echo "last deploys (time UTC | backend | web | previous backend | previous web | note):"
  if [[ -s "$STATE/deploys.log" ]]; then tail -n 40 "$STATE/deploys.log" | sed 's/\t/ | /g; s/^/  /'; else echo "  none recorded"; fi
}

# One release, step by step: what the chain wrote, and of each step the lines that say NOT OK and the end of what it wrote.
RELEASE=""
sec_release() {
  local d="$RELEASES/$RELEASE" f n
  echo "# release $RELEASE, written $(stamp)"
  if [[ -s "$d/chain.status" ]]; then echo "status: $(tr '\n' ' ' < "$d/chain.status" | head -c 200)"; else echo "status: none yet (it is running, or it never started)"; fi
  for f in chain.log precheck.log backup.log step_backup.out restore.log model_code_guard.out deploy_with_retries.log deploy.log smoke.log verify.log post_reads.log \
           followups.log followup.10min.log followup.30min.log followup.60min.log; do
    [[ -s "$d/$f" ]] || continue
    case "$f" in chain.log) n=200 ;; deploy.log) n=120 ;; *) n=40 ;; esac
    echo
    echo "== $f: $(wc -l < "$d/$f") lines, the last one at $(date -u -r "$d/$f" +%H:%M:%S) UTC; the end of it"
    { head -n "-$n" "$d/$f" | grep -F 'NOT OK' | head -n 20 || true; tail -n "$n" "$d/$f"; } | cut -c1-300 | sed 's/^/  /'
  done
}
# The last ones, each in its file: made when it is not there and again while anything of that release moves; the older ones go.
collect_releases() {
  local r f kept=" "
  while IFS= read -r r; do
    [[ -d "$RELEASES/$r" && "$r" =~ ^[A-Za-z0-9][A-Za-z0-9._-]{0,80}$ ]] || continue
    kept+="$r "
    # again when something of it is newer than what is written, or so new that it could have come while that was being written
    if [[ ! -e "$SNAP/deploys/$r.txt" || -n "$(find "$RELEASES/$r" -maxdepth 1 -type f ! -name 'lockwatch*' \( -newer "$SNAP/deploys/$r.txt" -o -mmin -3 \) -print -quit)" ]]; then
      RELEASE=$r; render "deploys/$r" sec_release
    fi
  done < <(ls -1t "$RELEASES" 2> /dev/null | head -n "$RELEASES_KEPT" || true)
  for f in "$SNAP"/deploys/*.txt; do
    r=${f##*/}; r=${r%.txt}
    [[ "$kept" == *" $r "* ]] || rm -f "$f"
  done
}

sec_alerts() {
  if [[ -r "$STATE/alerts.json" ]] && jq -e 'type == "object"' "$STATE/alerts.json" > /dev/null 2>&1; then
    local n
    n=$(jq 'length' "$STATE/alerts.json")
    echo "open alerts: $n   (key | severity | since | incident | last message that reached the owner | text)"
    jq -r 'to_entries | sort_by(.value.since) | .[] | "  " + ([.key, .value.sev, .value.since, .value.incident, (if (.value.last_sent // 0) == 0 then "never" else (.value.last_sent | todate) end), .value.text] | join(" | "))' "$STATE/alerts.json"
  else
    echo "open alerts: unknown (state/alerts.json is not there or not readable)"
  fi
}

sec_incidents() {
  if [[ -r "$STATE/incidents.jsonl" ]]; then
    local lines
    lines=$(jq -cR 'fromjson? | select(type == "object")' "$STATE/incidents.jsonl" 2> /dev/null || true)
    echo "incident register: $(printf '%s\n' "$lines" | grep -c . || true) events in all; the last 40 (time | event | incident | key | severity | text):"
    printf '%s\n' "$lines" | tail -n 40 | jq -r '"  " + ([.at, .event, .incident, .key, .severity, (.text // .value // ""), (if .minutes then "(\(.minutes) min)" else "" end)] | join(" | "))' 2> /dev/null || true
  else
    echo "incident register: empty (no state/incidents.jsonl)"
  fi
}

sec_disk() {
  echo "space:"
  df -hT / "$PREDIGOL_DATA" 2> /dev/null | awk '!seen[$0]++' | sed 's/^/  /'
  echo "inodes:"
  df -i / 2> /dev/null | sed 's/^/  /'
  echo "the folders that grow (du, at most 30 s):"
  local d
  for d in pgdata backups raw caddy state pgbackrest-spool; do
    [[ -e "$PREDIGOL_DATA/$d" ]] && { timeout 30 du -sh --one-file-system "$PREDIGOL_DATA/$d" 2> /dev/null | sed 's/^/  /' || echo "  $d: du timed out"; }
  done
  echo "docker:"
  timeout 20 docker system df 2> /dev/null | sed 's/^/  /' || echo "  (docker did not answer)"
  echo "journal: $(journalctl --disk-usage 2> /dev/null | sed 's/^Archived and active journals take up //; s/ in the file system.*//' || echo '?')"
  echo "disk.history (day, KB used), last 10:"
  tail -n 10 "$STATE/disk.history" 2> /dev/null | sed 's/^/  /' || true
}

sec_backups() {
  echo "local dumps, newest first (state of $DB_BACKUPS):"
  ls -lt --time-style=long-iso "$DB_BACKUPS" 2> /dev/null | sed -n '2,13p' | sed 's/^/  /' || echo "  (none)"
  local f
  for f in restore-test lock-check raw-sync pitr-backup pitr-verify pitr-test incident-dump; do
    echo
    echo "== state/$f.json ($( [[ -r "$STATE/$f.json" ]] && echo "$(age_min "$STATE/$f.json") min old" || echo 'not there'))"
    jq -c . "$STATE/$f.json" 2> /dev/null || true
  done
}

sec_config() {
  local f
  for f in /etc/predigol/predigol.env /etc/predigol/app.env; do
    echo "== $(basename "$f"): the names of the settings; SET has a value, EMPTY has none"
    if [[ -r "$f" ]]; then
      awk '/^[A-Za-z_][A-Za-z0-9_]*=/ { n = $0; sub(/=.*/, "", n); v = substr($0, length(n) + 2); print "  " n "=" (v == "" ? "EMPTY" : "SET") }' "$f" | sort
    else
      echo "  (cannot read it)"
    fi
  done
  echo
  echo "== the settings that are a plain word or a number, as the worker runs with them (a change in app.env reaches it when it starts again)"
  PREDIGOL_DIAG_SANITIZE="$SANITIZE" "$HERE/diag-measure" settings 2> /dev/null | sed 's/^/  /' || echo "  (the worker did not answer)"
  echo
  echo "== the baseline of the alert \"the configuration changed\""
  "$HERE/config-baseline.sh" --status 2>&1 || true
}

sec_access() {
  local f line
  for f in $DIAG_KEYS; do
    echo "keys of $f (fingerprint | what it may run):"
    if [[ ! -r "$f" ]]; then echo "  (not there)"; continue; fi
    while IFS= read -r line || [[ -n "$line" ]]; do
      [[ -n "$line" && "$line" != \#* ]] || continue
      printf '  %s | %s\n' "$(ssh-keygen -lf /dev/stdin <<< "$line" 2> /dev/null | cut -d' ' -f2- || echo '?')" \
        "$(grep -oE 'command="[^"]*"' <<< "$line" || echo 'anything: a shell')"
    done < "$f"
  done
  echo "orders refused to predigol-diag in the last day: $(journalctl -t predigol-diag-shell -S -24h -o cat --no-pager 2> /dev/null | grep -c 'REJECTED' || true)"
  echo "what sshd allows:"
  sshd -T 2> /dev/null | grep -E '^(permitrootlogin|passwordauthentication|kbdinteractiveauthentication|maxauthtries|logingracetime|allowusers|x11forwarding|allowtcpforwarding) ' | sed 's/^/  /' || echo "  (sshd -T did not answer)"
  echo "people and programs with a shell:"
  awk -F: '$7 !~ /(nologin|false|sync|shutdown|halt)$/ { print "  " $1 " (uid " $3 ")" }' /etc/passwd
}

# --- logs: only what is new since the last run, sanitized, appended, trimmed to 48 h and 20 MB ---------------------------------------------
trim_log() {  # file
  local f=$1 first cutoff tmp
  [[ -s "$f" ]] || return 0
  cutoff=$(date -u -d "@$((NOW - LOG_KEEP_SECS))" +%Y-%m-%dT%H:%M:%S)
  first=$(head -n 1 "$f" | cut -d' ' -f1)
  if [[ "$first" < "$cutoff" ]]; then
    tmp=$(newtmp trim); awk -v c="$cutoff" '$1 >= c' "$f" > "$tmp"; publish "$tmp" "$f"
  fi
  if (( $(stat -c %s "$f") > LOG_MAX_BYTES )); then
    tmp=$(newtmp trim); tail -c $((LOG_MAX_BYTES * 3 / 4)) "$f" | sed 1d > "$tmp"; publish "$tmp" "$f"
  fi
}

# The lines of RAW (each "TIMESTAMP text"), sanitized, go to the end of logs/NAME.log. 0 = added (or nothing to add), 1 = the sanitizer failed: nothing was added.
append_log() {  # name raw-file
  local name=$1 raw=$2 tmp dest="$SNAP/logs/$1.log"
  [[ -s "$raw" ]] || return 0
  tmp=$(newtmp "log.$name")
  if ! "$SANITIZE" < "$raw" > "$tmp"; then rm -f "$tmp"; log "diag-snapshot: the sanitizer failed on the $name log: nothing was added"; return 1; fi
  if [[ ! -e "$dest" ]]; then
    : > "$dest"; chmod 0640 "$dest"
    if (( ${#GROUP_ARGS[@]} )); then chgrp "$DIAG_GROUP" "$dest"; fi
  fi
  cat "$tmp" >> "$dest"
  rm -f "$tmp"
  trim_log "$dest"
}

collect_service_log() {  # service
  local svc=$1 cur="$PRIV/cursors/$1" since last="" raw end read=0
  if [[ -s "$cur" ]]; then since=$(< "$cur"); last=$since; else since="48h"; fi
  raw=$(mktemp "$PRIV/.raw.XXXXXX")
  # docker prints the container's stderr on its own stderr: both are the log; the time stamp is fixed-width, so a plain sort puts them in order
  # Every minute there is little new, and told how many lines docker reads from the end, not 100 MB from the start: only when that many come does it read them all.
  for end in "$LOG_TAIL_LINES" all; do
    timeout 30 docker logs --timestamps --since "$since" --tail "$end" "predigol-$svc" 2>&1 | tail -n "$LOG_BATCH_LINES" | sort -s -k1,1 > "$raw.all" || { read=1; break; }
    (( $(wc -l < "$raw.all") >= LOG_TAIL_LINES )) || break
  done
  if (( read == 0 )); then
    awk -v last="$last" '$1 ~ /^[0-9]{4}-[0-9]{2}-[0-9]{2}T/ && $1 > last' "$raw.all" > "$raw"
    if [[ -s "$raw" ]] && append_log "$svc" "$raw"; then tail -n 1 "$raw" | cut -d' ' -f1 > "$cur"; fi
  fi
  rm -f "$raw" "$raw.all"
}

collect_access_log() {
  local cur="$PRIV/cursors/access" since raw
  [[ -r "$ACCESS_LOG" ]] || return 0
  if [[ -s "$cur" ]]; then since=$(< "$cur"); else since=$((NOW - LOG_KEEP_SECS)); fi
  raw=$(mktemp "$PRIV/.raw.XXXXXX")
  # one short line per request: no headers, no cookies, no query string (jq cuts it here; the sanitizer would too). Column 1 is Caddy's own time (the cursor).
  # And from the end of the file: the lines after the cursor are the last ones, and the other 20 MB are not read.
  tac "$ACCESS_LOG" | awk -v since="$since" 'match($0, /"ts":[0-9.]+/) { if (substr($0, RSTART + 5, RLENGTH - 5) + 0 <= since + 0) exit } { print }' | head -n "$LOG_BATCH_LINES" | tac | jq -rR --argjson since "$since" '
    fromjson? | select(type == "object" and ((.ts // 0) > $since))
    | "\(.ts)\t\(.ts | floor | strftime("%Y-%m-%dT%H:%M:%SZ")) \(.status // "-") \(.request.method // "-") \(.request.host // "-") \((.request.uri // "-") | split("?")[0]) \(((.duration // 0) * 1000) | floor)ms \(.size // 0)B ip=\(.request.client_ip // .request.remote_ip // "-")"' \
    2> /dev/null | sort -s -k1,1n > "$raw.all" || true
  if [[ -s "$raw.all" ]]; then
    cut -f2- "$raw.all" > "$raw"
    if append_log "access" "$raw"; then tail -n 1 "$raw.all" | cut -f1 > "$cur"; fi
  fi
  rm -f "$raw" "$raw.all"
}

# What the units of the kit wrote. Without the health check's routine (thousands of lines a day; its verdict is health.txt) nor systemd's own when all goes well.
collect_kit_log() {
  local cur="$PRIV/cursors/kit" since raw
  if [[ -s "$cur" ]]; then since=$(< "$cur"); else since=$(( (NOW - LOG_KEEP_SECS) * 1000000 )); fi
  raw=$(mktemp "$PRIV/.raw.XXXXXX")
  timeout 60 journalctl -q --no-pager -o json --output-fields=MESSAGE,PRIORITY,_SYSTEMD_UNIT,UNIT -u 'predigol-*' --since "@$((since / 1000000))" 2> /dev/null | jq -rR --argjson since "$since" '
    fromjson? | (.__REALTIME_TIMESTAMP | tonumber) as $at | select($at > $since)
    | (.UNIT // ._SYSTEMD_UNIT // "-" | sub("\\.service$"; "")) as $unit | (.PRIORITY // "6" | tonumber) as $priority
    | select(($unit | startswith("predigol-diag") | not) and ($priority <= 5 or (.UNIT == null and $unit != "predigol-health")))
    | "\($at)\t\($at / 1000000 | floor | strftime("%Y-%m-%dT%H:%M:%SZ")) \($unit): \(.MESSAGE | if type == "string" then gsub("[\\n\\r\\t]"; " ") else "(not text, or too long)" end)"' \
    2> /dev/null | tail -n "$LOG_BATCH_LINES" > "$raw.all" || true
  if [[ -s "$raw.all" ]]; then
    cut -f2- "$raw.all" > "$raw"
    if append_log "kit" "$raw"; then tail -n 1 "$raw.all" | cut -f1 > "$cur"; fi
  fi
  rm -f "$raw" "$raw.all"
}

collect_logs() {
  local svc
  for svc in $SERVICES; do collect_service_log "$svc" || log "diag-snapshot: the $svc log could not be collected"; done
  collect_access_log || log "diag-snapshot: Caddy's access log could not be collected"
  if [[ "$mode" == full || "$only" == logs ]]; then collect_kit_log || log "diag-snapshot: what the units of the kit wrote could not be collected"; fi
}

# --- what to do this minute -------------------------------------------------------------------------------------------------------------
cleanup() { rm -f "$SNAP"/.*.?????? "$PRIV"/.raw.* 2> /dev/null || true; }
trap cleanup EXIT
cleanup   # leftovers of a run that was killed

mode=quick
if (( want_full )) || [[ ! -e "$PRIV/last-full" ]] || (( NOW - $(stat -c %Y "$PRIV/last-full") >= FULL_EVERY )); then mode=full; fi

run_section() {  # name function quick|full
  [[ -z "$only" || "$only" == "$1" ]] || return 0
  [[ "$3" == quick || "$mode" == full || -n "$only" ]] || return 0
  render "$1" "$2"
}

run_section status sec_status quick
run_section health sec_health quick
run_section versions sec_versions quick
run_section deploys sec_deploys quick
if [[ -z "$only" || "$only" == deploys ]]; then collect_releases; fi
run_section alerts sec_alerts quick
run_section incidents sec_incidents quick
run_section disk sec_disk full
run_section backups sec_backups full
run_section config sec_config full
run_section access sec_access full
if [[ -z "$only" || "$only" == logs ]]; then collect_logs; fi
if [[ "$mode" == full && -z "$only" ]]; then : > "$PRIV/last-full"; touch -d "@$NOW" "$PRIV/last-full"; fi
exit 0
