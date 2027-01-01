"""Matches made at random, through everything a pick goes through (IA-635, IA-636): what is read in them, what is chosen, its words, its later looks and its sheet.

On 28-dic-2026, without a real match at hand, thousands of these found what the matches written by hand had not: a line of the goals nobody had words for, a number
that was in the sentence and not in the data - and the pick was silently not given -, a step that could not be told without a figure, «los Angeles FC», «1 partidos».
Here goes a few hundred of them with fixed seeds, and each of those faults with its own case."""

from __future__ import annotations

import json
import random
import re
from collections import Counter
from dataclasses import replace
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest

from fbi.api.services import idea_picks as service
from fbi.picks.ideas import answers, choose, count_words, counts, reasons, reviews, store, words
from fbi.picks.ideas.prices import Board, Price
from fbi.picks.ideas.reasons import Note, Signal
from fbi.picks.ideas.sheet import Expected, NewsLine, Referee, Sheet

from .idea_matches import (
    AT,
    AWAY,
    HOME,
    absent,
    better_away,
    block,
    board_of,
    counted,
    goals,
    league_match,
    met,
    news_item,
    open_match,
    price,
    result,
    sheet_of,
)
from .test_idea_picks_contract_ia635 import answer, rows

TEAMS = ("Marítimo", "SC Braga", "1. FC Köln", "América de Cali", "Al-Ahly SC", "Inter", "Iraklis 1908", "Hapoel Be'er Sheva", "U.N.A.M. - Pumas", "Los Angeles FC", "Las Palmas",
         "Brighton & Hove Albion", "Hibernian", "Botafogo-SP")
PLAYERS = ("Lucas França", "Mario Soto", "O. McBurnie", "D'Angelo Pérez", "Jean-Kévin Augustin", "Ø. Åsen", "Iván Ferro", "Son Heung-Min")
LEANS = ("home", "away", "open", "closed", "corners+", "corners-", "cards+", "cards-", "shots+", "shots-", "")
BADLY = re.compile(r"[{}]|None|\bnan\b|  |\.\.|,,| [,.;]|: [.;]|«»|(?<![\d.,])1 (?:partidos|goles|puntos|días|tarjetas|córners|tiros|casas|matches|goals|points|days|cards|corners|shots)\b"
                   r"|\by (?=(?:[Ii]|Hi)(?![aeou])\w)|: (?:El|La|Las|Los|Hubo|Solo) (?!Angeles|Palmas)|\bEn contra: los Angeles|\bel riesgo: las Palmas")


def _record(r: random.Random, n: int) -> tuple[int, int, int]:
    won = r.randint(0, n)
    drawn = r.randint(0, n - won)
    return won, drawn, n - won - drawn


def _last_ten(r: random.Random, n: int = 10) -> dict[str, Any]:
    won, drawn, lost = _record(r, n)
    return block(n, wins=won, draws=drawn, losses=lost, n_stats=r.choice([n, n, n, n, max(0, n - 7)]), over_2_5=r.randint(0, n), btts=r.randint(0, n),
                 **{k: round(r.uniform(0.3, 3.0), 2) for k in ("goals_for", "goals_against", "xg_for", "xg_against")},
                 **{k: round(r.uniform(1.5, 8.5), 1) for k in ("sot", "sot_against", "corners", "corners_against")})


def _side(r: random.Random, c: dict[str, Any], side: str, first_id: int) -> None:
    sequence = "".join(r.choice("WDL") for _ in range(6))
    c["form"][side] |= {"sequence": sequence, "ppg": round(sum({"W": 3, "D": 1, "L": 0}[x] for x in sequence) / 6, 2)}
    c["standings"][side] |= {"rank": r.randint(1, 18), "points": r.randint(0, 45), "played": r.randint(3, 30), "home_record": list(_record(r, r.randint(0, 12))),
                             "away_record": list(_record(r, r.randint(0, 12)))}
    c["stakes"][side] |= {"rank": c["standings"][side]["rank"], "pressure": r.choice([None, None, "relegation", "promotion", "title", "settled"]), "remaining": r.choice([0, 1, 3, 19])}
    c["dossier"]["teams"][side] |= {"all": _last_ten(r), "home": _last_ten(r, 5), "away": _last_ten(r, 5),
                                    "streaks": {"unbeaten": r.choice([0, 3, 6, 14]), "winless": r.choice([0, 2, 5, 12])}}
    c["dossier"]["players"][side] = [{"id": first_id + i, "name": r.choice(PLAYERS), "goals": r.randint(0, 11), "minutes": 800, "apps": r.randint(1, 10)} for i in range(r.randint(0, 3))]
    c["absences"][side]["players"] = [absent(r.choice(PLAYERS), player_id=r.choice([first_id, first_id + 1, 90 + i]), reason=r.choice(["Injury", "Red Card", "Illness", "Inactive"]),
                                             doubt=r.random() < 0.35, key=r.random() < 0.6, first_choice_gk=i == 0 and r.random() < 0.4) for i in range(r.choice([0, 0, 1, 2, 5]))]
    c["schedule"][side]["rest_days"] = r.choice([1.0, 2.9, 4.1, 6.0, None])
    if r.random() < 0.3:
        c["calendar_notes"][side]["next"] = {"days": r.choice([1.0, 3.0]), "competition": "Europa League", "other": True, "home": True}


def _leaning(r: random.Random, c: dict[str, Any], lean: str) -> None:
    """Most matches made at random say nothing: these say one thing in two layers or more."""
    ten = {side: c["dossier"]["teams"][side]["all"] for side in ("home", "away")}
    for side in ("home", "away") if lean in ("home", "away") else ():
        up = side == lean
        c["form"][side] |= {"sequence": "WWWDWW" if up else "LLLDLL", "ppg": 2.67 if up else 0.17}
        ten[side] |= {"n_stats": 10, "xg_for": 2.3 if up else 1.0, "xg_against": 1.0 if up else 2.1}
    for side in ("home", "away") if lean in ("open", "closed") else ():
        up = lean == "open"
        ten[side] |= {"n_stats": 10, "over_2_5": r.randint(7, 10) if up else r.randint(0, 3), "btts": r.randint(5, 9) if up else r.randint(0, 4), "xg_for": 2.0 if up else 0.8,
                      "xg_against": 1.9 if up else 0.7}
    if lean[:-1] in ("corners", "cards", "shots"):
        up, line = lean[-1] == "+", {"corners": 9.5, "cards": 4.5, "shots": 24.5}[lean[:-1]]
        over = [r.randint(7, 10) if up else r.randint(0, 3) for _ in range(2)]
        c["count_form"]["counts"][lean[:-1]] = counted(line, (over[0], int(line * (12 if up else 8))), (over[1], int(line * (12 if up else 8))))
        for side in ("home", "away"):
            ten[side] |= {"n_stats": 10, "xg_for": 2.2 if up else 0.6, "xg_against": 2.1 if up else 0.6}


def match_at_random(r: random.Random) -> tuple[Sheet, str]:
    c, lean = league_match(), r.choice(LEANS)
    home, away = r.sample(TEAMS, 2)
    _side(r, c, "home", 700)
    _side(r, c, "away", 750)
    c["h2h"] = met(*((r.randint(0, 5), r.randint(0, 5)) for _ in range(r.randint(0, 9))))
    c["dossier"]["context"] = r.choice([{}, {}, {}, {"knockout": True}, {"rivalry": {"kind": "derby", "es": "el derbi del Miño", "en": "the Minho derby"}},
                                        {"second_leg": {"first_leg_score_home_side": r.randint(0, 4), "first_leg_score_away_side": r.randint(0, 4)}}])
    _leaning(r, c, lean)
    if r.random() < 0.3:
        c["lineups"] = {"confirmed": True, "home": {"starters": [700, *range(100, 110)]}, "away": {"starters": [751, *range(200, 210)]}}
    for lost in ("h2h", "count_form", "market_form", "stakes", "calendar_notes"):  # what a real match may come without
        if r.random() < 0.04:
            c.pop(lost)
    news: list[NewsLine] = [news_item(f"n{i}", kind=r.choice(["injury", "suspension", "info"]), news_type=r.choice([None, "coach"]), status=r.choice(["CONFIRMED", "PROBABLE", "RUMOR"]),
                                      side=r.choice(["home", "away", None]), es=r.choice(["Volverá en 3 semanas", None]), outlet=r.choice(["A Bola", None])) for i in range(r.randint(0, 3))]
    expects = {"1X2": Expected(r.choice(["home", "draw", "away"]), r.uniform(0.35, 0.7))} if r.random() < 0.3 else {}
    referee = Referee("Soares Dias", round(r.uniform(2, 8), 1), r.randint(3, 60)) if r.random() < 0.5 else None

    def made(match: dict[str, Any]) -> None:
        match.clear()
        match.update(c)

    return sheet_of(made, news=news, names=(home, away), referee=referee, expects=expects), lean


def board_at_random(r: random.Random, lean: str, *, at: datetime = AT) -> Board:
    def of(market: str, selection: str, line: float, page: float, **more: Any) -> Price:
        page = min(0.96, max(0.03, page))
        return price(market, selection, line, odds=max(1.02, round(r.uniform(0.97, 1.08) / page, 2)), page=None if r.random() < 0.03 else round(page, 4),
                     houses=round(min(0.97, max(0.02, page + r.uniform(-0.05, 0.05))), 4), asked=timedelta(minutes=r.choice([20, 30, 900])), books=r.choice([1, 2, 3, 8]), at=at, **more)

    top = r.uniform(0.45, 0.85)
    rest = (1 - top) / 2
    home, away = {"home": (top, rest), "away": (rest, top)}.get(lean, (r.uniform(0.2, 0.5), 0.3))
    over = {"open": r.uniform(0.52, 0.85), "closed": r.uniform(0.15, 0.48)}.get(lean, 0.5)
    out = [of("1X2", "Home", 0, home), of("1X2", "Draw", 0, 1 - home - away), of("1X2", "Away", 0, away), of("DC", "1X", 0, 1 - away), of("DC", "X2", 0, 1 - home),
           of("AH", "Home", -1.5, home - 0.22), of("AH", "Away", -1.5, away - 0.22), of("AH", "Home", -2.5, home - 0.4), of("AH", "Away", -2.5, away - 0.4),
           of("BTTS", "Yes", 0, over), of("BTTS", "No", 0, 1 - over), of(counts.WHO, "Home", 0, r.uniform(0.3, 0.6)), of(counts.WHO, "Away", 0, r.uniform(0.2, 0.4))]
    for market, lines, middle in (("OU", (1.5, 2.5, 3.5, 4.5), over), ("CORNERS_OU", (8.5, 9.5, 10.5), 0.5), ("CARDS_OU", (3.5, 4.5, 5.5), 0.5), ("SHOTS_OU", (22.5, 24.5, 26.5), 0.5)):
        for i, line in enumerate(lines):
            page = middle + 0.22 * (1 - i)
            out += [of(market, "Over", line, page), of(market, "Under", line, 1 - page)]
    return board_of(*out)


@pytest.mark.parametrize("seed", range(6))
def test_whatever_a_match_is_its_picks_can_be_told_and_every_number_is_in_their_data(seed: int) -> None:
    r, found = random.Random(seed), Counter[str]()
    for _ in range(70):
        sheet, lean = match_at_random(r)
        board = board_at_random(r, lean)
        choices = choose.decide((*reasons.readings(sheet), *counts.readings(sheet)), sheet, board, at=sheet.at)
        given = [c for c in choices if c.outcome == "pick"]
        assert len(given) <= 2 and len({c.idea.family for c in given}) == len(given), "two at most, and never two of one family"
        told: list[str] = []
        for c in choices:
            if c.outcome == "sin_pick":
                told += words.why_not(json.loads(json.dumps(store.as_row(c))))
                continue
            assert len(c.reading.layers_for) >= 2 and len(c.reading.layers_for) > len(c.reading.layers_against)
            kept = json.loads(json.dumps(answers.content(c, sheet)))
            assert answers.unbacked(kept) == [], [s["es"] for s in kept["text"]]
            assert 4 <= len(kept["text"]) <= 6 and len(kept["answers"]) == 10
            told += [s[lang] for s in kept["text"] for lang in ("es", "en")] + [x for a in kept["answers"] for lang in ("es", "en") for x in a[lang]]
            found[c.idea.key] += 1
        answer([service.pick(row, sheet.at + timedelta(minutes=5)) for row in rows(sheet, board)])  # its sheet is a valid one
        later, now_ = match_at_random(r)[0], board_at_random(r, lean)
        for c in given:  # looked at again when everything about the match is another thing
            p = c.price
            assert p is not None and p.least is not None and p.page is not None
            held = store.Held(1, 1, c.idea.name, c.idea.family, "pick", sheet.at, sheet.kickoff_at, p.market, p.selection, p.line, p.odds, p.least, p.page,
                              r.choice(["publicado", "retirado"]), "pase", sheet.at, reviews.state_of(c.reading, sheet), r.random() < 0.3)
            step = reviews.review(held, choose.decide((*reasons.readings(later), *counts.readings(later)), later, now_, at=later.at), later, now_, at=later.at)
            if step is not None:
                told += words.step(step.event, step.moved_by, step.reason, price=None if step.price is None else step.price.odds,
                                   least=None if step.price is None or step.price.page is None else step.price.least, lineups=later.lineups, new=step.detail.get("new") or ())
        assert [x for x in told if BADLY.search(x)] == []
    assert sum(found.values()) >= 8, found


# ── what the first thousands found, each with its case ───────────────────────────────────────

def _content(sheet: Sheet, board: Board, idea: str) -> dict[str, Any]:
    c = next(c for c in choose.decide((*reasons.readings(sheet), *counts.readings(sheet)), sheet, board, at=sheet.at) if c.idea.name == idea)
    assert c.outcome != "sin_pick", c.why_not
    body: dict[str, Any] = json.loads(json.dumps(answers.content(c, sheet)))
    return body


def _why_market(body: dict[str, Any]) -> list[str]:
    return list(body["answers"][1]["es"])


def test_the_next_line_of_the_goals_and_the_margin_of_a_win_say_which_one_pays_too_little() -> None:
    further = _content(sheet_of(open_match), board_of(*goals(0.80, odds=(1.27, 3.9)), *goals(0.58, 3.5, odds=(1.80, 2.0)), *goals(0.40, 4.5, odds=(2.6, 1.5))), "abierto")
    assert further["said_as"] == "goals_next" and "«Más de 2,5 goles» paga menos de 1,30, y las razones alcanzan para la línea siguiente." in _why_market(further)[0]
    assert _why_market(further)[1:] == ["Más prudente: «Más de 2,5 goles». Le damos 80 % y paga 1,27.",
                                        "Más arriesgado: «Más de 4,5 goles». Le damos 40 % y paga 2,60; pediría más de lo que dicen las razones."]

    def clear(c: dict[str, Any]) -> None:
        better_away(c)
        c["dossier"]["teams"]["home"]["all"] |= {"goals_for": 0.6, "goals_against": 2.2}
        c["dossier"]["teams"]["away"]["all"] |= {"goals_for": 2.4, "goals_against": 0.7}

    by_two = _content(sheet_of(clear), board_of(*result(0.08, 0.14, 0.78, odds=(12.0, 7.0, 1.25)), price("AH", "Away", -1.5, odds=1.9, page=0.56)), "superior:away")
    assert by_two["said_as"] == "margin" and "«Gana Braga» paga menos de 1,30, y las razones alcanzan para la línea siguiente." in _why_market(by_two)[0]


def test_a_goalkeeper_and_five_more_out_are_told_with_the_number_that_is_in_the_data() -> None:
    def many(c: dict[str, Any]) -> None:
        better_away(c)
        c["absences"]["home"]["players"] = [absent("Lucas França", player_id=90, first_choice_gk=True, reason="Red Card"),
                                            *(absent(f"Titular {n}", player_id=91 + i, key=True) for i, n in enumerate("ABCDEFGH"))]

    body = _content(sheet_of(many), usual := board_of(*result(0.21, 0.24, 0.55, odds=(4.9, 3.8, 1.86))), "superior:away")
    assert "Marítimo no tendrá a su arquero titular, Lucas França (sanción), ni a otros 8 titulares." in [r["es"] for r in body["reasons"]] and answers.unbacked(body) == []

    def without_him(c: dict[str, Any]) -> None:
        many(c)
        c["absences"]["home"]["players"] = [*c["absences"]["home"]["players"][1:5], c["absences"]["home"]["players"][1]]  # one of them listed twice

    told = [r["es"] for r in _content(sheet_of(without_him), usual, "superior:away")["reasons"]]
    assert "Marítimo no tendrá a cuatro titulares, entre ellos Titular A (lesión), Titular B (lesión) y Titular C (lesión)." in told


@pytest.mark.parametrize(("price_", "least"), [(None, 1.8), (1.9, None), (None, None)])
def test_a_step_is_told_when_nobody_prices_it_or_the_page_has_no_figure_for_it_any_more(price_: float | None, least: float | None) -> None:
    assert words.step("retirado", "cuota", "precio_corto", price=price_, least=least, lineups=False)[0] == "Retirado: la cuota ya no paga lo justo."


def test_nothing_is_said_when_the_same_players_are_missing_and_only_the_idea_names_others() -> None:
    def three(c: dict[str, Any]) -> None:
        better_away(c)
        c["absences"]["home"]["players"] = [absent(f"Titular {n}", player_id=91 + i, key=True) for i, n in enumerate("ABC")]

    def two(c: dict[str, Any]) -> None:
        three(c)
        c["absences"]["home"]["players"][2] = absent("Titular C", player_id=93)  # he is still out, and no longer a usual starter

    before, after = sheet_of(three), sheet_of(two)
    board = board_of(*result(0.21, 0.24, 0.55, odds=(4.9, 3.8, 1.86)))
    first = next(c for c in choose.decide(reasons.readings(before), before, board, at=AT) if c.idea.name == "superior:away")
    then = choose.decide(reasons.readings(after), after, board, at=AT)
    p = first.price
    assert p is not None and p.least is not None and p.page is not None
    held = store.Held(1, 1, first.idea.name, first.idea.family, "pick", AT, before.kickoff_at, p.market, p.selection, p.line, p.odds, p.least, p.page, "publicado", "pase", AT,
                      reviews.state_of(first.reading, before))
    now_ = next(c.reading for c in then if c.idea.name == "superior:away")
    assert reviews.who_plays(first.reading, before) != reviews.who_plays(now_, after) and reviews.review(held, then, after, board, at=AT) is None


def test_a_pick_the_page_has_no_figure_for_any_more_is_withdrawn_at_the_second_look() -> None:
    """IA-708: «West Brom saca más córners» stood for eleven hours on 1 Jan 2027 with its 68 % of two days before, beside a market sheet with no figure of who takes more corners."""
    sheet, board = sheet_of(better_away), board_of(*result(0.21, 0.24, 0.55, odds=(4.9, 3.8, 1.86)))
    given = choose.decide(reasons.readings(sheet), sheet, board, at=AT)
    first = next(c for c in given if c.idea.name == "superior:away")
    p = first.price
    assert p is not None and p.least is not None and p.page is not None
    held = store.Held(1, 1, first.idea.name, first.idea.family, "pick", AT, sheet.kickoff_at, p.market, p.selection, p.line, p.odds, p.least, p.page, "publicado", "pase", AT,
                      reviews.state_of(first.reading, sheet))
    bare = Board({k: replace(x, page=None, pct=None) for k, x in board.prices.items()})
    then = choose.decide(reasons.readings(sheet), sheet, bare, at=AT)
    assert reviews.review(held, then, sheet, bare, at=AT) is None, "a figure can be between two passes of its model"
    step = reviews.review(replace(held, unsaid=True), then, sheet, bare, at=AT)
    assert step is not None and (step.event, step.moved_by, step.reason) == ("retirado", "dato", "sin_cifra")
    assert words.step(step.event, step.moved_by, step.reason, price=p.odds, least=None, lineups=False) == (
        "Retirado con los datos nuevos: la página ya no da una cifra de esto.", "Withdrawn with the new data: the page no longer gives a figure for it.")
    assert reviews.review(replace(held, unsaid=True), given, sheet, board, at=AT) is None, "it is back"
    assert reviews.review(replace(held, unsaid=True), then, sheet, Board(), at=AT) is None, "nobody prices it: nothing is known of it"
    back = reviews.review(replace(held, event="retirado", moved_by="dato", unsaid=True), given, sheet, board, at=AT)
    assert back is not None and (back.event, back.reason) == ("confirmado", None)


def test_a_side_is_named_once_in_the_sentence_that_leads() -> None:
    def run(c: dict[str, Any]) -> None:
        better_away(c)
        c["form"]["home"] |= {"sequence": "WLDWLL", "ppg": 1.17}
        c["dossier"]["teams"]["home"]["streaks"] = {"unbeaten": 0, "winless": 0}

    lead = _content(sheet_of(run), board_of(*result(0.21, 0.24, 0.55, odds=(4.9, 3.8, 1.86))), "superior:away")["text"][0]
    assert lead["es"].count(AWAY) == 1 and lead["en"].count(AWAY) == 1 and ": they " in lead["en"], lead


@pytest.mark.parametrize(("es", "said"), [
    ("Costa Verde y Inter", "Costa Verde e Inter"), ("uno y Hibernian", "uno e Hibernian"), ("uno y Iago Aspas", "uno y Iago Aspas"), ("uno y hierro", "uno y hierro"),
    ("uno y Iván", "uno e Iván"), ("Haití y Italia", "Haití e Italia"), ("dos y Hapoel", "dos y Hapoel")])
def test_the_and_before_the_sound_of_an_i(es: str, said: str) -> None:
    assert words.linked(es) == said


@pytest.mark.parametrize(("home", "away", "es", "en"), [
    ((8, 10), (7, 10), "en 8 de los últimos 10 partidos de A y en 7 de los de B", "in 8 of the last 10 matches of A and in 7 of those of B"),
    ((10, 10), (10, 10), "en los últimos 10 partidos de A y en los 10 de B", "in all of the last 10 matches of A and in all of those of B"),
    ((2, 10), (0, 10), "en 2 de los últimos 10 partidos de A y en ninguno de los de B", "in only 2 of the last 10 matches of A and in none of those of B"),
    ((8, 10), (6, 8), "en 8 de los últimos 10 partidos de A y en 6 de los últimos 8 de B", "in 8 of the last 10 matches of A and in 6 of the last 8 of B")])
def test_in_how_many_of_the_last_matches(home: tuple[int, int], away: tuple[int, int], es: str, en: str) -> None:
    told = count_words.in_matches((*home, "a"), (*away, "b"), few=away[0] == 0)
    assert (told[0].format(a="A", b="B"), told[1].format(a="A", b="B")) == (es, en)


def _seen(code: str, home: int, away: int) -> Signal:
    return Signal("goals", "closed", "llegada", code, 1, "P:x", None, {"home_team": HOME, "away_team": AWAY, "home": home, "away": away, "home_n": 10, "away_n": 10, "usual": 52})


def test_a_side_in_whose_matches_it_never_happened_goes_second() -> None:
    usual = "cuando lo habitual en esta competencia es 52 de cada 100"
    assert words.clause(_seen("goals_seen", 0, 3))[0] == f"solo hubo tres goles o más en 3 de los últimos 10 partidos de {AWAY} y en ninguno de los de {HOME}, {usual}"
    assert words.clause(_seen("goals_seen", 0, 0))[0] == f"no hubo tres goles en ninguno de los últimos 10 partidos de {HOME} ni de {AWAY}, {usual}"
    assert words.clause(_seen("both_scored", 2, 1))[0] == f"solo marcaron los dos equipos en 2 de los últimos 10 partidos de {HOME} y en 1 de los de {AWAY}, {usual}"


@pytest.mark.parametrize(("note", "es"), [
    (Note("rest", "P:x", "home", {"team": "Estoril", "rival": "Inter", "days": 1, "rival_days": 4}), "Estoril descansó un día e Inter, cuatro días"),
    (Note("next_match", "P:x", "home", {"team": "Estoril", "days": 1, "competition": "Europa League"}), "Estoril vuelve a jugar un día después (Europa League) y puede rotar"),
    (Note("next_match", "P:x", "home", {"team": "Estoril", "days": 3, "competition": "Europa League"}), "Estoril vuelve a jugar tres días después (Europa League) y puede rotar"),
    (Note("ninety", "P:x", None, {}), "solo cuentan los 90 minutos, sin el tiempo extra"),
    (Note("houses_lower", "P:x", None, {"houses_pct": 55}), "las casas le dan menos que nosotros, un 55 %")])
def test_the_words_of_what_can_go_wrong(note: Note, es: str) -> None:
    told = words.note(note)
    assert told[0] == es and "{" not in told[1]


@pytest.mark.parametrize(("names", "says"), [(("Los Angeles FC", AWAY), "En contra: Los Angeles FC "), (("Las Palmas", AWAY), "En contra: Las Palmas ")])
def test_a_name_keeps_its_capital_after_a_colon_and_a_word_does_not(names: tuple[str, str], says: str) -> None:
    def ground(c: dict[str, Any]) -> None:
        better_away(c)
        c["standings"]["home"]["home_record"] = [9, 1, 1]

    board = board_of(*result(0.21, 0.24, 0.55, odds=(4.9, 3.8, 1.86)), price("CARDS_OU", "Over", 4.5, odds=2.0, page=0.55))
    assert next(s["es"] for s in _content(sheet_of(ground, names=names), board, "superior:away")["text"] if s["role"] == "against").startswith(says)
    referee = {"es": "El árbitro, A. Mateu, saca 3 tarjetas por partido.", "params": {"referee": "A. Mateu"}}
    assert answers._lower(referee, "es", sheet_of(names=names)) == "el árbitro, A. Mateu, saca 3 tarjetas por partido"


def test_the_averages_of_a_sentence_are_told_with_the_same_decimals() -> None:
    """IA-702. The chances with two and the rest with one, as the page of the match has them; and the check of the figures takes them for what they are."""
    chances = Signal("result", "home", "estadistica", "chances_ahead", 1, "P:x", "home", {
        "team": HOME, "rival": AWAY, "made": 1.0, "allowed": 0.65, "rival_made": 0.58, "rival_allowed": 1.4, "n": 10, "rival_n": 10})
    told = words.clause(chances)
    assert told[0] == f"{HOME} crea ocasiones para 1,00 goles por partido y concede para 0,65; {AWAY}, para 0,58 y 1,40" and "1.00 goals" in told[1]
    shots = Signal("result", "home", "estadistica", "shots_ahead", 1, "P:x", "home", {
        "team": HOME, "rival": AWAY, "made": 6.0, "allowed": 2.5, "rival_made": 4.25, "rival_allowed": 5.22, "n": 10, "rival_n": 9})
    assert words.clause(shots)[0] == f"{HOME} hace 6,0 tiros al arco por partido y recibe 2,5; {AWAY}, 4,3 y 5,2"
    assert words.clause(Signal("goals", "open", "estadistica", "stands_out", 1, "P:x", "home", {
        "team": HOME, "metric": "goals_for", "end": "most", "value": 2.4, "total": 24, "n": 10, "teams": 18}))[0].endswith("de su tabla: 24 en 10 partidos"), "a count is no average"
    assert words.note(Note("rotation", "P:x", "home", {"team": HOME, "days": 3, "repeated_short": 7.0, "repeated_longer": 8.4}))[0].endswith("repite 7,0 titulares en promedio en vez de 8,4")
    kept = {"reasons": [answers._reason(shots, 0)], "answers": [{"es": [answers._reason(shots, 0)["es"]], "en": [answers._reason(shots, 0)["en"]]}], "text": []}
    assert answers.unbacked(kept) == []
    assert answers.unbacked(kept | {"answers": [{"es": ["Hace 4,4 tiros al arco por partido."], "en": []}]}) == ["4.4"]
    assert "1.0" in set(answers._numbers(1.0)) and "2.95" not in set(answers._numbers(Decimal("2.9"))), "a pick of before is checked as it was told"


def test_every_average_that_is_told_has_its_decimals() -> None:
    """A code whose sentence tells an average and is not in the list would go back to telling «4,4; 4,33»."""
    assert set(words.AVERAGES) <= words.CODES | {"rotation"}
    for code, (_places, keys) in words.AVERAGES.items():
        told = {"stands_out": [w[0] for w in words._STANDS_OUT.values()], "rotation": [words._NOTES["rotation"][0]]}.get(code)
        if told is None:
            s = Signal("result", "more", "estadistica", code, 1, "P:x", "home", {"ground": "home", "metric": "corners", "end": "most"})
            told = [words._BY_CODE[code](s, 0)[0] if code in words._BY_CODE else count_words.CLAUSES[code](s)[0] if code in count_words.CLAUSES else words._FIXED[code][0]]
        assert all(f"{{{k}}}" in " ".join(told) for k in keys), code


def test_a_scorer_of_a_single_match_is_told_with_it() -> None:
    def once(c: dict[str, Any]) -> None:
        better_away(c)
        c["dossier"]["players"]["away"] = [{"id": 7, "name": "Ricardo Horta", "goals": 3, "minutes": 90, "apps": 1}]

    body = _content(sheet_of(once), board_of(*result(0.21, 0.24, 0.55, odds=(4.9, 3.8, 1.86))), "superior:away")
    assert "Que falte Ricardo Horta en Braga: lleva 3 goles en su último partido." in body["answers"][7]["es"]


def test_who_is_new_is_told_by_how_he_is_and_each_side_once() -> None:
    def new(*of: tuple[str, str, str]) -> str:
        told = words.who_is_new([{"player": p, "team": t, "how": h} for p, t, h in of])
        assert told is not None
        return told[0]

    assert new(("A", HOME, "bench"), ("B", AWAY, "bench")) == f"A ({HOME}) y B ({AWAY}) no salen desde el inicio"
    assert new(("A", HOME, "out"), ("Iván", HOME, "out"), ("C", AWAY, "starts")) == f"A e Iván ({HOME}) no juegan y C ({AWAY}) es titular"
    assert words.who_is_new([]) is None
