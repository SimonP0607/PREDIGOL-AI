"""IA-519: TWO SIDES THAT SHARE A LINE OF THEIR TABLE WITHOUT BEING ON EITHER SIDE OF IT, WRITTEN BY THE CODE. IA-484 told the two sides a
line separates; this tells the rest of what the owner's second axis calls «rival directo» (``story._direct_rivals``): two sides in two
kinds of place of one zone (``places``), two sides in one zone (``zone``) and two sides outside every zone and a win at most from the
same line (``direct``: the only one with a name, «rivales directos», and so the only one with a table of ten matches and a line not
yet decided). Pure: no database, no model."""

from __future__ import annotations

from typing import Any

import pytest
from pydantic import ValidationError

from fbi.ai import context as ctx
from fbi.ai import match_stakes
from fbi.api.services import story
from fbi.api.services.round_names import NO_NAME, round_name
from fbi.competitions import round_words as rw
from fbi.narrative import job as un

from .test_table_moves_ia354 import AWAY, HOME, SECOND, TOP, content, league
from .test_user_narrative import BY_MODEL, inp

#         1   2   3   4   5   6   7   8   9  10
LOW = [30, 28, 27, 20, 19, 18, 13, 12, 11, 5]
"""TOP: the 9th and the 10th go down. The 7th and the 8th are two points and one point above the 9th."""
HIGH = [30, 28, 27, 26, 24, 23, 17, 12, 11, 5]
"""SECOND: the 1st and the 2nd go up, the 3rd and the 4th play off. The 5th and the 6th are two and three points behind the 4th."""


def fact(c: dict[str, Any]) -> dict[str, Any] | None:
    facts = story.rival_facts(c)
    assert len(facts) <= 1 and all(f.code == story.RIVALS_CODE and f.section == f.params["side"] for f in facts)
    assert all(f.ref == f"P:standings.{f.params['side']}.points" for f in facts)
    return dict(facts[0].params) if facts else None


def told(c: dict[str, Any], lang: str = "es", **changes: Any) -> str | None:
    out = un.rivals_told(inp(home=HOME, away=AWAY, facts=tuple(story.rival_facts(c)), **changes))
    if out is None:
        return None
    assert out["es"]["by"] == out["en"]["by"] == un.BY_CODE and out["es"]["refs"] == out["en"]["refs"]
    return str(out[lang]["text"])


def with_side(c: dict[str, Any], block: str, side: str, **changes: Any) -> dict[str, Any]:
    return {**c, block: {**c[block], side: {**c[block][side], **changes}}}


# ── direct rivals: both outside every zone, a win at most from the same line ─────────────────────────────────────────────────────────

def test_two_sides_just_above_the_relegation_zone_are_direct_rivals_to_stay_up() -> None:
    c = content(league(LOW, TOP), 7, 8)
    assert fact(c) == {"side": "home", "team": HOME, "rival": AWAY, "gap": 1, "zone": "relegation", "kind": "direct", "where": "below"}
    assert told(c) == f"{HOME} y {AWAY} son rivales directos por la permanencia: los separa 1 punto."
    assert told(c, "en") == f"{HOME} and {AWAY} are direct rivals to avoid relegation: 1 point separates them."
    swapped = content(league(LOW, TOP), 8, 7)  # the side ahead is named first, whichever plays at home
    assert fact(swapped) == {"side": "away", "team": AWAY, "rival": HOME, "gap": 1, "zone": "relegation", "kind": "direct",
                             "where": "below"}
    assert told(swapped) == f"{AWAY} y {HOME} son rivales directos por la permanencia: los separa 1 punto."


def test_two_sides_just_below_a_zone_are_direct_rivals_for_it() -> None:
    c = content(league(HIGH, SECOND), 6, 5)
    assert fact(c) == {"side": "away", "team": AWAY, "rival": HOME, "gap": 1, "zone": "promotion", "kind": "direct", "where": "above"}
    assert told(c) == f"{AWAY} y {HOME} son rivales directos por el ascenso: los separa 1 punto."
    assert told(c, "en") == f"{AWAY} and {HOME} are direct rivals for promotion: 1 point separates them."
    #                        1   2   3   4   5   6 ...
    abroad = league([30, 28, 27, 25, 23, 18, 17, 12, 11, 5], TOP)  # three places abroad: the 4th is two points behind, the 5th four
    assert fact(content(abroad, 4, 5)) is None, "the 5th is more than a win from the line"
    near = league([30, 28, 27, 25, 24, 18, 17, 12, 11, 5], TOP)
    assert told(content(near, 4, 5)) == f"{HOME} y {AWAY} son rivales directos por las plazas internacionales: los separa 1 punto."
    assert told(content(near, 4, 5), "en") == f"{HOME} and {AWAY} are direct rivals for the international places: 1 point separates them."


def test_level_on_points_and_more_than_one_point() -> None:
    level = league([30, 28, 27, 20, 19, 18, 12, 12, 11, 5], TOP)
    assert told(content(level, 8, 7)) == f"{AWAY} y {HOME} son rivales directos por la permanencia: están igualados a puntos."
    assert told(content(level, 8, 7), "en") == f"{AWAY} and {HOME} are direct rivals to avoid relegation: they are level on points."
    two = league([30, 28, 27, 20, 19, 18, 14, 12, 11, 5], TOP)
    assert told(content(two, 7, 8)) == f"{HOME} y {AWAY} son rivales directos por la permanencia: los separan 2 puntos."
    assert told(content(two, 7, 8), "en") == f"{HOME} and {AWAY} are direct rivals to avoid relegation: 2 points separate them."


def test_the_next_phase_has_its_words_and_a_name_that_begins_with_i_takes_e() -> None:
    words = {1: "Play Offs: Quarter-finals", 2: "Play Offs: Quarter-finals", 3: "Play Offs: Quarter-finals", 4: "Play Offs: Quarter-finals"}
    c = content(league([30, 28, 27, 26, 24, 23, 17, 12, 11, 5], words), 5, 6)
    assert fact(c) == {"side": "home", "team": HOME, "rival": AWAY, "gap": 1, "zone": "playoff", "kind": "direct", "where": "above"}
    assert told(c) == f"{HOME} y {AWAY} son rivales directos por la clasificación a la siguiente fase: los separa 1 punto."
    assert told(c, "en") == f"{HOME} and {AWAY} are direct rivals for a place in the next phase: 1 point separates them."
    out = un.rivals_told(inp(home="Getafe", away="Ittihad", facts=tuple(story.rival_facts(content(league(LOW, TOP), 7, 8)))))
    assert out is not None and out["es"]["text"] == "Getafe e Ittihad son rivales directos por la permanencia: los separa 1 punto."


def test_the_nearer_line_is_the_one_told_and_none_when_both_are_as_near() -> None:
    #                                   1   2   3   4   5   6   7   8   9  10
    both = league([30, 28, 20, 19, 17, 16, 15, 14, 14, 5], SECOND)  # the 5th and the 6th: 2 and 3 from the 4th, 3 and 2 above the 9th
    c = content(both, 5, 6)
    assert c["stakes"]["home"]["gap_up"] == 2 and c["stakes"]["home"]["gap_down"] == 3
    assert c["stakes"]["away"]["gap_up"] == 3 and c["stakes"]["away"]["gap_down"] == 2
    assert fact(c) is None, "as near to one line as to the other: nothing is said"
    nearer = league([30, 28, 20, 19, 18, 17, 15, 14, 14, 5], SECOND)  # 1 and 2 from the 4th, 4 and 3 above the 9th
    assert fact(content(nearer, 5, 6)) == {"side": "home", "team": HOME, "rival": AWAY, "gap": 1, "zone": "promotion", "kind": "direct",
                                           "where": "above"}
    tight = league([30, 28, 20, 19, 18, 17, 17, 16, 15, 5], SECOND)  # the 7th and the 8th: 2 and 3 from the 4th, 2 and 1 above the 9th
    assert fact(content(tight, 7, 8)) == {"side": "home", "team": HOME, "rival": AWAY, "gap": 1, "zone": "relegation", "kind": "direct",
                                          "where": "below"}


def test_direct_rivals_need_a_table_of_ten_matches_and_a_line_still_open() -> None:
    assert story.RIVAL_MIN_PLAYED == 10
    early = content(league(LOW, TOP, played=9), 7, 8)
    assert fact(early) is None, "nine matches played: the table says little"
    one_short = with_side(content(league(LOW, TOP), 7, 8), "standings", "away", played=9)
    assert fact(one_short) is None, "both sides, not one"
    c = content(league(LOW, TOP), 7, 8)
    assert fact(with_side(c, "stakes", "home", settled=True)) is None, "the table can give the side nothing more"
    # the scenarios engine has proved the side safe: no objective of that zone is open for it
    safe = {"aims": [{"kind": "relegation", "sense": "evitar", "within": 8, "now": "conseguido"}], "zones": ["relegation"]}
    open_ = {"aims": [{"kind": "relegation", "sense": "evitar", "within": 8, "now": "abierto"}], "zones": ["relegation"]}
    assert [k for k, _ in match_stakes.worded(safe)] == ["relegation"]
    assert fact({**c, "match_stakes": {"home": safe, "away": open_}}) is None
    assert fact({**c, "match_stakes": {"home": open_, "away": open_}}) is not None
    other = {"aims": [{"kind": "champion", "sense": match_stakes.FAVOURABLE, "within": 1, "now": "descartado"}], "zones": ["champion"]}
    assert fact({**c, "match_stakes": {"home": other, "away": open_}}) is not None, "what is decided is another line"


# ── the table as it stands: both in one zone ─────────────────────────────────────────────────────────────

def test_two_sides_in_one_zone_are_told_the_zone_and_the_points_between_them() -> None:
    down = league([30, 28, 27, 20, 19, 18, 17, 12, 7, 5], TOP)
    c = content(down, 9, 10)
    assert fact(c) == {"side": "home", "team": HOME, "rival": AWAY, "gap": 2, "zone": "relegation", "kind": "zone"}
    assert told(c) == "Los dos equipos están en zona de descenso: los separan 2 puntos."
    assert told(c, "en") == "Both sides are in the relegation zone: 2 points separate them."
    abroad = content(league(LOW, TOP), 3, 2)
    assert fact(abroad) == {"side": "away", "team": AWAY, "rival": HOME, "gap": 1, "zone": "europe", "kind": "zone"}
    assert told(abroad) == "Los dos equipos están en plazas internacionales: los separa 1 punto."
    assert told(abroad, "en") == "Both sides are in the international places: 1 point separates them."
    level = league([30, 28, 27, 20, 19, 18, 17, 12, 5, 5], TOP)
    assert told(content(level, 10, 9)) == "Los dos equipos están en zona de descenso: están igualados a puntos."
    assert told(content(level, 10, 9), "en") == "Both sides are in the relegation zone: they are level on points."
    # the table as it stands needs no table of ten matches, as IA-484's sentence
    assert fact(content(league([30, 28, 27, 20, 19, 18, 17, 12, 7, 5], TOP, played=3), 9, 10)) is not None


def test_two_kinds_of_place_of_one_zone_are_told_one_against_the_other() -> None:
    up = content(league(HIGH, SECOND), 2, 3, places=True)  # the 2nd goes up, the 3rd plays off: one point between them
    assert fact(up) == {"side": "home", "team": HOME, "rival": AWAY, "gap": 1, "zone": "promotion", "kind": "places",
                        "place": "promotion", "rival_place": "playoff"}
    assert told(up) == f"{HOME}, en puestos de ascenso directo, tiene 1 punto más que {AWAY}, que está en puestos de playoff de ascenso."
    assert told(up, "en") == (f"{HOME}, in the automatic promotion places, have 1 point more than {AWAY}, who are in the promotion "
                              "play-off places.")
    same = content(league(HIGH, SECOND), 3, 4, places=True)  # both play off
    assert fact(same) == {"side": "home", "team": HOME, "rival": AWAY, "gap": 1, "zone": "promotion", "kind": "zone"}
    assert told(same) == "Los dos equipos están en zona de ascenso: los separa 1 punto."
    without = content(league(HIGH, SECOND), 2, 3)  # stakes-v5: no exact place, the zone alone
    assert fact(without) == {"side": "home", "team": HOME, "rival": AWAY, "gap": 1, "zone": "promotion", "kind": "zone"}
    #                                 1   2   3   4   5   6   7   8   9  10
    down = content(league([30, 28, 27, 26, 24, 23, 17, 12, 8, 8], SECOND), 10, 9, places=True)  # the 9th plays off to stay up
    assert fact(down) == {"side": "away", "team": AWAY, "rival": HOME, "gap": 0, "zone": "relegation", "kind": "places",
                          "place": "relegation_playoff", "rival_place": "relegation"}
    assert told(down) == (f"{AWAY} y {HOME} están igualados a puntos: {AWAY} está en puestos de playoff de permanencia y {HOME}, en "
                          "puestos de descenso directo.")
    assert told(down, "en") == (f"{AWAY} and {HOME} are level on points: {AWAY} are in the relegation play-off places and {HOME} are in "
                                "the automatic relegation places.")


# ── what is not told ─────────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize(("table", "words", "home", "away", "why"), [
    (LOW, TOP, 1, 2, "the leader and the second: the table's own sentence tells the lead"),
    (LOW, TOP, 4, 5, "neither near a line: 7 points above the relegation zone, 7 behind the places abroad"),
    (LOW, TOP, 6, 7, "more than a win apart (18 against 13)"),
    (LOW, TOP, 3, 9, "two different zones"),
    ([30, 28, 27, 20, 19, 18, 15, 12, 11, 5], TOP, 7, 8, "the 7th is four points above the zone: only one of the two is near the line"),
])
def test_what_is_not_a_fact(table: list[int], words: dict[int, str], home: int, away: int, why: str) -> None:
    assert fact(content(league(table, words), home, away)) is None, why


def test_nothing_without_the_arithmetic_of_the_match_out_of_one_table_or_against_the_ranks() -> None:
    c = content(league(LOW, TOP), 7, 8)
    assert fact({k: v for k, v in c.items() if k != "table_moves"}) is None
    assert fact(with_side(c, "standings", "away", group="Otro grupo")) is None
    assert fact(with_side(c, "standings", "away", played=0, points=0)) is None
    # a side with more points and a worse rank: the table is not sorted by its points (a sanction, another criterion)
    assert fact(with_side(with_side(c, "standings", "home", points=11), "standings", "away", points=13)) is None
    assert fact(with_side(c, "stakes", "away", rank=7)) is None, "the two sides cannot share a rank"


def test_what_ia484_told_is_told_as_it_was() -> None:
    line = [30, 28, 27, 20, 19, 18, 17, 12, 11, 5]
    c = content(league(line, TOP), 8, 9)
    assert fact(c) == {"side": "away", "team": AWAY, "rival": HOME, "zone": "relegation", "gap": 1}, "no kind: the fact it was"
    assert told(c) == f"{HOME} tiene 1 punto más que {AWAY}, que está en zona de descenso."


# ── the story and the lead ────────────────────────────────────────────────────────────────────────

def test_it_is_a_fact_only_the_code_tells_and_the_lead_carries_it_after_each_sides_place() -> None:
    c = content(league(LOW, TOP), 7, 8)
    whole = story.story_facts(c, [], [])
    assert [f.code for f in whole.facts].count(story.RIVALS_CODE) == 1
    early = story.story_facts(content(league(LOW, TOP, played=9), 7, 8), [], [])
    assert whole.unranked == early.unranked, "the story a model is sent is the same with the fact and without it"
    lines = [x["text"] for x in un.code_told(inp(home=HOME, away=AWAY, facts=whole.facts))["es"]]
    assert lines == [f"{HOME} es 7.º en la tabla, con 2 puntos de margen sobre la zona de descenso.",
                     f"{AWAY} es 8.º en la tabla, con 1 punto de margen sobre la zona de descenso.",
                     f"{HOME} y {AWAY} son rivales directos por la permanencia: los separa 1 punto."]
    assert told(c, version=BY_MODEL) is None, "a version whose model tells the table writes nothing"


def test_after_it_only_the_matches_of_two_sides_that_have_not_played_the_same() -> None:
    rows = league(LOW, TOP)
    rows[7] = ctx.TableRow(8, 8, 12, 8, rows[7].description)  # the 8th has played two matches fewer - and so fewer than ten
    c = content(rows, 7, 8)
    assert fact(c) is None
    rows = league(LOW, TOP, played=13)
    rows[7] = ctx.TableRow(8, 8, 12, 11, rows[7].description)
    c = content(rows, 7, 8)
    lines = [x["text"] for x in un.code_told(inp(home=HOME, away=AWAY, facts=story.story_facts(c, [], []).facts))["es"]]
    assert lines[-2:] == [f"{HOME} y {AWAY} son rivales directos por la permanencia: los separa 1 punto.",
                          f"{AWAY} ha jugado 2 partidos menos que {HOME}."]


def test_every_sentence_is_free_of_the_words_no_chronicle_may_say_and_has_a_zone_with_words() -> None:
    assert set(un.RIVAL_GOALS) == story.RIVAL_ZONES and all((z, None) in un.TABLE_ZONES for z in story.RIVAL_ZONES)
    assert story.RIVAL_PLACES <= story.RIVAL_ZONES
    for zone in story.RIVAL_ZONES:
        for gap in range(story.RIVAL_GAP + 1):
            for kind in ("direct", "zone"):
                f = story.Fact("P:standings.home.points", "home", story.RIVALS_CODE,
                               {"side": "home", "team": HOME, "rival": AWAY, "gap": gap, "zone": zone, "kind": kind})
                out = un.rivals_told(inp(home=HOME, away=AWAY, facts=(f,)))
                assert out is not None, (zone, gap, kind)
                for lang in ("es", "en"):
                    assert un.FORBIDDEN[lang].search(un.fold(out[lang]["text"])) is None, out[lang]["text"]
    # a kind, a zone or a place with no words here writes nothing
    for params in ({"zone": "title", "kind": "direct"}, {"zone": "relegation", "kind": "another"}, {"zone": "title", "kind": "zone"},
                   {"zone": "promotion", "kind": "places", "place": "promotion", "rival_place": "promotion"},
                   {"zone": "promotion", "kind": "places", "place": "promotion", "rival_place": "ucl"},
                   {"zone": "relegation", "kind": "direct", "gap": 4}):
        f = story.Fact("P:standings.home.points", "home", story.RIVALS_CODE, {"side": "home", "team": HOME, "rival": AWAY, "gap": 1,
                                                                             **params})
        assert un.rivals_told(inp(home=HOME, away=AWAY, facts=(f,))) is None, params


# ── IA-519, for UX: what a tie is for, as a code ──────────────────────────────────────────────────────────────

def test_every_tie_that_says_what_it_decides_says_it_as_a_code_too() -> None:
    """UX asked (22-dic-2026) for what a tie decides as a code it can word and paint: ``round_name.decides``. The words file gives it
    beside every ``decides_es``, and to the finals for a title and the third-place matches that have no words of what they decide."""
    file = rw.words_file()
    seen: set[str] = set()
    for competition, c in file.competitions.items():
        for key in c.rounds:
            w = file.words(competition, key)
            assert w.decides_es is None or w.decides is not None, (competition, key)
            if w.decides is not None:
                seen.add(w.decides)
            if key.endswith("third_place"):
                assert w.decides == "position", (competition, key)
            if w.decides == "title":
                assert w.title and w.last, (competition, key, "only the tie that gives the title")
    assert seen == {"title", "promotion", "stay_up", "place", "position", "advance"}
    assert all(w.decides == "promotion" for k, w in file.ties.items() if k.startswith("promotion_"))
    assert file.ties["playout"].decides == "stay_up" and file.ties["europe_final"].decides == "place"
    assert all(p.words().decides == "title" for p in file.finals.values())
    with pytest.raises(ValidationError):
        rw.Words(es="la final del playoff", en="the play-off final", decides_es="una plaza", decides_en="a place")  # no code
    with pytest.raises(ValidationError):
        rw.Words.model_validate({"es": "la final del playoff", "en": "the play-off final", "decides": "glory"})
    # … and the API's round name carries it
    promo = round_name(40, 2026, "Final")  # the Championship's play-off final
    assert promo is not None and promo.decides == "promotion" and promo.decides_es == "una plaza en la Premier League la próxima temporada"
    assert (round_name(136, 2026, "Relegation Round") or NO_NAME).decides == "stay_up"
    assert (round_name(88, 2026, "Semi-finals") or NO_NAME).decides == "place"
    assert (round_name(240, 2026, "Final") or NO_NAME).decides == "title", "a final for a title with no words of what it decides"
    assert (round_name(824, 2027, "Round of 32") or NO_NAME).decides == "advance"
    assert (round_name(253, 2026, "Semi-finals") or NO_NAME).decides is None, "a round on the way: nothing its rules name"
    assert NO_NAME.decides is None and round_name(39, 2026, "Regular Season - 3") is None
