#!/usr/bin/env bash
# What an AUTOMATIC deploy (plan CI/CD, CI-007) would release, and whether it may release anything at all.
#
#   backend/deploy/release/ci_auto_plan.sh HOST COMMIT        (HOST = predigol-gh in CI; "local" reads $PREDIGOL_APP_DIR, for the tests)
#
# For each part (backend, web) it fetches the commit production runs (read-only, through the door) and checks two things:
#   1. LINEAGE   the release commit says "(monorepo SHA12)": that SHA must be a commit of THIS repository and an ancestor of COMMIT. If it is
#                not, somebody released from outside GitHub (or main lost what production runs) and an automatic deploy would put production
#                back to what main holds: it refuses (exit 1) until that work is merged into main.
#   2. CHANGE    the part's folder at COMMIT differs from the tree production runs.
#   3. ROOT CODE nothing the server runs as root changed since what production runs (SEG-006; see below).
# Last line of stdout: PARTS=backend,web | PARTS=backend | PARTS=web | PARTS=none. Everything else goes to stderr.
set -Eeuo pipefail
HOST="${1:?host}" HEAD_REF="${2:?commit}"
APP="${PREDIGOL_APP_DIR:-/opt/predigol}"
head="$(git rev-parse --verify "$HEAD_REF^{commit}")"
changed=()
INFRA_PATHS=(backend/deploy/vps/bin backend/deploy/vps/systemd backend/deploy/vps/docker-compose.yml backend/deploy/vps/Caddyfile
  backend/deploy/vps/caddy backend/deploy/vps/postgres backend/deploy/release/templates backend/Dockerfile web/Dockerfile)
for part in backend web; do
  if [[ "$HOST" == "local" ]]; then git fetch -q "$APP/$part" HEAD; else git fetch -q "$HOST:$APP/$part" HEAD; fi
  prod="$(git rev-parse FETCH_HEAD)"
  subject="$(git log -1 --format=%s "$prod")"
  if [[ ! "$subject" =~ \(monorepo\ ([0-9a-f]{12})\)$ ]]; then
    echo "NOT OK: production's $part ($subject) was not cut by the release kit: cannot tell what it holds" >&2; exit 1
  fi
  src="${BASH_REMATCH[1]}"
  full="$(git rev-parse --verify -q "$src^{commit}" 2> /dev/null)" || {
    echo "NOT OK: production's $part was released from $src, which is not in this repository: merge that work into main before an automatic deploy" >&2; exit 1; }
  git merge-base --is-ancestor "$full" "$head" || {
    echo "NOT OK: production's $part was released from $src, which main (${head:0:12}) does not contain: merge that work into main first" >&2; exit 1; }
  # 3. ROOT CODE (H-CI-01, SEG-006): what the server runs AS ROOT - its scripts and timers, the deploy chain, the compose file, the
  #    Caddyfile, the images' Dockerfiles - does not reach production without the owner. If anything of it changed since what
  #    production runs, the automatic deploy refuses and the manual `Deploy` (the owner's approval, environment `production`)
  #    takes it. The repository variable AUTO_DEPLOY_INFRA_REVIEW=false switches this check off.
  if [[ "${AUTO_INFRA_REVIEW:-true}" != false ]]; then
    infra="$(git diff --name-only "$full" "$head" -- "${INFRA_PATHS[@]}" | head -n 20)"
    if [[ -n "$infra" ]]; then
      echo "NOT OK: since what production runs ($part from $src), main changed code the server runs as root:" >&2
      sed 's/^/  /' <<< "$infra" >&2
      echo "  -> this goes through the manual 'Deploy' (the owner's approval); the automatic deploy does not release it" >&2
      exit 1
    fi
  fi
  if [[ "$(git rev-parse "$head:$part")" != "$(git rev-parse "$prod^{tree}")" ]]; then changed+=("$part"); fi
  echo "ok: $part runs ${prod:0:12} (from $src, contained in main); changed: $([[ " ${changed[*]:-} " == *" $part "* ]] && echo yes || echo no)" >&2
done
if [[ ${#changed[@]} -eq 0 ]]; then echo "PARTS=none"; else (IFS=,; echo "PARTS=${changed[*]}"); fi
