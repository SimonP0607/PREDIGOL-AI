"""UX-355: the goals a goalkeeper let in. The provider leaves them NULL on most sheets of this season, also when his team lost, and the
rule of BE-125 read that NULL as a 0: his page said «0 encajados» after a 3-3. Now it is what the score says he let in, when the goal was
his the whole match, or not measured (``fbi.people.player_sheet.let_in``), in his matches and in his card of the match."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from fbi.api.contracts.center import LiveState, PlayerLine
from fbi.api.services import player_matches as svc
from fbi.api.services.center import _score
from fbi.api.services.player_lines import player_lines
from fbi.people import player_sheet as ps

T0 = datetime(2034, 3, 1, 18, tzinfo=UTC)
FIRST = {"goals": T0, "passes_total": T0, "saves": T0, "goals_conceded": T0}


# ── the rule ─────────────────────────────────────────────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(("position", "his"), [("G", True), ("Goalkeeper", True), ("goalkeeper", True), (" G ", True), ("D", False),
                                               ("Defender", False), ("", False), (None, False)])
def test_the_goalkeepers_position_as_a_sheet_or_a_file_writes_it(position: str | None, his: bool) -> None:
    assert ps.keeps_goal(position) is his


def test_the_score_says_it_when_the_goal_was_his_the_whole_match() -> None:
    assert ps.let_in(3, minutes=90, keepers=1, longest=90) == 3
    assert ps.let_in(0, minutes=90, keepers=1, longest=90) == 0
    assert ps.let_in(2, minutes=120, keepers=1, longest=120) == 2, "with extra time, the final score"
    assert ps.let_in(1, minutes=63, keepers=1, longest=63) == 1, "in play: everyone has the minutes played so far"


def test_otherwise_it_is_not_measured_and_never_a_zero() -> None:
    assert ps.let_in(None, minutes=90, keepers=1, longest=90) is None, "no score stored"
    assert ps.let_in(3, minutes=60, keepers=2, longest=90) is None, "two shared the goal"
    assert ps.let_in(3, minutes=70, keepers=1, longest=90) is None, "sent off with no changes left"
    assert ps.let_in(3, minutes=90, keepers=1, longest=90, sent_off=True) is None, "sent off in added time"
    assert ps.let_in(3, minutes=90, keepers=1, longest=90, started=False) is None, "he came on: the sheet of the first one has no minutes"


def test_the_rule_of_the_zero_leaves_them_out_only_for_who_kept_goal() -> None:
    sheet = ps.SideSheet(1, "home", T0, {"saves": None, "goals_conceded": None, "goals": None})
    side = {(1, "home")}
    assert ps.zeros(sheet, side, FIRST) == {"goals": 0.0, "saves": 0.0, "goals_conceded": 0.0}
    assert ps.zeros(sheet, side, FIRST, keeper=True) == {"goals": 0.0, "saves": 0.0}


# ── his matches (GET /players/{id}/matches) ──────────────────────────────────────────────────────────────────────────────


def row(*, side: str = "home", home: int | None = 3, away: int | None = 3, minutes: int = 90, **given: Any) -> dict[str, Any]:
    out: dict[str, Any] = dict.fromkeys(svc.STATS_COLUMNS)
    out.update(fixture_id=1, team_side=side, kickoff_at=T0 + timedelta(days=1), minutes=minutes, goals_home=home, goals_away=away,
               passes_total=28)
    out.update(given)
    return out


ALONE = svc.Goal(keepers=1, longest=90)


def test_his_page_says_what_the_score_says() -> None:
    assert svc.figures_of(row(away=3), None, True, FIRST, ALONE)["goals_conceded"] == 3
    assert svc.figures_of(row(side="away", home=2, away=1), None, True, FIRST, ALONE)["goals_conceded"] == 2
    assert svc.figures_of(row(away=0), None, True, FIRST, ALONE)["goals_conceded"] == 0


def test_a_number_the_provider_wrote_is_kept() -> None:
    assert svc.figures_of(row(away=3, goals_conceded=2), None, True, FIRST, ALONE)["goals_conceded"] == 2


def test_it_is_not_measured_when_two_shared_the_goal_or_without_a_score() -> None:
    shared = svc.figures_of(row(minutes=60), None, True, FIRST, svc.Goal(keepers=2, longest=90))
    assert shared["goals_conceded"] is None and shared["saves"] == 0, "the rest of his sheet reads as before"
    assert svc.figures_of(row(home=None, away=None), None, True, FIRST, ALONE)["goals_conceded"] is None


def test_it_is_not_measured_either_for_who_came_on_or_was_sent_off() -> None:
    for goal in (svc.Goal(1, 90, started=False), svc.Goal(1, 90, sent_off=True)):
        assert svc.figures_of(row(), None, True, FIRST, goal)["goals_conceded"] is None


def test_a_man_who_did_not_keep_goal_reads_as_before() -> None:
    assert svc.figures_of(row(), None, True, FIRST)["goals_conceded"] == 0


def test_his_share_of_saves_counts_every_goal() -> None:
    """Donnarumma's last five on 22-dic-2026: 11 saves and 7 goals let in; the page said 100 %."""
    against = (1, 3, 2, 1, 0)
    saves = (3, 0, 4, 3, 1)
    lines = [svc.Line(90, True, "home", svc.figures_of(row(away=a, saves=s), None, True, FIRST, ALONE)) for a, s in zip(against, saves, strict=True)]
    split = svc.split_of("last5", lines)
    share = next(r for r in split.ratios if r.key == "save_pct")
    assert (share.numerator, share.denominator, share.value) == (11, 18, 61.111)
    conceded = next(f for f in split.figures if f.key == "goals_conceded")
    assert conceded.total == 7 and conceded.matches_with_data == 5 and conceded.per90 == 1.4


# ── his card of the match (GET /matches/{id}/center) ─────────────────────────────────────────────────────────────────────


def man(pid: int, side: str = "home", *, position: str | None = "D", minutes: int | None = 90, **given: Any) -> dict[str, Any]:
    out: dict[str, Any] = dict.fromkeys(PlayerLine.model_fields)
    out.update(provider_player_id=pid, side=side, name=f"Jugador {pid}", minutes=minutes, substitute=False, position_played=position,
               passes=20 if minutes else None)
    out.update(given)
    return out


def read(*rows: dict[str, Any], score: tuple[int, int] | None = (2, 1)) -> dict[int, PlayerLine]:
    return {line.provider_player_id: line for line in player_lines(rows, fixture_id=1, kickoff_at=T0, score=score)}


def test_the_card_of_each_goalkeeper_reads_the_score_from_his_side() -> None:
    got = read(man(1, position="G"), man(2), man(3, "away", position="G"), man(4, position="G", minutes=0))
    assert (got[1].goals_conceded, got[3].goals_conceded) == (1, 2)
    assert got[4].goals_conceded is None, "the substitute who did not come on"
    assert got[2].goals_conceded is None, "an outfield player, in a match where nobody has the counter"


def test_one_goalkeeper_with_the_number_does_not_make_the_other_a_zero() -> None:
    got = read(man(1, position="G", goals_conceded=1), man(2, "away", position="G"), man(3, "away"))
    assert (got[1].goals_conceded, got[2].goals_conceded) == (1, 2)
    assert got[3].goals_conceded == 0, "who did not keep goal reads as in BE-125"


def test_two_goalkeepers_share_the_goal_and_the_card_says_nothing() -> None:
    got = read(man(1, position="G", minutes=60), man(2, position="G", minutes=30), man(3))
    assert got[1].goals_conceded is None and got[2].goals_conceded is None


def test_who_came_on_or_was_sent_off_has_no_goals_in_his_card() -> None:
    got = read(man(1, position="G", substitute=True), man(2), man(3, "away", position="G", red_cards=1), man(4, "away"))
    assert got[1].goals_conceded is None and got[3].goals_conceded is None


def test_without_a_score_the_card_says_nothing() -> None:
    assert read(man(1, position="G"), man(2), score=None)[1].goals_conceded is None


def test_the_score_of_the_card_is_the_result_or_the_match_as_it_is_now() -> None:
    def state(source: str, home: int | None, away: int | None) -> LiveState:
        return LiveState(observed_at=T0, source=source, status="2H", elapsed=60, extra=None, goals_home=home, goals_away=away)  # type: ignore[arg-type]

    live = {"goals_home": None, "goals_away": None, "status_group": "live"}
    states = [state("odds_feed", 9, 9), state("fixture_feed", 1, 0), state("fixture_feed", 0, 0)]
    assert _score({"goals_home": 2, "goals_away": 1, "status_group": "finished"}, states) == (2, 1)
    assert _score(live, states) == (1, 0), "the newest of the fixture feed"
    assert _score(live, []) is None and _score(live, [state("fixture_feed", None, None)]) is None
    assert _score({**live, "status_group": "finished"}, states) is None, "over, and its result not stored yet"
