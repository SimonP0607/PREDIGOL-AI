#!/usr/bin/env bash
# The front door reads what the checkout says (SEG-022). Caddy's Caddyfile is a bind mount of ONE file: `git checkout` puts another one in its place and the container
# goes on seeing the old one, so a release that changed it changed nothing until somebody recreated Caddy by hand. `predigolctl deploy` runs this.
#
#   bin/front-door.sh     (predigolctl front-door)
#
# The file travels on stdin to the Caddy that runs (its snippets, caddy/, are a mounted folder: it sees the new ones). Caddy takes it without dropping a request, does
# nothing when nothing changed, and goes on with the one it had when the new one is not valid. After a restart of the container it reads the file of the checkout too.
# Exit 0 it reads what the checkout says, 1 it does not (and the owner is told).
set -Eeuo pipefail
# shellcheck source=bin/lib.sh
. "$(dirname "$(readlink -f "$0")")/lib.sh"
(( $# == 0 )) || { echo "usage: $0" >&2; exit 2; }

if ! said="$(docker exec -i predigol-caddy caddy reload --config - --adapter caddyfile < "$KIT/Caddyfile" 2>&1)"; then
  log "front-door: Caddy did not take the Caddyfile of the checkout and goes on with the one it had: $(tail -n 1 <<< "$said" | cut -c1-400)"
  notify "La entrada de la página no aceptó sus ajustes nuevos y sigue con los de antes: todo funciona. Díselo a Seguridad."$'\n'"predigolctl front-door"
  exit 1
fi
log "front-door: Caddy reads the Caddyfile of the checkout"
