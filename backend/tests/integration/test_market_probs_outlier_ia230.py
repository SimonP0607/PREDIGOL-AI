"""IA-230 on a real database: for the same prices in force, C-14's mark, the server of Mi parlay and the matrix say the same of an outlier
price - the page offers it no longer, the server refuses it as before, and plan PM's shadow of the matrix records no discrepancy."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from itertools import count

import psycopg
import pytest

import fbi.api.services.market_probs as market_probs
import fbi.coverage.resolve as resolve
import fbi.market.in_force as in_force
from fbi.api.services import availability_shadow
from fbi.odds.quote_current import CurrentBook, CurrentQuote
from fbi.userdata import records

pytestmark = pytest.mark.integration
AT = datetime(2026, 11, 29, 9, 0, tzinfo=UTC)
KEY = "goals_over_under.FT.match"
_ids = count(986_000)

PRICES = {"Over": ("13.00", "15.00", "41.00"), "Under": ("1.03", "1.02", "1.01")}
"""Three houses on «más/menos de 6,5 goles». The consensus of «más» is about 3.8 %; the best price, 41.00, is some 55 % above its fair price."""


def one(c: psycopg.Connection, sql: str, params: tuple[object, ...] | None = None) -> int:
    row = c.execute(sql, params).fetchone()
    assert row is not None
    return int(row[0])


@pytest.fixture()
def world(migrated_database: str) -> Iterator[tuple[psycopg.Connection, int, dict[int, tuple[CurrentQuote, ...]]]]:
    with psycopg.connect(migrated_database) as c:
        c.execute("UPDATE core.competitions SET is_tracked = false")
        c.execute("DELETE FROM analytics.availability_discrepancies")
        comp = one(c, "INSERT INTO core.competitions (provider_league_id, name, type, entity_scope, competition_type, is_tracked) "
                      "VALUES (%s, 'Liga O', 'league', 'club', 'domestic_league', true) RETURNING id", (next(_ids),))
        cs = one(c, "INSERT INTO core.competition_seasons (competition_id, season) VALUES (%s, 2026) RETURNING id", (comp,))
        books = [one(c, "INSERT INTO market.bookmakers (provider_bookmaker_id, name) VALUES (%s, %s) RETURNING id", (next(_ids), f"Casa O{i}"))
                 for i in range(3)]
        teams = [one(c, "INSERT INTO core.teams (provider_team_id, name) VALUES (%s, %s) RETURNING id", (next(_ids), name))
                 for name in ("O1", "O2", "O3", "O4")]
        fids = [one(c, "INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at, "
                       "status_short, status_group) VALUES (%s, %s, %s, %s, %s, 'NS', 'scheduled') RETURNING id",
                    (next(_ids), cs, home, away, AT + timedelta(hours=8)))
                for home, away in ((teams[0], teams[1]), (teams[2], teams[3]))]
        quotes = {fid: tuple(CurrentQuote(bookmaker_id=bk, bookmaker=f"Casa O{n}", bet_id=5, family="goals", period="FT", subject="match",
                                          kind="over_under", has_line=True, market_key="OU", provider_name="Goals Over/Under",
                                          selection=sel, line=Decimal("6.5"), odds=Decimal(PRICES[sel][n]), captured_at=AT, since=AT)
                             for n, bk in enumerate(books) for sel in ("Over", "Under"))
                  for fid in fids}
        c.commit()
        yield c, fids[0], quotes
        c.rollback()
        c.execute("DELETE FROM analytics.availability_discrepancies")
        c.execute("DELETE FROM core.fixtures WHERE id = ANY(%s)", (fids,))
        c.execute("UPDATE core.competitions SET is_tracked = false WHERE id = %s", (comp,))
        c.commit()


def _book(quotes: dict[int, tuple[CurrentQuote, ...]]) -> Callable[..., CurrentBook | None]:
    def fake(conn: object, fixture_id: int, *, shown: bool = False) -> CurrentBook | None:
        qs = quotes.get(fixture_id)
        return None if qs is None else CurrentBook(fixture_id=fixture_id, kickoff_at=AT, in_force=None, quotes=qs)  # type: ignore[arg-type]
    return fake


@pytest.fixture()
def prices(world, monkeypatch: pytest.MonkeyPatch) -> tuple[psycopg.Connection, int, list[int]]:
    """The same prices in force for the three readers: C-14 (``market_probs``), the matrix (``resolve``) and the server's leg (``records`` imports
    ``fbi.market.in_force.book`` when it runs)."""
    c, fid, quotes = world
    fake = _book(quotes)
    monkeypatch.setattr(market_probs, "book_in_force", fake)
    monkeypatch.setattr(resolve, "book", fake)
    monkeypatch.setattr(in_force, "book", fake)
    return c, fid, sorted(quotes)


def marks(c: psycopg.Connection, fid: int) -> dict[str, tuple[bool, str]]:
    built = market_probs.build(c, fid, at=AT)
    market = next(m for m in built.markets.items if m.key == KEY)
    return {s.selection: (s.parlay.allowed, s.parlay.reason) for s in market.selections}


def test_the_mark_refuses_the_outlier_and_the_server_refuses_the_same_leg(prices) -> None:
    c, fid, fids = prices
    assert marks(c, fid) == {"Over": (False, "precio_atipico"), "Under": (True, "ok")}
    other = next(f for f in fids if f != fid)
    policy = market_probs.parlay_policy()
    over = records.validate_parlay(c, [records.LegIn(fid, KEY, "Over", Decimal("6.5")), records.LegIn(other, KEY, "Under", Decimal("6.5"))],
                                   at=AT, policy=policy)
    assert [e for e in over.errors if e["code"] == "outlier_price"] == [{"code": "outlier_price", "leg": 1}], over.errors
    under = records.validate_parlay(c, [records.LegIn(fid, KEY, "Under", Decimal("6.5")), records.LegIn(other, KEY, "Under", Decimal("6.5"))],
                                    at=AT, policy=policy)
    assert under.errors == [], "the two legs the page offers are the two the server takes"


def test_the_shadow_of_the_matrix_finds_no_discrepancy_in_mi_parlay(prices) -> None:
    """Before IA-230 this was the class ``ok/outlier_price`` of plan PM's shadow (638 of the 4.703 discrepancies of 28-nov-2026)."""
    c, _, fids = prices
    report = availability_shadow.run(c, at=AT, code_version="test-ia230")
    assert report.matches == len(fids) and report.errors == []
    rows = c.execute("SELECT subject, shown, matrix, reason FROM analytics.availability_discrepancies "
                     "WHERE fixture_id = ANY(%s) AND module = 'mercados_parlay'", (fids,)).fetchall()
    assert rows == []
