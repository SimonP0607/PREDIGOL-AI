"""RP-7.1, second stretch, against a real database: what the plan of six questions is made from is read from each owner as of the plan's
moment - the citable facts of the two documents of each side that the real nightly pass wrote (and none written after the moment asked); the
price the prices board states for the same prices in force; what the register of the research held at that moment; the context of a real
packet and the real single figure - a match without a packet still has its plan; the report counts every match with a market still to be
played; and everything runs in a read-only transaction."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from itertools import count
from typing import Any

import psycopg
import pytest
from psycopg.types.json import Jsonb
from scripts import ia_content_plan as script

from fbi.ai import coverage_registry
from fbi.ai.calendar import local_day
from fbi.api.services import market_probs
from fbi.api.services.match_intelligence import read_figures
from fbi.chronicle import inputs as v1_inputs
from fbi.chronicle import plan as v1
from fbi.chronicle import plan_v2, plan_v2_report
from fbi.chronicle import plan_v2_inputs as inputs
from fbi.forecasting import figure_base
from fbi.forecasting import single_figure as sf
from fbi.forecasting.market_view import CALIBRATED
from fbi.market import in_force
from fbi.odds.quote_current import CurrentBook, CurrentQuote
from fbi.stats import data as sd
from fbi.stats import job

from .conftest import Seed
from .helpers import scalar
from .test_match_forecast import World as Forecasts
from .test_match_forecast import world  # noqa: F401  (the fixture: a match with the numbers of two goal models)
from .test_stats_documents_db import T0, _league, _season
from .test_user_narrative import RUN_AT, frozen, match  # noqa: F401  (the fixture and a match with its packet)

pytestmark = pytest.mark.integration

WRITTEN = T0 + timedelta(days=120)
"""When the nightly pass wrote the documents: the season's ninety matches are behind it."""
AT = WRITTEN + timedelta(hours=1)
_ids = count(989_000)


@dataclass(frozen=True)
class League:
    db: psycopg.Connection[Any]
    seed: Seed
    cs: int
    teams: list[int]
    soon: int
    """Teams 2 v 3, five hours after ``AT``: today (the Bogotá day), with a market."""
    tomorrow: int
    """Teams 4 v 5, twenty-six hours after: tomorrow, with a market."""

    def fixture(self, home: int, away: int, kickoff: datetime) -> int:
        return int(scalar(self.db.execute(
            "INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at, status_short, "
            "status_group) VALUES (%s, %s, %s, %s, %s, 'NS', 'scheduled') RETURNING id", (next(_ids), self.cs, home, away, kickoff))))

    def market(self, fixture: int, as_of: datetime = AT - timedelta(minutes=30)) -> None:
        """The match has a market by the day's own rule: a consensus of the houses inside the look-back."""
        for sel, p_fair, odds in (("Home", "0.43", "2.30"), ("Draw", "0.28", "3.40"), ("Away", "0.29", "3.30")):
            self.db.execute("INSERT INTO market.market_consensus (fixture_id, market_key, selection, line, as_of, devig_method, p_fair, n_bookmakers, "
                            "overround, best_odds, best_bookmaker_id) VALUES (%s, '1X2', %s, 0, %s, 'shin', %s, 5, 0.05, %s, %s)",
                            (fixture, sel, as_of, p_fair, odds, self.seed.bookmaker_id))

    def covered(self, fixture: int, *, at: datetime, recorded: datetime | None = None, searched: bool = True, kind: str = "first",
                facts: dict[str, int] | None = None) -> None:
        """A row of the register of the research, as its writer leaves it."""
        kickoff = scalar(self.db.execute("SELECT kickoff_at FROM core.fixtures WHERE id = %s", (fixture,)))
        self.db.execute(coverage_registry.INSERT_SQL, (fixture, local_day(kickoff), kind, "B", kickoff, at, searched, None if searched else "sin_cupo",
                                                       2 if searched else 0, 3 if searched else None, Jsonb(facts or {}),
                                                       coverage_registry.VERSION, recorded or at))


@pytest.fixture
def league(db: psycopg.Connection[Any], seed: Seed) -> League:
    cs, teams, _upcoming = _league(db, seed)
    # the league of the statistics tests ends every match 2-1 for the home side; here the results differ match by match, so that the trends
    # of a team are not the league's
    finished = db.execute("SELECT id FROM core.fixtures WHERE competition_season_id = %s AND status_group = 'finished' ORDER BY kickoff_at",
                          (cs,)).fetchall()
    for n, (fixture,) in enumerate(finished):
        db.execute("UPDATE core.fixture_results SET goals_home = %s, goals_away = %s, ht_goals_home = 0, ht_goals_away = 0 WHERE fixture_id = %s",
                   (n % 4, (n * 7) % 5, fixture))
    job.write_season(db, sd.load_season(db, _season(db, cs)), 7, WRITTEN)
    bare = League(db, seed, cs, teams, 0, 0)
    made = League(db, seed, cs, teams, bare.fixture(teams[2], teams[3], AT + timedelta(hours=5)),
                  bare.fixture(teams[4], teams[5], AT + timedelta(hours=26)))
    made.market(made.soon)
    made.market(made.tomorrow)
    return made


def fig(fixture: int, sel: str, p: float, *, market: str = "1X2", line: str = "0", base: str = figure_base.CALIBRATED_WITH_MARKET) -> sf.Figure:
    return sf.Figure(fixture, market, sel, sf.line_of(line), p, 0.0, None, None, p, "poisson", 3, AT, CALIBRATED, "champion", 9, AT,
                     sf.SOURCE_STORED, "seal", base=figure_base.Base(base))


def with_figures(monkeypatch: pytest.MonkeyPatch, probs: dict[int, tuple[float, float, float]]) -> None:
    """The single figures of some matches (home, draw, away), as the private reader would hand them."""
    def fake(conn: object, fixture_id: int, *, at: datetime) -> sf.FigureSet | None:
        found = probs.get(fixture_id)
        if found is None:
            return None
        return sf.FigureSet(fixture_id, {f.key: f for f in (fig(fixture_id, sel, p) for sel, p in zip(inputs.OUTCOMES, found, strict=True))})
    monkeypatch.setattr(inputs, "figures_of", fake)


ODDS = {1: ("2.00", "3.50", "4.00"), 2: ("2.10", "3.40", "3.80"), 3: ("1.95", "3.60", "4.20")}


def quotes(since: datetime = AT - timedelta(minutes=40)) -> tuple[CurrentQuote, ...]:
    """Three houses on the result and on «over/under 2.5»."""
    out = [CurrentQuote(bookmaker_id=h, bookmaker=f"Casa {h}", bet_id=1, family="result", period="FT", subject="match", kind="1x2", has_line=False,
                        market_key="1X2", provider_name="Match Winner", selection=sel, line=Decimal("0"), odds=Decimal(ODDS[h][n]),
                        captured_at=AT - timedelta(minutes=5), since=since) for h in ODDS for n, sel in enumerate(inputs.OUTCOMES)]
    out += [CurrentQuote(bookmaker_id=h, bookmaker=f"Casa {h}", bet_id=5, family="goals", period="FT", subject="match", kind="over_under",
                         has_line=True, market_key="OU", provider_name="Goals Over/Under", selection=sel, line=Decimal("2.5"), odds=Decimal(o),
                         captured_at=AT - timedelta(minutes=5), since=since) for h in ODDS for sel, o in (("Over", "1.90"), ("Under", "1.95"))]
    return tuple(out)


def with_prices(monkeypatch: pytest.MonkeyPatch, books: dict[int, tuple[CurrentQuote, ...]]) -> None:
    """The same prices in force for the plan's loader and for the prices board (C-14)."""
    def fake(conn: object, fixture_id: int, *, shown: bool = False) -> CurrentBook | None:
        held = books.get(fixture_id)
        return None if held is None else CurrentBook(fixture_id=fixture_id, kickoff_at=AT, in_force=None, quotes=held)  # type: ignore[arg-type]
    monkeypatch.setattr(in_force, "book", fake)
    monkeypatch.setattr(market_probs, "book_in_force", fake)


def loaded(lg: League, fixture: int, *, at: datetime = AT, focus: str = inputs.FOCUS_NONE, asked: inputs.Asked | None = None) -> inputs.Loaded:
    found = inputs.load(lg.db, fixture, at=at, focus=focus, asked=asked)
    assert found is not None
    return found


# ── the statistics ──────────────────────────────────────────────────────────────────────────────────────

def recount(lg: League, team: int, *, venue: str | None) -> tuple[int, int]:
    """(wins, matches) of a team in the season straight from the tables: everywhere, at home or away."""
    where = {"home": "f.home_team_id = %(t)s", "away": "f.away_team_id = %(t)s", None: "%(t)s IN (f.home_team_id, f.away_team_id)"}[venue]
    row = lg.db.execute(
        "SELECT count(*) FILTER (WHERE (f.home_team_id = %(t)s AND r.goals_home > r.goals_away) OR (f.away_team_id = %(t)s AND r.goals_away > "
        f"r.goals_home)), count(*) FROM core.fixtures f JOIN core.fixture_results r ON r.fixture_id = f.id WHERE f.competition_season_id = %(cs)s "
        f"AND f.status_group = 'finished' AND {where}", {"t": team, "cs": lg.cs}).fetchone()
    assert row is not None
    return int(row[0]), int(row[1])


def test_the_statistics_are_the_facts_of_the_two_season_documents_of_each_side_and_of_no_other(league: League) -> None:
    home, away = league.teams[2], league.teams[3]
    got = loaded(league, league.soon)
    stats = got.input.stats
    assert stats and {f.team_id for f in stats} == {home, away}, "no fact of a team that does not play this match"
    assert {(f.team_id, f.scope, f.context) for f in stats} == {(home, "season", "all"), (home, "season", "home"), (away, "season", "all"),
                                                                (away, "season", "away")}, "the season, and the season at this match's venue"
    others = scalar(league.db.execute("SELECT count(*) FROM analytics.stat_documents WHERE kind = 'team' AND entity_id = %s AND "
                                      "competition_season_id = %s AND (scope <> 'season' OR context = 'away')", (home, league.cs)))
    assert others >= 4, "the short windows and the other venue were written too, and none of them is read"
    assert all(f.computed_at == WRITTEN and f.n >= 3 and 0 <= f.hits <= f.n for f in stats)
    by = {(f.team_id, f.context, f.key): f for f in stats}
    for team, venue in ((home, None), (home, "home"), (away, None), (away, "away")):
        wins = by[(team, venue or "all", "win")]
        assert (wins.hits, wins.n) == recount(league, team, venue=venue), (team, venue)
    assert by[(home, "home", "win")].n == by[(away, "away", "win")].n == 9 and by[(home, "all", "win")].n == 18
    documents = got.notes["documents"]
    assert set(documents) == {"home:all", "home:home", "away:all", "away:away"} and all(d["status"] == "ok" and d["facts"] > 0 for d in documents.values())
    assert {f.document_id for f in stats} == {d["document_id"] for d in documents.values()} and len({d["document_id"] for d in documents.values()}) == 4
    assert sum(d["facts"] for d in documents.values()) == len(stats)


def test_what_the_plan_observes_comes_from_those_documents_with_its_sample_and_its_date(league: League) -> None:
    got = loaded(league, league.soon)
    plan = plan_v2.build(got.input)
    observed = [plan.by_id()[i] for i in plan.answer("que_observamos").facts]
    assert observed, "with the results spread as they are, some trend departs from the league"
    cited = {d["document_id"] for d in got.notes["documents"].values()}
    assert all(i.kind == "stat.trend" and i.source in cited and i.known_at == WRITTEN and abs(i.weight or 0) >= plan_v2.MIN_WEIGHT for i in observed)
    whose = {league.teams[2]: ("home", "Club EA 2"), league.teams[3]: ("away", "Club EA 3")}
    assert all((i.side, i.params["team"]) == whose[int(i.id.split(":")[1])] for i in observed), "a fact of the home side is told of the home side"
    assert (got.input.home_team_id, got.input.away_team_id) == (league.teams[2], league.teams[3])
    heaviest = max(abs(f.weight) for f in got.input.stats)
    assert abs(observed[0].weight or 0) == pytest.approx(heaviest), "without a focus, the heaviest trend of the four documents comes first"
    assert (plan.home, plan.away, plan.competition, plan.fixture_id) == ("Club EA 2", "Club EA 3", "Liga EA", league.soon)
    assert plan.answer("que_conclusion").abstention == "SIN_SELECCION" and plan.focus is None and got.notes["focus"] == {"mode": "ninguna", "missing": None}
    assert plan_v2.build(loaded(league, league.soon).input).hash == plan.hash, "read twice, the same plan"


def test_a_document_written_after_the_plans_moment_is_not_read(league: League) -> None:
    before = loaded(league, league.soon, at=WRITTEN - timedelta(seconds=1))
    assert before.input.stats == () and {d["status"] for d in before.notes["documents"].values()} == {"after_cutoff"}
    assert plan_v2.build(before.input).answer("que_observamos").abstention == plan_v2.NO_STATISTICS
    assert loaded(league, league.soon, at=WRITTEN).input.stats, "written at that very moment, it is known"


def test_a_team_without_documents_gives_no_statistics_and_the_plan_says_so(league: League) -> None:
    newcomers = [int(scalar(league.db.execute("INSERT INTO core.teams (provider_team_id, name) VALUES (%s, %s) RETURNING id", (next(_ids), name))))
                 for name in ("Recién llegado", "Otro recién llegado")]
    got = loaded(league, league.fixture(newcomers[0], newcomers[1], AT + timedelta(hours=7)))
    assert got.input.stats == () and {d["status"] for d in got.notes["documents"].values()} == {"no_document"}
    plan = plan_v2.build(got.input)
    assert [a.abstention for a in plan.answers] == ["SIN_ESTADISTICAS", "SIN_CONTEXTO", "SIN_HECHOS", "SIN_DATO_CONTRARIO", "SIN_PRECIO", "SIN_SELECCION"]
    assert (plan.level, plan.coverage, plan.items) == ("baja", "sin_registro", ())


def test_a_match_that_does_not_exist_has_no_inputs(league: League) -> None:
    assert inputs.load(league.db, 2_000_000_000, at=AT) is None


# ── the context ─────────────────────────────────────────────────────────────────────────────────────────

def test_a_match_without_a_packet_still_has_its_plan_and_says_it_has_no_context(league: League) -> None:
    got = loaded(league, league.soon)
    assert got.notes["context"] == inputs.NO_PACKET == "no_packet" and got.input.context.facts == ()
    plan = plan_v2.build(got.input)
    assert plan.answer("por_que_importa").abstention == "SIN_CONTEXTO" and "contexto" not in plan.supports
    assert plan.answer("que_observamos").facts, "and it still observes"


def test_with_a_packet_the_context_is_the_first_plans_and_the_focus_is_the_real_single_figures(
        db: psycopg.Connection[Any], world: Forecasts, seed: Seed, frozen: None) -> None:  # noqa: F811
    fid = match(db, world, seed)[0]
    got = inputs.load(db, fid, at=RUN_AT)
    assert got is not None and got.notes["context"] == inputs.WITH_PACKET
    first = v1_inputs.plan_input(db, fid, at=RUN_AT, figures=False, sheet=False)
    assert not isinstance(first, str)
    assert got.input.context == v1.build(first) and got.input.context.facts, "the first plan without figures: the figure travels with the focus"
    assert not any(f.kind.startswith("figure") for f in got.input.context.facts)
    plan = plan_v2.build(got.input)
    assert plan.context_hash == v1.build(first).hash
    told = [plan.by_id()[i] for i in plan.answer("por_que_importa").facts]
    assert told and {i.kind for i in told} <= (plan_v2.STAKES | plan_v2.PEOPLE)
    absences = [i for i in plan.items if i.kind.startswith("absence.")]
    assert absences and all("reason" not in i.params for i in absences), "an absence is its state, never the provider's reason"

    figures, _missing = read_figures(db, fid, at=RUN_AT)
    assert figures is not None
    three = {sel: figures.get("1X2", sel, 0) for sel in inputs.OUTCOMES}
    best = max(inputs.OUTCOMES, key=lambda sel: three[sel].p)  # type: ignore[union-attr]
    focus = got.input.focus
    assert focus is not None and (focus.market, focus.selection, focus.line, focus.chosen_by) == ("1X2", best, 0.0, "resultado_mas_probable")
    owner = three[best]
    assert owner is not None and (focus.p, focus.base, focus.reading_id) == (owner.p, owner.base.label, owner.reading_id)
    wrong = plan.answer("que_puede_salir_mal").block
    if focus.stated:
        assert wrong["complement"] == round(1 - owner.p, 6) and wrong["reading_id"] == owner.reading_id
    else:
        assert focus.base == plan_v2.RAW and wrong["complement_missing"] == "cifra_en_bruto" and "complement" not in wrong
    assert got.notes["price"] == inputs.NO_PRICES and plan.answer("que_precio_existe").abstention == "SIN_PRECIO"
    assert {d["status"] for d in got.notes["documents"].values()} == {"no_document"}


# ── the focus and the price ─────────────────────────────────────────────────────────────────────────────

def test_the_focus_is_the_likeliest_result_and_its_facts_are_the_ones_in_its_favour(league: League, monkeypatch: pytest.MonkeyPatch) -> None:
    with_figures(monkeypatch, {league.soon: (0.24, 0.26, 0.50)})
    got = loaded(league, league.soon, focus=inputs.FOCUS_LIKELIEST)
    focus = got.input.focus
    assert focus is not None and (focus.selection, focus.p, focus.chosen_by, focus.stated) == ("Away", 0.5, "resultado_mas_probable", True)
    plan = plan_v2.build(got.input)
    by = plan.by_id()
    assert all(by[i].relation == plan_v2.FAVOUR for i in plan.answer("que_observamos").facts)
    contrary = plan.answer("que_puede_salir_mal").block["contrary"]
    assert contrary is None or by[contrary].relation == plan_v2.AGAINST
    assert plan.answer("que_puede_salir_mal").block["complement"] == 0.5
    none = loaded(league, league.tomorrow, focus=inputs.FOCUS_LIKELIEST)
    assert none.input.focus is None and none.notes["focus"] == {"mode": "resultado_mas_probable", "missing": "sin_cifra"}
    asked = loaded(league, league.soon, focus=inputs.FOCUS_ASKED, asked=inputs.Asked("1X2", "Home"))
    assert asked.input.focus is not None and (asked.input.focus.selection, asked.input.focus.p, asked.input.focus.chosen_by) == ("Home", 0.24, "pedida")


def board(lg: League, fixture: int, market: str, selection: str, line: str = "0") -> Any:
    """The mark of a selection on the prices board (C-14) for the same prices in force."""
    built = market_probs.build(lg.db, fixture, at=AT)
    [found] = [s for m in built.markets.items if m.period == "FT" and m.subject == "match" for s in m.selections
               if m.kind == {"1X2": "1x2", "OU": "over_under"}[market] and s.selection == selection and Decimal(str(s.line)) == Decimal(line)]
    return found


def test_the_price_of_the_plan_is_the_reference_the_prices_board_states(league: League, monkeypatch: pytest.MonkeyPatch) -> None:
    with_prices(monkeypatch, {league.soon: quotes()})
    for market, selection, line in (("1X2", "Home", "0"), ("1X2", "Draw", "0"), ("1X2", "Away", "0"), ("OU", "Over", "2.5"), ("OU", "Under", "2.5")):
        got = loaded(league, league.soon, focus=inputs.FOCUS_ASKED, asked=inputs.Asked(market, selection, float(line)))
        price, mark = got.input.price, board(league, league.soon, market, selection, line)
        assert price is not None and got.notes["price"] is None, (market, selection)
        assert (price.consensus, price.books, price.as_of, price.fair_odds, price.age_minutes) == (
            mark.implied.value, mark.implied.books, mark.implied.as_of, mark.implied.fair_odds, mark.implied.age_minutes), (market, selection)
        assert (price.best_odds, price.bookmaker) == (mark.best_odds, mark.bookmaker)
    two_houses = tuple(q for q in quotes(since=AT) if q.bookmaker_id != 3)
    with_prices(monkeypatch, {league.soon: quotes(), league.tomorrow: two_houses})
    got = loaded(league, league.tomorrow, focus=inputs.FOCUS_ASKED, asked=inputs.Asked("1X2", "Home"))
    price, mark = got.input.price, board(league, league.tomorrow, "1X2", "Home")
    assert price is not None and (price.books, price.fair_odds, price.age_minutes) == (2, None, 0) == (
        mark.implied.books, mark.implied.fair_odds, mark.implied.age_minutes), "two houses, in force since this very moment: a consensus, no fair odds"
    assert plan_v2.build(got.input).answer("que_precio_existe").abstention == plan_v2.NO_REFERENCE
    plan = plan_v2.build(loaded(league, league.soon, focus=inputs.FOCUS_ASKED, asked=inputs.Asked("1X2", "Home")).input)
    block = plan.answer("que_precio_existe").block
    assert plan.answer("que_precio_existe").abstention is None and (block["books"], block["age_minutes"], block["fair_odds"]) == (3, 40, 2.065)
    assert "precio" in plan.supports and {c["id"] for c in plan.answer("que_lo_respalda").block["citations"]} >= {"P:consenso_vigente"}


def test_without_prices_or_with_prices_newer_than_the_plan_there_is_no_reference(league: League, monkeypatch: pytest.MonkeyPatch) -> None:
    with_prices(monkeypatch, {league.soon: quotes(since=AT + timedelta(minutes=1))})
    late = loaded(league, league.soon, focus=inputs.FOCUS_ASKED, asked=inputs.Asked("1X2", "Home"))
    assert late.input.price is None and late.notes["price"] == inputs.PRICE_AFTER
    assert plan_v2.build(late.input).answer("que_precio_existe").abstention == "SIN_PRECIO"
    nothing = loaded(league, league.tomorrow, focus=inputs.FOCUS_ASKED, asked=inputs.Asked("1X2", "Home"))
    assert nothing.input.price is None and nothing.notes["price"] == inputs.NO_PRICES
    unfocused = loaded(league, league.soon)
    assert unfocused.input.price is None and unfocused.notes["price"] is None, "a price is the price of a selection"


# ── the coverage ────────────────────────────────────────────────────────────────────────────────────────

def test_the_coverage_is_what_the_register_held_at_the_plans_moment(league: League) -> None:
    assert loaded(league, league.soon).input.coverage is None and plan_v2.build(loaded(league, league.soon).input).coverage == "sin_registro"
    league.covered(league.soon, at=AT - timedelta(hours=2), recorded=AT - timedelta(hours=1), facts={"injury": 1, "lineup": 2})
    got = loaded(league, league.soon)
    assert got.input.coverage == plan_v2.CoverageIn(True, AT - timedelta(hours=2), 1, 3) and got.notes["coverage"] == 1
    plan = plan_v2.build(got.input)
    assert plan.coverage == "con_busqueda" and "busqueda" in plan.supports
    assert loaded(league, league.tomorrow).input.coverage is None, "the register of another match says nothing of this one"
    league.covered(league.tomorrow, at=AT - timedelta(hours=3), searched=False, kind="none")
    not_searched = plan_v2.build(loaded(league, league.tomorrow).input)
    assert not_searched.coverage == "sin_busqueda" and "busqueda" not in not_searched.supports


def test_a_row_of_a_later_pass_or_written_later_is_not_read(league: League) -> None:
    league.covered(league.soon, at=AT - timedelta(minutes=10), recorded=AT + timedelta(minutes=1))   # the pass was before; the register wrote it after
    league.covered(league.soon, at=AT + timedelta(hours=1), kind="pre")                               # a pass after the moment asked
    assert loaded(league, league.soon).input.coverage is None, "at that moment the register did not say it"
    one = loaded(league, league.soon, at=AT + timedelta(minutes=1)).input.coverage
    assert one == plan_v2.CoverageIn(True, AT - timedelta(minutes=10), 1, 0)
    both = loaded(league, league.soon, at=AT + timedelta(hours=1)).input.coverage
    assert both is not None and (both.passes, both.searched_at) == (2, AT + timedelta(hours=1))
    assert coverage_registry.of_fixture(league.db, fixture_id=league.soon, at=AT) is None
    # a row that says it was written before the moment asked, of a pass that had not happened yet: it is not read either
    league.covered(league.tomorrow, at=AT + timedelta(hours=1), recorded=AT - timedelta(minutes=1))
    assert loaded(league, league.tomorrow).input.coverage is None and loaded(league, league.tomorrow, at=AT + timedelta(hours=1)).input.coverage is not None


# ── the report ──────────────────────────────────────────────────────────────────────────────────────────

def test_the_report_counts_every_match_with_a_market_still_to_be_played(league: League, monkeypatch: pytest.MonkeyPatch) -> None:
    t = league.teams
    started = league.fixture(t[6], t[7], AT - timedelta(hours=1))        # today, with a market, already kicked off
    later = league.fixture(t[8], t[9], AT + timedelta(days=5))           # with a market, of another day
    unpriced = league.fixture(t[0], t[1], AT + timedelta(hours=6))       # today, without a market
    league.market(started)
    league.market(later)
    assert plan_v2_report.matches(league.db, at=AT, days=2) == [league.soon, league.tomorrow]
    assert unpriced not in plan_v2_report.matches(league.db, at=AT, days=7) and later in plan_v2_report.matches(league.db, at=AT, days=7)
    with_figures(monkeypatch, {league.soon: (0.24, 0.26, 0.50)})
    with_prices(monkeypatch, {league.soon: quotes()})
    league.covered(league.soon, at=AT - timedelta(hours=2))
    r = plan_v2_report.report(league.db, at=AT)
    assert (r["matches"], r["plans"], r["failed"]) == (2, 2, []), "a plan for every match with a market"
    assert (r["version"], r["plan_version"], r["level_version"], r["inputs_version"]) == (
        "plan-v2-report-v2", "content-plan-v2", "evidence-level-v1", "plan-v2-inputs-v1")
    assert r["focus_mode"] == "resultado_mas_probable" and len(r["days"]) == 2
    assert r["focus"]["states"] == {"enunciable": 1, "no_enunciable": 0, "sin_seleccion": 1} and r["focus"]["missing"] == {"sin_cifra": 1}
    assert r["focus"]["selections"] == {"1X2:Away": 1} and r["price_missing"] == {}
    assert r["coverage"] == {"con_busqueda": 1, "sin_busqueda": 0, "sin_registro": 1} and r["context"] == {"no_packet": 2}
    assert sum(r["levels"].values()) == sum(r["supports_held"].values()) == sum(r["observed"].values()) == 2
    assert all(sum(counts.values()) == 2 for counts in r["answers"].values()) and set(r["answers"]) == set(plan_v2.QUESTIONS)
    assert r["answers"]["que_precio_existe"] == {"SIN_PRECIO": 1, "con_respuesta": 1} and r["answers"]["que_conclusion"]["SIN_SELECCION"] == 1
    assert r["supports"]["precio"] == 1 and r["supports"]["busqueda"] == 1 and r["supports"]["contexto"] == 0
    assert set(r["documents"]) == {"home:all", "home:home", "away:all", "away:away"} and all(d == {"ok": 2} for d in r["documents"].values())
    with_figures(monkeypatch, {league.soon: (0.24, 0.26, 0.50), league.tomorrow: (0.60, 0.22, 0.18)})
    both = plan_v2_report.report(league.db, at=AT)
    assert both["focus"]["states"] == {"enunciable": 2, "no_enunciable": 0, "sin_seleccion": 0} and both["focus"]["missing"] == {}
    assert both["focus"]["selections"] == {"1X2:Away": 1, "1X2:Home": 1} and both["price_missing"] == {"sin_precios": 1}
    assert "Sin referencia de precio: el partido no tiene precios en vigor: 1" in script.render(both)
    plain = plan_v2_report.report(league.db, at=AT, focus=inputs.FOCUS_NONE)
    assert plain["focus"]["states"] == {"enunciable": 0, "no_enunciable": 0, "sin_seleccion": 2} and plain["answers"]["que_precio_existe"] == {"SIN_PRECIO": 2}
    with pytest.raises(ValueError, match="selection"):
        plan_v2_report.report(league.db, at=AT, focus=inputs.FOCUS_ASKED)
    text = script.render(r)
    assert "Partidos con mercado por jugar: 2. Con plan: 2 (100 %)." in text and "Qué observamos:" in text and "sin registro: 1" in text
    json.dumps(r)


def test_a_match_whose_plan_cannot_be_built_is_counted_and_named_and_the_others_still_are(league: League, monkeypatch: pytest.MonkeyPatch) -> None:
    real = inputs.load

    def breaks(conn: psycopg.Connection[Any], fixture_id: int, **kw: Any) -> inputs.Loaded | None:
        if fixture_id == league.soon:
            conn.execute("SELECT 1 / 0")
        return real(conn, fixture_id, **kw)
    monkeypatch.setattr(inputs, "load", breaks)
    r = plan_v2_report.report(league.db, at=AT, focus=inputs.FOCUS_NONE)
    assert (r["matches"], r["plans"]) == (2, 1) and r["failed"] == [{"fixture_id": league.soon, "error": "DivisionByZero"}]
    assert "No se pudo construir el plan ni escribir la lectura de:" in script.render(r) and "(50 %)" in script.render(r)


def test_one_matchs_plan_is_shown_with_what_it_was_made_from(league: League, monkeypatch: pytest.MonkeyPatch) -> None:
    with_figures(monkeypatch, {league.soon: (0.24, 0.26, 0.50)})
    with_prices(monkeypatch, {league.soon: quotes()})
    shown = script.run(league.db, at=AT, days=2, focus=inputs.FOCUS_LIKELIEST, fixture=league.soon, asked=None)
    assert shown["fixture_id"] == league.soon and shown["plan"]["focus"]["selection"] == "Away" and len(shown["hash"]) == 64
    assert shown["notes"]["context"] == "no_packet" and shown["plan"]["version"] == "content-plan-v2"
    text = script.render_one(shown)
    assert "Club EA 2 - Club EA 3 (Liga EA)" in text and "Qué observamos" in text and "Qué precio existe" in text and "1X2 Away" in text
    asked = script.run(league.db, at=AT, days=2, focus=inputs.FOCUS_LIKELIEST, fixture=league.soon, asked=inputs.Asked("OU", "Over", 2.5))
    assert (asked["plan"]["focus"]["market"], asked["plan"]["focus"]["chosen_by"], asked["notes"]["focus"]["missing"]) == ("OU", "pedida", "sin_cifra")
    assert asked["plan"]["answers"][4]["block"]["books"] == 3, "a selection without a figure still has its price"
    with pytest.raises(ValueError, match="no such fixture"):
        script.run(league.db, at=AT, days=2, focus=inputs.FOCUS_NONE, fixture=2_000_000_000, asked=None)
    json.dumps(shown)


# ── read only ───────────────────────────────────────────────────────────────────────────────────────────

def test_everything_runs_in_a_read_only_transaction(league: League) -> None:
    league.covered(league.soon, at=AT - timedelta(hours=2))
    league.db.execute("SET LOCAL transaction_read_only = on")
    got = loaded(league, league.soon, focus=inputs.FOCUS_LIKELIEST)
    assert plan_v2.build(got.input).coverage == "con_busqueda"
    r = plan_v2_report.report(league.db, at=AT)
    assert (r["matches"], r["plans"], r["failed"]) == (2, 2, [])
    assert plan_v2_report.one(league.db, league.tomorrow, at=AT) is not None
    with pytest.raises(psycopg.errors.ReadOnlySqlTransaction):
        league.db.execute("INSERT INTO core.teams (provider_team_id, name) VALUES (1, 'x')")


def test_the_command_answers_on_a_database_and_its_connection_refuses_to_write(migrated_database: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert script.main(["--dsn", migrated_database, "--at", AT.isoformat(), "--json"]) == script.OK
    out = json.loads(capsys.readouterr().out)
    assert out["version"] == "plan-v2-report-v2" and out["plans"] == out["matches"] and out["failed"] == []
    assert script.main(["--dsn", migrated_database, "--at", AT.isoformat()]) == script.OK
    assert "Plan de contenido de seis preguntas (content-plan-v2)" in capsys.readouterr().out
    assert script.main(["--dsn", migrated_database, "--fixture", "2000000000"]) == script.CANNOT
    assert "no such fixture" in capsys.readouterr().err
    for bad in (["--at", "2026-12-01T12:00:00"], ["--days", "0"], ["--days", "8"], ["--market", "1X2"], ["--market", "1X2", "--selection", "Home"]):
        assert script.main(["--dsn", migrated_database, *bad]) == script.CANNOT, bad
    capsys.readouterr()
    with psycopg.connect(migrated_database, options=script.READ_ONLY) as conn, pytest.raises(psycopg.errors.ReadOnlySqlTransaction):
        conn.execute("INSERT INTO core.teams (provider_team_id, name) VALUES (1, 'x')")
