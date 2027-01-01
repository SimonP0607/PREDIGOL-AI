"""IA-668, the seal of a match: what the page said beside every price goes in and comes out the same, and a block nobody could read never passes for an empty one."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest

from fbi.api.contracts.intelligence.base import Freshness, ItemList, Missing, Probability
from fbi.api.contracts.intelligence.market_probs import (
    Implied,
    MarketMarksPrivate,
    MarketProbsPrivate,
    ParlayFlag,
    SelectionMarksPrivate,
)
from fbi.api.contracts.intelligence.stats_profile import Ref
from fbi.api.contracts.reading import (
    NarrativeSection,
    NarrativeSentence,
    NarrativeSource,
    ReadingNarrative,
)
from fbi.api.services.aftermath import seal
from fbi.api.services.story import Fact
from fbi.chronicle import seal_job
from fbi.picks.ideas.sheet import Expected, Told

AT = datetime(2026, 12, 31, 12, 0, tzinfo=UTC)
KO = AT + timedelta(minutes=8)
NONE = Missing(missing_reason="sin_datos")


def said(p: float, origin: str = "reader_lines-v1", at: datetime = AT) -> Probability:
    return Probability.of(p, calibration="calibrada", as_of=at, origin=origin, evaluation=NONE, evaluation_version=NONE, interval=NONE)


def houses(p: float, n: int) -> Implied:
    return Implied(value=p, pct=round(p * 100), books=n, as_of=AT, method="shin_media_casas")


def marks(selection: str, line: float, odds: float, *, page: float | None = None, shadow: float | None = None, books: tuple[float, int] | None = None) -> SelectionMarksPrivate:
    return SelectionMarksPrivate(selection=selection, line=line, best_odds=odds, bookmaker="Casa 1", model=NONE if page is None else said(page), implied=NONE if books is None else houses(*books),
                                 history=NONE, parlay=ParlayFlag(allowed=False, reason="sin_cobertura"), model_shadow=NONE if shadow is None else said(shadow, "family-v1"))


def market(key: str, unit: str, kind: str, *selections: SelectionMarksPrivate) -> MarketMarksPrivate:
    _, period, subject = key.split(".")
    return MarketMarksPrivate(key=key, unit=unit, category="goals", kind=kind, period=period, subject=subject, state="evaluable", state_reason="validado", rule_key="goals_ft@v1",
                              model_origin="reader_lines-v1", distribution=NONE, selections=list(selections), distribution_shadow=NONE)


def page(*markets: MarketMarksPrivate) -> MarketProbsPrivate:
    return MarketProbsPrivate(fixture_id=1, kickoff_at=KO, home=Ref(id=10, name="Local"), away=Ref(id=20, name="Visitante"), catalog_version="market-states-v1",
                              markets=ItemList[MarketMarksPrivate](items=list(markets)), freshness=Freshness(generated_at=AT, stale=False))


def test_what_the_page_said_beside_each_price_comes_out_as_it_went_in() -> None:
    answer = page(
        market("over_under.FT.match", "OU", "over_under", marks("Over", 2.5, 1.66, page=0.62, books=(0.6, 11)), marks("Under", 2.5, 2.4, page=0.38, books=(0.4, 11)),
               marks("Over", 2.25, 1.5, page=0.6789, shadow=0.7), marks("Over", 9.5, 51.0)),
        market("corners_over_under.1H.match", "CORNERS_OU_1H", "over_under", marks("Over", 4.5, 2.07, shadow=0.4594)),
        market("bet_9.FT.match", "bet_9", "other", marks("Nadie dice nada", 0, 9.0)))
    kept = seal.figures(answer)
    assert [m["unit"] for m in kept] == ["OU", "CORNERS_OU_1H"], "a market nobody says anything of is left out"
    assert kept[0]["rows"] == {"Over": [[2.5, 6200, None, 6000, 11, 1.66], [2.25, 6789, 7000, None, None, 1.5]], "Under": [[2.5, 3800, None, 4000, 11, 2.4]]}
    assert (kept[0]["by"], kept[0]["at"], kept[0]["rule"], kept[1]["by"], kept[1]["at"]) == (["reader_lines-v1"], AT.isoformat(), "goals_ft@v1", [], None)
    out = list(seal.lines({"figures": kept}))
    assert [(x.unit, x.selection, x.line, x.page, x.evaluation, x.houses, x.houses_in, x.odds) for x in out] == [
        ("OU", "Over", Decimal("2.5"), 0.62, None, 0.6, 11, 1.66), ("OU", "Over", Decimal("2.25"), 0.6789, 0.7, None, 0, 1.5), ("OU", "Under", Decimal("2.5"), 0.38, None, 0.4, 11, 2.4),
        ("CORNERS_OU_1H", "Over", Decimal("4.5"), None, 0.4594, None, 0, 2.07)]
    assert (out[3].period, out[3].subject) == ("1H", "match")


def test_a_seal_without_its_figures_has_no_lines() -> None:
    assert list(seal.lines({"figures": seal.missing("no_se_pudo_leer")})) == [] and list(seal.lines({})) == []


def test_a_block_nobody_could_read_never_passes_for_an_empty_one() -> None:
    blocks: dict[str, Any] = {key: [] for key in seal.BLOCKS}
    whole = seal.whole_sheet({**blocks, "chronicle": seal.nobody("sin_cronica")})
    assert list(whole) == list(seal.BLOCKS) and not any(seal.is_missing(b) for b in whole.values())
    assert seal.is_empty(whole["chronicle"]) and not seal.is_missing(whole["chronicle"]) and not seal.is_empty(whole["picks"])
    holed = seal.whole_sheet({**blocks, "picks": None})
    assert seal.is_missing(holed["picks"]) and seal.is_empty(holed["picks"])
    assert seal.is_missing(seal.whole_sheet({})["match"])


def test_the_page_s_own_forecast_is_kept_market_by_market_with_whose_it_is() -> None:
    row = {"line": Decimal("2.5"), "calibration": "CALIBRATED", "model_name": "poisson", "basis": "champion", "figure_label": "calibrated_with_market", "known_at": AT, "data_cutoff_ts": AT - timedelta(hours=1)}
    kept = seal.stated([{**row, "market_key": "OU", "selection": "Over", "p": Decimal("0.614733")}, {**row, "market_key": "OU", "selection": "Under", "p": Decimal("0.385267")},
                        {**row, "market_key": "1X2", "line": Decimal(0), "selection": "Home", "p": Decimal("0.5"), "calibration": "UNCALIBRATED"}])
    assert [(k["market"], k["line"], k["p"], k["calibrated"]) for k in kept] == [("1X2", 0, {"Home": 5000}, False), ("OU", 2.5, {"Over": 6147, "Under": 3853}, True)]
    assert (kept[1]["model"], kept[1]["known_at"], kept[1]["data_at"]) == ("poisson", AT.isoformat(), (AT - timedelta(hours=1)).isoformat())


def test_what_the_closing_paragraph_has_to_tell() -> None:
    assert seal.expects({"1X2": Expected("home", 0.4799), "OU": Expected("over", 0.5872, 2.5)}, [("corners", False, 10.5, 0.6144)]) == {
        "1X2": {"outcome": "home", "line": None, "p": 4799}, "OU": {"outcome": "over", "line": 2.5, "p": 5872}, "corners": {"outcome": "under", "line": 10.5, "p": 6144}}


def chronicle() -> ReadingNarrative:
    es = [NarrativeSection(key="home", sentences=[NarrativeSentence(text="Llega sin Luke Shaw.", refs=["P:absences.home.1"]), NarrativeSentence(text="Cambió de técnico.", refs=["E:7"])]),
          NarrativeSection(key="outlook", sentences=[NarrativeSentence(text="Lo más probable es que gane.", refs=["P:forecast.1X2", "P:form.home"]),
                                                     NarrativeSentence(text="Es lo que PrediGol ve más probable.", refs=["P:forecast.1X2"])])]
    en = [es[0], NarrativeSection(key="outlook", sentences=[NarrativeSentence(text="A win is the likeliest.", refs=["P:forecast.1X2"]), NarrativeSentence(text="It is what PrediGol sees.", refs=[
        "P:forecast.1X2"])])]
    return ReadingNarrative(version="user-narrative-v3", written_at=AT, data_at=AT, es=es, en=en, sources=[NarrativeSource(name="Un diario")])


def test_the_chronicle_that_was_on_the_page_and_how_it_closed() -> None:
    kept = seal.chronicle(chronicle())
    assert kept is not None and seal.chronicle(None) is None
    assert (kept["level"], kept["sections"], kept["sentences"], kept["outlets"], kept["with_news"], kept["announced"]) == ("full", ["home", "outlook"], 4, 1, 1, ["1X2"])
    assert kept["outlook"][0] == {"es": "Lo más probable es que gane.", "en": "A win is the likeliest.", "refs": ["P:forecast.1X2", "P:form.home"]}


def test_who_was_out_is_one_row_a_man_whoever_says_it() -> None:
    packet = {"absences": {"home": {"players": [{"player_id": 55, "name": "Luke Shaw", "key": True, "first_choice_gk": False, "reason": "Injury", "minutes_share": 0.7},
                                                {"player_id": 56, "name": "Tom Heaton", "key": False, "first_choice_gk": True, "reason": "Knock"}, {"name": "Sin número"}]}, "away": None}}
    facts = [Fact(section="home", code="absence", params={"side": "home", "player": "Luke Shaw", "status": "out"}, ref="P:absences.home.1"), Fact(section="home", code="absence", params={"side": "home", "player": "Tom Heaton", "status": "doubt"}, ref="P:absences.home.2")]
    news = [Told("home", 55, "Luke Shaw", False, "lesión", "E:9", firm=True, back=True), Told("away", 70, "Mohamed Salah", True, "lesión", "E:8", mark="starter", weighed=True, firm=True)]
    kept = {(a["side"], a["id"]): a for a in seal.absences(packet, facts, news, chronicle())}
    assert set(kept) == {("home", 55), ("home", 56), ("away", 70)}
    shaw, heaton, salah = kept[("home", 55)], kept[("home", 56)], kept[("away", 70)]
    assert (shaw["level"], shaw["from"], shaw["told"], shaw["key"]) == ("doubt", ["informe", "noticias"], True, True), "the report has him out and the news say he can play"
    assert (heaton["level"], heaton["told"], heaton["keeper"], heaton["minutes"]) == ("doubt", False, True, None)
    assert (salah["level"], salah["from"], salah["firm"], salah["key"], salah["told"]) == ("out", ["noticias"], True, True, False)
    assert seal.absences({}, (), (), None) == []


def man(player: int, position: str, p: float, side: str = "home") -> dict[str, Any]:
    return {"side": side, "player": player, "position": position, "p_start": Decimal(str(p)), "known_at": AT, "version": "lineup-estimate-v1", "lineup_confirmed": False}


def test_the_eleven_expected_has_one_keeper() -> None:
    men = [man(1, "G", 0.9), man(2, "G", 0.88), *(man(n, "D", 0.95 - n / 100) for n in range(3, 16))]
    assert [m["player"] for m in seal.likeliest(men)] == [1, *range(3, 13)]
    kept = seal.line_ups([{"side": "away", "seen_at": AT, "formation": "4-4-2", "coach": "Un técnico", "coach_id": 3, "eleven": [5, 4], "bench": None}], men)
    assert kept["home"]["official"] is None and kept["home"]["expected"]["eleven"][0] == [1, 9000] and len(kept["home"]["expected"]["eleven"]) == 11
    assert kept["away"] == {"official": {"seen_at": AT.isoformat(), "formation": "4-4-2", "coach": "Un técnico", "coach_id": 3, "eleven": [4, 5], "bench": []}, "expected": None}


@pytest.mark.parametrize(("minutes", "sealed", "complete", "asks"), [
    (51, None, None, False), (50, None, None, True), (30, 45, True, False), (30, 45, False, False), (9, 45, True, False), (8, 45, True, True), (6, 8, True, False), (6, 7.5, False, True), (0, None, None, False),
    (-3, None, None, False)])
def test_when_a_match_asks_for_its_seal(minutes: float, sealed: float | None, complete: bool | None, asks: bool) -> None:
    """Once in reserve, once at the last look, and again only while a block is missing. Never from the kick-off on."""
    at = KO - timedelta(minutes=minutes)
    assert seal_job.asks(KO, None if sealed is None else KO - timedelta(minutes=sealed), complete, at) is asks


@pytest.mark.parametrize(("word", "mode"), [(None, "on"), ("", "on"), ("on", "on"), ("off", "off"), ("0", "off"), ("OFF", "off")])
def test_it_is_on_unless_somebody_says_off(word: str | None, mode: str) -> None:
    assert seal_job.mode({} if word is None else {seal_job.SWITCH: word}) == mode
