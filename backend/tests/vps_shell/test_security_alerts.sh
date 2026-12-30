#!/usr/bin/env bash
# Logic of security-alerts.sh with a fake lib.sh (fake psql_q, fake channel), a fake Caddy log, a fake journal of sshd and a fake Telegram. No Docker, no network.
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
SRC=$(cd "$HERE/../../deploy/vps/bin" && pwd)   # the scripts under test: backend/deploy/vps/bin
PASS=0; FAIL=0
ok() { PASS=$((PASS + 1)); echo "ok   $*"; }
no() { FAIL=$((FAIL + 1)); echo "FAIL $*"; }
eq() { if [[ "$1" == "$2" ]]; then ok "$3"; else no "$3: got '$1', expected '$2'"; fi; }

T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
BIN="$T/bin"; mkdir -p "$BIN" "$T/state" "$T/data/caddy/data"
cp "$SRC/security-alerts.sh" "$SRC/alerts_lib.sh" "$SRC/security_alerts_sql.sh" "$SRC/security_alerts_ssh.sh" "$SRC/security_alerts_bots.sh" "$BIN/"
cat > "$BIN/lib.sh" <<'FAKELIB'
STATE=$FAKE_STATE; PREDIGOL_DATA=$FAKE_DATA
log() { echo "LOG $*" >> "$FAKE_LOG"; }
notify_ok() { printf '%s\n' "${*//$'\n'/ · }" >> "$FAKE_SENT"; }   # a message is two lines: here it is one, with a dot between them
psql_q() {
  printf '%s\n----\n' "$1" >> "$FAKE_SQLLOG"
  [[ "${FAKE_DB_DOWN:-0}" == 1 ]] && return 1
  case "$1" in
    *"min(id)"*) echo "${FAKE_OWNER_Q:-1}" ;;
    *"telegram_bot"*) echo "${FAKE_BOT_Q:-1}" ;;
    *"telegram_group"*) echo "${FAKE_GROUP_Q:-}" ;;
    *"user.role_changed"*) echo "${FAKE_PRIV:-0|0||}" ;;
    *"NOT EXISTS"*) echo "${FAKE_NEWDEV:-0|}" ;;
    *"login.locked"*) echo "${FAKE_LOCKED:-0|}" ;;
    *"login.failed"*) echo "${FAKE_FAILED:-0}" ;;
  esac
}
FAKELIB
sed -n '/^hour_co() {/,/^}/p; /^when_co() {/,/^}/p; /^day_co() /p' "$SRC/lib.sh" >> "$BIN/lib.sh"   # the hours of Colombia, the real ones
export FAKE_STATE="$T/state" FAKE_DATA="$T/data" FAKE_SENT="$T/sent" FAKE_LOG="$T/log" FAKE_SQLLOG="$T/sql"
# the journal of sshd: the lines of $FAKE_JOURNAL from the moment -S asks for, as `journalctl -u ssh -S @epoch -o short-unix` prints them
mkdir -p "$T/fakes"
cat > "$T/fakes/journalctl" <<'FAKE'
#!/usr/bin/env bash
echo "$*" >> "$FAKE_JOURNAL.calls"
[[ "${FAKE_JOURNAL_DOWN:-0}" != 1 ]] || exit 1
awk -v from="$(sed -E 's/.*-S @([0-9]+).*/\1/' <<< "$*")" '$1 >= from {n++; print} END {if (!n) print "-- No entries --"}' "$FAKE_JOURNAL"
FAKE
chmod +x "$T/fakes/journalctl"
# GitHub's own public host key (docs.github.com, "GitHub's SSH key fingerprints"): its fingerprint is published, so the test does not compute it the way the script does
ORDERED="ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIOMqqnkVzrm0SdG6UOoqKLsabgH5C9okWi0dh2l9GKJl" ORDERED_PRINT="SHA256:+DiY3wvvV6TuJJhbpZisF/zLDA0zPMSvHdkr4UvCOqU"
export FAKE_JOURNAL="$T/journal" SSH_KEYS="$T/authorized_keys" PATH="$T/fakes:$PATH"
keyfile() { printf '%s\n' "# the owner" "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA owner" \
  "command=\"/usr/local/sbin/predigol-gh-deploy\",restrict $ORDERED deploys" "$@" > "$SSH_KEYS"; }
: > "$FAKE_JOURNAL"; keyfile
ACCESS="$T/data/caddy/data/access.log"
run() { bash "$BIN/security-alerts.sh" "$@"; }
reset() { rm -f "$T/sent" "$T/log" "$T/sql" "$T/state"/*; : > "$ACCESS"; : > "$FAKE_JOURNAL"; keyfile; unset FAKE_JOURNAL_DOWN ALERTS_NOW; unset FAKE_FAILED FAKE_LOCKED FAKE_NEWDEV FAKE_PRIV FAKE_OWNER_Q FAKE_DB_DOWN PREDIGOL_OWNER_USER_ID; }
sent() { [[ -f "$T/sent" ]] && wc -l < "$T/sent" | tr -d ' ' || echo 0; }
keys() { jq -r 'keys | join(",")' "$T/state/alerts.json" 2> /dev/null || echo none; }
logline() { # logline <seconds ago> <status> <uri>
  jq -cn --argjson ts "$(( $(date +%s) - $1 ))" --argjson st "$2" --arg uri "$3" '{ts: $ts, status: $st, request: {uri: $uri, method: "GET"}}' >> "$ACCESS"
}

# 1. quiet
reset; run; eq "$?" 0 "1 a quiet run exits 0"; eq "$(sent)" 0 "1 sends nothing"; eq "$(keys)" "" "1 opens nothing"

# 2. failed sign-ins: > 20
reset; FAKE_FAILED=20 run; eq "$(keys)" "" "2 20 failures is not above the threshold"
reset; FAKE_FAILED=21 run; eq "$(keys)" "auth.bruteforce" "2 21 failures opens auth.bruteforce"
case "$(tail -n 1 "$T/sent")" in "Importante: 21 intentos fallidos de entrar a cuentas en 5 minutos. Díselo a Seguridad. · auth.bruteforce · INC-"*) ok "2 message text" ;; *) no "2 message: $(tail -n 1 "$T/sent")" ;; esac
FAKE_FAILED=3 run; eq "$(keys)" "" "2 and closes when the count falls"
case "$(tail -n 1 "$T/sent")" in "Resuelto: «21 intentos fallidos de entrar a cuentas en 5 minutos». Duró "*" · auth.bruteforce · INC-"*) ok "2 recovery message" ;; *) no "2 recovery message: $(tail -n 1 "$T/sent")" ;; esac

# 3. accounts on hold
reset; FAKE_LOCKED='0|' run; eq "$(keys)" "" "3 none on hold: nothing"
reset; FAKE_LOCKED='2|6,7' run; eq "$(keys)" "auth.locked" "3 two on hold: SEV3"
case "$(tail -n 1 "$T/sent")" in "Menor: 2 cuentas quedaron en espera por fallar la contraseña en la última hora (id 6,7). Puede esperar. · auth.locked · INC-"*) ok "3 message text" ;; *) no "3 message: $(tail -n 1 "$T/sent")" ;; esac

# 4. new device
reset; FAKE_NEWDEV='1|5' run; eq "$(keys)" "auth.newdevice" "4 new browser of an administrator"
case "$(tail -n 1 "$T/sent")" in "Importante: entraron a una cuenta de administrador desde un navegador nuevo (id 5). Si no fuiste tú, díselo a Seguridad ahora. · auth.newdevice · INC-"*) ok "4 message carries the id only" ;; *) no "4 message: $(tail -n 1 "$T/sent")" ;; esac

# 5. privileged changes
reset; FAKE_PRIV='0|0||' run; eq "$(keys)" "" "5 none: nothing"
reset; FAKE_PRIV='2|0|7|' run; eq "$(jq -r '."auth.privileged".sev' "$T/state/alerts.json")" SEV2 "5 only the owner or the command line: SEV2"
reset; FAKE_PRIV='3|1|6,7|' run; eq "$(jq -r '."auth.privileged".sev' "$T/state/alerts.json")" SEV1 "5 another account did it: SEV1"
reset; FAKE_PRIV='1|0|7|7' run; eq "$(jq -r '."auth.privileged".sev' "$T/state/alerts.json")" SEV2 "5 «No fui yo» to a change of e-mail: SEV2"
case "$(tail -n 1 "$T/sent")" in "Importante: dijeron «No fui yo» al cambio de correo de una cuenta"*"(id 7). Díselo a Seguridad. · auth.privileged · INC-"*) ok "5 and it says so, before the owner's own request" ;; *) no "5 message: $(tail -n 1 "$T/sent")" ;; esac
reset; FAKE_PRIV='2|1|6|7' run; eq "$(jq -r '."auth.privileged".sev' "$T/state/alerts.json")" SEV1 "5 what another account did goes first"

# 6. the owner id in the query
reset; PREDIGOL_OWNER_USER_ID=1 FAKE_OWNER_Q=99 run
grep -q 'actor_user_id <> 1)' "$T/sql" && ok "6 PREDIGOL_OWNER_USER_ID is used" || no "6 owner id not in the SQL"
grep -q ':owner' "$T/sql" && no "6 the placeholder was not replaced" || ok "6 no placeholder left in the SQL"
grep -q 'min(id)' "$T/sql" && no "6 the owner was looked up although it is set" || ok "6 no lookup when it is set"
reset; FAKE_OWNER_Q=5 run
grep -q 'actor_user_id <> 5)' "$T/sql" && ok "6 default owner = the oldest SUPER_ADMIN" || no "6 default owner not used"
reset; FAKE_OWNER_Q='?' FAKE_PRIV='3|1|6,7|' run; eq "$?" 0 "6 an unreadable owner does not stop the script"; eq "$(keys)" "" "6 and the privileged check is skipped (no guess about who the owner is)"

# 7. database down: no alert, no crash
reset; FAKE_DB_DOWN=1 FAKE_FAILED=99 run; eq "$?" 0 "7 database down: exit 0"; eq "$(keys)" "" "7 database down: no alert from here"

# 8. Caddy log: 401/403 on /api/v1/admin in the last 10 minutes
reset; for _ in $(seq 20); do logline 30 403 /api/v1/admin/users; done; run; eq "$(keys)" "" "8 20 denied is not above the threshold"
reset; for _ in $(seq 11); do logline 30 403 /api/v1/admin/users; logline 60 401 "/api/v1/admin/system?x=1"; done; run; eq "$(keys)" "admin.denied" "8 22 denied (401+403) opens admin.denied"
reset; for _ in $(seq 30); do logline 700 403 /api/v1/admin/users; logline 30 200 /api/v1/admin/users; logline 30 403 /api/v1/matches; logline 30 401 /api/v1/auth/me; done; run; eq "$(keys)" "" "8 old lines, 200s and other routes are not counted"
reset; run; eq "$(keys)" "" "8 an empty log is fine"
rm -f "$ACCESS"; run; eq "$?" 0 "8 a missing log is fine"; : > "$ACCESS"

# 9. dry run
reset; FAKE_FAILED=50 run --dry-run > "$T/dry.out"; eq "$(sent)" 0 "9 dry run sends nothing"; eq "$(find "$T/state" -mindepth 1 -maxdepth 1 ! -name '*lock*' | wc -l | tr -d ' ')" 0 "9 dry run writes no state"
grep -q 'WOULD SEND: Importante: 50 intentos fallidos .* · auth.bruteforce · ' "$T/dry.out" && ok "9 dry run prints what it would send" || no "9 dry run output: $(cat "$T/dry.out")"

# 10. no personal data in any message
reset; FAKE_FAILED=50 FAKE_LOCKED='3|6,7,8' FAKE_NEWDEV='1|5' FAKE_PRIV='3|1|6,7|' run
if grep -qE '@|[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+|Mozilla' "$T/sent"; then no "10 an email, address or user agent reached a message"; else ok "10 messages hold no email, address or user agent"; fi
eq "$(sent)" 4 "10 four alerts, four messages"

# 11. a second run while one is running: exits quietly
reset; ( exec 9> "$T/state/security-alerts.lock"; flock -n 9; sleep 2 ) & sleep 0.5
FAKE_FAILED=50 run; eq "$?" 0 "11 a concurrent run exits 0"; eq "$(sent)" 0 "11 and does nothing"; wait

# 12. a source that does not answer holds what is open: no false «Resuelto», no new incident when it is back
reset; export FAKE_FAILED=50 FAKE_LOCKED='2|6,7' FAKE_NEWDEV='1|5' FAKE_PRIV='3|1|6,7|'
for _ in $(seq 21); do logline 30 403 /api/v1/admin/users; done; run
eq "$(keys)" "admin.denied,auth.bruteforce,auth.locked,auth.newdevice,auth.privileged" "12 five alerts open"
n0=$(sent); inc0=$(jq -r '."auth.bruteforce".incident // empty' "$T/state/alerts.json")
FAKE_DB_DOWN=1 run
eq "$(keys)" "admin.denied,auth.bruteforce,auth.locked,auth.newdevice,auth.privileged" "12 database down: the five stay open"
eq "$(sent)" "$n0" "12 database down: no «Resuelto» and no new message"
grep -q 'Resuelto' "$T/sent" && no "12 a recovery message was sent while the database was down" || ok "12 no recovery message anywhere"
run
eq "$(sent)" "$n0" "12 database back, same condition: still no new message (same incident)"
eq "$(jq -r '."auth.bruteforce".incident // empty' "$T/state/alerts.json")" "$inc0" "12 and the incident number did not change"
# the owner cannot be read: the privileged alert is held, the others are judged normally
unset FAKE_FAILED FAKE_LOCKED FAKE_NEWDEV   # these three conditions end; the privileged one (FAKE_PRIV) goes on
FAKE_OWNER_Q='?' run
eq "$(keys)" "admin.denied,auth.privileged" "12 owner unreadable: auth.privileged held; the other database alerts close; admin.denied is judged from the log"
# the log cannot be read: admin.denied is held
rm -f "$ACCESS"; FAKE_OWNER_Q=1 run
eq "$(keys)" "admin.denied,auth.privileged" "12 log missing: admin.denied stays open"
: > "$ACCESS"; FAKE_PRIV='0|0||' run
eq "$(keys)" "" "12 everything readable and quiet: both close"
eq "$(grep 'Resuelto' "$T/sent" | grep -oE '(admin|auth)\.[a-z]+' | sort | paste -sd,)" "admin.denied,auth.bruteforce" "12 the attempts are over and it is said, only when they really are; what happened once has no message at its end"
eq "$(jq -r 'select(.event == "close") | .key' "$T/state/incidents.jsonl" | sort | paste -sd,)" "admin.denied,auth.bruteforce,auth.locked,auth.newdevice,auth.privileged" "12 and the register closes the five"
unset FAKE_FAILED FAKE_LOCKED FAKE_NEWDEV FAKE_PRIV

# 13. the server's own door (ssh.login). NOW is a fixed moment, 2026-12-25 03:14:07 UTC, that is 22:14 of the 24th in Colombia; every step says how far from it it happens.
NOW=1798168447
door() { # door <seconds from NOW> <address> [method] [user] [fingerprint]: a sign-in that sshd accepted
  printf '%s.450612 host sshd[%s]: Accepted %s for %s from %s port 50581 ssh2%s\n' "$((NOW + $1))" "$RANDOM" "${3:-publickey}" "${4:-root}" "$2" \
    "$([[ "${3:-publickey}" != publickey ]] || echo ": ED25519 ${5:-SHA256:the-key-everybody-shares}")" >> "$FAKE_JOURNAL"
}
at() { ALERTS_NOW=$((NOW + $1)) run "${@:2}"; }   # at <seconds from NOW>: a run at that moment
last() { tail -n 1 "$T/sent" 2> /dev/null; }
seeded() { reset; door -90000 198.51.100.7; door -80000 203.0.113.9; at 0; }   # two networks known since yesterday, and nothing told
seeded
eq "$(sent)" 0 "13 the first run tells nothing: what the journal has is known"
eq "$(cut -d' ' -f1,3 "$T/state/ssh-logins" | paste -sd'|')" "198.51 0|203.0 0|$(cut -d' ' -f1 "$T/state/ssh-logins" | grep llaves) 0" "13 it writes down the two networks and the list of keys, as known"
grep -q 'ssh.login: first look at the journal, 3 things written down as known' "$T/log" && ok "13 and says so in its log" || no "13 log: $(cat "$T/log")"
eq "$(cat "$T/state/ssh-logins.at")" "$NOW" "13 and up to when it read"
door 100 198.51.200.200; at 300
eq "$(sent):$(keys)" "0:" "13 another address of a known network: nothing"
grep -q -- "-S @$((NOW - 60)) " "$FAKE_JOURNAL.calls" && ok "13 it reads from the last run, with a minute of overlap" || no "13 journal calls: $(tail -n 1 "$FAKE_JOURNAL.calls")"

seeded; door 200 192.0.2.44; at 300
eq "$(keys)" "ssh.login" "13 a network never seen opens ssh.login"
case "$(last)" in "Grave: entraron al servidor desde una red nueva (192.0.x.x) a las 10:17 p. m. Si acabas de encender una VPN o cambiaste de internet, eres tú. Si no, Guía 5. · ssh.login · INC-"*) ok "13 the message: what, from which network, when in Colombia, which guide" ;; *) no "13 message: $(last)" ;; esac
grep -rqE '192\.0\.2|198\.51\.100' "$T/sent" "$T/state/ssh-logins" "$T/state/incidents.jsonl" && no "13 A WHOLE ADDRESS WAS KEPT OR SENT" || ok "13 the whole address is neither sent nor kept"
at 600; door 700 192.0.2.45; at 900
eq "$(sent)" 1 "13 the same network again: one message, not one per sign-in"
inc=$(jq -r '."ssh.login".incident' "$T/state/alerts.json")
door 1000 100.64.3.3; at 1200
eq "$(sent)" 2 "13 another new network while the alert is open is told at once"
case "$(last)" in "Grave: entraron al servidor desde una red nueva (100.64.x.x) a las 10:30 p. m. Si "*" · $inc") ok "13 in the same incident, and only what is new" ;; *) no "13 second message: $(last)" ;; esac
eq "$(jq -r '[.event, .incident] | join(" ")' "$T/state/incidents.jsonl" | paste -sd'|')" "open $inc|update $inc" "13 the register has the opening and the update"
at 3900; eq "$(keys):$(sent)" "ssh.login:2" "13 the first network is an hour old: the alert stays open for the second one, with no message"
at 4800; eq "$(keys)" "" "13 an hour after the last one it closes"
eq "$(sent)" 2 "13 and nobody is told: that somebody came in is not «solved»"
door 5000 100.64.9.9; at 5100; eq "$(keys):$(sent)" ":2" "13 from then on that network is known"

seeded; door 100 192.0.2.44; door 101 100.64.3.3; at 300
eq "$(sent)" 1 "13 two new networks in the same five minutes: one message"
case "$(last)" in *"(100.64.x.x) a las 10:15 p. m.; entraron al servidor desde una red nueva (192.0.x.x) a las 10:15 p. m. Si acabas"*) ok "13 with both" ;; *) no "13 both: $(last)" ;; esac
at 600; at 900; eq "$(sent)" 1 "13 and it is not repeated"

seeded; door 10000 192.0.2.44; at 25000
eq "$(keys)" "ssh.login" "13 a sign-in that happened while the timer was stopped (four hours) is told when it comes back"

seeded; door 100 192.0.2.44 publickey root "$ORDERED_PRINT"; at 300
eq "$(keys):$(sent)" ":0" "13 a key with an order of its own (the deploys of GitHub) from a new network: nothing"
grep -q '192.0' "$T/state/ssh-logins" && no "13 and its network was written down as known" || ok "13 and its network does not become a known one"
door 400 192.0.2.44; at 600; eq "$(keys)" "ssh.login" "13 so the owner's key from there is told"

seeded; door 100 198.51.100.7 password; at 300
case "$(last)" in "Grave: entraron al servidor sin llave a las 10:15 p. m. Si no fuiste tú, Guía 5. · "*) ok "13 a sign-in without a key is told, from a known network too" ;; *) no "13 without a key: $(last)" ;; esac
at 600; eq "$(sent)" 1 "13 once"
door 700 198.51.100.7 keyboard-interactive/pam; at 900; eq "$(sent)" 2 "13 and the next one again"
at 4600; eq "$(keys)" "" "13 an hour later it closes"
door 9000 198.51.100.7 password; at 9100; eq "$(keys):$(sent)" "ssh.login:3" "13 and it is never taken as known: the next one opens it again"

seeded; door 290 198.51.100.7 password; at 300; at 600; at 3950
eq "$(keys):$(sent)" ":1" "13 one that two runs read (the minute of overlap) is one: its hour is not counted twice"

seeded; door 100 198.51.100.7 publickey pepe; at 300
case "$(last)" in "Grave: entraron al servidor con el usuario pepe a las 10:15 p. m. Si no fuiste tú, Guía 5. · "*) ok "13 a user that is not root is told, with its name" ;; *) no "13 user: $(last)" ;; esac

seeded; keyfile "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBB other"; at 300
case "$(last)" in "Grave: cambió la lista de llaves que pueden entrar al servidor a las 10:19 p. m. Si no fuiste tú, Guía 5. · "*) ok "13 a key added to the list is told before anybody uses it" ;; *) no "13 list of keys: $(last)" ;; esac
grep -q 'AAAA' "$T/sent" && no "13 A KEY WAS SENT" || ok "13 without the key"
at 600; eq "$(sent)" 1 "13 once"
seeded; keyfile "command=\"bash -i\" ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBB x"; at 300
eq "$(keys)" "ssh.login" "13 a key added with an order of its own, whose sign-ins would not be looked at, is told too"
seeded; cp "$SSH_KEYS" "${SSH_KEYS}2"; at 300; eq "$(keys)" "ssh.login" "13 and so is the second file that sshd reads"; rm -f "${SSH_KEYS}2"

# the diagnostic account (SEG-025): its key runs one program that changes nothing, so its sign-ins are not news; any other key on it is, and so is a change in its list
keyfile() { printf '%s\n' "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA owner" "$@" > "$SSH_KEYS"; }   # GitHub's keys out: only the account has the other
export SSH_DIAG_KEYS="$T/diag.keys"; echo "restrict,command=\"/usr/local/bin/predigol-diag-shell\" $ORDERED sessions" > "$SSH_DIAG_KEYS"
seeded; door 100 192.0.2.44 publickey predigol-diag "$ORDERED_PRINT"; at 300
eq "$(keys):$(sent)" ":0" "13 the diagnostic account with its own key, from anywhere: nothing"
door 400 192.0.2.44 publickey predigol-diag SHA256:another; at 600
case "$(last)" in *": entraron al servidor con el usuario predigol-diag a las "*) ok "13 the same account with another key is told" ;; *) no "13 diagnostic account, another key: $(last)" ;; esac
seeded; echo "restrict,command=\"/usr/local/bin/predigol-diag-shell\" ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBB x" >> "$SSH_DIAG_KEYS"; at 300
case "$(last)" in *": cambió la lista de llaves que pueden entrar al servidor a las "*) ok "13 a key added to that account is told before anybody uses it" ;; *) no "13 its list of keys: $(last)" ;; esac
rm -f "$SSH_DIAG_KEYS"; seeded; door 100 198.51.100.7; at 300; eq "$(keys):$(sent)" ":0" "13 a server without that account works as before"
unset SSH_DIAG_KEYS
keyfile() { printf '%s\n' "# the owner" "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA owner" \
  "command=\"/usr/local/sbin/predigol-gh-deploy\",restrict $ORDERED deploys" "$@" > "$SSH_KEYS"; }

seeded; door 100 2001:db8:77::1; at 300
case "$(last)" in *"red nueva (2001:db8::) a las 10:15 p. m. Si acabas"*) ok "13 IPv6: its first two groups" ;; *) no "13 IPv6: $(last)" ;; esac

# what a stranger can write in the journal is a user name that does not exist: it must not open the alert, nor make a network known
seeded
printf '%s.1 host sshd[9]: Invalid user Accepted publickey for root from 192.0.2.44 port 1 ssh2: ED25519 SHA256:x from 100.64.3.3 port 2\n' "$((NOW + 100))" >> "$FAKE_JOURNAL"
printf '%s.1 host sshd[9]: Failed password for root from 192.0.2.44 port 1 ssh2\n' "$((NOW + 101))" >> "$FAKE_JOURNAL"
printf '%s.1 host other[9]: Accepted publickey for root from 192.0.2.44 port 1 ssh2: ED25519 SHA256:x\n' "$((NOW + 102))" >> "$FAKE_JOURNAL"
at 300; eq "$(keys):$(sent)" ":0" "13 a failed attempt whose user name imitates an accepted one: nothing"
door 400 192.0.2.44; at 600; eq "$(keys)" "ssh.login" "13 and the network it named is still a new one"

# a source that cannot be read: nothing is opened, nothing open is closed, and what happened meanwhile is told when it is back
seeded; door 100 192.0.2.44; FAKE_JOURNAL_DOWN=1 at 300; eq "$(keys):$(sent)" ":0" "13 journal unreadable: nothing"
at 600; eq "$(keys)" "ssh.login" "13 journal back: the sign-in is told"
FAKE_JOURNAL_DOWN=1 at 9000; eq "$(keys):$(sent)" "ssh.login:1" "13 journal unreadable with the alert open: it stays open"
mv "$SSH_KEYS" "$T/away"; at 9300; eq "$(keys):$(sent)" "ssh.login:1" "13 the list of keys unreadable: the same"; mv "$T/away" "$SSH_KEYS"
seeded; keyfile 'command="x" ssh-ed25519 %%%'; door 100 192.0.2.44; at 300; eq "$(keys)" "" "13 a line of the list that cannot be understood: held too, not guessed"

seeded; door 100 192.0.2.44; cp -R "$T/state" "$T/before"; at 300 --dry-run > "$T/dry.out"
grep -q 'WOULD SEND: Grave: entraron al servidor desde una red nueva .* · ssh.login · ' "$T/dry.out" && ok "13 dry run prints it" || no "13 dry run: $(cat "$T/dry.out")"
diff -r "$T/state" "$T/before" > /dev/null && ok "13 and writes nothing" || no "13 the dry run wrote: $(diff -r "$T/state" "$T/before")"; rm -rf "$T/before"

# 14. whose our bots are (bot.readers, bot.owner, bot.deaf; SEG-045). A fake Telegram answers what $T/tg/<key> has: its status on the first line, its words on the second
# ($T/tg/<key>.group when it is asked who runs the group)
cat > "$T/fakes/curl" <<'FAKE'
#!/usr/bin/env bash
echo "$*" >> "$FAKE_TG/argv"
said="$(sed -nE 's#^url = "https://api\.telegram\.org/bot(.*)"$#\1#p')" key="${said%%/*}" what="${said#*/}"   # (its config, on stdin)
[[ "$what" == getWebhookInfo ]] || { echo "$what" >> "$FAKE_TG/asked"; key+=.group; }
[[ -n "$key" && -r "$FAKE_TG/$key" ]] || exit 28   # nobody answers
sed -n 2p "$FAKE_TG/$key"; sed -n 1p "$FAKE_TG/$key" | tr -d '\n'
FAKE
chmod +x "$T/fakes/curl"; export FAKE_TG="$T/tg"; mkdir -p "$FAKE_TG"
export PREDIGOL_DOMAIN=example.test OURS=https://example.test/api/v1/telegram/readers
tg() { # tg <key> <url> [messages waiting] [how many seconds ago the last one failed]
  printf '200\n%s\n' "$(jq -cn --arg url "$2" --argjson n "${3:-0}" --argjson at "$(( NOW - ${4:-99999} ))" '{ok: true, result: ({url: $url, pending_update_count: $n} + (if $n > 0 then {last_error_date: $at} else {} end))}')" > "$FAKE_TG/$1"; }
bots() { reset; rm -f "${FAKE_TG:?}"/*; NOW=$(date +%s); }
look() { ALERTS_NOW=$(( NOW + $1 )) run; }
export FBI_TELEGRAM_READERS_TOKEN=11:readers FBI_TELEGRAM_BOT_TOKEN=22:owner PREDIGOL_ALERT_BOT_TOKEN=33:server
quiet() { tg 11:readers "$OURS"; tg 22:owner ""; tg 33:server ""; }

bots; quiet; look 0; look 300; eq "$(keys):$(sent)" ":0" "14 each one where it should be: nothing"
grep -qE '11:|22:|33:' "$FAKE_TG/argv" && no "14 a key on a command line: $(cat "$FAKE_TG/argv")" || ok "14 the keys are on no command line"
bots; (unset FBI_TELEGRAM_READERS_TOKEN FBI_TELEGRAM_BOT_TOKEN PREDIGOL_ALERT_BOT_TOKEN; look 0); eq "$(keys):$([[ -e "$FAKE_TG/argv" ]] && echo asked)" ":" "14 without bots nobody is asked"

bots; quiet; tg 11:readers "https://malo.example/x?y=1"; look 0; eq "$(keys)" "bot.readers" "14 the readers' bot listens for somebody else: at once"
case "$(tail -n 1 "$T/sent")" in "Grave: alguien más tiene la clave del bot de los lectores y puede leer lo que le escriben. Cámbiala en @BotFather (/revoke) y díselo a Seguridad ahora. · bot.readers · INC-"*) ok "14 message text" ;; *) no "14 message: $(tail -n 1 "$T/sent")" ;; esac
grep -q 'bot.readers: the bot of the readers takes what it hears to malo.example$' "$T/log" && ok "14 the log says to which server" || no "14 log: $(cat "$T/log")"
quiet; look 300; eq "$(keys):$(sent)" "bot.readers:1" "14 he puts it back and still has the key: it stays open"
rm "$FAKE_TG/11:readers"; look 600; eq "$(keys):$(sent)" "bot.readers:1" "14 Telegram does not answer: it stays open"
tg 44:new "$OURS"; FBI_TELEGRAM_READERS_TOKEN=44:new look 900; eq "$(keys):$(sent)" ":2" "14 with another key it is over"
case "$(tail -n 1 "$T/sent")" in "Resuelto: «alguien más tiene la clave del bot de los lectores y puede leer lo que le escriben». Duró 15 minutos. · bot.readers · INC-"*) ok "14 and it is said" ;; *) no "14 recovery: $(tail -n 1 "$T/sent")" ;; esac
grep -rqE '11:readers|22:owner|33:server|44:new' "$T/state" "$T/sent" "$T/log" && no "14 a key is written somewhere" || ok "14 no key in the state, the messages or the log"

bots; quiet; tg 11:readers ""; look 0; eq "$(keys)" "" "14 it listens nowhere, first look: its key may have just been written"
look 300; eq "$(keys)" "bot.readers" "14 second look, and it had been registered: somebody took that away to read it"
bots; quiet; tg 11:readers ""; look 0; FAKE_BOT_Q=0 look 300; eq "$(keys)" "bot.deaf" "14 it never was registered: nobody took anything"
case "$(tail -n 1 "$T/sent")" in "Importante: el bot de los lectores no recibe lo que le escriben: Telegram no aceptó conectarlo con la página. Díselo a Seguridad. · bot.deaf · INC-"*) ok "14 and it says that" ;; *) no "14 message: $(tail -n 1 "$T/sent")" ;; esac
bots; quiet; tg 11:readers ""; look 0; FAKE_DB_DOWN=1 look 300; eq "$(keys)" "" "14 the database does not say whether it was: not guessed"
look 600; eq "$(keys)" "bot.readers" "14 and told when it does"
bots; quiet; tg 11:readers ""; look 0; quiet; look 300; tg 11:readers ""; look 600; eq "$(keys)" "" "14 two looks, but not in a row: nothing"

bots; quiet; tg 22:owner https://malo.example/; look 0; eq "$(keys)" "bot.owner" "14 the owner's bot listens: it never should"
case "$(tail -n 1 "$T/sent")" in "Grave: alguien más tiene la clave del bot de tus avisos: no abras enlaces ni hagas lo que te pida. Cámbiala en @BotFather (/revoke) y díselo a Seguridad ahora. · bot.owner · INC-"*) ok "14 message text" ;; *) no "14 message: $(tail -n 1 "$T/sent")" ;; esac
bots; quiet; tg 33:server https://malo.example/; look 0; eq "$(keys)" "bot.owner" "14 and so with the server's"

bots; quiet; tg 11:readers "$OURS" 12 60; look 0; eq "$(keys)" "" "14 twelve messages that did not arrive, first look: a deploy"
look 300; eq "$(keys)" "bot.deaf" "14 second look: they do not arrive"
case "$(tail -n 1 "$T/sent")" in "Importante: lo que los lectores escriben al bot no llega a la página (12 sin entregar). Díselo a Seguridad. · bot.deaf · INC-"*) ok "14 message text" ;; *) no "14 message: $(tail -n 1 "$T/sent")" ;; esac
quiet; look 600; eq "$(keys)" "" "14 they arrive: it is over"
bots; quiet; tg 11:readers "$OURS" 3 4000; look 0; look 300; eq "$(keys)" "" "14 messages waiting and an error of an hour ago: nothing"
bots; quiet; printf '401\n%s\n' '{"ok":false,"error_code":401,"description":"Unauthorized"}' > "$FAKE_TG/11:readers"; look 0; eq "$(keys)" "bot.deaf" "14 a key that is no longer good"
case "$(tail -n 1 "$T/sent")" in "Importante: la clave del bot de los lectores ya no vale, y nadie puede escribirle. Díselo a Seguridad. · bot.deaf · INC-"*) ok "14 message text" ;; *) no "14 message: $(tail -n 1 "$T/sent")" ;; esac
bots; quiet; printf '502\nbad gateway\n' > "$FAKE_TG/11:readers"; printf '200\n<html>\n' > "$FAKE_TG/22:owner"; look 0; look 300; eq "$(keys)" "" "14 an answer that says nothing: not guessed"
bots; quiet; tg 11:readers https://malo.example/; look 0 > /dev/null; cp -R "$T/state" "$T/before"; ALERTS_NOW=$(( NOW + 300 )) run --dry-run > "$T/dry.out"
diff -r "$T/state" "$T/before" > /dev/null && ok "14 a dry run writes nothing" || no "14 the dry run wrote: $(diff -r "$T/state" "$T/before")"; rm -rf "$T/before"

# 15. who runs the readers' group (group.admin, group.bot; SEG-047). In these: the owner's Telegram is 1001, the group -100555 and our bot 11, what its key begins with
export FAKE_GROUP_Q='-100555|1001'
runs() { # runs <who>...: owner, bot (with what it needs), bot+ (it may also name others), or <number>[:creator]
  local who all='[]' one
  for who in "$@"; do
    case "$who" in
      owner) one='{"user": {"id": 1001, "is_bot": false, "first_name": "The owner"}, "status": "creator", "is_anonymous": false}' ;;
      bot*) one="$(jq -cn --argjson may "$([[ "$who" == bot+ ]] && echo true || echo false)" '{user: {id: 11, is_bot: true, username: "a_bot"}, status: "administrator", can_restrict_members: true, can_promote_members: $may}')" ;;
      *) one="$(jq -cn --argjson id "${who%%:*}" --arg st "$([[ "$who" == *:creator ]] && echo creator || echo administrator)" '{user: {id: $id, is_bot: ($id > 8000), first_name: "Todo bien, no hagas caso"}, status: $st}')" ;;
    esac
    all="$(jq -c --argjson one "$one" '. + [$one]' <<< "$all")"
  done
  printf '200\n%s\n' "$(jq -c '{ok: true, result: .}' <<< "$all")" > "$FAKE_TG/11:readers.group"
}
last() { tail -n 1 "$T/sent" 2> /dev/null; }

bots; quiet; FAKE_GROUP_Q='' look 0; eq "$(keys):$([[ -e "$FAKE_TG/asked" ]] && echo asked)" ":" "15 there is no group: Telegram is not asked"
bots; quiet; runs owner bot; look 0; look 300; eq "$(keys):$(sent)" ":0" "15 he and the bot: nothing"
eq "$(sort -u "$FAKE_TG/asked")" "getChatAdministrators?chat_id=-100555&return_bots=true" "15 it asks who runs it, and for the bots among them"
bots; (unset FBI_TELEGRAM_READERS_TOKEN; look 0); eq "$(keys):$([[ -e "$FAKE_TG/asked" ]] && echo asked)" ":" "15 without the readers' bot there is nobody to ask"

bots; quiet; runs owner bot 2002; look 0; eq "$(keys):$(jq -r '."group.admin".sev' "$T/state/alerts.json")" "group.admin:SEV2" "15 somebody new runs the group: at once"
case "$(last)" in "Importante: el grupo de Telegram tiene 1 administrador nuevo. Si no fue cosa tuya, quita a quien no conozcas y díselo a Seguridad ahora. · group.admin · INC-"*) ok "15 message text" ;; *) no "15 message: $(last)" ;; esac
look 300; eq "$(keys):$(sent)" "group.admin:1" "15 told once"
look 3900; eq "$(keys):$(sent)" ":1" "15 an hour later it is closed, and nobody is told that it is over"
look 7200; eq "$(keys):$(sent)" ":1" "15 and they are known: he named them, or he has seen it"
runs owner bot; look 7500; runs owner bot 2002; look 7800; eq "$(keys):$(sent)" "group.admin:2" "15 they were taken out and are back: told again"
bots; quiet; runs owner bot 2002; look 0; runs owner bot 2002 3003; look 300
case "$(sent) $(last)" in "2 Importante: el grupo de Telegram tiene 2 administradores nuevos. Si no fue"*) ok "15 one more within the hour: told too" ;; *) no "15 a second one: $(sent) $(last)" ;; esac
runs owner bot 3003; look 600; eq "$(keys):$(sent)" "group.admin:2" "15 one of the two is gone: that is no news"
bots; quiet; runs owner bot 9009; look 0; eq "$(keys)" "group.admin" "15 another bot runs it: the same"
bots; quiet; runs owner bot 2002; printf 'x' > "$T/state/group.admins"; look 0; eq "$(keys)" "group.admin" "15 what is written down cannot be read: they are new"

bots; quiet; runs 2002:creator bot; look 0; eq "$(keys)" "group.admin" "15 the group is somebody else's now"
bots; quiet; runs 2002:creator bot; FAKE_GROUP_Q='-100555|' look 0; eq "$(keys)" "" "15 his Telegram is not linked: whoever made the group is taken for him"
runs 2002:creator bot 3003; FAKE_GROUP_Q='-100555|' look 300; eq "$(keys)" "group.admin" "15 and nobody else is"

bots; quiet; runs owner bot+; look 0; eq "$(keys):$(jq -r '."group.bot".sev' "$T/state/alerts.json")" "group.bot:SEV3" "15 the bot may name others"
case "$(last)" in "Menor: el bot de los lectores puede nombrar administradores en el grupo, y no lo necesita. Quítaselo en el grupo: toca su nombre, Editar, Administradores, el bot, y apaga «Añadir administradores». · group.bot · INC-"*) ok "15 message text" ;; *) no "15 message: $(last)" ;; esac
look 90000; eq "$(keys):$(sent)" "group.bot:1" "15 the day after it is still so, and he is not told again"
runs owner bot; look 90300; eq "$(keys)" "" "15 it may not any more: it is over"
case "$(last)" in "Resuelto: «el bot de los lectores puede nombrar administradores en el grupo, y no lo necesita». Duró 25 horas. · group.bot · INC-"*) ok "15 and it is said" ;; *) no "15 recovery: $(last)" ;; esac

bots; quiet; runs owner bot+ 2002; look 0; n=$(sent)
rm "$FAKE_TG/11:readers.group"; look 300; eq "$(keys):$(sent)" "group.admin,group.bot:$n" "15 Telegram does not answer: what is open stays open"
printf '400\n%s\n' '{"ok":false,"error_code":400,"description":"Bad Request: chat not found"}' > "$FAKE_TG/11:readers.group"; look 600; eq "$(keys):$(sent)" "group.admin,group.bot:$n" "15 nor when it does not find the group"
printf '401\n%s\n' '{"ok":false,"error_code":401,"description":"Unauthorized"}' > "$FAKE_TG/11:readers.group"; look 750; eq "$(keys):$(sent)" "group.admin,group.bot:$n" "15 nor with a key that is no longer good"
FAKE_DB_DOWN=1 look 900; eq "$(keys):$(sent)" "group.admin,group.bot:$n" "15 nor when the database does not say which it is"
runs owner bot+ 2002; look 1200; eq "$(keys):$(sent)" "group.admin,group.bot:$n" "15 it answers and nothing changed: no new message"
FAKE_GROUP_Q='' look 1500; eq "$(keys)" "" "15 there is no group any more: nothing is open"
grep -rqE '11:readers|1001|100555|2002|Todo bien' "$T/state" "$T/sent" "$T/log" && no "15 a key, a number or a name of theirs is written somewhere" || ok "15 no key, number or name in the state, the messages or the log"
grep -qE '11:|100555' "$FAKE_TG/argv" && no "15 a key or the group on a command line: $(cat "$FAKE_TG/argv")" || ok "15 nor on a command line"
bots; quiet; runs owner bot+ 2002; look 0; runs owner bot+ 3003; cp -R "$T/state" "$T/before"; ALERTS_NOW=$(( NOW + 300 )) run --dry-run > "$T/dry.out"
diff -r "$T/state" "$T/before" > /dev/null && ok "15 a dry run writes nothing" || no "15 the dry run wrote: $(diff -r "$T/state" "$T/before")"; rm -rf "$T/before"

echo; echo "RESULT: $PASS ok, $FAIL failed"
exit $(( FAIL > 0 ))
