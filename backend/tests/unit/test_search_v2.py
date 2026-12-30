"""IA-078 / IA-081: the pure parts of the search v2 (C-10) and of ``scripts.search_index`` - no database.

The contract itself (examples, projection, no leak, versions) is covered by the generic tests of IA-057
(``test_intelligence_contract_*.py``) since C-10 is registered; the queries by ``tests/integration/test_search_index.py``.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from importlib import import_module
from typing import cast

import psycopg
import pytest
from scripts import db_maintenance, search_index
from scripts.search_index import build_parser, in_quiet_window, refusal

from fbi.api.contracts.intelligence.registry import CATALOGUE, by_id
from fbi.api.contracts.intelligence.search import (
    GROUPS,
    KIND_GROUP,
    SearchGroups,
    SearchV2,
    SearchV2Private,
)
from fbi.api.repositories import search_v2 as repo
from fbi.api.services import search_v2 as service

AT = datetime(2026, 11, 21, 16, 42, tzinfo=UTC)


def test_c10_is_registered_with_its_two_routes() -> None:
    spec = by_id()["C-10"]
    assert (spec.public, spec.private) == (SearchV2, SearchV2Private)
    assert spec.version == "1.2.0"  # C-10 1.2 (IA-638): the reader's country, in the request and in the answer; 1.1: localized names and the senior team first
    assert spec.public_routes == CATALOGUE["C-10"].public == ("/api/v1/search/v2",)
    assert spec.private_routes == CATALOGUE["C-10"].private == ("/api/v1/admin/search/v2",)


def test_the_groups_are_the_ux_contracts_in_its_order() -> None:
    # Equipos, Selecciones, Jugadores, Competiciones, Entrenadores, Árbitros, Estadios, Partidos, Noticias.
    assert tuple(SearchGroups.model_fields) == GROUPS
    assert set(KIND_GROUP.values()) == set(GROUPS) - {"fixtures", "news"}


def test_the_old_search_contract_is_untouched() -> None:
    hit = import_module("fbi.api.contracts.search").SearchHit
    assert set(hit.model_fields) == {"type", "id", "label", "sublabel"}
    assert hit.model_fields["type"].annotation.__args__ == ("fixture", "team", "competition")


@pytest.mark.parametrize(("raw", "clean"), [("  Real   Madrid ", "Real Madrid"), ("a\tb\nc", "a b c"),
                                            ("x" * 80, "x" * 60)])
def test_the_query_is_cleaned(raw: str, clean: str) -> None:
    assert service.clean_query(raw) == clean


@pytest.mark.parametrize(("key", "words", "trigrams"), [
    ("ac", False, False), ("mes", True, False), ("mesi", True, True), ("j r", True, False), ("jam rod", True, True),
])
def test_which_passes_run(key: str, words: bool, trigrams: bool) -> None:
    assert repo.passes_for(key) == (words, trigrams)


def test_the_prefix_is_a_bound_like_pattern_with_its_wildcards_escaped() -> None:
    assert repo.like_prefix("atletico") == "atletico%"
    assert repo.like_prefix("a%b_c\\") == "a\\%b\\_c\\\\%"


def test_the_thresholds_are_the_plans() -> None:
    assert repo.TRIGRAM_THRESHOLD == 0.6  # AD-I02: initial 0.6; the lab of 17-nov-2026 kept it (0.5 / 0.45 found no more)
    assert 0 < repo.SUGGEST_THRESHOLD < repo.TRIGRAM_THRESHOLD


def test_freshness_says_when_the_index_is_missing_or_old() -> None:
    assert service._freshness(AT, False, None).stale_reason == "indice_sin_construir"
    assert service._freshness(AT, True, AT - timedelta(days=8)).stale_reason == "indice_antiguo"
    fresh = service._freshness(AT, True, AT - timedelta(hours=3))
    assert not fresh.stale and fresh.stale_reason is None


def test_the_sql_is_static_and_parametrised() -> None:
    for sql in (repo.ENTITIES_SQL, repo.FIRST_TIER_SQL, repo.NAMES_NOW_SQL, repo.FIXTURES_SQL, repo.SUGGEST_SQL, repo.STATE_SQL):
        assert "{" not in sql, "no formatting into the SQL text"
    assert "%(key)s" in repo.ENTITIES_SQL and "%(prefix)s" in repo.ENTITIES_SQL


# ── scripts.search_index ─────────────────────────────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("argv", [["status"], ["refresh"], ["refresh", "--apply"], ["refresh", "--apply", "--force"]])
def test_every_command_parses(argv: list[str]) -> None:
    assert build_parser().parse_args(argv).command == argv[0]


def test_refresh_is_a_dry_run_unless_asked() -> None:
    args = build_parser().parse_args(["refresh"])
    assert args.apply is False and args.force is False


@pytest.mark.parametrize(("hour", "minute", "quiet"), [(3, 49, False), (3, 50, True), (4, 59, True), (5, 0, False),
                                                       (16, 0, False)])
def test_the_night_window_is_kept(hour: int, minute: int, quiet: bool) -> None:
    assert in_quiet_window(datetime(2026, 11, 21, hour, minute, tzinfo=UTC)) is quiet


def test_the_refresh_refuses_the_window_and_an_open_fixtures_sync() -> None:
    assert refusal(datetime(2026, 11, 21, 4, 0, tzinfo=UTC), 0) is not None
    assert refusal(datetime(2026, 11, 21, 12, 0, tzinfo=UTC), 1) == "1 fixtures_sync run(s) open"
    assert refusal(datetime(2026, 11, 21, 12, 0, tzinfo=UTC), 0) is None


# ── IA-502: the index of every day and the name of today ────────────────────────────────────────────────────────────

def test_a_hit_shows_the_name_its_page_shows() -> None:
    row = {"kind": "team", "entity_id": 7, "label": "Popayan", "sublabel": None, "matched_name": "Popayan", "alias_type": "official",
           "pass": 0, "score": 1.0, "popularity": 3, "rank": 1.2}
    assert (service._hit(row, "Boca Juniors de Cali").label, service._hit(row, "Boca Juniors de Cali").matched) == (
        "Boca Juniors de Cali", "Popayan"), "found by the name the index has, shown by the one of its page"
    assert service._hit(row).label == "Popayan"


def _row(entity: int, label: str, popularity: float, *, kind: str = "team", country: str | None = "India") -> dict[str, object]:
    return {"kind": kind, "entity_id": entity, "label": label, "sublabel": country, "popularity": popularity}


def test_a_club_the_provider_has_under_two_ids_is_told_once() -> None:
    """IA-506: East Bengal's league is filed under one id and its Asian matches under another."""
    asia, league, other = _row(1, "East Bengal", 7), _row(2, "East Bengal II", 32), _row(3, "Bengaluru", 40)
    names = {("team", 2): "East Bengal"}  # the index still has the provider's name
    assert service.one_per_club([asia, other, league], names) == [league, other], "the one that plays, in the place of the best placed"
    assert service.one_per_club([league, asia], names) == [league]
    assert service.one_per_club([asia, league], {}) == [asia, league], "two names are two clubs"
    dotted, plain = _row(4, "St. Blazey", 1, country="England"), _row(5, "St Blazey", 0, country="England")
    assert service.one_per_club([plain, dotted], {}) == [dotted]


@pytest.mark.parametrize("pair", [
    (_row(1, "River Plate", 9, country="Argentina"), _row(2, "River Plate", 3, country="Uruguay")),
    (_row(1, "Independiente", 9, country=None), _row(2, "Independiente", 3, country=None)),  # nobody says they are of one country
    (_row(1, "East Bengal", 9), _row(2, "East Bengal W", 3)),
    (_row(1, "India", 9, kind="national_team"), _row(2, "India", 3, kind="national_team")),
    (_row(1, "J. Singh", 9, kind="player"), _row(2, "J. Singh", 3, kind="player")),
])
def test_two_that_may_not_be_the_same_club_are_both_told(pair: tuple[dict[str, object], dict[str, object]]) -> None:
    assert service.one_per_club(list(pair), {}) == list(pair)


class _Conn:
    def __enter__(self) -> _Conn:
        return self

    def __exit__(self, *_: object) -> None:
        return None

    def commit(self) -> None:
        return None


def _step(done: list[str], name: str) -> Callable[..., int]:
    def run(*_: object, **kw: object) -> int:
        done.append(f"{name} {kw['apply']}" if "apply" in kw else name)
        return 0
    return run


@pytest.mark.parametrize(("argv", "steps"), [
    (["all", "--confirm"], ["partitions", "retention", "search True"]), (["all"], ["partitions", "retention", "search False"]),
    (["search", "--confirm"], ["search True"]), (["retention"], ["retention"])])
def test_the_daily_maintenance_refreshes_the_index_last(monkeypatch: pytest.MonkeyPatch, argv: list[str], steps: list[str]) -> None:
    done: list[str] = []
    monkeypatch.setattr("sys.argv", ["db_maintenance", *argv])
    monkeypatch.setattr("psycopg.connect", lambda *_, **__: _Conn())
    monkeypatch.setattr(db_maintenance, "cmd_partitions", _step(done, "partitions"))
    monkeypatch.setattr(db_maintenance, "cmd_retention", _step(done, "retention"))
    monkeypatch.setattr(search_index, "refresh", _step(done, "search"))
    assert db_maintenance.main() == 0 and done == steps


@pytest.mark.parametrize(("refresh", "exit_"), [(0, 0), (search_index.REFUSED, 0), (1, 1)])
def test_a_day_the_index_may_not_run_is_no_failure_and_a_failure_is_told(monkeypatch: pytest.MonkeyPatch, refresh: int, exit_: int) -> None:
    monkeypatch.setattr(search_index, "refresh", lambda *_, **__: refresh)
    assert db_maintenance.cmd_search(cast("psycopg.Connection", _Conn()), confirm=True) == exit_


# ── C-10 1.1: the senior national team first ─────────────────────────────────────────────────────────────────────────

def test_the_senior_national_team_comes_first_unless_the_query_asks_for_a_junior_one() -> None:
    sql = repo.ENTITIES_SQL
    assert "ORDER BY junior, rank DESC, length(label), label, entity_id" in sql
    assert "b.kind = 'national_team' AND NOT q.asks_junior AND b.label ~ ' (W|U[0-9][0-9])( |$)'" in sql
    assert "sub ?[0-9][0-9]" in sql and "femenina" in sql and "women" in sql
    assert sql.rstrip().endswith("ORDER BY kind, rn")  # the junior flag orders, it is never selected
    assert "junior" not in sql.split("SELECT kind, entity_id, label")[1].split("FROM ranked")[0]
