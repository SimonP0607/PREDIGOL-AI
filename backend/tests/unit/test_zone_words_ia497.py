"""IA-497: what each place of a league table gives is said by its rulebook where the provider's words do not say it - it writes none, other
places, or the halves of a split. The words are read back by the reading of every table (``fbi.ai.context``), so the page of the
competition, of the team and of the match and the chronicle tell the same zone and the same exact place, in the words they already have.
Pure: the repository's rulebooks and made-up tables; no database, no model."""

from __future__ import annotations

from datetime import date
from typing import Any, get_args

import pytest
import yaml

from fbi.ai import context as ctx
from fbi.ai.reviewed_words import REVIEWED_WORDS
from fbi.api.services import story
from fbi.competitions import card as cd
from fbi.competitions import rules as rl
from fbi.competitions import sheet as sh
from fbi.competitions import standing_order as so
from fbi.competitions import zone_words as zw
from fbi.narrative import job as un

READ_AS: dict[str, tuple[str, str]] = {
    "title": ("title", "title"), "promotion": ("promotion", "promotion"), "promotion_playoff": ("promotion", "playoff"),
    "next_phase": ("playoff", "playoff"), "relegation_playoff": ("relegation", "relegation_playoff"),
    "relegation": ("relegation", "relegation"), "champions_league": ("europe", "ucl"), "europa_league": ("europe", "uel"),
    "conference_league": ("europe", "uecl"), "libertadores": ("europe", "libertadores"), "sudamericana": ("europe", "sudamericana"),
    "concacaf_champions_cup": ("europe", "concacaf_cl"), "afc_champions_league": ("europe", "afc_cl"),
    "caf_champions_league": ("europe", "caf_cl"), "caf_confederation_cup": ("europe", "continental")}
ABROAD = {"libertadores": "CONMEBOL", "sudamericana": "CONMEBOL", "concacaf_champions_cup": "CONCACAF", "afc_champions_league": "AFC",
          "caf_champions_league": "CAF", "caf_confederation_cup": "CAF"}
"""The confederation of a table with that place, when it is not UEFA."""


@pytest.fixture(autouse=True)
def _the_production_rule(monkeypatch: pytest.MonkeyPatch) -> None:
    """These tests read the rules production reads (the tests' conftest reads every made-up league as reviewed)."""
    monkeypatch.setattr(ctx, "zones_reviewed", ctx.zone_review_of)
    monkeypatch.setattr(ctx, "words_reviewed", ctx.words_as_reviewed_of)


def rows(teams: int, words: dict[int, str], *, first: int = 1, step: int = 3) -> list[ctx.TableRow]:
    """A table of ``teams`` sides ranked from ``first``, each ``step`` points behind the one above."""
    return [ctx.TableRow(rank, rank, step * (first + teams - 1 - rank) + 5, 10, words.get(rank)) for rank in range(first, first + teams)]


def declared() -> list[tuple[int, int, rl.ToldTable]]:
    return [(f.rules.league_id, season, t) for f in rl.library().files if f.rules.provider_zones is not None and f.rules.state == "coded"
            for season in f.rules.seasons for t in f.rules.provider_zones.tables]


def label_of(table: rl.ToldTable, i: int = 0) -> str:
    """A name the provider could give that table (``Premiership: Championship Group`` for ``*Championship Group``)."""
    pattern = table.labels[i]
    return pattern.replace("[A-D]", "C").replace("[A-H]", "H").replace("*", "Liga: " if len(pattern) > 1 else "Liga")


def test_every_place_told_has_its_words_and_they_are_read_back_as_that_place() -> None:
    assert set(zw.WORDS) == set(READ_AS) == set(get_args(rl.PlaceTold))
    for told, (zone, place) in READ_AS.items():
        confederation = ABROAD.get(told, "UEFA")
        down = {9: zw.WORDS["relegation_playoff"], 10: zw.WORDS["relegation"]}
        table = rows(10, {2 if zone == "europe" else 9 if told == "relegation_playoff" else 10 if told == "relegation" else 1: zw.WORDS[told], **down})
        at = next(r for r in table if r.description == zw.WORDS[told])
        got = ctx.stakes(table, at.team_id, 8, with_places=True, uefa=confederation == "UEFA", confederation=confederation)
        assert got is not None and got.places is not None and (got.zone, got.places.place) == (zone, place), told
        assert (zone, place) in un.TABLE_ZONES or told == "title", f"{told}: the chronicle has words for it"


@pytest.mark.parametrize(("league", "season", "table"), declared(), ids=lambda x: str(x) if isinstance(x, int) else x.labels[0])
def test_each_table_a_rulebook_says_is_told_place_by_place(league: int, season: int, table: rl.ToldTable) -> None:
    expected = {n: READ_AS[told] for n, told in table.by_place().items()}
    for i in range(len(table.labels)):
        label = label_of(table, i)
        assert zw.told_table(league, season, label, table.teams) == table and zw.told_table(league, season, label, table.teams + 1) is None
        for first in (1, 7):  # the provider ranks the second group of a split league from 1 or from its place in the league
            served = rows(table.teams, zw.words(table, range(first, first + table.teams)), first=first)
            if first == 1 or "Relegation" in label:
                zones = ctx.row_zones(served, league_season=(league, season), group=label, uefa=True, with_places=True)
                assert zones is not None, "its zones are read: nobody has to review the provider's words"
                assert {rank - first + 1: z for rank, z in zones.items()} == expected, (league, label, first)
    assert ctx.zone_review_of((league, season))


def test_the_leagues_of_the_22nd_of_december() -> None:
    by_why: dict[str, set[int]] = {}
    for f in rl.library().files:
        if f.rules.provider_zones is not None:
            by_why.setdefault(f.rules.provider_zones.why, set()).add(f.rules.league_id)
    assert by_why["none"] >= {58, 59, 60, 931, 288, 308, 506, 17, 18, 20}, "tables the provider words in no way"
    assert by_why["halves"] >= {179, 207, 119, 120, 218, 172, 286, 318, 332, 345, 383, 233}, "leagues that split"
    assert by_why["wrong"] >= {271, 106} and by_why["partial"] >= {44, 82, 235}, "and the first divisions whose leader had no words"
    assert not any(k in ctx.WITHHELD_ZONES or k in ctx.ZONE_PLACES for k in {(lg, s) for lg, s, _t in declared()}), "one way or the other"


def test_the_words_of_the_provider_on_a_table_its_rulebook_says_are_never_told() -> None:
    """Hungary's 11th, told «en puestos de descenso directo» until 22-dic-2026: it plays off. With the tables of the regulation switched off
    the rows keep the provider's words, and none of its zones is told rather than a wrong one."""
    provider = dict(REVIEWED_WORDS[(271, 2026)]["NB I"])
    assert provider[11] == provider[12] and "Relegation" in provider[11]
    assert ctx.row_zones(rows(12, provider), league_season=(271, 2026), group="NB I", uefa=True, with_places=True) is None
    table = zw.told_table(271, 2026, "NB I", 12)
    assert table is not None
    told = ctx.row_zones(rows(12, zw.words(table, range(1, 13))), league_season=(271, 2026), group="NB I", uefa=True, with_places=True)
    assert told == {1: ("title", "title"), 2: ("europe", "uecl"), 3: ("europe", "uecl"),  # IA-499
                    11: ("relegation", "relegation_playoff"), 12: ("relegation", "relegation")}


def test_the_first_division_of_a_rulebook_has_a_title_race_and_a_second_division_none() -> None:
    """``top_flight`` asked for a continental place among the words: Scotland's table has none, and Rangers one point behind Celtic read
    as a side with nothing around it."""
    table = zw.told_table(179, 2026, "Premier League", 12)
    assert table is not None
    words = zw.words(table, range(1, 13))
    close = [ctx.TableRow(r, r, 50 - r, 19, words.get(r)) for r in range(1, 13)]
    second = ctx.stakes(close, 2, 14, with_places=True, uefa=True, confederation="UEFA")
    assert second is not None and second.places is not None
    assert second.places.title_race and second.places.pressure == "title" and second.places.leader_gap == 1
    tenth = ctx.stakes(close, 10, 14, with_places=True, uefa=True, confederation="UEFA")
    assert tenth is not None and (tenth.zone, tenth.zone_below, tenth.gap_down, tenth.pressure) == (None, "relegation", 1, "relegation")
    assert tenth.places is not None and tenth.places.place_below == "relegation_playoff" and not tenth.places.title_race
    second_tier = zw.told_table(308, 2026, "Regular Season", 18)
    assert second_tier is not None
    up = zw.words(second_tier, range(1, 19))
    third = ctx.stakes([ctx.TableRow(r, r, 60 - r, 13, up.get(r)) for r in range(1, 19)], 3, 21, with_places=True, confederation="AFC")
    assert third is not None and third.places is not None and not third.places.title_race
    assert (third.zone, third.places.place, third.places.place_above, third.gap_up) == ("promotion", "playoff", "promotion", 1)


def told_of(league: int, label: str, teams: int, rank: int, names: tuple[str, str] = ("Gor Mahia", "Zamalek")) -> str:
    """The sentence the chronicle writes of the side at ``rank`` of a table its rulebook says, a point between each side and the next."""
    table = zw.told_table(league, 2026, label, teams)
    assert table is not None
    words = zw.words(table, range(1, teams + 1))
    served = [ctx.TableRow(r, r, 40 - r, 10, words.get(r)) for r in range(1, teams + 1)]
    st = ctx.stakes(served, rank, 8, with_places=True, uefa=False, confederation="CAF")
    assert st is not None
    content = {"fixture": {"home": {"name": names[0]}, "away": {"name": names[1]}}, "stakes": {"home": st.as_json(), "away": None},
               "standings": {"home": {"rank": rank, "points": 40 - rank, "played": 10, "teams": teams, "group": label, "stage": "x"}}}
    facts: list[Any] = [*story.reading_facts(content), *story.rank_facts(content)]
    said = un.side_table(names[0], [f for f in facts if f.params.get("side") == "home"])
    assert said is not None
    return said[0]


def test_what_a_reader_is_told_of_tables_that_had_no_words(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(ctx.PLACES_SWITCH, "on")
    assert told_of(20, "Group B", 4, 3) == "Gor Mahia es 3.º en la tabla, a 1 punto de la zona de clasificación a la siguiente fase."
    assert told_of(20, "Group B", 4, 2) == "Gor Mahia es 2.º, en zona de clasificación a la siguiente fase."
    assert told_of(288, "Premier Soccer League", 16, 15) == (
        "Gor Mahia es 15.º, en puestos de playoff de permanencia, con 1 punto de margen sobre los puestos de descenso directo.")
    assert told_of(288, "Premier Soccer League", 16, 13) == (
        "Gor Mahia es 13.º en la tabla, con 2 puntos de margen sobre los puestos de playoff de permanencia.")
    assert told_of(58, "Regular Season", 22, 3) == (
        "Gor Mahia es 3.º, en puestos de playoff de ascenso, a 2 puntos de los puestos de ascenso directo.")
    assert told_of(286, "Super Liga", 14, 14) == "Gor Mahia es 14.º, en puestos de descenso directo."


def test_the_places_go_with_the_place_and_not_with_the_club() -> None:
    """Hungary's level clubs go in the order of the MLSZ, and the words of the rulebook go with the places of that order."""
    table = [{"team": 100 + i, "team_id": i, "rank": i, "points": 30 - i, "played": 18, "goals_for": 1, "goals_against": 1, "words": "x"}
             for i in range(1, 13)]
    as_given = so.placed({"NB I": table}, {}, 271, 2026)
    assert as_given[("NB I", 11)] == so.Place(11, "Relegation Play-offs") and as_given[("NB I", 5)] == so.Place(5, None)
    order = {"NB I": {100 + i: i for i in range(1, 11)} | {111: 12, 112: 11}}
    moved = so.placed({"NB I": table}, order, 271, 2026)
    assert moved[("NB I", 11)] == so.Place(12, "Relegation") and moved[("NB I", 12)] == so.Place(11, "Relegation Play-offs")
    assert so.placed({"NB I": table[:11]}, {}, 271, 2026) == {}, "another number of rows is another table"
    assert so.placed({"NB I": table}, {}, 39, 2026) == {}, "a league whose words are the regulation's is not touched"
    served = [{"group_key": "NB I", "team_id": i, "rank": i, "description": "Relegation - NB II"} for i in (11, 4)]
    out = so.apply(served, as_given)
    assert [(r["team_id"], r["rank"], r["description"]) for r in out] == [(11, 11, "Relegation Play-offs"), (4, 4, None)]
    assert served[0]["description"] == "Relegation - NB II", "the rows given are not touched"


RULEBOOK = """
schema: competition-rules/1
league_id: 9999
competition: Liga
country: Nowhere
version: 1
seasons: [2026]
provider_zones:
  checked_at: 2026-12-22
  why: none
  note: "The provider writes no zone in this table (made up for a test)."
  tables:
    - {labels: ["*"], teams: 10, places: %s}
sources:
  - {publisher: Liga, title: Reglamento, url: "https://example.org/r.pdf", checked_at: 2026-12-22, applies_to: season 2026/27, articles: "1"}
tournaments:
  - key: season
    name: Liga
    phases:
      - key: league
        name: Liga
        format: league
        rounds: ["Regular Season - *"]
        teams: 10
        schedule: double_round_robin
        ranking: {tiebreakers: [goal_difference]}
        zones:
          - {kind: champion, from: 1, to: 1}
          - {kind: continental, from: 2, to: 3, target: UEFA Conference League}
          - {kind: relegation, last: 2}
"""


@pytest.mark.parametrize(("places", "problem"), [
    ('{"1": title, "2-3": conference_league, "9-10": relegation}', None),
    ('{1: title, 10: relegation}', None),
    ('{"8": relegation}', "no zone of this file makes the place 8"),
    ('{"9": relegation_playoff}', "no zone of this file makes the place 9"),
    ('{"4": europa_league}', "no zone of this file makes the place 4"),
    ('{"9-11": relegation}', "are not places of a table of 10"),
    ('{"9-10": relegation, "10": relegation}', "are given twice"),
    ('{"a": relegation}', "places are"),
    ('{"1": campeon}', "Input should be"),
])
def test_a_rulebook_tells_only_places_it_has(places: str, problem: str | None) -> None:
    data = yaml.safe_load(RULEBOOK % places)
    if problem is None:
        rules = rl.CompetitionRules.model_validate(data)
        assert rules.provider_zones is not None and rules.provider_zones.tables[0].by_place()[1] == "title"
        return
    with pytest.raises(ValueError, match=problem):
        rl.CompetitionRules.model_validate(data)


def test_what_is_told_is_compared_with_the_regulation() -> None:
    def rules(league: int) -> rl.CompetitionRules:
        answer = rl.rules_for(league, 2026)
        assert isinstance(answer, rl.Coded)
        return answer.rules

    down, up = ("relegation", "relegation"), ("promotion", "promotion")
    assert zw.compared({1: ("title", "title"), 11: down, 12: down}, rules(271), 12) == [
        "11.º (abajo): descenso directo en lo que se cuenta, promoción por la permanencia en el reglamento"]
    assert zw.compared({18: down, 19: down, 20: down, 2: ("europe", "ucl")}, rules(39), 20) == [], "the places abroad are not compared"
    play_off = dict.fromkeys(range(3, 9), ("promotion", "playoff"))
    assert zw.compared({1: up, 2: up, **play_off, 22: down, 23: down, 24: down}, rules(40), 24) == []
    assert zw.compared({1: up, **play_off, 22: down, 23: down, 24: down}, rules(40), 24) == [
        "2.º (arriba): nada en lo que se cuenta, ascenso directo en el reglamento"]
    assert zw.compared({12: down}, rules(179), 12) == [], "a league that splits is not one table"
    j3 = {1: up, 2: up, **dict.fromkeys(range(3, 7), ("promotion", "playoff"))}
    assert zw.compared(j3 | {20: down}, rules(100), 20) == [], "the J3's last places depend on the JFL: nothing is compared at that end"
    assert zw.compared({1: up}, rules(40), 22) == [], "a table of another size"


def test_the_card_says_who_tells_the_zones() -> None:
    row = {"provider_league_id": 271, "name": "NB I", "country": "Hungary", "competition_type": sh.LEAGUE, "season": 2026, "teams": 12}
    text = cd.card_of(row, today=date(2026, 12, 22), zones_reviewed=ctx.zone_review_of).text()
    assert "Zonas de la tabla: las dice su reglamento, el proveedor escribe otras" in text
    text = cd.card_of(row | {"provider_league_id": 39, "name": "Premier League", "country": "England"}, today=date(2026, 12, 22),
                      zones_reviewed=ctx.zone_review_of).text()
    assert "Zonas de la tabla: revisadas" in text
