"""IA-673 on a real database: the memory of the clubs of a league is made from its finished matches, says the same when it is made twice, is written over only when something changed, and
what it leaves for the chronicle of a match was known before it. Only the owner is shown it. The league is the invented one of ``tests/unit/club_matches.py``."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import UTC, datetime, timedelta
from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from fbi.api.app import create_app
from fbi.api.contracts.intelligence.club_memory import ClubMemory, LastMatch, MatchMemory, Meeting
from fbi.api.deps import get_db
from fbi.api.security import optional_principal
from fbi.api.services import forecast
from fbi.chronicle import club_sheet_job as job
from fbi.stats import club_history, club_sheet
from tests.integration.conftest import Seed
from tests.integration.helpers import scalar
from tests.integration.signed_in import SAME_SITE, principal
from tests.unit import club_matches as cm
from tests.unit.account_matches import the_account

pytestmark = pytest.mark.integration

STATS = ("INSERT INTO core.fixture_team_stats (fixture_id, team_side, source, corners, yellow_cards, red_cards, expected_goals, payload_hash, fetched_at) "
         "VALUES (%s, %s, 'api-football', %s, %s, %s, %s, 'h1', %s)")
SHEET = "INSERT INTO core.fixture_lineups (fixture_id, team_side, source, coach_id, coach_name, payload_hash, fetched_at) VALUES (%s, %s, 'api-football', %s, %s, 'h1', %s)"
MAN = ("INSERT INTO core.fixture_lineup_players (fixture_id, team_side, source, provider_player_id, player_name, is_starter) VALUES (%s, %s, 'api-football', %s, %s, true)")
GOAL = ("INSERT INTO core.fixture_events (fixture_id, source, seq, minute, team_side, event_type, detail, payload_hash, fetched_at) "
        "VALUES (%s, 'api-football', %s, %s, %s, 'Goal', 'Normal Goal', 'h1', %s)")
SAID = ("INSERT INTO models.match_forecasts (version, known_at, fixture_id, family, market_key, selection, line, model_name, model_version_id, data_cutoff_ts, p_model, p, calibration, "
        "calibrator_id, basis, input_hash, code_version) VALUES (%s, %s, %s, 'GOALS', %s, %s, %s, 'dixon_coles', %s, %s, %s, %s, 'CALIBRATED', %s, 'champion', 'x', 'prueba')")


def named(coach: int | None) -> str:
    """A name of his own for each coach: on one bench, a shared surname is the same man (IA-691)."""
    return f"Nombre{coach} Apellido{coach}"


def moment(day: float) -> datetime:
    return datetime.fromtimestamp(round(day * 86400), UTC)


class League:
    """The invented league in the tables a match is read from."""

    def __init__(self, db: psycopg.Connection[Any], seed: Seed) -> None:
        self.db, self.seed = db, seed
        self.competition = int(scalar(db.execute("INSERT INTO core.competitions (provider_league_id, name, country, type, entity_scope, competition_type, is_tracked) "
                                                 "VALUES (990673, 'Liga del Litoral', 'Litoral', 'league', 'club', 'domestic_league', true) RETURNING id")))
        self.clubs = {c: int(scalar(db.execute("INSERT INTO core.teams (provider_team_id, name) VALUES (%s, %s) RETURNING id", (990_000 + c, name)))) for c, name in cm.CLUBS.items()}
        self.coaches: dict[int, int] = {}
        self.seasons: dict[int, int] = {}
        self.fixtures: dict[int, int] = {}
        self.calibrator = int(scalar(db.execute(
            "INSERT INTO intel.calibrators (market_key, model_name, method, version, params, known_at, fitted_at, n_train, train_hash, wf, gate) "
            "VALUES ('1X2', 'dixon_coles', 'platt', 'x', '{}', '2025-01-01Z', '2025-01-01Z', 500, 'x', '{}', '{\"passed\": true}') RETURNING id")))

    def coach(self, number: int | None) -> int | None:
        if number is None:
            return None
        if number not in self.coaches:
            self.coaches[number] = int(scalar(self.db.execute("INSERT INTO core.coaches (provider_coach_id, name) VALUES (%s, %s) RETURNING id", (5_670_000 + number, named(number)))))
        return self.coaches[number]

    def season(self, season: int) -> int:
        if season not in self.seasons:
            self.seasons[season] = int(scalar(self.db.execute("INSERT INTO core.competition_seasons (competition_id, season) VALUES (%s, %s) RETURNING id", (self.competition, season))))
        return self.seasons[season]

    def play(self, matches: Iterable[club_history.Played], season: int) -> None:
        stats, sheets, men, goals = [], [], [], []
        for m in matches:
            at = moment(m.day)
            fid = int(scalar(self.db.execute(
                "INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at, status_group, status_short) "
                "VALUES (%s, %s, %s, %s, %s, 'finished', 'FT') RETURNING id", (990_000_000 + m.match, self.season(season), self.clubs[m.clubs[0]], self.clubs[m.clubs[1]], at))))
            self.fixtures[m.match] = fid
            half = m.half or (None, None)
            self.db.execute("INSERT INTO core.fixture_results (fixture_id, goals_home, goals_away, ft_goals_home, ft_goals_away, ht_goals_home, ht_goals_away, settled_at) "
                            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)", (fid, *m.goals, *m.goals, *half, at + timedelta(hours=2)))
            assert m.corners and m.cards and m.chances and m.reds
            for i, side in enumerate(("home", "away")):
                stats.append((fid, side, m.corners[i], m.cards[i] - m.reds[i], m.reds[i] or None, m.chances[i], at))
                sheets.append((fid, side, self.coach(m.coaches[i]), named(m.coaches[i]), at))
                men += [(fid, side, man, f"Hombre {man}") for man in m.starters[i]]
            if m.first is not None:
                first, other = ("home", "away") if m.first == "home" else ("away", "home")
                goals += [(fid, 0, 12, first, at), *((fid, 1, 70, other, at) for _ in range(min(1, m.goals[0 if other == "home" else 1])))]
        with self.db.cursor() as cur:
            for sql, rows in ((STATS, stats), (SHEET, sheets), (MAN, men), (GOAL, goals)):
                cur.executemany(sql, rows)

    def state(self, matches: list[club_history.Played]) -> None:
        """What the page said of each one: two looks before it, and only the last one counts."""
        rows = []
        for m in matches:
            for market, outcomes in cm.said([m])[m.match].items():
                for selection, p in outcomes.items():
                    for before, figure in ((timedelta(days=2), 1 / len(outcomes)), (timedelta(hours=3), p)):
                        known = moment(m.day) - before
                        rows.append((forecast.VERSION, known, self.fixtures[m.match], market, selection, 2.5 if market == "OU" else 0, self.seed.model_version_id, known, figure,
                                     figure, self.calibrator))
        with self.db.cursor() as cur:
            cur.executemany(SAID, rows)

    def next(self, home: int, away: int, at: datetime, *, number: int = 990_999_999) -> int:
        return int(scalar(self.db.execute("INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at, status_group) "
                                          "VALUES (%s, %s, %s, %s, %s, 'scheduled') RETURNING id", (number, self.season(cm.SEASON), self.clubs[home], self.clubs[away], at))))

    def friendly(self, home: int, away: int, at: datetime, goals: tuple[int, int]) -> int:
        """Two clubs of the league in a friendly, played."""
        friendlies = scalar(self.db.execute("INSERT INTO core.competitions (provider_league_id, name, country, type, entity_scope, competition_type, is_tracked) "
                                            "VALUES (667, 'Friendlies Clubs', 'World', 'cup', 'club', 'domestic_cup', true) RETURNING id"))
        season = scalar(self.db.execute("INSERT INTO core.competition_seasons (competition_id, season) VALUES (%s, %s) RETURNING id", (friendlies, cm.SEASON)))
        fid = int(scalar(self.db.execute("INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at, status_group, status_short) "
                                         "VALUES (990999990, %s, %s, %s, %s, 'finished', 'FT') RETURNING id", (season, self.clubs[home], self.clubs[away], at))))
        self.db.execute("INSERT INTO core.fixture_results (fixture_id, goals_home, goals_away, ft_goals_home, ft_goals_away, settled_at) VALUES (%s, %s, %s, %s, %s, %s)",
                        (fid, *goals, *goals, at + timedelta(hours=2)))
        return fid


NOW, BEFORE = cm.league(cm.SEASON), cm.league(cm.SEASON - 1)
END = moment(max(m.day for m in NOW)) + timedelta(hours=12)


@pytest.fixture()
def league(db: psycopg.Connection[Any], seed: Seed) -> League:
    made = League(db, seed)
    made.play(BEFORE, cm.SEASON - 1)
    made.play(NOW, cm.SEASON)
    made.state(NOW)
    return made


def a_pass(league: League, at: datetime = END) -> job.Report:
    return job.run_pass(league.db, code_version="prueba", clock=lambda: at, commit=False, competitions=[league.competition])


def kept(league: League, club: int, season: int = cm.SEASON) -> dict[str, Any]:
    with league.db.cursor(row_factory=dict_row) as cur:
        row = cur.execute("SELECT * FROM intel.club_sheets WHERE team_id = %s AND competition_id = %s AND season = %s", (league.clubs[club], league.competition, season)).fetchone()
    assert row is not None
    return row


def test_the_sheets_are_the_ones_the_pure_part_makes(league: League) -> None:
    done = a_pass(league)
    assert (done.competitions, done.made, done.same, done.few, done.failed) == (1, 10, 0, 0, 0), "the season being played, and not the one that ended a year ago"
    pure = club_sheet.sheets(NOW, BEFORE, cm.days(BEFORE, NOW), cm.said(NOW))
    for club in cm.CLUBS:
        got, expected = kept(league, club)["content"], pure[club]
        assert got["record"] == expected["record"] and got["mercados"] == expected["mercados"] and got["condiciones"] == expected["condiciones"], club
        assert got["rivales"] == expected["rivales"] and got["casa_fuera"] == expected["casa_fuera"] and got["ataque_defensa"] == expected["ataque_defensa"]
        assert {k: got["before"][k] for k in ("matches", "counts", "restart")} == expected["before"] and got["before"]["season"] == cm.SEASON - 1
        assert [(m["id"], m["tag"]) for m in got["ausencias"]["men"]] == [(m["id"], m["tag"]) for m in expected["ausencias"]["men"]]
        assert (got["lo_esperado"]["n"], got["lo_esperado"]["happened"], got["lo_esperado"]["favourite"]) == tuple(expected["lo_esperado"][k] for k in ("n", "happened", "favourite"))
    mine = kept(league, 11)
    assert mine["as_of"] == moment(max(m.day for m in NOW)) and mine["matches"] == 18 and mine["version"] == club_sheet.VERSION
    assert mine["content"]["tecnico"]["name"] == named(111) and mine["content"]["ausencias"]["men"][0]["name"] == f"Hombre {cm.STAR}"


def test_a_coach_under_two_numbers_is_one_man(league: League) -> None:
    """IA-691: in its last three matches the provider writes the coach of Costa Verde under another number and with an initial. He did not come in, and the season before still counts."""
    a_pass(league)
    before = kept(league, 11)["content"]
    other = int(scalar(league.db.execute("INSERT INTO core.coaches (provider_coach_id, name) VALUES (5679999, 'N. Apellido111') RETURNING id")))
    for m in sorted((m for m in NOW if 11 in m.clubs), key=lambda m: m.day)[-3:]:
        league.db.execute("UPDATE core.fixture_lineups SET coach_id = %s, coach_name = 'N. Apellido111' WHERE fixture_id = %s AND team_side = %s",
                          (other, league.fixtures[m.match], "home" if m.clubs[0] == 11 else "away"))
    a_pass(league, END + timedelta(hours=1))
    now = kept(league, 11)["content"]
    assert now["tecnico"] == {**before["tecnico"], "id": other}, "only the number he goes by, which is the newest"
    assert now["tecnico"]["came_in"] is False and now["tecnico"]["name"] == named(111) and now["before"] == before["before"] and now["before"]["counts"] is True


def test_making_them_again_writes_only_what_changed(league: League) -> None:
    a_pass(league)
    first = kept(league, 11)
    again = a_pass(league, END + timedelta(hours=1))
    assert (again.competitions, again.made, again.same) == (1, 0, 10) and kept(league, 11)["made_at"] == first["made_at"]
    last = max((m for m in NOW if 11 in m.clubs), key=lambda m: m.day)
    side = "home" if last.clubs[0] == 11 else "away"
    league.db.execute("UPDATE core.fixture_team_stats SET expected_goals = expected_goals + 1 WHERE fixture_id = %s AND team_side = %s", (league.fixtures[last.match], side))
    third = a_pass(league, END + timedelta(hours=2))
    assert third.made == 10, "its chances are in what is usual in the league of all of them"
    now = kept(league, 11)
    assert now["made_at"] == END + timedelta(hours=2) and now["digest"] != first["digest"]
    assert now["content"]["ataque_defensa"]["chances"]["value"] == pytest.approx(first["content"]["ataque_defensa"]["chances"]["value"] + 1 / 18, abs=2e-3)
    assert scalar(league.db.execute("SELECT count(*) FROM intel.club_sheets WHERE competition_id = %s", (league.competition,))) == 10, "written over: one a club and season"


def test_a_competition_that_stopped_is_not_made_again_and_one_without_sheets_is_made_once(league: League) -> None:
    late = END + timedelta(days=30)
    assert a_pass(league, late).made == 10, "nobody had made them, though it has not played for a month"
    assert a_pass(league, late + timedelta(days=1)).competitions == 0
    assert a_pass(league, END + timedelta(days=700)).competitions == 0, "it ended"


def test_a_friendly_has_no_sheet_and_a_cup_no_tendency(league: League) -> None:
    league.db.execute("UPDATE core.competitions SET competition_type = 'domestic_cup' WHERE id = %s", (league.competition,))
    assert a_pass(league).made == 10
    cup = kept(league, 11)["content"]
    assert cup["table"] is False and cup["rivales"] == [] and cup["ataque_defensa"]["chances"]["tag"] == "indicio" and cup["ataque_defensa"]["chances"]["proven"] is None
    league.db.execute("DELETE FROM intel.club_sheets WHERE competition_id = %s", (league.competition,))
    league.db.execute("UPDATE core.competitions SET provider_league_id = 667 WHERE id = %s", (league.competition,))
    assert a_pass(league).competitions == 0


def test_a_sheet_knows_only_the_matches_of_before(league: League) -> None:
    """Made as of the ninth round, it is the one of those nine rounds: nothing of after enters."""
    at = moment(max(m.day for m in cm.league(cm.SEASON, 9))) + timedelta(hours=12)
    a_pass(league, at)
    early = club_sheet.sheets(cm.league(cm.SEASON, 9), BEFORE, cm.days(BEFORE, NOW), cm.said(cm.league(cm.SEASON, 9)))
    assert kept(league, 22)["matches"] == 9 and kept(league, 22)["content"]["record"] == early[22]["record"]
    assert kept(league, 22)["content"]["before"]["restart"] is None, "its coach had not changed yet"


def test_a_competition_that_cannot_be_read_is_counted_and_the_pass_ends(league: League, monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(*_: Any, **__: Any) -> Any:
        raise ZeroDivisionError("x")

    monkeypatch.setattr(club_sheet, "sheets", broken)
    done = a_pass(league)
    assert (done.failed, done.made) == (1, 0) and "ZeroDivisionError" in done.errors[0]
    monkeypatch.undo()
    assert a_pass(league).made == 10


def test_two_passes_at_once_do_the_work_once(league: League, migrated_database: str) -> None:
    with psycopg.connect(migrated_database) as other:
        other.execute("SELECT pg_advisory_lock(%s)", (job.LOCK,))
        assert a_pass(league).skipped == "another pass is running"
        other.execute("SELECT pg_advisory_unlock(%s)", (job.LOCK,))
    assert a_pass(league).skipped is None


# ── what the owner is shown ────────────────────────────────────────────────────

def ask(league: League, path: str, role: str = "SUPER_ADMIN") -> Any:
    app = create_app()
    app.dependency_overrides[optional_principal] = lambda: principal(role)

    def connection() -> Any:
        with league.db.cursor(row_factory=dict_row):
            yield league.db

    app.dependency_overrides[get_db] = connection
    return TestClient(app, headers=SAME_SITE).get(f"/api/v1/admin/intelligence/{path}")


def test_the_owner_reads_the_sheet_of_a_club_and_nobody_else_does(league: League) -> None:
    path = f"teams/{league.clubs[11]}/memory"
    empty = ClubMemory.model_validate(ask(league, path).json()["data"])
    assert empty.sheets.items == [] and empty.sheets.missing_reason == "sin_datos"
    a_pass(league)
    told = ClubMemory.model_validate(ask(league, path).json()["data"])
    assert [(s.competition.name, s.season, s.matches) for s in told.sheets.items] == [("Liga del Litoral", cm.SEASON, 18)], "of each competition, the season it is playing"
    assert [r.tag for b in told.sheets.items[0].blocks if b.key == "ataque_defensa" for r in b.lines.items][:2] == ["tendencia", "tendencia"]
    absences = next(b for b in told.sheets.items[0].blocks if b.key == "ausencias")
    assert [r.label.es for r in absences.lines.items] == [f"Sin Hombre {cm.STAR}"], "nobody has a card of him: the name is the one of the line-ups"
    assert ask(league, "teams/999999999/memory").status_code == 404 and ask(league, path, "USER").status_code == 403


def test_the_memory_of_a_match_is_of_before_it(league: League) -> None:
    """Costa Verde comes from the last round; what is played after the match asked about is never told of it."""
    a_pass(league)
    fid = league.next(11, 99, END + timedelta(days=4))
    last = max((m for m in NOW if 11 in m.clubs), key=lambda m: m.day)
    told = MatchMemory.model_validate(ask(league, f"matches/{fid}/memory").json()["data"])
    assert isinstance(told.home.last, LastMatch) and told.home.last.fixture_id == league.fixtures[last.match] and told.home.last.kickoff_at < told.match.kickoff_at
    assert [s.kind for s in told.home.sentences.items][:3] == ["ultimo_partido", "tendencia", "tendencia"]
    assert "favorito" not in told.home.sentences.items[0].text.es, "that match has no account: what the page saw is not told"
    kickoff = moment(last.day)
    league.db.execute("INSERT INTO intel.match_accounts (fixture_id, kickoff_at, stage, version, made_at, data_at, unexpected, least_p, content, changes, digest, code_version) "
                      "VALUES (%s, %s, 'firme', 'account-v1', %s, %s, true, 0.17, %s, '[]', %s, 'prueba')",
                      (league.fixtures[last.match], kickoff, kickoff + timedelta(hours=27), kickoff + timedelta(hours=26), Jsonb(the_account()), "a" * 64))
    told = MatchMemory.model_validate(ask(league, f"matches/{fid}/memory").json()["data"])
    assert isinstance(told.home.last, LastMatch) and told.home.last.unexpected is True and "favorito" in told.home.sentences.items[0].text.es
    earlier = league.fixtures[last.match]
    before = MatchMemory.model_validate(ask(league, f"matches/{earlier}/memory").json()["data"])
    side = before.home if last.clubs[0] == 11 else before.away
    assert isinstance(side.last, LastMatch) and side.last.kickoff_at < kickoff
    assert ask(league, f"matches/{fid}/memory", "USER").status_code == 403 and ask(league, "matches/999999999/memory").status_code == 404


def test_the_last_time_the_two_met_whoever_was_at_home(league: League) -> None:
    """IA-705: of the meetings of the two in the last year, the last one of before the match."""
    a_pass(league)
    met = [m for m in (*BEFORE, *NOW) if set(m.clubs) == {11, 99}]
    last = max(met, key=lambda m: m.day)
    fid = league.next(99, 11, END + timedelta(days=4))
    told = MatchMemory.model_validate(ask(league, f"matches/{fid}/memory").json()["data"])
    assert isinstance(told.between, Meeting) and told.between.fixture_id == league.fixtures[last.match] and (told.between.home_goals, told.between.away_goals) == last.goals
    assert {told.between.home.id, told.between.away.id} == {league.clubs[11], league.clubs[99]} and told.between.home.id == league.clubs[last.clubs[0]]
    assert [s.es[:12] for s in told.between.sentences] == ["Se enfrentar", "Las ocasione"], "it has no account, and it has its figures"
    first = min((m for m in NOW if set(m.clubs) == {11, 99}), key=lambda m: m.day)
    before = MatchMemory.model_validate(ask(league, f"matches/{league.fixtures[first.match]}/memory").json()["data"])
    if isinstance(before.between, Meeting):
        assert before.between.kickoff_at < moment(first.day), "what was played after it is never told of it"
    far = MatchMemory.model_validate(ask(league, f"matches/{league.next(11, 99, END + timedelta(days=400), number=990_999_998)}/memory").json()["data"])
    assert far.between is None, "two sides that met longer ago have changed"


def test_a_friendly_is_told_only_of_two_that_met_in_nothing_else(league: League) -> None:
    last = max((m for m in NOW if set(m.clubs) == {11, 99}), key=lambda m: m.day)
    friendly = league.friendly(99, 11, END + timedelta(days=1), (0, 5))
    told = MatchMemory.model_validate(ask(league, f"matches/{league.next(99, 11, END + timedelta(days=4))}/memory").json()["data"])
    assert isinstance(told.between, Meeting) and told.between.fixture_id == league.fixtures[last.match], "the last one that counted, though they have met since"
    league.db.execute("UPDATE core.fixtures SET status_group = 'cancelled' WHERE id = ANY(%s)", ([league.fixtures[m.match] for m in (*BEFORE, *NOW) if set(m.clubs) == {11, 99}],))
    told = MatchMemory.model_validate(ask(league, f"matches/{league.next(99, 11, END + timedelta(days=5), number=990_999_997)}/memory").json()["data"])
    assert isinstance(told.between, Meeting) and told.between.fixture_id == friendly and told.between.sentences[0].es.endswith(" 5-0 (amistoso).")
