#!/usr/bin/env bash
# The LAB for the code of a branch, without a console of root (SEG-037; S4, piece P6d). While it is open, a measurement of the sessions may ask Claude with the LAB's money.
#
#   predigolctl lab open --usd N [--hours H] --why TEXT    from now, up to N dollars (1 to 20) and for H hours (1 to 72; 24 if it is not said)
#   predigolctl lab close                                  no other question is taken
#   predigolctl lab status                                 whether it is open, until when, and what it has spent
#
# WHO ASKS. `ssh predigol-diag measure run --lab ...` (bin/diag-measure): a script of a session in a container with no network, no key and nothing it can write. What it finds
# there is the gate (backend/src/fbi/ai/lab_gate.py): production's own package in another container (docker-compose.yml, `lab-gate`), which has the key of the LAB, lets only plain
# questions through, counts the money and writes each call in the ledger (ai.usage). Without an opening there is no gate.
# WHO KNOWS. The owner is told when it opens and when it is closed (Telegram), with the reason; state/lab.jsonl keeps them all.
# There is one more order, `lab gate JOB FOLDER MINUTES`, for diag-measure alone: the gate of one measurement.
# Exit: 0 done, 1 refused or not possible, 2 usage.
set -Eeuo pipefail
HERE="$(dirname "$(readlink -f "$0")")"
# shellcheck source=bin/lib.sh
. "$HERE/lib.sh"
umask 077

BOOK="$STATE/lab.jsonl"          # one line for each opening and each closing: the last one says how it is
GATE=predigol-lab-gate-          # and the measurement it answers to
APP="${LAB_UID:-1000}"           # who the application is inside its containers
MINE="${LAB_GID:-0}"
READY="${LAB_READY:-40}"         # seconds that the gate may take to open
LAST="${LAB_LAST:-90}"           # and that `close` waits for the last call

usage() { sed -n '4,6p' "$0" | sed 's/^# \{0,1\}//' >&2; exit 2; }
say() { printf '%s\n' "$*"; }
die() { say "$*"; exit 1; }
last() { tail -n 1 "$BOOK" | jq -r "$1"; }
is_open() { [[ -s "$BOOK" ]] && tail -n 1 "$BOOK" | jq -e --arg now "$(date -u +%FT%TZ)" '.order == "open" and .until > $now' > /dev/null; }
colombia() { TZ=America/Bogota date -d "$1" '+%d-%m a las %H:%M'; }
spent() { psql_q "SELECT count(*) || CASE count(*) WHEN 1 THEN ' llamada, ' ELSE ' llamadas, ' END || round(COALESCE(sum(cost_usd), 0), 2) || ' USD' FROM ai.usage WHERE agent = 'lab-gate' AND at >= '$1'" || echo "no se pudo leer lo gastado"; }
gates() { docker ps --quiet --filter "name=^$GATE"; }

cmd_open() {
  local usd="" hours=24 why="" at until
  while (( $# )); do
    (( $# > 1 )) || usage
    case "$1" in --usd) usd="$2" ;; --hours) hours="$2" ;; --why) why="$2" ;; *) usage ;; esac
    shift 2
  done
  [[ "$usd" =~ ^([1-9]|1[0-9]|20)$ ]] || die "--usd va de 1 a 20 dólares, sin decimales"
  [[ "$hours" =~ ^([1-9]|[1-6][0-9]|7[0-2])$ ]] || die "--hours va de 1 a 72"
  [[ "$why" =~ ^[^[:cntrl:]]{8,300}$ ]] || die "Falta el motivo: --why y una frase de 8 a 300 letras (qué se prueba y para qué)"
  [[ -n "${FBI_AI_KEY_ANTHROPIC_LAB:-}" ]] || die "El laboratorio no tiene clave en este servidor"
  ! is_open || die "Ya está abierto (lab status). Para cambiarlo, antes: lab close"
  at="$(date -u +%FT%TZ)"; until="$(date -u -d "$at +$hours hours" +%FT%TZ)"   # the clock is read once (SEG-048)
  jq -nc --arg at "$at" --arg until "$until" --arg usd "$usd" --arg why "$why" '{order: "open", at: $at, until: $until, usd: ($usd | tonumber), why: $why}' >> "$BOOK"
  notify "Se abrió una prueba con IA, hasta $(when_co "$until") y $usd $( (( usd == 1 )) && echo dólar || echo dólares) como mucho."$'\n'"${why%.}."
  say "Abierto hasta el $(colombia "$until") (hora de Colombia) y hasta $usd USD. Se usa con: ssh predigol-diag measure run --lab ..."
}
cmd_close() {
  local since told left=""
  is_open || die "No está abierto"
  since="$(last .at)"
  jq -nc --arg at "$(date -u +%FT%TZ)" '{order: "close", at: $at}' >> "$BOOK"
  # the calls that are on their way end, and are written: the gate goes by itself
  gates | xargs -r docker kill --signal TERM > /dev/null 2>&1 || true
  for _ in $(seq "$LAST"); do
    left="$(gates)"
    [[ -n "$left" ]] || break
    sleep 1
  done
  told="$(spent "$since")${left:+, y una llamada que no ha acabado}"
  notify "La prueba con IA terminó: $told."
  say "Cerrado: $told"
}
cmd_status() {
  if is_open; then say "Abierto hasta el $(colombia "$(last .until)") (hora de Colombia) y hasta $(last .usd) USD. Van $(spent "$(last .at)"). Motivo: $(last .why)"; return 0; fi
  say "Cerrado. Se abre con: lab open --usd N --why TEXTO"
}
cmd_gate() {  # job folder minutes
  local job="$1" folder="$2" minutes="$3" heard following
  [[ "$job" =~ ^[a-z0-9][a-z0-9_-]{0,39}-[0-9]{8}T[0-9]{6}Z-[0-9a-f]{4}$ && "$folder" == /*/"$job" && "$minutes" =~ ^[1-9][0-9]{0,2}$ ]] || usage
  is_open || die "el laboratorio está cerrado. Lo abre: ssh predigol-switch \"lab open --usd 3 --why 'qué se prueba y para qué'\""
  mkdir -m 0771 "$folder"
  chown "$APP:$MINE" "$folder"   # the gate, which is not root, leaves its socket there; whoever measures only goes through
  # its value comes from app.env, through lib.sh, and never in an argument
  if COMPOSE_IGNORE_ORPHANS=1 compose --progress quiet --profile ops run --rm --detach --no-deps --name "$GATE$job" --volume "$folder:/gate" -e FBI_AI_KEY_ANTHROPIC_LAB --entrypoint timeout lab-gate \
    --kill-after=320 "$(( minutes * 60 + 120 ))" python -m fbi.ai.lab_gate --socket /gate/claude.sock --since "$(last .at)" --usd "$(last .usd)" < /dev/null > /dev/null; then
    # a gate that dies takes its words with it (--rm): they are heard while it opens, and if they end before it does, it has died
    heard="$(mktemp)"
    docker logs --follow "$GATE$job" > "$heard" 2>&1 &
    following=$!
    for _ in $(seq "$(( READY * 2 ))"); do
      if [[ -S "$folder/claude.sock" ]]; then { kill "$following"; wait "$following"; } 2> /dev/null || true; rm -f "$heard"; return 0; fi
      kill -0 "$following" 2> /dev/null || break
      sleep 0.5
    done
    { kill "$following"; wait "$following"; } 2> /dev/null || true
    tail -n 20 "$heard" >&2; rm -f "$heard"
  fi
  docker rm --force "$GATE$job" > /dev/null 2>&1 || true
  die "la puerta del laboratorio no se abrió (lo dice el diario del servidor)"
}

[[ $EUID -eq 0 || -n "${LAB_UID:-}" ]] || { echo "run as root" >&2; exit 2; }
case "${1:-}" in
  open) shift; cmd_open "$@" ;;
  close) (( $# == 1 )) || usage; cmd_close ;;
  status) (( $# == 1 )) || usage; cmd_status ;;
  gate) (( $# == 4 )) || usage; cmd_gate "$2" "$3" "$4" ;;
  *) usage ;;
esac
