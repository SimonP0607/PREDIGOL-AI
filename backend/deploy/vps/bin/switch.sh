#!/usr/bin/env bash
# The switches of the application, changed without a console of root (SEG-034; S4, piece P6b). Only the ones of switches.conf, each with the words it may take there.
#
#   predigolctl switch list [NAME...]                     how each one is, the words it may take and where it goes back
#   predigolctl switch try NAME=VALUE...                  what `set` would change and whether it could be done now; changes nothing
#   predigolctl switch set NAME=VALUE... --why TEXT       change them, and put everything back if the services are not well afterwards
#   predigolctl switch off NAME[=VALUE]... --why TEXT     take them back AT ONCE: only to where switches.conf says, and then without waiting for a quiet server
#   predigolctl switch status                             the change that is being made, or how the last one ended
#   predigolctl switch log [N]                            the last changes: when, what, why and how they ended
#   predigolctl switch key on KEY.pub | off | status      the key of the sessions, whose only order is bin/predigol-switch: these orders, without this last one, `task` and `lab`
#   predigolctl secret list | set NAME                    a key that a provider gives (secrets.conf): the new one is typed here without being seen, or comes on stdin
#
# WHAT A CHANGE IS. The words in app.env, the services that read them (api, worker, messenger: if any other would move, nothing is done) started again with the version
# that runs, and a look at them: healthy, still the same a minute later, and with the words inside. If they are not, the file goes back to what it was and they start again.
# It stays written: what, why and how it ended. And the owner is told (Telegram) of what a reader sees, of the money and of what was not well: --why is the sentence he reads.
# A KEY (SEG-038) is changed in the same way, by the owner and never by the sessions: their door does not offer it. Its provider is asked first whether it takes the new one. It is
# never an argument, nor printed, nor told: it goes through memory (/run) to app.env, and what is looked at inside the services is that it is the same.
#
# WHO WAITS FOR WHOM. `set` is not done while a release goes on, and waits for a server where nobody is in the middle of a long write, as a release does. `off` waits only for the
# minutes in which a release changes the services themselves; and a release that arrives at that point while a switch is being changed waits for it (lib.sh, exclusive).
# The change runs in a unit of its own, so it goes on if the connection falls. The copy of app.env it could go back to lives in memory (/run) and goes with the change.
# Exit: 0 done (or it was already so), 1 refused and nothing changed, 2 usage, 3 it was not well and everything was put back, 4 done, with something to look at,
# 5 still going when this connection stopped waiting.
set -Eeuo pipefail
HERE="$(dirname "$(readlink -f "$0")")"
# shellcheck source=bin/lib.sh
. "$HERE/lib.sh"
umask 077

LIST="${SWITCH_LIST:-$KIT/switches.conf}"
SECRETS="$KIT/secrets.conf"
SETTINGS="$PREDIGOL_APP_ENV_FILE"
RELEASES="${RELEASES:-/root/releases}"
R="${SWITCH_ROOT:-}"                     # tests: a folder in the place of /
KEEP="$R/run/predigol-switch"            # memory: the settings as they were, while a change is not over
DIR="$STATE/switch"                      # last.log and last.json: the change that is being made, or the last one
LEDGER="$STATE/switches.jsonl"
UNIT=predigol-switch
READERS=" api worker messenger "
WAIT="${SWITCH_WAIT:-150}"               # how long a connection stays with a change
QUIET_TRIES="${SWITCH_QUIET_TRIES:-20}"
SETTLE="${SWITCH_SETTLE:-60}"            # after they are healthy, how long they must stay so; `off` looks for a quarter of it
HEALTHY_SECS="${SWITCH_HEALTHY:-240}"
KEYS="$R/root/.ssh/authorized_keys"
GATE=/usr/local/sbin/predigol-switch
export QUIET_GAP="${QUIET_GAP:-60}"

usage() { sed -n '4,12p' "$0" | sed 's/^# \{0,1\}//' >&2; exit 2; }
say() { printf '%s\n' "$*"; }
die() { say "$*"; exit 1; }
words() { "$HERE/switch-words" "$1" "$LIST" "$SETTINGS" "${@:2}"; }
# compose, with the settings as they are now on the disk and not as they were when this began
fresh() { env -i HOME=/root PATH="$PATH" PREDIGOL_ENV_FILE="$PREDIGOL_ENV_FILE" PREDIGOL_APP_ENV_FILE="$SETTINGS" bash -c '. "$1/bin/lib.sh"; shift; compose "$@"' _ "$KIT" "$@"; }
hashes() { fresh config --hash '*' 2> /dev/null | sort; }

# What moves, in words: "FBI_X: off -> on"
told() { awk -F'\t' '{ printf "%s%s: %s -> %s", (NR > 1 ? ", " : ""), $1, ($2 == "absent" ? "(no estaba)" : $2 == "(una clave)" ? "la de antes" : $2 ~ /^\(/ ? "(otro valor)" : $2), $3 }' <<< "$1"; }

# What the owner reads of a change (OPS-039). The reason is the news, in the words of whoever decided it, and the names go under it. One that begins or ends measuring
# in the shadow changes nothing that a reader sees: he is not told, and `switch log` keeps it.
news() {
  local name from to list back title="" under="" whose
  if [[ "$HOW" == secret ]]; then
    name="$(cut -f1 <<< "$MOVES")"
    case "$name" in
      FBI_APIFOOTBALL_KEY) whose="de API-Football" ;; FBI_THEODDSAPI_KEY) whose="de The Odds API" ;; EXA_API_KEY) whose="de Exa" ;; FBI_RESEND_API_KEY) whose="de Resend, la de los correos," ;;
      FBI_AI_KEY_ANTHROPIC) whose="de Claude" ;; FBI_AI_KEY_ANTHROPIC_LAB) whose="de Claude para las pruebas" ;;
      FBI_TELEGRAM_BOT_TOKEN) whose="de tu bot de avisos" ;; FBI_TELEGRAM_READERS_TOKEN) whose="del bot de los lectores" ;; *) whose="de $name" ;;
    esac
    printf 'La clave nueva %s ya funciona. Desactiva la anterior.\n%s' "$whose" "$name"
    return 0
  fi
  while IFS=$'\t' read -r name from to; do
    [[ -n "$name" ]] || continue
    read -r _ list back _ < <(awk -v n="$name" '$1 == n' "$LIST") || true
    [[ "$from" != absent ]] || from="${back%%,*}"
    if [[ "$list" == *..* ]]; then [[ -n "$title" ]] || title=Cambiado
    elif [[ "$to" == shadow || "$to" == "${back%%,*}" ]]; then
      [[ "$from" != shadow && "$from" != "${back%%,*}" ]] || continue   # nobody saw it before, and nobody does now
      [[ "$title" == Encendido ]] || title=Apagado
    elif [[ ",$back," == *",$to,"* && ",$back,shadow," != *",$from,"* ]]; then [[ -n "$title" ]] || title=Cambiado   # on -> show: less than before, and not off
    else title=Encendido; fi
    under+=$'\n'"$name: $from → $to"
  done <<< "$MOVES"
  [[ -n "$title" ]] || return 0
  printf '%s: %s%s' "$title" "$(plain "$WHY")" "$under"
}
for_the_owner() { [[ ! "$1" =~ (^|[^[:alnum:]])([A-Z]{2,4}-[0-9]|#[0-9]|FBI_) && ! "${1,,}" =~ due(ñ|n)o ]]; }   # words he can read: without our codes, and without telling him what he said

# --- a release that goes on ---------------------------------------------------------------------------------------------------------------------------------
releasing() {  # the chain of a release, from its copy to its last check. (The follow-ups that come later only look.)
  [[ -n "$(systemctl list-units --plain --no-legend --state=active,activating,deactivating '*-chain.service' 2> /dev/null)" ]] || pgrep -f '(^|/)(chain|step_[a-z]+|deploy_with_retries|post_deploy_reads)\.sh' > /dev/null
}
moving() { pgrep -f '(^|/)(step_deploy|step_smoke|step_roles|step_verify|post_deploy_reads)\.sh' > /dev/null || deploying; }   # and the part of it in which the services change

# --- the change, in its unit ----------------------------------------------------------------------------------------------------------------------------------
STAGE=before MOVES="" HOW="" WHY="" BEGAN="" CHANGED=()
note() {  # result code: how it ended, for `status`, and for ever
  local line
  line="$(jq -nc --arg began "$BEGAN" --arg ended "$(date -u +%FT%TZ)" --arg how "$HOW" --arg why "$WHY" --arg moves "$MOVES" --arg result "$1" --argjson code "$2" \
    '{began: $began, ended: $ended, how: $how, why: $why, words: [$moves | split("\n")[] | select(. != "") | split("\t") | {name: .[0], from: .[1], to: .[2]}], result: $result, code: $code}')"
  printf '%s\n' "$line" > "$DIR/last.json"
  [[ "$1" == refused ]] || printf '%s\n' "$line" >> "$LEDGER"
}
starts() { docker inspect -f '{{.Name}} {{.State.Status}} {{.State.Restarting}} {{.State.StartedAt}} {{.RestartCount}}' "${CHANGED[@]/#/predigol-}" 2> /dev/null || true; }
healthy() {  # within so many seconds: the services that changed run, the API says it is well, and so does the front door
  local until=$(( $(date +%s) + $1 )) one good
  local -a door=(curl -fsS -m 10 --resolve "$PREDIGOL_DOMAIN:443:127.0.0.1")
  if uses_local_ca; then door+=(--cacert "$LOCAL_CA"); fi
  while :; do
    good=1
    for one in "${CHANGED[@]}"; do [[ "$(docker inspect -f '{{.State.Status}} {{.State.Restarting}}' "predigol-$one" 2> /dev/null)" == "running false" ]] || good=0; done
    [[ "$(docker inspect -f '{{.State.Health.Status}}' predigol-api 2> /dev/null)" == healthy ]] || good=0
    if (( good )) && "${door[@]}" "https://$PREDIGOL_DOMAIN/health" 2> /dev/null | jq -e '.status == "ok" or .status == "degraded"' > /dev/null 2>&1; then return 0; fi
    (( $(date +%s) < until )) || return 1
    sleep 3
  done
}
settled() {  # healthy, and still the same ones after a while
  local before
  healthy "$HEALTHY_SECS" || return 1
  before="$(starts)"
  sleep "$1"
  [[ -n "$before" && "$(starts)" == "$before" ]] && healthy 30
}
# One `up` starts nobody until everybody has stopped, and the worker may take a minute to: on 24-dec-2026 the page was 76 seconds without its API (OPS-034). Who reads
# waits for the API alone, so it goes first and by itself.
start_again() {
  local one first=() rest=()
  for one in "${CHANGED[@]}"; do if [[ "$one" == api ]]; then first+=("$one"); else rest+=("$one"); fi; done
  { (( ! ${#first[@]} )) || fresh up -d --no-build --no-deps "${first[@]}"; } >> "$DIR/last.compose.log" 2>&1 || return 1
  { (( ! ${#rest[@]} )) || fresh up -d --no-build --no-deps "${rest[@]}"; } >> "$DIR/last.compose.log" 2>&1
}
put_back() {  # the settings as they were; and the services, if they had been started with the new ones
  cat "$KEEP/before" > "$SETTINGS.back.$$" && chmod --reference="$SETTINGS" "$SETTINGS.back.$$" && chown --reference="$SETTINGS" "$SETTINGS.back.$$" && mv -f "$SETTINGS.back.$$" "$SETTINGS" || return 1
  if [[ "$STAGE" == started ]]; then start_again && healthy "$HEALTHY_SECS"; fi
}
finish() {  # however it ends
  local rc=$? how_it_is="todo está como antes"
  trap - EXIT
  set +e
  if [[ "$STAGE" == written || "$STAGE" == started ]]; then
    put_back || how_it_is="NO SE PUDO DESHACER DEL TODO: predigolctl status"
    say "No quedó bien: $how_it_is."
    note reverted 3
    if [[ "$how_it_is" == todo* ]]; then notify "Un cambio no quedó bien y se deshizo solo. Todo sigue como antes. Díselo a Seguridad."$'\n'"$(told "$MOVES")"
    else LOUD=1 notify "Un cambio no quedó bien y no se pudo deshacer del todo. Díselo a Seguridad ahora."$'\n'"$(told "$MOVES")"; fi
    "$HERE/config-baseline.sh" > /dev/null 2>&1
    rc=3
  elif [[ "$STAGE" == before ]]; then note refused 1; rc=1; fi
  rm -rf "$KEEP" "$STATE/deploy.lock.switch"
  exit "$rc"
}

put_words() { if [[ "$HOW" == secret ]]; then "$HERE/switch-words" secret "$SECRETS" "$SETTINGS" "$1" < "$KEEP/new"; else words write "$@"; fi; }
has_it() {  # service name word: whether that service started with it
  if [[ "$HOW" == secret ]]; then docker exec "predigol-$1" printenv "$2" < /dev/null 2> /dev/null | tr -d '\r' | cmp -s - "$KEEP/new"
  else [[ "$(docker exec "predigol-$1" printenv "$2" < /dev/null 2> /dev/null | tr -d '\r\n')" == "$3" ]]; fi
}
cmd_run() {  # set|off|secret why words...
  local before after moved one tries=0 look=0 name want back=() waited=0 said
  HOW="$1" WHY="$2"; shift 2
  [[ "$HOW" != off ]] || back=(--back)
  BEGAN="$(date -u +%FT%TZ)"
  trap finish EXIT
  trap '' HUP PIPE INT
  if [[ "$HOW" == secret ]]; then MOVES="$1"$'\t(una clave)\tla nueva'; else MOVES="$(words plan "${back[@]}" "$@" 2>&1)" || die "No se cambia: $MOVES"; fi
  say "$BEGAN  $(told "$MOVES")"
  if [[ "$HOW" == off ]]; then
    while moving; do (( waited++ )) || say "Un despliegue está cambiando los servicios: espero a que acabe"; (( waited < 360 )) || die "No se cambia: el despliegue no ha acabado en media hora"; sleep 5; done
  else
    ! releasing || die "No se cambia: hay un despliegue en marcha. Se repite cuando acabe, o se vuelve atrás algo con: switch off"
  fi
  printf '%s\n' "$BEGAN" > "$STATE/deploy.lock.switch"   # a release that finds the lock taken by this waits for it instead of giving up (lib.sh, exclusive)
  exclusive deploy
  if [[ "$HOW" != off ]]; then
    # shellcheck source=/dev/null
    . "$KIT/../release/templates/server/quiet.sh"
    until quiet_check; do (( ++tries < QUIET_TRIES )) || die "No se cambia: el servidor no se ha quedado tranquilo"; sleep 40; done
  fi

  install -d -m 0700 "$KEEP"; cat "$SETTINGS" > "$KEEP/before"
  before="$(hashes)"
  for one in api worker messenger postgres web caddy; do grep -qE "^$one [0-9a-f]{64}$" <<< "$before" || die "No se cambia: no pude leer cómo están los servicios"; done
  STAGE=written
  put_words "${back[@]}" "$@" > /dev/null || { STAGE=before; die "No se cambia: los ajustes no se dejaron escribir"; }
  after="$(hashes)"
  moved="$(comm -13 <(printf '%s\n' "$before") <(printf '%s\n' "$after") | cut -d' ' -f1)"
  for one in $moved; do [[ "$READERS" == *" $one "* ]] || { say "Movería también $one"; exit 1; }; done
  read -r -a CHANGED <<< "$(tr '\n' ' ' <<< "$moved")"
  (( ${#CHANGED[@]} )) || { say "Ningún servicio lee eso"; exit 1; }
  STAGE=started
  say "Arrancan de nuevo: ${CHANGED[*]}"
  start_again || { say "No arrancaron"; exit 1; }
  if [[ "$HOW" == off ]]; then settled $(( SETTLE / 4 )) || exit 1; else settled "$SETTLE" || exit 1; fi

  STAGE=over
  while IFS=$'\t' read -r name _ want; do
    for one in "${CHANGED[@]}"; do has_it "$one" "$name" "$want" || { say "MIRAR: $one no tiene $name=$want"; look=4; }; done
  done <<< "$MOVES"
  one="$(for one in "${CHANGED[@]}"; do docker logs --since "$BEGAN" "predigol-$one" 2>&1 < /dev/null; done | grep -ciE '"level": *"(error|critical)"|traceback|unhandled' || true)"
  say "Bien. Líneas de error desde el arranque: ${one:-0}"
  "$HERE/config-baseline.sh" > /dev/null || say "La línea base de la configuración no se anotó: predigolctl config-baseline"
  note ok "$look"
  # the key may be the one of the bot that tells it
  # shellcheck disable=SC1090
  if [[ "$HOW" == secret ]]; then set -a; . "$SETTINGS"; set +a; fi
  said="$(news)"
  [[ -z "$said" ]] || notify "$said"
  exit "$look"
}

# --- the orders --------------------------------------------------------------------------------------------------------------------------------------------------
running() { [[ "$(systemctl is-active "$UNIT.service" 2> /dev/null || true)" =~ ^(active|activating|deactivating)$ ]]; }
follow() {  # its lines as they come, until it ends or this connection has waited enough
  local shown=0 lines until=$(( $(date +%s) + WAIT )) going=1
  while (( going )); do
    running || going=0
    lines="$(wc -l < "$DIR/last.log")"
    if (( lines > shown )); then sed -n "$((shown + 1)),${lines}p" "$DIR/last.log"; shown=$lines; fi
    (( going )) || break
    if (( $(date +%s) >= until )); then say "Sigue en marcha: switch status"; return 5; fi
    sleep 2
  done
  return "$(jq -r '.code // 1' "$DIR/last.json" 2> /dev/null || echo 1)"
}
cmd_change() {  # set|off words... --why text
  local how="$1" why="" moves back=() names=()
  shift
  while (( $# )); do if [[ "$1" == --why ]]; then why="${2:-}"; shift "$(( $# > 1 ? 2 : 1 ))"; else names+=("$1"); shift; fi; done
  (( ${#names[@]} )) || usage
  [[ "$why" =~ ^[^[:cntrl:]]{8,300}$ ]] || die "Falta el motivo: --why y una frase de 8 a 300 letras (quién lo decidió y para qué)"
  ! running || die "Ya se está haciendo un cambio: switch status"
  [[ "$how" != off ]] || back=(--back)
  local rc=0
  moves="$(words plan "${back[@]}" "${names[@]}" 2>&1)" || rc=$?
  if (( rc == 4 )); then say "Ya está así: nada que cambiar"; return 0; fi
  (( rc == 0 )) || die "No se cambia: $moves"
  # The first 17 changes said who had decided them and under which code, and none what changed (OPS-039). `off` is never made to wait for its words.
  HOW="$how" MOVES="$moves" WHY="$why"
  if [[ "$how" == set && -n "$(news)" ]] && ! for_the_owner "$why"; then
    die "Todavía no se cambia nada: ese motivo lo lee el dueño en su teléfono. Di en --why qué cambia para quien entra a la página, sin códigos (IA-572, #1207, FBI_X) y sin contar quién lo decidió, que ya está en switches.conf. Por ejemplo: --why \"La crónica ya cuenta las noticias del partido\""
  fi
  begin "$how" "$why" "${names[@]}" || die "No se pudo empezar (systemd-run)"
  follow
}
begin() {  # how why words...: the change, in a unit of its own
  install -d -m 0700 "$DIR"
  : > "$DIR/last.log"; : > "$DIR/last.compose.log"; rm -f "$DIR/last.json"
  # (without --expand-environment=no, systemd would put the value of a variable in the place of a $WORD of the reason)
  systemd-run --quiet --collect --expand-environment=no --unit="$UNIT" --description="PrediGol: a switch is being changed" -p StandardOutput="append:$DIR/last.log" -p StandardError="append:$DIR/last.log" \
    -- "$HERE/switch.sh" run "$@"
}

# --- a key of a provider ----------------------------------------------------------------------------------------------------------------------------------------------
ask_with() { curl -sS -m 20 --retry 2 -o "$1" -w '%{http_code}' -K - 2> /dev/null || true; }   # its settings on stdin: a key is never on a command line
takes_it() {  # how key: 0 its provider takes it, 1 it does not, 2 it does not answer. Nothing is bought, sent or counted (looked at on 23-dec-2026)
  local said code good
  said="$(mktemp)"
  case "$1" in
    apifootball) code="$(printf 'url = "https://v3.football.api-sports.io/status"\nheader = "x-apisports-key: %s"\n' "$2" | ask_with "$said")" good=200
      if [[ "$code" == 200 ]] && ! jq -e '.response.subscription.active == true' "$said" > /dev/null 2>&1; then code=401; fi ;;   # it says 200 to any key
    anthropic) code="$(printf 'url = "https://api.anthropic.com/v1/models?limit=1"\nheader = "x-api-key: %s"\nheader = "anthropic-version: 2023-06-01"\n' "$2" | ask_with "$said")" good=200 ;;
    theoddsapi) code="$(printf 'url = "https://api.the-odds-api.com/v4/sports/?apiKey=%s"\n' "$2" | ask_with "$said")" good=200 ;;   # its list of sports costs no credit
    # these two are asked for something that is missing what it needs: the key is looked at before that is
    exa) code="$(printf 'url = "https://api.exa.ai/search"\nheader = "x-api-key: %s"\nheader = "content-type: application/json"\ndata = "{}"\n' "$2" | ask_with "$said")" good=400 ;;
    resend) code="$(printf 'url = "https://api.resend.com/emails"\nheader = "authorization: Bearer %s"\nheader = "content-type: application/json"\ndata = "{}"\n' "$2" | ask_with "$said")" good=422 ;;
    telegram) code="$(printf 'url = "https://api.telegram.org/bot%s/getMe"\n' "$2" | ask_with "$said")" good=200 ;;
    *) code=000 good=200 ;;
  esac
  rm -f "$said"
  case "$code" in "$good") return 0 ;; 400 | 401 | 403 | 404 | 422) return 1 ;; *) return 2 ;; esac
}
changed_on() {  # when it was changed with this, if it was
  { cat "$LEDGER" 2> /dev/null || true; } | jq -r --arg n "$1" 'select(.how == "secret" and .result == "ok" and .words[0].name == $n) | .ended' | tail -n 1 | grep . || echo "sin cambiar con esto"
}
cmd_secret() {  # list | set NAME
  local name shape how where key other rc=0
  if [[ "${1:-}" == list && $# -eq 1 ]]; then
    printf '%-26s %-22s %s\n' "CLAVE" "CAMBIADA" "DÓNDE SE HACE Y SE DESACTIVA"
    grep -E '^[A-Z]' "$SECRETS" | while read -r name _ _ where; do printf '%-26s %-22s %s\n' "$name" "$([[ -n "${!name:-}" ]] && changed_on "$name" || echo "no está puesta")" "$where"; done
    return 0
  fi
  [[ "${1:-}" == set && $# -eq 2 ]] || usage
  read -r name shape how where < <(awk -v n="$2" '$1 == n' "$SECRETS") || true
  [[ -n "$name" ]] || die "Esa no es una de las claves que se cambian con esto: secret list"
  # all that could stop it is looked at before the owner makes the new one: with some providers the old one dies in that moment
  ! running || die "Ya se está haciendo un cambio: switch status"
  ! releasing || die "Ahora no: hay un despliegue en marcha. Se repite cuando acabe"
  [[ ! -t 0 ]] || say "Miro si se puede hacer ahora: un minuto"
  # shellcheck source=/dev/null
  if ! (. "$KIT/../release/templates/server/quiet.sh"; quiet_check > /dev/null); then die "Ahora no: el servidor está a mitad de un trabajo largo. Se repite en unos minutos"; fi
  if [[ -t 0 ]]; then
    printf 'Todo listo. Crea la clave nueva de %s en:\n  %s\nPégala aquí y pulsa Enter (no se verá): ' "$name" "$where" >&2
    IFS= read -rs key; echo >&2
  else IFS= read -r key || true; fi
  key="${key//[[:space:]]/}"
  [[ "$key" =~ ^($shape)$ ]] || die "Eso no tiene la forma de una clave de $name: no se ha cambiado nada"
  [[ "$key" != "${!name:-}" ]] || die "Es la misma que ya hay: no se ha cambiado nada"
  # Two bots in the same page of @BotFather: with the key of one in the place of the other's, the first would begin to answer the readers (SEG-043)
  if [[ "$how" == telegram ]]; then
    while read -r other _; do
      [[ "$other" == "$name" || "$key" != "${!other:-}" ]] || die "Esa es la clave de otro bot, el de $other: hace falta la del suyo. No se ha cambiado nada"
    done < <(grep -E '^[A-Z]' "$SECRETS")
  fi
  for _ in 1 2 3; do   # a key that has just been made may take a few seconds to be good
    rc=0; takes_it "$how" "$key" || rc=$?
    (( rc )) || break
    sleep 10
  done
  (( rc != 1 )) || die "El proveedor no acepta esa clave: no se ha cambiado nada"
  (( rc != 2 )) || die "El proveedor no contesta, y sin probarla no se pone: no se ha cambiado nada"
  say "El proveedor la acepta. Se pone en el servidor: unos tres minutos"
  install -d -m 0700 "$KEEP"
  printf '%s\n' "$key" > "$KEEP/new"
  unset key
  begin secret "La cambió el dueño" "$name" || { rm -rf "$KEEP"; die "No se pudo empezar (systemd-run): no se ha cambiado nada"; }
  WAIT="${SWITCH_WAIT:-900}" follow || rc=$?
  case "$rc" in
    0 | 4) say "Hecho. Ahora desactiva la anterior en $where" ;;
    1 | 3) say "Sigue puesta la clave de antes: la nueva no se ha guardado en ningún sitio. Se puede repetir con ella" ;;
  esac
  return "$rc"
}

cmd_try() {
  local moves rc=0
  moves="$(words plan "$@" 2>&1)" || rc=$?
  if (( rc == 4 )); then say "Ya está así: nada que cambiar"; return 0; fi
  (( rc == 0 )) || die "No se cambiaría: $moves"
  say "Cambiaría: $(told "$moves")"
  if running; then say "Ahora no: se está haciendo otro cambio"; return 1; fi
  if releasing; then say "Ahora no: hay un despliegue en marcha"; return 1; fi
  say "No hay ningún despliegue en marcha: se puede hacer ahora"
}
cmd_status() {
  if running; then say "Se está haciendo un cambio:"; cat "$DIR/last.log"; return 0; fi
  [[ -s "$DIR/last.json" ]] || { say "Todavía no se ha hecho ningún cambio con esto"; return 0; }
  say "El último:"; show_changes < "$DIR/last.json"; sed 's/^/  /' "$DIR/last.log"
}
show_changes() {
  jq -r '"\(.ended)  " + ({ok: "hecho", reverted: "DESHECHO, no quedó bien", refused: "no se hizo"}[.result]) + (if .code == 4 then ", con algo que mirar" else "" end) + "  "
    + ([.words[] | "\(.name) \(.from) -> \(.to)"] | join(", ")) + "  (\(.how)) \(.why)"'
}
cmd_log() {
  [[ "${1:-20}" =~ ^[1-9][0-9]{0,2}$ ]] || usage
  if [[ -s "$LEDGER" ]]; then tail -n "${1:-20}" "$LEDGER" | show_changes; else say "Todavía no se ha hecho ningún cambio con esto"; fi
}

# --- the key of the sessions ----------------------------------------------------------------------------------------------------------------------------------------
key_lines() { grep -E "^[^#]*command=\"$GATE\"" "$KEYS" 2> /dev/null || true; }
without_key() {  # authorized_keys without its line: all of it or nothing, so that a full disk leaves the file as it was
  if { grep -vE "^[^#]*command=\"$GATE\"" "$KEYS" || true; printf '%s' "${1:-}"; } > "$KEYS.switch" && [[ -s "$KEYS.switch" ]]; then chmod 0600 "$KEYS.switch"; mv -f "$KEYS.switch" "$KEYS"; else rm -f "$KEYS.switch"; return 1; fi
}
cmd_key() {
  local file line print mine
  case "${1:-}" in
    on)
      file="${2:-}"
      [[ $# -eq 2 && -r "$file" && "$(grep -cvE '^[[:space:]]*(#|$)' "$file")" == 1 ]] || die "Hace falta un fichero con una sola llave pública: switch key on LLAVE.pub"
      line="$(grep -vE '^[[:space:]]*(#|$)' "$file" | tr -d '\r')"
      [[ "$line" =~ ^(ssh-ed25519|sk-ssh-ed25519@openssh.com)[[:space:]]+[A-Za-z0-9+/=]+([[:space:]]+[A-Za-z0-9@._-]+)?$ ]] || die "Eso no es una llave PÚBLICA ed25519 en una línea y sin opciones"
      print="$(ssh-keygen -lf /dev/stdin <<< "$line" 2> /dev/null | awk '{ print $2 }')"
      [[ -n "$print" ]] || die "ssh-keygen no lee esa llave"
      while IFS= read -r mine; do
        [[ "$(ssh-keygen -lf /dev/stdin <<< "$mine" 2> /dev/null | awk '{ print $2 }')" != "$print" ]] || die "Esa llave ya abre otra cosa: esto necesita una suya"
      done < <(grep -hvE '^[[:space:]]*(#|$)' "$KEYS" "$R/etc/ssh/predigol-diag.keys" 2> /dev/null | grep -vF "command=\"$GATE\"" || true)
      install -m 0755 "$HERE/predigol-switch" "$R$GATE"
      without_key "restrict,command=\"$GATE\" $line"$'\n' || die "No se pudo escribir la llave: nada ha cambiado"
      say "La llave $print ya puede cambiar los interruptores de switches.conf, correr los guiones de tasks.conf y abrir el laboratorio, y nada más"
      ;;
    off)
      [[ -n "$(key_lines)" ]] || die "No hay ninguna llave que cerrar"
      without_key || die "No se pudo quitar la llave: nada ha cambiado"
      say "Cerrada: nadie cambia ya un interruptor con esa llave"
      ;;
    status)
      if [[ -n "$(key_lines)" ]]; then say "Abierta: $(ssh-keygen -lf /dev/stdin <<< "$(key_lines)" 2> /dev/null | awk '{ print $2, $3 }')"; else say "Cerrada: ninguna llave cambia interruptores"; fi
      cmp -s "$HERE/predigol-switch" "$R$GATE" || [[ -z "$(key_lines)" ]] || say "El programa de la llave no es el de esta versión: switch key on LLAVE.pub lo pone al día"
      ;;
    *) usage ;;
  esac
}

[[ $EUID -eq 0 || -n "$R" ]] || { echo "run as root" >&2; exit 2; }
case "${1:-}" in
  list) shift; { printf 'INTERRUPTOR\tAHORA\tPUEDE SER\tVUELVE A\n'; words list "$@"; } | awk -F'\t' '{ if ($2 == "absent") $2 = "(no está)"; if ($2 ~ /^.another/) $2 = "(otro valor)"; printf "%-32s %-14s %-16s %s\n", $1, $2, $3, $4 }' ;;
  try) shift; (( $# )) || usage; cmd_try "$@" ;;
  set | off) cmd_change "$@" ;;
  status) (( $# == 1 )) || usage; cmd_status ;;
  log) (( $# <= 2 )) || usage; cmd_log "${2:-}" ;;
  key) shift; cmd_key "$@" ;;
  secret) shift; cmd_secret "$@" ;;
  run) shift; (( $# >= 3 )) || usage; cmd_run "$@" ;;
  *) usage ;;
esac
