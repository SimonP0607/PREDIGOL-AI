#!/usr/bin/env bash
# Where the readers pay: the name, the Bre-B key and the picture of the QR that the owner publishes (SEG-052). They are written here, by root of the server and by no page
# of PrediGol: whoever got into the console, or into the API, could not send what the readers pay to another account.
#
#   predigolctl payment show    what is published, said by the API itself: one line of JSON
#   predigolctl payment set     he types it. Or his computer sends it on stdin («Mis datos de cobro», docs/owner/DATOS_DE_COBRO_SEG_051.md), as one JSON:
#                               {"holder": "...", "breb_key": "..." or null, "qr": the picture in base64, null for none, "same" for the one there is}
#
# The API reads the file again on every request: nothing starts anew. It is put in place at once and the API is asked what it reads there; if it is not that, what was there
# before comes back. The owner is told on his phone every time, at any hour: if it was not him, somebody is taking his money. What was published each day stays in
# state/payment/, and the folder is one of those whose change by hand is an alert (config.drift, bin/alerts_checks.sh).
# It answers with one line of JSON: {"ok": true, ...what `show` says} or {"ok": false, "why": "..."} in words the owner reads. Nothing of it goes into a log.
# Exit: 0 published, or it was already so | 1 refused, and everything is as it was | 2 usage
set -Eeuo pipefail
HERE="$(dirname "$(readlink -f "$0")")"
# shellcheck source=bin/lib.sh
. "$HERE/lib.sh"
umask 077

DIR="$PREDIGOL_DATA/payment"     # inside the API it is /app/data/payment, read only
FILE="$DIR/pago.json"
KEPT="$STATE/payment"
QR_MAX=2000000
IN_MAX=2700000                   # the picture in base64, and the rest
MEMORY="${PAYMENT_MEMORY:-/run}"

no() { jq -nc --arg why "$1" '{ok: false, why: $why}'; exit 1; }
read -r -d '' ASK <<'PY' || true
import json
from fbi.customer import payment_requests as p
f = p.info()
print(json.dumps({"holder": f and f.holder, "breb_key": f and f.breb_key, "qr": bool(f and f.has_qr), "locks": p.locks()}))
PY
shown() { docker exec predigol-api python -c "$ASK" < /dev/null 2> /dev/null | tail -n 1 | jq -ce 'select(type == "object" and has("locks"))'; }

picture_kind() {  # what its first bytes say it is; the name it came with says nothing
  case "$(head -c 12 "$1" | od -An -tx1 | tr -d ' \n')" in
    89504e470d0a1a0a*) echo png ;;
    ffd8ff*) echo jpg ;;
    52494646????????57454250) echo webp ;;
    *) return 1 ;;
  esac
}

cmd_set() {
  local work holder key qr="" kind was="" now
  work="$(mktemp -d "$MEMORY/predigol-payment.XXXXXX")"
  # shellcheck disable=SC2064
  trap "rm -rf '$work'" EXIT
  if [[ -t 0 ]]; then
    read -rp 'A nombre de quién sale el pago: ' holder
    read -rp 'Llave Bre-B (solo Enter, si no hay): ' key
    jq -n --arg h "$holder" --arg k "$key" '{holder: $h, breb_key: $k, qr: "same"}' > "$work/in"
  else head -c $(( IN_MAX + 1 )) > "$work/in"; fi
  (( $(stat -c %s "$work/in") <= IN_MAX )) || no "La imagen del QR pasa de 2 MB. Elige una más pequeña"
  jq -es 'length == 1 and (.[0] | type == "object")' "$work/in" > /dev/null 2>&1 || no "Los datos no llegaron enteros. Inténtalo otra vez"

  holder="$(jq -r '.holder | if type == "string" then gsub("\\s+"; " ") | sub("^ "; "") | sub(" $"; "") else "" end' "$work/in")"
  key="$(jq -r '.breb_key | if type == "string" then gsub("\\s+"; "") else "" end' "$work/in")"
  jq -ne --arg h "$holder" '$h | test("^[\\p{L}\\p{M}0-9 .,&\u0027\u2019-]{3,80}$") and test("\\p{L}{2}")' > /dev/null || no "Escribe a nombre de quién sale el pago: entre 3 y 80 letras, sin signos raros"
  [[ -z "$key" ]] || jq -ne --arg k "$key" '$k | test("^[\\p{L}\\p{M}0-9@._+-]{4,60}$")' > /dev/null || no "Eso no parece una llave Bre-B: es tu celular, tu cédula, tu correo o la que empieza por @"

  case "$(jq -r '.qr | if . == null then "none" elif . == "same" then "same" elif type == "string" then "new" else "bad" end' "$work/in")" in
    none) ;;
    same) qr="$(jq -r '.qr // ""' "$FILE" 2> /dev/null || true)" ;;
    new)
      jq -r .qr "$work/in" | base64 -d > "$work/qr" 2> /dev/null || no "La imagen del QR no llegó entera. Inténtalo otra vez"
      (( $(stat -c %s "$work/qr") <= QR_MAX )) || no "La imagen del QR pasa de 2 MB. Elige una más pequeña"
      kind="$(picture_kind "$work/qr")" || no "Ese fichero no es una imagen PNG, JPG o WebP"
      qr="qr-$(sha256sum < "$work/qr" | cut -c1-16).$kind" ;;
    *) no "Los datos no llegaron enteros. Inténtalo otra vez" ;;
  esac
  [[ -n "$key" || -n "$qr" ]] || no "Falta por dónde te pagan: la llave Bre-B, la imagen del QR o las dos"

  exec 9> "$STATE/payment.lock"
  flock -n 9 || no "Ya se están publicando unos datos. Espera un momento"
  install -d -m 0755 "$DIR"
  install -d -m 0700 "$KEPT"
  [[ ! -s "$work/qr" ]] || { install -m 0644 "$work/qr" "$DIR/.$qr" && mv -f "$DIR/.$qr" "$DIR/$qr"; }
  jq -nc --arg h "$holder" --arg k "$key" --arg q "$qr" 'def or_null: if . == "" then null else . end; {holder: $h, breb_key: ($k | or_null), qr: ($q | or_null)}' > "$work/new"
  if [[ -e "$FILE" ]]; then
    cat "$FILE" > "$work/was"; was=1
    if cmp -s "$work/was" "$work/new" && now="$(shown)"; then jq -c '{ok: true, same: true} + .' <<< "$now"; return 0; fi
  fi
  put "$work/new"
  # said by whoever shows it to the readers, and not by what was written
  if ! now="$(shown)" || ! jq -ne --argjson now "$now" --slurpfile new "$work/new" '$now.holder == $new[0].holder and $now.breb_key == $new[0].breb_key and $now.qr == ($new[0].qr != null)' > /dev/null; then
    if [[ -n "$was" ]]; then put "$work/was"; else rm -f "$FILE"; fi
    no "El servidor no los tomó y todo sigue como antes. Díselo a Seguridad"
  fi
  cat "$work/new" > "$KEPT/$(date -u +%Y%m%dT%H%M%SZ).json"
  jq -c '{ok: true, same: false} + .' <<< "$now"
  "$HERE/config-baseline.sh" > /dev/null 2>&1 || true
  LOUD=1 notify "Tus datos de cobro ya están publicados: a nombre de $holder${key:+, llave que termina en ${key: -4}}${qr:+, con la imagen del QR}. Si no los cambiaste tú, díselo a Seguridad ahora."
}
put() { install -m 0644 "$1" "$DIR/.pago.json" && mv -f "$DIR/.pago.json" "$FILE"; }

case "${1:-}" in
  show) (( $# == 1 )) || exit 2; shown || no "La página no contesta ahora. Inténtalo en unos minutos" ;;
  set) (( $# == 1 )) || exit 2; cmd_set ;;
  *) sed -n '5,8p' "$0" | sed 's/^# \{0,1\}//' >&2; exit 2 ;;
esac
