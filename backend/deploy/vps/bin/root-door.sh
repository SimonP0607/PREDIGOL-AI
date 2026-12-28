#!/usr/bin/env bash
# Root's own way in by SSH (SEG-027; S4, pieces P3 and P7): it closes to every key that opens a shell, and stays as it is for the keys that run one order (the deploys
# and the audits of GitHub). What is left for a person is a user of their own, with sudo and a password; for the sessions that only look, `predigolctl diag`.
#
#   predigolctl root-door status                      what it is now, who came in through it lately, and what is missing to close it; changes nothing
#   predigolctl root-door user NAME KEY.pub           the owner's own user: that key, the sudo group, a password typed there and then. Root's way in is not touched
#   sudo predigolctl root-door console-ok             typed ON THE SERVER'S OWN CONSOLE (Contabo's VNC): writes down that it works. It is the last way in there is
#   sudo predigolctl root-door close [--minutes 10] [--sessions-moved]      by SSH from that user, never as root
#   sudo predigolctl root-door confirm                in time, from a NEW connection of the same user: without it everything goes back by itself
#   predigolctl root-door open                        as it was before the last close; from anywhere there is root, the console too
#
# HOW IT CANNOT LEAVE ANYBODY OUT. `close` runs only for a user that has just proved the other way in: their own SSH session, and sudo with a password. It refuses
# without a console that was tried, while a deploy runs, when no key carries an order of its own (GitHub's would be left out), and while somebody still came in as root
# in the last three days (--sessions-moved says that they know). Then it undoes itself, after N minutes or at the next boot, unless `confirm` arrives from a
# connection opened AFTER the close: a session that was already there proves nothing.
#
# WHAT IT CHANGES. /root/.ssh/authorized_keys (those lines become comments: nothing is lost) and one file of sshd, 05-predigol-root.conf, which goes before the others
# because in sshd the first word wins. `open` takes away both marks and nothing else. Exit 0 done, 1 refused or failed (everything as it was), 2 usage.
set -Eeuo pipefail
HERE="$(dirname "$(readlink -f "$0")")"
# shellcheck source=bin/lib.sh
. "$HERE/lib.sh"
umask 077

R="${ROOT_DOOR_ROOT:-}"                  # tests: a folder in the place of /
KEYS="$R/root/.ssh/authorized_keys"
DROPIN="$R/etc/ssh/sshd_config.d/05-predigol-root.conf"
BOOT=predigol-root-door-boot.service
UNDO=predigol-root-door-undo
DOOR="$STATE/root-door"                  # pending: until when a close waits for its confirmation; closed-at; console-ok
MARK='#root-door '                       # what a line of authorized_keys that was closed begins with
CONSOLE_DAYS=60
LOOK_BACK_HOURS=72
# shellcheck disable=SC2034             # read by security_alerts_ssh.sh
SSH_KEYS="$KEYS" SSH_DIAG_KEYS=/dev/null
# shellcheck source=bin/security_alerts_ssh.sh
. "$HERE/security_alerts_ssh.sh"         # ssh_ordered_keys and ssh_accepted: the alert and this script read the keys and the journal the same way

usage() { sed -n '2,10p' "$0" | sed 's/^# \{0,1\}//'; exit 2; }
say() { printf '%s\n' "$*"; }
die() { say "$*"; exit 1; }
now() { date +%s; }
clock() { TZ=COT5 date -d "@$1" '+%-I:%M %p' | sed 's/AM/a. m./; s/PM/p. m./'; }
sshd_root() { sshd -T -C "user=root,host=localhost,addr=192.0.2.1" 2> /dev/null | sed -n 's/^permitrootlogin //p'; }
state_is() { if [[ ! -e "$DROPIN" ]]; then echo open; elif [[ -e "$DOOR/pending" ]]; then echo pending; else echo closed; fi; }

# The session this runs in, as logind knows it: "<user> <1 when it came by SSH> <when it began>". Nothing when there is none (a timer, a container).
session() {
  local id out
  id="$(cat "$R/proc/self/sessionid" 2> /dev/null || true)"
  [[ "$id" =~ ^[0-9]+$ && "$id" != 4294967295 ]] || return 0
  out="$(loginctl show-session "$id" -p Name -p Service -p Remote -p Timestamp 2> /dev/null)" || return 0
  printf '%s %s %s\n' "$(sed -n 's/^Name=//p' <<< "$out")" "$(if [[ "$out" == *Service=sshd* && "$out" == *Remote=yes* ]]; then echo 1; else echo 0; fi)" \
    "$(date -d "$(sed -n 's/^Timestamp=//p' <<< "$out")" +%s 2> /dev/null || echo 0)"
}
own_session() {  # is this the SSH session of the user that called sudo? Leaves in SINCE when it began
  local who="" by_ssh=0
  SINCE=0
  read -r who by_ssh SINCE <<< "$(session)" || true
  [[ -n "${SUDO_USER:-}" && "$SUDO_USER" != root && "$who" == "$SUDO_USER" && "$by_ssh" == 1 ]]
}

shell_keys() { grep -vE '^[[:space:]]*(#|$)' "$KEYS" 2> /dev/null | grep -v 'command=' || true; }   # the ones that open a shell for root
# "<times> <fingerprint> <the last network>" of who came in as root with one of them in the last hours; nothing when nobody did, 1 when it cannot be known.
shell_signins() {
  local ordered
  ordered="$(ssh_ordered_keys)" || return 1
  ssh_accepted "$(( $(now) - LOOK_BACK_HOURS * 3600 ))" | awk -v ordered="$ordered" '
    BEGIN { n = split(ordered, o, "\n"); for (i = 1; i <= n; i++) skip[o[i]] = 1 }
    $3 == "root" && !($5 in skip) { count[$5]++; net[$5] = $4 }
    END { for (k in count) print count[k], k, net[k] }' | sort -rn
}

# What has to be true to close, one line each; 1 when something is missing.
conditions() {  # [sessions-moved]
  local missing=0 age list times
  ok() { say "  bien   $*"; }
  no() { say "  FALTA  $*"; missing=1; }
  if [[ -z "${SUDO_USER:-}" || "$SUDO_USER" == root ]]; then no "lanzarlo desde tu propio usuario con sudo, no como root: es lo que prueba que ese camino funciona"
  elif ! own_session; then no "que $SUDO_USER esté en su propia sesión de SSH"
  elif [[ " $(id -nG "$SUDO_USER") " != *" sudo "* || "$(passwd -S "$SUDO_USER" 2> /dev/null | awk '{ print $2 }')" != P ]]; then no "que $SUDO_USER esté en el grupo sudo y tenga contraseña"
  elif [[ "$(sudo -n -l -U "$SUDO_USER" 2> /dev/null)" == *NOPASSWD* ]]; then no "que sudo le pida la contraseña a $SUDO_USER: ahora no se la pide"
  else ok "$SUDO_USER entra por SSH con su llave y usa sudo con su contraseña"; fi
  age=$(( ($(now) - $(cat "$DOOR/console-ok" 2> /dev/null || echo 0)) / 86400 ))
  if (( age <= CONSOLE_DAYS )); then ok "la consola del servidor se probó hace $age días"
  else no "probar la consola de Contabo (VNC): entra por ahí con tu usuario y escribe  sudo predigolctl root-door console-ok"; fi
  if deploying; then no "que termine el despliegue que está en marcha"; else ok "no hay ningún despliegue en marcha"; fi
  if ! list="$(ssh_ordered_keys)"; then no "poder leer todas las llaves de $KEYS"
  elif [[ -z "$list" ]]; then no "alguna llave con su propia orden en $KEYS: sin ella, los despliegues de GitHub se quedarían fuera"
  else ok "las llaves que solo ejecutan una orden siguen entrando: $(wc -l <<< "$list" | tr -d ' ') (los despliegues y las auditorías de GitHub)"; fi
  if ! list="$(shell_signins)"; then no "poder leer el diario de sshd: no se sabe quién entra como root"
  elif [[ -z "$list" ]]; then ok "nadie ha entrado como root con una llave de consola en $LOOK_BACK_HOURS horas"
  else
    times="$(awk '{ n += $1 } END { print n }' <<< "$list")"
    if [[ "${1:-}" == sessions-moved ]]; then ok "todavía entra alguien como root ($times veces en $LOOK_BACK_HOURS horas), y has dicho que lo sabe"
    else no "que nadie entre ya como root: $times veces en $LOOK_BACK_HOURS horas, y se quedaría fuera (--sessions-moved, si ya lo sabe)"; fi
  fi
  return "$missing"
}

keys_from() {  # an awk program: all of it or nothing, so that a full disk leaves the file as it was
  if awk "$@" "$KEYS" > "$KEYS.door" 2> /dev/null && [[ -s "$KEYS.door" ]]; then mv -f "$KEYS.door" "$KEYS"; else rm -f "$KEYS.door"; return 1; fi
}
put_back() {
  keys_from -v mark="$MARK" 'index($0, mark) == 1 { $0 = substr($0, length(mark) + 1) } { print }'
  rm -f "$DROPIN"
  systemctl try-reload-or-restart ssh      # "try": at boot sshd has not started yet (Ubuntu starts it with the first connection), and it will read what is there
}
disarm() {
  systemctl stop "$UNDO.timer" > /dev/null 2>&1 || true
  systemctl disable "$BOOT" > /dev/null 2>&1 || true
  rm -f "$R/etc/systemd/system/$BOOT" "$DOOR/pending"
  systemctl daemon-reload
}
baseline() { "$HERE/config-baseline.sh" > /dev/null || say "No se pudo anotar la configuración nueva: predigolctl config-baseline"; }   # the owner asked for this change

cmd_close() {
  local minutes=10 moved=""
  while (( $# )); do
    case "$1" in
      --minutes) [[ "${2:-}" =~ ^[1-9][0-9]?$ ]] && (( $2 >= 3 && $2 <= 60 )) || usage; minutes=$2; shift 2 ;;
      --sessions-moved) moved=sessions-moved; shift ;;
      *) usage ;;
    esac
  done
  [[ "$(state_is)" == open ]] || die "La entrada directa de root ya está cerrada: predigolctl root-door status"
  [[ -n "$(shell_keys)" ]] || die "Ninguna llave abre una consola de root: no hay nada que cerrar"
  say "Lo que tiene que cumplirse:"
  conditions "$moved" || die "No se cierra: falta lo de arriba. Nada ha cambiado"
  # the way back is ready BEFORE anything closes: by the clock, and at the next boot
  install -d -m 0700 "$DOOR"
  rm -f "$DOOR/closed-at"
  printf '%s\n' "$(( $(now) + minutes * 60 ))" > "$DOOR/pending"
  cat > "$R/etc/systemd/system/$BOOT" <<UNIT
[Unit]
Description=PrediGol: root's way in goes back to what it was when nobody confirmed that it closes (SEG-027)
ConditionPathExists=$DOOR/pending
Wants=network-online.target
After=network-online.target

[Service]
Type=oneshot
ExecStart=$HERE/root-door.sh open --auto

[Install]
WantedBy=multi-user.target
UNIT
  chmod 0644 "$R/etc/systemd/system/$BOOT"; systemctl daemon-reload
  if ! systemctl enable "$BOOT" > /dev/null 2>&1 ||
     ! systemd-run --quiet --collect --unit="$UNDO" --on-active="${minutes}m" -p Restart=on-failure -p RestartSec=20 "$HERE/root-door.sh" open --auto; then
    disarm; die "No se pudo dejar lista la vuelta atrás. Nada ha cambiado"
  fi
  trap 'trap - ERR; put_back || true; disarm; die "Algo falló a mitad: todo queda como estaba"' ERR
  cp -p "$KEYS" "$DOOR/authorized_keys.before"
  keys_from -v mark="$MARK" '/^[[:space:]]*(#|$)/ || /command=/ { print; next } { print mark $0 }'
  printf '# SEG-027, written by `predigolctl root-door close`: root only with a key that runs one order. 05: in sshd the first word wins\nPermitRootLogin forced-commands-only\n' > "$DROPIN"
  chmod 0644 "$DROPIN"
  sshd -t
  systemctl reload ssh
  [[ "$(sshd_root)" == forced-commands-only && -z "$(shell_keys)" ]]
  now > "$DOOR/closed-at"
  trap - ERR
  baseline
  LOUD=1 notify "Se cerró la entrada directa de administrador al servidor. Confírmalo desde otra ventana en $minutes minutos: si no, vuelve sola a como estaba."$'\n'"Lo pidió $SUDO_USER"
  say "Cerrada. SIN CERRAR ESTA VENTANA, abre otra, entra con tu usuario y escribe:  sudo predigolctl root-door confirm"
  say "Hay hasta las $(clock "$(cat "$DOOR/pending")") (hora de Colombia). Si no llega, todo vuelve solo a como estaba."
}

cmd_confirm() {
  [[ "$(state_is)" == pending ]] || die "No hay ningún cierre esperando confirmación"
  own_session || die "La confirmación se escribe con sudo desde una sesión de SSH de tu usuario"
  (( SINCE > $(cat "$DOOR/closed-at" 2> /dev/null || echo 9999999999) )) || die "Esta conexión ya estaba abierta antes de cerrar: no prueba que se pueda volver a entrar. Abre otra ventana y confirma desde ella"
  disarm; baseline
  notify "Confirmado: la entrada directa de administrador al servidor queda cerrada."$'\n'"Lo confirmó $SUDO_USER"
  say "Confirmado: root solo entra con las llaves que ejecutan una única orden. Para volver atrás:  sudo predigolctl root-door open"
}

cmd_open() {  # [--auto]: the timer and the boot
  local how="Lo pidió ${SUDO_USER:-root}"
  if [[ "${1:-}" == --auto ]]; then
    [[ -e "$DOOR/pending" ]] || return 0      # confirmed, or opened by hand: nothing to undo
    how="Nadie confirmó el cierre a tiempo"
  elif [[ "$(state_is)" == open && ! -e "$DOOR/pending" ]]; then die "La entrada directa de root está abierta: no hay nada que deshacer"; fi
  put_back; disarm; baseline
  LOUD=1 notify "La entrada directa de administrador al servidor vuelve a estar abierta, como antes."$'\n'"$how"
  say "Abierta: las llaves y sshd, como estaban"
}

cmd_console_ok() {
  local where
  where="$(tty 2> /dev/null || true)"
  [[ "$where" =~ ^/dev/(tty[0-9]+|ttyS[0-9]+|console)$ ]] || die "Esto se escribe en la consola del servidor (la VNC de Contabo) y no por SSH: es justo lo que se quiere probar"
  install -d -m 0700 "$DOOR"; now > "$DOOR/console-ok"
  say "Anotado: la consola funciona"
}

cmd_user() {  # NAME KEY.pub
  local name="${1:-}" file="${2:-}" line print mine home
  [[ $# -eq 2 ]] || usage
  [[ "$name" =~ ^[a-z][a-z0-9_-]{1,30}$ && "$name" != root && "$name" != ubuntu && "$name" != predigol* ]] || die "Ese nombre no sirve: minúsculas, números y guiones, y no uno del sistema"
  if id "$name" > /dev/null 2>&1; then (( $(id -u "$name") >= 1000 )) || die "$name es un usuario del sistema"; fi
  [[ -r "$file" && "$(grep -cvE '^[[:space:]]*(#|$)' "$file")" == 1 ]] || die "$file tiene que ser una sola llave pública"
  line="$(grep -vE '^[[:space:]]*(#|$)' "$file" | tr -d '\r')"
  [[ "$line" =~ ^(ssh-ed25519|sk-ssh-ed25519@openssh.com)[[:space:]]+[A-Za-z0-9+/=]+([[:space:]]+[A-Za-z0-9@._-]+)?$ ]] \
    || die "$file no es una llave PÚBLICA ed25519 en una línea y sin opciones (la privada no sale nunca del computador que la hizo)"
  print="$(ssh-keygen -lf /dev/stdin <<< "$line" 2> /dev/null | awk '{ print $2 }')"
  [[ -n "$print" ]] || die "ssh-keygen no entiende $file"
  while IFS= read -r mine; do
    [[ "$(ssh-keygen -lf /dev/stdin <<< "$mine" 2> /dev/null | awk '{ print $2 }')" != "$print" ]] || die "Esa llave ya abre root y la usan otros: tu usuario necesita una suya, con contraseña"
  done < <(grep -hvE '^[[:space:]]*(#|$)' "$KEYS" 2> /dev/null || true)
  id "$name" > /dev/null 2>&1 || useradd --create-home --shell /bin/bash --comment "PrediGol, administration" "$name" || die "useradd falló"
  usermod -aG sudo "$name"
  home="$R$(getent passwd "$name" | cut -d: -f6)"
  install -d -m 0700 -o "$name" -g "$name" "$home/.ssh"
  printf '%s\n' "$line" > "$home/.ssh/authorized_keys.new"
  chown "$name:$name" "$home/.ssh/authorized_keys.new"; chmod 0600 "$home/.ssh/authorized_keys.new"; mv -f "$home/.ssh/authorized_keys.new" "$home/.ssh/authorized_keys"
  # sudo forgets the password after five minutes; the file is looked at before it is put, because a broken one would leave sudo without use
  printf 'Defaults:%s timestamp_timeout=5\n' "$name" > "$R/etc/predigol-sudo.new"
  visudo -cqf "$R/etc/predigol-sudo.new" || { rm -f "$R/etc/predigol-sudo.new"; die "sudo no acepta la configuración nueva: no se puso"; }
  chmod 0440 "$R/etc/predigol-sudo.new"; mv -f "$R/etc/predigol-sudo.new" "$R/etc/sudoers.d/predigol-$name"
  say "El usuario $name entra con la llave ${print:0:19}… y está en el grupo sudo"
  if [[ "$(passwd -S "$name" 2> /dev/null | awk '{ print $2 }')" != P ]]; then
    if [[ ! -t 0 && -z "$R" ]]; then say "Le falta la contraseña de sudo. En una terminal:  passwd $name"; return 0; fi
    say "Escribe la contraseña que te pedirá sudo (larga, y guardada en tu gestor):"
    passwd "$name" || die "Sigue sin contraseña:  passwd $name"
  fi
  say "Listo. Prueba en otra ventana que entras con $name y que  sudo -v  te pide esa contraseña"
}

cmd_status() {
  local list n key net
  case "$(state_is)" in
    open) say "La entrada directa de root está ABIERTA: $(shell_keys | grep -c . || true) llave(s) abren una consola de administrador" ;;
    pending) say "La entrada directa de root está cerrada y ESPERA LA CONFIRMACIÓN: se abre sola a las $(clock "$(cat "$DOOR/pending")") (hora de Colombia)" ;;
    closed) say "La entrada directa de root está CERRADA: solo entran las llaves que ejecutan una única orden" ;;
  esac
  say "sshd: permitrootlogin $(sshd_root)"
  if list="$(shell_signins)" && [[ -n "$list" ]]; then
    while read -r n key net; do say "Entró como root en $LOOK_BACK_HOURS horas: $n veces con la llave ${key:0:19}…, la última desde $net"; done <<< "$list"
  fi
  [[ "$(state_is)" != open ]] || { say "Para cerrarla:"; conditions || true; }
}

[[ $EUID -eq 0 || -n "$R" ]] || { echo "con sudo" >&2; exit 2; }
order="${1:-}"; (( ! $# )) || shift
case "$order" in
  status) cmd_status ;;
  user | console-ok | close | confirm | open)
    # one at a time; the one that opens waits for its turn, because nobody would try it again
    exec 8> "$STATE/root-door.lock"
    flock -w "$([[ "$order" == open ]] && echo 300 || echo 1)" 8 || die "Hay otra orden de root-door en marcha"
    "cmd_${order//-/_}" "$@" ;;
  *) usage ;;
esac
