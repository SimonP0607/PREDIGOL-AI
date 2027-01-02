"""C-19 (IA-635): the pick's own sheet and the pick at the end of the chronicle. The examples UX draws with are made here, by the functions that serve the contract, over
a match of invented clubs (``FBI_WRITE_EXAMPLES=1`` rewrites them); the generic tests (``test_intelligence_contract_*.py``) validate, project and look for leaks."""

from __future__ import annotations

import json
import os
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any, get_args

import pytest

from fbi.api.contracts.intelligence import idea_picks as c19
from fbi.api.contracts.intelligence.base import Freshness, ItemList, Missing
from fbi.api.contracts.intelligence.projection import to_public
from fbi.api.services import idea_picks as service
from fbi.picks.ideas import answers, catalogue, choose, counts, grade, reasons, store, units, words
from fbi.picks.ideas.prices import Board
from fbi.picks.ideas.sheet import Sheet

from .idea_matches import (
    AT,
    KICKOFF,
    absent,
    better_away,
    board_of,
    counted,
    goals,
    met,
    news_item,
    open_match,
    price,
    result,
    sheet_of,
)

EXAMPLES = Path(__file__).resolve().parents[1] / "fixtures" / "contracts" / "intelligence" / "C-19"
NAMES = ("Costa Verde", "Puerto Azul")
NOTHING = Missing(missing_reason="sin_datos")


def invented(c: dict[str, Any]) -> None:
    """The match of the examples: the away side much better, two sides whose matches have goals, somebody missing and something against it."""
    better_away(c)
    open_match(c)
    c["fixture"]["competition"] = "Liga del Litoral"
    c["dossier"]["teams"]["home"]["all"] |= {"xg_for": 1.1, "xg_against": 2.4}
    c["dossier"]["teams"]["away"]["all"] |= {"xg_for": 2.2, "xg_against": 1.2}
    c["dossier"]["players"]["away"] = [{"id": 7, "name": "Iván Ferro", "goals": 7, "minutes": 860, "apps": 10}]
    c["dossier"]["players"]["home"] = [{"id": 9, "name": "Teo Rial", "goals": 4, "minutes": 800, "apps": 10}]
    c["standings"]["away"]["away_record"] = [1, 1, 6]
    c["absences"]["home"]["players"] = [absent("Lucas Prado", first_choice_gk=True, reason="Red Card")]
    c["absences"]["away"]["players"] = [absent("Mario Soto", player_id=31, key=True, doubt=True)]
    c["calendar_notes"]["away"] |= {"trip": {"km": 1210, "neutral": False}}
    c["h2h"] = met((0, 2), (1, 3), (1, 1), (0, 1), (2, 1), (0, 5), (1, 2), (0, 2))


def prices(*, win: float = 1.86, over: float = 1.70) -> Board:
    return board_of(*result(0.21, 0.24, 0.55, odds=(4.9, 3.8, win)), price("DC", "X2", odds=1.2, page=0.79), price("AH", "Away", -1.5, odds=2.94, page=0.31),
                    *goals(0.61, odds=(over, 2.2)), *goals(0.82, 1.5, odds=(1.24, 4.0)), *goals(0.37, 3.5, odds=(2.7, 1.45)), price("BTTS", "Yes", odds=1.75, page=0.56))


NEWS = (news_item("n1", kind="suspension", player="Lucas Prado", es="Lucas Prado cumple un partido de sanción", en="Lucas Prado serves a one-match ban", outlet="Costa Verde"),
        news_item("n2", side="away", kind="doubtful", assertion="doubtful", status="PROBABLE", confirmed_by=None, player="Mario Soto", es="Mario Soto entrenó aparte",
                  en="Mario Soto trained apart", outlet="Diario del Puerto", tier="media"))


def event(name: str, by: str = "pase", *, hours: float = 0, page: float = 0.55, odds: float | None = 1.86, reason: str | None = None, lineups: bool = False,
          new: list[dict[str, str]] | None = None) -> dict[str, Any]:
    return {"at": (AT + timedelta(hours=hours)).isoformat(), "event": name, "moved_by": by, "reason": reason, "page": page, "odds": odds, "lineups": lineups, "new": new,
            "replaced_by": None}


def rows(sheet: Sheet, board: Board, *, life: list[dict[str, Any]] | None = None, first: int = 1_000_000_000_101, **more: Any) -> list[dict[str, Any]]:
    """The rows the service reads of the picks this match gives, as ``PICKS_SQL`` answers them."""
    out = []
    for i, c in enumerate(choose.decide((*reasons.readings(sheet), *counts.readings(sheet)), sheet, board, at=sheet.at)):
        if c.outcome == "sin_pick" or c.price is None:
            continue
        p = c.price
        out.append({
            "id": first + i, "fixture_id": sheet.fixture_id, "idea": c.idea.name, "scope": c.outcome, "band": c.band, "strength": c.strength, "known_at": sheet.at,
            "market_key": p.market, "selection": p.selection, "line": p.line, "p_page": Decimal(str(p.page)), "p_page_at": p.page_at, "p_houses": p.houses, "odds": p.odds,
            "second_odds": p.second, "bookmaker": "Casa Uno", "houses": p.books, "price_at": p.asked_at, "min_odds": p.least,
            "content": json.loads(json.dumps({**answers.content(c, sheet), "stake": units.weigh(c, sheet, board).kept()}).replace("Bet365", "Casa Uno")), "kickoff_at": sheet.kickoff_at, "home_id": 11, "home_name": sheet.home,
            "home_is_national": False, "away_id": 22, "away_name": sheet.away, "competition_id": 3, "competition_name": "Liga del Litoral",
            "competition_country": "Litoral", "competition_flag": None,
            "now_at": sheet.at, "now_page": p.page, "now_odds": p.odds, "now_bookmaker": "Casa Uno", "life": life or [event("publicado", page=float(p.page or 0), odds=float(p.odds))],
            "result": None, "profit_units": None, "settled_at": None, "closing": None, "reg_goals_home": None, "reg_goals_away": None, "grades": None} | more)
    return out


def served(given: list[dict[str, Any]], moment: datetime) -> list[c19.IdeaPickPrivate]:
    return [service.pick(r, moment, [x["id"] for x in given if x is not r]) for r in given]


def match_reading(sheet: Sheet, board: Board) -> c19.MatchReading:
    kept = [store.as_row(c) for c in choose.decide((*reasons.readings(sheet), *counts.readings(sheet)), sheet, board, at=sheet.at)]
    return service.reading_of({"known_at": sheet.at, "ideas": json.loads(json.dumps(kept)), "home_name": sheet.home, "away_name": sheet.away, "home_is_national": False})


def answer(picks: list[c19.IdeaPickPrivate], *, reading: c19.MatchReading | Missing = NOTHING, studied: list[c19.IdeaPickPrivate] | None = None,
           front: list[int] | None = None) -> c19.IdeaPicksPrivate:
    def listed(items: list[c19.IdeaPickPrivate]) -> ItemList[c19.IdeaPickPrivate]:
        return ItemList[c19.IdeaPickPrivate](items=items, missing_reason=None if items else "sin_datos")

    return c19.IdeaPicksPrivate(freshness=Freshness(generated_at=AT + timedelta(minutes=5), stale=False), catalogue="ideas-v1", picks=listed(picks), front=front or [],
                                reading=reading, studied=listed(studied or []))


def before_the_match() -> c19.IdeaPicksPrivate:
    """Two picks of different families, waiting for the line-ups, with something against one of them and a doubt."""
    sheet = sheet_of(invented, news=NEWS, names=NAMES)
    given = served(rows(sheet, prices()), AT + timedelta(minutes=5))
    return answer(given, reading=match_reading(sheet, prices()), front=[p.id for p in sorted(given, key=lambda p: -p.strength)])


def after_the_match() -> c19.IdeaPicksPrivate:
    """The same match once it is over: one confirmed with the line-ups - who was in doubt started - that won, one withdrawn when its price fell; and one over 3,00 kept
    to be studied."""
    sheet = sheet_of(invented, news=NEWS, names=NAMES)
    after, ended = KICKOFF + timedelta(hours=3), {"result": "win", "settled_at": KICKOFF + timedelta(hours=2), "reg_goals_home": 0, "reg_goals_away": 2}
    starts = [{"player": "Mario Soto", "side": "away", "team": NAMES[1], "how": "starts"}]
    confirmed = [event("publicado"), event("confirmado", "alineacion", hours=7, odds=1.80, lineups=True, new=starts)]
    withdrawn = [event("publicado", page=0.61, odds=1.70), event("retirado", "cuota", hours=5, page=0.61, odds=1.58, reason="precio_corto")]
    win, over = rows(sheet, prices())
    match = grade.Played(0, 2, {"home": {"xg": 0.7, "sot": 3.0}, "away": {"xg": 1.9, "sot": 6.0}}, frozenset({7, 9, 31}), frozenset({7, 9}))
    for r in (win, over):
        r["grades"] = [{"speaks": g.speaks, "place": g.place, "code": g.code, "went": g.went, "seen": g.seen} for g in grade.grades(r["content"], match)]
    win |= {"life": confirmed, **ended, "profit_units": Decimal("0.86"), "closing": {"clv": 0.0416}}
    over |= {"life": withdrawn, **ended, "result": "loss", "profit_units": Decimal("-1"), "closing": {"clv": 0.0370}}
    far = board_of(*result(0.42, 0.30, 0.28, odds=(2.3, 3.3, 3.75)))
    studied = rows(sheet, far, first=1_000_000_000_201, life=[event("publicado", page=0.28, odds=3.75)], **ended, profit_units=Decimal("2.75"), closing={"clv": -0.01})
    return answer(served([win, over], after), reading=match_reading(sheet, prices()), studied=[service.pick(r, after) for r in studied])


def no_pick() -> c19.IdeaPicksPrivate:
    """«Lectura clara, sin pick»: the reading holds, and the price already has it."""
    sheet = sheet_of(invented, news=NEWS, names=NAMES)
    return answer([], reading=match_reading(sheet, prices(win=1.72, over=1.55)))


def a_corner() -> c19.IdeaPicksPrivate:
    """A match whose goals and result say nothing and whose corners do: a pick in evaluation, apart, that one house alone prices (IA-636)."""
    def corners(c: dict[str, Any]) -> None:
        c["fixture"]["competition"] = "Liga del Litoral"
        c["count_form"]["counts"] |= {"corners": counted(9.5, (8, 112), (7, 104)), "shots": counted(24.5, (6, 285), (7, 291))}

    sheet = sheet_of(corners, names=NAMES)
    listed = (("Over", 9.5, 1.95, 0.57, 0.53), ("Under", 9.5, 1.8, 0.43, 0.47), ("Over", 8.5, 1.55, 0.70, 0.66), ("Over", 10.5, 2.5, 0.43, 0.39))
    board = board_of(*(price("CORNERS_OU", s, line, odds=o, page=p, houses=h, books=1, state="en_calibracion") for s, line, o, p, h in listed))
    return answer(served(rows(sheet, board), AT + timedelta(minutes=5)), reading=match_reading(sheet, board))


def with_units() -> c19.IdeaPicksPrivate:
    """How much of a unit each pick carries and why (IA-722): one whose price pays less than the houses say, and its side without a man who weighs; and one that four houses price, held
    to half a unit by them and to a quarter by what its competition had out that day already."""
    def one_out(c: dict[str, Any]) -> None:
        invented(c)
        c["absences"] = {"checked": True, "home": {"players": []}, "away": {"players": [absent("Mario Soto", player_id=31, key=True)]}}

    sheet = sheet_of(one_out, names=NAMES)
    board = board_of(*result(0.21, 0.24, 0.55, odds=(4.9, 3.8, 1.86), houses=0.52), price("DC", "X2", odds=1.2, page=0.79), price("AH", "Away", -1.5, odds=2.94, page=0.31),
                     *goals(0.61, odds=(1.7, 2.2), houses=0.58, books=4), *goals(0.82, 1.5, odds=(1.24, 4.0)), *goals(0.37, 3.5, odds=(2.7, 1.45)),
                     price("BTTS", "Yes", odds=1.75, page=0.56))
    given = rows(sheet, board)
    choices = [c for c in choose.decide((*reasons.readings(sheet), *counts.readings(sheet)), sheet, board, at=sheet.at) if c.outcome == "pick"]
    for r, c, room in zip(given, choices, ({"partido": 1.0, "competicion": 0.5, "dia": 6.5}, {"partido": 0.75, "competicion": 0.25, "dia": 6.25}), strict=True):
        r["content"]["stake"] = units.within(units.weigh(c, sheet, board), room).kept()  # type: ignore[arg-type]
    return answer(served(given, AT + timedelta(minutes=5)), reading=match_reading(sheet, board), front=[p.id for p in sorted(served(given, AT), key=lambda p: -p.strength)])


CASES = {"antes_del_partido": before_the_match, "terminado": after_the_match, "sin_pick": no_pick, "corners_en_evaluacion": a_corner, "con_unidades": with_units}


@pytest.mark.parametrize("case", sorted(CASES))
def test_each_example_is_what_the_service_makes(case: str) -> None:
    made = CASES[case]()
    for projection, body in (("private", made), ("public", to_public(made, c19.IdeaPicks))):
        path, data = EXAMPLES / f"{case}.{projection}.json", body.model_dump(mode="json")
        if os.environ.get("FBI_WRITE_EXAMPLES") == "1":
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        assert json.loads(path.read_text(encoding="utf-8")) == data, f"{path.name}: run with FBI_WRITE_EXAMPLES=1"


def test_a_pick_waits_for_the_line_ups_until_somebody_has_looked_at_it_with_them() -> None:
    given = event("publicado")
    assert service.stands([given]) == "a_la_espera"
    assert service.stands([given, event("confirmado", "noticia", hours=1)]) == "a_la_espera"
    assert service.stands([given, event("confirmado", "alineacion", hours=7, lineups=True)]) == "confirmado"
    assert service.stands([event("publicado", lineups=True)]) == "confirmado"
    assert service.stands([given, event("retirado", "cuota", hours=2)]) == "retirado"


def test_the_front_holds_only_what_pays_and_stands() -> None:
    made = before_the_match()
    assert len(made.front) == 2 and next(p.strength for p in made.picks.items if p.id == made.front[0]) == max(p.strength for p in made.picks.items)
    assert after_the_match().front == [] and all(isinstance(p.now, Missing) for p in after_the_match().picks.items)
    with pytest.raises(ValueError, match="not in the answer"):
        answer([], front=[1_000_000_000_999])


def test_what_the_owner_alone_sees_never_leaves_with_the_public_projection() -> None:
    public = json.dumps(to_public(after_the_match(), c19.IdeaPicks).model_dump(mode="json"))
    assert not [k for k in ("studied", "strength", "second_odds", "closing_value_pct", "layers_for", "3.75", "stake", "units") if k in public.replace("profit_units", "")]


def test_the_unit_is_told_as_it_was_given_and_one_of_before_the_rule_says_nothing_of_it() -> None:
    sheet, board = sheet_of(invented, news=NEWS, names=NAMES), prices()
    now_, before = rows(sheet, board), rows(sheet, board, first=1_000_000_000_500)
    for r in before:
        del r["content"]["stake"]
    made = answer(served([*now_, *before], AT + timedelta(minutes=5)))
    kept = {p.id: p.stake for p in made.picks.items}
    assert all(kept[r["id"]] is not None and kept[r["id"]].units == r["content"]["stake"]["units"] for r in now_) and all(kept[r["id"]] is None for r in before)  # type: ignore[union-attr]
    told = made.model_dump(mode="json")["picks"]["items"]
    assert [("stake" in p) for p in told] == [p["id"] < 1_000_000_000_500 for p in told], "absent, and not null"


@pytest.mark.parametrize("wrong", [{"units": None}, {"units": 0.75}, {"units": 1.0}, {"units": 0.25}, {"none": "en_estudio", "none_text": {"es": "x", "en": "y"}}, {"bound_by": "dia"}])
def test_a_unit_that_says_two_things_is_not_an_answer(wrong: dict[str, Any]) -> None:
    good = next(p.stake for p in with_units().picks.items if p.stake is not None and p.stake.bound_by is None).model_dump(mode="json")
    whole = {**good, "units": 0.5, "weighed": 0.5}
    assert c19.Stake.model_validate(whole).units == 0.5
    with pytest.raises(ValueError, match=r"carries a unit|one of the steps"):
        c19.Stake.model_validate({**whole, **wrong})


def test_the_vocabularies_are_the_ones_of_the_code() -> None:
    assert set(get_args(c19.WhyNot)) == set(get_args(catalogue.WhyNot)) == set(words._WHY_NOT)
    assert get_args(c19.Layer) == catalogue.LAYERS and get_args(c19.Question) == answers.QUESTIONS
    assert {i.key for i in catalogue.EVERY} == set(get_args(c19.IdeaKey)) == set(get_args(catalogue.IdeaKey)) and {i.family for i in catalogue.EVERY} == set(get_args(c19.Family))
    assert set(get_args(choose.Condition)) == set(words.CONDITIONS) and set(get_args(c19.Event)) == set(get_args(store.Event)) and get_args(c19.MovedBy) == get_args(store.MovedBy)


@pytest.mark.parametrize(("code", "price_", "es"), [
    ("precio_corto", {"odds": 1.72, "page": 0.55}, "Lectura clara, sin pick: la mejor cuota es 1,72 y lo justo es 1,82."),
    ("cuota_baja", {"odds": 1.21, "page": 0.85}, "Paga 1,21, menos de 1,30: no sale como pick suelto."),
    ("cifra_en_contra", {"odds": 2.4, "page": 0.38}, "La lectura lo dice y nuestra cifra no: 38 %."),
    ("condiciones", {"odds": 2.4, "page": 0.45}, "De 2,20 a 3,00 pedimos más, y le falta un hecho confirmado de este partido y algo en contra que se pueda decir."),
    ("sin_razones", None, "No hay dos razones de distinto tipo a favor.")])
def test_why_there_is_no_pick_is_said_in_words(code: str, price_: dict[str, Any] | None, es: str) -> None:
    told = words.why_not({"why_not": code, "price": price_, "unmet": ["hecho_confirmado", "en_contra_escrito"] if code == "condiciones" else []})
    assert told[0] == es and "{" not in told[1]


def test_a_pick_is_headed_as_its_own_text_names_its_idea() -> None:
    """IA-658: «Bournemouth es superior» was over «La lectura del partido favorece a Bournemouth», and over the 27 % of a match that is only studied."""
    made = after_the_match()
    studied, = made.studied.items
    assert studied.idea.label.es == "el partido favorece a Puerto Azul" and studied.text[0].es.startswith("La lectura del partido favorece a Puerto Azul: ")
    assert [p.idea.label.es for p in made.picks.items] == ["Puerto Azul es superior", "partido con goles"]


def test_a_pick_kept_with_another_name_is_headed_as_its_text_opens() -> None:
    """IA-660: five of the first twelve picks (30 Dec 2026, before IA-649) kept «… es superior» beside a text that opens «La lectura del partido favorece a …»."""
    assert any(es.startswith(service.FAVOURED) for es, _en in answers._LEAD["superior"]), "the opening the service looks for is one the text has"
    row = {"idea": "superior:away", "home_name": "Al-Nassr", "away_name": "Al-Hilal Saudi FC"}
    kept = {"idea": {"name": "superior:away", "es": "Al-Hilal Saudi FC es superior", "en": "Al-Hilal Saudi FC are the better side"},
            "text": [{"role": "idea", "es": "La lectura del partido favorece a Al-Hilal Saudi FC: crea ocasiones para 2,61 goles por partido.", "en": "…"}]}
    headed = service.headed(kept, row)
    assert (headed["es"], headed["en"], headed["name"]) == ("el partido favorece a Al-Hilal Saudi FC", "the match favours Al-Hilal Saudi FC", "superior:away")
    as_it_says = {**kept, "text": [{"role": "idea", "es": "Vemos a Al-Hilal Saudi FC superior: ganó 7 de 9.", "en": "…"}]}
    assert service.headed(as_it_says, row) == kept["idea"], "a text that calls it the better side keeps its name"
    goals = {"idea": {"es": "partido con goles", "en": "a match with goals"}, "text": [{"role": "idea", "es": "La lectura apunta a un partido con goles: …", "en": "…"}]}
    assert service.headed(goals, {"idea": "abierto", "home_name": "A", "away_name": "B"}) == goals["idea"]


@pytest.mark.parametrize(("args", "es"), [
    (("publicado", "pase", None, 1.86, 1.82, False), "Publicado, a la espera de la alineación oficial."),
    (("confirmado", "alineacion", None, 1.80, 1.82, True), "Confirmado con la alineación oficial."),
    (("confirmado", "cuota", None, 1.84, 1.82, False), "Confirmado: vuelve a pagar lo justo, 1,84."),
    (("retirado", "cuota", "precio_corto", 1.70, 1.82, False), "Retirado: la cuota bajó a 1,70 y lo justo es 1,82."),
    (("retirado", "alineacion", "en_contra", 1.90, 1.82, True), "Retirado con la alineación oficial: ya hay tanto en contra como a favor."),
    (("cambiado", "dato", "cifra_en_contra", 1.90, 1.82, False), "Cambiado por otro pick de este partido con los datos nuevos.")])
def test_each_step_of_a_life_is_said_in_words(args: tuple[Any, ...], es: str) -> None:
    kind, by, reason, price_, least, lineups = args
    told = words.step(kind, by, reason, price=price_, least=least, lineups=lineups)
    assert told[0] == es and "{" not in told[1]


def test_an_idea_that_gave_no_pick_is_told_as_what_was_looked_for_and_never_as_so() -> None:
    """IA-651: «Aston Villa es superior» and, two lines down, «Liverpool es superior», under «No hay pick en este partido»."""
    for i in catalogue.IDEAS + catalogue.COUNT_IDEAS:
        es, en = words.sought(i, *NAMES)
        assert es.startswith("que ") and " es superior" not in es and en != words.idea(i, *NAMES)[1], i
    row = {"known_at": AT, "home_name": NAMES[0], "away_name": NAMES[1], "home_is_national": False,
           "ideas": [{"idea": "superior:home", "outcome": "sin_pick", "why_not": "sin_razones", "for": ["a"], "against": []},
                     {"idea": "superior:away", "outcome": "sin_pick", "why_not": "sin_razones", "for": ["b"], "against": []},
                     {"idea": "abierto", "outcome": "pick", "why_not": None, "for": ["a", "b"], "against": []}]}
    told = [(x.idea.label.es, None if x.why_text is None else x.why_text.es) for x in service.reading_of(row).ideas]
    assert told == [("que gane Costa Verde", "No hay dos razones de distinto tipo a favor."), ("que gane Puerto Azul", "No hay dos razones de distinto tipo a favor."),
                    ("partido con goles", None)], "and the one that gave a pick, by its name"
