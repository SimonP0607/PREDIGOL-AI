#!/usr/bin/env bash
# Tests of notify_ok / notify and ping_hc (lib.sh, security plan S3) with a fake curl. No network. usage: tests/vps_shell/test_notify.sh [lib.sh]
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
SRC=$(cd "$HERE/../../deploy/vps/bin" && pwd)   # the scripts under test: backend/deploy/vps/bin
LIB=${1:-$SRC/lib.sh}
PASS=0; FAIL=0
ok() { PASS=$((PASS + 1)); echo "ok   $*"; }
no() { FAIL=$((FAIL + 1)); echo "FAIL $*"; }
eq() { if [[ "$1" == "$2" ]]; then ok "$3"; else no "$3: got '$1', expected '$2'"; fi; }

T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
mkdir -p "$T/bin"
cat > "$T/bin/curl" <<'FAKE'
#!/usr/bin/env bash
# records the command line and what arrives on stdin (the -K - config)
printf '%s\n' "$*" >> "$FAKE_DIR/argv"
cat > "$FAKE_DIR/stdin"
if [[ -n "${FAKE_CURL_FAILS:-}" ]]; then (( $(wc -l < "$FAKE_DIR/argv") > FAKE_CURL_FAILS )) || exit 7; fi   # the first ones find nobody
exit "${FAKE_CURL_RC:-0}"
FAKE
chmod +x "$T/bin/curl"
export FAKE_DIR=$T PATH="$T/bin:$PATH"

log() { echo "LOG $*" >> "$T/log"; }
sleep() { echo "$1" >> "$T/slept"; }   # nobody waits here
date() { if [[ "$*" == +%H ]]; then echo "${FAKE_HOUR:-12}"; else command date "$@"; fi; }   # and it is noon in Colombia, whatever the hour is
# the two functions under test, cut out of the patched lib.sh
eval "$(sed -n '/^notify_ok() {/,/^notify() /p' "$LIB")"

reset() { rm -f "$T/argv" "$T/stdin" "$T/log" "$T/slept"; unset FAKE_CURL_FAILS PREDIGOL_ALERT_BOT_TOKEN PREDIGOL_ALERT_CHAT_ID FBI_TELEGRAM_BOT_TOKEN FBI_TELEGRAM_CHAT_ID; export FAKE_CURL_RC=0; }

# 1. no channel
reset; notify_ok "hola"; eq "$?" 2 "1 notify_ok returns 2 without a channel"
notify "hola"; eq "$?" 0 "1 notify returns 0 without a channel"
[[ ! -e "$T/argv" ]] && ok "1 curl was not called" || no "1 curl was called without a channel"

# 2. the application's variables only
reset; export FBI_TELEGRAM_BOT_TOKEN=APPTOKEN123 FBI_TELEGRAM_CHAT_ID=4242
notify_ok "mensaje uno"; eq "$?" 0 "2 notify_ok returns 0"
grep -q 'bot' "$T/stdin" && grep -q 'APPTOKEN123' "$T/stdin" && ok "2 the token is in curl's config on stdin" || no "2 token not on stdin"
grep -q 'APPTOKEN123' "$T/argv" && no "2 TOKEN ON THE COMMAND LINE" || ok "2 the token is not on the command line"
grep -q 'chat_id=4242' "$T/argv" && ok "2 chat id from FBI_TELEGRAM_CHAT_ID" || no "2 chat id missing"
grep -q "data-urlencode text=mensaje uno$" "$T/argv" && ok "2 the message as it was written: neither PrediGol's name nor the server's (OPS-039)" || no "2 text: $(cat "$T/argv")"
grep -q 'disable_notification' "$T/argv" && no "2 silent at noon" || ok "2 with its sound"

# 3. the host's alert bot wins
reset; export FBI_TELEGRAM_BOT_TOKEN=APPTOKEN123 FBI_TELEGRAM_CHAT_ID=4242 PREDIGOL_ALERT_BOT_TOKEN=ALERTTOKEN9 PREDIGOL_ALERT_CHAT_ID=777
notify_ok "m"; eq "$?" 0 "3 notify_ok returns 0"
grep -q 'ALERTTOKEN9' "$T/stdin" && ! grep -q 'APPTOKEN123' "$T/stdin" && ok "3 the alert token is the one used" || no "3 wrong token on stdin"
grep -q 'chat_id=777' "$T/argv" && ok "3 the alert chat is the one used" || no "3 wrong chat: $(cat "$T/argv")"
grep -q 'ALERTTOKEN9\|APPTOKEN123' "$T/argv" && no "3 TOKEN ON THE COMMAND LINE" || ok "3 no token on the command line"

# 4. half a channel is no channel
reset; export PREDIGOL_ALERT_BOT_TOKEN=ALERTTOKEN9
notify_ok "m"; eq "$?" 2 "4 a token without a chat is no channel"
reset; export PREDIGOL_ALERT_CHAT_ID=777
notify_ok "m"; eq "$?" 2 "4 a chat without a token is no channel"
reset; export PREDIGOL_ALERT_BOT_TOKEN=ALERTTOKEN9 FBI_TELEGRAM_CHAT_ID=4242
notify_ok "m"; eq "$?" 2 "4 the alert bot is never mixed with the application's chat (the pair travels together)"
reset; export PREDIGOL_ALERT_BOT_TOKEN=ALERTTOKEN9 FBI_TELEGRAM_BOT_TOKEN=APPTOKEN123 FBI_TELEGRAM_CHAT_ID=4242
notify_ok "m"; eq "$?" 0 "4 a half alert pair falls back to the complete application pair"
grep -q 'APPTOKEN123' "$T/stdin" && grep -q 'chat_id=4242' "$T/argv" && ok "4 and uses that pair as a whole" || no "4 wrong pair used"

# 5. Telegram does not answer
reset; export PREDIGOL_ALERT_BOT_TOKEN=ALERTTOKEN9 PREDIGOL_ALERT_CHAT_ID=777 FAKE_CURL_RC=22
notify_ok "m"; eq "$?" 1 "5 notify_ok returns 1 when curl fails"
grep -q 'did not answer' "$T/log" && ok "5 the failure is logged" || no "5 no log line"
grep -q 'ALERTTOKEN9' "$T/log" && no "5 TOKEN IN THE LOG" || ok "5 the log has no token"
reset; export PREDIGOL_ALERT_BOT_TOKEN=ALERTTOKEN9 PREDIGOL_ALERT_CHAT_ID=777 FAKE_CURL_RC=22
notify "m"; eq "$?" 0 "5 notify never fails its caller"
eq "$(wc -l < "$T/argv")" 3 "5 and gives up after the third try"
said() { echo "$(wc -l < "$T/argv") try/tries, waited $(cat "$T/slept" 2> /dev/null | tr '\n' ' ')"; }
for fails in 0 1 2; do
  reset; export PREDIGOL_ALERT_BOT_TOKEN=ALERTTOKEN9 PREDIGOL_ALERT_CHAT_ID=777 FAKE_CURL_FAILS=$fails
  notify "la copia FALLÓ"; eq "$?" 0 "5 notify with $fails silence(s) returns 0"
  case "$fails" in 0) want="1 try/tries, waited " ;; 1) want="2 try/tries, waited 10 " ;; 2) want="3 try/tries, waited 10 30 " ;; esac
  eq "$(said)" "$want" "5 a message said once goes out after $fails silence(s), and once"
done
reset; export PREDIGOL_ALERT_BOT_TOKEN=ALERTTOKEN9 PREDIGOL_ALERT_CHAT_ID=777 FAKE_CURL_FAILS=1
notify_ok "m"; eq "$? $(said)" "1 1 try/tries, waited " "5 notify_ok does not wait: whoever uses it comes back on its own"
reset; notify "m"; [[ ! -e "$T/argv" && ! -e "$T/slept" ]] && ok "5 without a channel nobody waits" || no "5 without a channel: $(said)"
# a caller with errexit and an ERR trap (backup.sh) goes on after a message that nobody took
out=$(FAKE_CURL_RC=7 PREDIGOL_ALERT_BOT_TOKEN=x PREDIGOL_ALERT_CHAT_ID=1 bash -c "set -Eeuo pipefail; trap 'echo TRAP' ERR; log() { :; }; sleep() { :; }
$(sed -n '/^notify_ok() {/,/^notify() /p' "$LIB")
notify m; echo went on" 2>&1); eq "$out" "went on" "5 under errexit and an ERR trap, notify stops nothing and trips nothing"

# 6. alert_channel names the bot notify_ok uses. alert-test.sh and alert-drill.sh tell the owner "through the server's bot" with it, so the two tests of the same
#    variables must never disagree: every combination of the four variables is run through both, and the token that reached curl says which bot really took it.
eval "$(sed -n '/^alert_channel() {/,/^}/p' "$LIB")"
channel_case() {  # <what> <channel the two must agree on: server|app|none> <VAR=value>...
  local what=$1 want=$2 kv got used rc=0; shift 2
  reset; for kv in "$@"; do export "${kv?}"; done
  got=$(alert_channel); [[ -n "$got" ]] || got=none
  notify_ok "m" || rc=$?
  if (( rc == 2 )); then used=none; elif grep -q 'ALERTTOKEN9' "$T/stdin"; then used=server; elif grep -q 'APPTOKEN123' "$T/stdin"; then used=app; else used="unknown (exit $rc)"; fi
  eq "$got/$used" "$want/$want" "6 alert_channel and notify_ok agree: $what -> $want"
}
channel_case "no variable" none
channel_case "the application's pair" app FBI_TELEGRAM_BOT_TOKEN=APPTOKEN123 FBI_TELEGRAM_CHAT_ID=4242
channel_case "the server's pair" server PREDIGOL_ALERT_BOT_TOKEN=ALERTTOKEN9 PREDIGOL_ALERT_CHAT_ID=777
channel_case "both pairs" server PREDIGOL_ALERT_BOT_TOKEN=ALERTTOKEN9 PREDIGOL_ALERT_CHAT_ID=777 FBI_TELEGRAM_BOT_TOKEN=APPTOKEN123 FBI_TELEGRAM_CHAT_ID=4242
channel_case "a server token without its chat" none PREDIGOL_ALERT_BOT_TOKEN=ALERTTOKEN9
channel_case "a server chat without its token" none PREDIGOL_ALERT_CHAT_ID=777
channel_case "a server token with the application's chat" none PREDIGOL_ALERT_BOT_TOKEN=ALERTTOKEN9 FBI_TELEGRAM_CHAT_ID=4242
channel_case "the application's token alone" none FBI_TELEGRAM_BOT_TOKEN=APPTOKEN123
channel_case "half a server pair and a whole application pair" app PREDIGOL_ALERT_BOT_TOKEN=ALERTTOKEN9 FBI_TELEGRAM_BOT_TOKEN=APPTOKEN123 FBI_TELEGRAM_CHAT_ID=4242

# 7. ping_hc: the address of a check is a secret too (whoever has it can say that all is well)
eval "$(sed -n '/^ping_hc() {/,/^}/p' "$LIB")"
url=https://hc-ping.example.org/UUID-OF-THE-CHECK
reset; ping_hc ""; eq "$?" 0 "7 no address: nothing to do"
[[ ! -e "$T/argv" ]] && ok "7 and curl is not called" || no "7 curl was called without an address"
reset; ping_hc "$url"; eq "$?" 0 "7 a ping"
eq "$(cat "$T/stdin")" "url = \"$url\"" "7 the address is in curl's config on stdin"
grep -q 'UUID-OF-THE-CHECK' "$T/argv" && no "7 THE ADDRESS IS ON THE COMMAND LINE" || ok "7 the address is not on the command line"
reset; ping_hc "$url" fail; eq "$(cat "$T/stdin")" "url = \"$url/fail\"" "7 a ping of a kind goes to its own address"
reset; export FAKE_CURL_RC=22; ping_hc "$url"; eq "$?" 0 "7 a ping that nobody answers never fails its caller"
grep -q 'did not answer' "$T/log" && ! grep -q 'UUID-OF-THE-CHECK' "$T/log" && ok "7 it is logged, without the address" || no "7 the log: $(cat "$T/log" 2> /dev/null)"

# 8. at night what can wait arrives without a sound, and what cannot, with it (OPS-039)
for hour in 07 12 21 22 23 00 06; do
  reset; export FBI_TELEGRAM_BOT_TOKEN=APPTOKEN123 FBI_TELEGRAM_CHAT_ID=4242
  FAKE_HOUR=$hour notify_ok "m"
  case "$hour" in 22 | 23 | 00 | 06) want=silent ;; *) want=sound ;; esac
  if grep -q 'disable_notification=true' "$T/argv"; then got=silent; else got=sound; fi
  eq "$got" "$want" "8 at $hour:00 in Colombia"
  reset; export FBI_TELEGRAM_BOT_TOKEN=APPTOKEN123 FBI_TELEGRAM_CHAT_ID=4242
  FAKE_HOUR=$hour LOUD=1 notify "m"
  grep -q 'disable_notification' "$T/argv" && no "8 what cannot wait is silent at $hour:00" || ok "8 and what cannot wait sounds at $hour:00"
done
eq "${LOUD:-no}" no "8 LOUD is of that message, not of the next one"

# 9. a moment and a reason, as the owner reads them
eval "$(sed -n '/^plain() {/,/^}/p; /^hour_co() {/,/^}/p; /^when_co() {/,/^}/p; /^day_co() /p' "$LIB")"
unset -f date
at() { when_co "$(TZ=America/Bogota command date -d "$1" --iso-8601=seconds)"; }
eq "$(at "today 15:00")" "las 3:00 p. m." "9 today"
eq "$(at "today 13:05")" "la 1:05 p. m." "9 at one"
eq "$(at "tomorrow 00:30")" "mañana a las 12:30 a. m." "9 tomorrow"
eq "$(at "yesterday 23:52")" "ayer a las 11:52 p. m." "9 yesterday"
eq "$(when_co 2026-12-08T14:09:00Z)" "el 8 de diciembre a las 9:09 a. m." "9 another day"
eq "$(day_co "$(TZ=America/Bogota command date -d "today 15:00" --iso-8601=seconds)")" "hoy a las 3:00 p. m." "9 today, after a verb"
eq "$(day_co 2026-12-08T14:09:00Z)" "el 8 de diciembre a las 9:09 a. m." "9 another day, after a verb"
eq "$(hour_co @1798168447)" "las 10:14 p. m." "9 only the hour"
eq "$(plain "La crónica ya cuenta las noticias.")" "la crónica ya cuenta las noticias" "9 a reason after a colon"
eq "$(plain "IA-608, sí del dueño")" "IA-608, sí del dueño" "9 that begins with a code"

echo; echo "RESULT: $PASS ok, $FAIL failed"
exit $(( FAIL > 0 ))
