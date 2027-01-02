"""«Cómo le va a PrediGol» (plan UX, A12), the parts without a database: the tally and its sample rules, the margin, the
reasons and stops of a day without picks, the calibration's ranges, the window - and the source code's own guards: it
only reads, it never names the evaluation set or a client's table, and every published pick it counts is of the qualified
set."""

from __future__ import annotations

import re
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

import pytest

from fbi.api.services import transparency as service
from fbi.api.services import transparency_picks
from fbi.api.switches import TRANSPARENCY, transparency_open

SOURCE = Path(service.__file__).read_text(encoding="utf-8")
LIST = Path(transparency_picks.__file__).read_text(encoding="utf-8")
SCRIPT = (Path(__file__).resolve().parents[2] / "scripts" / "transparency_check.py").read_text(encoding="utf-8")


def rows(*pairs: tuple[str, str | None], odds: str = "2.00") -> list[dict[str, object]]:
    return [{"status": s, "profit": None if p is None else Decimal(p), "odds": Decimal(odds)} for s, p in pairs]


def test_a_tally_counts_like_mis_picks() -> None:
    c = service.count(rows(("WIN", "1.10"), ("LOSS", "-1"), ("HALF_WIN", "0.45"), ("HALF_LOSS", "-0.5"), ("PUSH", "0"),
                           ("VOID", "0"), ("PENDING", None)))
    assert (c.published, c.pending, c.won, c.lost, c.half_won, c.half_lost, c.push, c.void) == (7, 1, 1, 1, 1, 1, 1, 1)
    assert c.staked == 5, "a void is not a stake; a push is (it wins nothing)"
    assert c.profit == Decimal("0.05") and c.roi == Decimal("0.01")


def test_units_roi_and_margin_only_from_25_settled() -> None:
    small = service.tally_fields(service.count(rows(*[("WIN", "1")] * 24)))
    assert (small["settled"], small["units"], small["roi"], small["margin"], small["conclusive"]) == (
        24, None, None, None, False)
    enough = service.tally_fields(service.count(rows(*[("WIN", "1")] * 13, *[("LOSS", "-1")] * 12)))
    assert (enough["settled"], enough["units"], enough["roi"], enough["margin"]) == (
        25, Decimal("1.00"), Decimal("0.0400"), Decimal("0.2000"))
    assert not enough["conclusive"]
    assert service.tally_fields(service.count(rows(*[("LOSS", "-1")] * 100)))["conclusive"]


@pytest.mark.parametrize(("n", "points"), [(25, "0.2000"), (50, "0.1414"), (100, "0.1000"), (400, "0.0500")])
def test_at_two_the_margin_is_the_plans(n: int, points: str) -> None:
    assert service.margin(Decimal(n), n) == Decimal(points), "plan section 31: ±20 with 25, ±14 with 50, ±10 with 100, ±5 with 400"
    assert service.margin(Decimal(0), 0) is None


def test_the_margin_is_of_what_each_one_paid_ia723() -> None:
    """One unit at 1.67 moves four fifths of one at 2.00, and a parlay at 5.00 twice as much: until 1 January 2027 every price was counted as 2.00."""
    def of(odds: str, n: int = 100) -> Decimal:
        return Decimal(service.tally_fields(service.count(rows(*[("LOSS", "-1")] * n, odds=odds)))["margin"])

    assert (of("1.67"), of("2.00"), of("5.00")) == (Decimal("0.0819"), Decimal("0.1000"), Decimal("0.2000"))
    mixed = service.count([*rows(*[("WIN", "0.67")] * 20, odds="1.67"), *rows(*[("LOSS", "-1")] * 5, ("VOID", "0"), ("PENDING", None), odds="3.00")])
    assert mixed.spread == Decimal("20") * Decimal("0.67") + 5 * 2 and service.margin(mixed.spread, mixed.staked) == Decimal("0.1935"), "a void and a pending are no stake"


def test_the_margin_is_how_far_luck_moves_the_return_ia723() -> None:
    """Played again ten thousand times at a fair price, the return of 50 picks strays as much as the margin says."""
    import random

    rng, odds, n = random.Random(723), 1.6, 50
    strays = [sum(odds - 1 if rng.random() < 1 / odds else -1 for _ in range(n)) / n for _ in range(10_000)]
    spread = (sum(x * x for x in strays) / len(strays)) ** 0.5
    assert spread == pytest.approx(float(service.margin(Decimal("0.6") * n, n) or 0), rel=0.03) and spread < 0.8 * n ** -0.5


def parlay_rows(*triples: tuple[str, str, str | None]) -> list[dict[str, object]]:
    return [{"kind": k, "status": s, "profit": None if p is None else Decimal(p), "odds": Decimal("5.00")} for k, s, p in triples]


def test_a_parlay_counts_like_a_pick_and_the_ones_that_paid_are_wins() -> None:
    daily, multiday = service.parlays(parlay_rows(
        ("daily", "WON", "3.10"), ("daily", "PARTIAL_VOID", "0.80"), ("daily", "LOST", "-1"), ("daily", "VOID", "0"),
        ("daily", "READY", None), ("daily", "ACTIVE", None), ("multiday", "LOST", "-1")))
    assert (daily.kind, daily.published, daily.pending, daily.won, daily.partial, daily.lost, daily.void,
            daily.settled) == ("daily", 6, 2, 2, 1, 1, 1, 3), "a void returns the stake: it is not a settled parlay"
    assert (daily.half_won, daily.half_lost, daily.push) == (0, 0, 0), "a parlay has no halves of its own"
    assert (daily.units, daily.roi, daily.margin, daily.conclusive) == (None, None, None, False), "3 settled: counts only"
    assert (multiday.kind, multiday.published, multiday.lost, multiday.settled, multiday.partial) == (
        "multiday", 1, 1, 1, 0)


def test_parlays_say_units_and_return_only_from_25_settled_like_the_picks() -> None:
    daily, multiday = service.parlays(parlay_rows(*[("daily", "WON", "2")] * 10, *[("daily", "LOST", "-1")] * 15))
    assert (daily.settled, daily.units, daily.roi, daily.margin) == (25, Decimal("5.00"), Decimal("0.2000"), Decimal("0.4000")), "at 5.00 luck moves it twice as much as at 2.00"
    assert (multiday.published, multiday.units) == (0, None), "a kind with no parlay is said with zeros"


def test_a_parlay_being_built_is_not_a_parlay() -> None:
    assert "BUILDING" not in service.PARLAY_STATUS and "BUILDING" in service.PARLAYS_SQL
    assert "<> 'BUILDING'" in service.PARLAYS_SQL and "parlay_legs" in service.PARLAYS_SQL, \
        "only parlays with their legs, and not the ones still being looked for"


def test_the_small_kinds_of_bet_go_together_last() -> None:
    data = [{**r, "market_key": market} for market, status, profit, n in (("OU", "WIN", "1", 30), ("AH", "LOSS", "-1", 26), ("BTTS", "WIN", "1", 3), ("1X2", "VOID", "0", 40))
            for r in rows(*[(status, profit)] * n)]
    out = service.markets(data)
    assert [m.market for m in out] == ["OU", "AH", "other"], "most settled first; 40 voids are not 25 settled"
    assert (out[2].published, out[2].settled, out[2].void) == (43, 3, 40)


def test_the_commonest_stop_and_its_tie() -> None:
    assert service.commonest({"market": 3, "calibration": 3, "ev": 1}) == "market", "a tie goes to the earlier filter"
    assert service.commonest({"risk": 2, "calibration": 1}) == "risk"
    assert service.commonest({}) is None and service.commonest({"nonsense": 9}) is None


def test_the_window_never_starts_before_the_daily_rule() -> None:
    assert service.window(datetime(2026, 10, 26, 12, tzinfo=UTC)) == (date(2026, 10, 4), date(2026, 10, 25))
    assert service.window(datetime(2027, 1, 15, 12, tzinfo=UTC)) == (date(2026, 12, 16), date(2027, 1, 14))
    first, last = service.window(datetime(2026, 10, 4, 12, tzinfo=UTC))
    assert first > last, "on the rule's first day nothing is counted yet"


@pytest.mark.parametrize(("market", "selection", "home", "away", "expected"), [
    ("1X2", "Home", 2, 1, True), ("1X2", "Draw", 1, 1, True), ("1X2", "Away", 1, 1, False), ("1X2", "Away", 0, 3, True),
    ("OU", "Over", 2, 1, True), ("OU", "Under", 2, 1, False), ("OU", "Under", 1, 1, True),
    ("BTTS", "Yes", 1, 1, True), ("BTTS", "No", 1, 0, True), ("BTTS", "Yes", 3, 0, False)])
def test_what_happened(market: str, selection: str, home: int, away: int, expected: bool) -> None:
    assert service.happened(market, selection, home, away) is expected


def test_the_calibration_ranges_leave_the_small_ones_out() -> None:
    points = ([(Decimal("0.35"), True)] * 7 + [(Decimal("0.35"), False)] * 23 + [(Decimal("0.62"), True)] * 40
              + [(Decimal("1"), True)] * 5 + [(Decimal("0.0"), False)] * 29)
    bins, omitted = service.bins_of(points)
    assert [(b.low, b.high, b.n, b.observed, b.predicted) for b in bins] == [
        (Decimal("0.3"), Decimal("0.4"), 30, Decimal("0.233"), Decimal("0.350")),
        (Decimal("0.6"), Decimal("0.7"), 40, Decimal("1.000"), Decimal("0.620"))]
    assert omitted == 34, "a certainty goes to the last range; ranges under 30 cases are left out and counted"


@pytest.mark.parametrize(("value", "expected"), [(None, False), ("", False), ("1", True), ("on", True), ("0", False),
                                                 ("maybe", False)])
def test_the_switch_is_off_until_the_owner_opens_it(value: str | None, expected: bool,
                                                    monkeypatch: pytest.MonkeyPatch) -> None:
    if value is None:
        monkeypatch.delenv(TRANSPARENCY, raising=False)
    else:
        monkeypatch.setenv(TRANSPARENCY, value)
    assert transparency_open() is expected and service.shown() is expected


WRITES = re.compile(r"\b(?:INSERT\s+INTO|UPDATE\s+[a-z_]+\.|DELETE\s+FROM|TRUNCATE|ALTER\s+TABLE|CREATE\s+|DROP\s+)",
                    re.IGNORECASE)
CLIENT_TABLES = re.compile(r"(?<![\w.])(?:auth\.[a-z_]+|customer\.[a-z_]+|picks\.user_[a-z_]+)\b")


TEXTS = {"service": SOURCE, "script": SCRIPT, "list": LIST}


@pytest.mark.parametrize("name", ["service", "script", "list"])
def test_the_page_and_its_contrast_only_read(name: str) -> None:
    text = TEXTS[name]
    assert not WRITES.search(text), "the page and its contrast never write"
    assert not CLIENT_TABLES.search(text), "no client's data: no auth, customer or a client's own picks"


@pytest.mark.parametrize("name", ["service", "script", "list"])
def test_the_evaluation_set_is_never_named(name: str) -> None:
    text = TEXTS[name]
    assert "'evaluation'" not in text, "no query reads the evaluation set"
    for sql in re.findall(r'"""(.*?)"""', text, re.DOTALL):
        if "daily_sets" in sql or "picks.parlays" in sql:
            assert "source = 'qualified'" in sql, f"a query of the sets or the parlays without the qualified filter:\n{sql}"


def day_rows(*items: tuple[str, str, str | None, str | None]) -> list[dict[str, object]]:
    """(day, status, profit, p_model) rows of the published picks."""
    return [{"day": date.fromisoformat(d), "status": s, "profit": None if p is None else Decimal(p), "odds": Decimal(2),
             "p_model": None if m is None else Decimal(m)} for d, s, p, m in items]


def test_the_running_units_add_up_day_by_day_and_only_from_25_settled() -> None:
    """BE-044: the series of sheet T01 is the same flat stake as the tally, added up per product day; below the sample, none."""
    few = day_rows(*[("2026-11-01", "WIN", "1", "0.6")] * 24)
    assert service.series(few) == []
    many = day_rows(*[("2026-11-02", "LOSS", "-1", "0.5")] * 10, *[("2026-11-01", "WIN", "0.9", "0.6")] * 15,
                    ("2026-11-03", "VOID", "0", "0.5"), ("2026-11-03", "PENDING", None, "0.5"))
    points = service.series(many)
    assert [(p.day.isoformat(), p.settled, p.units) for p in points] == [
        ("2026-11-01", 15, Decimal("13.50")), ("2026-11-02", 25, Decimal("3.50"))], "a void and a pending add nothing"
    assert points[-1].units == service.count(many).profit, "the last point is the tally's units"


def test_the_picks_calibration_reads_the_stored_probability_of_won_or_lost_picks() -> None:
    """BE-044: said against happened for the published picks - the stored p_model, never recomputed; halves, pushes and voids
    are not a yes or a no; no ranges below the sample."""
    small = service.picks_calibration(day_rows(*[("2026-11-01", "WIN", "1", "0.65")] * 24))
    assert (small.n, small.bins) == (24, [])
    rows_ = day_rows(*[("2026-11-01", "WIN", "1", "0.65")] * 20, *[("2026-11-01", "LOSS", "-1", "0.62")] * 10,
                     *[("2026-11-01", "HALF_WIN", "0.4", "0.6")] * 5, ("2026-11-01", "PUSH", "0", "0.6"),
                     *[("2026-11-01", "WIN", "1", "0.85")] * 3)
    cal = service.picks_calibration(rows_)
    assert cal.n == 33, "halves and pushes are left out"
    assert [(str(b.low), str(b.high), b.n) for b in cal.bins] == [("0.6", "0.7", 30)]
    assert cal.bins[0].observed == Decimal("0.667") and cal.omitted == 3, "the 0.8 range is too small"
