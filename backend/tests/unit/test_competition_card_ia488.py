"""IA-488 (Plan Maestro, first axis, 4.1 to 4.3): the sheet of every tracked competition, its card and the daily watch of what must be read
again."""

from __future__ import annotations

from datetime import date
from typing import Any

import pytest

from fbi.competitions import card as cd
from fbi.competitions import rules as rl
from fbi.competitions import sheet as sh

TODAY = date(2026, 12, 21)
BASE = sh.loaded()


def row(league: int, kind: str = "domestic_league", season: int | None = 2026, **data: Any) -> dict[str, Any]:
    out: dict[str, Any] = {"provider_league_id": league, "name": "N", "country": "X", "competition_type": kind, "tier": 3, "gender": "men",
                           "age_group": "senior", "season": season, "start_date": date(2026, 8, 1), "end_date": date(2027, 5, 30),
                           "teams": 20, "rounds": 38, "current_round": "Regular Season - 17", "matches": 380, "played": 170, "next_days": 10,
                           "table_rows": 20, "table_groups": 1, "with_form": 20, "with_home": 20, "with_words": 8,
                           "leaders": ["topassists", "topscorers"], "season_stats_teams": 20, "with_clean_sheets": 20, "window_played": 60,
                           "team_stats": 60, "shots": 60, "corners": 59, "fouls": 40, "cards": 0, "player_stats": 10, "lineups": 60}
    out.update(data)
    return out


def test_every_entry_of_the_base_is_a_whole_sheet() -> None:
    s = BASE.sheets
    assert s.schema_ == "competition-sheets/2" and len(s.competitions) == 200 + 43 + 28 + 41, "the 200 competitions tracked on 21-dic-2026, the 43 of IA-605, the 28 of IA-606 and the 41 of IA-607"
    kinds = {e.kind for e in s.competitions}
    assert {"league", "cup", "supercup", "continental_clubs", "national_teams", "friendlies"} <= kinds
    for e in s.competitions:
        assert e.official.strip() and e.review_by > s.checked_on, e.league_id
        assert (e.kind == "league") == (e.division is not None), e.league_id
        assert e.source is not None or "source" in e.unconfirmed, e.league_id
        assert e.confederation is not None or e.kind == "friendlies", e.league_id
    assert sum(e.source is not None for e in s.competitions) >= 190, "the official source of nearly every competition"
    world = [e for e in s.competitions if e.country == "World"]
    assert world and all(e.confederation is not None or e.kind == "friendlies" for e in world), "the international ones too"


@pytest.mark.parametrize(("league", "kind", "confederation"), [
    (2, "league_phase_then_knockout", "UEFA"), (13, None, "CONMEBOL"), (531, "single_match", "UEFA"), (1, None, "FIFA"),
    (239, "split_season", "CONMEBOL"), (39, "league", "UEFA"), (40, "league_then_playoffs", "UEFA")])
def test_a_few_sheets_say_what_the_competition_is(league: int, kind: str | None, confederation: str) -> None:
    e = sh.entry_of(league)
    assert e is not None and e.confederation == confederation
    if kind is not None:
        assert e.format == kind, (league, e.format)
    assert sh.entry_of(531) is not None and sh.entry_of(531).kind == "continental_supercup"  # type: ignore[union-attr]
    assert sh.entry_of(10) is not None and sh.entry_of(10).kind == "friendlies"  # type: ignore[union-attr]


def test_an_entry_says_its_source_or_that_it_has_none_and_a_name_once() -> None:
    with pytest.raises(ValueError, match="source"):
        sh.CompetitionEntry(league_id=1, name="Copa", country="Xx", official="Copa", kind="cup", review_by=date(2027, 1, 1))
    with pytest.raises(ValueError, match="twice"):
        sh.CompetitionEntry(league_id=1, name="Copa", country="Xx", official="Copa", aka=("Copa",), kind="cup", review_by=date(2027, 1, 1),
                            unconfirmed=("source",))
    with pytest.raises(ValueError, match="division"):
        sh.CompetitionEntry(league_id=1, name="Copa", country="Xx", official="Copa", kind="cup", division=1, review_by=date(2027, 1, 1),
                            unconfirmed=("source",))


@pytest.mark.parametrize(("have", "of", "want"), [(9, 10, "available"), (8, 10, "partial"), (0, 10, "absent"), (0, 0, "unknown"),
                                                  (None, None, "unknown"), (10, 10, "available")])
def test_what_the_provider_gives_is_counted_never_filled(have: int | None, of: int | None, want: str) -> None:
    assert cd.availability(have, of) == want


def test_the_card_puts_the_sheet_the_rules_and_the_data_together() -> None:
    lib = rl.library()
    c = cd.card_of(row(39), today=TODAY, zones_reviewed=lambda _k: True, library=lib)
    assert c.sheet.entry is not None and c.sheet.entry.official
    assert c.rules is not None and c.rules.points == (3, 1, 0) and c.rules.phases and c.rules.sources
    assert c.data["corners"] == "available" and c.data["fouls"] == "partial" and c.data["cards"] == "absent"
    assert c.data["player_stats"] == "partial" and c.data["scorers"] == "available" and c.data["clean_sheets"] == "available"
    assert c.data["table"] == "available" and c.data["form"] == "available"
    j = c.as_json()
    assert j["version"] == cd.VERSION and j["sheet"]["official"] and j["rules_summary"]["points"] == [3, 1, 0]
    text = c.text()
    assert "Nombre oficial" in text and "Reglamento v" in text and "córners: sí" in text

    bare = cd.card_of(row(344, table_rows=0, leaders=[], window_played=0), today=TODAY, zones_reviewed=lambda _k: False, library=lib)
    assert bare.rules is None and bare.data["table"] == "absent" and bare.data["corners"] == "unknown" and bare.data["scorers"] == "absent"
    assert "table" in bare.gaps and "zones" in bare.sheet.gaps and "Reglamento: no codificado" in bare.text()

    cup = cd.card_of(row(45, kind="domestic_cup", table_rows=0), today=TODAY, library=lib)
    assert "table" not in cup.data and cup.data["clean_sheets"] == "unknown" and cup.sheet.entry is not None


def test_the_watch_says_what_must_be_read_again_the_soonest_first() -> None:
    lib = rl.library()
    unread = cd.card_of(row(344, next_days=5), today=TODAY, zones_reviewed=lambda _k: False, library=lib)
    quiet = cd.card_of(row(344, next_days=0), today=TODAY, zones_reviewed=lambda _k: False, library=lib)
    changed = cd.card_of(row(39, next_days=9), today=TODAY, zones_reviewed=lambda _k: True, words_changed=True, library=lib)
    nosheet = cd.card_of(row(999_999, kind="domestic_cup", next_days=2), today=TODAY, library=lib)
    late = cd.card_of(row(45, kind="domestic_cup"), today=date(2028, 1, 1), library=lib)
    items = cd.watch([unread, quiet, changed, nosheet, late], today=date(2026, 12, 21))
    found = {(w.league_id, w.finding) for w in items}
    assert (344, "zones_unread") in found and (39, "words_changed") in found and (999_999, "no_sheet") in found
    assert not any(w.league_id == 344 and w.next_days == 0 and w.finding == "zones_unread" for w in items), "a league that does not play soon"
    assert items[0].league_id == 39, "the one that plays soonest first"
    late_items = cd.watch([late], today=date(2028, 1, 1))
    assert [w.finding for w in late_items] == ["entry_due"]
    text = cd.text_watch(items, limit=2)
    assert text.startswith("Competiciones por revisar: ") and f"y {len(items) - 2} más" in text
    assert cd.text_watch([]) == "Competiciones: nada que revisar hoy."


def test_teams_that_are_not_the_rules_teams_are_said() -> None:
    lib = rl.library()
    c = cd.card_of(row(39, teams=22), today=TODAY, zones_reviewed=lambda _k: True, library=lib)
    assert c.rules is not None and c.rules.phases[0].teams == 20
    assert ("teams_differ" in {w.finding for w in cd.watch([c], today=TODAY)})
    same = cd.card_of(row(39, teams=20), today=TODAY, zones_reviewed=lambda _k: True, library=lib)
    assert "teams_differ" not in {w.finding for w in cd.watch([same], today=TODAY)}
