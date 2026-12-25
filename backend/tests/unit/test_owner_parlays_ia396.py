"""IA-396: the owner's weekly report of his own parlays - what it counts, what it never says, and that it reaches his chat only."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

import pytest

from fbi.ops import owner_parlays as op

# Tuesday 15-dec-2026, 13:05 UTC: the week before is Monday 7 to Sunday 13
AT = datetime(2026, 12, 15, 13, 5, tzinfo=UTC)
D = Decimal


def leg(market: str, odds: str, status: str) -> op.Leg:
    return op.Leg(market, D(odds), status)


def parlay(pid: int, day: datetime, status: str, units: str | None, *legs: op.Leg) -> op.Parlay:
    return op.Parlay(pid, day, status, None if units is None else D(units), tuple(legs))


IN_WEEK = datetime(2026, 12, 9, 20, tzinfo=UTC)
BEFORE = datetime(2026, 11, 20, 20, tzinfo=UTC)


def test_the_week_is_the_bogota_monday_to_sunday_before() -> None:
    assert op.last_week(AT) == (date(2026, 12, 7), date(2026, 12, 13))
    # Monday 01:00 UTC is still Sunday in Bogotá: the week before is the one that ends that Sunday's eve
    assert op.last_week(datetime(2026, 12, 14, 1, tzinfo=UTC)) == (date(2026, 11, 30), date(2026, 12, 6))


def test_the_week_and_everything_so_far_with_units_per_unit_staked() -> None:
    parlays = [
        parlay(1, IN_WEEK, "WON", "2.40", leg("1X2", "1.50", "WIN"), leg("OU", "2.00", "WIN")),
        parlay(2, IN_WEEK, "LOST", "-1", leg("1X2", "1.40", "WIN"), leg("BTTS", "1.80", "LOSS")),
        parlay(3, IN_WEEK, "ACTIVE", None, leg("1X2", "1.40", "PENDING")),
        parlay(4, BEFORE, "VOID", "0", leg("OU", "1.90", "VOID")),
    ]
    made = op.report(parlays, at=AT)
    assert made.title == "Tus parlays · semana del 7 de diciembre al 13 de diciembre"
    assert made.week == (date(2026, 12, 7), date(2026, 12, 13)) and made.counted == 4
    body = made.body
    assert "Esta semana: 3 hechos, 1 ganado y 1 perdido, 1 pendiente. +1,40 u (+70 % por unidad apostada)." in body
    assert "Desde el 20 de noviembre: 4 hechos, 1 ganado y 1 perdido, 1 anulado, 1 pendiente. +1,40 u (+70 % por unidad apostada)." in body
    assert "· 2 patas: 1 de 2 ganados (50 %), +1,40 u" in body
    assert "De tus 1 parlay perdido, 1 cayó por una sola pata." in body
    assert body.endswith("Son tus resultados contados, no una predicción. Este informe solo te llega a ti.")
    assert len(made.title) + len(made.body) < 4000


def test_a_lesson_needs_enough_legs_and_a_small_group_is_called_small() -> None:
    many = [parlay(i, BEFORE, "LOST" if i % 2 else "WON", "-1" if i % 2 else "1.5",
                   leg("CORNERS_OU", "1.80", "LOSS" if i % 3 else "WIN"), leg("1X2", "1.30", "WIN")) for i in range(1, 25)]
    few = [parlay(100, BEFORE, "LOST", "-1", leg("CARDS_OU", "1.90", "LOSS"), leg("1X2", "1.30", "WIN"))]
    body = op.report(many + few, at=AT).body
    # a market is read against what its own prices said, never by its hit rate alone
    assert "En córners acertaste 22 puntos por debajo de lo que decía la cuota (8 de 24; la cuota decía 56 %)." in body
    assert "En resultado (1X2) acertaste 23 puntos por encima de lo que decía la cuota (25 de 25; la cuota decía 77 %)." in body
    assert "Con menos de 20 patas no se saca nada todavía: tarjetas." in body
    assert "En tarjetas" not in body, "a small group is never read for a lesson"


def test_a_price_band_is_read_against_what_its_price_said_only_with_enough_legs() -> None:
    """Under five points of difference nothing is said: «Lo que se ve» is not a list of every group."""
    ps = [parlay(i, BEFORE, "LOST", "-1", leg("OU", "2.50", "WIN" if i < 4 else "LOSS"), leg("1X2", "1.20", "WIN")) for i in range(20)]
    body = op.report(ps, at=AT).body
    # 4 of 20 at 2,50 (the price said 40 %): 20 points below
    assert "En cuotas 2,20 o más acertaste 20 puntos por debajo de lo que decía la cuota (4 de 20; la cuota decía 40 %)." in body
    assert "· 2,20 o más: 4 de 20 (20 %; la cuota decía 40 %)" in body
    even = [parlay(i, BEFORE, "LOST", "-1", leg("OU", "2.00", "WIN" if i % 2 else "LOSS")) for i in range(20)]
    assert "acertaste" not in op.report(even, at=AT).body, "10 of 20 at 2,00 is what the price said: nothing to tell"


def test_the_number_of_legs_is_compared_only_with_enough_parlays() -> None:
    two = [parlay(i, BEFORE, "WON" if i < 6 else "LOST", "1" if i < 6 else "-1", leg("1X2", "1.5", "WIN"), leg("OU", "2", "WIN"))
           for i in range(10)]
    three = [parlay(100 + i, BEFORE, "LOST", "-1", leg("1X2", "1.5", "WIN"), leg("OU", "2", "WIN"), leg("BTTS", "2", "LOSS"))
             for i in range(10)]
    body = op.report(two + three, at=AT).body
    assert ("Por unidad apostada: hasta 2 patas, +20 %; 3 o más, -100 %. Con tan pocos ganados, un solo parlay grande mueve mucho "
            "estas cifras.") in body
    assert "Por unidad apostada" not in op.report(two + three[:9], at=AT).body, "nine is not enough to compare"


def test_a_week_without_parlays_says_so_and_nothing_else_is_invented() -> None:
    made = op.report([], at=AT)
    assert made.body == ("Esta semana no hiciste ningún parlay.\n\n"
                         "Son tus resultados contados, no una predicción. Este informe solo te llega a ti.")
    assert made.counted == 0


@pytest.mark.parametrize(("key", "family"), [
    ("1X2", "resultado (1X2)"), ("1X2_1H", "resultado (1X2)"), ("OU", "goles más/menos"), ("OU_HOME_2H", "goles más/menos"),
    ("BTTS", "ambos marcan"), ("DC", "doble oportunidad"), ("DNB_1H", "empate no apuesta"), ("CORNERS_1X2", "córners"),
    ("YELLOW_OU", "tarjetas"), ("CARDS_OU_AWAY", "tarjetas"), ("HTFT", "descanso/final"), ("PLAYER_GOALS", "otros mercados"),
])
def test_every_market_key_has_one_family(key: str, family: str) -> None:
    assert op.family_of(key) == family


def test_the_price_bands_cover_every_price_once() -> None:
    assert [op.band_of(D(x)) for x in ("1.01", "1.29", "1.30", "1.59", "1.60", "2.19", "2.20", "9.5")] == [
        "menos de 1,30", "menos de 1,30", "de 1,30 a 1,59", "de 1,30 a 1,59", "de 1,60 a 2,19", "de 1,60 a 2,19", "2,20 o más",
        "2,20 o más"]
    assert op.band_of(None) is None


class _Cursor:
    def __init__(self, rows: list[dict[str, Any]]) -> None:
        self.rows: list[dict[str, Any]] = rows
        self.params: dict[str, Any] | None = None

    def __enter__(self) -> _Cursor:
        return self

    def __exit__(self, *a: object) -> None:
        return None

    def execute(self, sql: str, params: dict[str, Any]) -> None:
        assert sql is op.PARLAYS_SQL
        self.params = params

    def fetchall(self) -> list[dict[str, Any]]:
        return self.rows


class _Conn:
    def __init__(self, rows: list[dict[str, Any]]) -> None:
        self.cur = _Cursor(rows)

    def cursor(self, row_factory: Any = None) -> _Cursor:
        return self.cur


def test_load_reads_one_account_and_groups_its_legs() -> None:
    rows = [{"id": 7, "created_at": IN_WEEK, "status": "WON", "profit_units": D("1.2"), "market_key": "1X2", "odds": D("1.5"),
             "leg_status": "WIN"},
            {"id": 7, "created_at": IN_WEEK, "status": "WON", "profit_units": D("1.2"), "market_key": "OU", "odds": D("1.5"),
             "leg_status": "WIN"},
            {"id": 8, "created_at": IN_WEEK, "status": "READY", "profit_units": None, "market_key": None, "odds": None,
             "leg_status": None}]
    conn = _Conn(rows)
    got = op.load(conn, 1, until=AT)  # type: ignore[arg-type]
    assert conn.cur.params == {"user": 1, "until": AT}
    assert [(p.id, len(p.legs)) for p in got] == [(7, 2), (8, 0)]
    assert "user_id = %(user)s" in op.PARLAYS_SQL


@pytest.mark.parametrize(("said", "account"), [("1", 1), (" 42 ", 42), (None, None), ("", None), ("0", None), ("-1", None), ("1 OR 1=1", None), ("²", None)])
def test_seg040_the_account_is_the_one_the_settings_say_and_nobody_looks_it_up(monkeypatch: pytest.MonkeyPatch, said: str | None, account: int | None) -> None:
    """The worker's user of the database is refused the accounts: on 21-dec-2026 the report did not go out."""
    if said is None:
        monkeypatch.delenv("FBI_OWNER_USER_ID", raising=False)
    else:
        monkeypatch.setenv("FBI_OWNER_USER_ID", said)
    assert op.owner_id() == account


def test_seg040_without_an_account_nothing_is_read_nor_sent_and_it_is_an_error(monkeypatch: pytest.MonkeyPatch) -> None:
    from apps.worker import scheduler

    told: list[tuple[str, dict[str, Any]]] = []
    monkeypatch.delenv("FBI_OWNER_USER_ID", raising=False)
    monkeypatch.setattr(scheduler, "_connect", lambda: pytest.fail("it asked the database"))
    monkeypatch.setattr("fbi.notify.service.channel_from_env", lambda: pytest.fail("it was going to write to somebody"))
    monkeypatch.setattr(scheduler.log, "error", lambda event, **kw: told.append((event, kw)))
    scheduler._owner_parlays_now.__wrapped__()  # type: ignore[attr-defined]
    assert [event for event, _ in told] == ["ops.owner_parlays.no_owner"]


def test_the_worker_job_sends_to_the_owners_chat_only_and_logs_no_figure(monkeypatch: pytest.MonkeyPatch) -> None:
    from apps.worker import scheduler

    sent: list[tuple[str, str]] = []

    class Channel:
        def send(self, title: str, body: str) -> None:
            sent.append((title, body))

        def close(self) -> None:
            return None

    class Conn:
        def __enter__(self) -> Conn:
            return self

        def __exit__(self, *a: object) -> None:
            return None

    logged: list[tuple[str, dict[str, Any]]] = []
    monkeypatch.setattr(scheduler, "_connect", lambda: Conn())
    monkeypatch.setenv("FBI_OWNER_USER_ID", "1")
    monkeypatch.setattr(op, "load", lambda conn, user, until: [parlay(1, IN_WEEK, "WON", "2.4", leg("1X2", "1.5", "WIN"))])
    monkeypatch.setattr("fbi.notify.service.channel_from_env", lambda: Channel())
    monkeypatch.setattr(scheduler, "now", lambda: AT)
    monkeypatch.setattr(scheduler.log, "info", lambda event, **kw: logged.append((event, kw)))
    monkeypatch.setattr("fbi.ops.job_book.count", lambda n: None)
    scheduler._owner_parlays_now.__wrapped__()  # type: ignore[attr-defined]
    assert len(sent) == 1 and sent[0][0].startswith("Tus parlays")
    assert logged == [("ops.owner_parlays.sent", {"week": "2026-12-07", "version": op.VERSION})], "the log says it was sent, no figure"
