"""RP-6.3: the command that reports the cuts (``scripts/ia_stats_cuts.py``) - what it is asked for reaches the reading, it refuses what it
cannot read before it connects, it connects read-only, and every state and reason the cuts can give is said in the owner's words."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import psycopg
import pytest
from scripts import ia_stats_cuts as script

from fbi.stats import cuts, cuts_report, team
from fbi.stats import rival_strength as rs

AT = "2026-12-01T12:00:00+00:00"


class _Conn:
    def __enter__(self) -> _Conn:
        return self

    def __exit__(self, *exc: object) -> None:
        return None


def test_it_connects_read_only_and_with_a_time_limit() -> None:
    assert "default_transaction_read_only=on" in script.READ_ONLY and "statement_timeout=" in script.READ_ONLY and "TimeZone=UTC" in script.READ_ONLY


def test_the_scopes_are_the_ones_the_nightly_pass_writes() -> None:
    assert set(script.SCOPES) == set(team.SCOPES) and len(script.SCOPES) == len(team.SCOPES)


def test_every_cut_state_and_reason_has_its_words() -> None:
    assert tuple(script.CUT_ES) == cuts_report.CUT_NAMES
    assert set(script.STATE_ES) == {cuts.OK, cuts.INSUFFICIENT, "sin_datos", "sin_documento"}
    assert {*rs.REASONS, cuts.UNREADABLE, cuts.NO_SERIES, cuts.NO_MATCHES, cuts.NOT_IN_DOCUMENTS, "no_document", "after_cutoff", "sin_datos",
            "sin_cobertura"} == set(script.REASON_ES)
    assert set(script.SPLIT_ES) == set(cuts_report.SPLIT_COUNTS)
    assert str(rs.MIN_RATED) in script.REASON_ES[rs.RIVAL_FEW_MATCHES] and str(rs.MIN_TEAMS) in script.REASON_ES[rs.FEW_TEAMS]


@pytest.mark.parametrize("argv", [["--days", "0"], ["--days", "32"], ["--at", "2026-12-01T12:00:00"], ["--at", "ayer"], ["--min-sample", "0"],
                                  ["--team", "5"], ["--season", "5"]])
def test_it_refuses_what_it_cannot_read_before_it_connects(argv: list[str], monkeypatch: pytest.MonkeyPatch,
                                                           capsys: pytest.CaptureFixture[str]) -> None:
    def never(*_a: object, **_k: object) -> None:
        raise AssertionError("it connected")

    monkeypatch.setattr(psycopg, "connect", never)
    assert script.main(["--dsn", "postgresql://nobody@nowhere/none", *argv]) == script.CANNOT
    assert capsys.readouterr().err.startswith("cannot run: ValueError: ")


def test_a_scope_the_pass_does_not_write_is_not_accepted() -> None:
    with pytest.raises(SystemExit):
        script.main(["--dsn", "x", "--scope", "u7"])


def test_a_database_that_cannot_be_read_is_exit_two(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    def down(*_a: object, **_k: object) -> None:
        raise psycopg.OperationalError("connection refused")

    monkeypatch.setattr(psycopg, "connect", down)
    assert script.main(["--dsn", "postgresql://nobody@nowhere/none"]) == script.CANNOT
    assert "cannot run: OperationalError: connection refused" in capsys.readouterr().err


def test_what_it_is_asked_for_reaches_the_reading(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    seen: list[dict[str, Any]] = []
    connected: list[tuple[Any, ...]] = []

    def connect(dsn: str, **kw: Any) -> _Conn:
        connected.append((dsn, kw.get("options")))
        return _Conn()

    def run(conn: Any, **kw: Any) -> dict[str, Any]:
        seen.append(kw)
        return {"team_id": 1}

    monkeypatch.setattr(psycopg, "connect", connect)
    monkeypatch.setattr(script, "run", run)
    assert script.main(["--dsn", "postgresql://u@h/d", "--days", "3", "--at", AT, "--scope", "u10", "--min-sample", "5", "--json"]) == script.OK
    assert script.main(["--dsn", "postgresql://u@h/d", "--team", "1137", "--season", "412", "--at", AT, "--json"]) == script.OK
    assert script.main(["--dsn", "postgresql://u@h/d", "--json"]) == script.OK
    asked, one, default = seen
    assert asked == {"at": datetime(2026, 12, 1, 12, tzinfo=UTC), "days": 3, "scope": "u10", "min_sample": 5, "team": None, "season": None}
    assert (one["team"], one["season"], one["days"], one["scope"], one["min_sample"]) == (1137, 412, 7, "season", cuts.MIN_MATCHES)
    assert (default["days"], default["scope"], default["min_sample"]) == (cuts_report.UPCOMING_DAYS, "season", 3)
    assert abs((datetime.now(UTC) - default["at"]).total_seconds()) < 60, "now when no moment is asked"
    assert connected == [("postgresql://u@h/d", script.READ_ONLY)] * 3
    assert capsys.readouterr().out.count('"team_id": 1') == 3


def test_a_team_and_a_season_ask_for_that_team_and_nothing_else_for_the_coming_days(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[str, dict[str, Any]]] = []

    def one_team(conn: Any, **kw: Any) -> dict[str, Any]:
        calls.append(("one", kw))
        return {"one": True}

    def report(conn: Any, **kw: Any) -> dict[str, Any]:
        calls.append(("report", kw))
        return {"report": True}

    monkeypatch.setattr(cuts_report, "one_team", one_team)
    monkeypatch.setattr(cuts_report, "report", report)
    at = datetime(2026, 12, 1, 12, tzinfo=UTC)
    assert script.run(object(), at=at, days=5, scope="u5", min_sample=4, team=9, season=7) == {"one": True}  # type: ignore[arg-type]
    assert script.run(object(), at=at, days=5, scope="u5", min_sample=4, team=None, season=None) == {"report": True}  # type: ignore[arg-type]
    assert calls == [("one", {"team_id": 9, "competition_season_id": 7, "at": at, "scope": "u5", "min_sample": 4}),
                     ("report", {"at": at, "days": 5, "scope": "u5", "min_sample": 4})]


REPORT: dict[str, Any] = {
    "version": "stats-cuts-report-v1", "cuts_version": "stats-cuts-v2", "strength_version": "rival-strength-v1", "as_of": AT, "days": 7,
    "scope": "season", "min_sample": 3, "min_rated": 10, "min_teams": 8, "matches": 120, "teams": 236, "seasons": 31,
    "seasons_without_strength_run": 0, "elo_runs": ["elo-v2.0:412"],
    "cuts": {"home": {"ok": 200, "insuficiente": 30, "sin_documento": 6}, "away": {"ok": 198, "insuficiente": 32, "sin_documento": 6},
             "halves": {"ok": 180, "sin_datos": 50, "sin_documento": 6}, "rival_top": {"ok": 150, "insuficiente": 60, "sin_datos": 26},
             "rival_mid": {"ok": 140, "insuficiente": 70, "sin_datos": 26}, "rival_bottom": {"ok": 145, "insuficiente": 65, "sin_datos": 26}},
    "available_per_team": {"mean": 4.292, "distribution": {"0": 6, "1": 10, "2": 20, "3": 30, "4": 40, "5": 50, "6": 80}},
    "available_per_match": {"mean": 8.6},
    "rival_split": {"by_state": {"ok": 205, "insuficiente": 5, "sin_datos": 20, "sin_documento": 6},
                    "by_reason": {rs.RIVAL_FEW_MATCHES: 12, rs.FEW_TEAMS: 8, "no_document": 6}, "series_matches": 4000, "placed": 3500,
                    "placed_share": 0.875, "by_third": {"top": 1200, "mid": 1150, "bottom": 1150},
                    "left_out": {rs.RIVAL_FEW_MATCHES: 300, rs.RIVAL_UNRATED: 150, rs.FEW_TEAMS: 50}},
}


def test_the_report_in_the_owners_words() -> None:
    said = script.render(REPORT)
    lines = said.splitlines()
    assert lines[0] == ("Cortes de las estadísticas · stats-cuts-report-v1 (stats-cuts-v2, rival-strength-v1) · momento 2026-12-01T12:00:00+00:00 · "
                        "próximos 7 días · ámbito season · muestra mínima 3")
    assert "Partidos: 120 · equipos: 236 · competiciones-temporada: 31 (sin corrida de fuerza a ese momento: 0)" in lines[1]
    assert lines[1].endswith("corridas de fuerza leídas: elo-v2.0:412")
    assert "Cortes disponibles (de 6 por equipo): media por equipo 4.292 · media por partido 8.6 (de 12)" in lines[2]
    assert lines[2].endswith("0 → 6, 1 → 10, 2 → 20, 3 → 30, 4 → 40, 5 → 50, 6 → 80")
    assert lines[3] == "    en casa: disponible 200, muestra insuficiente 30, sin documento 6"
    assert lines[6] == "    contra el tercio fuerte: disponible 150, muestra insuficiente 60, sin datos 26"
    assert lines[9] == ("  Reparto por fuerza del rival: partidos de las series 4000 · colocados en un tercio 3500 (87.5 %) · contra el tercio fuerte "
                        "1200 · contra el tercio medio 1150 · contra el tercio flojo 1150")
    assert lines[10] == ("    Partidos sin colocar, por motivo: el rival tenía menos de 10 partidos medidos: 300; el rival no tiene fuerza medida antes "
                         "de ese partido: 150; la liga tenía menos de 8 equipos con fuerza medida: 50")
    assert lines[11].startswith("    Equipos según el reparto: disponible 205, sin datos 20, sin documento 6, muestra insuficiente 5 · motivos: ")
    assert lines[12].endswith("Un tercio describe contra quién se hicieron las cifras: no es un pronóstico.") and len(lines) == 13


def test_a_window_with_no_match_says_so_and_gives_no_figure() -> None:
    quiet = REPORT | {"matches": 0, "teams": 0, "seasons": 0, "elo_runs": []}
    said = script.render(quiet).splitlines()
    assert said[1].endswith("corridas de fuerza leídas: ninguna") and said[2] == "  SIN DATO: ningún partido programado en la ventana." and len(said) == 3


ONE: dict[str, Any] = {
    "version": "stats-cuts-report-v1", "cuts_version": "stats-cuts-v2", "strength_version": "rival-strength-v1", "as_of": AT, "team_id": 1137,
    "competition_season_id": 412, "min_sample": 3, "scope": "season", "available": 4,
    "cuts": {
        "home": {"sample": 9, "state": "ok", "reason": None, "document_id": "d", "computed_at": AT, "basis": None, "values": {"a": 1.0, "b": 2.0}},
        "away": {"sample": 2, "state": "insuficiente", "reason": None, "document_id": "d", "computed_at": AT, "basis": None, "values": {"a": 1.0}},
        "halves": {"sample": 0, "state": "sin_datos", "reason": "sin_cobertura", "document_id": "d", "computed_at": AT, "basis": None, "values": {}},
        "rival_top": {"sample": 6, "state": "ok", "reason": None, "document_id": "d", "computed_at": AT, "basis": "elo-v2.0:412",
                      "values": {"goals_for": 0.833, "goals_against": 1.5, "points": 1.0, "wins": 1.0, "draws": 3.0, "losses": 2.0, "xg_for": 1.1,
                                 "xg_against": 1.62, "xg_matches": 6.0}},
        "rival_mid": {"sample": 0, "state": "sin_datos", "reason": cuts.NO_MATCHES, "document_id": "d", "computed_at": AT, "basis": "elo-v2.0:412",
                      "values": {}}},
    "rival_strength": {"sample": 6, "state": "ok", "reason": None, "document_id": "d", "computed_at": AT, "basis": "elo-v2.0:412",
                       "values": {"matches": 9.0, "placed": 6.0, "top": 6.0, "mid": 0.0, "bottom": 0.0, rs.RIVAL_UNRATED: 3.0}},
}


def test_one_team_to_check_by_hand() -> None:
    lines = script.render_team(ONE).splitlines()
    assert lines[0] == ("Cortes del equipo 1137 en la competición-temporada 412 · stats-cuts-v2 · momento 2026-12-01T12:00:00+00:00 · ámbito season · "
                        "disponibles 4")
    assert lines[1] == "  en casa: disponible · muestra 9 · cifras del documento: 2"
    assert lines[2] == "  fuera: muestra insuficiente · muestra 2 · cifras del documento: 1"
    assert lines[3] == "  por mitades: sin datos (los partidos no informan ese dato lo bastante) · muestra 0 · cifras del documento: 0"
    assert lines[4] == ("  contra el tercio fuerte: disponible · muestra 6 · por partido: goles a favor 0.833, en contra 1.5, puntos 1 · victorias 1, "
                        "empates 3, derrotas 2 · goles esperados a favor 1.1, en contra 1.62 (medidos en 6 partidos)")
    assert lines[5] == "  contra el tercio medio: sin datos (ningún partido contra ese tercio) · muestra 0 · sin cifras"
    assert lines[6] == "  contra el tercio flojo: no se cortó (ver el reparto)"
    assert lines[7] == ("  Reparto por fuerza del rival: disponible · corrida de fuerza elo-v2.0:412 · partidos de la serie: 9, colocados en un tercio: 6, "
                        "contra el tercio fuerte: 6, contra el tercio medio: 0, contra el tercio flojo: 0, el rival no tiene fuerza medida antes de ese "
                        "partido: 3")
    assert len(lines) == 8


def test_a_third_without_expected_goals_says_only_what_it_has() -> None:
    bare = {k: v for k, v in ONE["cuts"]["rival_top"]["values"].items() if not k.startswith("xg")}
    one = ONE | {"cuts": ONE["cuts"] | {"rival_top": ONE["cuts"]["rival_top"] | {"values": bare}}}
    line = script.render_team(one).splitlines()[4]
    assert line.endswith("victorias 1, empates 3, derrotas 2") and "esperados" not in line


def test_nothing_it_says_reads_as_a_tip() -> None:
    said = (script.render(REPORT) + script.render_team(ONE)).lower()
    assert not any(word in said for word in ("apuesta", "recomend", "favorit", "valor ", "pick", "ganará", "probabilidad"))
