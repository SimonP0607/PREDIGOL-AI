#!/usr/bin/env bash
# Test of weekly-summary.sh with a fake lib.sh and an incident register. No network, no Docker, no production.
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
SRC=$(cd "$HERE/../../deploy/vps/bin" && pwd)   # the scripts under test: backend/deploy/vps/bin
PASS=0; FAIL=0
ok() { PASS=$((PASS + 1)); echo "ok   $*"; }
no() { FAIL=$((FAIL + 1)); echo "FAIL $*"; }
eq() { if [[ "$1" == "$2" ]]; then ok "$3"; else no "$3: got '$1', expected '$2'"; fi; }
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
mkdir -p "$T/bin" "$T/state" "$T/backups"
cp "$SRC/weekly-summary.sh" "$T/bin/"
cat > "$T/bin/lib.sh" <<LIB
STATE="$T/state"; PREDIGOL_DATA="$T"; DB_BACKUPS="$T/backups"
notify() { printf '%s\n' "\$*" >> "$T/sent"; echo one >> "$T/times"; }
restore_tests_kb() { echo 40; }
restore_days_left() { echo "\$1" > "$T/asked"; [[ -n "\${DAYS:-}" ]] && echo "\$DAYS"; }
$(sed -n '/^hour_co() {/,/^}/p; /^when_co() {/,/^}/p' "$SRC/lib.sh")
LIB
NOW=$(date -u -d '2026-10-26 08:00:00' +%s)
ev() { jq -cn --arg at "$1" --arg e "$2" --arg i "$3" --arg k "$4" --arg s "$5" --argjson m "${6:-null}" '{at:$at,event:$e,incident:$i,key:$k,service:($k|split(".")[0]),severity:$s,text:(if $k == "disk.usage" then "el disco del servidor va por el 83 %" else "x" end)} + (if $m == null then {} else {minutes:$m} end)'; }
{
  ev 2026-10-17T10:00:00Z open INC-2026-001 old.one SEV1          # older than 7 days: not counted
  ev 2026-10-20T10:00:00Z open INC-2026-002 disk.usage SEV2
  ev 2026-10-20T12:00:00Z close INC-2026-002 disk.usage SEV2 120
  ev 2026-10-22T10:00:00Z open INC-2026-003 web.health SEV1
  ev 2026-10-22T10:30:00Z close INC-2026-003 web.health SEV1 30
  ev 2026-10-24T10:00:00Z open INC-2026-004 auth.locked SEV3
  ev 2026-10-24T20:00:00Z close INC-2026-004 auth.locked SEV3 600   # somebody who fell on hold: neither solved, nor the longest
  ev 2026-10-25T10:00:00Z open INC-2026-005 backup.local SEV2
} > "$T/state/incidents.jsonl"
echo '{"backup.local":{"sev":"SEV2"}}' > "$T/state/alerts.json"
echo '{}' > "$T/backups/predigol-x.json"; touch -d '@'"$((NOW - 5 * 3600))" "$T/backups/predigol-x.json"
out="$(SUMMARY_NOW=$NOW "$T/bin/weekly-summary.sh" --dry-run)"
case "$out" in *"Avisos graves: 1. Importantes: 2. Menores: 1."*) ok "counts by severity (the old incident is left out)" ;; *) no "counts: $out" ;; esac
case "$out" in *"Resueltos: 2."*) ok "closed count" ;; *) no "closed: $out" ;; esac
case "$out" in *"El más largo: «el disco del servidor va por el 83 %», 120 minutos (INC-2026-002)."*) ok "longest incident" ;; *) no "longest: $out" ;; esac
case "$out" in *"Siguen abiertos: 1."*) ok "open now" ;; *) no "open now: $out" ;; esac
case "$out" in *"Última copia de seguridad: hace 5 h."*) ok "backup age" ;; *) no "backup: $out" ;; esac
case "$out" in *"las sesiones"*) no "sessions that did nothing: $out" ;; *) ok "nothing about the sessions when they did nothing" ;; esac
if [[ -e "$T/sent" ]]; then no "dry run sent something"; else ok "dry run sends nothing"; fi
SUMMARY_NOW=$NOW "$T/bin/weekly-summary.sh" > /dev/null
eq "$(wc -l < "$T/times" | tr -d ' ')" 1 "a real run sends exactly one message"
# what the sessions did and was not told one by one: of the week, and what ended well
{ echo '{"ended":"2026-10-24T10:00:00Z","result":"ok"}'; echo '{"ended":"2026-10-24T11:00:00Z","result":"reverted"}'; echo '{"ended":"2026-10-01T10:00:00Z","result":"ok"}'; echo torn; } > "$T/state/switches.jsonl"
{ echo '{"ended":"","code":null}'; echo '{"ended":"2026-10-24T10:00:00Z","code":0}'; echo '{"ended":"2026-10-25T10:00:00Z","code":0}'; echo '{"ended":"2026-10-25T10:00:00Z","code":1}'; } > "$T/state/tasks.jsonl"
out="$(SUMMARY_NOW=$NOW "$T/bin/weekly-summary.sh" --dry-run)"
case "$out" in *"Ajustes que cambiaron las sesiones: 1. Tareas que corrieron sin fallos: 2."*) ok "what the sessions did" ;; *) no "sessions: $out" ;; esac
rm -f "$T/state/switches.jsonl" "$T/state/tasks.jsonl"
# the first word about the disk is here, from 70 %
df() { :; }; mkdir -p "$T/fake"; printf '#!/bin/sh\necho h; echo "x 100 72 28 72%% /"\n' > "$T/fake/df"; chmod +x "$T/fake/df"
out="$(PATH="$T/fake:$PATH" SUMMARY_NOW=$NOW "$T/bin/weekly-summary.sh" --dry-run)"
case "$out" in *"Disco: al 72 %. Va llegando al límite: díselo a Seguridad."*) ok "the disk, from 70 %" ;; *) no "disk: $out" ;; esac
# until when it lasts (OPS-041): the day a copy cannot be tested any more
eq "$(cat "$T/asked")" 68 "the room it is asked about: what is free and what a running test gives back"
printf '#!/bin/sh\necho h; echo "x 100 52 48 52%% /"\n' > "$T/fake/df"
out="$(DAYS=37 PATH="$T/fake:$PATH" SUMMARY_NOW=$NOW "$T/bin/weekly-summary.sh" --dry-run)"
case "$out" in *"Disco: al 52 %. A este ritmo alcanza hasta el 2 de diciembre. Última copia"*) ok "until when it lasts" ;; *) no "lasts: $out" ;; esac
out="$(DAYS=0 PATH="$T/fake:$PATH" SUMMARY_NOW=$NOW "$T/bin/weekly-summary.sh" --dry-run)"
case "$out" in *"Disco: al 52 %. Ya no caben las pruebas de las copias: hace falta uno más grande. Díselo a Seguridad. Última copia"*) ok "it does not last" ;; *) no "it does not last: $out" ;; esac
out="$(PATH="$T/fake:$PATH" SUMMARY_NOW=$NOW "$T/bin/weekly-summary.sh" --dry-run)"
case "$out" in *"Disco: al 52 %. Última copia"*) ok "when it cannot tell, it does not" ;; *) no "cannot tell: $out" ;; esac
# a torn last line (power cut) and junk in the register must not turn the week into "0 incidents"
cp "$T/state/incidents.jsonl" "$T/register.good"
printf 'basura que no es json\n[1,2]\n' >> "$T/state/incidents.jsonl"; printf '{"at":"2026-10-25T11:00:00Z","event":"op' >> "$T/state/incidents.jsonl"
out="$(SUMMARY_NOW=$NOW "$T/bin/weekly-summary.sh" --dry-run)"
case "$out" in *"graves: 1. Importantes: 2. Menores: 1."*"Resueltos: 2."*"El más largo: «el disco del servidor va por el 83 %», 120 minutos"*) ok "junk and a torn line in the register: the counts are the same" ;; *) no "junk: $out" ;; esac
rm -f "$T/state/incidents.jsonl" "$T/sent"
out="$(SUMMARY_NOW=$NOW "$T/bin/weekly-summary.sh" --dry-run)"
case "$out" in *"Ningún aviso nuevo."*) ok "quiet week without a register" ;; *) no "quiet week: $out" ;; esac
echo; echo "RESULT: $PASS ok, $FAIL failed"; exit $(( FAIL > 0 ))
