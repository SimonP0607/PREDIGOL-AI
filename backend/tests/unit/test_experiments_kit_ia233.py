"""IA-233 (RP-1.6 and RP-8.3): the server kit of the experiments runner keeps the conditions the owner gave for running it while matches are on
(27-nov-2026): a process of its own, apart from the worker, with ceilings of memory, CPU, time and concurrency, that does not start during a
deploy. None of that needs a server to check: the kit is text."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import yaml

from fbi.research import launcher

BACKEND = Path(__file__).resolve().parents[2]
VPS = BACKEND / "deploy" / "vps"
SCRIPT = VPS / "bin" / "experiments-run.sh"
QUIET = BACKEND / "deploy" / "release" / "templates" / "server" / "quiet.sh"


def compose() -> dict[str, Any]:
    doc: dict[str, Any] = yaml.safe_load((VPS / "docker-compose.yml").read_text(encoding="utf-8"))
    return doc


def default_of(value: str) -> str:
    """``${NAME:-default}`` -> ``default``."""
    found = re.fullmatch(r"\$\{[A-Z_]+:-([^}]+)\}", str(value))
    assert found is not None, value
    return found.group(1)


def test_the_experiments_have_a_container_of_their_own_with_hard_limits() -> None:
    services = compose()["services"]
    mine, ops, worker = services["experiments"], services["ops"], services["worker"]
    assert mine["container_name"] == "predigol-experiments" != worker["container_name"], "never inside the worker"
    assert mine["profiles"] == ["ops"] and mine["restart"] == "no", "it only exists while a launch runs"
    assert mine["image"] == ops["image"], "the same code and the same app.env as operations"
    assert {k: v for k, v in mine["environment"].items() if k != "FBI_DATABASE_URL"} == \
        {k: v for k, v in ops["environment"].items() if k != "FBI_DATABASE_URL"}, "the same settings but the database role (SEG-010)"
    assert float(default_of(mine["cpus"])) <= 1, "one CPU at most: the API, the worker and the database keep theirs during a match"
    limit = default_of(mine["mem_limit"])
    assert limit.endswith("m")
    job = launcher.JOBS["experiments_due"]
    assert job.memory_mb == 1536 and job.timeout_s <= 3600, "the ceilings the owner approved"
    assert job.memory_mb < int(limit[:-1]) <= 2048, "the launcher ends the experiment first and says why; the container is the hard stop"


def test_the_script_runs_the_listed_job_in_that_container_and_never_during_a_deploy() -> None:
    text = SCRIPT.read_text(encoding="utf-8")
    code = "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("#"))
    assert 'JOB=experiments_due' in code and "experiments_due" in launcher.JOBS
    assert re.search(r'^experiments python -m scripts\.experiment_run "\$JOB" --allow-match-hours "\$@"', code, flags=re.M), \
        "the experiments' container, the launcher and the owner's order for match hours"
    assert "\nops python" not in code and "predigol-worker" not in code, "neither the plain operations container nor the worker"
    assert "exclusive experiments" in code, "one at a time on the host too"
    assert code.index("if deploying; then") < code.index("experiments python"), "a deploy in course: nothing starts"
    assert "exclusive experiments" in code and "exclusive research" not in code, "its own lock: the weekly research's is the database's"
    lib = (VPS / "bin" / "lib.sh").read_text(encoding="utf-8")
    assert re.search(r"^experiments\(\) \{\n  compose --profile ops run --rm --no-deps -T experiments ", lib, flags=re.M)


def test_the_timer_fires_once_a_day_away_from_the_fixed_passes() -> None:
    timer = (VPS / "systemd" / "predigol-experiments.timer").read_text(encoding="utf-8")
    assert re.search(r"^OnCalendar=\*-\*-\* 09:40:00 UTC$", timer, flags=re.M)
    busy = {"03:30", "04:15", "05:30", "05:44", "06:00", "07:20", "08:00", "08:30", "09:20", "10:58"}
    assert "09:40" not in busy, "pitr, backup, maintenance, the worker's morning passes, the weekly research and the fixtures sync"
    service = (VPS / "systemd" / "predigol-experiments.service").read_text(encoding="utf-8")
    seconds = int(re.search(r"^TimeoutStartSec=(\d+)$", service, flags=re.M).group(1))  # type: ignore[union-attr]
    assert seconds > launcher.JOBS["experiments_due"].timeout_s, "systemd waits longer than the launcher's own ceiling of time"
    assert "Type=oneshot" in service and "/bin/experiments-run.sh" in service


def test_a_deploy_waits_for_a_running_experiment_but_not_for_its_daily_timer() -> None:
    text = QUIET.read_text(encoding="utf-8")
    locks = re.search(r'^HEAVY_LOCKS="([^"]+)"$', text, flags=re.M)
    services = re.search(r'^HEAVY_SERVICES="([^"]+)"$', text, flags=re.M)
    assert locks is not None and services is not None
    assert "experiments" in locks.group(1).split(), "the lock bin/experiments-run.sh holds while it runs"
    assert "predigol-experiments" not in services.group(1).split(), \
        "a timer that elapses every day must not make every deploy of that hour wait: the lock is what is watched"
    assert "predigol-research" in services.group(1).split(), "the weekly research keeps its place"


def test_the_owner_has_the_command_and_the_order_of_activation() -> None:
    ctl = (VPS / "bin" / "predigolctl").read_text(encoding="utf-8")
    assert re.search(r'^\s+experiments\) shift; exec "\$BIN/experiments-run\.sh" "\$@" ;;$', ctl, flags=re.M)
    doc = (BACKEND / "docs" / "owner" / "IA_173_LANZADOR_EXPERIMENTOS.md").read_text(encoding="utf-8")
    for word in (launcher.RUNNER_SWITCH, "predigol-experiments.timer", "predigol-research.timer", launcher.DELEGATED, "Vuelta atrás"):
        assert word in doc, word
    assert doc.index(f"`{launcher.RUNNER_SWITCH}=ops` con el kit auditado") < doc.index("systemctl enable --now predigol-research.timer`."), \
        "the switch first, the weekly timer after: the two never run the same research"


def test_seg010_the_experiments_and_the_weekly_research_connect_as_the_worker_never_as_the_owner() -> None:
    """H-NEW-02: the container runs code of analysis every day (pandas, statsmodels, the experiments): it connects with the worker's role,
    whose privileges are what the experiments use (tests/integration/test_db_roles.py), and never with the owner's. ``ops`` keeps the owner
    for migrations and maintenance, and the weekly research no longer runs there."""
    services = compose()["services"]
    mine, ops, worker = services["experiments"], services["ops"], services["worker"]
    assert mine["environment"]["FBI_DATABASE_URL"] == worker["environment"]["FBI_DATABASE_URL"] == \
        "postgresql+psycopg://predigol_worker:${POSTGRES_WORKER_PASSWORD}@postgres:5432/fbi"
    assert "://fbi:" not in mine["environment"]["FBI_DATABASE_URL"] and "${POSTGRES_PASSWORD}" not in mine["environment"]["FBI_DATABASE_URL"]
    assert ops["environment"]["FBI_DATABASE_URL"].startswith("postgresql+psycopg://fbi:"), "operations is still the owner's"
    research = (VPS / "bin" / "research-run.sh").read_text(encoding="utf-8")
    code = "\n".join(line for line in research.splitlines() if not line.lstrip().startswith("#"))
    assert re.search(r'^experiments python -m scripts\.experiment_run "\$JOB" --memory-mb 1536 "\$@"', code, flags=re.M)
    assert "\nops " not in code, "never the owner's container"
    limit = int(default_of(mine["mem_limit"])[:-1])
    assert limit > 1536, "the launcher ends the research first (its own 2048 MB would be over the container's limit), and says why"
