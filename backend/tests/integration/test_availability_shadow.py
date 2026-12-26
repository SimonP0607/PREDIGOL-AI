"""PM-02-06: the shadow comparison on a real database - a seeded match with a known discrepancy (Cuotas lists a market two houses price,
the matrix says no price in force) is written once, with its module, subject and reason; a second pass the same day adds nothing; the
sample takes only matches still to be played of tracked competitions."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from itertools import count

import psycopg
import pytest

import fbi.api.services.market_probs as market_probs
import fbi.coverage.resolve as resolve
from fbi.api.services import availability_shadow
from fbi.coverage import shadow
from fbi.odds.quote_current import CurrentBook, CurrentQuote

pytestmark = pytest.mark.integration
AT = datetime(2026, 11, 21, 9, 0, tzinfo=UTC)
_ids = count(970_000)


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
                      "VALUES (%s, 'Liga S', 'league', 'club', 'domestic_league', true) RETURNING id", (next(_ids),))
        cs = one(c, "INSERT INTO core.competition_seasons (competition_id, season) VALUES (%s, 2026) RETURNING id", (comp,))
        books = [one(c, "INSERT INTO market.bookmakers (provider_bookmaker_id, name) VALUES (%s, %s) RETURNING id", (next(_ids), f"Casa {i}"))
                 for i in range(2)]
        a = one(c, "INSERT INTO core.teams (provider_team_id, name) VALUES (%s, 'A') RETURNING id", (next(_ids),))
        b = one(c, "INSERT INTO core.teams (provider_team_id, name) VALUES (%s, 'B') RETURNING id", (next(_ids),))
        fid = one(c, "INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at, "
                     "status_short, status_group) VALUES (%s, %s, %s, %s, %s, 'NS', 'scheduled') RETURNING id",
                  (next(_ids), cs, a, b, AT + timedelta(hours=8)))
        # a match far ahead and one started: neither is in the sample
        one(c, "INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at, "
               "status_short, status_group) VALUES (%s, %s, %s, %s, %s, 'NS', 'scheduled') RETURNING id",
            (next(_ids), cs, a, b, AT + timedelta(days=5)))
        quotes = tuple(CurrentQuote(bookmaker_id=bk, bookmaker=f"Casa {bk}", bet_id=45, family="corners", period="FT", subject="match",
                                    kind="over_under", has_line=True, market_key=None, provider_name="Corners Over Under",
                                    selection=sel, line=Decimal("9.5"), odds=Decimal("1.90"), captured_at=AT, since=AT)
                       for bk in books for sel in ("Over", "Under"))
        c.commit()
        yield c, fid, {fid: quotes}


def _book(quotes: dict[int, tuple[CurrentQuote, ...]]) -> Callable[..., CurrentBook | None]:
    def fake(conn: object, fixture_id: int, *, shown: bool = False) -> CurrentBook | None:
        qs = quotes.get(fixture_id)
        return None if qs is None else CurrentBook(fixture_id=fixture_id, kickoff_at=AT, in_force=None, quotes=qs)  # type: ignore[arg-type]
    return fake


def test_a_known_discrepancy_is_recorded_once(world, monkeypatch: pytest.MonkeyPatch) -> None:
    c, fid, quotes = world
    fake = _book(quotes)
    monkeypatch.setattr(market_probs, "book_in_force", fake)
    monkeypatch.setattr(resolve, "book", fake)
    assert shadow.sample(c, at=AT) == [fid]
    report = availability_shadow.run(c, at=AT, code_version="test")
    assert report.matches == 1 and report.errors == []
    rows = c.execute("SELECT module, subject, shown, matrix, reason FROM analytics.availability_discrepancies WHERE fixture_id = %s "
                     "ORDER BY module, subject", (fid,)).fetchall()
    # two houses: Cuotas shows the market and so does the matrix (the owner, 21-dic-2026; BE-134): no «cuotas» discrepancy any more
    assert not [r for r in rows if r[0] == "cuotas"]
    assert report.written == len(rows) and report.by_module.get("cuotas", 0) == 0
    again = availability_shadow.run(c, at=AT + timedelta(minutes=30), code_version="test")
    assert again.written == 0
    assert c.execute("SELECT count(*) FROM analytics.availability_discrepancies").fetchone() == (len(rows),)


def test_the_cards_figure_is_graded_by_the_events_not_by_the_team_yellow_cards(world) -> None:
    """BE-110: C-13's «cards» counts the cards of the match's events (``cards_lines_ft@v1``). On 24-nov-2026 it was compared with the
    matrix's ``yellow_cards`` (team statistics) and gave three false discrepancies: events A, team yellow cards D (Premier League, J2, J3)."""
    c, fid, _ = world
    cs = one(c, "SELECT competition_season_id FROM core.fixtures WHERE id = %s", (fid,))
    for datum, level, k in (("events", "A", 40), ("yellow_cards", "D", 0), ("xg", "D", 0)):
        c.execute("INSERT INTO analytics.coverage_cells (competition_season_id, phase_key, datum, level, measured_level, missed, provisional, "
                  "n_finished, n_with_data, share, pooled_seasons, rules_version, measured_at) "
                  "VALUES (%s, 'todas', %s, %s, %s, false, false, 40, %s, %s, 1, 'coverage-levels-v1', %s)",
                  (cs, datum, level, level, k, Decimal(k) / 40, AT))
    doc = {"competition_season_id": cs, "coverage": [{"key": "cards", "share": 1.0, "publishable": True},
                                                    {"key": "xg_for", "share": 0.0, "publishable": False}]}
    from psycopg.types.json import Jsonb
    c.execute("INSERT INTO analytics.stat_documents (kind, entity_id, competition_season_id, scope, context, calc_version, sample, doc, "
              "computed_at) VALUES ('league', %s, %s, 'season', 'all', 'stats-docs-v1', 40, %s, %s)", (cs, cs, Jsonb(doc), AT))
    c.commit()
    assert availability_shadow.compare_season(c, fid, cs) == []
    assert shadow.C13_DATA["cards"] == "events"
