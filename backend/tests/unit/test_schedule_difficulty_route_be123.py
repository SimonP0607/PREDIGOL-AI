"""BE-123 (PM-08-05): what the readers' route does with a team's schedule difficulty - the same switch word as the module, 404 while it is
off, the contract built from the index with the formula and the sentence that it is not a forecast, and the league's gap."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from fbi.api import switches
from fbi.api.contracts.auth import Me
from fbi.api.contracts.common import TeamRef
from fbi.api.contracts.schedule_difficulty import NOTE_ES, ScheduleDifficultyOut
from fbi.api.problem import ApiError
from fbi.api.services import schedule_difficulty as svc
from fbi.competitions import schedule_difficulty as sd

AT = datetime(2026, 12, 18, 9, 0, tzinfo=UTC)


def rival(fid: int, opp: int, venue: sd.Venue, rating: float | None, rated: int = 40, sigma: float | None = 12.0) -> sd.Rival:
    return sd.Rival(fixture_id=fid, kickoff=AT + timedelta(days=fid), opponent_id=opp, venue=venue, rating=rating, rated=rated, sigma=sigma)


def team_difficulty(rivals: list[sd.Rival]) -> sd.TeamDifficulty:
    return sd.TeamDifficulty(team_id=1137, at=AT, elo_run=("elo-v2.0", 77), rivals=rivals, difficulty=sd.difficulty(rivals))


TEAMS = {t: TeamRef(id=t, name=f"Rival {t}", provider_team_id=9000 + t, logo_url=None) for t in (11, 12, 13)}


def test_the_route_and_the_module_read_the_same_word() -> None:
    assert switches.SCHEDULE_DIFFICULTY == sd.SWITCH == "FBI_SCHEDULE_DIFFICULTY"


@pytest.mark.parametrize("value", ["", "0", "off", "maybe"])
def test_off_the_route_answers_404_before_reading_anything(monkeypatch: pytest.MonkeyPatch, value: str) -> None:
    monkeypatch.setenv("FBI_SCHEDULE_DIFFICULTY", value)
    with pytest.raises(ApiError) as refused:
        svc.team(None, 1137)  # type: ignore[arg-type]  # the connection is never touched
    assert refused.value.status == 404


def test_on_and_born_off(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FBI_SCHEDULE_DIFFICULTY", "1")
    assert switches.schedule_difficulty_on() and sd.mode() == "on"
    monkeypatch.delenv("FBI_SCHEDULE_DIFFICULTY", raising=False)
    assert not switches.schedule_difficulty_on() and sd.mode() == "off"
    assert Me.model_fields["schedule_difficulty"].default is False


def test_the_contract_carries_the_index_the_formula_and_the_sentence() -> None:
    td = team_difficulty([rival(1, 11, "home", 1765.0), rival(2, 12, "away", 1600.0), rival(3, 13, "neutral", 1700.0)])
    league = svc.league_of(td.difficulty.index, 239, "Primera A", 2026, 20, 1650.0)
    out = svc.served(td, TEAMS, league)
    assert isinstance(out, ScheduleDifficultyOut) and out.version == "schedule-difficulty-v1"
    assert [r.elo_faced for r in out.rivals] == [1700.0, 1665.0, 1700.0]  # minus 65 at home, plus 65 away, nothing neutral
    assert out.difficulty.index == pytest.approx(round((1700 + 1665 + 1700) / 3, 1))
    assert out.difficulty.state == "medido" and out.difficulty.interval95 is not None
    assert out.league is not None and out.league.gap == pytest.approx(round((1700 + 1665 + 1700) / 3 - 1650.0, 1))
    assert out.formula == sd.FORMULA and "no un pronóstico" in out.formula
    assert out.note == NOTE_ES and "no un pronóstico de resultados" in out.note
    assert out.rivals[0].opponent.name == "Rival 11" and out.elo_run is not None and out.elo_run.run_id == 77


def test_an_uncertain_index_and_a_rival_the_catalogue_does_not_know() -> None:
    td = team_difficulty([rival(1, 11, "home", 1765.0, rated=4), rival(2, 99, "away", 1600.0), rival(3, 12, "away", None)])
    out = svc.served(td, TEAMS, None)
    assert out.difficulty.state == "incierto" and out.difficulty.unrated == 1
    assert [r.opponent.id for r in out.rivals] == [11, 12], "a rival the catalogue does not know is left out, never invented"
    assert out.rivals[0].flag == "pocas_partidas" and out.rivals[1].elo is None
    assert out.league is None


def test_no_league_mean_gives_no_gap() -> None:
    assert svc.league_of(None, 239, "Primera A", 2026, 0, None).gap is None
    assert svc.league_of(1700.0, 239, "Primera A", 2026, 0, None).gap is None


def test_the_owners_command_still_says_shadow() -> None:
    td = team_difficulty([rival(1, 11, "home", 1765.0)])
    assert td.as_json()["shadow"] is True and td.as_json(shadow=False)["shadow"] is False
