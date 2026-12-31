"""One man under two numbers of the source, in the figures made with the official sheet (IA-680): the count of a side with who is missing from it, and what each starter does. The pure
half; the two passes over a real database are in tests/integration/test_two_numbers_in_the_figure_db_ia680.py."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from fbi.familylevel import cross, match_job, squad, starters
from fbi.familylevel.starters import Past
from fbi.familylevel.starters_job import Man, Match, rows_of
from fbi.people import two_numbers

ELEVEN = range(1, 12)
MATCH = {man: (90, 2 if man <= 5 else 0) for man in ELEVEN} | {12: (0, 0)}
NAMES = {man: f"Hombre {man}" for man in range(1, 30)}
AT = datetime(2026, 12, 31, 16, tzinfo=UTC)


def team() -> squad.Usual:
    found = squad.usual([MATCH] * 8, NAMES)
    assert found is not None
    return found


def sheet(*men: int) -> dict[int, bool]:
    return {**dict.fromkeys(men, True), **dict.fromkeys(range(20, 27), False)}


def test_a_team_knows_how_its_men_are_called_and_only_its_men() -> None:
    assert team().names == {man: f"Hombre {man}" for man in ELEVEN}, "who never played is no part of it"
    assert squad.usual([MATCH] * 8) == squad.Usual(8, team().parts), "without names it is the team it was"


def test_a_man_filed_under_another_number_is_not_missing() -> None:
    listed = sheet(901, *range(2, 12))
    alone = squad.off_the_sheet(team(), listed)
    assert alone is not None and alone.shots_out == pytest.approx(team().parts[1][1]), "by his number he is out, and a man who takes its shots with him"
    assert squad.off_the_sheet(team(), squad.by_the_figures(listed, {901: 1})) == squad.NOBODY
    assert squad.by_the_figures(listed, {}) == listed


def test_the_version_of_a_figure_with_the_sheet_says_how_a_man_is_known() -> None:
    effects, spec = match_job.Measured(cross.load(), squad.load()), match_job.SPECS[0]
    assert match_job.spec_of(spec, "sheet", effects).endswith(f",men={two_numbers.RULE}")
    assert "men=" not in match_job.spec_of(spec, "list", effects) and "men=" not in match_job.spec_of(spec, None, effects), "the source's list has the number of the figures"


def test_a_starter_brings_what_he_did_under_his_two_numbers() -> None:
    def match(days: int, goals: int) -> tuple[Past, float]:
        return Past(AT - timedelta(days=days), 90, True, {"goals": goals}, {"goals": 2}), 1.0

    past = {17: [match(30, 1), match(20, 1), match(10, 1)], 901: [match(3, 0)]}
    said = {man.numbers: rows_of(Match(5, AT, 1, 10, 11), [man], sides={"goals": (1.5, 1.0, "v")}, past=past, known=starters.load(), shown=frozenset({"goals"}))[0]
            for man in (Man(901, "home", "F"), Man(901, "home", "F", also=17))}
    alone, whole = said[(901,)], said[(901, 17)]
    assert (alone["past"], whole["past"]) == (1, 4) and whole["part"] > alone["part"] and whole["man"] == 901, "his row keeps the number of the sheet: it is the one the page shows"
    assert whole["input_hash"] != alone["input_hash"]
