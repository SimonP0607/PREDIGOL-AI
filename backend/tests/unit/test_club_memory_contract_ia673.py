"""C-21 and C-22 (IA-673): the memory of a club and what it leaves for the chronicle of a match, for the owner alone. The examples UX draws with are made here, by the functions that
serve the contracts, over a league of invented clubs (``FBI_WRITE_EXAMPLES=1`` rewrites them); the generic tests (``test_intelligence_contract_*.py``) validate them."""

from __future__ import annotations

import json
import os
from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, get_args

import pytest
from pydantic import ValidationError

from fbi.api.contracts.intelligence import club_memory as c21
from fbi.api.contracts.intelligence.base import Freshness, ItemList, Missing
from fbi.api.contracts.intelligence.stats_profile import Ref
from fbi.api.services import club_memory as service
from fbi.api.services.aftermath import club_say, say
from fbi.stats import club_lines, club_sheet

from . import club_matches as cm
from .account_matches import KICKOFF, the_account

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "contracts" / "intelligence"
NOW, BEFORE = cm.league(cm.SEASON), cm.league(cm.SEASON - 1)
SHEETS = {club: cm.kept(s) for club, s in club_sheet.sheets(NOW, BEFORE, cm.days(BEFORE, NOW), cm.said(NOW)).items()}
PEOPLE = {cm.STAR: "Lucas Prado"}
MADE = KICKOFF + timedelta(hours=16)
LEAGUE = {"competition_id": 3, "competition": "Liga del Litoral", "country": "Litoral", "flag_url": None, "season": cm.SEASON}


def row(club: int, content: Mapping[str, Any]) -> dict[str, Any]:
    """A sheet as the table gives it."""
    return {**LEAGUE, "version": club_sheet.VERSION, "as_of": KICKOFF, "made_at": MADE, "matches": content["matches"], "content": content, "team": club}


def memory(club: int) -> c21.ClubMemory:
    made = [service.sheet(row(club, SHEETS[club]), cm.CLUBS[club], PEOPLE, cm.CLUBS)] if club in SHEETS else []
    return c21.ClubMemory(freshness=Freshness(generated_at=MADE, stale=False), team=Ref(id=club, name=cm.CLUBS.get(club, "Puerto Nuevo")),
                          sheets=ItemList[c21.ClubSheet](items=made, missing_reason=None if made else "sin_datos"))


def came_from(**given: Any) -> dict[str, Any]:
    """The last match of a side as ``LAST_SQL`` gives it: Costa Verde 2-1 Puerto Azul, whose account is the one of IA-672."""
    return {"fixture_id": 4242, "kickoff_at": KICKOFF, "at_home": True, "home_id": 11, "home": "Costa Verde", "away_id": 22, "away": "Puerto Azul", "competition": "Liga del Litoral", "country": "Litoral", "competition_id": 3, "league": 990,
            "goals_home": 2, "goals_away": 1, "reg_goals_home": 2, "reg_goals_away": 1, "pen_home": None, "pen_away": None, "unexpected": True, "content": the_account(), **given}


def match(home: int, away: int, last: Mapping[int, Mapping[str, Any] | None], sheets: Mapping[int, Mapping[str, Any]] | None = None, met: Mapping[str, Any] | None = None) -> c21.MatchMemory:
    r = {"id": 4300, "kickoff_at": KICKOFF + timedelta(days=6), **LEAGUE, "home_id": home, "home": cm.CLUBS[home], "away_id": away, "away": cm.CLUBS[away]}
    return service.match_memory(r, SHEETS if sheets is None else sheets, last, met, moment=KICKOFF + timedelta(days=5))


AGAIN = KICKOFF + timedelta(days=7)


def met_before(**given: Any) -> dict[str, Any]:
    """The last time Costa Verde and Puerto Azul met, as ``MET_SQL`` gives it."""
    return {k: v for k, v in came_from().items() if k != "at_home"} | {"neutral": False} | given


def again() -> c21.MatchMemory:
    """Puerto Azul gets Costa Verde a week after losing there: the last match of one of them is also the last time the two met; the other has played since."""
    since = came_from(fixture_id=4260, kickoff_at=KICKOFF + timedelta(days=3), at_home=True, home_id=11, home="Costa Verde", away_id=33, away="Bahía Serena", goals_home=0, goals_away=0, reg_goals_home=0,
                      reg_goals_away=0, unexpected=None, content=None)
    return match(22, 11, {22: came_from(at_home=False), 11: since}, met=met_before())


def with_memory() -> c21.MatchMemory:
    """Costa Verde comes from the match of IA-672, that nobody expected; its rival, from one of the cup without an account."""
    bare = came_from(fixture_id=4250, kickoff_at=KICKOFF - timedelta(days=1), at_home=False, home_id=77, home="Isla Mayor", away_id=44, away="Villa Marejada", goals_home=0, goals_away=3,
                     reg_goals_home=0, reg_goals_away=3, unexpected=None, content=None, competition="Copa del Mar", competition_id=8)
    return match(44, 11, {11: came_from(), 44: bare})


CASES = {("C-21", "con_tendencias"): lambda: memory(11), ("C-21", "tecnico_nuevo"): lambda: memory(22), ("C-21", "sin_hojas"): lambda: memory(500),
         ("C-22", "con_memoria"): with_memory, ("C-22", "se_vuelven_a_ver"): again, ("C-22", "sin_memoria"): lambda: match(66, 88, {}, {})}


@pytest.mark.parametrize(("contract", "case"), sorted(CASES))
def test_each_example_is_what_the_service_makes(contract: str, case: str) -> None:
    path, data = FIXTURES / contract / f"{case}.private.json", CASES[(contract, case)]().model_dump(mode="json")
    if os.environ.get("FBI_WRITE_EXAMPLES") == "1":
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    assert json.loads(path.read_text(encoding="utf-8")) == data, f"{path.name}: run with FBI_WRITE_EXAMPLES=1"


def texts(x: Any, language: str) -> list[str]:
    if isinstance(x, dict):
        return [x[language]] if set(x) == {"es", "en"} else [t for v in x.values() for t in texts(v, language)]
    return [t for v in x for t in texts(v, language)] if isinstance(x, list) else []


# ── his rules ─────────────────────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(("won", "drawn", "lost", "es", "en"), [
    (6, 4, 2, "ganó 6, empató 4 y perdió 2", "won 6, drew 4 and lost 2"), (0, 2, 3, "no ganó, empató 2 y perdió 3", "won none, drew 2 and lost 3"),
    (3, 2, 0, "ganó 3, empató 2 y no perdió", "won 3, drew 2 and lost none"), (4, 0, 4, "ganó 4 y perdió 4", "won 4 and lost 4"), (5, 0, 0, "ganó los 5", "won all 5"),
    (0, 0, 1, "perdió el único que jugó", "lost the only one"), (0, 3, 0, "empató los 3", "drew all 3")])
def test_a_record_is_told_as_it_is_said(won: int, drawn: int, lost: int, es: str, en: str) -> None:
    told = club_say.against("alto", {"won": won, "drawn": drawn, "lost": lost})
    assert told == (f"Contra los equipos del tercio alto de la tabla, donde está su rival, {es}.", f"Against the sides of the top third of the table, where their rivals are, they {en}.")


@pytest.mark.parametrize(("k", "starts"), [(14, "En sus 14 partidos hubo"), (0, "En ninguno de sus 14 partidos hubo"), (1, "En 1 de sus 14 partidos hubo")])
def test_a_count_of_all_or_of_none_says_so(k: int, starts: str) -> None:
    assert club_say.counted("over_3_5", None, k, 14, 0.32)[0] == f"{starts} más de 3,5 goles; en su liga, en 32 de cada 100."


def test_no_sentence_says_why_and_a_short_run_is_never_a_tendency() -> None:
    """Rules one and six: no text gives a cause, and the word is only on the lines that were proved."""
    for club in cm.CLUBS:
        answer = memory(club).model_dump(mode="json")
        for language in ("es", "en"):
            assert not [t for t in texts(answer, language) if say.causal(t)]
        for b in answer["sheets"]["items"][0]["blocks"]:
            for r in b["lines"]["items"]:
                assert (r["tag"] == "tendencia") is (r["proven"] is not None) and (r["proven"] is None or r["code"] in ("chances", "allowed"))
    said = with_memory()
    for side in (said.home, said.away):
        assert not [s.text for s in side.sentences.items if say.causal(s.text.es) or say.causal(s.text.en)]
        assert not [s for s in side.sentences.items if s.kind != "tendencia" and "tendencia" in s.text.es.lower()]


def test_every_line_with_a_usual_has_its_sample_and_its_word() -> None:
    for club in cm.CLUBS:
        for b in memory(club).sheets.items[0].blocks:
            for r in b.lines.items:
                if not isinstance(r.usual, Missing):
                    assert r.tag is not None and r.sample >= 0, (club, b.key, r.code)
                if r.tag == "tendencia":
                    assert r.sample >= 1 and r.proven is not None


def test_a_line_cannot_be_called_a_tendency_without_its_proof() -> None:
    one = next(r for b in memory(11).sheets.items[0].blocks for r in b.lines.items if r.tag == "tendencia")
    with pytest.raises(ValidationError, match="proved to go on"):
        c21.MemoryLine.model_validate(one.model_dump() | {"proven": None})
    with pytest.raises(ValidationError, match="proved to go on"):
        c21.MemoryLine.model_validate(one.model_dump() | {"tag": "indicio"})


# ── the sheet in words ────────────────────────────────────────────────────────────────────────────

def lines(club: int, block: str) -> dict[str, tuple[str, str | None, int, str | None]]:
    b = next(b for b in memory(club).sheets.items[0].blocks if b.key == block)
    return {r.code: (r.told.es, None if isinstance(r.usual, Missing) else r.usual.es, r.sample, None if r.tag_text is None else r.tag_text.es) for r in b.lines.items}


def test_the_eight_blocks_come_in_their_order_and_with_their_words() -> None:
    (sheet,) = memory(11).sheets.items
    assert [b.key for b in sheet.blocks] == list(get_args(c21.BlockKey)) == list(club_say.BLOCKS) and sheet.record.es == "Ganó 10, empató 5 y perdió 3: 1,94 puntos por partido."
    assert lines(11, "ataque_defensa")["chances"] == ("Crea ocasiones para 1,90 goles por partido.", "En su liga, para 1,44.", 18, "Tendencia")
    assert lines(11, "mercados")["corners_high"][1:] == ("En su liga, 47 de cada 100.", 18, "Lo normal")
    assert lines(11, "ausencias") == {"sin_1101": ("Ganó 2, empató 6 y no perdió: 1,50 puntos por partido. Con él: ganó 18, empató 4 y perdió 6: 2,07 puntos por partido.", None, 8,
                                                   "Sin diferencia clara")}
    assert next(b.note.es for b in sheet.blocks if b.key == "ausencias" and b.note) == (
        "Cuenta esta temporada y la anterior. Otros 10 titulares habituales han faltado muy pocas veces para contarlo.")
    assert lines(11, "lo_esperado")["lo_mas_probable"][0] == "Se dio en 10 de 18 partidos."


def test_a_new_coach_says_since_when_and_what_there_was_before_him() -> None:
    (sheet,) = memory(22).sheets.items
    assert sheet.before.counts is False and sheet.before.text is not None and "cambió de técnico" in sheet.before.text.es
    coach = next(b for b in sheet.blocks if b.key == "tecnico")
    assert [(r.code, r.label.es) for r in coach.lines.items] == [("con_el", "Con Olmo Rivas, desde el 3 oct 2026 en esta competición"), ("antes", "Antes de él")]
    assert coach.note is not None and coach.note.es == "Aquí cuenta también la temporada anterior.", "the sheet has just said that it does not count in the rest"
    alone = service.sheet(row(22, {**SHEETS[22], "tecnico": {**SHEETS[22]["tecnico"], "old": 0}}), "Puerto Azul", {}, cm.CLUBS)
    assert next(b.note for b in alone.blocks if b.key == "tecnico") is None


@pytest.mark.parametrize(("won", "drawn", "lost", "told"), [
    (1, 0, 1, "1,50 puntos"), (4, 1, 3, "1,63 puntos"), (1, 1, 1, "1,33 puntos"), (2, 0, 0, "3 puntos"), (1, 0, 2, "1 punto"), (0, 0, 2, "0 puntos")])
def test_points_are_told_with_the_decimals_of_their_column(won: int, drawn: int, lost: int, told: str) -> None:
    assert club_say.record({"n": won + drawn + lost, "won": won, "drawn": drawn, "lost": lost})[0].endswith(f": {told} por partido.")


def test_a_match_nobody_expected_says_what_it_was_given_to() -> None:
    told = {"market": "1X2", "selection": "Draw"}, {"market": "OU", "selection": "Under"}, {"market": "1X2", "selection": "Away"}, {"market": "BTTS", "selection": "No"}
    rows = [{"match": i, "rival": 22, "day": 20_800.0, "score": (1, 1), "home": True, "p": 0.19, **r} for i, r in enumerate(told)]
    said = service._expected({"n": 1, "happened": 0, "favourite": {"n": 0, "won": 0, "drawn": 0, "lost": 0, "p": None}, "unexpected": rows}, cm.CLUBS, "Costa Verde")[1:]
    assert [r.told.es for r in said] == [f"Terminó 1-1 en casa. La página le daba un 19 % {to}." for to in (
        "al empate", "a menos de 2,5 goles", "a que ganara Puerto Azul", "a que no marcaran los dos")]
    assert said[0].told.en == "It ended 1-1 at home. The page gave the draw 19%."


def test_the_stretches_of_five_are_announced() -> None:
    (sheet,) = memory(11).sheets.items
    b = next(b for b in sheet.blocks if b.key == "ataque_defensa")
    assert b.note is not None and b.note.es == "Primero, todos sus partidos; después, de cinco en cinco." and any(r.code.startswith("tramo_") for r in b.lines.items)


def test_the_memory_of_a_club_is_of_what_it_plays_now() -> None:
    """IA-709: on 1 Jan 2027 Málaga's began with its 46 matches of the second division of the season before, and not with the league it plays."""
    def kept(competition: int, as_of: datetime, matches: int) -> dict[str, Any]:
        return {"competition_id": competition, "as_of": as_of, "matches": matches}

    league, cup, before = kept(3, KICKOFF, 18), kept(8, KICKOFF - timedelta(days=60), 4), kept(5, KICKOFF - timedelta(days=185), 46)
    assert service.in_play([before, cup, league]) == [league, cup]
    assert service.in_play([before]) == [before], "out of season, the one that ended"
    assert service.in_play([]) == []


def test_a_kept_line_without_a_match_of_this_season_is_called_nothing() -> None:
    """IA-709: what was kept before the rule is read with it, and the match of a club whose league gives no chances this season can be told."""
    kept = SHEETS[11]
    attack = {**kept["ataque_defensa"], "chances": {**kept["ataque_defensa"]["chances"], "value": None, "n": 0}}
    none_yet = {"n": 0, "won": 0, "drawn": 0, "lost": 0, "points": None, "scored": None, "conceded": None, "tag": "indicio"}
    content = {**kept, "ataque_defensa": attack, "condiciones": [{**kept["condiciones"][0], **none_yet}]}
    assert [s.text.es for s in service.sentences(content, None, None) if s.kind == "tendencia"] == ["Concede menos ocasiones de lo normal en su liga: dan para 1,04 goles por partido, contra 1,44."]
    blocks = {b.key: b.lines.items for b in service.sheet(row(11, content), "Costa Verde", {}, cm.CLUBS).blocks}
    assert [(r.told.es, r.sample, r.tag) for r in blocks["condiciones"]] == [("Ningún partido todavía.", 0, "sin_muestra")]
    assert "chances" not in {r.code for r in blocks["ataque_defensa"]}, "and the chances nobody gives are not told"


def test_a_day_is_the_one_of_the_owner() -> None:
    """A match that kicks off at 00:30 in London was played the day before in Colombia."""
    assert club_say.day(datetime(2026, 12, 30, 0, 30, tzinfo=UTC).timestamp() / 86400) == ("29 dic 2026", "29 Dec 2026")


def test_one_match_is_not_told_as_many() -> None:
    assert club_say.times(1, 1)[0] == "En el único partido medido." and club_say.times(0, 1)[1] == "Not in the only match measured."
    alone = {"n": 1, "happened": 0, "favourite": {"n": 0, "won": 0, "drawn": 0, "lost": 0, "p": None}}
    assert club_say.expected(alone)[0][1][0] == "No se dio en el único partido medido." and len(club_say.expected(alone)) == 1
    assert (club_say.times(7, 7)[0], club_say.times(0, 5)[0], club_say.times(3, 5)[0]) == ("En los 7 partidos.", "En ninguno de 5 partidos.", "En 3 de 5 partidos.")
    likely, favourite = club_say.expected({"n": 4, "happened": 4, "favourite": {"n": 1, "won": 1, "drawn": 0, "lost": 0, "p": 0.71}})
    assert (likely[1][0], favourite[1][0]) == ("Se dio en los 4 partidos.", "Ganó el único que jugó. La página le daba un 71 %.")
    one = {"n": 1, "since": 20743.8, "until": 20743.8, "won": 1, "drawn": 0, "lost": 0, "points": 3.0, "chances": None, "allowed": None}
    assert club_say.stretch(one)[0] == club_say.day(20743.8), "a single match has a single day"


def absences(people: Mapping[int, str], **given: Any) -> c21.MemoryBlock:
    content = {**SHEETS[11], "ausencias": {**SHEETS[11]["ausencias"], "old": 0, **given}}
    return next(b for b in service.sheet(row(11, content), "Costa Verde", people, cm.CLUBS).blocks if b.key == "ausencias")


def test_a_cup_has_no_table_and_no_tendency() -> None:
    """The study was made in leagues: in a cup a line is told and never called a tendency."""
    cup = cm.kept(club_sheet.sheets(NOW, BEFORE, cm.days(BEFORE, NOW), {}, clubs=[11], table=False)[11])
    sheet = service.sheet(row(11, cup), "Costa Verde", PEOPLE, cm.CLUBS)
    rivals = sheet.blocks[0]
    assert rivals.lines.items == [] and rivals.note is not None and rivals.note.es == "En esta competición no hay una tabla de todos contra todos."
    assert {r.tag for b in sheet.blocks for r in b.lines.items if r.code in ("chances", "allowed")} == {"indicio"} and not [r for b in sheet.blocks for r in b.lines.items if r.proven]
    told = service.sentences(cup, None, "bajo")
    assert not [s for s in told if s.kind == "tendencia" or "tercio" in s.text.es]
    said = [r.usual for b in sheet.blocks for r in b.lines.items if not isinstance(r.usual, Missing)] + [s.text for s in told]
    assert said and not [w for w in said if "su liga" in w.es or "their league" in w.en], "the usual of a cup is the one of the cup"
    assert any(w.es.startswith("En esta competición, ") for w in said)


@pytest.mark.parametrize(("few", "text"), [(0, None), (1, "Otro titular habitual ha faltado muy pocas veces para contarlo."),
                                           (3, "Otros 3 titulares habituales han faltado muy pocas veces para contarlo.")])
def test_the_regulars_who_hardly_missed_are_told_by_how_many(few: int, text: str | None) -> None:
    note = absences(PEOPLE, few=few).note
    assert (None if note is None else note.es) == text


def test_a_man_keeps_the_name_of_the_line_up_and_one_nobody_can_name_is_not_a_dash() -> None:
    man = SHEETS[11]["ausencias"]["men"][0]
    assert absences({}, men=[{**man, "name": "L. Prado"}]).lines.items[0].label.es == "Sin L. Prado"
    bare = absences({}, men=[{**man, "name": None}], few=1)
    assert bare.lines.items == [] and bare.note is not None and bare.note.es.startswith("Otros 2 titulares habituales")


def test_a_club_without_line_ups_says_so() -> None:
    block = absences({}, line_ups=3, men=[], few=0)
    assert block.lines.missing_reason == "sin_datos" and block.note is not None and block.note.es.startswith("No hay alineaciones suficientes")


# ── what goes to the chronicle ────────────────────────────────────────────────────────────────────

def test_the_chronicle_gets_the_last_match_the_tendencies_and_the_counts() -> None:
    said = with_memory()
    assert [s.kind for s in said.away.sentences.items] == ["ultimo_partido", "tendencia", "tendencia", "conteo"]
    first = said.away.sentences.items[0].text.es
    assert first.startswith("Viene de ganarle 2-1 a Puerto Azul, en casa.") and "tiempo." in first
    assert said.away.sentences.items[1].text.es == "Crea más ocasiones de lo normal en su liga: dan para 1,90 goles por partido, contra 1,44."
    assert said.away.sentences.items[2].text.es == "Concede menos ocasiones de lo normal en su liga: dan para 1,04 goles por partido, contra 1,44."
    assert said.home.sentences.items[0].text.es == "Viene de ganarle 3-0 a Isla Mayor, fuera (Copa del Mar)." and isinstance(said.home.last, c21.LastMatch) and isinstance(said.home.last.unexpected, Missing)
    assert next(s.text.es for s in said.home.sentences.items if s.kind == "conteo") == "En 10 de sus 18 partidos hubo más de 3,5 goles; en su liga, en 34 de cada 100."


def test_only_two_markets_are_told_and_never_the_same_thing_twice() -> None:
    def market(key: str, times: int, usual: float, tag: str = "indicio") -> dict[str, Any]:
        return {"key": key, "times": times, "n": 20, "usual": usual, "over": 10.0, "tag": tag}

    content = {**SHEETS[44], "rivales": [], "ataque_defensa": SHEETS[44]["ataque_defensa"],
               "mercados": [market("over_1_5", 19, 0.75), market("over_2_5", 17, 0.5), market("over_3_5", 11, 0.3), market("both_score", 15, 0.5), market("corners_high", 3, 0.5),
                            market("cards_high", 20, 0.5, "normal")]}
    told = [s.text.es for s in service.sentences(content, None, None)]
    assert told == ["En 17 de sus 20 partidos hubo más de 2,5 goles; en su liga, en 50 de cada 100.", "En 3 de sus 20 partidos hubo más de 10 córners; en su liga, en 50 de cada 100."]


def test_against_the_third_its_rival_stands_in() -> None:
    place = service.thirds(SHEETS)
    assert sorted(place.values()) == ["alto"] * 3 + ["bajo"] * 3 + ["medio"] * 4 and place[11] == "alto" and place[99] == "bajo"
    assert {c: place[c] for c in place} == {c: ("alto", "medio", "bajo")[t] for c, t in club_lines.table(_season_sides()).items()}, "the same table the lines were measured with"
    told = [s.text.es for s in service.sentences(SHEETS[11], None, "bajo")]
    assert told[-1] == "Contra los equipos del tercio bajo de la tabla, donde está su rival, ganó 4, empató 2 y no perdió."
    few = {**SHEETS[11], "rivales": [{**r, "n": 2} for r in SHEETS[11]["rivales"]]}
    assert not [s for s in service.sentences(few, None, "bajo") if "tercio" in s.text.es]


def _season_sides() -> club_lines.Sides:
    from fbi.stats import club_history as history

    return history.season(NOW, cm.days(BEFORE, NOW)).sides


@pytest.mark.parametrize(("given", "es", "en"), [
    ({}, "Viene de ganarle 2-1 a Faro, en casa.", "They come from a 2-1 win at home against Faro."),
    ({"own": 0, "theirs": 0, "at_home": False}, "Viene de empatar 0-0 con Faro, fuera.", "They come from a 0-0 draw away with Faro."),
    ({"own": 1, "theirs": 1, "shootout": (4, 2)}, "Viene de empatar 1-1 con Faro, en casa, y ganó 4-2 en los penaltis.", "They come from a 1-1 draw at home with Faro, and won 4-2 on penalties."),
    ({"own": 1, "theirs": 2, "extra": True}, "Viene de perder 1-2 con Faro, en casa, en el tiempo extra.", "They come from a 1-2 defeat at home against Faro, in extra time."),
    ({"favourite": True, "p": 0.614}, "Viene de ganarle 2-1 a Faro, en casa. Era favorito, con 61 %.", "They come from a 2-1 win at home against Faro. They were the favourites, at 61%."),
    ({"favourite": False, "p": 0.7}, "Viene de ganarle 2-1 a Faro, en casa. El favorito era su rival, con 70 %.",
     "They come from a 2-1 win at home against Faro. Their rivals were the favourites, at 70%."),
    ({"p": 0.41}, "Viene de ganarle 2-1 a Faro, en casa. La página no veía un favorito claro.", "They come from a 2-1 win at home against Faro. The page saw no clear favourite."),
    ({"shots": 1.0, "on_target": 0.0}, "Viene de ganarle 2-1 a Faro, en casa. Tiró una vez, ninguna al arco.", "They come from a 2-1 win at home against Faro. They had one shot, none on target."),
    ({"shots": 14.0, "on_target": 5.0, "ball": 58.0}, "Viene de ganarle 2-1 a Faro, en casa. Tiró 14 veces, 5 al arco, y tuvo la pelota el 58 % del tiempo.",
     "They come from a 2-1 win at home against Faro. They had 14 shots, 5 on target, and had the ball 58% of the time."),
])
def test_the_last_match_is_told_as_facts(given: dict[str, Any], es: str, en: str) -> None:
    usual: dict[str, Any] = {"own": 2, "theirs": 1, "rival": "Faro", "at_home": True, "of": None, "extra": False, "shootout": None, "favourite": None, "p": None, "shots": None, "on_target": None, "ball": None}
    assert club_say.last_match(**{**usual, **given}) == (es, en) and not say.causal(es) and not say.causal(en)


def test_the_shoot_out_and_the_score_are_told_from_its_side() -> None:
    away = came_from(at_home=False, goals_home=2, goals_away=2, reg_goals_home=1, reg_goals_away=1, pen_home=3, pen_away=5, content=None, unexpected=None)
    assert service.last_match(away)[0] == "Viene de empatar 2-2 con Costa Verde, fuera, y ganó 5-3 en los penaltis."
    friendly = came_from(league=10, competition="Friendlies", competition_id=1, content=None, unexpected=None)
    assert service.last_match(friendly) == ("Viene de ganarle 2-1 a Puerto Azul, en casa (amistoso).", "They come from a 2-1 win at home against Puerto Azul (friendly).")
    late = came_from(at_home=False, goals_home=1, goals_away=2, reg_goals_home=1, reg_goals_away=1, content=None, unexpected=None)
    assert service.last_match(late)[0] == "Viene de ganarle 2-1 a Costa Verde, fuera, en el tiempo extra."


# ── the last time the two met (IA-705) ────────────────────────────────────────────────────────────

def test_the_last_time_they_met_is_told_once_with_what_the_page_saw_and_what_was_seen() -> None:
    told = again()
    assert isinstance(told.between, c21.Meeting) and (told.between.home.name, told.between.home_goals, told.between.away_goals) == ("Costa Verde", 2, 1) and told.between.unexpected is True
    assert [s.es for s in told.between.sentences] == [
        "Se enfrentaron el 28 de diciembre, en casa de Costa Verde, que ganó 2-1.", "La página veía favorito a Puerto Azul, con 61 %.",
        "Fue un partido inesperado: la página le daba un 17 % a que ganara Costa Verde.", "Las ocasiones de Costa Verde daban para 0,90 goles y las de Puerto Azul, para 2,10."]
    assert isinstance(told.home.last, c21.LastMatch) and told.home.last.fixture_id == told.between.fixture_id
    assert not [s for s in told.home.sentences.items if s.kind == "ultimo_partido"], "what the two did is told once"
    assert told.away.sentences.items[0].text.es.startswith("Viene de empatar 0-0 con Bahía Serena"), "the other side has played since, and that is told"
    assert not [s for s in told.between.sentences if say.causal(s.es) or say.causal(s.en)]
    assert with_memory().between is None


def test_without_an_account_there_is_only_how_it_ended() -> None:
    bare = service.meeting(met_before(content=None, unexpected=None), 3, before=AGAIN)
    assert [s.es for s in bare.sentences] == ["Se enfrentaron el 28 de diciembre, en casa de Costa Verde, que ganó 2-1."] and isinstance(bare.unexpected, Missing)
    figures = service.meeting(met_before(content=None, unexpected=None, xg_home=0.9, xg_away=2.1, on_target_home=3, on_target_away=5), 3, before=AGAIN)
    assert [s.es for s in figures.sentences][1:] == ["Las ocasiones de Costa Verde daban para 0,90 goles y las de Puerto Azul, para 2,10."], "a meeting of before the accounts has its figures too"
    shots = service.meeting(met_before(content=None, unexpected=None, xg_home=None, xg_away=None, on_target_home=3, on_target_away=1), 3, before=AGAIN)
    assert [s.es for s in shots.sentences][1:] == ["Costa Verde tiró 3 veces al arco y Puerto Azul tiró una vez al arco."]
    unsaid = service.meeting(met_before(content={**the_account(), "surprise": None}, unexpected=None), 3, before=AGAIN)
    assert [s.es[:12] for s in unsaid.sentences] == ["Se enfrentar", "Las ocasione"], "nothing had been said before it"
    cup = service.meeting(met_before(content=None, unexpected=None, competition="Copa del Mar", competition_id=8, neutral=True), 3, before=AGAIN)
    assert cup.sentences[0].es == "Se enfrentaron el 28 de diciembre y ganó Costa Verde 2-1 (Copa del Mar)."


@pytest.mark.parametrize(("name", "country", "es", "en"), [
    ("League Cup", "England", "EFL Cup", "EFL Cup"), ("FA Cup", "Scotland", "Copa de Escocia", "Scottish Cup"), ("UEFA Europa Conference League", "World", "UEFA Conference League", "UEFA Conference League"),
    ("Copa del Rey", "Spain", "Copa del Rey", "Copa del Rey")])
def test_another_competition_is_called_by_the_name_the_page_gives_it(name: str, country: str, es: str, en: str) -> None:
    of = {"competition": name, "country": country, "competition_id": 8, "content": None, "unexpected": None}
    cup = service.meeting(met_before(**of), 3, before=AGAIN).sentences[0]
    assert cup.es.endswith(f" ({es}).") and cup.en.endswith(f" ({en}).")
    came = service.last_match(came_from(**of), 3)
    assert came[0].endswith(f" ({es}).") and came[1].endswith(f" ({en}).")


@pytest.mark.parametrize(("given", "es", "en"), [
    ({}, "Se enfrentaron el 12 de noviembre, en casa de Faro, y ganó Ancla 2-1.", "They met on 12 November, at the ground of Faro, and Ancla won 2-1."),
    ({"goals": (3, 0)}, "Se enfrentaron el 12 de noviembre, en casa de Faro, que ganó 3-0.", "They met on 12 November, at the ground of Faro, who won 3-0."),
    ({"goals": (1, 1), "shootout": (3, 4)}, "Se enfrentaron el 12 de noviembre, en casa de Faro, y empataron 1-1; en los penaltis ganó Ancla 4-3.",
     "They met on 12 November, at the ground of Faro, and drew 1-1; Ancla won 4-3 on penalties."),
    ({"extra": True, "of": ("amistoso", "friendly"), "neutral": True}, "Se enfrentaron el 12 de noviembre y ganó Ancla 2-1 en el tiempo extra (amistoso).",
     "They met on 12 November and Ancla won 2-1 in extra time (friendly)."),
    ({"before": datetime(2027, 1, 20, 20, tzinfo=UTC)}, "Se enfrentaron el 12 de noviembre, en casa de Faro, y ganó Ancla 2-1.", "They met on 12 November, at the ground of Faro, and Ancla won 2-1."),
    ({"before": datetime(2027, 11, 2, 20, tzinfo=UTC)}, "Se enfrentaron el 12 de noviembre de 2026, en casa de Faro, y ganó Ancla 2-1.",
     "They met on 12 November 2026, at the ground of Faro, and Ancla won 2-1."),
    ({"on": datetime(2026, 1, 12, 20, tzinfo=UTC)}, "Se enfrentaron el 12 de enero, en casa de Faro, y ganó Ancla 2-1.", "They met on 12 January, at the ground of Faro, and Ancla won 2-1."),
])
def test_how_the_two_met_is_told_as_facts(given: dict[str, Any], es: str, en: str) -> None:
    usual: dict[str, Any] = {"home": "Faro", "away": "Ancla", "goals": (1, 2), "on": datetime(2026, 11, 13, 1, tzinfo=UTC), "before": datetime(2026, 12, 20, 20, tzinfo=UTC), "neutral": False,
                             "of": None, "extra": False, "shootout": None}
    assert club_say.met(**{**usual, **given}) == (es, en), "the day is the one of the owner's own calendar"


def test_a_side_without_memory_says_nothing() -> None:
    bare = match(66, 88, {}, {})
    assert bare.home.sentences.missing_reason == "sin_datos" and isinstance(bare.home.last, Missing) and bare.away.sentences.items == []
