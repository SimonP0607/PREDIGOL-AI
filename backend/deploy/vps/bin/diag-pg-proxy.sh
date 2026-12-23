#!/bin/sh
# The way of the diagnostic account's queries to the database (SEG-025): predigol-diag-pg.service, started by its socket at the first query.
# The database publishes no port and its container changes address when it is made again, so the address is looked for at each start; the proxy ends after a minute
# without a query, and the next one looks again. `address` (as root, before) writes it down; `run` (as nobody in particular) is systemd's own proxy.
set -eu
FILE=/run/predigol-diag-pg/address
case "${1:-}" in
  address)
    ip="$(docker inspect -f '{{range $name, $net := .NetworkSettings.Networks}}{{$net.IPAddress}} {{end}}' predigol-postgres | awk '{ print $1 }')"
    case "$ip" in *.*.*.*) printf '%s\n' "$ip" > "$FILE"; chmod 0644 "$FILE" ;; *) echo "predigol-postgres has no address" >&2; exit 1 ;; esac
    ;;
  run) exec /usr/lib/systemd/systemd-socket-proxyd --connections-max=10 --exit-idle-time=60s "$(cat "$FILE"):5432" ;;
  *) echo "usage: $0 address | run" >&2; exit 2 ;;
esac
