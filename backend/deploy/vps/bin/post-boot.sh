#!/usr/bin/env bash
# After the server starts (predigol-post-boot.service): mend the logs that a power cut left unreadable, wait for the stack to come up on its own, and have the monitor look at it.
# It is the monitor that tells the owner that the server started again and how it came back (host.restarted, OPS-045): every five minutes, until it reaches him. Told from here it was
# lost on 29 Dec 2026, when the network took longer than the server. The worker's catch-up, anchored on the run ledger, recovers what fell due while the server was down; nothing
# here re-runs anything.
set -Euo pipefail
# shellcheck source=bin/lib.sh
. "$(dirname "$0")/lib.sh"

mapfile -t logs < <(docker ps -aq --filter 'name=^predigol-' | xargs -r docker inspect -f '{{.LogPath}}' 2> /dev/null)
if (( ${#logs[@]} )); then "$(dirname "$0")/logs-mend" "${logs[@]}" "${logs[@]/%/.1}" || true; fi

log "post-boot: waiting for the stack (up to 10 min)"
for _ in $(seq 1 60); do
  healthy=1
  for svc in postgres api web caddy; do
    st="$(docker inspect -f '{{.State.Status}} {{if .State.Health}}{{.State.Health.Status}}{{end}}' "predigol-$svc" 2> /dev/null || echo missing)"
    [[ "$st" == "running healthy" || "$st" == "running " ]] || healthy=0
  done
  (( healthy )) && break
  sleep 10
done
POST_BOOT=1 "$(dirname "$0")/healthcheck.sh"
exit 0
