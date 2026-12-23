"""UX-408: an absence is marked by the season its line says, counted from his club's matches, where they tell who played them; by the
provider's own total where they do not. The rule of the marks (``absence_importance.marks``, IA-275) is the same."""

from __future__ import annotations

from datetime import UTC, datetime

from fbi.api.contracts.center import MatchPlayerSeason
from fbi.api.services import absence_importance as importance
from fbi.api.services.center import _weighed

AT = datetime(2034, 3, 1, tzinfo=UTC)
CLUB = 900


def season(lineups: int | None, goals: int | None, matches: int | None = 20) -> MatchPlayerSeason:
    return MatchPlayerSeason(appearances=lineups, lineups=lineups, minutes=None, goals=goals, assists=0, yellow_cards=0, red_cards=0,
                             team_matches=matches, observed_at=AT)


def marks(provider: dict[int, MatchPlayerSeason], counted: dict[int, MatchPlayerSeason], *men: tuple[int, str]) -> list[list[str]]:
    found = _weighed({(m, CLUB): s for m, s in provider.items()}, {(m, CLUB): s for m, s in counted.items()})
    return [list(m) for m in importance.marks([("Missing Fixture", position, found.get((man, CLUB))) for man, position in men])]


def test_the_counted_season_marks_the_man_the_provider_barely_knows() -> None:
    provider = {1: season(2, 2), 2: season(1, 0), 3: season(4, 3)}
    counted = {1: season(18, 14), 2: season(19, 0), 3: season(6, 3)}
    men = ((1, "Attacker"), (2, "Goalkeeper"), (3, "Midfielder"))
    assert marks(provider, {}, *men) == [[], [], ["scorer"]], "the provider's own total, short of matches"
    assert marks(provider, counted, *men) == [["scorer", "starter"], ["keeper", "starter"], []]


def test_with_too_few_matches_known_the_marks_are_the_ones_of_before() -> None:
    """Less than 80 % of the club's matches tell who played: the counted season says his goals and not his starts (UX-385)."""
    provider = {1: season(18, 2), 2: season(19, 0), 3: season(4, 6)}
    counted = {1: season(None, 9), 2: season(None, 0), 3: season(None, 1)}
    men = ((1, "Attacker"), (2, "Goalkeeper"), (3, "Midfielder"))
    assert marks(provider, counted, *men) == marks(provider, {}, *men) == [["starter"], ["keeper", "starter"], ["scorer"]]


def test_a_man_no_match_names_keeps_the_providers_season_and_one_without_any_has_no_mark() -> None:
    assert marks({1: season(12, 1)}, {2: season(15, 4)}, (1, "Defender"), (2, "Attacker"), (3, "Defender")) == [["starter"], ["scorer", "starter"], []]
