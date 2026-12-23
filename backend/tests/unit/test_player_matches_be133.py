"""BE-133: ``GET /players/{id}/matches?scope=all`` - his latest matches of every competition (lámina J02) - without a database: the
contract that names each match's competition and season, what does not go with ``scope=all``, and the query of the route."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest

from fbi.api.app import create_app
from fbi.api.contracts.player_matches import PLAYER_MATCHES_VERSION, PlayerMatchesOut, SheetMatch
from fbi.api.problem import ApiError
from fbi.api.services import player_matches as svc
from fbi.api.services.player_appearances import FIGURES, Appearance

KICKOFF = datetime(2034, 5, 1, 18, tzinfo=UTC)


def row(**given: Any) -> dict[str, Any]:
    out: dict[str, Any] = dict.fromkeys(svc.STATS_COLUMNS)
    out.update(fixture_id=7, kickoff_at=KICKOFF, team_side="away", minutes=90, started=True, is_captain=False, rating=7.25, detailed=True,
               team_id=1, team_name="Club A", team_provider_id=11, team_logo=None, opponent_id=2, opponent_name="Club B",
               opponent_provider_id=12, opponent_logo=None, goals_home=0, goals_away=2)
    out.update(given)
    return out


def his(**told: int | None) -> Appearance:
    return Appearance(fixture_id=7, player=9, side="away", kickoff_at=KICKOFF, started=True, minutes=90, sheet=True, rating=7.25,
                      figures={**dict.fromkeys(FIGURES), **told}, cs_id=5,
                      row={"season": 2034, "competition_id": 3, "competition": "Copa A", "country": "Colombia"})


class NoDatabase:
    def cursor(self, *args: Any, **kwargs: Any) -> Any:
        raise AssertionError("scope=all with a competition or a season is refused before reading anything")


def test_the_contract_names_the_competition_only_with_all() -> None:
    assert PLAYER_MATCHES_VERSION == "1.2.0"
    assert PlayerMatchesOut.model_fields["scope"].default == "season"
    assert SheetMatch.model_fields["competition"].default is None and SheetMatch.model_fields["season"].default is None
    figures = svc.figures_of(row(), None, True, {})
    labelled = svc._match(his(), row(), figures, labelled=True)
    assert labelled.competition is not None and (labelled.competition.id, labelled.competition.name) == (3, "Copa A")
    assert labelled.season == 2034 and labelled.venue == "away" and labelled.result == "W" and labelled.goals_for == 2
    plain = svc._match(his(), row(), figures)
    assert plain.competition is None and plain.season is None, "the list of one competition season: the one shown"


def test_the_goals_and_the_cards_are_what_the_match_tells() -> None:
    sheet = svc.figures_of(row(goals=1, passes_total=20, shots_total=3), None, True, {"goals": KICKOFF, "assists": KICKOFF})
    assert (sheet["goals"], sheet["assists"]) == (1.0, 0.0)
    got = svc.with_told(sheet, his(goals=2, assists=None, yellow_cards=1))
    assert (got["goals"], got["assists"], got["yellow_cards"], got["shots_total"]) == (2.0, 0.0, 1.0, 3.0), "what it does not tell is the sheet's"


@pytest.mark.parametrize("given", [{"competition_id": 3}, {"season": 2034}, {"competition_id": 3, "season": 2034}])
def test_all_takes_no_competition_or_season(given: dict[str, int]) -> None:
    with pytest.raises(ApiError) as e:
        svc.build(NoDatabase(), 1, scope="all", **given)  # type: ignore[arg-type]
    assert e.value.status == 422


def test_the_route_asks_for_the_scope_and_the_limit() -> None:
    assert (svc.ALL_LIMIT, svc.ALL_LIMIT_MAX) == (10, 20)
    spec: dict[str, Any] = create_app().openapi()
    params = {p["name"]: p for p in spec["paths"]["/api/v1/players/{player_id}/matches"]["get"]["parameters"]}
    assert {"competition_id", "season", "scope", "limit"} <= set(params)
    scope = params["scope"]["schema"]
    assert scope.get("enum") == ["season", "all"] and scope.get("default") == "season"
    limit = params["limit"]["schema"]
    assert (limit.get("minimum"), limit.get("maximum"), limit.get("default")) == (1, 20, 10)
