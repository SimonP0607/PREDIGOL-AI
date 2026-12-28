#!/usr/bin/env bash
# The experiments of the plan that are due (EXP-E1..E8; job experiments_due of fbi/research/launcher.py) OUTSIDE the worker (plan RP-1.6 and
# RP-8.3, IA-233): predigol-experiments.timer, every day at 09:40 UTC. The launcher runs in the experiments' own container (one CPU and its
# own memory limit: docker-compose.yml), one experiment at a time (database lock, shared with the weekly research), under a ceiling of
# 1536 MB and of one hour, and leaves its row in the book of runs (job experiment_run). It asks the conditions of the plan first: with no
# experiment due it writes nothing and ends in seconds. It never runs while research is frozen for audit.
#
# It runs while matches are on (--allow-match-hours): the owner's order of 27-nov-2026, given for a process isolated from the worker with
# ceilings of memory, CPU, time and concurrency. That is what the container and the launcher are; nothing here touches the worker.
#
#   bin/experiments-run.sh             the experiments that are due
#   bin/experiments-run.sh --dry-run   say what it would do
#   bin/experiments-run.sh --force     run the pass even if the conditions say none is due (a freeze still stops it)
# Exit status: the launcher's (0 done or none due, 1 failed), and 0 when it is refused (another experiment) or a deploy is running.
set -Eeuo pipefail
# shellcheck source=bin/lib.sh
. "$(dirname "$0")/lib.sh"
exclusive experiments

if deploying; then
  log "experiments: a deploy, a rollback or an import is running; it tries again tomorrow"
  exit 0
fi

JOB=experiments_due
trap '(( BASHPID != $$ )) || { log "experiments run FAILED"; notify "Fallaron los experimentos de hoy. La página sigue igual. Díselo a Intelligence."; }' ERR
rc=0
experiments python -m scripts.experiment_run "$JOB" --allow-match-hours "$@" | tee "$STATE/experiments.log" || rc=$?
trap - ERR
if [[ $rc -eq 3 ]]; then log "experiments run refused (another experiment is running): it tries again tomorrow"; exit 0; fi
[[ $rc -eq 0 ]] || { log "experiments run failed (exit $rc)"; notify "Fallaron los experimentos de hoy. La página sigue igual. Díselo a Intelligence."$'\n'"experiments_due, salida $rc"; exit "$rc"; }
log "experiments run done"
