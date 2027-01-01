"""The corners, the cards and the shots in evaluation (IA-636; the seventh decision of the owner's seventh axis): the same reading and the same rules as the result and the
goals, with a reason about what the market counts, the line of the competition, one house if there is no more, and apart from the others in everything."""

from __future__ import annotations

from collections.abc import Callable
from datetime import timedelta
from decimal import Decimal
from typing import Any

import pytest
from scripts import ia_pick_ideas as tool

from fbi.ai import count_form
from fbi.api.services.market_status import load_catalogue
from fbi.picks.ideas import (
    answers,
    choose,
    count_words,
    counts,
    grade,
    measure,
    prices,
    reasons,
    words,
)
from fbi.picks.ideas import catalogue as cat
from fbi.picks.ideas.choose import Choice
from fbi.picks.ideas.grade import Played
from fbi.picks.ideas.prices import Board, Price
from fbi.picks.ideas.reasons import Reading, Signal
from fbi.picks.ideas.sheet import Expected, Referee, Sheet, referee_of
from fbi.research import protocol
from tests.unit.idea_matches import (
    AT,
    AWAY,
    HOME,
    better_away,
    board_of,
    counted,
    open_match,
    price,
    sheet_of,
    usual_board,
)

Change = Callable[[dict[str, Any]], None]
FINGERPRINT = "8a3cec946193ef6b56e7530a92e72ea408e66e9984c0c48e32bfeea896d747b1"


def of(name: str, block: dict[str, Any]) -> Change:
    def change(c: dict[str, Any]) -> None:
        c["count_form"]["counts"][name] = block
    return change


MANY_CORNERS = of("corners", counted(9.5, (8, 112), (7, 104)))
FEW_CORNERS = of("corners", counted(9.5, (3, 84), (2, 80)))
MUCH_SHOOTING = of("shots", counted(24.5, (6, 285), (7, 291)))
LITTLE_SHOOTING = of("shots", counted(24.5, (4, 210), (3, 205)))
MANY_CARDS = of("cards", counted(4.5, (8, 61), (7, 58)))


def read(sheet: Sheet) -> dict[str, Reading]:
    return {r.idea.name: r for r in counts.readings(sheet)}


def signals(sheet: Sheet, code: str) -> list[Signal]:
    return [s for s in counts.signals(sheet) if s.code == code]


def chosen(sheet: Sheet, board: Board) -> dict[str, Choice]:
    found = (*reasons.readings(sheet), *counts.readings(sheet))
    return {c.idea.name: c for c in choose.decide(found, sheet, board, at=sheet.at)}


def corners(over: float = 0.56, line: float = 9.5, *, odds: tuple[float, float] = (1.95, 1.85), books: int = 1, **more: Any) -> tuple[Price, Price]:
    given = {"state": "en_calibracion", "books": books, **more}
    return price("CORNERS_OU", "Over", line, odds=odds[0], page=over, **given), price("CORNERS_OU", "Under", line, odds=odds[1], page=round(1 - over, 6), **given)


# ── the reading ──────────────────────────────────────────────────────────────────────

def test_a_plain_match_says_nothing_of_its_corners_its_cards_or_its_shots() -> None:
    sheet = sheet_of()
    assert counts.signals(sheet) == () and all(counts.readable(sheet, i) for i in cat.COUNT_IDEAS)
    assert {r.why_not for r in counts.readings(sheet)} == {"sin_razones"}


def test_the_corners_ask_for_the_last_ten_of_each_and_for_something_else() -> None:
    sheet = sheet_of(MANY_CORNERS, MUCH_SHOOTING)
    many = read(sheet)["muchos_corners"]
    assert (many.layers_for, many.why_not) == (("llegada", "estadistica"), None) and counts.of_the_count(many)
    assert [(s.code, s.weight) for s in many.ordered()] == [("count_seen", 1), ("shots_volume", 1)]
    assert read(sheet)["pocos_corners"].why_not == "sin_razones" and read(sheet_of(MANY_CORNERS))["muchos_corners"].why_not == "sin_razones", "ten matches are one reason"
    assert read(sheet_of(FEW_CORNERS, LITTLE_SHOOTING))["pocos_corners"].layers_for == ("llegada", "estadistica")
    usual_there = of("corners", counted(9.5, (8, 112), (7, 104), usual=64))
    assert signals(sheet_of(usual_there), "count_seen") == [], "seven of ten is what happens every week in that competition"


def test_the_referee_the_rivalry_and_what_is_at_stake_speak_of_the_cards() -> None:
    def derby(c: dict[str, Any]) -> None:
        c["dossier"]["context"]["rivalry"] = {"kind": "derby", "es": "el derbi del Miño", "en": "the Minho derby"}

    def both_down(c: dict[str, Any]) -> None:
        for side in ("home", "away"):
            c["stakes"][side] |= {"zone": "relegation", "pressure": "relegation"}

    def cup_derby(c: dict[str, Any]) -> None:
        derby(c)
        c["dossier"]["context"]["knockout"] = True

    assert [s.params["es"] for s in signals(sheet_of(cup_derby), "rivalry")] == ["el derbi del Miño"] and sheet_of(cup_derby).kind == "knockout"
    hard, soft, new = Referee("Soares Dias", 6.4, 31), Referee("Soares Dias", 3.2, 31), Referee("Soares Dias", 6.4, 9)
    assert [(s.points, s.weight) for s in signals(sheet_of(referee=hard), "referee")] == [("more", 2)]
    assert [(s.points, s.weight) for s in signals(sheet_of(referee=soft), "referee")] == [("fewer", 1)]
    assert signals(sheet_of(referee=new), "referee") == [] == signals(sheet_of(), "referee"), "nine matches are too few to say what he does"
    cards = read(sheet_of(derby, both_down, MANY_CARDS, referee=hard))["muchas_tarjetas"]
    assert set(cards.layers_for) == {"formato", "en_juego", "llegada", "estadistica"} and cards.layers_against == ()
    talk = read(sheet_of(derby, both_down))["muchas_tarjetas"]
    assert talk.why_not is None and not counts.of_the_count(talk)
    assert chosen(sheet_of(derby, both_down), board_of())["muchas_tarjetas"].why_not == "razones_ajenas", "a derby is no count of cards"


def test_a_side_that_has_to_go_and_get_it_takes_more_corners_and_shoots_more() -> None:
    def second_leg(c: dict[str, Any]) -> None:
        c["dossier"]["context"] |= {"second_leg": {"first_leg_score_home_side": 0, "first_leg_score_away_side": 2, "first_leg_at": "2026-12-20T20:00:00+00:00"}}

    found = signals(sheet_of(second_leg), "chase")
    assert {(s.axis, s.points, s.side) for s in found} <= {("corners", "more", "home"), ("shots", "more", "home"), ("corner_side", "home", "home")}


def test_which_side_takes_more_corners() -> None:
    def wide(c: dict[str, Any]) -> None:
        teams = c["dossier"]["teams"]
        teams["home"]["all"] |= {"corners": 3.9, "corners_against": 6.0}
        teams["away"]["all"] |= {"corners": 6.6, "corners_against": 3.8}
        teams["home"]["home"] |= {"corners": 4.0}
        teams["away"]["away"] |= {"corners": 6.4}

    sheet = sheet_of(wide)
    more = read(sheet)["mas_corners:away"]
    assert more.layers_for == ("llegada", "estadistica") and more.why_not is None and read(sheet)["mas_corners:home"].why_not == "sin_razones"
    who = board_of(price("CORNERS_1X2", "Home", odds=3.1, page=0.29), price("CORNERS_1X2", "Draw", odds=9.0, page=0.12), price("CORNERS_1X2", "Away", odds=1.75, page=0.59))
    pick = chosen(sheet, who)["mas_corners:away"]
    assert (pick.outcome, pick.said_as) == ("pick", "who") and pick.price is not None and words.market(pick.price, HOME, AWAY)[0] == "Braga saca más córners"
    kept = answers.content(pick, sheet)
    assert answers.unbacked(kept) == [] and kept["text"][0]["es"].startswith("Esperamos que Braga saque más córners: ")


# ── the market and its line ───────────────────────────────────────────────────────────────────────────────�

def test_one_house_is_enough_and_the_line_is_the_one_of_the_competition() -> None:
    sheet = sheet_of(MANY_CORNERS, MUCH_SHOOTING)
    pick = chosen(sheet, board_of(*corners(0.56), *corners(0.68, 8.5, odds=(1.5, 2.4)), *corners(0.44, 10.5, odds=(2.3, 1.6))))["muchos_corners"]
    assert (pick.outcome, pick.said_as, str(pick.price and pick.price.line)) == ("pick", "count", "9.5")
    assert [(a.role, str(a.price.line)) for a in pick.alternatives] == [("prudente", "8.5"), ("arriesgada", "10.5")]
    kept = answers.content(pick, sheet)
    assert answers.unbacked(kept) == [] and len(kept["answers"]) == 10 and answers.SENTENCES[0] <= len(kept["text"]) <= answers.SENTENCES[1]
    told = " ".join(s["es"] for s in kept["text"])
    assert "Esperamos un partido de muchos córners" in told or "La lectura apunta a un partido de muchos córners" in told
    assert "una sola casa" in told and "la casa que lo cotiza" in told and "La cotiza una sola casa." in kept["answers"][0]["es"][0]
    assert "parte en dos los partidos de esta competencia" in kept["answers"][1]["es"][0] and kept["pick"]["central"] == 9.5


def test_the_nearest_line_is_taken_when_nobody_prices_that_one_and_the_next_when_it_pays_too_little() -> None:
    sheet = sheet_of(MANY_CORNERS, MUCH_SHOOTING)
    near = chosen(sheet, board_of(*corners(0.68, 8.5, odds=(1.5, 2.4))))["muchos_corners"]
    assert near.outcome == "pick" and str(near.price and near.price.line) == "8.5" and "9,5" in answers.content(near, sheet)["answers"][1]["es"][0]
    assert answers.unbacked(answers.content(near, sheet)) == []
    assert chosen(sheet, board_of(*corners(0.85, 7.5, odds=(1.3, 3.4))))["muchos_corners"].why_not == "sin_cuota", "two corners away is another thing"
    low = chosen(sheet, board_of(*corners(0.81, odds=(1.25, 3.9)), *corners(0.66, 10.5, odds=(1.6, 2.4))))["muchos_corners"]
    assert (low.outcome, low.said_as, str(low.price and low.price.line)) == ("pick", "count_next", "10.5") and "paga menos de 1,30" in answers.content(low, sheet)["answers"][1]["es"][0]


@pytest.mark.parametrize(("board", "why"), [
    (corners(0.47, odds=(2.2, 1.8)), "cifra_en_contra"), (corners(0.56, odds=(1.7, 2.1)), "precio_corto"), (corners(0.56, odds=(1.95, 1.85), asked=timedelta(hours=5)), "cuota_vieja"),
    ((price("CORNERS_OU", "Over", 9.5, odds=1.95, page=None, state="en_calibracion"),), "sin_cifra"), ((), "sin_cuota")])
def test_the_page_and_the_price_are_asked_as_of_any_other(board: tuple[Price, ...], why: str) -> None:
    assert chosen(sheet_of(MANY_CORNERS, MUCH_SHOOTING), board_of(*board))["muchos_corners"].why_not == why


def test_a_count_never_says_the_contrary_of_the_chronicle() -> None:
    sheet = sheet_of(MANY_CORNERS, MUCH_SHOOTING)
    board = board_of(*corners(0.52, odds=(2.0, 1.9)))
    parted = Board(board.prices, {"corners": Expected("under", 0.62, 11.5)})
    assert chosen(sheet, board)["muchos_corners"].outcome == "pick" and chosen(sheet, parted)["muchos_corners"].why_not == "contra_cronica"
    assert chosen(sheet, Board(board.prices, {"corners": Expected("over", 0.62, 8.5), "cards": Expected("under", 0.7, 5.5)}))["muchos_corners"].outcome == "pick"


def test_a_count_takes_the_room_the_others_leave_and_never_theirs() -> None:
    """What ``SA-IA712-IDEAS2`` measures cannot depend on the corners of a match."""
    board = Board({**usual_board().prices, **board_of(*corners(0.6)).prices})
    one = chosen(sheet_of(better_away, MANY_CORNERS, MUCH_SHOOTING), board)
    assert {n for n, c in one.items() if c.outcome == "pick"} == {"superior:away", "muchos_corners"}
    goals = Board({**board.prices, **board_of(price("OU", "Over", 2.5, odds=1.9, page=0.58), price("OU", "Under", 2.5, odds=1.9, page=0.42)).prices})

    def both(c: dict[str, Any]) -> None:
        better_away(c)
        open_match(c)
        c["dossier"]["teams"]["home"]["all"] |= {"xg_for": 1.1, "xg_against": 2.4}
        c["dossier"]["teams"]["away"]["all"] |= {"xg_for": 2.2, "xg_against": 1.2}

    two = chosen(sheet_of(both, MANY_CORNERS, MUCH_SHOOTING), goals)
    assert {n for n, c in two.items() if c.outcome == "pick"} == {"superior:away", "abierto"} and two["muchos_corners"].why_not == "otra_idea"


# ── the words ──────────────────────────────────────────────────────────────────────�

def _s(code: str, points: str = "more", **params: Any) -> Signal:
    return Signal("corners", points, "estadistica", code, 1, "P:x", "home", {"team": HOME, "rival": AWAY, "home_team": HOME, "away_team": AWAY, **params})


@pytest.mark.parametrize(("signal", "es"), [
    (_s("count_seen", count="corners", line=9.5, home=8, away=7, n=10, usual=50),
     "hubo más de 9,5 córners en 8 de los últimos 10 partidos de Marítimo y en 7 de los de Braga, cuando lo habitual en esta competencia es 50 de cada 100"),
    (_s("count_seen", "fewer", count="cards", line=4.5, home=8, away=9, n=10, usual=48),
     "hubo menos de 4,5 tarjetas en 8 de los últimos 10 partidos de Marítimo y en 9 de los de Braga, cuando lo habitual en esta competencia es 48 de cada 100"),
    (_s("shots_volume", mean=28.8, line=24.5), "en los últimos partidos de los dos se tira mucho: 28,8 tiros en promedio, con 24,5 como referencia de esta competencia"),
    (_s("count_stands_out", metric="corners", end="most", value=6.8), "Marítimo es el que más córners saca de su tabla: 6,80 por partido"),
    (_s("referee", referee="Soares Dias", cards=6.4, matches=31, line=4.5), "el árbitro, Soares Dias, saca 6,4 tarjetas por partido en 31 partidos, con 4,5 como referencia de esta competencia"),
    (_s("rivalry", es="el derbi del Miño", en="the Minho derby"), "es el derbi del Miño"), (_s("same_fight", pressure="relegation"), "los dos pelean por no descender"),
    (_s("chase", gap=1), "Marítimo llega a la vuelta un gol abajo y tiene que salir a buscarlo"), (_s("chase", gap=2), "Marítimo llega a la vuelta dos goles abajo y tiene que salir a buscarlo"),
    (_s("corners_ahead", made=6.6, allowed=3.8, rival_made=3.9, rival_allowed=6), "Marítimo saca 6,6 córners por partido y concede 3,8; Braga, 3,9 y 6,0"),
    (_s("corners_ground", ground="away", made=6.4, rival_made=4), "Marítimo saca 6,4 córners por partido fuera y Braga, 4,0 en casa, en los últimos cinco de cada uno"),
    (_s("corners_ahead", made=7.2, allowed=4.4, rival_made=4.33, rival_allowed=5.25), "Marítimo saca 7,2 córners por partido y concede 4,4; Braga, 4,3 y 5,3"),
    (_s("chances_volume", total=3.1), "en los partidos de los dos hay ocasiones para 3,10 goles en promedio")])
def test_the_words_of_a_count(signal: Signal, es: str) -> None:
    told = words.clause(signal)
    assert told[0] == es and "{" not in told[1]


def test_every_code_and_every_idea_has_its_words() -> None:
    assert set(count_words.CLAUSES) > counts.OF_THE_COUNT and set(count_words.CLAUSES) <= words.CODES
    assert {i.key for i in cat.COUNT_IDEAS} == {*count_words.IDEAS, "mas_corners"} and set(counts.UNIT.values()) == set(count_words.COUNT_OF)
    assert set(cat.COUNTS) < set(count_form.COUNTS), "the packet counts them by the same names"


def test_the_markets_are_the_ones_of_the_catalogue_of_prices() -> None:
    known = load_catalogue()
    assert all(known.status(u).entry.period == "FT" and prices.bets_of(u) for u in counts.UNITS) and prices.bets_of("NOTHING") == ()


def test_a_referee_is_known_with_his_name_and_his_matches() -> None:
    assert referee_of({"name": "Soares Dias", "cards_per_match": 5.1, "with_stats": 31, "matches": 33}) == Referee("Soares Dias", 5.1, 31)
    assert referee_of({"name": None, "matches": 0}) is None is referee_of({"name": "X", "matches": 2, "with_stats": 0})


# ── what became of it, and how it is measured ─────────────────────────────────────────────────────────────────�

def test_a_reason_of_a_count_is_graded_on_the_count() -> None:
    sheet = sheet_of(MANY_CORNERS, MUCH_SHOOTING)
    kept = answers.content(chosen(sheet, board_of(*corners(0.56)))["muchos_corners"], sheet)
    busy = Played(0, 0, {"home": {"corners": 7.0, "shots": 9.0}, "away": {"corners": 4.0, "shots": 11.0}})
    assert [(g.code, g.went, g.seen) for g in grade.grades(kept, busy)] == [("count_seen", True, True), ("shots_volume", True, False)]
    assert [(g.went, g.seen) for g in grade.grades(kept, Played(3, 2))] == [(None, None), (None, None)], "nobody counted them"
    side = {"axis": "corner_side", "code": "corners_ahead", "points": "away", "side": "away", "params": {}}
    assert grade.went(side, busy) is False and grade.seen(side, busy)[0] is False


def test_the_counts_are_measured_apart_by_the_same_two_questions() -> None:
    p, other = protocol.require(measure.COUNTS_PROTOCOL), protocol.require(measure.PROTOCOL)
    assert protocol.fingerprint(p) == FINGERPRINT and p.registered_on == "2026-12-28" and "30-dic-2026 a las 05:00 UTC" in p.data
    assert cat.COUNTS_VERSION in p.unit and cat.COUNTS_VERSION not in other.unit and p.min_sample == other.min_sample and p.pass_rule.startswith(other.pass_rule.split(". ")[0])
    assert "tres casas" in p.pass_rule and "la decisión es del dueño" in p.pass_rule and p.seed != other.seed
    assert dict(tool.PROTOCOLS) == {cat.VERSION: "SA-IA712-IDEAS2", cat.COUNTS_VERSION: "SA-IA636-COUNTS"}


def test_a_catalogue_does_not_touch_the_other() -> None:
    assert {i.version for i in cat.IDEAS} == {cat.VERSION} and {i.version for i in cat.COUNT_IDEAS} == {"counts-v1"} and not {i.family for i in cat.IDEAS} & {i.family for i in cat.COUNT_IDEAS}
    assert len(cat.BY_NAME) == len(cat.EVERY) == 12 and all(i.apart == (i.version == cat.COUNTS_VERSION) for i in cat.EVERY)
    pairs = {(a.name, b.name) for a in cat.EVERY for b in cat.EVERY if a.opposite(b)}
    assert ("muchos_corners", "pocos_corners") in pairs and ("mas_corners:home", "mas_corners:away") in pairs and ("superior:home", "mas_corners:away") not in pairs
    assert sheet_of().at == AT and Decimal("0.5") % 1 == Decimal("0.5")
