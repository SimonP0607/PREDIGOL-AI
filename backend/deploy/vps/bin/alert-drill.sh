#!/usr/bin/env bash
# A drill of the alerts (security plan S3.5, docs/owner/SIMULACROS_AVISOS.md): the message of one alert, sent to the owner's phone through the very channel and the very
# state machine every alert uses, WITHOUT the alert being true. Run by the session during the drills; the owner only looks at his phone.
#
#   bin/alert-drill.sh --list                          every alert it can send, with its severity and its text, and the record that --all sends
#   bin/alert-drill.sh KEY [SEV] [options]             one alert: the opening message and, after --hold seconds, the "Resuelto" one
#   bin/alert-drill.sh --all [options]                 the record: the opening message of each alert in it, one every --pause seconds, each on its own (no recovery messages)
#   bin/alert-drill.sh --healthchecks NAME [options]   the /fail ping of one Healthchecks check and, after --hold seconds, the ping that recovers it
#   bin/alert-drill.sh --evidence                      what was sent so far (state/drills.jsonl), as the rows of the drill record
#     options: --hold SECONDS (default 20) | --reminder (SEV1 only: also the reminder of a SEV1 that stays open) | --open-only (the opening message alone, no recovery one) |
#              --pause SECONDS (--all only, default 3: Telegram takes about 20 messages a minute from one bot into one chat) | --dry-run (print, send nothing, write nothing)
#     KEY is a key of the table below (--list); SEV picks one of its severities, the most severe one by default.
#     NAME is one of health backup restore-test raw-sync pitr pitr-test maint (the HC_PING_* variables of predigol.env); its URL is never printed.
#
# It runs on a scratch state directory: state/alerts.json and state/incidents.jsonl are never touched (no incident is opened in the real register, and the INC number in
# the message comes from a scratch counter that starts at 900), and no check runs. Every message starts with "SIMULACRO". What it proves is what only production can
# prove - the message reaches the owner's phone with its severity and its words, and the open / remind / recover cycle works through the real bot. That the REAL check
# raises the alert is proven on Staging v2, with the real stack (the table of docs/owner/SIMULACROS_AVISOS.md says how, alert by alert).
# Every message it sends is a line of state/drills.jsonl, with the UTC time of the trigger and the stages Telegram took (--evidence prints them as the rows of the drill record).
# Exit 0 every message was taken (the Healthchecks pings were answered) | 1 one was not | 2 usage, an alert it does not know, or no channel is configured.
set -Eeuo pipefail
# shellcheck source=bin/lib.sh
. "$(dirname "$0")/lib.sh"
# shellcheck source=bin/alerts_lib.sh
. "$(dirname "$0")/alerts_lib.sh"

# One line per (key, severity) that the scripts can raise, with the text they would send and sample values in place of the counts. tests/unit/test_owner_simulacros_doc.py
# keeps this table in step with the alert_set calls of healthcheck.sh, alerts_checks.sh, security-alerts.sh (and its ssh and bots parts) and incident-dump.sh: a key or a severity that the scripts
# raise and this table lacks, or a text that the scripts would not send, fails that test. "<nombre>" and "{nombre}" are the five services.
drill_table() {
  cat << 'TABLE'
admin.denied|SEV2|34 intentos de abrir tus páginas de administrador en 10 minutos, y ninguno entró
api.login|SEV1|la página deja pasar a quien no ha iniciado sesión
api.login|SEV3|no se pudo comprobar que la página pide iniciar sesión
auth.bruteforce|SEV2|34 intentos fallidos de entrar a cuentas en 5 minutos
auth.locked|SEV3|2 cuentas quedaron en espera por fallar la contraseña en la última hora (id 0,0)
auth.newdevice|SEV2|entraron a una cuenta de administrador desde un navegador nuevo (id 0). Si no fuiste tú, díselo a Seguridad ahora.
auth.privileged|SEV1|cambiaron el rol, la contraseña, el segundo paso, el correo o el Telegram de una cuenta, y no fue desde la tuya (id 0)
auth.privileged|SEV2|desde tu cuenta cambiaron el rol, la contraseña, el segundo paso, el correo o el Telegram de una cuenta (id 0). Si no fuiste tú, díselo a Seguridad ahora.
backup.local|SEV2|la última copia de seguridad del servidor tiene más de un día
backup.locks|SEV1|las copias de fuera del servidor se podrían borrar: su candado no respondió bien
backup.locks|SEV3|hace 12 días que no se comprueba el candado de las copias de fuera del servidor
backup.offsite|SEV1|la última copia de seguridad fuera del servidor tiene más de 3 días
backup.offsite|SEV2|la última copia de seguridad fuera del servidor tiene 30 horas
backup.offsite|SEV3|todavía no hay ninguna copia de seguridad comprobada fuera del servidor
bot.deaf|SEV2|lo que los lectores escriben al bot no llega a la página (12 sin entregar)
bot.owner|SEV1|alguien más tiene la clave del bot de tus avisos: no abras enlaces ni hagas lo que te pida. Cámbiala en @BotFather (/revoke) y díselo a Seguridad ahora.
bot.readers|SEV1|alguien más tiene la clave del bot de los lectores y puede leer lo que le escriben. Cámbiala en @BotFather (/revoke) y díselo a Seguridad ahora.
config.drift|SEV2|alguien cambió ajustes del servidor a mano: Caddyfile
db.connections|SEV2|la base de datos está muy ocupada: usa el 85 % de sus conexiones
disk.forecast|SEV2|a este ritmo, el disco del servidor llega al 90 % en unos 9 días (crece 4600 MB al día)
disk.usage|SEV1|el disco del servidor está casi lleno: queda el 9 %
disk.usage|SEV2|el disco del servidor va por el 83 %
group.admin|SEV2|el grupo de Telegram tiene 1 administrador nuevo. Si no fue cosa tuya, quita a quien no conozcas y díselo a Seguridad ahora.
group.bot|SEV3|el bot de los lectores puede nombrar administradores en el grupo, y no lo necesita. Quítaselo en el grupo: toca su nombre, Editar, Administradores, el bot, y apaga «Añadir administradores».
host.resources|SEV2|el servidor va lento: su proveedor le quita el 22 % del procesador desde hace 15 minutos
host.restarted|SEV1|el servidor se reinició hoy a las 4:36 p. m. y algo no volvió bien
host.restarted|SEV2|el servidor se reinició hoy a las 4:36 p. m. y todo volvió bien. Si no estaba previsto, díselo a Seguridad.
incidents.dump|SEV3|3 anotaciones del registro de avisos no se pudieron guardar en la base; siguen escritas en el servidor
ingest.live|SEV2|hay 3 partidos en juego y los marcadores llevan 14 minutos sin actualizarse
ingest.runs|SEV2|fallaron 25 descargas de datos en la última hora
picks.review|SEV3|2 picks esperan que alguien revise su resultado, de 1 partido
picks.unsettled|SEV2|3 picks siguen sin resultado, de 2 partidos que ya acabaron (el más antiguo espera 25 horas)
pitr.backup|SEV2|la copia continua lleva más de un día sin renovarse
pitr.test|SEV2|la copia continua no pasó su última revisión
pitr.wal|SEV1|la copia continua está fallando: si algo se rompe ahora, se pierde lo que pase desde este momento
pitr.wal|SEV3|la copia continua no está puesta: solo se puede volver a la última copia diaria
provider.quota|SEV2|ya se gastó el 93 % de las consultas de hoy a API-Football
provider.subscription|SEV1|tu plan de API-Football venció o no está activo (terminaba el 29 de noviembre a las 4:45 p. m.): la página casi no recibe datos nuevos. Renuévalo en su panel.
provider.subscription|SEV2|tu plan de API-Football vence el 29 de noviembre a las 4:45 p. m. Renuévalo en su panel.
raw.full|SEV2|hace 6 días que no se repasa entera la copia de fuera del servidor de los datos de los partidos
raw.sync|SEV2|hace 14 horas que no se copian fuera del servidor los datos de los partidos
restore.test|SEV2|la última copia de seguridad no pasó su prueba
ssh.login|SEV1|entraron al servidor desde una red nueva (45.12.x.x) a las 10:14 p. m. Si acabas de encender una VPN o cambiaste de internet, eres tú. Si no, Guía 5.
svc.<nombre>|SEV1|una pieza del servidor dejó de funcionar: {nombre} (parado)
svc.<nombre>.loop|SEV1|una pieza del servidor se ha reiniciado 4 veces en 12 minutos: {nombre}
tls.origin|SEV1|el certificado de la página caduca en 5 días, y sin él los navegadores no dejan entrar
tls.origin|SEV2|el certificado de la página caduca en 15 días y no se ha renovado solo
web.degraded|SEV2|la página funciona, pero algo por dentro no va bien
web.errors5xx|SEV2|la página dio 31 errores en 5 minutos
web.health|SEV1|la página no responde
web.login|SEV1|la pantalla para iniciar sesión no carga
worker.heartbeat|SEV1|los partidos dejaron de actualizarse; ya reinicié la pieza que los trae
TABLE
}
SERVICES=(postgres api worker web caddy)
HC_NAMES=(health backup restore-test raw-sync pitr pitr-test maint)
# The record of the drill: what --all sends, in this order. One line of the table per alert of the plan's catalogue, at the severity the catalogue gives it (an alert with
# two severities is here at both when the catalogue names both); a service stands for the five. docs/owner/SIMULACROS_AVISOS.md marks these rows with a dot, and
# tests/unit/test_owner_simulacros_doc.py keeps the two in step. The rows left out are the other severities of an alert: bin/alert-drill.sh KEY SEV sends any of them.
RECORD=(
  admin.denied:SEV2 api.login:SEV1 auth.bruteforce:SEV2 auth.locked:SEV3 auth.newdevice:SEV2 auth.privileged:SEV1 auth.privileged:SEV2
  backup.local:SEV2 backup.locks:SEV1 backup.offsite:SEV2 bot.deaf:SEV2 bot.owner:SEV1 bot.readers:SEV1 config.drift:SEV2 db.connections:SEV2 disk.forecast:SEV2 disk.usage:SEV1 disk.usage:SEV2
  group.admin:SEV2 group.bot:SEV3 host.resources:SEV2 host.restarted:SEV2 incidents.dump:SEV3 ingest.live:SEV2 ingest.runs:SEV2 picks.review:SEV3 picks.unsettled:SEV2 pitr.backup:SEV2 pitr.test:SEV2
  pitr.wal:SEV1 provider.quota:SEV2 provider.subscription:SEV2 raw.full:SEV2 raw.sync:SEV2 restore.test:SEV2 ssh.login:SEV1 svc.api:SEV1 svc.api.loop:SEV1
  tls.origin:SEV2 web.degraded:SEV2 web.errors5xx:SEV2 web.health:SEV1 web.login:SEV1 worker.heartbeat:SEV1
)

expanded_table() {  # the table with "<nombre>" turned into each of the five services
  local key sev text svc
  while IFS='|' read -r key sev text; do
    [[ -n "$key" ]] || continue
    if [[ "$key" == *'<nombre>'* ]]; then
      for svc in "${SERVICES[@]}"; do printf '%s|%s|%s\n' "${key//<nombre>/$svc}" "$sev" "${text//\{nombre\}/$svc}"; done
    else
      printf '%s|%s|%s\n' "$key" "$sev" "$text"
    fi
  done < <(drill_table)
}

usage() { sed -n '2,/^set -/{/^set -/!p}' "$0" | sed 's/^# \{0,1\}//'; }
die_usage() { echo "alert-drill: $*" >&2; echo "alert-drill: bin/alert-drill.sh --list shows what it can send; --help the options" >&2; exit 2; }

MODE=drill KEY="" SEV="" HOLD="" PAUSE="" REMINDER=0 OPENONLY=0 DRY=0 HCNAME=""
setmode() { [[ "$MODE" == drill ]] || die_usage "--list, --evidence, --all and --healthchecks are four different things: one at a time"; MODE=$1; }
while (( $# )); do
  case "$1" in
    --list) setmode list ;;
    --evidence) setmode evidence ;;
    --all) setmode all ;;
    --healthchecks) [[ $# -ge 2 ]] || die_usage "--healthchecks needs the name of a check (${HC_NAMES[*]})"; setmode hc; HCNAME=$2; shift ;;
    --hold) [[ $# -ge 2 ]] || die_usage "--hold needs a number of seconds"; HOLD=$2; shift ;;
    --pause) [[ $# -ge 2 ]] || die_usage "--pause needs a number of seconds"; PAUSE=$2; shift ;;
    --reminder) REMINDER=1 ;;
    --open-only) OPENONLY=1 ;;
    --dry-run) DRY=1 ;;
    -h | --help) usage; exit 0 ;;
    SEV[123]) SEV=$1 ;;
    -*) die_usage "unknown option $1" ;;
    *) [[ -z "$KEY" ]] || die_usage "one alert at a time ($KEY and $1)"; KEY=$1 ;;
  esac
  shift
done
seconds() {  # <option> <value> <largest>: a whole number of seconds
  [[ "$2" =~ ^[0-9]{1,4}$ ]] && (( 10#$2 <= $3 )) || die_usage "$1 is a number of seconds, 0 to $3"
}
[[ -z "$HOLD" ]] || seconds --hold "$HOLD" 600
[[ -z "$PAUSE" ]] || seconds --pause "$PAUSE" 60
# which options go with which mode: a combination that means nothing is a mistake the session should hear about before anything is sent
if [[ "$MODE" == all ]]; then
  [[ -z "$KEY$SEV$HOLD" ]] && (( ! REMINDER && ! OPENONLY )) \
    || die_usage "--all sends the opening message of every alert of the record: it takes no alert, no severity, no --hold, no --reminder and no --open-only (only --pause and --dry-run)"
else
  [[ -z "$PAUSE" ]] || die_usage "--pause is for --all (the pause between its messages)"
fi
if (( OPENONLY )); then
  (( ! REMINDER )) || die_usage "--open-only and --reminder together: the reminder comes after the opening message and before the recovery one"
  [[ "$MODE" != hc ]] || die_usage "--open-only is for the alerts of the table: a Healthchecks check must always be recovered after its /fail"
fi
HOLD=$((10#${HOLD:-20})) PAUSE=$((10#${PAUSE:-3}))

# --- what was sent so far ------------------------------------------------------------------------------------------------------------------------
if [[ "$MODE" == evidence ]]; then
  if [[ ! -s "$STATE/drills.jsonl" ]]; then echo "alert-drill: nothing was sent yet ($STATE/drills.jsonl does not exist)"; exit 0; fi
  echo "| Disparo (UTC) | Qué | Clave o check | Gravedad | Mensajes | Canal | Resultado |"
  echo "|---|---|---|---|---|---|---|"
  jq -r 'def es($m): $m[.] // .;
    ({open: "apertura", remind: "recordatorio", close: "resuelto", fail: "/fail", up: "recuperación"}) as $stage
    | ({alert: "aviso", healthchecks: "Healthchecks"}) as $kind
    | ({server: "bot del servidor", app: "bot de la aplicación", healthchecks: "Healthchecks", none: "ninguno"}) as $channel
    | "| \(.at) | \(.kind | es($kind)) | \(.key // .name) | \(.severity // "-") | \((.sent // []) | if length == 0 then "-" else map(es($stage)) | join(" + ") end) | \(.channel | es($channel)) | \(if .ok then "enviado" else "FALLÓ: " + (.failed // "?") end) |"' "$STATE/drills.jsonl"
  exit 0
fi

# --- what it can send ----------------------------------------------------------------------------------------------------------------------------
if [[ "$MODE" == list ]]; then
  printf '%-24s %-5s %s\n' KEY SEV TEXT
  while IFS='|' read -r key sev text; do printf '%-24s %-5s %s\n' "$key" "$sev" "$text"; done < <(expanded_table)
  echo
  echo "Healthchecks checks (--healthchecks NAME): ${HC_NAMES[*]}"
  echo
  echo "The record (--all sends the opening message of each, in this order, one every --pause seconds): ${#RECORD[@]} messages"
  for entry in "${RECORD[@]}"; do printf '  %s %s\n' "${entry%%:*}" "${entry##*:}"; done
  exit 0
fi

# --- the channel ---------------------------------------------------------------------------------------------------------------------------------
# (A Healthchecks drill needs no bot of ours: Healthchecks tells the phone through its own Telegram integration.)
CHANNEL="$(alert_channel)"
if [[ "$MODE" == drill || "$MODE" == all ]] && (( ! DRY )) && [[ -z "$CHANNEL" ]]; then
  log "alert-drill: no channel is configured. PREDIGOL_ALERT_BOT_TOKEN and PREDIGOL_ALERT_CHAT_ID (predigol.env) need a value each, both of them (bin/alert-test.sh says the same)"
  exit 2
fi
case "$CHANNEL" in
  server) via="the server's alert bot (PREDIGOL_ALERT_* in predigol.env)" ;;
  app) via="the application's bot (FBI_TELEGRAM_* in app.env)" ;;
  *) via="nobody (dry run)"; [[ "$MODE" != drill && "$MODE" != all ]] || log "alert-drill: dry run, and no channel is configured: a real run would stop here with exit 2 (bin/alert-test.sh checks the channel)" ;;
esac
REAL_STATE=$STATE
SENT=""   # the stages that Telegram (or Healthchecks) took so far in the drill under way, separated by spaces: open remind close | fail up
evidence() {  # <kind: alert|healthchecks> <key-or-name> <severity> <ok true|false> <what failed, or empty>
  (( DRY )) && return 0
  local channel=${CHANNEL:-none}
  [[ "$1" != healthchecks ]] || channel=healthchecks
  jq -cn --arg at "$T0" --arg kind "$1" --arg key "$2" --arg sev "$3" --arg channel "$channel" --arg sent "$SENT" --argjson ok "$4" --arg failed "$5" \
    '{at: $at, kind: $kind} + (if $kind == "alert" then {key: $key} else {name: $key} end) + (if $sev == "" then {} else {severity: $sev} end)
      + {channel: $channel, sent: ($sent | split(" ") | map(select(. != ""))), ok: $ok} + (if $failed == "" then {} else {failed: $failed} end)' \
    >> "$REAL_STATE/drills.jsonl"
}
refused() {  # what the owner is told when Telegram or Healthchecks said no
  log "alert-drill: $1 was NOT taken (through $via). For Telegram, 401 or 404 above = the token is wrong or was revoked; 400 or 403 = the bot may not write to that chat. bin/alert-test.sh checks the channel alone"
}

# --- a Healthchecks check ------------------------------------------------------------------------------------------------------------------------
if [[ "$MODE" == hc ]]; then
  [[ " ${HC_NAMES[*]} " == *" $HCNAME "* ]] || die_usage "'$HCNAME' is not a check (${HC_NAMES[*]})"
  var="HC_PING_${HCNAME^^}"; var="${var//-/_}"
  url="${!var:-}"
  [[ -n "$url" ]] || { log "alert-drill: $var is empty in predigol.env: that check is not configured yet"; exit 2; }
  if (( DRY )); then echo "WOULD PING: $var /fail, then after $HOLD s the ping that recovers it"; exit 0; fi
  # as ping_hc (lib.sh) does it: the URL is a secret, so it travels on stdin, and stderr is dropped because curl may name it
  ping_one() { printf 'url = "%s"\n' "${url}${1:+/$1}" | curl -fsS -m 10 --retry 3 -o /dev/null -K - 2> /dev/null; }
  T0="$(date -u +%FT%TZ)"
  failed=""
  if ping_one fail; then
    SENT="fail"
    log "alert-drill: the /fail ping of '$HCNAME' was answered at $(date -u +%H:%M:%S) UTC. Healthchecks tells the phone through its own Telegram integration: note the time it arrives"
  else
    failed="the /fail ping"
  fi
  [[ -n "$failed" ]] || sleep "$HOLD"   # if the /fail never arrived there is nothing to wait for: the recovery ping still goes, so no check is left failed
  if ping_one; then
    SENT+="${SENT:+ }up"
    log "alert-drill: the ping that recovers '$HCNAME' was answered at $(date -u +%H:%M:%S) UTC"
  else
    failed+="${failed:+ and }the recovery ping"
  fi
  if [[ -z "$failed" ]]; then
    evidence healthchecks "$HCNAME" "" true ""
    log "alert-drill: done. The record of this drill is in $REAL_STATE/drills.jsonl (bin/alert-drill.sh --evidence)"
    exit 0
  fi
  evidence healthchecks "$HCNAME" "" false "$failed"
  log "alert-drill: Healthchecks did not answer $failed of '$HCNAME': is the URL in $var the check's ping URL, without /start or /fail? (it is not printed here: it is a secret)"
  exit 1
fi

# --- the alerts of the table ---------------------------------------------------------------------------------------------------------------------
resolve() {  # <key> [severity] -> ROW, "key|SEV|text": the row of that severity, or the most severe one of the key when none is given
  local rows
  rows="$(expanded_table | awk -F'|' -v k="$1" '$1 == k')"
  if [[ -z "$rows" ]]; then
    echo "alert-drill: '$1' is not an alert the scripts raise. They are:" >&2
    expanded_table | cut -d'|' -f1 | sort -u | tr '\n' ' ' >&2; echo >&2
    exit 2
  fi
  if [[ -n "${2:-}" ]]; then
    ROW="$(awk -F'|' -v s="$2" '$2 == s' <<< "$rows")"
    [[ -n "$ROW" ]] || die_usage "$1 is never raised at $2; it is raised at: $(cut -d'|' -f2 <<< "$rows" | sort | tr '\n' ' ')"
  else
    ROW="$(sort -t'|' -k2,2 <<< "$rows" | head -n 1)"
  fi
}
if [[ "$MODE" == drill ]]; then
  [[ -n "$KEY" ]] || die_usage "which alert? (--list shows them, --all sends the whole record)"
  resolve "$KEY" "$SEV"
  IFS='|' read -r key sev text <<< "$ROW"
  (( ! REMINDER )) || [[ "$sev" == SEV1 ]] || die_usage "--reminder is for a SEV1 (the others are never repeated); $key at $sev is not"
fi

# The scratch state: alerts_lib.sh reads and writes $STATE, so the real register and the open alerts stay as they are.
SCRATCH="$(mktemp -d)"
trap 'rm -rf "$SCRATCH"' EXIT
STATE="$SCRATCH"
REFUSED=0 FAILED=0 QUIET=0 TOLD=0 T0=""
_alert_send() {   # what alerts_lib.sh calls to speak: every message is a drill, the text goes to the log (it has no secret), and Telegram's answer decides the exit code
  local rc=0 line="SIMULACRO · ${3//$'\n'/ · }"
  TOLD=1
  if (( DRY )); then echo "WOULD SEND: $line"; return 0; fi
  LOUD=1 notify_ok "SIMULACRO · $3" || rc=$?   # whoever drills is looking at the phone, whatever the hour is
  if (( rc == 0 )); then log "alert-drill: sent at $(date -u +%H:%M:%S) UTC: $line"; else REFUSED=1; fi
  return "$rc"
}
passed() {  # <stage> <what that pass sent>: the first message Telegram did not take ends that drill (FAILED) - nothing is left to clean, the scratch state goes with the script
  if (( REFUSED )); then refused "$2"; evidence alert "$key" "$sev" false "$2"; FAILED=1; return 0; fi
  if (( TOLD )); then SENT+="${SENT:+ }$1"; fi   # what happened once (somebody came in) has no message at its end
  TOLD=0
}

drill_one() {  # <key> <severity> <text> <number of the INC the messages carry, 901...> <full|reminder|open-only>: FAILED=1 when Telegram did not take a message
  local key=$1 sev=$2 text=$3 inc=$4 plan=$5
  rm -rf "${SCRATCH:?}"/*
  printf '%s %s\n' "$(date -u +%Y)" "$((inc - 1))" > "$STATE/incident.seq"
  REFUSED=0 FAILED=0 TOLD=0 SENT=""
  T0="$(date -u +%FT%TZ)"
  alerts_begin drill
  alert_set "$key" "$sev" "$text"
  alerts_end
  passed open "the opening message"
  (( ! FAILED )) || return 0
  (( DRY || QUIET )) || log "alert-drill: look at the phone: that message should be there, through $via. Note the time it arrives"
  if [[ "$plan" == reminder ]]; then
    sleep 1   # a reminder needs the alert to be at least ALERT_REMIND_SECS=1 old
    alerts_begin drill
    alert_set "$key" "$sev" "$text"
    ALERT_REMIND_SECS=1 alerts_end
    passed remind "the reminder of the SEV1 that stays open"
    (( ! FAILED )) || return 0
  fi
  if [[ "$plan" != open-only ]]; then
    (( DRY )) || sleep "$HOLD"
    alerts_begin drill
    alerts_end
    passed close "the recovery message"
    (( ! FAILED )) || return 0
  fi
  evidence alert "$key" "$sev" true ""
}

# --- the record: the opening message of each alert, one after the other -------------------------------------------------------------------------------
if [[ "$MODE" == all ]]; then
  total=${#RECORD[@]} n=0 streak=0 taken=0 bad=() QUIET=1
  for entry in "${RECORD[@]}"; do
    n=$((n + 1))
    resolve "${entry%%:*}" "${entry##*:}"
    IFS='|' read -r key sev text <<< "$ROW"
    echo "[$n/$total] $key $sev"
    drill_one "$key" "$sev" "$text" $((900 + n)) open-only
    if (( FAILED )); then
      bad+=("$key $sev"); streak=$((streak + 1))
      if (( streak >= 3 )); then log "alert-drill: --all: three in a row were refused: the channel is not working, so it stops here (bin/alert-test.sh checks it alone)"; break; fi
    else
      taken=$((taken + 1)); streak=0
    fi
    (( n == total || DRY )) || sleep "$PAUSE"
  done
  if (( DRY )); then log "alert-drill: --all: dry run, $total messages shown and none sent"; exit 0; fi
  summary="--all: $taken of $total opening messages taken"
  (( ${#bad[@]} == 0 )) || summary+="; NOT taken: $(IFS=,; echo "${bad[*]}")"
  (( n == total )) || summary+="; $((total - n)) more were not even tried"
  if (( taken == total )); then
    log "alert-drill: $summary. The record of this drill is in $REAL_STATE/drills.jsonl (bin/alert-drill.sh --evidence)"
    exit 0
  fi
  log "alert-drill: $summary"
  exit 1
fi

# --- one alert -------------------------------------------------------------------------------------------------------------------------------------
plan=full
(( ! REMINDER )) || plan=reminder
(( ! OPENONLY )) || plan=open-only
drill_one "$key" "$sev" "$text" 901 "$plan"
(( ! FAILED )) || exit 1
(( DRY )) || log "alert-drill: done. The record of this drill is in $REAL_STATE/drills.jsonl (bin/alert-drill.sh --evidence)"
