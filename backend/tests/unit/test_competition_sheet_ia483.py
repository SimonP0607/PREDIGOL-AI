"""IA-483: the sheet of a competition - the division the provider does not give, in a versioned base, and the level it gives behind a switch."""

from __future__ import annotations

import re
from datetime import UTC, date, datetime
from pathlib import Path

import pytest
from scripts import ia_competition_sheets as cli

from fbi.ai import research_order
from fbi.ai.day import DayFixture
from fbi.competitions import rules as rl
from fbi.competitions import sheet as sh

TODAY = date(2026, 12, 19)
BASE = sh.loaded()


def fixture(league: int | None, *, tier: int | None = None, market: bool = True, club: str | None = None) -> DayFixture:
    return DayFixture(1, datetime(2026, 12, 20, 20, tzinfo=UTC), 1, "C", "X", tier, "H", "A", market, None, None, 0.0, False, league, club)


def row(league: int, kind: str = "domestic_league", season: int | None = 2026) -> dict[str, object]:
    return {"provider_league_id": league, "name": "N", "country": "X", "competition_type": kind, "tier": 3, "gender": "men",
            "age_group": "senior", "season": season}


def test_the_base_holds_to_its_schema_and_says_where_it_comes_from() -> None:
    s = BASE.sheets
    assert s.version >= 1 and s.checked_on < s.review_by and len(s.source) > 20 and len(BASE.sha256) == 64
    assert len(s.leagues) == len({e.league_id for e in s.leagues}) >= 104
    assert len(s.competitions) == len({e.league_id for e in s.competitions}) >= 200  # IA-488: every tracked competition
    out, code = cli.cmd_check(cli.build_parser().parse_args(["check"]))
    assert code == cli.OK and out["valid"] is True and out["leagues"] == len(s.leagues) and out["competitions"] == len(s.competitions)


PARTLY_CODED = {
    88: "its 16th goes into the Eerste Divisie's play-offs, over two legs: that competition's rulebook has them",
    475: "the final, one match or two legs, is still to be agreed (art. 14): the sheet marks it unconfirmed"}


def test_the_sheet_says_what_the_regulation_read_says() -> None:
    """IA-496: a sheet was annotated before most regulations were read; where one is active, its format and its ties are the regulation's."""
    newest: dict[int, rl.CompetitionRules] = {}
    for f in rl.library().files:
        if f.rules.state == "coded":
            newest[f.rules.league_id] = f.rules
    assert len(newest) >= 124
    for league, rules in newest.items():
        entry = sh.entry_of(league)
        assert entry is not None and entry.format is not None, league
        ties = {p.knockout.legs for _t, p in rules.phases() if p.knockout is not None}
        if not ties:
            continue
        said = "single" if ties == {1} else "two_legged" if ties <= {2, 3} else "mixed"
        assert entry.legs == said or league in PARTLY_CODED, (league, entry.legs, said)
        assert "legs" not in entry.unconfirmed or league in PARTLY_CODED, league
    assert sh.entry_of(475) is not None and "legs" in sh.entry_of(475).unconfirmed  # type: ignore[union-attr]
    assert all(e.format is not None for e in BASE.sheets.competitions), "every competition followed has its format"


@pytest.mark.parametrize(("league", "division", "level"), [
    (39, 1, "A"), (140, 1, "A"), (239, 1, "A"), (344, 1, "A"),  # first divisions, big or small
    (40, 2, "A"), (79, 2, "A"), (141, 2, "A"), (136, 2, "A"), (62, 2, "A"),  # second divisions with heavy press
    (240, 2, "B"), (204, 2, "B"), (41, 3, "B"), (42, 4, "B"), (58, 7, "B"),  # the other men's national leagues
    (44, 1, None), (712, 1, None),  # a women's league: the level it had
    (475, 1, None),  # a regional championship
])
def test_the_division_and_the_level_it_gives(league: int, division: int, level: str | None) -> None:
    assert sh.division_of(league) == division and sh.level_for(league) == level


def test_a_league_the_base_does_not_list_has_no_division() -> None:
    assert sh.division_of(999_999) is None and sh.level_for(999_999) is None and sh.level_for(None) is None


def test_heavy_press_is_said_of_a_mens_national_second_division_only() -> None:
    with pytest.raises(ValueError, match="heavy press"):
        sh.LeagueEntry(league_id=1, name="Liga", country="Xx", official="Liga", kind="league", division=1, pyramid="men",
                       scope="national", press="high", review_by=date(2027, 7, 1), unconfirmed=("source",))


def test_an_invalid_base_is_refused(tmp_path: Path) -> None:
    bad = tmp_path / "sheets.yaml"
    text = sh.SHEETS_FILE.read_text(encoding="utf-8")
    bad.write_text(re.sub(r"^version: \d+$", "version: 0", text, count=1, flags=re.MULTILINE), encoding="utf-8")
    with pytest.raises(sh.SheetError):
        sh.read(bad)


def test_the_sheet_says_what_is_known_and_what_is_not() -> None:
    lib = rl.library()
    coded = next(f for f in lib.files if f.rules.state == "coded" and sh.entry_of(f.rules.league_id) is not None)
    league, season = coded.rules.league_id, coded.rules.seasons[0]
    known = sh.sheet_of(row(league, season=season), today=TODAY, zones_reviewed=lambda _k: True)
    assert known.rules_status == "coded" and known.rules_version == coded.rules.version and known.zones_reviewed is True
    assert known.division == sh.division_of(league) and "rules" not in known.gaps and "zones" not in known.gaps and "division" not in known.gaps
    assert "review" in known.gaps  # the base was annotated, never compared with the federation's document: said as such

    bare = sh.sheet_of(row(344), today=TODAY, zones_reviewed=lambda _k: False)
    assert bare.rules_status == "reglamento_no_codificado" and bare.rules_reason and {"rules", "zones"} <= set(bare.gaps)

    unknown = sh.sheet_of(row(999_999), today=TODAY, zones_reviewed=lambda _k: False)
    assert unknown.division is None and unknown.level_by_division is None and {"division", "sheet"} <= set(unknown.gaps)

    cup = sh.sheet_of(row(999_998, kind="domestic_cup"), today=TODAY, zones_reviewed=lambda _k: False)
    assert cup.zones_reviewed is None and "division" not in cup.gaps and "zones" not in cup.gaps and "sheet" in cup.gaps

    no_season = sh.sheet_of(row(39, season=None), today=TODAY)
    assert no_season.rules_reason == "no_season" and no_season.zones_reviewed is None

    late = sh.sheet_of(row(39), today=date(2027, 7, 2))
    assert late.review_due and "review" in late.gaps
    cover = sh.coverage([known, bare, unknown, cup])
    assert cover["leagues"] == 3 and cover["leagues_with_division"] == 2 and cover["leagues_without_division"] == [999_999]
    assert known.as_json()["base"]["version"] == BASE.sheets.version


def test_the_switch_is_born_off_and_only_its_word_turns_it_on(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(research_order.DIVISION_SWITCH, raising=False)
    assert not research_order.by_division_on() and research_order.level_of(fixture(344, tier=4)) == "C"
    monkeypatch.setenv(research_order.DIVISION_SWITCH, "1")
    assert not research_order.by_division_on()
    monkeypatch.setenv(research_order.DIVISION_SWITCH, "on")
    assert research_order.by_division_on() and research_order.level_of(fixture(344, tier=4)) == "A"


def test_the_division_raises_a_level_and_never_lowers_one() -> None:
    order = research_order.LEVELS
    assert research_order.level_of(fixture(344, tier=4), by_division=True) == "A"  # a small country's first division
    assert research_order.level_of(fixture(344, tier=4, market=False), by_division=True) == "A"  # with or without a price
    assert research_order.level_of(fixture(58, tier=13), by_division=True) == "B"
    assert research_order.level_of(fixture(58, tier=13), by_division=False) == "C"
    assert research_order.level_of(fixture(999_999, tier=13, market=False), by_division=True) == "D"  # no sheet: the level it had
    for e in BASE.sheets.leagues:
        for tier in (1, 2, 4, None):
            for market in (True, False):
                for club in (None, "A", "B"):
                    f = fixture(e.league_id, tier=tier, market=market, club=club)
                    before, after = research_order.level_of(f, by_division=False), research_order.level_of(f, by_division=True)
                    assert order.index(after) <= order.index(before), (e.league_id, tier, market, club)
