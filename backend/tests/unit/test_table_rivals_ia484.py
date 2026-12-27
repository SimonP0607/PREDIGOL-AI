"""IA-484: THE TWO SIDES OF A MATCH ON EITHER SIDE OF A LINE OF THEIR TABLE, WRITTEN BY THE CODE. The story keeps it as a fact when one
side is in a zone, the other in none and a win at most separates them (``story.rival_facts``); the code writes the table as it stands
(``job.rivals_told``) - who is inside, who is outside, by how many points. Pure: no database, no model."""

from __future__ import annotations

from typing import Any

import pytest

from fbi.api.services import story
from fbi.narrative import job as un

from .test_table_moves_ia354 import AWAY, HOME, SECOND, TOP, content, league
from .test_user_narrative import BY_MODEL, inp


def told(c: dict[str, Any], lang: str = "es", **changes: Any) -> str | None:
    out = un.rivals_told(inp(home=HOME, away=AWAY, facts=tuple(story.rival_facts(c)), **changes))
    if out is None:
        return None
    assert out["es"]["by"] == out["en"]["by"] == un.BY_CODE and out["es"]["refs"] == out["en"]["refs"]
    return str(out[lang]["text"])


def fact(c: dict[str, Any]) -> dict[str, Any] | None:
    facts = story.rival_facts(c)
    assert len(facts) <= 1 and all(f.code == story.RIVALS_CODE and f.section == f.params["side"] for f in facts)
    assert all(f.ref == f"P:standings.{f.params['side']}.points" for f in facts)
    return dict(facts[0].params) if facts else None


#        1   2   3   4   5   6   7   8   9  10
LINE = [30, 28, 27, 20, 19, 18, 17, 12, 11, 5]
"""TOP: the 9th and the 10th go down. The 8th has 12 points and the 9th 11."""


def test_the_relegation_line_between_the_two_sides() -> None:
    c = content(league(LINE, TOP), 8, 9)  # the 8th at home against the 9th, one point behind and in the relegation zone
    assert fact(c) == {"side": "away", "team": AWAY, "rival": HOME, "zone": "relegation", "gap": 1}
    assert told(c) == f"{HOME} tiene 1 punto más que {AWAY}, que está en zona de descenso."
    assert told(c, "en") == f"{HOME} have 1 point more than {AWAY}, who are in the relegation zone."
    swapped = content(league(LINE, TOP), 9, 8)
    assert fact(swapped) == {"side": "home", "team": HOME, "rival": AWAY, "zone": "relegation", "gap": 1}
    assert told(swapped) == f"{AWAY} tiene 1 punto más que {HOME}, que está en zona de descenso."


def test_a_zone_that_leads_up_or_abroad() -> None:
    #                  1   2   3   4   5 ...
    table = league([30, 28, 27, 25, 19, 18, 17, 12, 11, 5], TOP)  # the 3rd is the last place abroad; the 4th is two points behind
    c = content(table, 3, 4)
    assert fact(c) == {"side": "home", "team": HOME, "rival": AWAY, "zone": "europe", "gap": 2}
    assert told(c) == f"{HOME}, en plazas internacionales, tiene 2 puntos más que {AWAY}, que está fuera de ellas."
    assert told(c, "en") == f"{HOME}, in the international places, have 2 points more than {AWAY}, who are outside them."
    second = league([30, 28, 27, 26, 24, 18, 17, 12, 11, 5], SECOND)  # the 4th is the last promotion place; the 5th is two behind
    assert told(content(second, 5, 4)) == f"{AWAY}, en zona de ascenso, tiene 2 puntos más que {HOME}, que está fuera de ella."


def test_level_on_points_names_the_side_ahead_first() -> None:
    table = league([30, 28, 27, 20, 19, 18, 17, 11, 11, 5], TOP)  # the 8th and the 9th on 11: only the 9th is in the zone
    c = content(table, 9, 8)
    assert fact(c) == {"side": "home", "team": HOME, "rival": AWAY, "zone": "relegation", "gap": 0}
    assert told(c) == f"{AWAY} y {HOME} están igualados a puntos: {HOME} está en zona de descenso y {AWAY}, fuera de ella."
    assert told(c, "en") == f"{AWAY} and {HOME} are level on points: {HOME} are in the relegation zone and {AWAY} are outside it."
    up = league([30, 28, 27, 27, 19, 18, 17, 12, 11, 5], TOP)
    assert told(content(up, 3, 4)) == f"{HOME} y {AWAY} están igualados a puntos: {HOME} está en plazas internacionales y {AWAY}, fuera de ellas."


@pytest.mark.parametrize(("home", "away", "why"), [
    (7, 9, "more than a win apart (17 against 11)"),
    (9, 10, "both in the relegation zone, more than a win apart (11 against 5)"),
    (1, 2, "the leader and the second: the table's own sentence tells the lead"),
    (5, 6, "neither in a zone, nor a win at most from one"),
    (3, 9, "two different zones"),
])
def test_what_is_not_a_fact(home: int, away: int, why: str) -> None:
    assert fact(content(league(LINE, TOP), home, away)) is None, why


def test_two_sides_in_one_zone_are_another_kind_of_fact_since_ia519() -> None:
    """IA-519 tells what this left untold - two sides that share a line - as facts with a ``kind`` and their own sentence
    (``tests/unit/test_direct_rivals_ia519.py``). The fact of two sides on either side of a line has none: it is what it was."""
    down = league([30, 28, 27, 20, 19, 18, 17, 12, 7, 5], TOP)
    assert (fact(content(down, 9, 10)) or {}).get("kind") == "zone", "both in the relegation zone, two points apart"
    assert (fact(content(league(LINE, TOP), 2, 3)) or {}).get("kind") == "zone", "both abroad"
    assert "kind" not in (fact(content(league(LINE, TOP), 8, 9)) or {"kind": 1})


def test_nothing_without_the_arithmetic_of_the_match_or_out_of_one_table() -> None:
    c = content(league(LINE, TOP), 8, 9)
    assert fact({k: v for k, v in c.items() if k != "table_moves"}) is None
    other = {**c, "standings": {**c["standings"], "away": {**c["standings"]["away"], "group": "Otro grupo"}}}
    assert fact(other) is None
    unstarted = {**c, "standings": {**c["standings"], "away": {**c["standings"]["away"], "played": 0, "points": 0}}}
    assert fact(unstarted) is None
    no_points = {**c, "standings": {**c["standings"], "home": {k: v for k, v in c["standings"]["home"].items() if k != "points"}}}
    assert fact(no_points) is None


def test_it_is_a_fact_only_the_code_tells_and_it_is_part_of_the_story() -> None:
    c = content(league(LINE, TOP), 8, 9)
    assert story.RIVALS_CODE in story.CODE_ONLY and story.RIVALS_CODE in un.NOT_SENT and story.RIVALS_CODE in un.TABLE_CODES
    whole = story.story_facts(c, [], [])
    assert [f.code for f in whole.facts].count(story.RIVALS_CODE) == 1
    assert whole.hash != story.story_facts({k: v for k, v in c.items() if k != "table_moves"}, [], []).hash
    lines = [x["text"] for x in un.code_told(inp(home=HOME, away=AWAY, facts=whole.facts))["es"]]
    # IA-589 (UX): the table's own sentences have said it - where each one is and the point between them - and it is not said again
    assert lines[:2] == [f"{HOME} es 8.º en la tabla, con 1 punto de margen sobre la zona de descenso.", f"{AWAY} es 9.º, en zona de descenso."]
    assert not any("más que" in x or "los separa" in x for x in lines)


def test_a_version_whose_model_tells_the_table_writes_nothing() -> None:
    c = content(league(LINE, TOP), 8, 9)
    assert told(c, version=BY_MODEL) is None
