#!/usr/bin/env bash
# Test of root-door.sh (SEG-027): root's own way in by SSH closes to the keys that open a shell, and cannot leave anybody out. A folder plays the server's root, with
# stand-ins for what would change the machine (sshd, systemctl, systemd-run, loginctl, sudo, passwd...); the script, the keys and ssh-keygen are the real ones.
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
SRC=$(cd "$HERE/../../deploy/vps/bin" && pwd)
PASS=0; FAIL=0
ok() { PASS=$((PASS + 1)); echo "ok   $*"; }
no() { FAIL=$((FAIL + 1)); echo "FAIL $*"; }
eq() { if [[ "$1" == "$2" ]]; then ok "$3"; else no "$3: got '$1', expected '$2'"; fi; }
has() { case "$1" in *"$2"*) ok "$3" ;; *) no "$3: '$2' not in: ${1:0:400}" ;; esac; }
lacks() { case "$1" in *"$2"*) no "$3: '$2' is there: ${1:0:400}" ;; *) ok "$3" ;; esac; }

T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
BIN=$T/kit/bin; STATE=$T/data/state; FB=$T/fakebin; R=$T/root; W=$T/world
mkdir -p "$BIN" "$STATE" "$FB" "$W" "$R/root/.ssh" "$R/etc/ssh/sshd_config.d" "$R/etc/systemd/system" "$R/etc/sudoers.d" "$R/proc/self" "$R/home"
cp "$SRC/root-door.sh" "$SRC/security_alerts_ssh.sh" "$BIN/"; chmod +x "$BIN/root-door.sh"
KEYS=$R/root/.ssh/authorized_keys; DROPIN=$R/etc/ssh/sshd_config.d/05-predigol-root.conf; BOOT=$R/etc/systemd/system/predigol-root-door-boot.service

cat > "$BIN/lib.sh" <<LIB
STATE="$STATE"
log() { printf '%s\n' "\$*"; }
deploying() { [[ -e "$W/deploying" ]]; }
notify() { printf '%s\n' "\$*" >> "$W/told"; }
LIB
printf '#!/usr/bin/env bash\necho x >> "%s/baselines"\n' "$W" > "$BIN/config-baseline.sh"; chmod +x "$BIN/config-baseline.sh"

fake() { printf '#!/usr/bin/env bash\nW=%q R=%q\nprintf "%%s\\n" "%s $*" >> "$W/calls"\n' "$W" "$R" "$1" > "$FB/$1"; cat >> "$FB/$1"; chmod +x "$FB/$1"; }
fake sshd <<'F'
if [[ "$1" == -t ]]; then [[ ! -e "$W/sshd.bad" ]]; exit; fi
rule=$(cat "$R"/etc/ssh/sshd_config.d/*.conf 2> /dev/null | sed -n 's/^PermitRootLogin //p' | head -1); [[ ! -e "$W/sshd.deaf" ]] || rule=""
echo "permitrootlogin ${rule:-without-password}"
F
fake systemctl <<'F'
case "$1" in
  enable) [[ ! -e "$W/no.enable" ]] ;;
  reload) [[ ! -e "$W/no.reload" && ! -e "$W/ssh.stopped" ]] ;;
  try-reload-or-restart) [[ ! -e "$W/no.reload" ]] ;;
esac
F
fake systemd-run <<'F'
[[ ! -e "$W/no.timer" ]]
F
fake loginctl <<'F'
cat "$W/session.$2" 2> /dev/null
F
fake journalctl <<'F'
[[ ! -e "$W/no.journal" ]] || exit 1
cat "$W/journal" 2> /dev/null; exit 0
F
fake sudo <<'F'
cat "$W/sudo.rules"
F
fake passwd <<'F'
if [[ "$1" == -S ]]; then echo "$2 $(cat "$W/passwd.$2" 2> /dev/null || echo L) 2026-12-22"; else echo P > "$W/passwd.$1"; fi
F
fake id <<'F'
who=${!#}; [[ "$who" == root || -e "$W/user.$who" ]] || exit 1
case "$1" in -u) cat "$W/user.$who" ;; -nG) echo "$who $(cat "$W/groups.$who" 2> /dev/null)" ;; esac
F
fake useradd <<'F'
who=${!#}; echo 1001 > "$W/user.$who"; mkdir -p "$R/home/$who"
F
fake usermod <<'F'
echo "${2}" > "$W/groups.$3"
F
fake getent <<'F'
echo "$2:x:1001:1001::/home/$2:/bin/bash"
F
fake chown <<'F'
F
fake visudo <<'F'
[[ ! -e "$W/visudo.bad" ]]
F
fake tty <<'F'
cat "$W/tty" 2> /dev/null || { echo "not a tty"; exit 1; }
F
cat > "$FB/install" <<IN
#!/usr/bin/env bash
args=(); while (( \$# )); do case "\$1" in -o | -g) shift 2 ;; *) args+=("\$1"); shift ;; esac; done
exec $(command -v install) "\${args[@]}"
IN
chmod +x "$FB/install"

for k in sesiones github auditorias dueno otra; do ssh-keygen -q -t ed25519 -N '' -C "$k" -f "$T/$k"; done
ssh-keygen -q -t rsa -b 2048 -N '' -C vieja -f "$T/vieja"
print_of() { ssh-keygen -lf "$1" | awk '{ print $2 }'; }
NOW=$(date +%s)
came() { echo "$(( NOW - ${3:-600} )).1 host sshd[7]: Accepted publickey for $1 from 198.51.100.7 port 50000 ssh2: ED25519 $2" >> "$W/journal"; }
started() { printf 'Name=%s\nTimestamp=%s\nRemote=%s\nService=%s\n' "$2" "$(date -d "@$3" '+%a %Y-%m-%d %H:%M:%S %Z')" "${4:-yes}" "${5:-sshd}" > "$W/session.$1"; }

world() {  # as it is on the day it closes: everything ready
  rm -rf "$W" "$STATE" "$DROPIN" "$BOOT"; mkdir -p "$W" "$STATE/root-door"
  { echo "# root's keys"; echo; cat "$T/sesiones.pub"; echo "command=\"/usr/local/bin/predigol-gh-deploy\",restrict $(cat "$T/github.pub")"; echo "restrict,command=\"/usr/local/bin/predigol-audits\" $(cat "$T/auditorias.pub")"; } > "$KEYS"
  chmod 600 "$KEYS"; cp -p "$KEYS" "$T/keys.before"
  printf 'PermitRootLogin prohibit-password\n' > "$R/etc/ssh/sshd_config.d/10-predigol.conf"
  echo 1001 > "$W/user.simon"; echo "users sudo" > "$W/groups.simon"; echo P > "$W/passwd.simon"; echo "(ALL : ALL) ALL" > "$W/sudo.rules"
  echo 41 > "$R/proc/self/sessionid"; started 41 simon "$(( NOW - 300 ))"
  echo "$(( NOW - 86400 * 2 ))" > "$STATE/root-door/console-ok"
  came root "$(print_of "$T/github.pub")"; came root "$(print_of "$T/auditorias.pub")"; came simon "$(print_of "$T/dueno.pub")"
}
export PATH="$FB:$PATH" ROOT_DOOR_ROOT=$R SUDO_USER=simon
run() { OUT=$("$BIN/root-door.sh" "$@" 2>&1 < /dev/null); RC=$?; }
told() { cat "$W/told" 2> /dev/null; }
calls() { cat "$W/calls" 2> /dev/null; }
untouched() { cmp -s "$KEYS" "$T/keys.before" && [[ ! -e "$DROPIN" && ! -e "$BOOT" && ! -e "$STATE/root-door/pending" ]] && ok "$1" || no "$1: something changed"; }

# --- closing, with everything ready -----------------------------------------------------------------------------------------------------------------------
world; run close
eq "$RC" 0 "close: exit 0"
has "$OUT" "SIN CERRAR ESTA VENTANA" "close: says what to do now"
eq "$(grep -c '^#root-door ssh-ed25519 ' "$KEYS")" 1 "close: the key that opened a shell is a comment"
eq "$(grep -c '^\(restrict,\)\?command=' "$KEYS")" 2 "close: the two keys that run one order stay as they were"
has "$(cat "$DROPIN")" "PermitRootLogin forced-commands-only" "close: sshd is told"
eq "$(stat -c %a "$KEYS")" 600 "close: the file of keys keeps its mode"
[[ -s "$STATE/root-door/pending" && -s "$BOOT" ]] && ok "close: waits for the confirmation, and a boot would undo it" || no "close: no way back was left"
has "$(cat "$BOOT")" "ConditionPathExists=$STATE/root-door/pending" "close: the unit of the boot only acts while it waits"
has "$(calls)" "systemd-run --quiet --collect --unit=predigol-root-door-undo --on-active=10m" "close: the clock is set for ten minutes"
eq "$(calls | grep -nE '^(systemd-run|systemctl enable|systemctl reload)' | cut -d: -f2 | cut -d' ' -f1,2 | paste -sd,)" "systemctl enable,systemd-run --quiet,systemctl reload" "close: the way back is ready before sshd changes"
has "$(told)" "vuelve solo a como estaba" "close: the owner's phone is told"
eq "$(wc -l < "$W/baselines")" 1 "close: the configuration baseline is taken"
run close; eq "$RC" 1 "closing twice: refused"; has "$OUT" "ya está cerrada" "closing twice: says why"
run status; has "$OUT" "ESPERA LA CONFIRMACIÓN" "status: says that it waits"; has "$OUT" "permitrootlogin forced-commands-only" "status: what sshd says"

# --- confirming --------------------------------------------------------------------------------------------------------------------------------------------
run confirm; eq "$RC" 1 "confirm from the session that was already open: refused"; has "$OUT" "ya estaba abierta antes de cerrar" "confirm from the old session: says why"
[[ -e "$STATE/root-door/pending" ]] && ok "a refused confirmation leaves the clock running" || no "a refused confirmation stopped the clock"
started 41 simon "$(( NOW + 100 ))" yes login; run confirm; eq "$RC" 1 "confirm without SSH: refused"
started 41 simon "$(( NOW + 100 ))"; SUDO_USER=root run confirm; eq "$RC" 1 "confirm as root: refused"
SUDO_USER=ana run confirm; eq "$RC" 1 "confirm by somebody else than who came in: refused"
echo 4294967295 > "$R/proc/self/sessionid"; run confirm; eq "$RC" 1 "confirm outside a session: refused"; echo 41 > "$R/proc/self/sessionid"
mv "$STATE/root-door/closed-at" "$T/closed-at"; run confirm; eq "$RC" 1 "confirm when the close did not reach its end: refused"; mv "$T/closed-at" "$STATE/root-door/closed-at"
run confirm; eq "$RC" 0 "confirm from a new connection: exit 0"
[[ ! -e "$STATE/root-door/pending" && ! -e "$BOOT" ]] && ok "confirmed: nothing will undo it" || no "confirmed, and something is still armed"
has "$(calls)" "systemctl stop predigol-root-door-undo.timer" "confirmed: the clock stops"
eq "$(grep -c '^#root-door ' "$KEYS")" 1 "confirmed: it stays closed"
run open --auto; eq "$RC" 0 "the clock after a confirmation: nothing to do"; eq "$(grep -c '^#root-door ' "$KEYS")" 1 "the clock after a confirmation leaves it closed"
run confirm; eq "$RC" 1 "confirming twice: refused"
run status; has "$OUT" "está CERRADA" "status: closed"; lacks "$OUT" "Para cerrarla" "status: closed, nothing to list"

# --- going back --------------------------------------------------------------------------------------------------------------------------------------------
echo "command=\"/usr/local/bin/predigol-gh-deploy\",restrict $(cat "$T/otra.pub")" >> "$KEYS"   # a key of GitHub that was changed while it was closed
SUDO_USER='' run open; eq "$RC" 0 "open by hand, from root's console: exit 0"
eq "$(head -n -1 "$KEYS")" "$(cat "$T/keys.before")" "open: every line as it was"
eq "$(tail -n 1 "$KEYS" | grep -c predigol-gh-deploy)" 1 "open: what changed meanwhile stays"
[[ ! -e "$DROPIN" ]] && ok "open: sshd's file is gone" || no "open: sshd's file is still there"
run open; eq "$RC" 1 "opening what is open: refused"
world; run close --minutes 3; has "$(calls)" "--on-active=3m" "close --minutes 3: the clock is set for three"
SUDO_USER='' run open --auto; eq "$RC" 0 "nobody confirmed: it opens by itself"; untouched "nobody confirmed: everything as it was"
has "$(told)" "nadie confirmó el cierre a tiempo" "nobody confirmed: the owner's phone is told"
has "$(calls)" "Restart=on-failure" "the clock tries again if it fails"
world; run close; touch "$W/ssh.stopped"; SUDO_USER='' run open --auto; eq "$RC" 0 "at boot, before sshd has started: exit 0"; untouched "at boot, before sshd has started: everything as it was"
world; run close; touch "$W/no.reload"; SUDO_USER='' run open --auto; eq "$RC" 1 "sshd does not reload when it opens: exit 1, so that the clock tries again"
[[ -e "$STATE/root-door/pending" ]] && ok "and it still waits" || no "it forgot that it had to open"
rm "$W/no.reload"; SUDO_USER='' run open --auto; eq "$RC" 0 "the next try: exit 0"; untouched "the next try: everything as it was"

# --- what it refuses, with nothing changed ----------------------------------------------------------------------------------------------------------------
refused() {  # what is said, name
  run close; eq "$RC" 1 "$2: refused"; has "$OUT" "$1" "$2: says why"; has "$OUT" "Nada ha cambiado" "$2: says that nothing changed"; untouched "$2: nothing changed"
}
world; SUDO_USER='' refused "no como root" "as root"
world; SUDO_USER=root refused "no como root" "sudo from root"
world; started 41 ana "$(( NOW - 300 ))"; refused "en su propia sesión de SSH" "in somebody else's session"
world; started 41 simon "$(( NOW - 300 ))" no login; refused "en su propia sesión de SSH" "from the console"
world; echo "users" > "$W/groups.simon"; refused "grupo sudo" "a user out of the sudo group"
world; echo L > "$W/passwd.simon"; refused "tenga contraseña" "a user without a password"
world; echo "(ALL) NOPASSWD: ALL" > "$W/sudo.rules"; refused "no se la pide" "sudo that asks for nothing"
world; rm "$STATE/root-door/console-ok"; refused "consola de Contabo" "a console nobody tried"
world; echo "$(( NOW - 86400 * 61 ))" > "$STATE/root-door/console-ok"; refused "consola de Contabo" "a console tried two months ago"
world; touch "$W/deploying"; refused "despliegue que está en marcha" "a deploy that is running"
world; grep -v command= "$T/keys.before" > "$KEYS"; cp -p "$KEYS" "$T/keys.before"; refused "se quedarían fuera" "no key with its own order"
world; sed -i 's/ ssh-ed25519 AAAA[^ ]* github$/ ssh-ed25519/' "$KEYS"; cp -p "$KEYS" "$T/keys.before"; refused "poder leer todas las llaves" "a line of a key that cannot be read"
world; touch "$W/no.journal"; refused "diario de sshd" "a journal that cannot be read"
world; came root "$(print_of "$T/sesiones.pub")"; came root "$(print_of "$T/sesiones.pub")"; refused "2 veces en 72 horas" "somebody still comes in as root"
run close --sessions-moved; eq "$RC" 0 "somebody still comes in, and they know: it closes"
world; grep -E '^(#|$|.*command=)' "$T/keys.before" > "$KEYS"; cp -p "$KEYS" "$T/keys.before"; run close; eq "$RC" 1 "no key opens a shell: refused"; has "$OUT" "no hay nada que cerrar" "no key opens a shell: says why"
for bad in "--minutes 2" "--minutes 61" "--minutes x" "--now"; do world; run close $bad; eq "$RC" 2 "close $bad: usage"; untouched "close $bad: nothing changed"; done
run; eq "$RC" 2 "no order: usage"; run nothing; eq "$RC" 2 "an order that does not exist: usage"

# --- what fails halfway -----------------------------------------------------------------------------------------------------------------------------------
halfway() { run close; eq "$RC" 1 "$2: exit 1"; has "$OUT" "$1" "$2: says it"; untouched "$2: everything as it was"; }
world; touch "$W/no.enable"; halfway "No se pudo dejar lista la vuelta atrás" "the unit of the boot is not taken"
world; touch "$W/no.timer"; halfway "No se pudo dejar lista la vuelta atrás" "the clock is not taken"
world; touch "$W/sshd.bad"; halfway "todo queda como estaba" "sshd does not take the file"
world; touch "$W/no.reload"; halfway "todo queda como estaba" "sshd does not reload"
world; touch "$W/sshd.deaf"; halfway "todo queda como estaba" "sshd says something else than it was told"
world; mkdir "$KEYS.door"; halfway "todo queda como estaba" "the file of keys cannot be written"; rmdir "$KEYS.door"
world; run close; : > "$W/calls"; ( flock 8; sleep 3 ) 8> "$STATE/root-door.lock" & sleep 0.5
run confirm; eq "$RC" 1 "two at a time: the second one is refused"; has "$OUT" "otra orden" "two at a time: says why"
SUDO_USER='' run open --auto; eq "$RC" 0 "the clock waits for its turn"; untouched "the clock waits for its turn, and opens"; wait

# --- the console, and the owner's user --------------------------------------------------------------------------------------------------------------------
world; rm "$STATE/root-door/console-ok"; echo /dev/pts/0 > "$W/tty"; run console-ok; eq "$RC" 1 "console-ok by SSH: refused"
rm "$W/tty"; run console-ok; eq "$RC" 1 "console-ok without a terminal: refused"; [[ ! -e "$STATE/root-door/console-ok" ]] && ok "and nothing is written down" || no "it was written down"
echo /dev/tty1 > "$W/tty"; run console-ok; eq "$RC" 0 "console-ok on the console"; [[ -s "$STATE/root-door/console-ok" ]] && ok "it is written down" || no "it was not written down"
user_refused() { run user "$1" "$2"; eq "$RC" 1 "user, $4: refused"; has "$OUT" "$3" "user, $4: says why"; lacks "$(calls)" "useradd" "user, $4: nobody is made"; }
world; rm "$W/user.simon"
for name in root ubuntu predigol-diag Simon "a b" -x; do user_refused "$name" "$T/dueno.pub" "Ese nombre no sirve" "the name '$name'"; done
echo 101 > "$W/user.daemon"; user_refused daemon "$T/dueno.pub" "usuario del sistema" "a user of the system"
user_refused simon "$T/sesiones.pub" "ya abre root" "the key that everybody shares"
user_refused simon "$T/vieja.pub" "no es una llave PÚBLICA ed25519" "an rsa key"
user_refused simon "$T/dueno" "una sola llave pública" "the private half"
echo "command=\"/bin/sh\" $(cat "$T/dueno.pub")" > "$T/con-orden.pub"; user_refused simon "$T/con-orden.pub" "no es una llave PÚBLICA ed25519" "a key with options"
cat "$T/dueno.pub" "$T/otra.pub" > "$T/dos.pub"; user_refused simon "$T/dos.pub" "una sola llave pública" "two keys"
user_refused simon "$T/no-hay.pub" "una sola llave pública" "a file that is not there"
run user simon; eq "$RC" 2 "user without a key: usage"
run user simon "$T/dueno.pub"; eq "$RC" 0 "user: made"
eq "$(cat "$R/home/simon/.ssh/authorized_keys")" "$(cat "$T/dueno.pub")" "user: comes in with that key and no other"
eq "$(stat -c %a "$R/home/simon/.ssh/authorized_keys")" 600 "user: its file of keys is 0600"
has "$(calls)" "usermod -aG sudo simon" "user: in the sudo group"
eq "$(cat "$R/etc/sudoers.d/predigol-simon")" "Defaults:simon timestamp_timeout=5" "user: sudo forgets the password after five minutes"
has "$(calls)" "passwd simon" "user: the password is asked there and then"
cmp -s "$KEYS" "$T/keys.before" && ok "user: root's way in is not touched" || no "user: root's keys changed"
: > "$W/calls"; run user simon "$T/otra.pub"; eq "$RC" 0 "user again, with another key: exit 0"; eq "$(cat "$R/home/simon/.ssh/authorized_keys")" "$(cat "$T/otra.pub")" "user again: the new key takes the place of the old one"
lacks "$(calls)" "useradd" "user again: nobody is made twice"; eq "$(calls | grep -c '^passwd simon')" 0 "user again: the password stays"
world; rm "$W/user.simon"; rm -f "$R/etc/sudoers.d/predigol-simon"; touch "$W/visudo.bad"; run user simon "$T/dueno.pub"; eq "$RC" 1 "user, when sudo does not take its file: exit 1"
[[ ! -e "$R/etc/sudoers.d/predigol-simon" ]] && ok "user, when sudo does not take its file: it is not put" || no "a file that sudo does not take was put"

world; run status; eq "$RC" 0 "status: exit 0"; has "$OUT" "está ABIERTA: 1 llave" "status: open, and to how many keys"; untouched "status: changes nothing"
unset ROOT_DOOR_ROOT; if [[ $EUID -ne 0 ]]; then "$BIN/root-door.sh" status > /dev/null 2>&1; eq $? 2 "without root: exit 2"; else ok "without root: this suite runs as root"; fi

echo "RESULT: $PASS ok, $FAIL failed"
[[ $FAIL -eq 0 ]]
