"""IA-632: A POSITION TOLD ALONE SAYS WHOSE TABLE IT IS, AND TWO OF THEM ARE ONE SENTENCE.

UX, 28-dic-2026, of the chronicle of a cup match (7084578): «Al-Arabi SC es 11.º en la tabla. Lusail City es 6.º en la tabla.» «no dice
de qué tabla, y lo dice dos veces igual». The table the code reads is always the one of the match's own stage (``story.rank_facts``), so
in a competition filed as a cup it is the tournament's and not the league's: «en la tabla del torneo». Two positions told alone are one
sentence, in a league too. A sentence that tells anything else of the side is the one it was. Pure: no database, no model."""

from __future__ import annotations

from typing import Any

from fbi.api.services import story
from fbi.narrative import job as un

from .test_table_told_ia351 import table
from .test_user_narrative import inp

A, B = "Al-Arabi SC", "Lusail City"


def told(*, cup: bool = False, home: dict[str, Any] | None = None, away: dict[str, Any] | None = None, lang: str = "es") -> list[str]:
    facts = (*(table("home", A, **home) if home is not None else ()), *(table("away", B, **away) if away is not None else ()))
    out = un.table_told(inp(home=A, away=B, facts=tuple(facts), cup=cup))
    assert [s["by"] for s in out[lang]] == [un.BY_CODE] * len(out[lang])
    return [str(s["text"]) for s in out[lang]]


def test_two_positions_alone_are_one_sentence() -> None:
    both: dict[str, Any] = {"home": {"rank": 11}, "away": {"rank": 6}}
    assert told(**both) == [f"En la tabla, {A} es 11.º y {B} es 6.º."]
    assert told(**both, lang="en") == [f"In the table, {A} is 11th and {B} is 6th."]
    out = un.table_told(inp(home=A, away=B, facts=(*table("home", A, rank=11), *table("away", B, rank=6))))
    assert [s["refs"] for s in out["es"]] == [["P:stakes.home.rank", "P:stakes.away.rank"]] == [s["refs"] for s in out["en"]]


def test_in_a_cup_it_is_the_table_of_the_tournament() -> None:
    both: dict[str, Any] = {"home": {"rank": 11}, "away": {"rank": 6}}
    assert told(cup=True, **both) == [f"En la tabla del torneo, {A} es 11.º y {B} es 6.º."]
    assert told(cup=True, **both, lang="en") == [f"In the tournament's table, {A} is 11th and {B} is 6th."]
    # one side alone
    assert told(cup=True, home={"rank": 11}) == [f"{A} es 11.º en la tabla del torneo."]
    assert told(cup=True, home={"rank": 11}, lang="en") == [f"{A} is 11th in the tournament's table."]
    assert told(home={"rank": 11}) == [f"{A} es 11.º en la tabla."], "a league's: as it was"


def test_a_sentence_that_tells_more_is_the_one_it_was() -> None:
    zone: dict[str, Any] = {"z": (17, "relegation")}
    for cup in (False, True):
        # a side with a zone and a side alone: two sentences, the home side's first
        assert told(cup=cup, home=zone, away={"rank": 6}) == [
            f"{A} es 17.º, en zona de descenso.", f"{B} es 6.º en la tabla{' del torneo' if cup else ''}."]
        # a position and a distance: its own words say what table it is
        near = told(cup=cup, home={"rank": 9, "u": (2, "europe")}, away={"rank": 6, "u": (1, "europe")})
        assert len(near) == 2 and all("del torneo" not in s for s in near), near
        assert near[0].startswith(f"{A} es 9.º en la tabla, a 2 puntos de ")
    assert told(home=zone) == [f"{A} es 17.º, en zona de descenso."]
    assert told() == [] and told(cup=True) == []


def test_the_group_of_a_table_predigol_computes() -> None:
    def place(side: str, team: str, rank: int) -> story.Fact:
        return story.Fact(f"P:match_stakes.{side}.place", side, story.RANK_CODE, {"side": side, "team": team, "rank": rank, "group": True})

    for cup in (False, True):
        out = un.table_told(inp(home=A, away=B, facts=(place("home", A, 2), place("away", B, 3)), cup=cup))
        assert [s["text"] for s in out["es"]] == [f"En su grupo, {A} es 2.º y {B} es 3.º."]
        assert [s["text"] for s in out["en"]] == [f"In their group, {A} is 2nd and {B} is 3rd."]
        one = un.table_told(inp(home=A, away=B, facts=(place("home", A, 2),), cup=cup))
        assert [s["text"] for s in one["es"]] == [f"{A} es 2.º en su grupo."] and [s["text"] for s in one["en"]] == [f"{A} is 2nd in its group."]
    # a side of a group and a side of a table are not the same place: two sentences
    mixed = un.table_told(inp(home=A, away=B, facts=(place("home", A, 2), *table("away", B, rank=3))))
    assert [s["text"] for s in mixed["es"]] == [f"{A} es 2.º en su grupo.", f"{B} es 3.º en la tabla."]


def test_only_a_position_alone_is_read_as_one() -> None:
    assert un._bare_place(A, f"{A} es 11.º en la tabla.") == (11, "la tabla")
    assert un._bare_place(A, f"{A} es 2.º en su grupo.") == (2, "su grupo")
    for other in (f"{A} es 17.º, en zona de descenso.", f"{A} es líder de la tabla.", f"{A} es 9.º en la tabla, a 2 puntos de las plazas internacionales.",
                  f"{A} es 7.º en la tabla y pelea por un puesto en la siguiente fase del torneo.", f"{A} ya no se juega nada en la tabla.",
                  f"{B} es 6.º en la tabla.", ""):
        assert un._bare_place(A, other) is None, other
    assert un._bare_place("", " es 3.º en la tabla.") is None


def test_the_kind_of_competition_is_no_part_of_what_the_chronicle_is_written_from() -> None:
    league, cup = inp(), inp(cup=True)
    assert cup.cup and not league.cup
    assert league.hash == cup.hash and league.told == cup.told and league.body() == cup.body()
