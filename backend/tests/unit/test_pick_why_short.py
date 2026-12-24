"""IA-270 (second audit, C-01, C-02 and C-18): the short why of a pick - the football fact in its favour and what weighs against, never the
market - read from the explanation as it is kept, one source for Picks, Inicio and each leg of a parlay; and the rule «without a why there is
no pick». Pure."""

from __future__ import annotations

from datetime import timedelta

from fbi.api.services import pick_why
from fbi.chronicle import parlay_explanation as px
from fbi.chronicle import pick_explanation as pe
from fbi.narrative.job import fold
from fbi.picks import why as c
from fbi.picks.why import sentence

from .test_chronicle_plan_v2 import plan
from .test_pick_explanation import DECIDED, pick

MARKET_WORDS = ("mercado", "cuota", "consenso", "puntos de diferencia", "market", "odds", "price", "consensus")


def test_the_why_is_the_first_fact_for_and_the_contrary_one_never_the_market() -> None:
    e = pe.explain(pick(), plan())
    why = e.as_json()["why_short"]
    assert why is not None and why["version"] == pe.WHY_VERSION == "why-short-v3"
    first = e.part("fundamento").statements[0]
    assert why["es"] == sentence(first.params, "es") and why["en"] == sentence(first.params, "en")
    assert why["against"] and why["facts"] == list(first.facts), "IA-541: what weighs against is told on the match; the card says there is something"
    for word in MARKET_WORDS:
        assert word not in fold(why["es"]) and word not in fold(why["en"]), word
    assert why["es"].count(". ") + why["es"].endswith(".") == 1, "IA-541 (the owner, 23-dic-2026): one sentence, the one of most weight"


def test_every_fact_says_whose_it_is_and_against_what_ia277() -> None:
    """UX saw, in a real pick, defeats read as reasons in favour: «Sturm Graz II perdió 5 de 7» backed «Home» because Sturm Graz II was the
    RIVAL - the sentence never said so. Now it does, with the league's average it beats or falls short of."""
    rival = {"key": "loss", "team": "Sturm Graz II", "hits": 5, "n": 7, "scope": "season", "context": "away", "league_pct": 47,
             "direction": "mas_que_la_liga", "subject": "rival"}
    assert sentence(rival, "es") == ("Su rival, Sturm Graz II, ha perdido 5 de sus 7 partidos fuera de casa esta temporada, por encima de lo "
                                     "habitual en su liga (47 de cada 100).")
    chosen = {**rival, "key": "win", "team": "Omonia", "hits": 6, "n": 11, "context": "all", "league_pct": 36, "subject": "chosen"}
    assert sentence(chosen, "en") == "Omonia has won 6 of its 11 matches this season, above what is usual in its league (36 in 100)."
    assert sentence(rival, "en") == ("The opponent, Sturm Graz II, has lost 5 of its 7 matches away this season, above what is usual in its "
                                     "league (47 in 100).")
    assert str(sentence({**rival, "subject": None, "key": "over_2_5", "line": 2.5}, "es")).startswith(
        "En 5 de los 7 partidos de Sturm Graz II fuera de casa esta temporada hubo más de 2,5 goles")
    assert sentence({**rival, "n": None}, "es") is None, "a missing figure is never guessed"


def test_a_code_no_reader_reads_never_reaches_the_why_ia277() -> None:
    old = {"parts": [{"code": "fundamento", "statements": [
        {"code": "hecho_a_favor", "params": {}, "es": "Forma PEEEEE del rival.", "en": "Form LDDDDD.", "facts": ["s1"]},
        {"code": "hecho_a_favor", "params": {}, "es": "Ganó 3 de 4.", "en": "Won 3 of 4.", "facts": ["s2"]}]},
        {"code": "en_contra", "statements": [{"code": "hecho_en_contra", "params": {}, "es": "EEPEPP en casa.", "en": "x WDLWDL", "facts": []}]}]}
    why = pe.why_short_of(old)
    assert why is not None and why["es"] == "Ganó 3 de 4." and not why["against"], "the coded lines are dropped, never shown"
    assert c.CODES.search("PEEEEE") and not c.CODES.search("Ganó 3 de 4 partidos.")


def test_nothing_backs_it_no_why_and_the_rule_takes_it_out() -> None:
    e = pe.explain(pick(), plan(stats=()))
    assert e.verdict == pe.SIN_RESPALDO and e.as_json()["why_short"] is None
    assert pick_why.falls({"verdict": "sin_respaldo"}) and not pick_why.falls({"verdict": "explicable"})
    assert not pick_why.falls(None), "a pick whose explanation was not kept is not judged"
    assert not pick_why.falls({"verdict": "sin_respaldo", "no_statistics": True}), \
        "IA-296: without any usable statistic nothing was judged - the data are not enough, the pick stays"
    assert pick_why.falls({"verdict": "sin_respaldo", "no_statistics": False})


def test_an_old_row_gives_the_same_why_as_a_new_one() -> None:
    e = pe.explain(pick(), plan())
    stored = {k: v for k, v in e.as_json().items() if k != "why_short"}  # a row kept before IA-270
    assert pe.why_short_of(stored) == e.as_json()["why_short"]


def test_each_leg_of_a_parlay_carries_the_same_why_as_its_pick() -> None:
    e = pe.explain(pick(), plan())
    why = pe.why_short_of(e.as_json())
    leg = px.LegIn(1, 11, 1, 2, 3, 2.6, 0.5, DECIDED - timedelta(minutes=5), "PENDING", e.verdict, False, e.conflicts, why)
    other = px.LegIn(2, 12, 4, 5, 6, 1.8, 0.6, DECIDED - timedelta(minutes=5), "PENDING", None, False)
    out = px.explain(px.ParlayIn(9, "evaluation", 4.68, 0.3, DECIDED, (leg, other))).as_json()
    assert out["legs"] == [{"leg_no": 1, "why_short": why}, {"leg_no": 2, "why_short": None}]


def test_the_switch_is_born_off() -> None:
    assert pick_why.mode({}) == "off" and pick_why.mode({"FBI_PICK_WHY": "yes"}) == "off"
    assert pick_why.mode({"FBI_PICK_WHY": "shadow"}) == "shadow" and pick_why.mode({"FBI_PICK_WHY": "on"}) == "on"


def test_the_review_names_each_defect_ux_saw_ia277() -> None:
    def expl(*favour: dict[str, object]) -> dict[str, object]:
        return {"parts": [{"code": "fundamento", "statements": [{"code": "hecho_a_favor", "params": p, "es": "x.", "en": "x.", "facts": []}
                                                               for p in favour]}]}

    base = {"key": "loss", "team": "Rival FC", "hits": 5, "n": 7, "scope": "season", "context": "all", "league_pct": 40,
            "direction": "mas_que_la_liga", "side": "away"}
    assert pick_why.defects(expl({**base, "subject": "rival"}), "1X2", "Home") == []
    assert pick_why.defects(expl({**base, "subject": "chosen", "side": "home"}), "1X2", "Home") == ["sentido_invertido"], \
        "a defeat of the chosen side told in favour"
    assert "sin_sujeto" in pick_why.defects(expl({**base, "subject": None}), "1X2", "Home")
    assert pick_why.defects({"parts": []}, "1X2", "Home") == ["sin_porque"]
    drew_more = {**base, "key": "draw", "subject": "chosen", "side": "away", "direction": "mas_que_la_liga"}
    assert pick_why.defects(expl(drew_more), "DC", "X2") == [], "IA-286: drawing more backs double chance"
    assert pick_why.defects(expl(drew_more), "AH", "Away", 0.5) == [], "... and a handicap the side receives"
    assert pick_why.defects(expl(drew_more), "AH", "Away", -0.5) == ["sentido_invertido"], "... not one it gives"
    old = {"parts": [{"code": "fundamento", "statements": [{"code": "hecho_a_favor", "params": {}, "es": "Rival perdió 5 de 7.", "en": "x.",
                                                            "facts": []}]}]}
    assert pick_why.defects(old, "1X2", "Home") == ["sin_cifras"], "a row kept before IA-277 cannot say whose the fact is"


def test_none_is_said_as_none_ia286() -> None:
    p = {"key": "draw", "team": "Racing", "hits": 0, "n": 9, "scope": "season", "context": "away", "league_pct": 24,
         "direction": "menos_que_la_liga", "subject": "chosen"}
    es = sentence(p, "es")
    assert es is not None and "no ha empatado ninguno de sus 9 partidos" in es and "empatado 0" not in es
    assert "has drawn none of its 9 matches" in (sentence(p, "en") or "")
