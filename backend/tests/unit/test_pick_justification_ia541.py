"""IA-541 (the owner's fourth axis and his decision of 23-dic-2026): the pick's why in the words of an analyst - one short sentence on
its card, the argument of most weight - and the whole justification on its match: four to six sentences, what the selection needs,
every fact in its favour, what weighs against it and the caution. The same explanation, told in full; never the price, never a
reason that was not kept. What is chosen does not change."""

from __future__ import annotations

from typing import Any

import pytest

from fbi.api.contracts.product import PickArguments, PickWhy
from fbi.narrative.job import fold
from fbi.picks import why as c

RIVAL_LOSES = {"key": "loss", "team": "Morton", "hits": 12, "n": 18, "scope": "season", "context": "all", "league_pct": 40,
               "direction": "mas_que_la_liga", "subject": "rival", "sample": 18}
RIVAL_DRAWS = {**RIVAL_LOSES, "key": "draw", "hits": 1, "league_pct": 20, "direction": "menos_que_la_liga"}
HOME_WINS = {"key": "win", "team": "Ayr Utd", "hits": 6, "n": 9, "scope": "season", "context": "home", "league_pct": 44,
             "direction": "mas_que_la_liga", "subject": "chosen", "sample": 9}
HOME_LOSES = {**HOME_WINS, "key": "loss", "hits": 3, "league_pct": 30}
MARKET_WORDS = ("mercado", "cuota", "consenso", "puntos de diferencia", "market", "odds", "price", "consensus", "apuesta", "stake", "bet ")


def favour(params: dict[str, Any], fact: str = "S:1") -> dict[str, Any]:
    return {"code": "hecho_a_favor", "params": params, "es": "x.", "en": "x.", "facts": [fact]}


def explanation(*facts: dict[str, Any], against: dict[str, Any] | None = None) -> dict[str, Any]:
    contrary = [] if against is None else [{"code": "hecho_en_contra", "params": against, "es": "x.", "en": "x.", "facts": ["S:9"]}]
    return {"parts": [{"code": "fundamento", "statements": [favour(p, f"S:{i}") for i, p in enumerate(facts, start=1)]},
                      {"code": "en_contra", "statements": [*contrary, {"code": "cifra_distinta", "params": {"pick": 62, "single": 56},
                                                                        "es": "La cifra con que se eligió (62 %)…", "en": "The figure…"}]}]}


def full(e: dict[str, Any], market: str = "1X2", selection: str = "Home", line: float = 0.0) -> list[dict[str, Any]]:
    got = c.full_of(e, market_key=market, selection=selection, line=line, home="Ayr Utd", away="Morton")
    assert got is not None and all(set(x) == {"es", "en", "refs", "side"} and x["side"] in c.SIDES for x in got)
    return got


def test_the_card_tells_one_fact_as_an_analyst_does() -> None:
    why = c.why_short_of(explanation(RIVAL_LOSES, RIVAL_DRAWS, against=HOME_LOSES))
    assert why is not None and why["version"] == "why-short-v3" and why["against"] and why["facts"] == ["S:1"]
    assert why["es"] == "Su rival, Morton, ha perdido 12 de sus 18 partidos esta temporada, por encima de lo habitual en su liga (40 de cada 100)."
    assert why["en"] == "The opponent, Morton, has lost 12 of its 18 matches this season, above what is usual in its league (40 in 100)."
    assert "En contra" not in why["es"] and "Against" not in why["en"], "what weighs against is told on the match, not on the card"
    assert not c.why_short_of(explanation(RIVAL_LOSES))["against"]  # type: ignore[index]
    assert c.sentence({**RIVAL_LOSES, "hits": 18}, "es") == (
        "Su rival, Morton, ha perdido sus 18 partidos esta temporada, por encima de lo habitual en su liga (40 de cada 100).")
    assert c.sentence({**RIVAL_LOSES, "hits": 18}, "en") == (
        "The opponent, Morton, has lost all 18 of its matches this season, above what is usual in its league (40 in 100).")
    recent = {"key": "win", "team": "Getafe", "hits": 4, "n": 5, "scope": "recent", "context": "home", "subject": "chosen"}
    assert c.sentence(recent, "es") == "Getafe ha ganado 4 de sus 5 partidos más recientes en casa."
    assert c.sentence(recent, "en") == "Getafe has won 4 of its 5 most recent matches at home."
    assert c.sentence({**recent, "hits": 5}, "en") == "Getafe has won all 5 of its most recent matches at home."
    assert c.sentence({**recent, "hits": 0}, "es") == "Getafe no ha ganado ninguno de sus 5 partidos más recientes en casa."


def test_what_happened_in_a_teams_matches_is_told_as_spanish_tells_it() -> None:
    over = {"key": "over_3_5", "team": "Napoli", "hits": 3, "n": 15, "line": 3.5, "scope": "season", "context": "all", "league_pct": 33,
            "direction": "menos_que_la_liga", "subject": None}
    assert c.sentence(over, "es") == (
        "En 3 de los 15 partidos de Napoli esta temporada hubo más de 3,5 goles, por debajo de lo habitual en su liga (33 de cada 100).")
    assert str(c.sentence({**over, "hits": 0}, "es")).startswith("En ninguno de los 15 partidos de Napoli esta temporada hubo más de 3,5 goles")
    assert str(c.sentence({**over, "hits": 15}, "es")).startswith("En los 15 partidos de Napoli esta temporada hubo más de 3,5 goles")
    both = {**over, "key": "btts", "line": None, "context": "home", "hits": 6, "n": 8, "direction": "mas_que_la_liga", "league_pct": 52}
    assert c.sentence(both, "es") == (
        "En 6 de los 8 partidos de Napoli en casa esta temporada marcaron los dos equipos, por encima de lo habitual en su liga (52 de cada 100).")
    assert str(c.sentence({**over, "scope": "recent", "context": "away", "n": 5, "hits": 4}, "es")).startswith(
        "En 4 de los 5 partidos más recientes fuera de casa de Napoli hubo más de 3,5 goles")
    assert c.sentence(over, "en") == "Napoli has seen over 3.5 goals in 3 of its 15 matches this season, below what is usual in its league (33 in 100)."
    assert c.sentence({**over, "line": None}, "es") is None, "a line that is missing is never guessed"


def test_the_justification_is_four_to_six_sentences_as_the_match_draws_them() -> None:
    """UX-431 draws ``PickWhy.full``: the first sentence for the pick leads, the others follow in one paragraph, and what can go wrong
    stands apart. The first is the card's sentence, word for word."""
    e = explanation(RIVAL_LOSES, RIVAL_DRAWS, HOME_WINS, against=HOME_LOSES)
    six = full(e)
    assert [x["side"] for x in six] == ["for", "for", "for", "for", "against", "against"] and len(six) == 6
    assert six[0]["es"] == c.why_short_of(e)["es"] and six[0]["en"] == c.why_short_of(e)["en"]  # type: ignore[index]
    assert six[1]["es"].startswith("Además, Morton ha empatado 1 de sus 18 partidos"), "told as the rival once, then by its name"
    assert six[2]["es"].startswith("A eso se suma que Ayr Utd ha ganado 6 de sus 9 partidos en casa esta temporada")
    assert six[3]["es"] == "La selección pide que Ayr Utd gane el partido: el empate no le sirve."
    assert six[4]["es"] == ("En contra pesa que Ayr Utd ha perdido 3 de sus 9 partidos en casa esta temporada, por encima de lo habitual "
                            "en su liga (30 de cada 100).")
    assert six[5]["es"] == "Con prudencia: el dato con menos partidos se apoya en solo 9, y lo ya jugado no decide este partido."
    assert [x["refs"] for x in six] == [["S:1"], ["S:2"], ["S:3"], [], ["S:9"], []]
    assert six[1]["en"].startswith("Besides, Morton has drawn 1 of its 18 matches")
    assert six[4]["en"].startswith("Against it: Ayr Utd has lost 3 of its 9 matches at home")
    assert sum(len(x["es"].split()) for x in six) <= 150, "the longest there can be: three facts for, one against"
    usual = full(explanation(RIVAL_LOSES, RIVAL_DRAWS))
    assert len(usual) == 5 and 80 <= sum(len(x["es"].split()) for x in usual) <= 115, "the usual one: two facts for, none against - some 110 words"

    four = full(explanation(RIVAL_LOSES))
    assert [x["side"] for x in four] == ["for", "for", "against", "against"]
    assert four[1]["es"] == "La selección pide que Ayr Utd gane el partido: el empate no le sirve."
    assert four[2]["es"] == "Entre los datos de los dos equipos, ninguno va en contra de la selección."
    assert four[3]["es"] == "Con prudencia: son partidos ya jugados, que acompañan la selección pero no deciden este."
    for e in (explanation(RIVAL_LOSES), explanation(RIVAL_LOSES, RIVAL_DRAWS), explanation(RIVAL_LOSES, RIVAL_DRAWS, HOME_WINS, HOME_WINS),
              explanation(RIVAL_LOSES, against=HOME_LOSES)):
        assert 4 <= len(full(e)) <= 6


def test_never_the_price_nor_a_conflict_of_figures_and_never_a_code() -> None:
    told = full(explanation(RIVAL_LOSES, RIVAL_DRAWS, against=HOME_LOSES))
    for x in told:
        for word in MARKET_WORDS:
            assert word not in fold(x["es"]) and word not in fold(x["en"]), (word, x)
        assert "62" not in x["es"] and not c.CODES.search(x["es"]) and not c.CODES.search(x["en"])
        assert "rumor" not in fold(x["es"]) and "rumour" not in fold(x["en"]), "the web draws no sentence with that word (AP-T02)"
    coded = explanation(RIVAL_LOSES)
    coded["parts"][0]["statements"].insert(0, {"code": "hecho_a_favor", "params": {}, "es": "Forma PEEEEE del rival.", "en": "Form LDDDDD.",
                                               "facts": ["S:0"]})
    assert full(coded)[0]["refs"] == ["S:1"], "a line with a code is dropped, never shown"


def test_no_why_no_justification_and_what_is_chosen_does_not_change() -> None:
    nothing = {"parts": [{"code": "fundamento", "statements": [{"code": "sin_respaldo", "params": {}, "es": "Ningún dato…", "en": "No…"}]}]}
    assert c.why_short_of(nothing) is None
    assert c.full_of(nothing, market_key="1X2", selection="Home", line=0.0, home="A", away="B") is None
    e = explanation(RIVAL_LOSES, RIVAL_DRAWS, RIVAL_DRAWS, against=HOME_LOSES)
    assert c.argument_size(e) == (2, True), "the argument is counted as it always was: the pick of the day chooses what it chose"
    assert len([x for x in full(e) if x["refs"] and x["side"] == "for"]) == 2, "a fact said twice is told once"


@pytest.mark.parametrize(("market", "selection", "line", "es"), [
    ("1X2", "Away", 0.0, "La selección pide que Morton gane el partido: el empate no le sirve."),
    ("1X2", "Draw", 0.0, "La selección pide que el partido termine en empate, con el marcador que sea."),
    ("DC", "1X", 0.0, "La selección pide que Ayr Utd no pierda: le vale ganar o empatar."),
    ("DC", "12", 0.0, "La selección pide que el partido tenga ganador: le vale la victoria de cualquiera de los dos, no el empate."),
    ("BTTS", "Yes", 0.0, "La selección pide que marquen los dos equipos, gane quien gane."),
    ("BTTS", "No", 0.0, "La selección pide que al menos uno de los dos equipos se quede sin marcar."),
    ("OU", "Over", 2.5, "La selección pide 3 goles o más en el partido, los marque quien los marque."),
    ("OU", "Over", 0.5, "La selección pide al menos un gol en el partido, lo marque quien lo marque."),
    ("OU", "Under", 0.5, "La selección pide que el partido termine sin goles."),
    ("OU", "Under", 1.5, "La selección pide que el partido termine con un gol como mucho."),
    ("OU", "Under", 3.5, "La selección pide que el partido termine con 3 goles como mucho."),
    ("OU", "Over", 2.75, "La selección pide más de 2,75 goles en el partido, los marque quien los marque."),
    ("OU", "Under", 3.0, "La selección pide menos de 3 goles en el partido."),
    ("AH", "Home", -0.5, "La selección pide que Ayr Utd gane el partido: el empate no le sirve."),
    ("AH", "Away", 0.5, "La selección pide que Morton no pierda: le vale ganar o empatar."),
    ("AH", "Home", 0.0, "La selección pide que Ayr Utd gane; si empatan, queda sin efecto."),
    ("AH", "Away", 0.25, "La selección pide que Morton no pierda: si gana, sale entera; si empatan, a medias."),
    ("AH", "Home", -0.25, "La selección pide que Ayr Utd gane; si empatan, se pierde la mitad."),
    ("AH", "Home", -0.75, "La selección pide que Ayr Utd gane: por dos goles o más sale entera; por uno, a medias."),
    ("AH", "Away", 0.75, "La selección pide que Morton no pierda; si pierde por un gol, se pierde solo la mitad."),
    ("AH", "Home", -1.0, "La selección pide que Ayr Utd gane por dos goles o más; si gana por uno, queda sin efecto."),
    ("AH", "Away", 1.0, "La selección pide que Morton no pierda; si pierde por un gol, queda sin efecto."),
    ("AH", "Home", -1.5, "La selección pide que Ayr Utd gane por dos goles o más."),
    ("AH", "Away", 1.5, "La selección pide que Morton no pierda por dos goles o más: le vale ganar, empatar o perder por uno."),
    ("AH", "Home", -2.0, "La selección es Ayr Utd con un hándicap asiático de -2 goles."),
])
def test_what_the_selection_needs_is_said_in_plain_words(market: str, selection: str, line: float, es: str) -> None:
    got = c.needs(market, selection, line, "Ayr Utd", "Morton")
    assert got is not None and got[0] == es and got[1].startswith("The selection ")
    for word in MARKET_WORDS:
        assert word not in fold(got[0]) and word not in fold(got[1])


def test_the_asian_lines_say_what_the_markets_rules_settle() -> None:
    """The line is the selection's side's own (``fbi.picks.settlement``): the words of each line were written from this table, and
    the table is what the settlement does - by how many goals the side wins (+) or loses (-), and how the selection ends."""
    from decimal import Decimal

    from fbi.picks import settlement

    table: dict[float, dict[int, str]] = {
        0.0: {1: "WIN", 0: "PUSH", -1: "LOSS"}, -0.25: {1: "WIN", 0: "HALF_LOSS"}, 0.25: {1: "WIN", 0: "HALF_WIN", -1: "LOSS"},
        -0.5: {1: "WIN", 0: "LOSS"}, 0.5: {0: "WIN", -1: "LOSS"}, -0.75: {2: "WIN", 1: "HALF_WIN", 0: "LOSS"},
        0.75: {0: "WIN", -1: "HALF_LOSS", -2: "LOSS"}, -1.0: {2: "WIN", 1: "PUSH", 0: "LOSS"}, 1.0: {0: "WIN", -1: "PUSH", -2: "LOSS"},
        -1.25: {2: "WIN", 1: "HALF_LOSS"}, 1.25: {0: "WIN", -1: "HALF_WIN", -2: "LOSS"}, -1.5: {2: "WIN", 1: "LOSS"},
        1.5: {-1: "WIN", -2: "LOSS"},
    }
    assert set(table) == set(c.NEEDS_HANDICAP)
    scores = {2: (2, 0), 1: (1, 0), 0: (1, 1), -1: (0, 1), -2: (0, 2)}
    words = {"HALF_WIN": ("a medias",), "PUSH": ("queda sin efecto",), "HALF_LOSS": ("se pierde la mitad", "se pierde solo la mitad")}
    for line, by_margin in table.items():
        es = c.NEEDS_HANDICAP[line][0]
        for margin, outcome in by_margin.items():
            for selection, (mine, theirs) in (("Home", scores[margin]), ("Away", scores[margin])):
                home, away = (mine, theirs) if selection == "Home" else (theirs, mine)
                assert settlement.market_outcome("AH", selection, Decimal(str(line)), home, away).name == outcome, (line, margin, selection)
            if outcome in words:
                assert any(w in es for w in words[outcome]), (line, outcome, es)
        told = {o for o in by_margin.values() if o in words}
        assert all(any(w in es for w in words[o]) == (o in told) for o in words), (line, es)


def test_a_market_without_words_is_justified_without_what_it_needs() -> None:
    assert c.needs("CORNERS", "Over", 9.5, "A", "B") is None
    told = c.full_of(explanation(RIVAL_LOSES), market_key="CORNERS", selection="Over", line=9.5, home="A", away="B")
    assert told is not None and [x["side"] for x in told] == ["for", "against", "against"]


def test_a_name_is_never_lowered_after_a_connector() -> None:
    saints = {**HOME_WINS, "team": "The New Saints"}
    avant = {**RIVAL_LOSES, "team": "En Avant Guingamp", "subject": None}
    told = full(explanation(RIVAL_DRAWS, saints, avant))
    assert told[1]["es"].startswith("Además, The New Saints ha ganado") and told[1]["en"].startswith("Besides, The New Saints has won")
    assert told[2]["es"].startswith("A eso se suma que En Avant Guingamp ha perdido")
    over = {"key": "over_2_5", "team": "Napoli", "hits": 7, "n": 10, "line": 2.5, "scope": "season", "context": "all", "subject": None}
    assert full(explanation(RIVAL_DRAWS, over), "OU", "Over", 2.5)[1]["es"].startswith("Además, en 7 de los 10 partidos de Napoli")
    kept_before = {"parts": [{"code": "fundamento", "statements": [
        {"code": "hecho_a_favor", "params": {}, "es": "Ganó 6 de 8.", "en": "Won 6 of 8.", "facts": []},
        {"code": "hecho_a_favor", "params": {}, "es": "El rival perdió 5 de sus 8 partidos fuera de casa esta temporada.",
         "en": "The opponent lost 5 of its 8 matches away this season.", "facts": []}]}]}
    assert full(kept_before)[1]["es"] == "Además, el rival perdió 5 de sus 8 partidos fuera de casa esta temporada."


def test_the_contract_carries_it_as_the_match_draws_it() -> None:
    from datetime import UTC, datetime

    from fbi.api.services import pick_why

    e = explanation(RIVAL_LOSES, against=HOME_LOSES)
    kept = {"verdict": "en_conflicto", **{k: v for k, v in c.why_short_of(e).items() if k != "version"},  # type: ignore[union-attr]
            "full": {"data_at": datetime(2026, 12, 23, 22, 18, tzinfo=UTC), "sentences": full(e)}}
    on_match = PickWhy(**pick_why.told(kept, match=True))
    assert on_match.has_full and on_match.full is not None and isinstance(on_match.full, PickArguments)
    assert [x.side for x in on_match.full.sentences] == ["for", "for", "against", "against"] and on_match.full.sentences[0].es == on_match.es
    listed = PickWhy(**pick_why.told(kept, match=False))
    assert listed.has_full and listed.full is None and listed.es == on_match.es and listed.against


def test_the_moment_of_the_data_is_the_picks_cut_off() -> None:
    from datetime import UTC, datetime

    from fbi.api.services import pick_why

    built = datetime(2026, 12, 23, 23, 0, tzinfo=UTC)

    def audit(**params: Any) -> dict[str, Any]:
        return {"parts": [{"code": "auditoria", "statements": [{"code": "elegido", "params": params, "es": "x", "en": "x"}]}]}

    assert pick_why.data_at(audit(decided_at="2026-12-23T22:30:00+00:00", data_cutoff="2026-12-23T22:18:00+00:00"), built) == datetime(
        2026, 12, 23, 22, 18, tzinfo=UTC)
    assert pick_why.data_at(audit(decided_at="2026-12-23T22:30:00+00:00", data_cutoff=None), built) == datetime(2026, 12, 23, 22, 30, tzinfo=UTC)
    assert pick_why.data_at({"parts": []}, built) == built and pick_why.data_at({}, None) is None
