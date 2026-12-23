#!/usr/bin/env bash
# Test of diag-snapshot.sh (SEG-025): what root writes for the diagnostic account to read. A fake docker, a fake lib.sh, the real diag-sanitize and
# jq/git/awk; no network, no production. The folders are a scratch directory.
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
SRC=$(cd "$HERE/../../deploy/vps/bin" && pwd)
PASS=0; FAIL=0
ok() { PASS=$((PASS + 1)); echo "ok   $*"; }
no() { FAIL=$((FAIL + 1)); echo "FAIL $*"; }
eq() { if [[ "$1" == "$2" ]]; then ok "$3"; else no "$3: got '$1', expected '$2'"; fi; }
has() { case "$1" in *"$2"*) ok "$3" ;; *) no "$3: '$2' not in: ${1:0:300}" ;; esac; }
lacks() { case "$1" in *"$2"*) no "$3: '$2' is there: ${1:0:300}" ;; *) ok "$3" ;; esac; }

T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
KITDIR=$T/repo/deploy/vps; BIN=$KITDIR/bin; OPS=$T/ops; STATE=$T/data/state; DATA=$T/data; FAKE=$T/docker; FB=$T/fakebin
mkdir -p "$BIN" "$STATE" "$DATA/backups/db" "$DATA/caddy/data" "$FAKE" "$FB" "$T/etc"
cp "$SRC/diag-snapshot.sh" "$SRC/diag-sanitize" "$SRC/diag-measure" "$BIN/"; chmod +x "$BIN/diag-snapshot.sh" "$BIN/diag-sanitize" "$BIN/diag-measure"
sed -i 's|^LOG_MAX_BYTES=.*|LOG_MAX_BYTES=${TEST_LOG_MAX_BYTES:-20971520}|' "$BIN/diag-snapshot.sh"   # the one limit a test needs to make small

cat > "$BIN/lib.sh" <<LIB
KIT="$KITDIR"; STATE="$STATE"; PREDIGOL_DATA="$DATA"; DB_BACKUPS="$DATA/backups/db"
log() { printf '%s %s\n' "\$(date -u +%FT%TZ)" "\$*"; }
deploying() { [[ -e "$T/deploying" ]]; }
LIB
cat > "$BIN/config-baseline.sh" <<'CB'
#!/usr/bin/env bash
echo "config-baseline: taken 2026-10-26T20:00:00Z (30 files). Nothing differs from it now"
CB
chmod +x "$BIN/config-baseline.sh"

# --- fakes ---------------------------------------------------------------------------------------------------------------------------------
cat > "$FB/docker" <<'DOCKER'
#!/usr/bin/env bash
d=$FAKE_DOCKER_DIR
[[ -n "${FAKE_DOCKER_SLEEP:-}" ]] && sleep "$FAKE_DOCKER_SLEEP"
case "$1" in
  ps) if [[ " $* " == *"{{.Names}} {{.Image}}"* ]]; then cat "$d/ps-images.txt"; else cat "$d/ps.txt"; fi ;;
  inspect) rc=0
    if [[ "$*" == *".Config.Env"* ]]; then cat "$d/inspect.env"; exit; fi
    for name in "$@"; do [[ "$name" == predigol-* ]] || continue; cat "$d/inspect.$name" 2> /dev/null || { echo "Error: No such object: $name" >&2; rc=1; }; done
    exit $rc ;;
  logs)
    name=${!#}; since=""; prev=""; end=all
    for a in "$@"; do [[ "$prev" == --since ]] && since=$a; [[ "$prev" == --tail ]] && end=$a; prev=$a; done
    echo "$name $end" >> "$d/logs.calls"
    from_the_end() { if [[ "$end" == all ]]; then cat; else tail -n "$end"; fi; }
    [[ -r "$d/logs.$name" ]] || { echo "Error response from daemon: No such container: $name" >&2; exit 1; }
    if [[ "$since" =~ ^[0-9]{4}- ]]; then awk -v s="$since" '$1 >= s' "$d/logs.$name"; else cat "$d/logs.$name"; fi | from_the_end
    [[ -r "$d/logs.$name.err" ]] && cat "$d/logs.$name.err" >&2
    exit 0 ;;
  exec) last=${!#}
    case "$last" in *alembic_version*) echo 0113 ;; *server_version*) echo "16.4 (Debian 16.4-1)" ;; esac ;;
  system) echo "TYPE   TOTAL  ACTIVE  SIZE"; echo "Images 12     6       3.4GB" ;;
  version) echo "29.9.2" ;;
  *) echo "fake docker: $*" >&2; exit 1 ;;
esac
DOCKER
cat > "$FB/systemctl" <<'SYS'
#!/usr/bin/env bash
case "$*" in
  *--failed*) [[ -r "$FAKE_DOCKER_DIR/failed-units" ]] && cat "$FAKE_DOCKER_DIR/failed-units" ;;
  *list-timers*) echo "Mon 2026-10-26 23:55:00 UTC 4min left Mon 2026-10-26 23:50:00 UTC 1min ago predigol-health.timer predigol-health.service" ;;
esac
exit 0
SYS
cat > "$FB/journalctl" <<'JC'
#!/usr/bin/env bash
case "$*" in
  *"-u predigol-*"*) echo run >> "$FAKE_DOCKER_DIR/journal.calls"; cat "$FAKE_DOCKER_DIR/journal.json" 2> /dev/null ;;
  *predigol-diag-shell*) printf '%s\n' "from=1.2.3.4 REJECTED reason=unknown_command cmd=bash" "from=1.2.3.4 ALLOWED verb=status" "from=1.2.3.4 REJECTED reason=too_long cmd=x" ;;
  *) echo "Archived and active journals take up 120.0M in the file system." ;;
esac
JC
cat > "$FB/sshd" <<'SD'
#!/usr/bin/env bash
printf '%s\n' "port 22" "permitrootlogin without-password" "passwordauthentication no" "maxauthtries 3" "hostkey /etc/ssh/ssh_host_ed25519_key"
SD
chmod +x "$FB/docker" "$FB/systemctl" "$FB/journalctl" "$FB/sshd"
if [[ $EUID -ne 0 ]]; then   # on the server it runs as root; here, whoever runs the suite is the owner of what it writes
  cat > "$FB/install" <<IN
#!/usr/bin/env bash
args=(); while (( \$# )); do case "\$1" in -o | -g) shift 2 ;; *) args+=("\$1"); shift ;; esac; done
exec $(command -v install) "\${args[@]}"
IN
  chmod +x "$FB/install"
fi
export FAKE_DOCKER_DIR=$FAKE PATH="$FB:$PATH" PREDIGOL_DIAG_DIR=$OPS PREDIGOL_DIAG_GROUP=predigol-diag-none-$$ PREDIGOL_WEB_SRC=$T/web

# --- a world to look at -----------------------------------------------------------------------------------------------------------------------
git -c init.defaultBranch=main init -q "$T/repo" && git -C "$T/repo" -c user.name=t -c user.email=t@t -c commit.gpgsign=false commit -q --allow-empty -m "backend: security S3 - the last commit"
git -c init.defaultBranch=main init -q "$T/web" && git -C "$T/web" -c user.name=t -c user.email=t@t -c commit.gpgsign=false commit -q --allow-empty -m "web: the last web commit"
printf '%s\n' "predigol-postgres | running | Up 3 days (healthy) | predigol-postgres:abc123" "predigol-api | running | Up 2 hours (healthy) | predigol-backend:c40e101b9a15" > "$FAKE/ps.txt"
printf '%s\n' "  predigol-api predigol-backend:c40e101b9a15" > "$FAKE/ps-images.txt"
for s in postgres api worker messenger web caddy; do echo "/predigol-$s restarts=0 started=2026-10-23T10:00:00Z oom_killed=false exit_code=0" > "$FAKE/inspect.predigol-$s"; done
printf 'PREDIGOL_VERSION=c40e101b9a15\nPREDIGOL_WEB_VERSION=6a0790f190bd\n' > "$STATE/versions.env"
printf '2026-10-26T20:41:00Z\tc40e101b9a15\t6a0790f190bd\tb1b1b1b1b1b1\t6a0790f190bd\n2026-10-25T20:30:00Z\tb1b1b1b1b1b1\t6a0790f190bd\ta2a2a2a2a2a2\t5f5f5f5f5f5f\n' > "$STATE/deploys.log"
echo '{"checked_at":"2026-10-26T23:50:00Z","status":"ok","problems":[],"warnings":["disk 71%"]}' > "$STATE/health.json"
echo '{"web.health":{"sev":"SEV2","text":"el sitio tarda (aviso a ana.perez@example.org)","since":"2026-10-26T22:00:00Z","incident":"INC-2026-007","last_sent":1761519600,"owner":"main"}}' > "$STATE/alerts.json"
{
  echo '{"at":"2026-10-26T22:00:00Z","event":"open","incident":"INC-2026-007","key":"web.health","service":"web","severity":"SEV2","text":"el sitio tarda"}'
  echo 'junk that is not json'
  echo '{"at":"2026-10-26T22:30:00Z","event":"close","incident":"INC-2026-006","key":"disk.usage","service":"disk","severity":"SEV3","text":"recuperado","minutes":30}'
} > "$STATE/incidents.jsonl"
mkdir -p "$T/releases/20261026T2030Z-auto-aaa1111" "$T/releases/20261026T2200Z-auto-bbb2222"
echo "deployed; smoke=0 roles=0 verify=0 verify_not_ok=0 post_reads=0" > "$T/releases/20261026T2030Z-auto-aaa1111/chain.status"
echo "2026-10-26T22:00:05Z step_backup.sh of ana.perez@example.org" > "$T/releases/20261026T2200Z-auto-bbb2222/chain.log"
touch -d '2026-10-26 21:00' "$T/releases/20261026T2030Z-auto-aaa1111"; touch -d '2026-10-26 22:00' "$T/releases/20261026T2200Z-auto-bbb2222"
ssh-keygen -q -t ed25519 -N '' -C owner-laptop -f "$T/k1"; ssh-keygen -q -t ed25519 -N '' -C sessions -f "$T/k2"
# one whose fingerprint begins with a slash (one in 64 does): it is not a path, and it is shown whole (SEG-031)
until ssh-keygen -q -t ed25519 -N '' -C slash-laptop -f "$T/k3" && [[ "$(ssh-keygen -lf "$T/k3.pub")" == *" SHA256:/"* ]]; do rm -f "$T/k3" "$T/k3.pub"; done
{ echo "# a comment"; cat "$T/k1.pub" "$T/k3.pub"; } > "$T/root.keys"; echo "restrict,command=\"/usr/local/bin/predigol-diag-shell\" $(cat "$T/k2.pub")" > "$T/diag.keys"
export RELEASES=$T/releases DIAG_KEYS="$T/root.keys $T/diag.keys $T/none.keys"
echo '{"tested_at":"2026-10-26T04:00:00Z","passed":true}' > "$STATE/restore-test.json"
touch "$DATA/backups/db/predigol-20261026T040000Z-daily.dump"
# invented values, given apart from their names so that no scanner takes one for a key that leaked
printf 'POSTGRES_PASSWORD=%s\nPREDIGOL_ALERT_BOT_TOKEN=%s\nPITR_S3_BUCKET=\n# a comment\nHC_PING_BACKUP=%s\n' CANARY_pg_pass_9f8e7d6c 123456789":"AAFh3kJ9sdfsd8f7sdf8sd7f8sd7f8sdf7s https://hc-ping.com/CANARY-uuid > "$T/etc/predigol.env"
printf 'FBI_AUTH_SECRET_KEY=%s\nFBI_SENTRY_DSN=\n' CANARY_auth_key_a1b2c3 > "$T/etc/app.env"
# two whose shape says nothing: one provider's keys are a UUID, and a key in base64 may begin like a path (SEG-031)
UUID_SHAPED=1b9d6bcd-bbfd-4b2d-9b5d-ab8d"fbbd4bed"; SLASH_FIRST=/UXrny2A0ksDJUa5Et4jsm/"zpO05XAIRaFOYIdLAfhM"
printf 'EXA_API_KEY=%s\nFBI_X_TOKEN=%s\n' "$UUID_SHAPED" "$SLASH_FIRST" >> "$T/etc/app.env"
export PREDIGOL_DIAG_SECRET_FILES="$T/etc/predigol.env:$T/etc/app.env"
sed -i "s|/etc/predigol/predigol.env|$T/etc/predigol.env|; s|/etc/predigol/app.env|$T/etc/app.env|" "$BIN/diag-snapshot.sh"

printf '{"image": "sha256:abc", "env": ["FBI_NEWS_FEED=1", "FBI_AI_MODE=shadow", "FBI_X_TOKEN=%s", "FBI_ODD=%s", "FBI_OWNER_EMAIL=name", "PATH=/usr/bin"]}\n' word "$UUID_SHAPED" > "$FAKE/inspect.env"

NOW=$(date -u -d '2026-10-26 23:55:00' +%s)
run() { SNAP_NOW=$NOW "$BIN/diag-snapshot.sh" "$@" > "$T/out" 2> "$T/err"; RC=$?; }
snap() { cat "$OPS/snapshots/$1" 2> /dev/null; }

# --- the first run: everything, in the right place ----------------------------------------------------------------------------------------------
run; eq "$RC" 0 "first run: exit 0"
for f in status health versions deploys alerts incidents disk backups config access; do [[ -s "$OPS/snapshots/$f.txt" ]] && ok "first run writes $f.txt" || no "first run: no $f.txt"; done
eq "$(stat -c %a "$OPS")" 750 "the ops folder is 0750"
eq "$(stat -c %a "$OPS/snapshots")" 2750 "snapshots is 2750 (setgid, group may read, nobody may write)"
eq "$(stat -c %a "$OPS/snapshots/logs")" 2750 "snapshots/logs is 2750"
eq "$(stat -c %a "$OPS/private")" 700 "private is 0700"
eq "$(stat -c %a "$OPS/snapshots/status.txt")" 640 "a snapshot file is 0640"
eq "$(stat -c %U "$OPS/snapshots/status.txt")" "$(id -un)" "a snapshot file belongs to who runs it (root, on the server)"
S=$(snap status.txt)
has "$S" "predigol-api | running | Up 2 hours (healthy)" "status: the containers"
has "$S" "restarts=0" "status: restart counts"
has "$S" "no deploy is running" "status: no deploy"
has "$S" "predigol-health.timer" "status: the timers"
has "$S" "units that failed:" "status: failed units"
touch "$T/deploying"; run --only status; has "$(snap status.txt)" "a deploy, a rollback or an import is running now" "status: a deploy in progress is said"; rm -f "$T/deploying"
echo "foo.service loaded failed failed Foo" > "$FAKE/failed-units"; run --only status; has "$(snap status.txt)" "foo.service" "status: a failed unit is listed"; rm -f "$FAKE/failed-units"
H=$(snap health.txt); has "$H" '"status": "ok"' "health: the verdict, pretty"; has "$H" "disk 71%" "health: the warnings"
V=$(snap versions.txt)
has "$V" "PREDIGOL_VERSION=c40e101b9a15" "versions: what the last deploy started"
has "$V" "security S3 - the last commit" "versions: the backend checkout"
has "$V" "the last web commit" "versions: the web checkout"
has "$V" "migration 0113" "versions: the migration"
has "$V" "16.4" "versions: the database version"
has "$V" "docker 29.9.2" "versions: docker"
D=$(snap deploys.txt)
has "$D" "2026-10-26T20:41:00Z | c40e101b9a15 | 6a0790f190bd | b1b1b1b1b1b1" "deploys: tabs become bars"
has "$D" "20261026T2030Z-auto-aaa1111: deployed; smoke=0" "deploys: how each release ended"
has "$D" "20261026T2200Z-auto-bbb2222: no status yet" "deploys: the one that runs now says so"
has "$D" "step_backup.sh of <email>" "deploys: the last lines of the newest one, sanitized"
eq "$(grep -n 'auto-' <<< "$D" | head -1 | grep -c bbb2222)" 1 "deploys: the newest first"
has "$D" "one of the last 8, step by step: deploys NAME, or deploys COMMIT" "deploys: how to see one"

# each of the last releases in its own file, step by step
R=$T/releases/20261026T2200Z-auto-bbb2222; OLD=$T/releases/20261026T2030Z-auto-aaa1111
eq "$(stat -c %a "$OPS/snapshots/deploys")" 2750 "releases: their folder is 2750"; eq "$(stat -c %a "$OPS/snapshots/deploys/20261026T2200Z-auto-bbb2222.txt")" 640 "releases: 0640"
{ echo "NOT OK: the disk is short"; seq -f 'OK: check %g' 1 60; echo "OK: the last check of ana.perez@example.org"; } > "$R/precheck.log"
{ echo "NOT OK: nobody asked for it"; seq -f 'line %g of the build' 1 400; } > "$R/deploy.log"
printf 'started\n%s\n' "$(printf 'x%.0s' $(seq 1 900))" > "$R/restore.log"; : > "$R/smoke.log"; echo "echo CANARY_a_script" > "$R/step_deploy.sh"
run; X=$(snap deploys/20261026T2200Z-auto-bbb2222.txt)
has "$X" "# release 20261026T2200Z-auto-bbb2222, written 2026-10-26T23:55:00Z"$'\n'"status: none yet" "release: which one, and that it has not ended"
has "$X" "== chain.log: 1 lines, the last one at " "release: how long each one is, and when it was last written"; has "$X" "step_backup.sh of <email>" "release: what the chain wrote, sanitized"
has "$X" $'the end of it\n  NOT OK: the disk is short\n  OK: check 22\n' "release: of a step, first what is NOT OK, and then its last forty lines"
has "$X" "OK: the last check of <email>" "release: ... to the end, sanitized"; lacks "$X" "OK: check 21"$'\n' "release: ... and not the rest"
has "$X" $'NOT OK: nobody asked for it\n  line 281 of the build\n' "release: of the deploy itself, its last 120"
eq "$(awk '{ if (length > n) n = length } END { print n }' <<< "$X")" 302 "release: a line is cut at 300 characters"
lacks "$X" "smoke.log" "release: a step that wrote nothing is not there"; lacks "$X" "CANARY_a_script" "release: nor the scripts, only what they wrote"
has "$(snap deploys/20261026T2030Z-auto-aaa1111.txt)" "status: deployed; smoke=0 roles=0 verify=0" "release: how one that has ended did"
# again while it moves, and not when it does not
echo "deployed; smoke=0 CHANGED" > "$OLD/chain.status"; touch -d '3 hours ago' "$OLD"/*; echo "a new step" >> "$R/chain.log"; run
lacks "$(snap deploys/20261026T2030Z-auto-aaa1111.txt)" "CHANGED" "release: one that has not moved in two hours is not written again"; has "$(snap deploys/20261026T2200Z-auto-bbb2222.txt)" "a new step" "release: one that moves is"
touch "$OLD/chain.status"; run; has "$(snap deploys/20261026T2030Z-auto-aaa1111.txt)" "CHANGED" "release: and the other too when it moves"
# only the last eight, and only folders with a name that can be asked for
mkdir "$T/releases/with a space"; echo "a file" > "$T/releases/notes.txt"
for i in 1 2 3 4 5 6 7; do mkdir "$T/releases/20261027T0${i}00Z-auto-ccc000$i"; echo ok > "$T/releases/20261027T0${i}00Z-auto-ccc000$i/chain.log"; touch -d "2026-10-27 0$i:00" "$T/releases/20261027T0${i}00Z-auto-ccc000$i"; done
touch -d '2026-10-25 21:00' "$T/releases/with a space" "$T/releases/notes.txt"; touch -d '2026-10-26 21:00' "$OLD"; touch -d '2026-10-26 22:00' "$R"; run
eq "$(ls "$OPS/snapshots/deploys" | wc -l) $(ls "$OPS/snapshots/deploys" | head -n 1)" "8 20261026T2200Z-auto-bbb2222.txt" "release: only the last eight are kept"
rm -rf "$T"/releases/20261027T0[2-7]*; run; eq "$(ls "$OPS/snapshots/deploys" | tr '\n' ' ')" "20261026T2030Z-auto-aaa1111.txt 20261026T2200Z-auto-bbb2222.txt 20261027T0100Z-auto-ccc0001.txt " "release: a file or a folder with a strange name is not one, and what is gone goes"
rm -rf "$T/releases/with a space" "$T/releases/notes.txt" "$T"/releases/20261027T01*; run

A=$(snap alerts.txt)
has "$A" "open alerts: 1" "alerts: the count"
has "$A" "web.health | SEV2 | 2026-10-26T22:00:00Z | INC-2026-007" "alerts: the line"
lacks "$A" "ana.perez" "alerts: an e-mail in an alert text is masked"
has "$A" "<email>" "alerts: ... and says so"
I=$(snap incidents.txt)
has "$I" "2 events in all" "incidents: junk lines are skipped, the rest counted"
has "$I" "2026-10-26T22:30:00Z | close | INC-2026-006 | disk.usage | SEV3 | recuperado | (30 min)" "incidents: a closing event with its minutes"
B=$(snap backups.txt)
has "$B" "predigol-20261026T040000Z-daily.dump" "backups: the local dump is listed (the file name is not mistaken for a key)"
has "$B" '"passed":true' "backups: the restore test"
has "$B" "state/lock-check.json (not there)" "backups: a missing status says so"
C=$(snap config.txt)
has "$C" "POSTGRES_PASSWORD=SET" "config: a setting with a value is SET"
has "$C" "PITR_S3_BUCKET=EMPTY" "config: a setting without one is EMPTY"
has "$C" "FBI_SENTRY_DSN=EMPTY" "config: app.env too"
has "$C" "Nothing differs from it now" "config: the baseline's own answer"
lacks "$C" "# a comment" "config: comments are not settings"
has "$C" $'as the worker runs with them (a change in app.env reaches it when it starts again)\n  FBI_AI_MODE=shadow\n  FBI_NEWS_FEED=1\n\n' "config: what is on and what is off, with its value; and of the others not even the name"
mv "$FAKE/inspect.env" "$FAKE/away"; run --only config; has "$(snap config.txt)" "(the worker did not answer)" "config: without the worker it says so"; has "$(snap config.txt)" "FBI_SENTRY_DSN=EMPTY" "config: ... and the names are there"; mv "$FAKE/away" "$FAKE/inspect.env"
all=$(cat "$OPS/snapshots"/*.txt "$OPS/snapshots/logs"/* 2> /dev/null)
lacks "$all" "CANARY" "NO snapshot holds a value of an env file"
lacks "$all" "AAFh3kJ9" "NO snapshot holds a token"
A=$(snap access.txt)
has "$A" "$(ssh-keygen -lf "$T/k1.pub" | awk '{print $2}') owner-laptop" "access: a key by its fingerprint and its name"
has "$A" "$(ssh-keygen -lf "$T/k3.pub" | awk '{print $2}') slash-laptop" "access: a fingerprint that begins like a path is whole too"
has "$A" "anything: a shell" "access: the key that opens a shell says so"
has "$A" 'command="/usr/local/bin/predigol-diag-shell"' "access: the one that runs a single program too"
lacks "$A" "$(awk '{print $2}' "$T/k1.pub" | cut -c1-30)" "access: never the key itself"
has "$A" "orders refused to predigol-diag in the last day: 2" "access: how many orders were refused"
has "$A" "permitrootlogin without-password" "access: what sshd allows"
has "$A" "none.keys" "access: a file that is not there is said"

# --- quick and full -------------------------------------------------------------------------------------------------------------------------------
before=$(stat -c %Y "$OPS/snapshots/disk.txt")
sleep 1; NOW=$((NOW + 60)); run
eq "$(stat -c %Y "$OPS/snapshots/disk.txt")" "$before" "a quick run (a minute later) leaves the five-minute sections alone"
[[ $(stat -c %Y "$OPS/snapshots/status.txt") -gt $before ]] && ok "... and refreshes the quick ones" || no "status.txt was not refreshed"
NOW=$((NOW + 300)); run; [[ $(stat -c %Y "$OPS/snapshots/disk.txt") -gt $before ]] && ok "five minutes later the full sections are made again" || no "no full run after 5 minutes"
run --full; eq "$RC" 0 "--full works"
run --only health; eq "$RC" 0 "--only works"
run --bogus; eq "$RC" 2 "an unknown option: exit 2"

# --- a section that cannot be made keeps the old text, says so, and nothing unsanitized is published -----------------------------------------
cp "$BIN/diag-sanitize" "$T/diag-sanitize.good"; printf '#!/bin/sh\ncat > /dev/null\nexit 3\n' > "$BIN/diag-sanitize"
echo '{"checked_at":"2026-10-26T23:59:00Z","status":"CANARY_NEW"}' > "$STATE/health.json"
run --only health; eq "$RC" 0 "a failing sanitizer does not fail the run"
H=$(snap health.txt)
has "$H" "COULD NOT BE REFRESHED" "failing sanitizer: the section says so"
has "$H" '"status": "ok"' "failing sanitizer: the previous text is kept"
lacks "$H" "CANARY_NEW" "failing sanitizer: the new, unsanitized text is NOT published"
run --only health; eq "$(grep -c 'COULD NOT BE REFRESHED' "$OPS/snapshots/health.txt")" 1 "failing twice: still ONE failure line"
cp "$T/diag-sanitize.good" "$BIN/diag-sanitize"; chmod +x "$BIN/diag-sanitize"
run --only health; has "$(snap health.txt)" "CANARY_NEW" "the sanitizer back: the section is fresh again"; lacks "$(snap health.txt)" "COULD NOT" "... and the failure line is gone"
echo '{"checked_at":"2026-10-26T23:50:00Z","status":"ok","problems":[],"warnings":["disk 71%"]}' > "$STATE/health.json"

# --- logs ------------------------------------------------------------------------------------------------------------------------------------------
cat > "$FAKE/logs.predigol-api" <<'L'
2026-10-26T23:50:01.100000000Z INFO login ok email=marta.lectora77@gmail.com ip=86.48.25.4
2026-10-26T23:50:02.200000000Z GET /api/v1/auth/verify?token=uno-dos-tres 200
2026-10-26T23:50:03.300000000Z connecting postgresql://fbi:S3cretPassw0rd@127.0.0.1:5432/fbi
L
echo "2026-10-26T23:50:02.900000000Z ERROR from stderr Authorization: Bearer $(printf '%s.%s.%s' eyJhbGciOiJIUzI1NiJ9 eyJzdWIiOiIxMjM0NTY3ODkwIn0 dozjgNryP4J3jVmNHl0w5N_XgL0n3I9PlFUP0THsR8U)" > "$FAKE/logs.predigol-api.err"
printf '%s\n' "2026-10-26T23:50:05.000000000Z worker started" > "$FAKE/logs.predigol-worker"
run
L1=$(cat "$OPS/snapshots/logs/api.log")
eq "$(wc -l < "$OPS/snapshots/logs/api.log" | tr -d ' ')" 4 "logs: the three lines and the one from stderr, in time order"
eq "$(awk '{print $1}' "$OPS/snapshots/logs/api.log" | sort -c 2>&1 | wc -l | tr -d ' ')" 0 "logs: the lines are sorted by time"
lacks "$L1" "marta.lectora77" "logs: the e-mail is masked"; lacks "$L1" "86.48.25.4" "logs: the public address is masked"
lacks "$L1" "uno-dos-tres" "logs: the query string is masked"; lacks "$L1" "S3cretPassw0rd" "logs: the password of the address is masked"
lacks "$L1" "eyJhbGci" "logs: a token that came on stderr is masked"
has "$L1" "2026-10-26T23:50:01.100000000Z INFO login ok" "logs: the time stamp stays at the start of the line"
eq "$(stat -c %a "$OPS/snapshots/logs/api.log")" 640 "logs: 0640"
eq "$(cat "$OPS/private/cursors/api")" "2026-10-26T23:50:03.300000000Z" "logs: the cursor is the last time stamp"
eq "$(wc -l < "$OPS/snapshots/logs/worker.log" | tr -d ' ')" 1 "logs: another service"
[[ ! -e "$OPS/snapshots/logs/caddy.log" ]] && ok "logs: a container with no log file (fake: missing) leaves no file" || no "caddy.log exists"
eq "$RC" 0 "logs: a container that is not there does not fail the run"
run; eq "$(wc -l < "$OPS/snapshots/logs/api.log" | tr -d ' ')" 4 "logs: nothing new, nothing added (the line AT the cursor is not repeated)"
echo "2026-10-26T23:51:00.000000000Z new line without secrets" >> "$FAKE/logs.predigol-api"
run; eq "$(wc -l < "$OPS/snapshots/logs/api.log" | tr -d ' ')" 5 "logs: one new line, one added"
eq "$(tail -n 1 "$OPS/snapshots/logs/api.log")" "2026-10-26T23:51:00.000000000Z new line without secrets" "logs: ... the right one"
# docker is asked for the end of the log, and only when that many lines come, for all of it
: > "$FAKE/logs.calls"; run; eq "$(grep -c . "$FAKE/logs.calls") $(grep -c ' all$' "$FAKE/logs.calls")" "6 0" "logs: with little that is new, each service is read once and from the end"
sed 's/^LOG_TAIL_LINES=.*/LOG_TAIL_LINES=20/' "$BIN/diag-snapshot.sh" > "$BIN/few.sh"; chmod +x "$BIN/few.sh"
for i in $(seq 10 59); do echo "2026-10-26T23:51:$i.000000000Z burst $i"; done >> "$FAKE/logs.predigol-api"; : > "$FAKE/logs.calls"
SNAP_NOW=$NOW "$BIN/few.sh" --only logs > /dev/null 2>&1; eq "$(grep -c burst "$OPS/snapshots/logs/api.log")" 50 "logs: more lines than were asked for: all of them come"
eq "$(grep predigol-api "$FAKE/logs.calls" | tr '\n' ' ')" "predigol-api 20 predigol-api all " "logs: ... because it was read again whole"; rm -f "$BIN/few.sh"
rm -f "$FAKE/inspect.predigol-caddy"; run --only status; has "$(snap status.txt)" "/predigol-caddy: no such container" "status: a container that is not there is said"; has "$(snap status.txt)" "/predigol-web restarts=0" "status: ... and the others are there"
echo "/predigol-caddy restarts=0" > "$FAKE/inspect.predigol-caddy"
printf '%s\n' "not a time stamp at the start" >> "$FAKE/logs.predigol-api"; run
eq "$(grep -c 'not a time stamp' "$OPS/snapshots/logs/api.log")" 0 "logs: a line without a time stamp is not taken"

# the server's own secrets, whatever their shape
printf '%s\n' "2026-10-26T23:50:06.000000000Z 401 Invalid API key: $UUID_SHAPED (request 550e8400-e29b-41d4-a716-446655440000)" \
  "2026-10-26T23:50:07.000000000Z the provider said: $SLASH_FIRST is not valid" > "$FAKE/logs.predigol-messenger"
run; L2=$(cat "$OPS/snapshots/logs/messenger.log")
lacks "$L2" "$UUID_SHAPED" "logs: a key of the server that looks like a UUID is masked"; lacks "$L2" "${SLASH_FIRST:0:16}" "logs: ... and one that looks like a path"
has "$L2" "401 Invalid API key: <masked> (request 550e8400-e29b-41d4-a716-446655440000)" "logs: ... and any other UUID stays"
"$BIN/diag-sanitize" --find "$OPS/snapshots" > "$T/out"; eq "$? $(cat "$T/out")" "0 none" "nothing in the snapshots holds a secret of the server"
echo "$UUID_SHAPED" > "$OPS/snapshots/leak.txt"; "$BIN/diag-sanitize" --find "$OPS/snapshots" > "$T/out"; eq "$?" 1 "a secret that got through is found"
has "$(cat "$T/out")" "leak.txt holds one" "... and the file that holds it is named"; lacks "$(cat "$T/out")" "$UUID_SHAPED" "... without saying the secret"; rm -f "$OPS/snapshots/leak.txt"

# trimming: old lines go after 48 h; a big file is cut to three quarters of the limit
cp "$OPS/snapshots/logs/api.log" "$T/api.before"
{ echo "2026-10-20T10:00:00.000000000Z ancient line"; cat "$T/api.before"; } > "$OPS/snapshots/logs/api.log"
echo "2026-10-26T23:52:00.000000000Z another new one" >> "$FAKE/logs.predigol-api"
run
eq "$(grep -c 'ancient line' "$OPS/snapshots/logs/api.log")" 0 "trim: a line older than 48 h is dropped"
has "$(cat "$OPS/snapshots/logs/api.log")" "another new one" "trim: the new line is there"
for i in $(seq 1 60); do printf '2026-10-26T23:53:%02d.000000000Z filler line number %s of the big file ........................\n' "$((i % 60))" "$i"; done > "$T/filler"
cat "$T/filler" >> "$FAKE/logs.predigol-api"
TEST_LOG_MAX_BYTES=2000 run
[[ $(stat -c %s "$OPS/snapshots/logs/api.log") -le 2000 ]] && ok "trim: a file over the limit is cut under it ($(stat -c %s "$OPS/snapshots/logs/api.log") bytes)" || no "trim: still $(stat -c %s "$OPS/snapshots/logs/api.log") bytes"
[[ $(head -c 4 "$OPS/snapshots/logs/api.log") == 2026 ]] && ok "trim: ... and it starts at a whole line" || no "trim: starts in the middle of a line"

# what the units of the kit wrote: neither the routine of the health check, nor what systemd says when all goes well, nor the account's own units
entry() { jq -nc --arg at "$1" --arg priority "$2" --arg own "$3" --arg about "$4" --arg text "$5" '{__REALTIME_TIMESTAMP: $at, PRIORITY: $priority, _SYSTEMD_UNIT: $own, MESSAGE: $text} + (if $about == "" then {} else {UNIT: $about} end)'; }
u=$(date -u -d '2026-10-26 23:40:00' +%s)
{
  entry "${u}100000" 6 init.scope predigol-backup.service "Starting predigol-backup.service"
  entry "${u}200000" 6 predigol-backup.service "" "2026-10-26T23:40:00Z backup: 61 GB to ana.perez@example.org"
  entry "${u}300000" 6 predigol-health.service "" "health: ok, the same as every minute"
  entry "${u}400000" 4 init.scope predigol-pitr.service "predigol-pitr.service: Failed with result 'exit-code'."
  entry "${u}500000" 3 init.scope predigol-diag-snapshot.service "predigol-diag-snapshot.service: nobody asked"
  entry "${u}600000" 6 predigol-maint.service "" $'two\nlines, and password=hunter2secret'
  echo '{"__REALTIME_TIMESTAMP":"'"${u}700000"'","PRIORITY":"6","_SYSTEMD_UNIT":"predigol-maint.service","MESSAGE":null}'
  echo 'torn {"MESS'
} > "$FAKE/journal.json"
rm -f "$OPS/private/cursors/kit" "$OPS/snapshots/logs/kit.log"
run --only logs
K=$(cat "$OPS/snapshots/logs/kit.log" 2> /dev/null)
eq "$K" "2026-10-26T23:40:00Z predigol-backup: 2026-10-26T23:40:00Z backup: 61 GB to <email>
2026-10-26T23:40:00Z predigol-pitr: predigol-pitr.service: Failed with result 'exit-code'.
2026-10-26T23:40:00Z predigol-maint: two lines, and password=<masked>
2026-10-26T23:40:00Z predigol-maint: (not text, or too long)" "kit: what its units wrote and what systemd says when one fails; sanitized, a line each"
eq "$(cat "$OPS/private/cursors/kit")" "${u}700000" "kit: the cursor is the journal's own time of the last line"
run --only logs; eq "$(wc -l < "$OPS/snapshots/logs/kit.log")" 4 "kit: a second run adds nothing"
entry "$((u + 5))000001" 6 predigol-backup.service "" "backup: done" >> "$FAKE/journal.json"; run --only logs; eq "$(tail -n 1 "$OPS/snapshots/logs/kit.log")" "2026-10-26T23:40:05Z predigol-backup: backup: done" "kit: a new line is added"
run --full; : > "$FAKE/journal.calls"; run; run; eq "$(wc -l < "$FAKE/journal.calls")" 0 "kit: a quick run does not read the journal (it takes a second or two)"
run --full; eq "$(wc -l < "$FAKE/journal.calls")" 1 "kit: a full one does"

# a sanitizer that fails on the logs: the cursor does not move, nothing is added
cp "$BIN/diag-sanitize" "$T/diag-sanitize.good"; printf '#!/bin/sh\ncat > /dev/null\nexit 3\n' > "$BIN/diag-sanitize"
n=$(wc -l < "$OPS/snapshots/logs/worker.log"); cur=$(cat "$OPS/private/cursors/worker")
echo "2026-10-26T23:56:00.000000000Z worker: password=hunter2" >> "$FAKE/logs.predigol-worker"
run --only logs
eq "$(wc -l < "$OPS/snapshots/logs/worker.log")" "$n" "failing sanitizer: nothing is appended to a log"
eq "$(cat "$OPS/private/cursors/worker")" "$cur" "failing sanitizer: the cursor does not move (the line is taken next time)"
lacks "$(cat "$OPS/snapshots/logs/worker.log")" "hunter2" "failing sanitizer: no unsanitized line"
cp "$T/diag-sanitize.good" "$BIN/diag-sanitize"; chmod +x "$BIN/diag-sanitize"
run --only logs
has "$(cat "$OPS/snapshots/logs/worker.log")" "password=<masked>" "the sanitizer back: the line arrives, sanitized"

# --- Caddy's access log -----------------------------------------------------------------------------------------------------------------------------
jline() { printf '{"level":"info","ts":%s,"logger":"http.log.access.log0","msg":"handled request","request":{"remote_ip":"%s","client_ip":"%s","method":"%s","host":"predigolai.com","uri":"%s","headers":{"Cookie":["session=CANARY_cookie_77"],"Authorization":["Bearer CANARY_bearer_88"]}},"duration":0.0123,"size":512,"status":%s}\n' "$1" "$2" "$2" "$3" "$4" "$5"; }
t0=$(date -u -d '2026-10-26 23:50:00' +%s)
{ jline "$t0.5" 86.48.25.4 GET "/api/v1/matches?token=CANARY_q_99&page=2" 200; jline "$((t0 + 1)).25" 203.0.114.7 POST /api/v1/auth/login 401; echo 'torn line {"ts":'; } > "$DATA/caddy/data/access.log"
rm -f "$OPS/private/cursors/access"
run --only logs
AC=$(cat "$OPS/snapshots/logs/access.log" 2> /dev/null)
eq "$(wc -l < "$OPS/snapshots/logs/access.log" | tr -d ' ')" 2 "access: one short line per request (a torn line is skipped)"
has "$AC" "2026-10-26T23:50:00Z 200 GET predigolai.com /api/v1/matches 12ms 512B ip=ip-" "access: time status method host path duration size, the address as a word"
has "$AC" "401 POST predigolai.com /api/v1/auth/login" "access: the second request"
lacks "$AC" "CANARY" "access: no cookie, no bearer, no query string"
lacks "$AC" "86.48.25.4" "access: no public address"
cur=$(cat "$OPS/private/cursors/access"); eq "$cur" "$((t0 + 1)).25" "access: the cursor is Caddy's own time of the last line"
run --only logs; eq "$(wc -l < "$OPS/snapshots/logs/access.log" | tr -d ' ')" 2 "access: a second run adds nothing"
jline "$((t0 + 5)).5" 86.48.25.4 GET /health 200 >> "$DATA/caddy/data/access.log"
run --only logs; eq "$(wc -l < "$OPS/snapshots/logs/access.log" | tr -d ' ')" 3 "access: a new request is added"
rm -f "$DATA/caddy/data/access.log"; run --only logs; eq "$RC" 0 "access: no log file, no problem"

# --- a run at a time, leftovers, groups ----------------------------------------------------------------------------------------------------------------
touch "$OPS/snapshots/.status.AbCd12" "$OPS/private/.raw.XyZ789"
FAKE_DOCKER_SLEEP=3 SNAP_NOW=$NOW "$BIN/diag-snapshot.sh" --only status > /dev/null 2>&1 &
sleep 1
start=$(date +%s); run --only status; waited=$(( $(date +%s) - start ))
has "$(cat "$T/out")" "the previous run is still going" "lock: a second run says it is not needed"
[[ $waited -lt 3 ]] && ok "lock: ... and does not wait ($waited s)" || no "lock: waited $waited s"
wait
[[ ! -e "$OPS/snapshots/.status.AbCd12" && ! -e "$OPS/private/.raw.XyZ789" ]] && ok "leftovers of a killed run are removed" || no "leftovers remain"
[[ -z "$(find "$OPS/snapshots" -name '.*' -type f)" ]] && ok "no temporary file is left in snapshots" || no "temporary files: $(find "$OPS/snapshots" -name '.*' -type f)"

# the permission model with real accounts, when this machine lets us make them
if command -v useradd > /dev/null && command -v setpriv > /dev/null && [[ $EUID -eq 0 ]]; then
  g=pdgops$$; useradd -M -s /usr/sbin/nologin -U "u$g" 2> /dev/null && groupadd "$g" 2> /dev/null
  if id "u$g" > /dev/null 2>&1 && getent group "$g" > /dev/null; then
    useradd -M -s /usr/sbin/nologin -U "o$g" 2> /dev/null
    usermod -aG "$g" "u$g"
    PREDIGOL_DIAG_GROUP=$g run --full
    uid=$(id -u "u$g"); gid=$(getent group "$g" | cut -d: -f3); oid=$(id -u "o$g"); ogid=$(id -g "o$g")
    # the test folder must be traversable by them
    chmod 755 "$T" "$T/ops" 2> /dev/null; chmod 750 "$OPS"; chgrp "$g" "$OPS"
    eq "$(stat -c %G "$OPS/snapshots/status.txt")" "$g" "groups: a snapshot belongs to the group"
    eq "$(stat -c %G "$OPS/snapshots/logs")" "$g" "groups: so does logs/"
    setpriv --reuid="$uid" --regid="$gid" --groups="$gid" cat "$OPS/snapshots/status.txt" > /dev/null 2>&1 && ok "groups: a member of the group reads a snapshot" || no "groups: a member cannot read"
    setpriv --reuid="$uid" --regid="$gid" --groups="$gid" sh -c "echo x >> '$OPS/snapshots/status.txt'" 2> /dev/null && no "groups: a member WROTE a snapshot" || ok "groups: a member cannot write a snapshot"
    setpriv --reuid="$uid" --regid="$gid" --groups="$gid" sh -c "touch '$OPS/snapshots/mine'" 2> /dev/null && no "groups: a member made a file in snapshots" || ok "groups: a member cannot make a file in snapshots"
    setpriv --reuid="$uid" --regid="$gid" --groups="$gid" ls "$OPS/private" > /dev/null 2>&1 && no "groups: a member lists private/" || ok "groups: a member cannot enter private/"
    setpriv --reuid="$oid" --regid="$ogid" --clear-groups cat "$OPS/snapshots/status.txt" > /dev/null 2>&1 && no "groups: a stranger reads a snapshot" || ok "groups: someone else cannot read a snapshot"
    userdel "u$g" 2> /dev/null; userdel "o$g" 2> /dev/null; groupdel "$g" 2> /dev/null
  else
    ok "groups: (skipped: this machine does not let a test make accounts)"
  fi
else
  ok "groups: (skipped: needs root, useradd and setpriv)"
fi

echo; echo "RESULT: $PASS ok, $FAIL failed"; exit $(( FAIL > 0 ))
