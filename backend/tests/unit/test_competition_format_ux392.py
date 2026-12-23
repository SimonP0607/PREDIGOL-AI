"""UX-392: how a competition is played, as codes for the web - the phases of its regulation, where each place goes on to and what its sheet
says -, checked over every regulation read and every sheet: nothing is said that they do not have."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, get_args

import pytest

from fbi.api.contracts.competition_format import (
    CompetitionFormatOut,
    FormatCompetition,
    FormatStep,
    FormatTable,
    FormatVenue,
    Stake,
)
from fbi.api.services import competition_format as svc
from fbi.competitions import rules as rl
from fbi.competitions import sheet as sh

SHEETS = sh.loaded().sheets.competitions
FOLLOWED = {e.league_id: FormatCompetition(id=e.league_id, name=e.name, country=e.country) for e in SHEETS}
PRIMERA_A, PRIMERA_B, COPA, SUPERLIGA_DK, UCL = 239, 240, 241, 119, 2


def newest(league: int) -> rl.Coded | None:
    return next((found for s in (2027, 2026, 2025) if isinstance(found := rl.rules_for(league, s), rl.Coded)), None)


def served(league: int) -> CompetitionFormatOut:
    coded = newest(league)
    out = svc.format_of(league, 2026 if coded is None else coded.season, sh.entry_of(league), coded, FOLLOWED)
    assert out is not None
    return out


CODED = {e.league_id: c for e in SHEETS if (c := newest(e.league_id)) is not None}


def test_the_rounds_lose_their_matchday() -> None:
    assert svc.round_names(["Apertura - *", "Apertura - [0-9]*", "Clausura - Quadrangular - *", "Relegation Play-offs*", "Final"]) == [
        "Apertura", "Clausura - Quadrangular", "Relegation Play-offs", "Final"]


@pytest.mark.parametrize(("name", "country", "league"), [
    ("Superliga", "Denmark", SUPERLIGA_DK),
    ("Superliga", "Austria", None),  # Denmark's, Romania's and Colombia's have that name; Austria has none
    ("CONMEBOL Libertadores 2028 preliminary phase", "Brazil", 13),
    ("2027 Concacaf Gold Cup Prelims", None, 22),
    ("Primera B 2027", "Colombia", PRIMERA_B),
    ("UEFA Europa League / UEFA Conference League", "Serbia", None),  # one or the other: it does not say which
    ("a competition nobody follows", "Colombia", None),
    (None, "Colombia", None)])
def test_a_competition_is_found_by_the_name_a_regulation_gives_it(name: str | None, country: str | None, league: int | None) -> None:
    assert svc.league_named(name, country=country) == league


@pytest.mark.parametrize(("kind", "target", "round_"), [
    ("next_phase", "Fase II - Octavos de final", "Round of 16"),
    ("next_phase", "cuadrangulares semifinales", "Quadrangular"),  # not the semi-finals
    ("playoff_place", "Playoffs de Octavos de Final, against a group third of the Libertadores 2027", "Play-offs"),
    ("playoff_place", "League A/B play-offs, for a place in League A", "Play-offs A/B"),
    ("next_phase", "Finals Series elimination finals (3 v 6, 4 v 5)", None),
    ("continental", "UEFA Champions League third qualifying round 2027/28", "Qualifying Rounds"),
    ("continental", "CONMEBOL Libertadores 2028 group stage", None),  # its main phase needs no saying
    ("relegation_playoff", "League A/B play-offs", None)])
def test_the_round_a_place_goes_on_to_is_the_one_the_regulation_names(kind: str, target: str, round_: str | None) -> None:
    zone = rl.Zone.model_validate({"kind": kind, "from": 1, "to": 1, "target": target})
    assert svc.enters(zone) == round_


def test_every_round_a_place_goes_on_to_is_played_later_in_its_tournament() -> None:
    """In all the regulations read. The women's Champions League calls play-offs what the provider files as its last sixteen."""
    seen = 0
    for league in CODED:
        for t in served(league).tournaments:
            for i, step in enumerate(t.steps):
                later = [r for s in t.steps[i + 1:] for r in s.rounds]
                for p in step.places:
                    if p.enters is None or p.kind == "continental" or (league, p.enters) == (525, "Play-offs"):
                        continue
                    seen += 1
                    assert any(p.enters.removesuffix("s") in r for r in later), (league, p.enters, later)
    assert seen >= 45


def test_every_knock_out_phase_says_what_it_is_played_for() -> None:
    steps = [(league, s) for league in CODED for t in served(league).tournaments for s in t.steps]
    assert len(steps) > 400
    assert [(league, s.rounds) for league, s in steps if s.kind == "knockout" and s.stake is None] == []
    assert all(s.stake is None for _league, s in steps if s.kind != "knockout")


def test_the_colombian_league_says_who_takes_the_places_of_the_year() -> None:
    f = served(PRIMERA_A)
    assert [len(t.steps) for t in f.tournaments] == [4, 3] and all(t.table is None for t in f.tournaments)
    year, average = f.tables
    assert (year.kind, average.kind, average.seasons) == ("year", "average", 3)
    libertadores, sudamericana = year.spots
    assert libertadores.to is not None and libertadores.to.name == "CONMEBOL Libertadores"
    assert [(x.source, x.places, x.tournament) for x in libertadores.takers] == [("champion", 1, 0), ("champion", 1, 1), ("table_rank", 2, None)]
    assert [(x.source, x.places, x.cup and x.cup.id) for x in sudamericana.takers] == [("cup_winner", 1, COPA), ("table_rank", 3, None)]
    assert year.places == []  # the range those places can reach is not told beside who takes them
    assert [(p.kind, p.bottom) for p in average.places] == [("relegation", 2)]
    assert [(x.via, x.competition.id) for x in f.links if x.via == "relegation"] == [("relegation", PRIMERA_B)]


def test_a_league_that_splits_ends_in_its_final_table() -> None:
    splits = {league: t for league in CODED for t in served(league).tournaments if t.table is not None}
    assert len(splits) >= 7
    for league, t in splits.items():
        assert t.table is not None and t.table.kind == "final"
        assert next(p for p in t.table.places if p.kind == "champion").first == 1, league


def test_a_table_of_one_tournament_is_no_other_table() -> None:
    """The first of the MLS overall table wins the Supporters' Shield: told as «champion» it would be the league's."""
    assert CODED[253].rules.tables and served(253).tables == []


def test_without_a_regulation_it_says_what_the_sheet_says() -> None:
    f = served(268)  # Uruguay
    assert f.season is None and f.tournaments == [] and f.points is None
    assert f.format == "split_season" and f.text and f.aggregate == "annual_and_averages" and f.source is not None and f.source.title is None


def test_a_season_with_no_regulation_takes_the_one_before() -> None:
    assert (last := svc.regulation(PRIMERA_A, 2027)) is not None and last.season == 2026
    assert svc.regulation(PRIMERA_A, 2029) is None and svc.regulation(PRIMERA_A, None) is None


def test_every_sheet_is_served_and_what_changes_is_not_of_the_past() -> None:
    for e in SHEETS:
        f = served(e.league_id)
        shown = f.season if f.season is not None else f.current_season
        assert shown is not None and all(c.season >= shown for c in f.changes)
        assert [c.season for c in f.changes] == sorted(c.season for c in f.changes)
        assert (f.text is None) or f.season is None
    assert svc.format_of(1, 2026, None, None, {}) is None


@pytest.mark.parametrize("language", ["es", "en"])
def test_every_code_has_its_words_in_the_web(language: str) -> None:
    """A code without words would reach the reader as «competitions.format.criterion.new»."""
    locale = Path(__file__).resolve().parents[3] / "web" / "src" / "locales" / language / "competitions.json"
    words: dict[str, Any] = json.loads(locale.read_text(encoding="utf-8"))["format"]
    levels = get_args(get_args(rl.Knockout.model_fields["level"].annotation)[0])
    assert set(get_args(rl.Criterion)) <= set(words["criterion"]) and len(levels) > 5 and set(levels) <= set(words["decides"])
    assert set(get_args(rl.ZoneKind)) <= set(words["gives"])
    assert set(get_args(FormatTable.model_fields["kind"].annotation)) <= set(words["table"])
    assert set(get_args(sh.Format)) - {"friendlies"} == set(words["general"])  # friendlies have no tab
    assert set(get_args(sh.Legs)) == set(words["legsGeneral"]) and set(get_args(sh.Via)) <= set(words["links"])
    assert set(get_args(Stake)) - {"title"} == set(words["stake"]) == set(words["wins"])
    assert {"1", "2", "3"} == set(words["legs"])
    whens = set(get_args(rl.Tiebreak.model_fields["when"].annotation)) | set(get_args(rl.Tiebreak.model_fields["matches"].annotation))
    assert whens - {"always", "all"} == set(words["criterionWhen"])
    assert set(get_args(get_args(FormatStep.model_fields["h2h"].annotation)[0])) | {"upTo"} == set(words["h2h"])
    assert set(get_args(get_args(FormatTable.model_fields["adds"].annotation)[0])) == set(words["table"]["adds"])
    assert {"season", "seasons"} == set(words["ties"]["over"]) and {"allowed", "barred"} == set(words["sheet"]["reserves"])
    pairing, home = (set(get_args(get_args(FormatStep.model_fields[f].annotation)[0])) for f in ("pairing", "home"))
    assert pairing == set(words["pairing"]) and home == set(words["atHome"]["1"])
    assert home - {"neutral"} == set(words["atHome"]["2"])  # nobody plays a return at a neutral ground (tests/unit/test_draws_ia528.py)


def test_the_regulation_is_the_source_and_not_a_note_beside_it() -> None:
    for league, coded in CODED.items():
        source = served(league).source
        assert source is not None and source.title is not None and source.url == svc.main_source(coded.rules.sources).url
        assert source.read_on is not None
    assert "Champions League" in (served(UCL).source.title or "")  # type: ignore[union-attr]


# ── the fine print, the calendar and the sheet's own words (the owner, 22-dec-2026: «todos sus detalles sin nada quedarse afuera») ──────────

AT = datetime(2026, 5, 1, 12, tzinfo=UTC)


def a_round(first: datetime, days: int, matches: int, played: int) -> svc.Round:
    return svc.Round(first=first, last=first + timedelta(days=days), matches=matches, played=played)


def test_a_phase_is_played_from_its_first_match_to_its_last() -> None:
    league = CODED[PRIMERA_A].rules.tournaments[0].phases[0]
    calendar = {"Apertura - 1": a_round(AT - timedelta(days=90), 2, 10, 10), "Apertura - 19": a_round(AT + timedelta(days=9), 1, 10, 0),
                "Clausura - 1": a_round(AT + timedelta(days=70), 2, 10, 0)}
    assert league.covers("Apertura - 1") and not league.covers("Clausura - 1")
    assert svc.when(league, calendar, AT) == (AT - timedelta(days=90), AT + timedelta(days=10), True)
    assert svc.when(league, calendar, AT - timedelta(days=100)) == (AT - timedelta(days=90), AT + timedelta(days=10), False)  # not begun
    assert svc.when(league, {}, AT) == (None, None, False)  # still to be drawn


def test_a_phase_that_is_over_or_left_with_a_match_put_off_is_not_being_played() -> None:
    league = CODED[PRIMERA_A].rules.tournaments[0].phases[0]
    over = {"Apertura - 1": a_round(AT - timedelta(days=90), 80, 190, 190)}
    put_off = {"Apertura - 1": a_round(AT - timedelta(days=90), 80, 190, 189)}
    assert svc.when(league, over, AT)[2] is False and svc.when(league, put_off, AT)[2] is False
    assert svc.when(league, put_off, AT - timedelta(days=9))[2] is True  # the day after its last match it still is


def test_only_a_single_match_says_its_ground() -> None:
    semis, final = (p for p in CODED[UCL].rules.tournaments[0].phases if p.key in ("knockout", "final"))
    assert (semis.knockout and semis.knockout.legs, final.knockout and final.knockout.legs) == (2, 1)
    one = svc.Round(first=AT, last=AT, matches=1, played=0, venue="Puskás Aréna", city="Budapest")
    assert svc.ground(final, {final.rounds[0]: one}) == FormatVenue(name="Puskás Aréna", city="Budapest")
    assert svc.ground(semis, {semis.rounds[0]: one}) is None  # the first leg of two: not the tie's ground
    assert svc.ground(final, {final.rounds[0]: svc.Round(first=AT, last=AT, matches=1, played=0)}) is None  # still to be named
    assert svc.ground(final, {}) is None


def test_the_days_reach_the_reader_with_each_phase() -> None:
    coded = CODED[PRIMERA_A]
    last = coded.rules.tournaments[0].phases[-1].rounds[0]
    calendar = {"Apertura - 1": a_round(AT - timedelta(days=90), 2, 10, 10), last: a_round(AT + timedelta(days=40), 4, 2, 0)}
    out = svc.format_of(PRIMERA_A, 2026, sh.entry_of(PRIMERA_A), coded, FOLLOWED, calendar=calendar, now=AT)
    assert out is not None
    league, *_, final = out.tournaments[0].steps
    assert (league.first, league.now) == (AT - timedelta(days=90), False) and final.first == AT + timedelta(days=40)
    assert all(s.first is None and not s.now for s in served(PRIMERA_A).tournaments[0].steps)  # no calendar, no days


def test_the_matches_between_level_teams_wait_where_the_regulation_says() -> None:
    la_liga, premier = served(140).tournaments[0].steps[0], served(39).tournaments[0].steps[0]
    assert la_liga.h2h == "all_played" and la_liga.ties_of_two and any(c.startswith("h2h_") for c in la_liga.ties)
    assert premier.h2h is None and "playoff:decisive" in premier.ties
    national = served(43).tournaments[0].steps[0]  # the National League: only between two
    assert national.h2h_up_to == 2
    for league in CODED:
        for t in served(league).tournaments:
            for s in t.steps:
                looks = any(c.startswith("h2h_") for c in (*s.ties, *s.ties_of_two, *s.ties_live))
                assert looks or (s.h2h is None and s.h2h_up_to is None), league


def test_the_order_while_a_phase_is_played_is_told_where_it_is_another() -> None:
    live = {league for league in CODED for t in served(league).tournaments for s in t.steps if s.ties_live}
    assert 106 in live and len(live) >= 10  # Ekstraklasa: the head-to-head waits for both matches
    assert all(s.ties_live != s.ties for league in live for t in served(league).tournaments for s in t.steps if s.ties_live)


def test_the_average_says_what_it_counts_and_for_whom() -> None:
    year, average = served(PRIMERA_A).tables
    assert (year.adds, year.per_match, year.clubs, year.ties_over) == ("everything", False, [], None)
    assert (average.adds, average.per_match, average.ties_over) == ("first", True, "season")
    assert {c.name: c.seasons for c in average.clubs} == {"Jaguares FC": [2026], "Cúcuta Deportivo": [2026], "Llaneros FC": [2025, 2026]}
    assert average.ties[0] == "points"
    averages = [t for league in CODED for t in served(league).tables if t.kind == "average"]
    assert averages and all(t.ties_over in ("season", "seasons") and t.per_match for t in averages)
    argentina = next(t for t in served(128).tables if t.kind == "year")
    assert argentina.adds == "tables"


def test_the_halves_of_a_league_that_splits_keep_their_places() -> None:
    finals = [t.table for league in CODED for t in served(league).tournaments if t.table is not None]
    assert len([t for t in finals if t.halves]) >= 7 and all(t.adds in (None, "tables") for t in finals)


def test_the_sheet_gives_the_names_it_goes_by() -> None:
    f = served(PRIMERA_A)
    assert f.official == "Categoría Primera A" and "Liga BetPlay" in f.aka and "Primera A" not in f.aka
    assert (f.confederation, f.division, f.reserves, f.organiser) == ("CONMEBOL", 1, "barred", "DIMAYOR")
    same = svc.format_of(PRIMERA_A, 2026, sh.entry_of(PRIMERA_A), CODED[PRIMERA_A], FOLLOWED, shown="categoría primera a")
    assert same is not None and same.official is None and "Categoría Primera A" not in same.aka
    cup = served(COPA)
    assert cup.division is None and cup.reserves is None and "Copa BetPlay" in cup.aka


def test_a_field_nobody_could_confirm_is_not_told() -> None:
    unsure = [e for e in SHEETS if e.unconfirmed]
    assert unsure
    for e in unsure:
        f = served(e.league_id)
        if "legs" in e.unconfirmed:
            assert e.legs is not None and f.legs is None
        if "source" in e.unconfirmed and f.season is None:
            assert f.source is None


def test_every_document_read_is_listed_once() -> None:
    for league, coded in CODED.items():
        f = served(league)
        assert f.source is not None
        urls = [f.source.url, *(d.url for d in f.documents)]
        assert len(urls) == len(set(urls)) == len({s.url for s in coded.rules.sources}), league
        assert all(d.title and d.publisher and d.read_on for d in f.documents)
    assert len(served(102).documents) >= 5 and served(268).documents == []  # the Emperor's Cup; Uruguay has no regulation read


def test_a_round_is_called_as_the_header_of_its_matches_calls_it() -> None:
    """IA-504: a league files its promotion play-off as «Final», and the National League its first round as «Quarter-finals»."""
    names = {league: {r: n and n.es for t in served(league).tournaments for s in t.steps if s.kind == "knockout"
                      for r, n in zip(s.rounds, s.names, strict=True)} for league in (40, 43, UCL, PRIMERA_A)}
    assert names[40]["Promotion Play-offs - Final"] == "Final del playoff de ascenso"
    assert names[43]["Quarter-finals"] == "Ronda previa del playoff de ascenso"
    assert names[UCL]["Knockout Round Play-offs"] == "Playoff de acceso a octavos de final" and names[UCL]["Round of 16"] is None
    assert set(names[PRIMERA_A].values()) == {None}  # its labels say it
    for league in CODED:
        for t in served(league).tournaments:
            for s in t.steps:
                assert len(s.names) == (len(s.rounds) if s.kind == "knockout" else 0), league


@pytest.mark.parametrize(("league", "rounds", "pairing", "home"), [
    (13, "Round of 16", "draw", "higher_seed"),  # Libertadores: a draw of the first against the second of each group, the return at the first's
    (13, "Final", None, "neutral"),
    (PRIMERA_A, "Apertura - Quarter-finals", "draw", "higher_seed"),
    (128, "Apertura - Quarter-finals", "by_rank", None)])  # Argentina: the final has another rule, so the phase says none
def test_who_meets_whom_and_who_is_at_home_reach_the_reader(league: int, rounds: str, pairing: str | None, home: str | None) -> None:
    """UX-406: the codes of IA-528, as the regulation has them."""
    step = next(s for t in served(league).tournaments for s in t.steps if s.kind == "knockout" and rounds in s.rounds)
    assert (step.pairing, step.home) == (pairing, home)


def test_only_a_knock_out_phase_says_who_meets_whom() -> None:
    steps = [s for league in CODED for t in served(league).tournaments for s in t.steps]
    assert not [s for s in steps if s.kind != "knockout" and (s.pairing or s.home)]
    assert sum(s.pairing is not None for s in steps) > 150 and sum(s.home is not None for s in steps) > 150
