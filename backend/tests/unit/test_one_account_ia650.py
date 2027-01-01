"""«Un solo relato» (IA-650), the pure part: what is the same and what is not, how a difference is told, and what the owner reads of it."""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace
from typing import Any

import pytest

from fbi.ai.absence_word import Known
from fbi.api.audits import one_account as oa
from fbi.api.audits.one_account import (
    Difference,
    Said,
    compared,
    of_forecast,
    of_ideas,
    of_pick,
    of_reading,
    of_tabs,
    tenths,
    told,
)
from fbi.api.contracts.intelligence.base import Missing
from fbi.narrative.job import _times
from fbi.notify import coherence, service

AT = datetime(2026, 12, 30, 19, 0, tzinfo=UTC)
SPACE = "\u00a0"
RESULT = ".".join(("result_1x2", "FT", "match"))
"""The market of the result, as the catalogue of prices calls it."""


def apart(*said: Said) -> list[tuple[str, str, str]]:
    return [(d.what, d.a.part, d.b.part) for d in compared(7, said)[1]]


def test_two_parts_that_say_the_same_are_counted_and_the_ones_that_do_not_are_told_once() -> None:
    said = [Said("place", "home", "analisis", 5), Said("place", "home", "tabla", 5), Said("place", "home", "pick", 6),
            Said("place", "away", "analisis", 2), Said("place", "away", "tabla", 2), Said("met", "4", "partidos", (1, 0, 3))]
    checked, found = compared(7, said)
    assert checked == {"place": 2}, "of what only one part speaks there is nothing to compare"
    assert [(d.match, d.of, d.a.part, d.a.value, d.b.part, d.b.value) for d in found] == [(7, "home", "analisis", 5, "pick", 6)]
    assert found[0].key == "7:place:home:analisis:pick"


@pytest.mark.parametrize(("what", "a", "b", "same"), [
    ("pct", 0.70, 0.704, True), ("pct", 0.70, 0.71, False), ("houses", 0.61, 0.63, True), ("houses", 0.61, 0.64, False), ("chances", (1.8, 0.9), (1.81, 0.9), True),
    ("chances", (1.8, 0.9), (1.8, 1.0), False), ("odds", "2.10", Decimal("2.1"), True), ("odds", "2.10", "2.12", False), ("tenths", (0.46, 0.485), 0.47, True),
    ("tenths", (0.46, 0.485), 0.52, False), ("tenths", 0.47, (0.46, 0.485), True), ("man", "out", "plays", False), ("form", "WWDLWW", "WWDLWW", True)])
def test_what_is_the_same_depends_on_what_it_is(what: str, a: Any, b: Any, same: bool) -> None:
    assert apart(Said(what, "x", "analisis", a), Said(what, "x", "pick", b)) == ([] if same else [(what, "analisis", "pick")])


@pytest.mark.parametrize("p", [n / 1000 for n in range(180, 990, 7)])
def test_the_tenths_of_the_chronicle_are_read_back_from_its_own_words(p: float) -> None:
    """Whatever the chronicle writes of a probability is read as a stretch that holds it: a change of its words without a change here would be seen at once."""
    sentence = f"La victoria de Rangers se da {_times(p)[0]}."
    between = tenths(sentence)
    assert between is not None, sentence
    assert between[0] - 0.015 <= p <= between[1] + 0.015, (sentence, between)


def test_a_sentence_with_no_tenths_or_with_two_says_nothing() -> None:
    assert tenths("Se esperan pocos goles.") is None
    assert tenths("Gana casi 7 de cada 10 veces y empata unas 2 de cada 10 veces.") is None


def pick(**more: Any) -> dict[str, Any]:
    gap = {"code": "table_gap", "side": "away", "who": [], "params": {"rank": 5, "points": 28, "team": "Falkirk", "rival_rank": 12, "rival_points": 12, "rival": "Kilmarnock"}}
    out = {"code": "absent", "side": "away", "who": [11, 12], "params": {"team": "Falkirk", "players": [{"name": "B. Spencer"}, {"name": "R. Strain"}]}}
    form = {"code": "form_good", "side": "home", "who": [], "params": {"n": 6, "points": 13, "team": "Kilmarnock"}}
    base = {"pick_id": 1_000_000_000_000, "step": {"event": "publicado", "lineups": False}, "market_key": "1X2", "selection": "Home", "line": Decimal(0), "looked": True, "now_page": Decimal("0.47"), "now_houses": Decimal("0.44"), "now_odds": Decimal("2.17"),
            "now_bookmaker": "Dafabet", "p_page": Decimal("0.5"), "p_houses": Decimal("0.45"), "odds": Decimal("2.10"), "bookmaker": "Bet365",
            "content": {"pick": {"es": "gana Kilmarnock", "key": RESULT}, "reasons": [form, out], "against": [gap]}}
    return base | more


def test_a_pick_says_its_figure_its_price_and_every_figure_of_its_reasons() -> None:
    said = {(s.what, s.of): (s.value, s.name) for s in of_pick(pick())}
    assert said == {
        ("pct", "1X2|Home|0"): (0.47, "gana Kilmarnock"), ("pct", "result_1x2.FT.match|Home|0"): (0.47, "gana Kilmarnock"), ("houses", "1X2|Home|0"): (0.44, "gana Kilmarnock"),
        ("odds", "result_1x2.FT.match|Home|0"): (Decimal("2.17"), "gana Kilmarnock"), ("house", "result_1x2.FT.match|Home|0@2.17"): ("Dafabet", "gana Kilmarnock"),
        ("waits", "1000000000000"): ("to_come", "gana Kilmarnock"), ("six", "home"): (13, "Kilmarnock"), ("man", "11"): ("out", "B. Spencer"), ("man", "12"): ("out", "R. Strain"),
        ("place", "away"): (5, "Falkirk"), ("points", "away"): (28, "Falkirk"), ("place", "home"): (12, "Kilmarnock"), ("points", "home"): (12, "Kilmarnock")}


def idea(name: str, *facts: dict[str, Any], against: tuple[dict[str, Any], ...] = ()) -> dict[str, Any]:
    return {"idea": name, "for": list(facts), "against": list(against)}


def worth(code: str, total: float) -> dict[str, Any]:
    return {"code": code, "side": None, "who": [], "params": {"total": total}}


def test_the_ideas_of_a_match_are_asked_what_a_pick_is_whether_they_gave_one_or_not() -> None:
    """IA-720: until then only the facts behind a pick were, in some ten matches of the seventy of a look."""
    kept = pick()["content"]
    said = {(s.what, s.of, s.part): s.value for s in of_ideas([idea("superior:home", *kept["reasons"], against=tuple(kept["against"]))])}
    assert said == {(s.what, s.of, "lectura"): s.value for s in of_pick(pick()) if s.what in ("place", "points", "six", "man")}
    table = Said("place", "away", "tabla", 6, "Falkirk")
    assert [told(d) for d in compared(7, [*of_ideas([idea("superior:home", against=tuple(kept["against"]))]), table])[1]] == ["La lectura del partido dice que Falkirk es 5.º y la tabla, que es 6.º."]


def test_one_thing_told_by_the_two_catalogues_of_ideas_is_one_number() -> None:
    """IA-719: «ocasiones para 3,16 goles» among the goals of Walsall - Cheltenham and «para 3,01» among its shots, each catalogue as it was last kept."""
    def both(goals: float, shots: float) -> list[Said]:
        return list(of_ideas([idea("abierto", worth("chances_total", goals)), idea("muchos_tiros", worth("chances_volume", shots))]))

    assert apart(*both(3.16, 3.01)) == [("total", "lectura", "conteos")] and compared(7, both(3.16, 3.16)) == ({"total": 1}, [])


def test_the_analysis_says_what_the_chances_of_the_two_are_worth_when_it_has_them_of_both() -> None:
    def said(*sides: str) -> dict[str, Any]:
        facts = [SimpleNamespace(code="xg", params={"side": side, "xg_for": 1.81, "xg_against": 0.89}) for side in sides]
        r = SimpleNamespace(narrative=None, narrative_state="insufficient", sections=[SimpleNamespace(facts=facts)])
        return {s.what: s.value for s in of_reading(r, [], {"fixture": {"home": {"name": "A"}, "away": {"name": "B"}}})}  # type: ignore[arg-type]

    assert said("home", "away")["total"] == 2.7 and "total" not in said("home")


def test_a_pick_that_waits_for_line_ups_already_out_is_a_difference() -> None:
    """IA-653: the two picks of Crystal Palace - Bournemouth said «falta la alineación oficial» four minutes before kick-off, with it on the next tab."""
    out = Said("waits", "1000000000000", "convocatoria", "in")
    waits = [s for s in of_pick(pick()) if s.what == "waits"]
    assert [told(d) for d in compared(7, [*waits, out])[1]] == ["El pick «gana Kilmarnock» sigue a la espera de una alineación oficial que ya salió."]
    seen = [s for s in of_pick(pick(step={"event": "confirmado", "lineups": True})) if s.what == "waits"]
    assert compared(7, [*seen, out]) == ({"waits": 1}, []) and compared(7, waits) == ({}, []), "and until they are out there is nothing to compare"


def test_a_pick_not_looked_at_yet_says_what_it_was_given_with() -> None:
    said = {s.what: s.value for s in of_pick(pick(looked=False, now_page=None, now_houses=None, now_odds=None, now_bookmaker=None))}
    assert (said["pct"], said["houses"], said["odds"], said["house"]) == (0.5, 0.45, Decimal("2.10"), "Bet365")


def test_a_pick_whose_figure_is_gone_says_the_price_of_now_as_its_card_does() -> None:
    """IA-708: fifteen looks in a row said «El pick paga 1,50 … y la pestaña Mercados, 1,53», and the card said 1,53."""
    said = {s.what: s.value for s in of_pick(pick(now_page=None))}
    assert (said["pct"], said["houses"], said["odds"], said["house"]) == (0.5, 0.44, Decimal("2.17"), "Dafabet")


def tab(**blocks: Any) -> SimpleNamespace:
    empty = {n: SimpleNamespace(data=None) for n in ("standings", "form", "h2h", "absences")}
    return SimpleNamespace(**(empty | {k: SimpleNamespace(data=v) for k, v in blocks.items()}))


def test_the_tabs_say_the_table_the_last_six_the_meetings_and_who_is_out() -> None:
    def played(day: int, result: str) -> SimpleNamespace:
        return SimpleNamespace(result=result, kickoff_at=AT - timedelta(days=day))

    def meeting(day: int, home: int, away: int, was: str) -> SimpleNamespace:
        return SimpleNamespace(kickoff_at=AT - timedelta(days=day), regulation_goals_home=home, regulation_goals_away=away, home_side_was=was)

    c = tab(standings=[SimpleNamespace(side="home", rank=1, points=40, team="Rangers")],
            form=[SimpleNamespace(side="home", team="Rangers", matches=[played(1, "W"), played(50, "L"), played(8, "D"), played(15, "W"), played(22, "W"), played(29, "L"), played(36, "W")])],
            h2h=[meeting(90, 2, 0, "home"), meeting(200, 3, 1, "away")],
            absences=[SimpleNamespace(player_id=501, player="J. Tavernier", type="Questionable"), SimpleNamespace(player_id=502, player="N. Raskin", type="Missing Fixture"),
                      SimpleNamespace(player_id=None, player="Sin ficha", type="Missing Fixture"), SimpleNamespace(player_id=503, player="Sin número", type="Missing Fixture")])
    said = [(s.what, s.of, s.value) for s in of_tabs(c, {501: 11, 502: 12})]
    assert said == [("place", "home", 1), ("points", "home", 40), ("form", "home", "WLWWDW"), ("six", "home", 13), ("met", "1", (1, 0, 0)), ("met", "2", (1, 0, 1)),
                    ("man", "11", "doubtful"), ("man", "12", "out")], "the oldest first, the meetings from the side each was, and a player by the number the provider knows him by"


def test_a_player_who_left_the_list_is_told_as_that_and_one_only_the_pick_names_is_not() -> None:
    said = [Said("man", "11", "cronica", "out", "J. Tavernier"), Said("man", "12", "cronica", "out", "N. Raskin"), Said("man", "12", "bajas", "out", "N. Raskin"),
            Said("man", "13", "pick", "out", "De la prensa")]
    found = compared(7, [*said, *oa._off_the_list(said)])[1]
    assert [told(d) for d in found] == ["La crónica da a J. Tavernier por fuera y la lista de bajas ya no lo tiene."]


def test_the_press_says_who_is_out_and_who_is_in_doubt_until_the_official_squads_are_in() -> None:
    known = Known(confirmed=frozenset({11}), out=frozenset({11, 12}), doubt=frozenset({12, 13}), back=frozenset({14}))
    assert [(s.of, s.part, s.value) for s in oa.of_press(known)] == [("11", "prensa", "out"), ("13", "prensa", "doubtful")], "probable for one and in doubt for another is neither"
    assert list(oa.of_press(replace(known, squad={"home": frozenset({13})}))) == []
    d = compared(7, [Said("man", "13", "cronica", "out", "J. Tavernier"), *oa.of_press(known)])[1][0]
    assert told(d) == "La crónica da a J. Tavernier por fuera y la prensa lo da en duda."


def test_the_market_sheet_says_the_figure_beside_each_price_of_the_picks_markets() -> None:
    def mark(key: str, *selections: tuple[str, float, Any]) -> SimpleNamespace:
        return SimpleNamespace(key=key, selections=[SimpleNamespace(selection=s, line=line, model=m) for s, line, m in selections])

    items = [mark("result_1x2.FT.match", ("Home", 0.0, SimpleNamespace(value=0.47)), ("Away", 0.0, Missing(missing_reason="sin_datos"))),
             mark("goals_over_under.FT.match", ("Over", 2.5, SimpleNamespace(value=0.6)))]
    assert [(s.what, s.of, s.part, s.value) for s in oa.of_marks(items, {"result_1x2.FT.match"})] == [("pct", "result_1x2.FT.match|Home|0", "mercados", 0.47)]


def test_the_forecast_says_every_outcome_and_the_likely_one_as_the_chronicle_does() -> None:
    def outcome(selection: str, p: float, likely: bool = False) -> SimpleNamespace:
        return SimpleNamespace(selection=selection, probability=p, likely=likely)

    f = SimpleNamespace(forecast=SimpleNamespace(data=[
        SimpleNamespace(market="1X2", line=0, outcomes=[outcome("Home", 0.7, True), outcome("Draw", 0.2), outcome("Away", 0.1)]),
        SimpleNamespace(market="OU", line=2.5, outcomes=[outcome("Over", 0.55, True)]), SimpleNamespace(market="OU", line=3.5, outcomes=[outcome("Under", 0.6, True)])]))
    said = [(s.what, s.of, s.value) for s in of_forecast(f)]
    assert said == [("pct", "1X2|Home|0", 0.7), ("pct", "1X2|Draw|0", 0.2), ("pct", "1X2|Away|0", 0.1), ("tenths", "1X2", 0.7), ("pct", "OU|Over|2.5", 0.55), ("tenths", "OU", 0.55),
                    ("pct", "OU|Under|3.5", 0.6)], "the chronicle speaks of 2,5 goals and of no other line"


@pytest.mark.parametrize(("what", "of", "a", "b", "words"), [
    ("place", "away", ("pick", 5), ("tabla", 6), "El pick dice que Falkirk es 5.º y la tabla, que es 6.º."),
    ("points", "away", ("pick", 28), ("tabla", 29), "El pick le da 28 puntos a Falkirk y la tabla, 29."),
    ("six", "away", ("pick", 13), ("partidos", 10), "El pick cuenta 13 puntos de Falkirk en sus últimos seis partidos y los últimos partidos, 10."),
    ("form", "away", ("analisis", "W"), ("partidos", "L"), "El análisis y los últimos partidos no cuentan los mismos seis últimos resultados de Falkirk."),
    ("met", "4", ("analisis", 1), ("partidos", 2), "El análisis y los últimos partidos no cuentan lo mismo de los últimos 4 partidos entre los dos."),
    ("man", "11", ("cronica", "doubtful"), ("convocatoria", "plays"), "La crónica da a Falkirk en duda y la convocatoria oficial lo trae."),
    ("man", "11", ("bajas", "doubtful"), ("pick", "out"), "La lista de bajas da a Falkirk en duda y el pick lo da por fuera."),
    ("pct", "x", ("analisis", 0.47), ("pick", 0.51), "El análisis le da 47 % a «Falkirk» y el pick, 51 %."),
    ("houses", "x", ("analisis", 0.47), ("pick", 0.51), "El análisis le da, según las casas, 47 % a «Falkirk» y el pick, 51 %."),
    ("tenths", "1X2", ("cronica", (0.46, 0.485)), ("pronostico", 0.6), "La crónica pone en palabras entre 46 % y 49 % lo que el pronóstico da en 60 %."),
    ("odds", "x", ("pick", "2.10"), ("mercados", "2.17"), "El pick paga 2,10 por «Falkirk» y la pestaña Mercados, 2,17."),
    ("house", "x", ("pick", "Pinnacle"), ("mercados", "Dafabet"), "La mejor cuota de «Falkirk» es de Pinnacle en el pick y de Dafabet en la pestaña Mercados."),
    ("chances", "away", ("analisis", 1), ("pick", 2), "El análisis y el pick no dan los mismos goles esperados de Falkirk."),
    ("total", "", ("lectura", 3.16), ("conteos", 3.01), "La lectura del partido da ocasiones para 3,16 goles entre los dos y la lectura de córners, tarjetas y tiros, para 3,01."),
    ("words", "", ("analisis", "now"), ("cronica", "before"), "La crónica es de antes de los últimos datos, que el análisis ya tiene."),
    ("written", "", ("analisis", "yes"), ("cronica", "no"), "El análisis tiene los datos del partido y la crónica no está a la vista."),
    ("board", "9", ("inicio", "lo enseña"), ("picks", "no lo tiene"), "Inicio lo enseña y Picks no lo tiene.")])
def test_every_difference_is_told_in_the_owners_words(what: str, of: str, a: tuple[str, Any], b: tuple[str, Any], words: str) -> None:
    d = Difference(what, 7, of, Said(what, of, a[0], a[1], "Falkirk"), Said(what, of, b[0], b[1], "Falkirk"))
    assert told(d).replace(SPACE, " ") == words


def test_the_record_and_the_messages_name_the_same_rule_and_version() -> None:
    assert coherence.SEEN == oa.SEEN and oa.VERSION.startswith(coherence.VERSIONS.rstrip("%"))
    assert coherence.LASTED_NEAR < oa.EVERY + timedelta(minutes=10) < coherence.LASTED, "two looks in a row are enough near the match, and not before it"


def test_a_difference_is_a_task_that_fails_and_makes_no_sound_at_night() -> None:
    row: Mapping[str, Any] = {"match": 7, "home": "Rangers", "away": "Dundee", "kickoff": AT, "es": "La crónica da a X en duda y la convocatoria oficial lo trae."}
    one = coherence._one(7, [row], AT)
    assert (one.kind, one.dedup_key, one.title) == ("job_failing", "coherence:7", "Algo no cuadra en Rangers - Dundee")
    assert one.body.replace(SPACE, " ") == ("Dos partes de su página no dicen lo mismo:\n• La crónica da a X en duda y la convocatoria oficial lo trae.\n"
                                            "Se juega el 30 dic, 2:00 p. m. Avísale a Intelligence.")
    assert one.payload["buttons"] == [[["Ver el partido", "/matches/7"]]] and service.dressed(one.kind, "x", one.payload) == "🟠 x"
    assert service.quiet(one.kind, one.payload, datetime(2026, 12, 31, 4, 0, tzinfo=UTC)) is True


def test_a_match_with_many_things_says_how_many_more_there_are() -> None:
    rows = [{"match": 7, "home": "A", "away": "B", "kickoff": AT, "es": f"Cosa {i}."} for i in range(5)]
    assert coherence._one(7, rows, AT).body.count("•") == 4 and "• y 2 cosas más." in coherence._one(7, rows, AT).body
    assert "• y una cosa más." in coherence._one(7, rows[:4], AT).body
    boards = coherence._one(0, [{"match": 0, "home": "", "away": "", "kickoff": None, "es": "Inicio enseña un pick y Picks no lo tiene."}], AT)
    assert (boards.dedup_key, boards.title) == ("coherence:boards:2026-12-30", "Inicio y Picks no enseñan lo mismo")


@pytest.mark.parametrize(("seen", "wrong", "words"), [
    (148, [], "Ayer revisé 148 partidos: la crónica, las estadísticas, las cuotas y los picks dijeron lo mismo en todos."),
    (1, [], "Ayer revisé un partido: la crónica, las estadísticas, las cuotas y los picks dijeron lo mismo."),
    (148, ["A - B"], "Ayer revisé 148 partidos. Algo no cuadró en A - B. Avísale a Intelligence."),
    (148, ["A - B", "C - D"], "Ayer revisé 148 partidos. Algo no cuadró en A - B y C - D. Avísale a Intelligence."),
    (148, ["A - B", "C - D", "E - F", "G - H", "I - J"], "Ayer revisé 148 partidos. Algo no cuadró en A - B, C - D, E - F y 2 más. Avísale a Intelligence.")])
def test_the_line_of_the_morning(seen: int, wrong: list[str], words: str) -> None:
    assert coherence.day_words(seen, wrong) == words


def test_a_look_says_what_it_compared_and_what_it_could_not_read() -> None:
    found = oa.Look(AT, [7, 8], Counter({"pick": 1}), Counter({"place": 4, "man": 2}), [Difference("man", 7, "11", Said("man", "11", "cronica", "out"), Said("man", "11", "bajas", "off"))])
    assert found.as_log() == {"matches": 2, "checked": 6, "differences": 1, "unread": {"pick": 1}, "by": {"man": 1}}
