"""IA-661 (31-dic-2026): the daily watch says when a knock-out phase holds more clubs than it has.

Costa Rica's Gran Final of the Apertura 2026 was filed by the provider under «Apertura - Final», the label of the final of the second phase
played a week before: three clubs in a phase of two. Every pairing had its two matches, so the watch of the calendar saw nothing, and the first
leg of the tie for the title was told as that final until a person read its page (IA-659). Pure: the repository's rulebooks.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import date

from fbi.competitions import card as cd
from fbi.competitions import rules as rl
from fbi.competitions import season_tables as st
from fbi.competitions import season_watch as sw
from fbi.competitions import table_check as tc

ALA, CAR, SAP = 817, 818, 819
LABEL = "Apertura - Final"


def match(fixture: int, home: int, away: int, day: date, goals: tuple[int, int] | None = (1, 0)) -> st.Match:
    return st.Match(season=2026, fixture=fixture, round=LABEL, status="FT" if goals is not None else "NS", home=home, away=away,
                    home_goals=None if goals is None else goals[0], away_goals=None if goals is None else goals[1], day=day)


CALENDAR = [match(1, ALA, CAR, date(2026, 12, 24)), match(2, CAR, ALA, date(2026, 12, 27), (3, 0)),
            match(3, CAR, SAP, date(2026, 12, 31), None), match(4, SAP, CAR, date(2027, 1, 3), None)]
"""What the provider holds under the label: the final of the second phase, and then the Gran Final."""


def version(n: int) -> rl.CompetitionRules:
    return next(f.rules for f in rl.library().versions(162) if f.rules.version == n)


def test_the_rulebook_that_read_one_series_under_the_label_is_told_it_holds_two() -> None:
    whole = version(1).model_copy(update={"valid_to": None})  # as it was on 30 Dec 2026, in force for the whole season
    found = tc.calendar(whole, 2026, CALENDAR)
    assert found.legs == (), "each pairing has its two matches: the legs said nothing"
    assert found.crowded == ({"phase": "apertura.final", "round": LABEL, "clubs": 3, "teams": 2},) and not found.holds
    told, = (i for i in sw.tables(162, "Primera División", "Costa-Rica", 0, whole, [], found, {}) if i.finding == "phase_crowded")
    assert told.detail.startswith("«Apertura - Final»: 3 clubes y la fase es de 2.") and "phase_crowded" in cd.FINDING_NAMES


def test_each_version_is_asked_of_the_matches_of_its_days() -> None:
    for n in (1, 2):
        found = tc.calendar(version(n), 2026, CALENDAR)
        assert found.crowded == () and found.holds, f"version {n}: two clubs in its days"


def test_a_round_of_long_ago_is_nobodys_reading_today() -> None:
    whole = version(1).model_copy(update={"valid_to": None})
    assert tc.calendar(whole, 2026, CALENDAR, since=date(2026, 12, 21)).crowded != ()
    assert tc.calendar(whole, 2026, CALENDAR, since=date(2027, 1, 20)).crowded == (), "its last match was seventeen days before"
    undated = [replace(m, day=None) for m in CALENDAR]
    assert tc.calendar(whole, 2026, undated, since=date(2027, 1, 20)).crowded != (), "a match with no day is read as one of now"

