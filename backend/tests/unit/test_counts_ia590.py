"""IA-590 (the owner's review of 26-dic-2026): the corners, the cards, the shots and the first half in the chronicle - what each side's last matches say of
them against the line of their competition, what the matches that came like that went on to be, and what PrediGol expects. Pure: no database, no model."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest
from scripts import count_patterns as script

from fbi.ai import count_form as cf
from fbi.ai import views
from fbi.api.services import count_outlook, count_patterns, story
from fbi.api.services import reading as reading_service
from fbi.narrative import counts as words
from fbi.narrative import job as un

from .test_markets_to_watch_ia535 import dossier
from .test_outlook_ia546 import seen
from .test_user_narrative import inp

HOME, AWAY = "Club Brugge", "Charleroi"
ON = date(2026, 12, 28)


# ── the packet's block ──────────────────────────────────────────────────────────────────────────────────────────────

def test_the_line_of_a_competition_is_the_one_its_matches_fall_on_either_side_of() -> None:
    assert cf.central([8, 9, 10, 11] * 20) == (9.5, 80, 40)
    assert cf.central([3] * 30 + [4] * 40 + [5] * 30) == (3.5, 100, 70), "70 over 3.5 and 30 over 4.5 are as even: the lower"
    assert cf.central([0] * 30 + [1] * 34 + [2] * 36) == (1.5, 100, 36), "a goal at most before half-time in 64 of a hundred"
    assert cf.central([9] * 49) is None and cf.central([]) is None, "a cup's first rounds are no competition's habit"


def test_a_sides_last_ten_with_the_count_and_whether_any_was_left_out() -> None:
    assert cf.side([10, 9, 12] * 4, 9.5) == {"n": 10, "over": 7, "total": 103, "last": True}
    assert cf.side([10, None, *[9] * 12], 9.5) == {"n": 10, "over": 1, "total": 91, "last": False}, "the newest ten that have it"
    assert cf.side([None, None], 9.5) == {"n": 0, "over": 0, "total": 0, "last": False} and cf.side([], 9.5)["n"] == 0


def count(line: float, usual: int, home: int, away: int, *, totals: tuple[int, int] = (112, 108), n: int = 10, last: bool = True) -> dict[str, Any]:
    return {"line": line, "league": {"n": 200, "over": 2 * usual}, "home": {"n": n, "over": home, "total": totals[0], "last": last},
            "away": {"n": 10, "over": away, "total": totals[1], "last": True}}


@pytest.mark.parametrize(("usual", "home", "away", "way", "why"), [
    (51, 8, 7, ("many", 19), "the nearer of the two is nineteen of a hundred from what is usual"),
    (51, 7, 6, None, "six of ten is no end"),
    (51, 2, 3, ("few", 21), "both at the low end"),
    (51, 9, 2, None, "each points its own way"),
    (56, 7, 9, None, "seven of ten where 56 of a hundred go over is about what anybody has"),
    (36, 3, 3, None, "and three of ten where 36 do"),
    (36, 2, 1, ("few", 16), "two of ten there is not"),
])
def test_two_sides_point_the_same_way_at_an_end_and_away_from_what_is_usual(usual: int, home: int, away: int, way: Any, why: str) -> None:
    assert cf.way(count(9.5, usual, home, away)) == way, why


def test_no_way_without_ten_matches_of_each_or_a_count_that_does_not_read() -> None:
    assert (cf.N, cf.MANY, cf.FEW, cf.APART, cf.MIN_MATCHES) == (10, 7, 3, 15, 50), "the owner's seven of ten, 23-dic-2026"
    assert cf.way(count(9.5, 51, 8, 8, n=9)) is None
    for broken in ({}, {"league": {"n": 0, "over": 0}}, {**count(9.5, 51, 8, 8), "league": {"n": 10, "over": 11}}, {**count(9.5, 51, 8, 8), "home": None}):
        assert cf.way(broken) is None


def test_the_block_keeps_the_counts_the_competition_gives() -> None:
    league = [{"corners": 9 + i % 2, "cards": 4, "shots": None, "goals_1h": i % 3} for i in range(60)]
    mine = [{"corners": 12, "cards": 4, "shots": 20, "goals_1h": 0}] * 10
    built = cf.build(league, mine, mine[:4])
    assert built["v"] == cf.VERSION and set(built["counts"]) == {"corners", "cards", "goals_1h"}, "no line for a count the competition does not give"
    assert built["counts"]["corners"] == {"line": 9.5, "league": {"n": 60, "over": 30}, "home": {"n": 10, "over": 10, "total": 120, "last": True},
                                          "away": {"n": 4, "over": 4, "total": 48, "last": True}}
    assert "count_form" in views.CODE_BLOCKS and "count_form" in reading_service.PACKET_BLOCKS, "only code reads it"


# ── the facts of the story ──────────────────────────────────────────────────────────────────────────────────────────

def content(**counts: Any) -> dict[str, Any]:
    return {"fixture": {"home": {"name": HOME}, "away": {"name": AWAY}}, "count_form": {"v": cf.VERSION, "days": 365, "counts": counts}}


APART = {"corners": count(9.5, 51, 5, 7), "cards": count(4.5, 48, 5, 3, totals=(41, 36)), "shots": count(24.5, 50, 5, 6),
         "goals_1h": count(1.5, 38, 4, 3)}


def test_a_count_in_which_both_sides_point_the_same_way_is_a_fact_only_the_code_tells() -> None:
    (f,) = story.count_facts(content(**{**APART, "corners": count(9.5, 51, 8, 7)}))
    assert (f.code, f.ref, f.section) == (story.COUNT_CODE, "P:markets.corners", "markets") and f.code in story.CODE_ONLY
    assert dict(f.params) == {"count": "corners", "way": "many", "line": 9.5, "usual": 51, "last": True, "home": 8, "home_n": 10, "home_total": 112,
                              "home_team": HOME, "away": 7, "away_n": 10, "away_total": 108, "away_team": AWAY}
    (apart,) = story.count_facts(content(**APART))
    assert (apart.code, apart.ref) == (story.COUNTS_APART_CODE, "P:markets.counts") and apart.code in story.CODE_ONLY
    assert apart.params == {"counts": list(cf.COUNTS), "n": 10, "home_team": HOME, "away_team": AWAY, "last": True,
                            "totals": {"corners": [112, 108], "cards": [41, 36]}}, "what the ten of each add up to, in the first two"


def test_two_counts_at_most_the_clearest_in_their_order_and_nothing_where_nothing_was_looked_at() -> None:
    three = {"corners": count(9.5, 51, 7, 7), "cards": count(4.5, 48, 1, 2), "shots": count(24.5, 50, 9, 9), "goals_1h": count(1.5, 38, 4, 3)}
    assert story.MAX_COUNTS == 2 and [f.params["count"] for f in story.count_facts(content(**three))] == ["cards", "shots"]
    (one,) = story.count_facts(content(corners=APART["corners"]))
    assert (one.code, one.params["counts"], one.params["totals"]) == (story.COUNTS_APART_CODE, ["corners"], {"corners": [112, 108]})
    assert story.count_facts(content(corners=count(9.5, 51, 8, 8, n=9), cards=count(4.5, 48, 1, 1, n=9))) == [], "a side with nine matches"
    assert story.count_facts({**content(**three), "count_form": {**content(**three)["count_form"], "v": "count-form-v0"}}) == []
    assert story.count_facts({"fixture": content()["fixture"]}) == [], "a packet of before"


def whole_story(**counts: Any) -> dict[str, Any]:
    """A match with the goals of the markets to watch - the two sides agree in them - and these counts."""
    return {**dossier({"over_2_5": 8, "btts": 5}, {"over_2_5": 7, "btts": 6}), "count_form": content(**counts)["count_form"]}


def test_the_facts_are_part_of_the_story_and_no_model_is_sent_them() -> None:
    codes = [f.code for f in story.story_facts(whole_story(corners=count(9.5, 51, 8, 7)), [], []).facts]
    assert codes.count(story.COUNT_CODE) == 1 and story.COUNT_CODE in un.NOT_SENT and story.COUNTS_APART_CODE in un.NOT_SENT


# ── the sentences ───────────────────────────────────────────────────────────────────────────────────────────────────

FILE = count_patterns.PatternsFile.model_validate({
    "version": count_patterns.VERSION, "measured_on": date(2026, 12, 27), "since": date(2024, 7, 1), "days": cf.DAYS, "league_min": cf.MIN_MATCHES,
    "n": cf.N, "many": cf.MANY, "few": cf.FEW, "apart": cf.APART,
    "counts": {c: {"many": {"matches": 1600, "positive": 912, "usual": 816.0}, "few": {"matches": 900, "positive": 540, "usual": 470.0}} for c in cf.COUNTS}})


@pytest.fixture
def measured(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(count_patterns, "patterns_file", lambda: FILE)


def told(*facts: Any, lang: int = 0, **how: Any) -> list[str]:
    return [pair[lang] for pair, _ in words.counts_seen(facts, on=ON, **how)]


def test_a_count_is_argued_with_its_figures_and_what_followed(measured: None) -> None:
    facts = story.count_facts(content(corners=count(9.5, 51, 8, 7), cards=count(4.5, 48, 2, 3, totals=(31, 36))))
    assert told(*facts) == [
        "Donde sí coinciden es en los córners: hubo más de 9,5 en 8 de los últimos 10 partidos de Club Brugge y en 7 de los últimos 10 de Charleroi "
        "(11,2 y 10,8 por partido), por encima de lo habitual en su competición (51 de cada 100).",
        "Cuando dos equipos llegaron así, volvió a pasar en 57 de cada 100 partidos (1.600 desde julio de 2024), por 51 en general: el antecedente "
        "acompaña, pero no decide el partido.",
        "También coinciden en llegar con pocas tarjetas: hubo menos de 4,5 en 8 de los últimos 10 partidos de Club Brugge y en 7 de los últimos 10 de "
        "Charleroi (3,1 y 3,6 por partido), por encima de lo habitual en su competición (52 de cada 100)."], "what followed: over 900 matches only"
    assert told(*facts, lang=1)[0] == (
        "Where the two do agree is on corners: there were over 9.5 in 8 of the last 10 matches of Club Brugge and in 7 of the last 10 of Charleroi "
        "(11.2 and 10.8 a match), above what is usual in their competition (51 of every 100).")
    again = told(facts[0], agreed=True, went=True)
    assert again[0].startswith("Los córners también son un argumento: ") and again[1] == (
        "En partidos así volvió a pasar en 57 de cada 100 (1.600 desde julio de 2024), por 51 en general.")


def test_a_precedent_that_weighs_says_so(monkeypatch: pytest.MonkeyPatch) -> None:
    """The shots of a side go on being many far more often than its corners: 68 of a hundred against 51, and 56 against 51."""
    count_patterns.patterns_file.cache_clear()
    monkeypatch.setattr(count_patterns, "MAX_AGE_DAYS", 10_000)
    facts = story.count_facts(content(shots=count(24.5, 50, 8, 9), corners=count(9.5, 51, 8, 7)))
    shots, corners = (next(x for x in told(f) if "llegaron así" in x) for f in sorted(facts, key=lambda f: f.params["count"], reverse=True))
    assert shots.endswith(": el antecedente pesa, aunque no decide el partido.") and corners.endswith(": el antecedente acompaña, pero no decide el partido.")


def test_a_friendly_has_no_competition_of_its_own(measured: None) -> None:
    facts = story.count_facts(content(corners=count(9.5, 51, 8, 7)))
    said = words.counts_seen(facts, on=ON, where=un._MARKET_WHERE[True])
    assert said[0][0][0].endswith(f"por encima de lo habitual {un._MARKET_WHERE[True][0]} (51 de cada 100).") and un._MARKET_WHERE[False] == words.WHERE


def test_the_first_half_is_told_in_goals_and_a_match_left_out_is_said(measured: None) -> None:
    few = story.count_facts(content(goals_1h=count(1.5, 38, 1, 2, last=False), corners=APART["corners"]))
    assert told(*few)[0] == ("Donde sí coinciden es en primeros tiempos cortos de goles: hubo un gol o ninguno antes del descanso en 9 de los últimos 10 "
                             "partidos con ese dato de Club Brugge y en 8 de los últimos 10 de Charleroi, por encima de lo habitual en su competición "
                             "(62 de cada 100).")
    many = story.count_facts(content(goals_1h=count(0.5, 68, 9, 10), corners=APART["corners"]))
    assert "hubo gol antes del descanso en 9 de los últimos 10" in told(*many)[0] and "goal before half-time" in told(*many, lang=1)[0]
    odd = story.count_facts(content(goals_1h=count(2.5, 20, 9, 10), corners=APART["corners"]))
    assert told(*odd) == [], "a line with no words here is not told"


def test_counts_that_point_nowhere_are_said_in_one_sentence_with_what_each_side_brings(measured: None) -> None:
    """«Más cerrada a los equipos» (the owner, 23-dic-2026): the reader is told what the last ten of each brought, and that they share no pattern."""
    assert told(*story.count_facts(content(**APART))) == [
        "En córners, tarjetas, tiros y goles del primer tiempo no hay un patrón común: los últimos 10 partidos de Club Brugge dejaron de media 11,2 córners "
        "y 4,1 tarjetas, y los de Charleroi, 10,8 y 3,6."]
    assert told(*story.count_facts(content(**APART)), lang=1) == [
        "On corners, cards, shots and first-half goals there is no common pattern: the last 10 matches of Club Brugge brought 11.2 corners and 4.1 cards on "
        "average, and those of Charleroi, 10.8 and 3.6."]
    alone = story.count_facts(content(goals_1h=count(1.5, 38, 4, 3, totals=(13, 9), last=False)))
    assert told(*alone) == ["En goles del primer tiempo no hay un patrón común: los últimos 10 partidos con ese dato de Club Brugge dejaron de media 1,3 goles "
                            "antes del descanso, y los de Charleroi, 0,9."]
    (f,) = alone
    (all_four,), one = story.count_facts(content(**APART)), words.apart_sentence(f, seed=1)
    assert one is not None and one[0].endswith("y los de Charleroi, 0,9: ahí no hay un patrón común."), "two matches in three have it: it is said in two ways"
    other = words.apart_sentence(all_four, seed=1)
    assert other == ("Los últimos 10 partidos de Club Brugge dejaron de media 11,2 córners y 4,1 tarjetas, y los de Charleroi, 10,8 y 3,6: ni ahí ni en tiros ni en "
                     "goles del primer tiempo hay un patrón común.",
                     "The last 10 matches of Club Brugge brought 11.2 corners and 4.1 cards on average, and those of Charleroi, 10.8 and 3.6: neither there nor on "
                     "shots or first-half goals is there a common pattern.")
    assert words.apart_sentence(replace(f, params={**f.params, "totals": {}})) is None and words.apart_sentence(replace(f, params={"counts": []})) is None


def test_what_followed_is_told_from_a_thousand_matches_and_for_two_hundred_days() -> None:
    assert count_patterns.told("corners", "many", on=ON, file=FILE) == count_patterns.Told(57, 51, 1600, date(2024, 7, 1))
    assert count_patterns.told("corners", "few", on=ON, file=FILE) is None, "nine hundred matches"
    assert count_patterns.told("corners", "many", on=ON + timedelta(days=200), file=FILE) is None
    assert count_patterns.told("corners", "many", on=date(2026, 12, 26), file=FILE) is None and count_patterns.told("fouls", "many", on=ON, file=FILE) is None
    with pytest.raises(ValueError, match="another rule"):
        count_patterns.PatternsFile.model_validate({**FILE.model_dump(), "many": 8})
    with pytest.raises(ValueError, match="not the counts"):
        count_patterns.PatternsFile.model_validate({**FILE.model_dump(), "counts": {}})


def test_the_file_of_the_repository_loads_and_tells_something() -> None:
    count_patterns.patterns_file.cache_clear()
    file = count_patterns.patterns_file()
    assert any(count_patterns.told(c, w, on=file.measured_on, file=file) for c in cf.COUNTS for w in cf.WAYS)


# ── in the chronicle ────────────────────────────────────────────────────────────────────────────────────────────────

@pytest.fixture
def switched_on(monkeypatch: pytest.MonkeyPatch, measured: None) -> None:
    monkeypatch.setenv(reading_service.MARKETS_SWITCH, "on")
    monkeypatch.setenv(reading_service.OUTLOOK_SWITCH, "on")


def test_the_paragraph_of_the_markets_tells_them_after_the_goals_and_before_its_note(switched_on: None) -> None:
    facts = tuple(story.story_facts(whole_story(corners=count(9.5, 51, 8, 7)), [], []).facts)
    out = un.markets_told(inp(facts=facts, data_at=datetime(2026, 12, 28, tzinfo=UTC)))
    assert out is not None and [len(out[lang]) for lang in ("es", "en")] == [len(out["es"])] * 2
    refs = [tuple(s["refs"]) for s in out["es"]]
    assert refs[-1] == ("P:markets.goals", "P:markets.btts", "P:markets.corners") and out["es"][-1]["text"] == un.MARKETS_NOT_A_FORECAST[0]
    assert refs[-3:-1] == [("P:markets.corners",)] * 2 and all(s["by"] == un.BY_CODE for s in out["es"])
    assert out["es"][-3]["text"].startswith("Los córners también son un argumento: "), "beside the goals, in which the two agree as well"
    assert out["es"][-2]["text"].startswith("En partidos así volvió a pasar en 57 de cada 100"), "what followed was told whole of the goals"
    for lang in ("es", "en"):
        for s in out[lang]:
            assert un.FORBIDDEN[lang].search(un.fold(s["text"])) is None, s["text"]


def test_what_predigol_expects_of_them_closes_the_paragraph_of_what_may_be_expected(switched_on: None) -> None:
    expected = (words.Expected("corners", True, 8.5, 0.63), words.Expected("cards", False, 5.5, 0.68), words.Expected("goals_1h", True, 0.5, 0.73))
    out = un.outlook_told(inp(forecast=seen(), counts=expected, fixture_id=6))
    assert {words.counts_expected(expected[:1], un._times, seed=i)[0][0].split(" más de")[0] for i in range(3)} == {  # type: ignore[index]
        "También espera", "En otros mercados, espera", "Espera, además,"}
    assert out is not None and out["es"][-2]["text"] == (
        "También espera más de 8,5 córners (algo más de 6 de cada 10 veces), menos de 5,5 tarjetas (casi 7 de cada 10) y que haya gol antes del descanso "
        "(algo más de 7 de cada 10).")
    assert out["en"][-2]["text"] == ("It also expects over 8.5 corners (just over 6 times in 10), under 5.5 cards (nearly 7 times in 10) and a goal before "
                                     "half-time (just over 7 times in 10).")
    assert out["es"][-2]["refs"] == ["P:forecast.corners", "P:forecast.cards", "P:forecast.goals_1h"]
    assert set(out["es"][-2]["refs"]) <= set(out["es"][-1]["refs"]), "the caution that closes it rests on them too"
    without = un.outlook_told(inp(forecast=seen(), fixture_id=6))
    assert without is not None and len(without["es"]) == len(out["es"]) - 1
    assert words.counts_expected([], un._times) is None and words.counts_expected([words.Expected("goals_1h", True, 2.5, 0.6)], un._times) is None


@pytest.mark.parametrize(("over", "line", "way", "says"), [
    (False, 5.5, "few", ", como apuntan sus últimos partidos"),
    (True, 3.5, "many", ", como apuntan sus últimos partidos"),
    (True, 4.5, "few", ", aunque sus últimos partidos apuntan a lo contrario"),
    (False, 4.5, "many", ", aunque sus últimos partidos apuntan a lo contrario"),
    (True, 3.5, "few", ""),
    (False, 5.5, "many", ""),
])
def test_what_is_expected_is_said_beside_what_the_last_matches_were(over: bool, line: float, way: str, says: str) -> None:
    """The last ten of each were over (or under) 4.5 cards. «Menos de 5,5» after matches of more than 4.5 contradicts nothing: five is in both."""
    ten = (8, 7) if way == "many" else (2, 3)
    facts = tuple(story.count_facts(content(cards=count(4.5, 48, *ten), corners=APART["corners"])))
    pair = words.counts_expected([words.Expected("cards", over, line, 0.66)], un._times, facts=facts)
    assert pair is not None and pair[0][0] == (
        f"También espera {'más' if over else 'menos'} de {str(line).replace('.', ',')} tarjetas (casi 7 de cada 10 veces{says}).")
    assert pair[1] == (["P:forecast.cards", "P:markets.cards"] if says else ["P:forecast.cards"])


# ── what PrediGol expects: which line is told ───────────────────────────────────────────────────────────────────────

def test_the_line_told_is_the_most_demanding_one_of_the_side_it_leans_to() -> None:
    def lean(**over: float) -> Any:
        return count_outlook.leaning({Decimal(k[1:].replace("_", ".")): p for k, p in over.items()})

    assert lean(l7_5=0.78, l8_5=0.64, l9_5=0.52, l10_5=0.40, l11_5=0.29) == (True, Decimal("8.5"), 0.64)
    assert lean(l7_5=0.70, l8_5=0.58, l9_5=0.46, l10_5=0.34, l11_5=0.24) == (False, Decimal("10.5"), pytest.approx(0.66))
    assert lean(l0_5=0.73, l1_5=0.36) == (False, Decimal("1.5"), pytest.approx(0.64)), "36 is nearer to a half than 73: it leans to one goal at most"
    assert lean(l0_5=0.83, l1_5=0.52) is None, "over 0.5 is too easy to say anything, and 1.5 is even"
    assert count_outlook.leaning({}) is None and (count_outlook.LEAST, count_outlook.MOST) == (0.6, 0.8)
    assert count_outlook.LEAST == un.OUTLOOK_CLEAR


# ── the count of what followed ──────────────────────────────────────────────────────────────────────────────────────

def test_the_walk_counts_every_match_with_what_was_known_before_it() -> None:
    start = datetime(2024, 1, 1, tzinfo=UTC)
    rows = [{"id": i, "k": int((start + timedelta(days=i)).timestamp()), "h": 1 + i % 2, "a": 11 + i % 2, "c": 5, "t": True, "g1": 1,
             "co": 12 if (i // 2) % 4 else 8, "sh": None, "ca": 9, "ck": False} for i in range(120)]
    found = script.walk(rows, "corners", since=start)
    assert found == [], "12 in three of four matches of the competition: seven of ten is what anybody has"
    assert script.walk(rows, "cards", since=start) == [] and script.walk(rows, "shots", since=start) == [], "a count nobody gave"
    uneven = [{**r, "co": 12 if r["h"] == 1 else 8} for r in rows]  # half of the competition's matches over the line; the first pair always over it
    ways = script.walk(uneven, "corners", since=start)
    assert ways and {w for _, w, _, _ in ways} == {"many", "few"} and all(went for *_, went in ways) and ways[0][0] >= start + timedelta(days=50)
    summed = script.counted(ways)
    assert summed["many"]["matches"] == summed["many"]["positive"] > summed["many"]["usual"] > 0
    text = script.body(dict.fromkeys(cf.COUNTS, summed), since=date(2024, 1, 1), on=date(2024, 6, 1))
    assert "  corners: {many: {matches: " in text
    assert script.halves({"corners": ways}, start + timedelta(days=90))[0].startswith("#   corners many: 100.0 % of ")
