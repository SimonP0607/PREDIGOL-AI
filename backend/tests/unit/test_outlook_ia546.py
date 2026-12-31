"""IA-546 (the owner's fourth axis, points 7.2 and 7.3: «Expectativa: qué escenario es razonable considerar, con su incertidumbre. No
quiero que una posibilidad termine narrándose como algo seguro»): with its switch on, a chronicle closes with what may be expected -
the calibrated forecast the page already shows, said in words by how far it stands out, with whether the two sides' played matches
go with it (the owner's seven of ten) and that it is no certainty. Written by the code, never sent to a model, never a price."""

from __future__ import annotations

import datetime as dt
from dataclasses import replace
from pathlib import Path
from typing import Any, get_args

import pytest

from fbi.api.contracts.reading import NarrativeKey, ReadingFact, ReadingSection
from fbi.api.services import forecast as forecast_service
from fbi.api.services import reading
from fbi.core import spoken
from fbi.narrative import basic
from fbi.narrative import job as un

from .test_user_narrative import FACTS, LIV, MU, F, good, inp

RESULT, GOALS, BOTH = "P:forecast.1X2", "P:forecast.OU", "P:forecast.BTTS"


def seen(result: tuple[str, float] | None = ("home", 0.57), goals: tuple[str, float] | None = ("over", 0.62),
         both: tuple[str, float] | None = ("yes", 0.56)) -> tuple[un.Likely, ...]:
    return tuple(x for x in (None if result is None else un.Likely("1X2", *result), None if goals is None else un.Likely("OU", *goals, 2.5),
                             None if both is None else un.Likely("BTTS", *both)) if x is not None)


def market(name: str, home: int, away: int, n: int = 10) -> Any:
    return F(f"P:markets.{name}", "markets", "market_seen", market=name, home=home, away=away, home_n=n, away_n=n, home_team=MU,
             away_team=LIV, usual=53, level=55)


def told(lang: str = "es", **changes: Any) -> list[str]:
    out = un.outlook_told(inp(**{"forecast": seen(), **changes}))
    return [] if out is None else [x["text"] for x in out[lang]]


@pytest.fixture
def switched_on(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(reading.OUTLOOK_SWITCH, "on")


def test_off_without_its_word_and_nothing_is_written(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(reading.OUTLOOK_SWITCH, raising=False)
    assert reading.OUTLOOK_SWITCH == "FBI_NARRATIVE_OUTLOOK" and reading.outlook_mode() == "off" and told() == []
    for word in ("", "off", "0", "shadow", "no"):
        monkeypatch.setenv(reading.OUTLOOK_SWITCH, word)
        assert reading.outlook_mode() == "off" and told() == [], word
    monkeypatch.setenv(reading.OUTLOOK_SWITCH, "on")
    assert reading.outlook_mode() == "on" and len(told()) == 4
    assert reading.OUTLOOK_KEY == "outlook" and reading.OUTLOOK_KEY in get_args(NarrativeKey)
    assert un.PARAGRAPHS == ("summary", "home", "away", "h2h", "markets", "outlook", "risks")
    # IA-550: the owner read the sample on 24-dic-2026 and said yes. Until then the switch had no line - a word that is not approved
    # yet is no line of the list -; now it has its two words and says who decided, and when
    listed = (Path(__file__).resolve().parents[2] / "deploy" / "vps" / "switches.conf").read_text(encoding="utf-8")
    (line,) = [x for x in listed.splitlines() if x.startswith(reading.OUTLOOK_SWITCH)]
    assert line.split()[1:3] == ["off,on", "off"] and "the owner" in line and "24-dec-2026" in line, "the owner's yes, with its day"


def test_how_often_is_said_in_tenths_and_never_as_ten_of_ten() -> None:
    said = {p: un._times(p)[0].removesuffix(" de cada 10 veces") for p in (
        0.394, 0.456, 0.50, 0.53, 0.547, 0.55, 0.57, 0.60, 0.62, 0.66, 0.70, 0.78, 0.90, 0.91, 0.949, 0.97, 1.0)}
    assert said == {0.394: "unas 4", 0.456: "entre 4 y 5", 0.50: "unas 5", 0.53: "algo más de 5", 0.547: "entre 5 y 6", 0.55: "entre 5 y 6",
                    0.57: "casi 6", 0.60: "unas 6", 0.62: "algo más de 6", 0.66: "casi 7", 0.70: "unas 7", 0.78: "casi 8", 0.90: "unas 9",
                    0.91: "unas 9", 0.949: "más de 9", 0.97: "más de 9", 1.0: "más de 9"}
    assert all(un._times(p)[0].endswith(" de cada 10 veces") and un._times(p)[1].endswith(" times in 10") for p in said)
    assert [un._times(p)[1] for p in (0.50, 0.53, 0.55, 0.57, 0.97)] == [
        "about 5 times in 10", "just over 5 times in 10", "between 5 and 6 times in 10", "nearly 6 times in 10", "more than 9 times in 10"]
    for tenth in range(3, 10):  # the words never say more than the number: «casi 6» starts at 5,6 and «unas 6» ends below 6,15
        assert un._times(tenth / 10 + 0.0149)[0].startswith(f"unas {tenth} ") and un._times(tenth / 10 - 0.0149)[0].startswith(f"unas {tenth} ")


def test_a_result_is_told_by_how_far_it_stands_out(switched_on: None) -> None:
    lean = told(forecast=seen(result=("home", 0.57)), fixture_id=6)[0]
    assert lean == "El pronóstico de PrediGol se inclina por la victoria de Manchester United, sin que sea un desenlace claro: casi 6 de cada 10 veces."
    clear = told(forecast=seen(result=("away", 0.66)), fixture_id=6)[0]
    assert clear == "El pronóstico de PrediGol ve como desenlace más probable la victoria de Liverpool: casi 7 de cada 10 veces."
    open_match = told(forecast=seen(result=("home", 0.46)), fixture_id=6)[0]
    assert open_match == "El pronóstico de PrediGol ve un partido abierto: el desenlace más probable, la victoria de Manchester United, se da casi 5 de cada 10 veces."
    assert "el empate" in told(forecast=seen(result=("draw", 0.36)), fixture_id=6)[0]
    assert told("en", forecast=seen(result=("home", 0.57)), fixture_id=6)[0] == (
        "PrediGol's forecast leans towards a win for Manchester United, though not by much: nearly 6 times in 10.")
    assert told(forecast=seen(result=("home", 0.60)), fixture_id=6)[0].startswith("El pronóstico de PrediGol ve como desenlace más probable")
    assert told(forecast=seen(result=("home", 0.4999)), fixture_id=6)[0].startswith("El pronóstico de PrediGol ve un partido abierto")
    assert told(forecast=seen(result=None), fixture_id=6)[0].startswith("En goles"), "a match with no calibrated result: the rest is told"
    again = told(forecast=seen(result=("home", 0.57)), fixture_id=7)[0]
    assert again != lean and "Manchester United" in again and "casi 6 de cada 10 veces" in again, "another match, other words; the same match, the same"


def test_goals_and_both_scoring_lean_from_55_point_from_60_and_say_so_when_they_do_not(switched_on: None) -> None:
    assert told(fixture_id=6)[1:3] == ["En goles apunta a un partido con goles: algo más de 6 de cada 10 veces se superan los 2,5 goles.",
                                        "Se inclina por que marquen los dos equipos: casi 6 de cada 10 veces."]
    assert told(forecast=seen(goals=("under", 0.57), both=("no", 0.63)), fixture_id=6)[1:3] == [
        "En goles se inclina, sin mucha distancia, por un partido de pocos goles: casi 6 de cada 10 veces no se superan los 2,5 goles.",
        "Ve más probable que al menos uno de los dos se quede sin marcar: algo más de 6 de cada 10 veces."]
    assert told(forecast=seen(goals=("over", 0.52), both=("yes", 0.56)), fixture_id=6)[1:3] == [
        "En goles no se decanta: algo más de 5 de cada 10 veces se superan los 2,5 goles.",
        "Se inclina por que marquen los dos equipos: casi 6 de cada 10 veces."]
    neither = told(forecast=seen(goals=("under", 0.53), both=("yes", 0.51)), fixture_id=6)
    assert neither[1] == "Ni en los goles ni en el ambos marcan se decanta: los dos lados quedan cerca de la mitad." and len(neither) == 3
    assert len(told(forecast=seen(goals=("over", 0.62), both=("yes", 0.51)), fixture_id=6)) == 3, "both scoring near half: not told alone"
    odd = (un.Likely("1X2", "home", 0.57), un.Likely("OU", "over", 0.62, 3.5), un.Likely("BTTS", "yes", 0.56))
    assert not any("2,5" in x or "En goles" in x for x in told(forecast=odd, fixture_id=6)), "only the line it has words for"
    assert told("en", fixture_id=6)[1:3] == ["On goals it points to a match with goals: there are more than 2.5 goals just over 6 times in 10.",
                                             "It leans towards both teams scoring: nearly 6 times in 10."]


def test_the_played_matches_go_with_it_from_seven_of_ten_as_the_owner_chose(switched_on: None) -> None:
    def goals(home: int, away: int, forecast: tuple[str, float] = ("over", 0.62), n: int = 10) -> str:
        return told(forecast=seen(goals=forecast), facts=(*FACTS, market("goals", home, away, n)), fixture_id=6)[1]
    assert goals(7, 8).endswith("se superan los 2,5 goles. Los últimos partidos de los dos equipos van en esa dirección.")
    assert goals(7, 5).endswith(" Los últimos partidos de Manchester United van en esa dirección.")
    assert goals(7, 3).endswith(" Los últimos partidos de Manchester United van en esa dirección; los de Liverpool, en la contraria.")
    assert goals(5, 2).endswith(" Los últimos partidos de Liverpool dicen lo contrario.")
    assert goals(3, 3).endswith(" Los últimos partidos de los dos equipos dicen lo contrario.")
    assert goals(6, 4).endswith("se superan los 2,5 goles."), "six and four of ten are no end: nothing is said"
    assert goals(3, 2, ("under", 0.62)).endswith(" Los últimos partidos de los dos equipos van en esa dirección."), "few goals: the other end"
    assert goals(8, 3, ("under", 0.57)).endswith(" Los últimos partidos de Liverpool van en esa dirección; los de Manchester United, en la contraria.")
    assert goals(7, 7, ("over", 0.52)) == "En goles no se decanta: algo más de 5 de cada 10 veces se superan los 2,5 goles.", "no side taken"
    assert goals(8, 8, n=9).endswith("se superan los 2,5 goles."), "fewer than ten matches: not counted"
    both = told(forecast=seen(both=("no", 0.61)), facts=(*FACTS, market("btts", 2, 3)), fixture_id=6)[2]
    assert both == ("Ve más probable que al menos uno de los dos se quede sin marcar: unas 6 de cada 10 veces. Los últimos partidos de los dos "
                    "equipos van en esa dirección.")
    out = un.outlook_told(inp(forecast=seen(), facts=(*FACTS, market("goals", 7, 8)), fixture_id=6))
    assert out is not None and out["es"][1]["refs"] == [GOALS, "P:markets.goals"] and out["en"][1]["text"].endswith(
        " The two sides' last matches point the same way.")


def test_whose_moment_it_is_is_told_beside_the_result_when_the_two_are_far_apart(switched_on: None) -> None:
    def form(home: tuple[int, int], away: tuple[int, int]) -> tuple[Any, ...]:
        rest = tuple(f for f in FACTS if f.code != "form")
        return (*rest, F("P:form.home", "home", "form", side="home", team=MU, n=home[1], wins=home[0], draws=0, losses=home[1] - home[0]),
                F("P:form.away", "away", "form", side="away", team=LIV, n=away[1], wins=away[0], draws=0, losses=away[1] - away[0]))
    with_it = told(forecast=seen(result=("home", 0.57)), facts=form((4, 6), (1, 6)), fixture_id=6)[0]
    assert with_it.endswith("casi 6 de cada 10 veces. El momento de los dos equipos va en esa dirección: Manchester United ha ganado 4 de sus "
                            "últimos 6 partidos y Liverpool, 1.")
    against = told(forecast=seen(result=("home", 0.57)), facts=form((0, 6), (6, 6)), fixture_id=6)[0]
    assert against.endswith(" El momento de los dos equipos dice otra cosa: Liverpool ha ganado sus últimos 6 partidos y Manchester United no ha "
                            "ganado ninguno de sus últimos 6 partidos.")
    uneven = told(forecast=seen(result=("home", 0.57)), facts=form((4, 5), (1, 6)), fixture_id=6)[0]
    assert uneven.endswith(": Manchester United ha ganado 4 de sus últimos 5 partidos y Liverpool ha ganado 1 de sus últimos 6 partidos.")
    assert told(forecast=seen(result=("home", 0.57)), facts=form((5, 6), (3, 6)), fixture_id=6)[0].endswith("casi 6 de cada 10 veces."), (
        "five of six against three: the other has won half of its matches too")
    assert told(forecast=seen(result=("home", 0.57)), facts=form((4, 4), (0, 4)), fixture_id=6)[0].endswith("casi 6 de cada 10 veces."), "four results: too few"
    assert told(forecast=seen(result=("draw", 0.4)), facts=form((6, 6), (0, 6)), fixture_id=6)[0].endswith("unas 4 de cada 10 veces."), "a draw is nobody's"
    out = un.outlook_told(inp(forecast=seen(result=("away", 0.61)), facts=form((1, 6), (5, 6)), fixture_id=6))
    assert out is not None and out["es"][0]["refs"] == [RESULT, "P:form.away", "P:form.home"]
    assert out["en"][0]["text"].endswith(" The moment of the two sides points the same way: Liverpool has won 5 of its last 6 matches and "
                                         "Manchester United, 1.")
    assert un.OUTLOOK_MOMENT == 0.5 and un.OUTLOOK_FORM == 5
    last = told(forecast=seen(result=("home", 0.57)), facts=form((4, 6), (0, 6)), away="Ipswich", fixture_id=6)[0]
    assert last.endswith(": Manchester United ha ganado 4 de sus últimos 6 partidos e Ipswich no ha ganado ninguno de sus últimos 6 partidos.")
    assert [spoken.y(name) for name in ("Ipswich", "Independiente", "Hibernian", "Inter", "Hierro", "Iowa", "Liverpool", "Huracán", "«Inter»")] == [
        "e", "e", "e", "e", "y", "y", "y", "y", "e"]


def test_a_tie_that_a_level_match_does_not_end_is_forecast_at_90_minutes(switched_on: None) -> None:
    for kind in ("single_match", "second_leg", "replay"):
        text = told(forecast=seen(result=("home", 0.88)), tie={"kind": kind}, fixture_id=6)[0]
        assert text == "El pronóstico de PrediGol ve como desenlace más probable la victoria de Manchester United en los 90 minutos: casi 9 de cada 10 veces."
    assert "el empate en los 90 minutos" in told(forecast=seen(result=("draw", 0.4)), tie={"kind": "second_leg"}, fixture_id=6)[0]
    assert "a win for Liverpool in 90 minutes" in told("en", forecast=seen(result=("away", 0.7)), tie={"kind": "single_match"}, fixture_id=6)[0]
    for other in ("first_leg", "series", ""):
        assert "90" not in told(forecast=seen(result=("home", 0.88)), tie={"kind": other} if other else {}, fixture_id=6)[0], other
    assert set(un.TIE_KINDS) >= un.OUTLOOK_IN_90


def test_it_always_ends_saying_it_is_no_certainty_and_never_reads_as_advice(switched_on: None) -> None:
    for seed in range(12):
        out = un.outlook_told(inp(forecast=seen(), facts=(*FACTS, market("goals", 7, 8), market("btts", 8, 7)), fixture_id=seed))
        assert out is not None
        for lang in ("es", "en"):
            texts = [x["text"] for x in out[lang]]
            assert texts[-1] in [v[0 if lang == "es" else 1] for v in un.OUTLOOK_NOT_SURE], "the last sentence is the caution"
            assert all(x["by"] == un.BY_CODE and x["refs"] for x in out[lang])
            assert out[lang][-1]["refs"] == [RESULT, BOTH, GOALS]
            for text in texts:
                assert un.FORBIDDEN[lang].search(un.fold(text)) is None, text
                assert "%" not in text and "cuota" not in text and "odds" not in text and "apuesta" not in text, text
    assert len({un.outlook_told(inp(forecast=seen(), fixture_id=s))["es"][-1]["text"] for s in range(6)}) == len(un.OUTLOOK_NOT_SURE)  # type: ignore[index]


def test_once_the_official_squads_are_in_it_no_longer_says_that_the_line_ups_can_change_it(switched_on: None) -> None:
    """IA-660: the chronicle written again with the official eleven went on ending «las alineaciones… pueden cambiarlas»."""
    assert len(un.OUTLOOK_SQUADS_IN) == len(un.OUTLOOK_NOT_SURE), "one by one: a match keeps its variant"
    for seed in range(6):
        before = un.outlook_told(inp(forecast=seen(), fixture_id=seed))
        after = un.outlook_told(replace(inp(forecast=seen(), fixture_id=seed), squads=True))
        assert before is not None and after is not None
        for i, lang in enumerate(("es", "en")):
            was, now = before[lang][-1], after[lang][-1]
            assert was["text"] in [v[i] for v in un.OUTLOOK_NOT_SURE] and now["text"] in [v[i] for v in un.OUTLOOK_SQUADS_IN]
            assert [v[i] for v in un.OUTLOOK_NOT_SURE].index(was["text"]) == [v[i] for v in un.OUTLOOK_SQUADS_IN].index(now["text"])
            named = ("alineacion", " once ", "line-up")
            assert any(w in un.fold(was["text"]) for w in named) and not any(w in un.fold(now["text"]) for w in named)
            assert now["refs"] == was["refs"] and [x["text"] for x in after[lang][:-1]] == [x["text"] for x in before[lang][:-1]], "nothing else changes"


def test_only_a_calibrated_forecast_the_reader_sees_is_told(switched_on: None) -> None:
    def fact(market: str, outcome: str, p: Any, *, calibrated: Any = True, line: str | None = None, code: str = "likely") -> ReadingFact:
        return ReadingFact(code=code, params={"market": market, "outcome": outcome, "team": None, "line": line, "probability": p,
                                              "calibrated": calibrated}, ref=f"forecast:{market}")
    sections = [ReadingSection(key="summary", facts=[fact("1X2", "away", 0.9, code="expected_result")]),
                ReadingSection(key="conclusion", facts=[fact("1X2", "home", 0.547), fact("OU", "under", 0.604, line="2.5"),
                                                        fact("BTTS", "no", 0.527), fact("BTTS", "yes", 0.9), fact("CORNERS", "over", 0.7)])]
    assert un.likely_seen(sections) == (un.Likely("1X2", "home", 0.547), un.Likely("OU", "under", 0.604, 2.5), un.Likely("BTTS", "no", 0.527))
    loose = [ReadingSection(key="conclusion", facts=[fact("1X2", "home", 0.6, calibrated=False), fact("OU", "over", True, line="2.5"),
                                                     fact("BTTS", "yes", 1.4), fact("OU", "over", 0.0, line="2.5")])]
    assert un.likely_seen(loose) == () and un.likely_seen([]) == ()
    assert told(forecast=()) == [], "no calibrated forecast: no paragraph"
    assert "forecast" not in inp(forecast=seen()).body() and inp(forecast=seen()).hash == inp().hash and inp(forecast=seen()).told == inp().told, (
        "never sent to the model, never part of the chronicle's identity")


def test_the_paragraph_goes_after_the_markets_to_watch_and_before_the_risks(switched_on: None, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(reading.MARKETS_SWITCH, "on")
    given = inp(forecast=seen(), facts=(*FACTS, market("goals", 7, 8), market("btts", 5, 5)))
    verdict = un.validate(un.NarrativeOut.model_validate(good()), given)
    assert verdict.ok and verdict.content is not None
    for lang in ("es", "en"):
        keys = [sec["key"] for sec in verdict.content[lang]]
        assert keys.index("markets") + 1 == keys.index("outlook") and keys.index("outlook") < keys.index("risks")
        closing = next(sec for sec in verdict.content[lang] if sec["key"] == "outlook")
        assert [x["text"] for x in closing["sentences"]] == [x["text"] for x in (un.outlook_told(given) or {})[lang]]
    stored = un._stored_out(verdict.content)
    assert stored is not None and un.rechecked(verdict.content, given)[0] == "stands", "read back, the code's paragraph is written again"
    moved = replace(given, forecast=seen(goals=("under", 0.58)))
    state, again = un.rechecked(verdict.content, moved)
    assert state == "rechecked" and again is not None and again.content is not None, "a forecast that moves: the same chronicle, told again"
    assert "pocos goles" in next(sec for sec in again.content["es"] if sec["key"] == "outlook")["sentences"][1]["text"]
    monkeypatch.delenv(reading.OUTLOOK_SWITCH)
    plain = un.validate(un.NarrativeOut.model_validate(good()), given)
    assert plain.content is not None and all(sec["key"] != "outlook" for sec in plain.content["es"])


def test_the_basic_chronicle_closes_with_it_too(switched_on: None) -> None:
    verdict = basic.told(inp(forecast=seen(), news=(), fixture_id=6))
    assert verdict.ok and verdict.content is not None and verdict.content["level"] == basic.LEVEL
    closing = next(sec for sec in verdict.content["es"] if sec["key"] == "outlook")
    assert len(closing["sentences"]) == 4 and closing["sentences"][0]["text"].startswith("El pronóstico de PrediGol se inclina por")
    assert [sec["key"] for sec in verdict.content["es"]][-1] in ("outlook", "risks")


def test_a_forecast_that_moves_is_looked_at_again_only_while_it_is_told(monkeypatch: pytest.MonkeyPatch) -> None:
    asked: list[tuple[list[int], Any]] = []

    def last_said(conn: Any, fixture_ids: Any, *, at: Any) -> dict[int, Any]:
        asked.append((list(fixture_ids), at))
        return {7: dt.datetime(2026, 12, 24, 14, 5, tzinfo=dt.UTC)}
    monkeypatch.setattr(forecast_service, "last_said", last_said)
    monkeypatch.delenv(reading.OUTLOOK_SWITCH, raising=False)
    assert un.forecast_moments(None, [7, 8], at="now") == {} and asked == [], "off: nothing more is read"  # type: ignore[arg-type]
    monkeypatch.setenv(reading.OUTLOOK_SWITCH, "on")
    assert un.forecast_moments(None, [], at="now") == {} and asked == []  # type: ignore[arg-type]
    assert un.forecast_moments(None, [7, 8], at="now") == {7: "2026-12-24T14:05:00+00:00"} and asked == [([7, 8], "now")]  # type: ignore[arg-type]
    for source in (un, basic):
        assert "match_forecasts" not in Path(str(source.__file__)).read_text(encoding="utf-8"), "the forecast is read through its own service"
