#!/usr/bin/env bash
# What a session writes by hand on the server, without a console of root (SEG-035; S4, piece P6c). Only the scripts of tasks.conf: the package's own, as production has them.
#
#   predigolctl task list                                 the scripts there are, the minutes each one may take and what it is for
#   predigolctl task run SCRIPT [WORD...] --why TEXT      run it, and wait for what it prints
#   predigolctl task status | stop                        the one that is running, or how the last one ended | end it now
#   predigolctl task log [N] | out JOB [LINES]            the last ones: when, what, why and how they ended | what one of them printed
#   predigolctl task put FILE < file | get FILE | rm FILE | files     the folder the scripts see as /task: a snapshot to load, a plan to sign
#
# WHERE A SCRIPT RUNS. In a container of its own (docker-compose.yml, `task`), with the image of production, one core and a ceiling of memory and of minutes: never inside the
# worker, which has the matches to look after. It has the worker's rights over the database, the network, /task and the provider's stored answers to read. It has no key, but
# the LAB's when tasks.conf says so.
# WHO KNOWS. It is written from the moment it starts in state/tasks.jsonl. The owner is told (Telegram) of the one that fails; how many there were, the weekly summary says.
# What it printed is kept without the server's secrets (bin/diag-sanitize), the last fifty.
# WHEN. One at a time, and never while a release changes the services. It runs in a unit of its own, so it goes on if the connection falls.
# Exit: 0 done, 1 refused and nothing run, 2 usage, 3 the script ended badly (its own code is said), 5 still going when this connection stopped waiting.
set -Eeuo pipefail
HERE="$(dirname "$(readlink -f "$0")")"
# shellcheck source=bin/lib.sh
. "$HERE/lib.sh"
umask 077

LIST="${TASK_LIST:-$KIT/tasks.conf}"
FOLDER="$PREDIGOL_DATA/tasks"             # /task, inside
DIR="$STATE/task"                        # JOB.txt: what each one printed
LEDGER="$STATE/tasks.jsonl"
UNIT=predigol-task                       # and the name of the container
WAIT="${TASK_WAIT:-150}"                  # how long a connection stays with a run
FREE_MB="${TASK_FREE_MB:-2500}"           # what the server must have available before one starts
KEEP=50
MAX_FILE=$(( 64 << 20 ))
MAX_PRINTED=$(( 20 << 20 ))
OWNER="${TASK_UID:-1000}"                 # who the application is inside its containers

usage() { sed -n '4,8p' "$0" | sed 's/^# \{0,1\}//' >&2; exit 2; }
say() { printf '%s\n' "$*"; }
die() { say "$*"; exit 1; }
running() { [[ "$(systemctl is-active "$UNIT.service" 2> /dev/null || true)" =~ ^(active|activating|deactivating)$ ]]; }
moving() { pgrep -f '(^|/)(step_deploy|step_smoke|step_roles|step_verify|post_deploy_reads)\.sh' > /dev/null || deploying; }   # a release is changing the services
seen() { PREDIGOL_DIAG_MAX_LINE=1000000 "$HERE/diag-sanitize" --results; }   # what a script printed, without the server's secrets

# --- what may be asked --------------------------------------------------------------------------------------------------------------------------------------
entry() { [[ "$1" =~ ^[a-z][a-z0-9_]{2,60}$ ]] && awk -v n="$1" '$1 == n { print $2, $3; found = 1 } END { exit !found }' "$LIST"; }   # its minutes and its key
file_name() { [[ "$1" =~ ^[A-Za-z0-9][A-Za-z0-9_.-]{0,80}$ ]] || die "Un fichero de la carpeta se llama con letras, cifras, punto, guion y guion bajo"; }
fits() {  # the words of a script are its own business, but for three things
  local word
  (( $# <= 60 )) || die "Son demasiadas palabras"
  for word in "$@"; do
    [[ ${#word} -le 600 && "$word" != *[[:cntrl:]]* ]] || die "Una palabra es demasiado larga o no es texto"
    # (argparse takes the beginning of an option for the option)
    [[ ! "$word" =~ ^--d(s|sn)?(=|$) ]] || die "La base es la de producción: --dsn no se admite"
    [[ ! "$word" =~ (^|=)/ || "$word" =~ (^|=)/task/ ]] || die "Un fichero solo puede ser de /task: ${word:0:80}"
    [[ ! "$word" =~ (^|[/=])\.\.(/|$) ]] || die "Un fichero solo puede ser de /task: ${word:0:80}"
  done
}

# --- the run, in its unit -------------------------------------------------------------------------------------------------------------------------------------
JOB="" BEGAN="" SCRIPT="" WHY="" CODE="" SAID=()
note() {  # its line in the book: when it starts, and when it ends
  { (( ${#SAID[@]} == 0 )) || printf '%s\n' "${SAID[@]}"; } |
    jq -Rnc --arg job "$JOB" --arg began "$BEGAN" --arg ended "$1" --arg script "$SCRIPT" --arg why "$WHY" --arg code "$CODE" \
      '{job: $job, began: $began, ended: $ended, script: $script, words: [inputs], why: $why, code: (if $code == "" then null else ($code | tonumber) end)}'
}
finish() {  # however it ends
  local how
  trap - EXIT
  set +e
  docker rm -f "$UNIT" > /dev/null 2>&1
  # what it had left half way in the database ends too, and undoes itself: PostgreSQL would go on with a long order for somebody who has gone
  docker exec predigol-postgres psql -U postgres -d fbi -Atqc "select pg_terminate_backend(pid) from pg_stat_activity where application_name = '$UNIT'" < /dev/null > /dev/null 2>&1
  : "${CODE:=143}"
  case "$CODE" in 0) how="bien" ;; 124) how="NO ACABÓ: se le terminó el tiempo" ;; 137 | 143) how="PARADA antes de acabar" ;; *) how="MAL: salida $CODE" ;; esac
  head -c "$MAX_PRINTED" "$DIR/$JOB.raw" | seen > "$DIR/$JOB.txt" || say "(no se pudo limpiar lo que imprimió: no se guarda)" > "$DIR/$JOB.txt"
  rm -f "$DIR/$JOB.raw"
  note "$(date -u +%FT%TZ)" >> "$LEDGER"
  find "$DIR" -maxdepth 1 -name '*.txt' -printf '%T@ %p\n' | sort -rn | tail -n +$(( KEEP + 1 )) | cut -d' ' -f2- | xargs -r rm -f
  # Only the one that fails is told (OPS-039): `task log` keeps them all, and whoever stops one knows it. What it was for, in the words of whoever launched it.
  words="${SAID[*]}"
  case "$CODE" in 0 | 143) ;; *) notify "Una tarea del servidor falló: $(plain "$WHY"). Díselo a Seguridad."$'\n'"$SCRIPT ${words:0:300}: $how" ;; esac
  exit 0
}
cmd_work() {  # job minutes key why script words...
  local minutes="$2" key="$3" extra=()
  JOB="$1" WHY="$4" SCRIPT="$5"; shift 5
  SAID=("$@")
  BEGAN="$(date -u +%FT%TZ)"
  trap finish EXIT
  trap '' HUP PIPE INT
  rm -f "$DIR"/*.raw   # of one that a restart of the server cut
  note "" >> "$LEDGER"
  [[ "$key" != lab ]] || extra=(-e FBI_AI_KEY_ANTHROPIC_LAB)   # its value comes from app.env, through lib.sh, and never in an argument
  docker rm -f "$UNIT" > /dev/null 2>&1 || true
  COMPOSE_IGNORE_ORPHANS=1 compose --progress quiet --profile ops run --rm --no-deps -T --name "$UNIT" --entrypoint timeout "${extra[@]}" task --kill-after=10 "$(( minutes * 60 ))" \
    python -m "scripts.$SCRIPT" "$@" < /dev/null > "$DIR/$JOB.raw" 2>&1 || CODE=$?
  : "${CODE:=0}"   # until here it has none: whatever ends it before is not a good end
}

# --- the orders --------------------------------------------------------------------------------------------------------------------------------------------------
cmd_list() { awk 'BEGIN { printf "%-32s %8s  %s\n", "GUION", "MINUTOS", "PARA QUÉ" } /^[a-z]/ { n = $1; m = $2; k = $3; $1 = $2 = $3 = ""; sub(/^ +/, ""); printf "%-32s %8s  %s%s\n", n, m, $0, (k == "lab" ? " [clave del LAB]" : "") }' "$LIST"; }
cmd_run() {  # script words... --why text
  local script="${1:-}" why="" kept minutes key job words=() until free
  [[ -n "$script" ]] || usage
  shift
  while (( $# )); do if [[ "$1" == --why ]]; then why="${2:-}"; shift "$(( $# > 1 ? 2 : 1 ))"; else words+=("$1"); shift; fi; done
  kept="$(entry "$script")" || die "No está en la lista: ${script:0:60}. Los que hay: task list"
  read -r minutes key <<< "$kept"
  [[ "$why" =~ ^[^[:cntrl:]]{8,300}$ ]] || die "Falta el motivo: --why y una frase de 8 a 300 letras (quién lo decidió y para qué)"
  fits "${words[@]}"
  ! running || die "Ya hay una tarea en marcha: task status"
  ! moving || die "Ahora no: un despliegue está cambiando los servicios. Se repite en unos minutos"
  free="$(awk '/^MemAvailable:/ { print int($2 / 1024) }' /proc/meminfo)"
  (( free >= FREE_MB )) || die "Ahora no: al servidor le quedan $free MB de memoria y hacen falta $FREE_MB"
  install -d -m 0700 "$DIR"; install -d -m 0700 -o "$OWNER" -g "$OWNER" "$FOLDER"
  job="$script-$(date -u +%Y%m%dT%H%M%SZ)"
  systemd-run --quiet --collect --expand-environment=no --unit="$UNIT" --description="PrediGol: a script of tasks.conf" -p "RuntimeMaxSec=$(( minutes * 60 + 300 ))" \
    -- "$HERE/task.sh" work "$job" "$minutes" "$key" "$why" "$script" "${words[@]}" || die "No se pudo empezar (systemd-run)"
  until=$(( $(date +%s) + WAIT ))
  while running; do
    if (( $(date +%s) >= until )); then say "Sigue en marcha: $job (task status; task out $job)"; return 5; fi
    sleep 2
  done
  [[ -e "$DIR/$job.txt" ]] || die "No llegó a correr: journalctl -u $UNIT"
  tail -n 400 "$DIR/$job.txt"
  code="$(tail -n 20 "$LEDGER" | jq -r --arg job "$job" 'select(.job == $job and .ended != "") | .code' | tail -n 1)"
  (( ${code:-1} == 0 )) || { say "--- $job: el guion terminó con $code"; return 3; }
}
show() {
  jq -r '"\(.began)  " + (if .ended == "" then "sin terminar" elif .code == 0 then "bien" elif .code == 124 then "SIN TIEMPO" elif .code == 137 or .code == 143 then "PARADA" else "MAL (\(.code))" end)
    + "  \(.script) " + (.words | map(if test("[^A-Za-z0-9_=./:,@+-]") then @json else . end) | join(" ")) + "  \(.why)  [\(.job)]"'
}
cmd_status() {
  if running; then say "En marcha:"; tail -n 1 "$LEDGER" | show; else
    [[ -s "$LEDGER" ]] || { say "Todavía no se ha hecho ninguna tarea con esto"; return 0; }
    say "La última:"; tail -n 1 "$LEDGER" | show
  fi
}
cmd_log() {  # one line for each run: how it ended, or that it did not
  [[ "${1:-20}" =~ ^[1-9][0-9]{0,2}$ ]] || usage
  [[ -s "$LEDGER" ]] || { say "Todavía no se ha hecho ninguna tarea con esto"; return 0; }
  tail -n 2000 "$LEDGER" | jq -cs --argjson n "${1:-20}" 'reduce .[] as $r ({}; .[$r.job] = $r) | [.[]] | sort_by(.began) | .[-$n:][]' | show
}
cmd_out() {  # job [lines]
  [[ "${1:-}" =~ ^[a-z][a-z0-9_]{2,60}-[0-9]{8}T[0-9]{6}Z$ && "${2:-400}" =~ ^[1-9][0-9]{0,5}$ ]] || usage
  if [[ -e "$DIR/$1.raw" ]]; then tail -n "${2:-400}" "$DIR/$1.raw" | seen; elif [[ -e "$DIR/$1.txt" ]]; then tail -n "${2:-400}" "$DIR/$1.txt"; else die "No queda nada de $1 (se guardan las últimas $KEEP)"; fi
}
cmd_put() {
  local new
  file_name "${1:-}"
  [[ ! -t 0 ]] || die "Falta el fichero: task put $1 < fichero"
  install -d -m 0700 -o "$OWNER" -g "$OWNER" "$FOLDER"; install -d -m 0700 "$DIR"
  new="$(mktemp "$DIR/.put.XXXXXX")"
  head -c "$(( MAX_FILE + 1 ))" > "$new"
  if [[ ! -s "$new" || "$(stat -c %s "$new")" -gt $MAX_FILE ]]; then rm -f "$new"; die "El fichero no ha llegado, o pasa de $(( MAX_FILE >> 20 )) MB"; fi
  chown "$OWNER:$OWNER" "$new"; chmod 0600 "$new"
  mv -fT "$new" "$FOLDER/$1"
  say "/task/$1  $(stat -c %s "$FOLDER/$1") bytes  sha256 $(sha256sum < "$FOLDER/$1" | cut -d' ' -f1)"
}
cmd_files() {
  [[ -d "$FOLDER" ]] || return 0
  find "$FOLDER" -maxdepth 1 -type f -printf '%f\n' | sort | while IFS= read -r one; do printf '%s  %s  %s bytes  sha256 %s\n' "/task/$one" "$(date -u -r "$FOLDER/$one" +%FT%TZ)" "$(stat -c %s "$FOLDER/$one")" "$(sha256sum < "$FOLDER/$one" | cut -d' ' -f1)"; done
}
own_file() { file_name "${1:-}"; [[ -f "$FOLDER/$1" && ! -L "$FOLDER/$1" ]] || die "No está en la carpeta: $1"; }

[[ $EUID -eq 0 || -n "${TASK_UID:-}" ]] || { echo "run as root" >&2; exit 2; }
case "${1:-}" in
  list) cmd_list ;;
  run) shift; cmd_run "$@" ;;
  status) (( $# == 1 )) || usage; cmd_status ;;
  stop) (( $# == 1 )) || usage; running || die "No hay ninguna tarea en marcha"; systemctl stop "$UNIT.service"; say "Parada"; tail -n 1 "$LEDGER" | show ;;
  log) (( $# <= 2 )) || usage; cmd_log "${2:-}" ;;
  out) shift; cmd_out "$@" ;;
  put) (( $# == 2 )) || usage; cmd_put "$2" ;;
  get) (( $# == 2 )) || usage; own_file "$2"; seen < "$FOLDER/$2" ;;
  rm) (( $# == 2 )) || usage; own_file "$2"; rm -f "$FOLDER/$2"; say "Borrado: /task/$2" ;;
  files) (( $# == 1 )) || usage; cmd_files ;;
  work) shift; (( $# >= 5 )) || usage; cmd_work "$@" ;;
  *) usage ;;
esac
