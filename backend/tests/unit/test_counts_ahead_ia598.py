"""The prices of the counts a day before a match (IA-598, ``counts-ahead-v1``) and the reading of its protocol: the parts that need no database.

What is held here: the rule weighs a price with one probability made of two and takes one per match, the first time there is one; it was registered
before its data and says the same numbers as the code; a line a house took down does not count; and a look is refused until its sample is there, reads a
sample fixed beforehand and says one of three words."""

from __future__ import annotations

import random
from collections.abc import Mapping
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any

import psycopg
import pytest
from scripts import ia_counts_ahead as tool

from fbi.familylevel import match_job
from fbi.picks import counts_ahead as rule
from fbi.research import protocol

D = Decimal
KICKOFF = datetime(2027, 1, 10, 15, tzinfo=UTC)
FINGERPRINT = "43b60063bbabe0af5df9ed28d626fce464078a00f34c1a601ea9d97426dd2a79"


def offer(worth: float = 1.05, *, hours: float = 48, unit: str = "CORNERS_OU", line: str = "9.5", selection: str = "Over", odds: float = 2.0, houses: int = 3) -> rule.Offer:
    """An offer that is worth so much: both sides say the same."""
    p = worth / odds
    return rule.Offer(unit, D(line), selection, p, p, houses, odds, odds - 0.05, KICKOFF - timedelta(hours=hours))


# ── the rule ─────────────────────────────────────────────────────────────────────────────────────────────────────────────────────

def test_the_two_make_one_probability_between_them_nearer_to_ours() -> None:
    assert rule.pooled(0.4, 0.4) == pytest.approx(0.4) and rule.pooled(0.6, 0.5) == pytest.approx(0.5605, abs=1e-4)
    assert 0.55 < rule.pooled(0.6, 0.5) < 0.6 and rule.pooled(0.6, 0.5) + rule.pooled(0.4, 0.5) == pytest.approx(1.0), "the same bet said from its other side"
    assert 0 < rule.pooled(0.0, 1.0) < 1


@pytest.mark.parametrize(("change", "ok"), [
    ({}, True), ({"worth": 1.019}, False), ({"worth": 1.0201}, True), ({"odds": 1.29}, False), ({"odds": 1.30}, True), ({"odds": 2.6}, False), ({"houses": 2}, False),
    ({"hours": 60}, False), ({"hours": 59.9}, True), ({"hours": 15}, True), ({"hours": 14.9}, False), ({"line": "9"}, False), ({"line": "9.25"}, False),
    ({"unit": "OU"}, False), ({"unit": "CARDS_OU_HOME", "line": "1.5"}, True), ({"unit": "CORNERS_1X2", "line": "0", "selection": "Home"}, True),
    ({"unit": "CORNERS_1X2", "line": "0", "selection": "Draw"}, False), ({"selection": "Exactly"}, False)])
def test_what_the_rule_reads(change: dict[str, Any], ok: bool) -> None:
    assert rule.qualifies(offer(**change), KICKOFF) is ok


def test_one_per_match_the_first_time_there_is_one_and_the_one_worth_the_most() -> None:
    early, better, later = offer(1.03, hours=48, line="8.5"), offer(1.06, hours=47.5, line="9.5"), offer(1.20, hours=24, line="10.5")
    assert rule.first([later, better, early], KICKOFF) == better, "the pages of one answer are one answer; what comes a day later is not waited for"
    assert rule.first([offer(1.5, hours=70), offer(1.01, hours=48), later], KICKOFF) == later and rule.first([offer(1.0)], KICKOFF) is None and rule.first([], KICKOFF) is None


# ── the protocol ─────────────────────────────────────────────────────────────────────────────────────────────────────────────────

def test_it_is_registered_before_its_first_match_and_says_the_numbers_of_the_code() -> None:
    p = protocol.require(tool.PROTOCOL)
    assert protocol.fingerprint(p) == FINGERPRINT == protocol.stamp(tool.PROTOCOL)["fingerprint"]
    assert p.registered_on == "2026-12-27" and datetime(2026, 12, 29, 5, tzinfo=UTC) == tool.SINCE and "29-dic-2026 a las 05:00 UTC" in p.data
    assert "Prospectivo" in p.split and rule.VERSION in p.title and rule.VERSION in p.unit and rule.FIGURES in p.data and rule.FIGURES == match_job.VERSION
    assert (timedelta(hours=60), timedelta(hours=15)) == (rule.EARLIEST, rule.LATEST) and "entre 60 y 15 horas" in p.data and "tres casas" in p.data and rule.HOUSES == 3
    assert [m for m, _, _ in tool.LOOKS] == [450, 900] and "450" in p.min_sample and "900" in p.min_sample and "14 y 28 días" in p.min_sample
    assert "2,80" in p.pass_rule and "1,98" in p.pass_rule and "no publica nada" in p.pass_rule and "decisión suya" in p.pass_rule
    assert "no cuenta aquí" in p.question and rule.__doc__ is not None and tool.PROTOCOL in rule.__doc__


# ── what is read ─────────────────────────────────────────────────────────────────────────────────────────────────────────────────

def quote(house: int, selection: str, odds: str, *, at: datetime, line: str = "9.5", unit: str = "CORNERS_OU", kind: str = "over_under", fixture: int = 1) -> dict[str, Any]:
    return {"fixture_id": fixture, "captured_at": at, "market_key": unit, "kind": kind, "bookmaker_id": house, "selection": selection, "line": D(line), "odds_decimal": D(odds)}


def test_each_answer_is_read_on_its_own_and_only_with_whole_lines() -> None:
    first, second = KICKOFF - timedelta(hours=48), KICKOFF - timedelta(hours=24)
    rows = [quote(h, s, o, at=first) for h in (1, 2, 3) for s, o in (("Over", "1.90"), ("Under", "1.90"))]
    rows += [quote(1, "Over", "2.30", at=first, line="10.5"), quote(4, "Over", "2.05", at=first), quote(4, "Under", "1.75", at=first)]
    rows += [quote(h, s, o, at=second, line="10.5") for h in (1, 2) for s, o in (("Over", "2.00"), ("Under", "1.80"))]
    found = tool.answers(rows)[1]
    line = found[first][("CORNERS_OU", D("9.5"), "Over")]
    assert line.houses == 4 and line.odds == (2.05, 1.9, 1.9, 1.9) and 0.48 < line.fair < 0.5
    assert ("CORNERS_OU", D("10.5"), "Over") not in found[first], "one side of a line is not a price"
    assert set(found[second]) == {("CORNERS_OU", D("10.5"), "Over"), ("CORNERS_OU", D("10.5"), "Under")}, "9.5 was taken down a day later"


def test_the_figure_of_an_offer_is_the_last_one_known_when_its_price_came() -> None:
    came = KICKOFF - timedelta(hours=48)
    stated = tool.figures([{"fixture_id": 1, "market_key": "CORNERS_OU", "line": D("9.50"), "selection": "Over", "p": p, "known_at": came + timedelta(hours=h)}
                           for h, p in ((-10, 0.50), (-1, 0.60), (3, 0.90))])[1]
    rows = [quote(h, s, o, at=came) for h in (1, 2, 3) for s, o in (("Over", "1.95"), ("Under", "1.85"))]
    (o,) = tool.offers(tool.answers(rows)[1], stated)
    assert (o.ours, o.odds, o.second, o.houses, o.captured_at) == (0.60, 1.95, 1.95, 3, came) and rule.first([o], KICKOFF) == o
    assert tool.as_of(stated[("CORNERS_OU", D("9.5"), "Over")], came - timedelta(days=1)) is None, "there was none yet"
    assert tool.offers(tool.answers(rows)[1], {}) == []


# ── the look ─────────────────────────────────────────────────────────────────────────────────────────────────────────────────────

def played(n: int, *, theirs: float = 0.49, truth: float = 0.55, days: int = 40, close: float | None = 0.51, seed: int = 598) -> list[tool.Graded]:
    draw = random.Random(seed)
    return [tool.Graded(date(2027, 1, 1) + timedelta(days=i * days // n), "CORNERS_OU" if i % 2 else "CARDS_OU", draw.random() < truth, theirs, 2.03, 1.93, close) for i in range(n)]


def test_a_look_is_due_with_its_matches_and_its_days() -> None:
    assert tool.look_of(played(449)) is None and tool.look_of(played(450)) == (1, 2.80) and tool.look_of(played(900)) == (2, 1.98)
    assert tool.look_of(played(900, days=13)) is None and tool.look_of(played(900, days=20)) == (1, 2.80), "a busy week is not a sample"


def test_the_verdict_is_the_one_the_protocol_wrote() -> None:
    good = tool.reading(played(1200), look=2, reach=1.98)
    assert good["matches"] == 900 and good["verdict"] == "PASA" and good["z"] > 1.98 and good["yield_best"][0] > 0 and good["value_at_close"][0] == pytest.approx(0.0353, abs=1e-3)
    low, high = good["interval"]
    assert low < good["difference"] < high and good["interval"] == tool.reading(played(1200), look=2, reach=1.98)["interval"], "the draws are the ones of the seed"
    assert good["stamp"]["protocol"] == tool.PROTOCOL and set(good["by_unit"]) == {"CORNERS_OU", "CARDS_OU"}
    assert tool.reading(played(900, truth=0.49), look=2, reach=1.98)["verdict"] == "NO PASA"
    assert tool.reading(played(900, close=0.48), look=2, reach=1.98)["verdict"] == "NO PASA", "what was taken was worth less than its price at the close"
    assert tool.reading(played(450, truth=0.51), look=1, reach=2.80)["verdict"] in ("SIGUE", "NO PASA") and tool.reading(played(450, truth=0.40), look=1, reach=2.80)["verdict"] == "NO PASA"


def test_the_matches_of_one_day_share_the_day() -> None:
    d = date(2027, 1, 1)
    apart = tool.by_day([(d + timedelta(days=i), float(i % 2)) for i in range(100)])
    together = tool.by_day([(d + timedelta(days=i // 10), float(i // 10 % 2)) for i in range(100)])
    assert apart[0] == together[0] == 0.5 and apart[1] == pytest.approx(0.05) and together[1] > 3 * apart[1]


class Fake:
    """A connection that knows the queries of the tool and nothing else."""

    def __init__(self, given: Mapping[str, list[dict[str, Any]]]) -> None:
        self.given, self.last, self.asked = given, [], []  # type: ignore[var-annotated]

    def __enter__(self) -> Fake:
        return self

    def __exit__(self, *_: object) -> None: ...

    def execute(self, sql: str, params: Mapping[str, Any]) -> Fake:
        self.asked.append((sql, dict(params)))
        self.last = self.given[sql]
        return self

    def fetchall(self) -> list[dict[str, Any]]:
        return self.last


def world(status: str) -> Fake:
    came, last = KICKOFF - timedelta(hours=48), KICKOFF - timedelta(minutes=50)
    prices = [quote(h, s, o, at=came) for h in (1, 2, 3) for s, o in (("Over", "1.95"), ("Under", "1.85"))]
    return Fake({
        tool._MATCHES: [{"id": 1, "kickoff_at": KICKOFF, "competition": "Liga", "home": "Uno", "away": "Dos"}] if status else [],
        tool.QUOTES_SQL: prices, tool.CLOSE_SQL: [{**r, "captured_at": last, "odds_decimal": D("1.75") if r["selection"] == "Over" else D("2.05")} for r in prices],
        tool.FIGURES_SQL: [{"fixture_id": 1, "market_key": "CORNERS_OU", "line": D("9.50"), "selection": "Over", "p": 0.60, "known_at": came - timedelta(hours=1)}],
        tool.OUTCOMES_SQL: [{"fixture_id": 1, "corners_ft_home": 7, "corners_ft_away": 4}]})


def test_the_tool_says_what_it_would_choose_how_many_there_are_and_refuses_to_look_early(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    fake = world("scheduled")
    monkeypatch.setattr(psycopg, "connect", lambda *_, **kw: fake if "default_transaction_read_only=on" in kw["options"] else pytest.fail("not read only"))
    assert tool.main(["ahead", "--dsn", "x"], now=KICKOFF - timedelta(hours=40)) == tool.OK
    out = capsys.readouterr().out
    assert "con una cuota elegida: 1" in out and "1.95" in out and "Uno - Dos (Liga)" in out and "60,0 %" in out
    assert tool.main(["ahead", "--dsn", "x", "--json"], now=KICKOFF - timedelta(hours=40)) == tool.OK and '"unit": "CORNERS_OU"' in capsys.readouterr().out
    after = KICKOFF + timedelta(days=3)
    assert tool.main(["progress", "--dsn", "x"], now=after) == tool.OK
    said = capsys.readouterr().out
    assert "con una cuota elegida y su recuento: 1 en 1 días" in said and "%" not in said, "how many, never how they go"
    assert tool.main(["look", "--dsn", "x"], now=after) == tool.NOT_YET and "todavía no: 1 partidos" in capsys.readouterr().err
    assert next(p for s, p in fake.asked if s == tool._MATCHES and p["status"] == "finished")["since"] == tool.SINCE
    monkeypatch.setattr(tool, "LOOKS", ((1, 1, 2.80), (900, 28, 1.98)))
    assert tool.main(["look", "--dsn", "x"], now=after) == tool.OK and "Mirada 1: 1 partidos" in capsys.readouterr().out

    def broken(*_: object, **__: object) -> None:
        raise psycopg.OperationalError("secret")

    monkeypatch.setattr(psycopg, "connect", broken)
    assert tool.main(["ahead", "--dsn", "x"]) == tool.CANNOT and "secret" not in capsys.readouterr().err
