"""IA-498 (Plan Maestro, first axis, 4.1 and 4.2): the fields nobody had confirmed, each with the page that says it; the card in the owner's
words; the reserve side that is not one; and the clubs the provider names wrongly."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any, get_args

import pytest

from fbi.competitions import card as cd
from fbi.competitions import rules as rl
from fbi.competitions import sheet as sh
from fbi.ingestion import club_names

TODAY = date(2026, 12, 22)
BASE = sh.loaded()


def row(league: int, **data: Any) -> dict[str, Any]:
    e = sh.entry_of(league)
    out: dict[str, Any] = {"provider_league_id": league, "name": e.name if e else "N", "country": e.country if e else "X",
                           "competition_type": "domestic_league", "tier": 3, "gender": "men", "age_group": "senior", "season": 2026,
                           "teams": 13, "matches": 100, "played": 50, "next_days": 4, "table_rows": 13, "table_groups": 1}
    out.update(data)
    return out


def test_only_two_fields_of_two_hundred_sheets_are_left_unconfirmed() -> None:
    left = {e.league_id: e.unconfirmed for e in BASE.sheets.competitions if e.unconfirmed and e.research is None}  # IA-605's new ones apart
    assert left == {475: ("legs",), 667: ("source",)}, "the final of the Paulistao is still to be agreed; club friendlies have no organiser"
    assert BASE.sheets.version >= 4


def test_every_league_says_whether_reserve_sides_play_in_it() -> None:
    leagues = [e for e in BASE.sheets.competitions if e.kind == "league"]
    silent = {e.league_id for e in leagues if e.reserves is None}
    assert len(leagues) == 104 + 43 + 5 + 19 and silent == {297, 322}, "IA-605: no page read says it of Thailand's second division nor of Jamaica's league"
    said = {e.league_id: e.reserves for e in leagues}
    assert (said[263], said[303], said[99], said[307]) == ("allowed", "allowed", "barred", "none_playing")


def test_a_confirmed_field_has_its_page_and_a_field_has_one() -> None:
    with_pages = [e for e in BASE.sheets.competitions if e.evidence]
    assert len(with_pages) >= 70 and sum(v.official for e in with_pages for v in e.evidence) >= 70, "the organiser's own page, mostly"
    for e in with_pages:
        assert not {v.field for v in e.evidence} & set(e.unconfirmed), e.league_id
    twice = {"league_id": 1, "name": "Liga", "country": "Xx", "official": "La Liga", "kind": "cup", "review_by": "2027-07-01",
             "source": {"publisher": "Liga", "url": "https://liga.example"}}
    page = {"field": "aka", "url": "https://liga.example/a"}
    with pytest.raises(ValueError, match="one page"):
        sh.CompetitionEntry.model_validate({**twice, "evidence": [page, page]})
    with pytest.raises(ValueError, match="one page"):
        sh.CompetitionEntry.model_validate({**twice, "evidence": [page], "unconfirmed": ["aka"]})


@pytest.mark.parametrize(("league", "name"), [(271, "OTP Bank Liga"), (128, "Torneo Mercado Libre"), (233, "ORA League"),
                                              (244, "Jalkapalloliiga"), (144, "Jupiler Pro League"), (45, "FA Cup")])
def test_the_name_of_this_season_is_known(league: int, name: str) -> None:
    e = sh.entry_of(league)
    assert e is not None and name in (e.official, *e.aka)


@pytest.mark.parametrize(("league", "to"), [(504, "AFC Champions League Two"), (560, "AFC Champions League Elite"),
                                            (824, "AFC Champions League Elite"), (874, "AFC Champions League Two"),
                                            (323, "AFC Challenge League")])
def test_where_a_competition_leads_is_what_its_federation_says_for_this_season(league: int, to: str) -> None:
    e = sh.entry_of(league)
    assert e is not None and to in {f.to for f in e.feeds if f.via == "qualification"}


def test_every_code_of_a_sheet_has_words_for_a_person() -> None:
    assert set(cd.KIND_WORDS) == set(get_args(sh.Kind)) and set(cd.FORMAT_WORDS) == set(get_args(sh.Format))
    assert set(cd.LEGS_WORDS) == set(get_args(sh.Legs)) and set(cd.AGGREGATE_WORDS) == set(get_args(sh.Aggregate))
    assert set(cd.RESERVES_WORDS) == set(get_args(sh.Reserves)) and set(cd.VIA_WORDS) == set(get_args(sh.Via))
    assert set(cd.AVAILABILITY_WORDS) == set(get_args(cd.Availability)) and set(cd.FIELD_WORDS) == set(get_args(sh.Field_))
    assert set(cd.NOT_CODED_WORDS) == {*get_args(rl.NotCodedReason), "no_season"}
    assert set(cd.GAP_WORDS) >= set(get_args(sh.Gap)) and set(cd.FINDING_NAMES) == set(get_args(cd.Finding))
    lib = rl.library()
    for e in BASE.sheets.competitions:
        text = cd.card_of(row(e.league_id), today=TODAY, zones_reviewed=lambda _k: False, library=lib).text()
        for code in ("league_then", "groups_then", "two_legged", "none_playing", "annual_table", "relegation →", "available", "reglamento_no"):
            assert code not in text, (e.league_id, code)


def test_a_reserve_side_where_none_plays_is_said() -> None:
    names = ["East Bengal II", "Goa", "Willem II", "Jong Ajax", "Barcelona U19", "Juan Pablo II College", "Benfica B", "B 93"]
    assert cd.reserve_sides(names) == ("Barcelona U19", "Benfica B", "East Bengal II", "Jong Ajax")
    isl = cd.card_of(row(323, reserve_sides=["East Bengal II"]), today=TODAY, zones_reviewed=lambda _k: True)
    found = [w for w in cd.watch([isl], today=TODAY) if w.finding == "reserve_listed"]
    assert [w.detail for w in found] == ["East Bengal II"] and "Filiales en la temporada: East Bengal II" in isl.text()
    assert isl.as_json()["season_data"]["reserve_sides"] == ["East Bengal II"]
    allowed = cd.card_of(row(141, reserve_sides=["Real Sociedad II"]), today=TODAY, zones_reviewed=lambda _k: True)
    dutch = cd.card_of(row(88, reserve_sides=["Willem II"]), today=TODAY, zones_reviewed=lambda _k: True)
    assert not [w for w in cd.watch([allowed, dutch], today=TODAY) if w.finding == "reserve_listed"], "where they may play, or a first team"


def test_a_club_the_provider_names_wrongly_has_its_name_until_the_provider_changes_it() -> None:
    assert club_names.corrected(21137, "East Bengal II") == "East Bengal" and club_names.corrected(1460, "Popayan") == "Boca Juniors de Cali"
    assert club_names.corrected(21137, "Emami East Bengal") == "Emami East Bengal", "a name it changes later is kept"
    assert club_names.corrected(3463, "East Bengal II") == "East Bengal II", "the line is of one club"
    assert all(club_names.loaded()[i].checked_on <= TODAY for i in (21137, 1460))


def test_the_file_of_the_names_refuses_a_club_twice_and_a_name_that_corrects_nothing(tmp_path: Path) -> None:
    line = ("  - {provider_team_id: 1, provider_says: \"Uno\", name: \"%s\", why: \"the page of the club says so\", "
            "source: \"https://club.example\", checked_on: 2026-12-22}\n")
    file = tmp_path / "club_names.yaml"
    file.write_text("schema: provider-club-names/1\nnames:\n" + line % "Dos" + line % "Dos", encoding="utf-8")
    with pytest.raises(club_names.ClubNamesError, match="twice"):
        club_names.read(file)
    file.write_text("schema: provider-club-names/1\nnames:\n" + line % "Uno", encoding="utf-8")
    with pytest.raises(club_names.ClubNamesError, match="is the provider's"):
        club_names.read(file)
    with pytest.raises(club_names.ClubNamesError):
        club_names.read(tmp_path / "none.yaml")
