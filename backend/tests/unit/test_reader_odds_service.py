"""RP-10.2 (IA-236): what the comparator of the reader's odds is given as its reference, without a database.

The prices are those of ``tests.reader_odds_cases`` (an invented match priced from a table of scores; nothing there imports the code). Here they
enter the service's own functions as prices in force, and:

* the consensus of every line is the one its definition gives, with the houses that price each selection;
* a line that gives the stake back is compared with the odds at which a stake neither wins nor loses under that rule;
* the service says, for the hundred cases, what the definitions say (the route is asked the same hundred in
  ``tests/integration/test_reader_odds_api.py``);
* after the kick-off nothing is compared; the switch needs the board's; nothing of the reader is kept, logged or repeated.
"""

from __future__ import annotations

import inspect
import re
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from fbi.api import switches, wellbeing_routes
from fbi.api.contracts import reader_odds as contract
from fbi.api.contracts.auth import Me
from fbi.api.problem import ApiError
from fbi.api.routers import reader_odds as route
from fbi.api.services import market_probs
from fbi.api.services import reader_odds as svc
from fbi.market import reader_odds as pure
from fbi.market.in_force import unify
from fbi.odds.quote_current import CurrentQuote
from tests import reader_odds_cases as rc

KO = datetime(2031, 3, 8, 20, 0, tzinfo=UTC)
NOW = KO - timedelta(hours=6)
SEEN = KO - timedelta(hours=10)


def quotes(*, exact: bool = False) -> list[CurrentQuote]:
    """The invented board as prices in force: one row per house, selection and provider id."""
    out: list[CurrentQuote] = []
    for g in rc.groups(exact=exact):
        _, period, subject = g.market.split(".")
        for bet, prices in (((g.bet_id, g.bet_name), g.prices), (g.shadow_bet, g.shadowed or {})):
            if bet is None:
                continue
            for house, row in prices.items():
                for (selection, line), odd in zip(g.selections, row, strict=True):
                    if odd is not None:
                        out.append(CurrentQuote(
                            bookmaker_id=rc.HOUSES[house][0], bookmaker=house, bet_id=bet[0], family="x", period=period, subject=subject,
                            kind=g.kind, has_line=line != 0.0, market_key=None, provider_name=bet[1], selection=selection,
                            line=Decimal(str(line)), odds=Decimal(odd), captured_at=SEEN, since=SEEN))
    return out


def a_board(*, exact: bool = False, kickoff: datetime = KO, scheduled: bool = True) -> svc.Board:
    return svc.Board(kickoff_at=kickoff, scheduled=scheduled, selections=svc.consensus(unify(quotes(exact=exact))))


@pytest.fixture()
def on(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(switches.READER_ODDS, "1")
    monkeypatch.setenv(switches.MARKET_PROBS, "1")
    monkeypatch.setattr(svc, "board", lambda conn, fixture_id: a_board())


def ask(case: rc.Case, *, at: datetime = NOW) -> dict[str, Any]:
    answer = svc.compare(None, 1, contract.ReaderOddsIn.model_validate(case.request), at=at)  # type: ignore[arg-type]
    assert answer.status == "ok"
    data: dict[str, Any] = answer.data.model_dump(mode="json")
    return data


# ── the reference ─────────────────────────────────────────────────────────────────────────────────────────


def test_the_consensus_of_every_line_is_the_one_its_definition_gives() -> None:
    found = a_board().selections
    wanted = rc.board()
    assert {(m, s, float(line)) for m, s, line in found} == set(wanted), "the selections some house prices, and no other"
    with_fair = 0
    for (market, selection, line), priced in found.items():
        fair, houses, _ = wanted[(market, selection, float(line))]
        assert priced.houses == houses, (market, selection, line)
        if fair is None:
            assert priced.fair_probability is None and priced.books == 0 and priced.as_of is None
        else:
            assert priced.fair_probability == pytest.approx(fair.probability, abs=1e-8) and priced.books == fair.books
            assert priced.as_of == SEEN
            with_fair += 1
    assert with_fair == 29, "25 selections with three houses or more and four with two"


def test_a_house_that_prices_one_side_only_is_a_house_of_the_selection_and_not_of_the_consensus() -> None:
    home = a_board().selections[(rc.AH, "Home", Decimal("-0.75"))]
    away = a_board().selections[(rc.AH, "Away", Decimal("0.75"))]
    assert home.houses == ("Bet365", "Betplay", "Betsson", "Pinnacle") and away.houses == ("Bet365", "Betplay", "Pinnacle")
    assert home.books == away.books == 3
    one_side = a_board().selections[(rc.OU, "Over", Decimal("4.5"))]
    assert one_side.houses == ("Bet365", "Betplay") and one_side.fair_probability is None, "one side only makes no consensus"
    assert (rc.OU, "Under", Decimal("4.5")) not in a_board().selections


def test_a_market_under_two_provider_ids_counts_each_house_once_with_the_lower_ids_price() -> None:
    priced = a_board().selections[(rc.CORNERS_DC, "1X", Decimal(0))]
    assert priced.houses == ("Bet365", "Betplay", "Betsson", "Pinnacle") and priced.books == 4
    shares = []
    for row in (("1.30", "1.22", "1.95"), ("1.33", "1.25", "2.00"), ("1.36", "1.27", "2.05"), ("1.28", "1.20", "1.90")):
        inverse = [1 / float(x) for x in row]
        shares.append(2 * inverse[0] / sum(inverse))
    assert priced.fair_probability == pytest.approx(sum(shares) / 4, abs=1e-12), "Bet365's 1.33 under 307, never its 1.10 under 339"


def test_a_line_that_gives_the_stake_back_is_compared_with_its_break_even_odds() -> None:
    """With the houses' prices to every decimal (the product keeps the thousandth of a price), the consensus of a whole or a quarter line is
    one over the odds at which a stake on it neither wins nor loses UNDER ITS RULE (the stake back, or half of it won or lost): that is the
    fair odds the reader is compared with."""
    board = a_board(exact=True).selections
    seen = 0
    for g in rc.groups(exact=True):
        if g.shadowed is not None:
            continue
        for selection, line in g.selections:
            priced = board.get((g.market, selection, Decimal(str(line))))
            if priced is None or priced.fair_probability is None:
                continue
            refund = any(abs(rc.settle(g.kind, selection, line, h, a)) < 1.0 for h, a in rc.scores())
            fair_odds = 1.0 / priced.fair_probability
            assert fair_odds == pytest.approx(rc.break_even(g.kind, selection, line), rel=5e-4), (g.market, selection, line)
            assert rc.expected_profit(g.kind, selection, line, fair_odds) == pytest.approx(0.0, abs=5e-4)
            if priced.books >= pure.MIN_HOUSES:
                got = pure.compare(fair_odds * 1.05, priced.fair_probability, books=priced.books)
                assert got.distance_pct == pytest.approx(5.0, abs=0.006) and got.fair_odds == pytest.approx(fair_odds, abs=0.0005)
            assert rc.expected_profit(g.kind, selection, line, fair_odds * 1.05) > 0 > rc.expected_profit(g.kind, selection, line, fair_odds * 0.95)
            seen += refund
    assert seen == 14, "goals 2 and 2,25, the handicaps -1, 0, -0,25 and -0,75 and the draw no bet: two selections each"


# ── the hundred cases, at the service ───────────────────────────────────────────────────────────────────────────


def test_the_cases_are_a_hundred_and_cover_every_answer() -> None:
    cases = rc.cases()
    assert len(cases) == 100 and [c.n for c in cases] == list(range(1, 101))
    assert len({(c.market, c.selection, c.line, c.odds, c.house) for c in cases}) == 100, "no case twice"
    by_reference = {r: sum(c.reference == r for c in cases) for r in ("suficiente", "insuficiente", "sin_dato")}
    assert by_reference == {"suficiente": 91, "insuficiente": 2, "sin_dato": 7}
    assert sum(c.status == "cuota_invalida" for c in cases) == 3
    assert sum(c.refund and c.reference == "suficiente" for c in cases) == 56, "fourteen selections of lines with the stake back, four odds each"
    assert {c.house_state for c in cases} == {"cotizada", "no_cotizada", "no_licenciada", "sin_casa"}
    assert sum(c.atypical for c in cases) == 11, "ten selections past the 25 % of an outlier and the highest price there is"
    assert sum(c.distance is not None and 20 < c.distance <= 25 for c in cases) == 5, "and five just short of it"
    assert min(c.odds for c in cases if c.status == "ok") == 1.01 and max(c.odds for c in cases if c.status == "ok") == 1000.0


@pytest.mark.usefixtures("on")
def test_the_service_and_the_definitions_agree_on_the_hundred_cases() -> None:
    wrong = {c.n: found for c in rc.cases() if (found := rc.differences(c, ask(c)))}
    assert not wrong, wrong


@pytest.mark.usefixtures("on")
def test_the_line_is_found_however_the_number_is_written() -> None:
    def reference(market: str, selection: str, line: float) -> str:
        return str(ask(rc.judge(0, market, selection, line, 2.0, None))["reference"])

    assert reference(rc.OU, "Over", 2.50) == reference(rc.OU, "Over", 2.5) == "suficiente"
    assert reference(rc.AH, "Home", -0.0) == reference(rc.AH, "Home", 0.0) == "suficiente", "minus zero is zero"
    assert reference(rc.AH, "Away", 1.0) == "suficiente" and reference(rc.AH, "Away", -1.0) == "sin_dato", "each side has its own line"
    assert reference(rc.OU, "Over", 2.5000001) == "sin_dato" and reference(rc.OU, "over", 2.5) == "sin_dato", "the board's own words"


@pytest.mark.usefixtures("on")
def test_the_answer_says_which_reference_it_read_and_how_old_it_is() -> None:
    first = rc.cases()[0]
    data = ask(first)
    assert data["version"] == "reader-odds-v2" and data["reference"] == "suficiente" and data["books"] == 4
    assert datetime.fromisoformat(data["reference_as_of"].replace("Z", "+00:00")) == SEEN and data["reference_age_minutes"] == 240
    assert data["fair_odds"] == round(1 / first.fair_probability, 3)  # type: ignore[operator]
    assert ask(first, at=SEEN - timedelta(minutes=5))["reference_age_minutes"] == 0, "never a negative age"
    two_houses = ask(next(c for c in rc.cases() if c.reference == "insuficiente"))
    assert two_houses["books"] == 2 and two_houses["fair_probability"] is None and two_houses["reference_age_minutes"] == 240
    assert two_houses["implied_probability"] is not None, "what the reader's own odds imply needs no reference"


@pytest.mark.usefixtures("on")
def test_the_fair_odds_are_computed_as_the_board_of_prices_computes_them() -> None:
    """One figure: the board's ``implied.fair_odds`` (``market_probs._implied``) and the comparator's, from the same consensus."""
    for (market, selection, line), priced in a_board().selections.items():
        if priced.fair_probability is None or priced.as_of is None:
            continue
        shown = market_probs._implied((priced.fair_probability, priced.books, priced.as_of), NOW)
        case = rc.judge(0, market, selection, float(line), 2.0, None)
        data = ask(case)
        assert data["fair_odds"] == shown.fair_odds, (market, selection, line)
        if shown.fair_odds is not None:
            assert data["fair_probability"] == shown.value and data["books"] == shown.books
            assert data["reference_age_minutes"] == shown.age_minutes


def test_a_selection_the_houses_hold_all_but_certain_is_answered_and_never_an_error(monkeypatch: pytest.MonkeyPatch) -> None:
    """Three houses at 1.001 against 900, the ends of what a price can be: a consensus of 99.9 %. The answer says so."""
    monkeypatch.setenv(switches.READER_ODDS, "1")
    monkeypatch.setenv(switches.MARKET_PROBS, "1")
    rows = [CurrentQuote(bookmaker_id=n, bookmaker=f"Casa {n}", bet_id=5, family="goals", period="FT", subject="match", kind="over_under",
                         has_line=True, market_key="OU", provider_name="Goals Over/Under", selection=selection, line=Decimal("9.5"),
                         odds=Decimal(odds), captured_at=SEEN, since=SEEN)
            for n in (1, 2, 3) for selection, odds in (("Under", "1.001"), ("Over", "900"))]
    board = svc.Board(kickoff_at=KO, scheduled=True, selections=svc.consensus(unify(rows)))
    monkeypatch.setattr(svc, "board", lambda conn, fixture_id: board)
    sure = ask(rc.Case(0, rc.OU, "Under", 9.5, 1.01, None, "ok", "suficiente", "sin_casa", None, None, None, None, None, 3))
    by_hand = rc.without_margin({0: 1 / 1.001, 1: 1 / 900}, 1.0)
    assert sure["reference"] == "suficiente" and sure["fair_probability"] == round(by_hand[0], 4) == 0.9989 and not sure["atypical"]
    assert sure["fair_odds"] == round(1 / by_hand[0], 3) == 1.001
    long_shot = ask(rc.Case(0, rc.OU, "Over", 9.5, 1000.0, None, "ok", "suficiente", "sin_casa", None, None, None, None, None, 3))
    assert long_shot["fair_odds"] == pytest.approx(1 / by_hand[1], rel=1e-3) and long_shot["fair_probability"] == round(by_hand[1], 4) == 0.0011


# ── when nothing is compared ───────────────────────────────────────────────────────────────────────────────


def test_after_the_kick_off_the_calculation_compares_nothing() -> None:
    late = pure.compare(6.0, 0.4, books=5, before_kickoff=False)
    assert (late.status, late.reference) == ("ok", "fuera_de_plazo")
    assert late.fair_odds is None and late.distance_pct is None and late.margin_points is None
    assert late.implied_probability == 0.1667
    assert "saque" in late.note_es and "kick-off" in late.note_en
    assert pure.compare(0.5, 0.4, books=5, before_kickoff=False).status == "cuota_invalida", "odds that are no price are said first"
    assert pure.compare(2.0, 0.4, books=5).reference == "suficiente", "before the kick-off unless the caller says otherwise"


@pytest.mark.parametrize(("at", "scheduled", "reference"), [
    (KO - timedelta(seconds=1), True, "suficiente"),
    (KO, True, "fuera_de_plazo"),
    (KO + timedelta(minutes=30), True, "fuera_de_plazo"),
    (NOW, False, "fuera_de_plazo"),
])
def test_the_service_compares_only_a_scheduled_match_before_its_kick_off(monkeypatch: pytest.MonkeyPatch, at: datetime, scheduled: bool,
                                                                       reference: str) -> None:
    monkeypatch.setenv(switches.READER_ODDS, "1")
    monkeypatch.setenv(switches.MARKET_PROBS, "1")
    monkeypatch.setattr(svc, "board", lambda conn, fixture_id: a_board(scheduled=scheduled))
    data = ask(rc.cases()[0], at=at)
    assert data["reference"] == reference
    if reference == "fuera_de_plazo":
        assert data["fair_odds"] is None and data["fair_probability"] is None and data["distance_pct"] is None
        assert data["margin_points"] is None and data["books"] == 0 and data["reference_as_of"] is None
        assert data["implied_probability"] is not None and data["house"] == "cotizada"


# ── the door ─────────────────────────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(("own", "boards", "expected"), [
    (None, None, False), (None, "1", False), ("1", None, False), ("1", "0", False), ("0", "1", False), ("maybe", "1", False),
    ("1", "1", True), ("on", "true", True),
])
def test_the_switch_is_off_unless_the_owner_turns_it_on_and_the_board_is_open(monkeypatch: pytest.MonkeyPatch, own: str | None,
                                                                            boards: str | None, expected: bool) -> None:
    for name, value in ((switches.READER_ODDS, own), (switches.MARKET_PROBS, boards)):
        if value is None:
            monkeypatch.delenv(name, raising=False)
        else:
            monkeypatch.setenv(name, value)
    assert switches.reader_odds_on() is expected
    monkeypatch.setattr(svc, "board", lambda conn, fixture_id: a_board())
    if expected:
        assert ask(rc.cases()[0])["status"] == "ok"
    else:
        with pytest.raises(ApiError) as refused:
            ask(rc.cases()[0])
        assert refused.value.status == 404 and refused.value.code == "not_found"


def test_the_owner_finds_the_switch_in_the_servers_template_and_in_the_map_of_switches() -> None:
    backend = Path(__file__).resolve().parents[2]
    template = (backend / "deploy" / "vps" / "app.env.example").read_text(encoding="utf-8")
    assert re.search(rf"^# {switches.READER_ODDS}=0$", template, re.M), "born off: its line is a comment"
    owner_map = (backend / "docs" / "owner" / "INTERRUPTORES_UX.md").read_text(encoding="utf-8")
    row = next(line for line in owner_map.splitlines() if line.startswith(f"| `{switches.READER_ODDS}` |"))
    assert "`FBI_MARKET_PROBS`" in row and "El dueño" in row, "the map says what it needs and who turns it on"


def test_the_session_says_it_and_a_reader_in_solo_futbol_never_gets_it() -> None:
    assert Me.model_fields["reader_odds"].default is False
    assert wellbeing_routes.blocked("POST", "/matches/7/reader-odds"), "the call is a price: 403 for a reader who chose to see none"
    assert not wellbeing_routes.mixed("POST", "/matches/7/reader-odds") and not wellbeing_routes.open_("POST", "/matches/7/reader-odds")


# ── what the reader sends, and what is done with it ────────────────────────────────────────────────────────────────────


def test_what_the_reader_sends_is_one_selection_of_the_board_and_odds() -> None:
    good = {"market": rc.OU, "selection": "Over", "line": 2.5, "odds": 1.9}
    assert contract.ReaderOddsIn.model_validate(good).house is None
    assert contract.ReaderOddsIn.model_validate({k: v for k, v in good.items() if k != "line"}).line == 0.0
    for bad in ({**good, "user_id": 3}, {**good, "save": True}, {k: v for k, v in good.items() if k != "odds"},
                {**good, "odds": 0}, {**good, "odds": -2}, {**good, "odds": float("nan")}, {**good, "odds": float("inf")},
                {**good, "odds": 1e7}, {**good, "line": float("nan")}, {**good, "line": 1e4}, {**good, "market": "Goals Over/Under"},
                {**good, "market": "a.b"}, {**good, "market": "x" * 70 + ".FT.match"}, {**good, "selection": ""},
                {**good, "selection": "x" * 41}, {**good, "house": "x" * 61}):
        with pytest.raises(ValidationError):
            contract.ReaderOddsIn.model_validate(bad)
    for market in {g.market for g in rc.groups()} | {"bet_901.FT.match", "goals_over_under.1H.home", "result_1x2.INTERVAL.match"}:
        assert re.fullmatch(contract.MARKET_PATTERN, market), market


def test_the_answer_has_no_field_that_recommends_or_repeats_what_was_sent() -> None:
    fields = set(contract.ReaderOddsComparison.model_fields)
    assert fields == {"version", "status", "reference", "house", "implied_probability", "fair_probability", "fair_odds", "distance_pct",
                      "margin_points", "atypical", "books", "reference_as_of", "reference_age_minutes", "note_es", "note_en"}
    schema = contract.ReaderOddsComparison.model_json_schema()
    assert schema["properties"]["house"]["enum"] == ["cotizada", "no_cotizada", "no_licenciada", "sin_casa"], "the state of the house, never its name"
    words = " ".join([*fields, *(str(p.get("description", "")) for p in schema["properties"].values())]).lower()
    for word in ("value bet", "apuesta de valor", "conviene", "recomendamos", "edge", "pick", "ev ", "kelly", "stake"):
        assert word not in words, word


@pytest.mark.usefixtures("on")
def test_no_answer_recommends_and_the_notes_are_the_calculations() -> None:
    said = {(ask(c)["note_es"], ask(c)["note_en"]) for c in rc.cases()}
    assert said == {pure._NOTES[k] for k in ("ok", "atipica", "insuficiente", "sin_dato", "cuota_invalida")}
    late = pure._NOTES["fuera_de_plazo"]
    for es, en in (*said, late):
        text = f"{es} {en}".lower().replace("no es una recomendación", "").replace("it is not a recommendation", "")
        for word in ("conviene", "apuesta segura", "valor", "recomend", "deberías", "should bet", "worth", "bargain", "ganga", "oportunidad"):
            assert word not in text, (word, text)


@pytest.mark.usefixtures("on")
def test_odds_far_above_the_fair_ones_come_back_with_their_figures_and_a_caution() -> None:
    far = next(c for c in rc.cases() if c.atypical and c.odds < 10)
    data = ask(far)
    assert data["atypical"] is True and data["reference"] == "suficiente" and data["distance_pct"] > 25
    assert data["note_es"] == pure._NOTES["atipica"][0] and "compruébalo" in data["note_es"]
    near = next(c for c in rc.cases() if c.distance is not None and 20 < c.distance <= 25)
    assert ask(near)["atypical"] is False and ask(near)["note_es"] == pure._NOTES["ok"][0]


def test_nothing_of_the_reader_is_written_logged_or_kept() -> None:
    """The service and the route hold no statement that writes and no logger; what is kept between calls is the match's consensus, keyed by
    the match alone; the limit keeps times by account."""
    for module in (svc, route):
        source = inspect.getsource(module)
        code = "\n".join(line for line in source.split('"""')[2::2])  # the code, without the docstrings
        for forbidden in ("INSERT", "UPDATE ", "DELETE", "structlog", "logging", "log.", "print(", "commit(", "open("):
            assert forbidden not in code, (module.__name__, forbidden)
    assert list(inspect.signature(svc.board).parameters) == ["conn", "fixture_id"], "the kept answer is keyed by the match alone"
    assert hasattr(svc.board, "recompute") and svc.CACHE_SECONDS == market_probs.CACHE_SECONDS == 60, "kept as long as the board of prices"
    assert "shared" not in inspect.getsource(svc.compare), "the comparison itself is never kept"
    assert "body" not in inspect.signature(svc.board).parameters
    assert "LIMIT.allow(str(principal.user_id))" in inspect.getsource(route.door), "the limit keeps times by account id and nothing else"
    assert list(inspect.signature(route.door).parameters) == ["principal"], "the door never sees what the reader sent"
    assert route.router.routes[0].methods == {"POST"}, "POST: the odds travel in the body, never in an address"  # type: ignore[attr-defined]


def test_the_limit_is_thirty_a_minute_for_each_account() -> None:
    route.LIMIT.reset()
    try:
        assert all(route.LIMIT.allow("7") for _ in range(30)) and not route.LIMIT.allow("7")
        assert route.LIMIT.allow("8"), "another account is not stopped"
    finally:
        route.LIMIT.reset()
