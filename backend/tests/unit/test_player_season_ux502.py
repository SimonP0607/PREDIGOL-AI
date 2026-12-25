"""UX-502: which season a player is in. The highest number was wrong: the qualifiers of the Africa Cup of Nations of 2027, played in 2026, were the
whole «Temporada» of a man with nine goals in the Premier League."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest

from fbi.api.contracts.center import PlayerSeason
from fbi.api.services.center import _season_now

Row = tuple[PlayerSeason, datetime]


def row(competition: str, season: int, last: str, minutes: int | None, *, national: bool = False, goals: int = 0) -> Row:
    known: dict[str, Any] = {"apps": None if minutes is None else max(1, minutes // 80), "starts": None, "minutes": minutes}
    return (PlayerSeason(competition=competition, season=season, team="T", national=national, goals=goals, assists=0, yellow_cards=0, red_cards=0,
                         avg_rating=None, **known), datetime.fromisoformat(last).replace(tzinfo=UTC))


JACKSON = [
    row("Africa Cup of Nations - Qualification", 2027, "2026-11-17", 336, national=True), row("Premier League", 2026, "2026-12-21", 1195),
    row("UEFA Champions League", 2026, "2026-12-09", 486), row("World Cup", 2026, "2026-07-01", 233, national=True),
    row("Friendlies Clubs", 2026, "2026-08-08", 162), row("Bundesliga", 2025, "2026-05-16", 1037), row("Africa Cup of Nations", 2025, "2026-01-18", 297, national=True)]


@pytest.mark.parametrize(("rows", "season", "why"), [
    (JACKSON, 2026, "the qualifiers of a cup of 2027 do not hide his league"),
    ([*JACKSON, row("Friendlies Clubs", 2027, "2027-01-03", 90)], 2026, "nor does a friendly of January"),
    ([row("Liga MX", 2026, "2027-02-20", 1800), row("CONCACAF Champions League", 2027, "2027-02-24", 90)], 2026, "nor the continental cup of the new year"),
    ([row("Serie A", 2026, "2026-12-06", 3000), row("Carioca - 1", 2027, "2027-01-20", 270)], 2026, "a season that has just begun waits for its first two months"),
    ([row("Serie A", 2026, "2026-12-06", 3000), row("Carioca - 1", 2027, "2027-02-20", 900)], 2027, "and then it is his"),
    ([row("Premier League", 2027, "2027-08-20", 180), row("UEFA Champions League", 2026, "2027-05-28", 900)], 2027, "the league that starts leaves the last one behind"),
    ([row("Friendlies Clubs", 2027, "2027-07-30", 200), row("Premier League", 2026, "2027-05-24", 2900)], 2026, "in the summer, the one he has just played"),
    ([row("World Cup - Qualification Africa", 2023, "2025-10-14", 500, national=True), row("Africa Cup of Nations", 2025, "2026-01-18", 90, national=True)], 2025,
     "without a club, the newest"),
    ([row("Primera B", 2026, "2026-12-01", None, goals=12), row("Copa Colombia", 2026, "2026-11-20", None, goals=1)], 2026, "where nobody tells who played"),
    ([row("Friendlies", 2026, "2026-06-01", 60, national=True)], 2026, "friendlies alone are what he has"),
    ([], None, "a man without matches is in no season"),
])
def test_the_season_he_is_in(rows: list[Row], season: int | None, why: str) -> None:
    assert _season_now(rows) == season, why
