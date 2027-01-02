#!/usr/bin/env bash
# Every Monday (predigol-weekly-summary.timer): ONE message with the last 7 days: incidents by severity, the longest one, what is open now, and the
# two numbers that decide whether the week was calm (disk, local backup age). Counts and ids only, in the owner's words (OPS-039). It is also where the disk is first
# told, from 70 %: the alerts begin at 80. And until when it lasts, which is the day a copy cannot be tested any more (OPS-041): the owner decides then on a bigger one.
#
#   bin/weekly-summary.sh [--dry-run]      --dry-run prints the message and sends nothing
set -Euo pipefail
HERE="$(dirname "$0")"
# shellcheck source=bin/lib.sh
. "$HERE/lib.sh"

DRY=0; [[ "${1:-}" == "--dry-run" ]] && DRY=1
# The owner asked for one message a week (UX-603): once his bot tells it, with what this server leaves it every hour (owner-side.sh), this one would be the second of the morning
if (( ! DRY )) && [[ -n "$(find "$STATE/owner-side.json" -mmin -180 2> /dev/null)" ]]; then echo "weekly-summary: the owner's bot tells it"; exit 0; fi
NOW=${SUMMARY_NOW:-$(date +%s)}
since="$(date -u -d "@$(( NOW - 7 * 86400 ))" +%FT%TZ)"
inc="$STATE/incidents.jsonl"

# the valid lines of the register: a torn or hand-edited line is skipped, it must not turn the week into "0 incidents"
lines() { [[ -r "$inc" ]] && jq -cR 'fromjson? | select(type == "object")' "$inc" 2> /dev/null; return 0; }
count() { lines | jq -rs --arg s "$since" --arg sev "$1" '[.[] | select(.event == "open" and .at >= $s and .severity == $sev)] | length' 2> /dev/null || echo 0; }
sev1="$(count SEV1)"; sev2="$(count SEV2)"; sev3="$(count SEV3)"
# Somebody who came in is closed in the register after an hour: that is not something that got solved, nor something that lasted (alerts_lib.sh, _A_ONCE).
over='map(select(.event == "close" and .at >= $s and (.key | test("^(ssh[.]login|group[.]admin|host[.]restarted|auth[.](newdevice|privileged|locked))$") | not)))'
closed="$(lines | jq -rs --arg s "$since" "$over | length" 2> /dev/null || echo 0)"
longest="$(lines | jq -rs --arg s "$since" '(map(select(.event == "open") | {(.incident): (.text // .key | sub("[.] [[:upper:]].*$"; ""))}) | add // {}) as $said
  | '"$over"' | max_by(.minutes) | if . == null then "" else "«\($said[.incident] // .key)», \(.minutes) minutos (\(.incident))" end' 2> /dev/null || true)"
open_now="$(jq -r 'length' "$STATE/alerts.json" 2> /dev/null || echo 0)"
read -r free disk < <(df -Pk "${PREDIGOL_DATA:-/}" | awk 'NR==2 {gsub("%",""); print $4, $5}')
lasts=""
if days="$(restore_days_left $(( free + $(restore_tests_kb) )) 2> /dev/null)"; then
  if (( days == 0 )); then lasts=" Ya no caben las pruebas de las copias: hace falta uno más grande. Díselo a Seguridad."
  else last="$(when_co "@$(( NOW + days * 86400 ))")" && lasts=" A este ritmo alcanza hasta ${last% a la*}."; fi
fi
newest="$(find "${DB_BACKUPS:-/nonexistent}" -maxdepth 1 -name 'predigol-*.json' -printf '%T@\n' 2> /dev/null | sort -nr | head -n 1)"
if [[ -n "$newest" ]]; then backup="hace $(( (NOW - ${newest%.*}) / 3600 )) h"; else backup="sin copia"; fi
msg="Resumen de la semana del servidor."
if (( sev1 + sev2 + sev3 == 0 )); then msg+=$'\n'"Ningún aviso nuevo."; else msg+=$'\n'"Avisos graves: $sev1. Importantes: $sev2. Menores: $sev3. Resueltos: $closed.${longest:+ El más largo: $longest.}"; fi
if (( open_now )); then msg+=$'\n'"Siguen abiertos: $open_now."; fi
msg+=$'\n'"Disco: al ${disk} %.$lasts$( (( disk < 70 )) || echo " Va llegando al límite: díselo a Seguridad.") Última copia de seguridad: $backup."
# What the sessions did in the server and was not told one by one (OPS-039): the owner still knows how much there was. `switch log` and `task log` say which.
done_in() { { cat "$STATE/$1" 2> /dev/null || true; } | jq -rcR --arg s "$since" "fromjson? | select(type == \"object\" and .ended >= \$s and ($2))" 2> /dev/null | wc -l | tr -d ' '; }
switched="$(done_in switches.jsonl '.result == "ok"')"; ran="$(done_in tasks.jsonl '.code == 0')"
if (( switched + ran )); then msg+=$'\n'"Ajustes que cambiaron las sesiones: $switched. Tareas que corrieron sin fallos: $ran."; fi
if (( DRY )); then echo "WOULD SEND: $msg"; else notify "$msg"; fi
