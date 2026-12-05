"""RP-7.1: the content plan of six questions (``content-plan-v2``) - which facts answer each question, chosen by code; the contrary fact
is mandatory when there is one; an answer with nothing says so and is never filled; a rumour never reaches the quick level; the model's raw
figure is never stated; the level of evidence is counted from written supports; the same input gives the same plan."""

from __future__ import annotations

import re
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from typing import Any, get_args

import pytest

from fbi.api.contracts.intelligence import vocab
from fbi.chronicle import claims
from fbi.chronicle import plan as v1
from fbi.chronicle import plan_v2 as p2
from fbi.intel import decision as decision_v1
from fbi.market import price_glossary, reader_odds
from fbi.stats import facts as sf
from fbi.stats import team

from .test_chronicle_plan import (
    AT,
    AWAY,
    AWAY_ID,
    COMP,
    FIXTURE,
    HOME,
    HOME_ID,
    inp,
    news,
    objective,
    reading,
)

DOC_AT = AT - timedelta(hours=6)
HOME_WIN = p2.Focus("1X2", "Home", 0.0, 0.58, "calibrated_with_market", "r-home")
OVER = p2.Focus("OU", "Over", 2.5, 0.61, "calibrated_no_market", "r-over")


def stat(team_id: int, key: str, hits: int, n: int, league_pct: int, *, line: float | None = None, scope: str = "season",
         context: str = "all", computed_at: Any = DOC_AT) -> sf.Fact:
    """A citable fact as RP-6.2 makes it: the weight is its own formula."""
    return sf.Fact(team_id, key, "resultado" if key in ("win", "draw", "loss") else "goles", "goals_ft@v1", line, hits, n, hits / n,
                   max(0, round(100 * hits / n) - 15), min(100, round(100 * hits / n) + 15), league_pct, league_pct / 100.0,
                   sf.weight_of(hits, n, league_pct), None, f"stat:team:{team_id}:7:{scope}:{context}:stats-docs-v1", computed_at, scope,
                   context)


def context(**changes: Any) -> v1.ContentPlan:
    base: dict[str, Any] = {"scenarios": reading(home=[objective("evitar_descenso", "abierto", proved=False)], away_no_objective=True)}
    return v1.build(inp(**(base | changes)))


STATS = (stat(HOME_ID, "win", 13, 18, 45),                  # the home side wins far more than its league: +2.3 standard errors
         stat(HOME_ID, "over_2_5", 13, 18, 52, line=2.5),   # +1.7
         stat(HOME_ID, "btts", 9, 18, 50),                  # 0: exactly what its league does
         stat(AWAY_ID, "loss", 11, 18, 38),                 # the away side loses more than its league: +2.0
         stat(AWAY_ID, "draw", 5, 18, 26),                  # +0.2: nearer than one standard error
         stat(AWAY_ID, "over_2_5", 5, 18, 52, line=2.5),    # -2.1: its matches go over far less than its league's
         stat(HOME_ID, "loss", 3, 5, 29, scope="u5"))       # +1.5 in its last five: the home side has been losing
LOSING = "S:11:loss:u5:all"
"""The one fact against a home win."""
NOTHING = v1.ContentPlan(FIXTURE, AT, HOME, AWAY, COMP, v1.MARKETS, (), (), (), v1.NO_DATA)
"""A first plan with no fact at all."""


def plan(**changes: Any) -> p2.Plan:
    base: dict[str, Any] = {"context": context(), "home_team_id": HOME_ID, "away_team_id": AWAY_ID, "stats": STATS, "focus": HOME_WIN,
                            "price": p2.PriceIn(6, 0.55, 1.818, AT - timedelta(minutes=20), 20, 1.95, "Bet365"),
                            "coverage": p2.CoverageIn(True, AT - timedelta(hours=2), 2, 3)}
    return p2.build(p2.Input(**(base | changes)))


def ids(p: p2.Plan, code: str) -> list[str]:
    return list(p.answer(code).facts)


S = "S:{}:{}:season:all".format


# ── the shape ────────────────────────────────────────────────────────────────────────────────────────────

def test_six_answers_in_their_one_order_and_every_fact_they_name_is_an_item_once() -> None:
    p = plan()
    assert [a.code for a in p.answers] == list(p2.QUESTIONS) and len(p2.QUESTIONS) == 6
    assert (p.version, p.level_version) == ("content-plan-v2", "evidence-level-v1")
    named = [i for a in p.answers for i in a.facts if a.code != "que_lo_respalda"]
    assert set(named) == set(p.by_id()) and len(p.items) == len({i.id for i in p.items})
    assert all(set(a.mandatory) <= set(a.facts) for a in p.answers)
    assert set(p.answer("que_lo_respalda").facts) == set(p.by_id()), "what backs it cites every fact told"
    assert (p.fixture_id, p.home, p.away, p.at, p.context_hash) == (7001, HOME, AWAY, AT, context().hash)


def test_the_same_input_gives_the_same_plan_and_the_hash_ignores_only_the_clock() -> None:
    a, b = plan(), plan()
    assert a == b and a.hash == b.hash and len(a.hash) == 64
    later = plan(context=replace(context(), at=AT + timedelta(minutes=5)))
    assert later.hash == a.hash, "the same facts five minutes later are the same plan"
    assert plan(focus=OVER).hash != a.hash and plan(stats=STATS[:3]).hash != a.hash and plan(coverage=None).hash != a.hash
    assert a.as_json()["answers"][0]["code"] == "que_observamos" and a.as_json()["focus"]["stated"] is True


def test_it_is_pure_it_imports_the_first_plan_and_the_statistical_facts_and_nothing_else_of_ours() -> None:
    text = Path(p2.__file__).read_text(encoding="utf-8")
    assert re.findall(r"^(?:from|import) fbi[\w.]*.*$", text, flags=re.M) == ["from fbi.chronicle import plan as v1",
                                                                              "from fbi.stats import facts as stat_facts"]
    assert not re.search(r"psycopg|datetime\.now|\.execute\(|os\.environ|anthropic", text)


def test_the_numbers_it_borrows_are_the_ones_of_their_owners() -> None:
    assert p2.MIN_BOOKS == reader_odds.MIN_HOUSES == price_glossary.FAIR_PRICE_HOUSES == 3
    assert timedelta(minutes=p2.MAX_PRICE_AGE_MINUTES) == decision_v1.MAX_PRICE_AGE
    trends = {t.key for t in team.TRENDS}
    assert set(p2.OVER_KEYS.values()) <= trends and {key for table in p2.RELATION.values() for _side, key in table} <= trends
    assert {t.line for t in team.TRENDS if t.key in p2.OVER_KEYS.values()} == set(p2.OVER_KEYS)
    assert set(claims.KINDS) >= (p2.STAKES | p2.PEOPLE | p2.RISKS | p2.CERTAIN | p2.NOT_QUICK)
    assert not (p2.STAKES & p2.PEOPLE) and not (p2.STAKES & p2.RISKS) and not (p2.PEOPLE & p2.RISKS)
    assert set(p2.BASES) == set(get_args(vocab.FigureBase)) == {"raw", "calibrated_no_market", "calibrated_with_market"} and p2.RAW in p2.BASES
    assert set(p2.STATE_OF.values()) | {"informativo"} == set(p2.STATES)


# ── a trend and the focus ───────────────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize(("focus", "side", "key", "sign"), [
    (("1X2", "Home", 0.0), "home", "win", 1), (("1X2", "Home", 0.0), "home", "draw", -1), (("1X2", "Home", 0.0), "home", "loss", -1),
    (("1X2", "Home", 0.0), "away", "loss", 1), (("1X2", "Home", 0.0), "away", "win", -1), (("1X2", "Home", 0.0), "away", "draw", -1),
    (("1X2", "Away", 0.0), "away", "win", 1), (("1X2", "Away", 0.0), "home", "loss", 1), (("1X2", "Away", 0.0), "home", "win", -1),
    (("1X2", "Draw", 0.0), "home", "draw", 1), (("1X2", "Draw", 0.0), "away", "draw", 1), (("1X2", "Draw", 0.0), "home", "win", -1),
    (("1X2", "Draw", 0.0), "away", "loss", -1),
    (("OU", "Over", 2.5), "home", "over_2_5", 1), (("OU", "Under", 2.5), "away", "over_2_5", -1), (("OU", "Over", 3.5), "home", "over_3_5", 1),
    (("OU", "Over", 2.5), "home", "over_1_5", 0), (("OU", "Over", 2.5), "home", "over_3_5", 0), (("OU", "Over", 4.5), "home", "over_3_5", 0),
    (("OU", "Over", 2.5), "home", "btts", 0), (("OU", "Exact", 2.5), "home", "over_2_5", 0),
    (("BTTS", "Yes", 0.0), "home", "btts", 1), (("BTTS", "No", 0.0), "away", "btts", -1), (("BTTS", "Yes", 0.0), "home", "over_2_5", 0),
    (("1X2", "Home", 0.0), "home", "btts", 0), (("1X2", "Home", 0.0), "home", "corners_over_9_5", 0),
    (("CORNERS", "Over", 9.5), "home", "corners_over_9_5", 0), (("1X2", "Home", 0.0), None, "win", 0), (("1X2", "Home", 0.0), "neutral", "win", 0),
    (("OU", "Over", 2.5), None, "over_2_5", 0), (("OU", "Under", 2.5), "neutral", "over_2_5", 0),
])
def test_what_a_trend_going_up_says_of_the_focus(focus: tuple[str, str, float], side: str | None, key: str, sign: int) -> None:
    assert p2.relation_of(p2.Focus(*focus), side, key) == sign


@pytest.mark.parametrize(("focus", "side", "key", "sign"), [
    (("DC", "1X", 0.0), "home", "win", 1), (("DC", "1X", 0.0), "home", "draw", 1), (("DC", "1X", 0.0), "home", "loss", -1),
    (("DC", "1X", 0.0), "away", "win", -1), (("DC", "X2", 0.0), "away", "draw", 1), (("DC", "X2", 0.0), "home", "win", -1),
    (("DC", "12", 0.0), "home", "draw", -1), (("DC", "12", 0.0), "away", "win", 1),
    (("AH", "Home", -0.75), "home", "win", 1), (("AH", "Home", -0.75), "home", "draw", -1), (("AH", "Home", -0.75), "away", "loss", 1),
    (("AH", "Home", 0.5), "home", "draw", 1), (("AH", "Home", 0.0), "home", "draw", 0), (("AH", "Away", -1.0), "away", "win", 1),
    (("AH", "Away", -1.0), "home", "win", -1), (("AH", "Away", 1.25), "home", "draw", 1), (("AH", "Home", -0.5), "home", "btts", 0),
    (("OU", "Over", 2.75), "home", "over_2_5", 1), (("OU", "Under", 2.25), "away", "over_2_5", -1), (("OU", "Over", 2.0), "home", "over_2_5", 1),
    (("OU", "Under", 2.0), "home", "over_1_5", -1), (("OU", "Over", 2.0), "home", "over_1_5", 0), (("OU", "Under", 1.25), "home", "over_1_5", -1),
    (("OU", "Over", 4.0), "home", "over_3_5", 1), (("OU", "Over", 4.25), "home", "over_3_5", 0), (("OU", "Under", 5.5), "home", "over_3_5", 0),
])
def test_ia286_double_chance_handicaps_and_uncounted_lines_have_their_arguments(focus: tuple[str, str, float], side: str, key: str,
                                                                                 sign: int) -> None:
    """IA-286 (C-18): measured 4/5-dic, every AH and DC selection and every total off 1.5/2.5/3.5 was «sin_respaldo» for want of a row."""
    assert p2.relation_of(p2.Focus(*focus), side, key) == sign


def test_the_table_is_the_same_seen_from_either_side_and_without_a_focus_nothing_is_an_argument() -> None:
    swap = {"home": "away", "away": "home"}
    assert {(swap[s], k): v for (s, k), v in p2.RELATION[("1X2", "Home")].items()} == dict(p2.RELATION[("1X2", "Away")])
    assert {k: -v for k, v in p2.RELATION[("BTTS", "Yes")].items()} == dict(p2.RELATION[("BTTS", "No")])
    assert all(p2.relation_of(None, side, t.key) == 0 for side in ("home", "away") for t in team.TRENDS)


def test_a_statistical_fact_is_an_item_with_its_frequency_its_sample_its_league_and_its_document() -> None:
    f = STATS[0]
    i = p2.stat_item(f, side="home", team=HOME, focus=HOME_WIN)
    assert (i.id, i.kind, i.side, i.source, i.known_at, i.sample, i.quick) == (S(HOME_ID, "win"), "stat.trend", "home", f.document_id, DOC_AT, 18, True)
    assert i.params == {"team": HOME, "key": "win", "family": "resultado", "hits": 13, "n": 18, "league_pct": 45, "wilson_pct": [57, 87],
                        "scope": "season", "context": "all", "direction": "mas_que_la_liga"}
    assert i.weight == f.weight > 2 and i.relation == p2.FAVOUR
    assert p2.stat_item(f, side="home", team=HOME, focus=p2.Focus("1X2", "Away")).relation == p2.AGAINST
    wins_less = stat(HOME_ID, "win", 3, 18, 45)
    assert p2.stat_item(wins_less, side="home", team=HOME, focus=HOME_WIN).relation == p2.AGAINST, "going DOWN, the table's sign turns"
    assert p2.stat_item(wins_less, side="home", team=HOME, focus=p2.Focus("1X2", "Away")).relation == p2.FAVOUR
    assert p2.stat_item(wins_less, side="home", team=HOME, focus=HOME_WIN).params["direction"] == "menos_que_la_liga"
    assert p2.stat_item(f, side="home", team=HOME, focus=OVER).relation is None and p2.stat_item(f, side="home", team=HOME, focus=None).relation is None
    assert p2.stat_item(STATS[1], side="home", team=HOME, focus=OVER).params["line"] == 2.5


# ── que_observamos ─────────────────────────────────────────────────────────────────────────────────────

def test_what_we_observe_is_the_facts_in_favour_of_the_focus_the_heaviest_first() -> None:
    p = plan()
    assert ids(p, "que_observamos") == [S(HOME_ID, "win"), S(AWAY_ID, "loss")] and p.answer("que_observamos").abstention is None
    assert [round(p.by_id()[i].weight or 0, 1) for i in ids(p, "que_observamos")] == [2.3, 2.0]
    over = plan(focus=OVER)
    assert ids(over, "que_observamos") == [S(HOME_ID, "over_2_5")], "for a total, only the trend of its own line in its favour"
    under = plan(focus=p2.Focus("OU", "Under", 2.5, 0.39, "calibrated_no_market", "r-under"))
    assert ids(under, "que_observamos") == [S(AWAY_ID, "over_2_5")], "the away side goes over less than its league: in favour of the under"


def test_without_a_focus_it_observes_the_heaviest_trends_two_or_three_and_never_three_of_one_team() -> None:
    p = plan(focus=None)
    assert ids(p, "que_observamos") == [S(HOME_ID, "win"), S(AWAY_ID, "over_2_5"), S(AWAY_ID, "loss")]
    many = (*STATS, stat(HOME_ID, "over_1_5", 18, 18, 75, line=1.5), stat(HOME_ID, "scores", 18, 18, 70, line=0.5))
    chosen = ids(plan(focus=None, stats=many), "que_observamos")
    assert len(chosen) == p2.MAX_OBSERVED == 3 and sum(1 for i in chosen if i.startswith(f"S:{HOME_ID}:")) == p2.MAX_PER_TEAM == 2


def test_a_trend_of_a_team_is_observed_once_by_its_heaviest_reading_and_may_still_be_against_in_another_period() -> None:
    at_home = stat(HOME_ID, "win", 8, 9, 45, context="home")   # the same trend at home: heavier than over the whole season
    last_five = stat(HOME_ID, "win", 0, 5, 45, scope="u5")      # and in its last five it has not won: the same trend, against
    p = plan(stats=(*STATS[:6], at_home, last_five))
    assert ids(p, "que_observamos") == ["S:11:win:season:home", S(AWAY_ID, "loss")], "not the season's reading as well"
    assert abs(p.by_id()["S:11:win:season:home"].weight or 0) > abs(STATS[0].weight)
    assert p.answer("que_puede_salir_mal").block["contrary"] == "S:11:win:u5:all", "the last five say the opposite, and it is told"
    assert len({(i.side, i.params["key"]) for i in p.quick("que_observamos")}) == len(p.quick("que_observamos"))


def test_a_trend_nearer_than_one_standard_error_to_its_league_is_not_an_observation() -> None:
    near = (stat(HOME_ID, "win", 9, 18, 45), stat(AWAY_ID, "loss", 8, 18, 38))
    p = plan(stats=near)
    assert (ids(p, "que_observamos"), p.answer("que_observamos").abstention) == ([], "SIN_DESVIO_DE_LA_LIGA")
    assert plan(stats=()).answer("que_observamos").abstention == p2.NO_STATISTICS == "SIN_ESTADISTICAS"
    exactly = replace(stat(HOME_ID, "win", 12, 18, 45), weight=p2.MIN_WEIGHT)
    assert ids(plan(stats=(exactly,)), "que_observamos") == [S(HOME_ID, "win")], "at one standard error it is one"
    assert ids(plan(stats=(replace(exactly, weight=0.999),)), "que_observamos") == []


def test_a_trend_exactly_at_its_leagues_rate_is_a_statistic_and_never_an_observation() -> None:
    level = STATS[2]
    assert level.weight == 0, "nine of eighteen in a league of fifty per cent"
    for focus in (HOME_WIN, p2.Focus("BTTS", "Yes", 0.0, 0.5, "calibrated_no_market", "r-btts"), None):
        p = plan(stats=(level,), focus=focus)
        assert (ids(p, "que_observamos"), p.answer("que_observamos").abstention) == ([], "SIN_DESVIO_DE_LA_LIGA"), "there ARE statistics"
        assert not any(i.kind == "stat.trend" for i in p.items) and "estadistica" not in p.supports and p.contradicted is False


def test_with_a_focus_and_trends_that_depart_but_none_in_its_favour_the_answer_says_exactly_that() -> None:
    against = plan(stats=(STATS[6],))  # the home side has been losing: against a home win
    assert (ids(against, "que_observamos"), against.answer("que_observamos").abstention) == ([], p2.NO_FAVOUR)
    assert p2.NO_FAVOUR == "SIN_HECHO_A_FAVOR" and against.answer("que_puede_salir_mal").mandatory == (LOSING,), "and the one against is told"
    unrelated = plan(stats=(STATS[1], STATS[5]))  # totals: the table does not relate them to a home win
    assert unrelated.answer("que_observamos").abstention == "SIN_HECHO_A_FAVOR" and unrelated.answer("que_puede_salir_mal").block["contrary"] is None
    assert not any(i.kind == "stat.trend" for i in unrelated.items), "a trend that is no argument for the focus is not told"
    described = plan(stats=(STATS[1], STATS[5]), focus=None)
    assert ids(described, "que_observamos") == [S(AWAY_ID, "over_2_5"), S(HOME_ID, "over_2_5")], "without a focus the same trends are observed"
    assert len({p2.NO_FAVOUR, p2.NO_STATISTICS, p2.EMPTY["que_observamos"]}) == 3, "three silences, three words"


def test_a_fact_of_another_team_or_computed_after_the_plan_is_not_read() -> None:
    other = stat(999, "win", 18, 18, 45)
    late = stat(HOME_ID, "win", 14, 18, 45, computed_at=AT + timedelta(seconds=1))
    undated = stat(HOME_ID, "win", 14, 18, 45, computed_at=None)
    p = plan(stats=(other, late, undated))
    assert p.items == tuple(i for i in p.items if i.kind != "stat.trend") and p.answer("que_observamos").abstention == p2.NO_STATISTICS
    on_time = stat(HOME_ID, "win", 14, 18, 45, computed_at=AT)
    assert ids(plan(stats=(on_time,)), "que_observamos") == [S(HOME_ID, "win")], "computed at the plan's own moment it is known"
    assert plan(home_team_id=None, away_team_id=None).answer("que_observamos").abstention == p2.NO_STATISTICS, "without the teams' ids no fact is theirs"


# ── por_que_importa ────────────────────────────────────────────────────────────────────────────────────

def test_why_it_matters_is_what_each_plays_for_and_who_is_missing_from_the_first_plan() -> None:
    p = plan()
    by = p.by_id()
    told = [by[i].kind for i in ids(p, "por_que_importa")]
    assert told[:2] == ["scenario.no_objective", "scenario.open"], "the engine's proof first: it is mandatory in the first plan"
    assert sorted(told[2:4]) == ["absence.out", "news.confirmed"] and told[4] == "news.probable", "the mandatory ones before the optional one"
    assert len(told) == p2.MAX_STAKES + p2.MAX_PEOPLE
    assert set(p.answer("por_que_importa").mandatory) == {i for i in ids(p, "por_que_importa") if by[i].kind in ("scenario.no_objective", "absence.out", "news.confirmed")}
    absence = next(by[i] for i in ids(p, "por_que_importa") if by[i].kind == "absence.out")
    assert "reason" not in absence.params and absence.params["player"] == "Mauro Arambarri" and absence.params["kind"] == "injury"
    assert not any(by[i].kind in p2.RISKS for i in ids(p, "por_que_importa")), "a doubt or a rumour is never why it matters"


def test_with_no_context_fact_the_answer_is_empty_and_says_so() -> None:
    bare = v1.build(inp(story=(), news=(), thin=False, lineups_confirmed=True))
    p = plan(context=bare)
    assert (ids(p, "por_que_importa"), p.answer("por_que_importa").abstention) == ([], "SIN_CONTEXTO")


# ── que_puede_salir_mal ────────────────────────────────────────────────────────────────────────────────

def test_the_contrary_fact_of_most_weight_is_mandatory_whenever_there_is_one() -> None:
    p = plan()
    wrong = p.answer("que_puede_salir_mal")
    assert wrong.facts[0] == LOSING == wrong.mandatory[0] == wrong.block["contrary"] and len(wrong.mandatory) == 1
    assert p.by_id()[LOSING].relation == p2.AGAINST and LOSING not in ids(p, "que_observamos")
    over = plan(focus=OVER)
    assert over.answer("que_puede_salir_mal").block["contrary"] == S(AWAY_ID, "over_2_5"), "for a total, the trend of its own line going the other way"
    under = plan(focus=p2.Focus("OU", "Under", 2.5, 0.39, "calibrated_no_market", "r-under"))
    assert under.answer("que_puede_salir_mal").block["contrary"] == S(HOME_ID, "over_2_5")
    none = plan(stats=STATS[:1])
    assert none.answer("que_puede_salir_mal").block["contrary"] is None and none.answer("que_puede_salir_mal").mandatory == (), "never invented"
    weak = plan(stats=(STATS[0], stat(AWAY_ID, "win", 6, 18, 30)))
    assert weak.answer("que_puede_salir_mal").block["contrary"] is None, "a contrary trend nearer than one standard error is not a fact against"


def test_the_doubts_the_rumours_and_what_is_not_known_follow_and_a_rumour_never_reaches_the_quick_level() -> None:
    p = plan()
    by = p.by_id()
    kinds = [by[i].kind for i in ids(p, "que_puede_salir_mal")]
    assert kinds[0] == "stat.trend" and set(kinds[1:]) == {"absence.doubtful", "news.rumour", "unknown.lineups"}
    rumour = next(by[i] for i in ids(p, "que_puede_salir_mal") if by[i].kind == "news.rumour")
    assert rumour.quick is False and rumour.params["level"] == "rumor"
    assert [i.kind for i in p.quick("que_puede_salir_mal")] == [k for k in kinds if k != "news.rumour"]
    assert all(i.quick for i in p.items if i.kind not in p2.NOT_QUICK)
    assert all(by[i].quick for i in ids(p, "por_que_importa")) and len(p.quick("que_observamos")) == 2


def test_the_complement_is_given_only_for_a_figure_that_may_be_stated() -> None:
    wrong = plan().answer("que_puede_salir_mal")
    assert (wrong.block["complement"], wrong.block["reading_id"]) == (0.42, "r-home")
    raw = plan(focus=replace(HOME_WIN, base="raw")).answer("que_puede_salir_mal")
    assert "complement" not in raw.block and raw.block["complement_missing"] == "cifra_en_bruto", "the model's raw number is never an argument"
    for unbacked in (replace(HOME_WIN, p=None), replace(HOME_WIN, reading_id=None), replace(HOME_WIN, base=None), replace(HOME_WIN, base="otra")):
        block = plan(focus=unbacked).answer("que_puede_salir_mal").block
        assert "complement" not in block and block["complement_missing"] in ("sin_cifra", "cifra_en_bruto") and unbacked.stated is False
    assert plan(focus=replace(HOME_WIN, p=None)).answer("que_puede_salir_mal").block["complement_missing"] == "sin_cifra"
    assert "complement" not in plan(focus=None).answer("que_puede_salir_mal").block and "complement_missing" not in plan(focus=None).answer("que_puede_salir_mal").block


def test_with_nothing_against_and_nothing_unknown_the_answer_is_empty_never_filled() -> None:
    calm = context(story=tuple(f for f in inp().story if f.code != "absence"), news=(), lineups_confirmed=True)
    assert not any(f.kind in p2.RISKS for f in calm.facts)
    p = plan(context=calm, stats=STATS[:1], focus=None)
    assert (ids(p, "que_puede_salir_mal"), p.answer("que_puede_salir_mal").abstention) == ([], "SIN_DATO_CONTRARIO")
    with_figure = plan(context=calm, stats=STATS[:1])
    assert with_figure.answer("que_puede_salir_mal").abstention is None and with_figure.answer("que_puede_salir_mal").block["complement"] == 0.42


# ── que_precio_existe ──────────────────────────────────────────────────────────────────────────────────

def test_the_price_is_the_markets_reference_and_the_plan_has_no_word_for_value() -> None:
    price = plan().answer("que_precio_existe")
    assert price.abstention is None and price.facts == ()
    assert price.block == {"reference": "consenso_vigente", "consensus": 0.55, "books": 6, "as_of": (AT - timedelta(minutes=20)).isoformat(),
                           "age_minutes": 20, "best_odds": 1.95, "bookmaker": "Bet365", "fair_odds": 1.818}
    text = Path(p2.__file__).read_text(encoding="utf-8")
    assert not re.search(r"[\"'](edge|ev|value|valor|ventaja|expected_value|stake)[\"']", text), "no key about value, an edge or a stake"
    assert all("value" not in k and "valor" not in k and "edge" not in k for k in price.block)


def test_fewer_than_three_houses_are_not_a_reference_and_no_price_is_said_as_no_price() -> None:
    two = plan(price=p2.PriceIn(2, 0.55, None, AT, 5, 1.95, "Bet365")).answer("que_precio_existe")
    assert two.abstention == "REFERENCIA_INSUFICIENTE" and "fair_odds" not in two.block and (two.block["books"], two.block["consensus"]) == (2, 0.55)
    two_with_odds = plan(price=p2.PriceIn(2, 0.55, 1.818, AT, 5)).answer("que_precio_existe")
    assert two_with_odds.abstention == p2.NO_REFERENCE and "fair_odds" not in two_with_odds.block, "fair odds are never passed on for two houses"
    three_without = plan(price=p2.PriceIn(3, 0.55, None, AT, 5)).answer("que_precio_existe")
    assert three_without.abstention == p2.NO_REFERENCE
    assert plan(price=p2.PriceIn(3, 0.55, 1.818, AT, 5)).answer("que_precio_existe").abstention is None
    for nothing in (None, p2.PriceIn(0), p2.PriceIn(4, None)):
        empty = plan(price=nothing).answer("que_precio_existe")
        assert (empty.abstention, dict(empty.block)) == ("SIN_PRECIO", {})
    assert plan(focus=None).answer("que_precio_existe").abstention == "SIN_PRECIO", "a price is the price of a selection"
    assert "best_odds" not in plan(price=p2.PriceIn(4, 0.55, 1.818, AT, 5)).answer("que_precio_existe").block


# ── que_lo_respalda ────────────────────────────────────────────────────────────────────────────────────

def test_what_backs_it_is_the_source_the_date_and_the_sample_of_every_fact_the_figure_and_the_price() -> None:
    p = plan()
    cited = {c["id"]: c for c in p.answer("que_lo_respalda").block["citations"]}
    assert set(cited) == set(p.by_id()) | {"F:r-home", "P:consenso_vigente"}
    win = cited[S(HOME_ID, "win")]
    assert win == {"id": S(HOME_ID, "win"), "source": STATS[0].document_id, "known_at": DOC_AT.isoformat(), "sample": 18}
    assert cited["F:r-home"] == {"id": "F:r-home", "source": "forecast-v2", "known_at": None, "sample": None, "base": "calibrated_with_market"}
    assert cited["P:consenso_vigente"] == {"id": "P:consenso_vigente", "source": "C-14", "known_at": (AT - timedelta(minutes=20)).isoformat(), "sample": 6}
    assert all(c["source"] for c in cited.values())
    raw = {c["id"] for c in plan(focus=replace(HOME_WIN, base="raw")).answer("que_lo_respalda").block["citations"]}
    assert "F:r-home" not in raw, "a figure that is not stated is not cited"
    nothing = plan(context=NOTHING, stats=(), focus=None, price=None)
    assert (nothing.answer("que_lo_respalda").abstention, nothing.answer("que_lo_respalda").block["citations"]) == ("SIN_HECHOS", [])
    assert [a.abstention for a in nothing.answers] == ["SIN_ESTADISTICAS", "SIN_CONTEXTO", "SIN_HECHOS", "SIN_DATO_CONTRARIO", "SIN_PRECIO",
                                                       "SIN_SELECCION"] and nothing.items == ()
    assert set(p2.EMPTY) == set(p2.QUESTIONS), "every answer has the word for having nothing"


# ── the level of evidence and the conclusion ───────────────────────────────────────────────────────────

@pytest.mark.parametrize(("supports", "contradicted", "level"), [
    (p2.SUPPORTS, False, "alta"), (p2.SUPPORTS[:3], False, "alta"), (("estadistica", "precio", "busqueda"), False, "alta"),
    (("busqueda", "contexto", "estadistica"), False, "alta"),
    (p2.SUPPORTS, True, "media"), (p2.SUPPORTS[:3], True, "media"),
    (p2.SUPPORTS[1:], False, "media"),  # everything known around the match and nothing strong observed: never high
    (p2.SUPPORTS[:2], False, "media"), (p2.SUPPORTS[:2], True, "media"), (p2.SUPPORTS[2:], False, "media"), (p2.SUPPORTS[2:], True, "media"),
    (p2.SUPPORTS[:1], False, "baja"), (p2.SUPPORTS[3:], False, "baja"), (p2.SUPPORTS[:1], True, "baja"), ((), False, "baja"), ((), True, "baja"),
    (("estadistica", "estadistica", "otra"), False, "baja"), (("estadistica", "contexto", "otra"), False, "media"),
    (("estadistica", "otra", "una_mas"), False, "baja"),
])
def test_the_level_of_evidence_is_counted_from_its_supports(supports: tuple[str, ...], contradicted: bool, level: str) -> None:
    assert p2.level_of(supports, contradicted) == level and level in p2.LEVELS


def test_the_four_supports_are_what_the_plan_holds() -> None:
    p = plan()
    assert p.supports == p2.SUPPORTS == ("estadistica", "contexto", "precio", "busqueda") and (p.level, p.contradicted) == ("alta", False)
    assert plan(stats=STATS[1:]).supports == ("estadistica", "contexto", "precio", "busqueda"), "the away side's losses alone are over the threshold"
    assert "estadistica" in plan(stats=(replace(STATS[0], weight=p2.STRONG_WEIGHT),)).supports, "at two standard errors it is a support"
    assert "estadistica" not in plan(stats=(replace(STATS[0], weight=1.999),)).supports
    described = plan(focus=None)
    assert described.supports == ("estadistica", "contexto", "busqueda"), "without a focus: what it observes; a price is the price of a selection"
    assert (described.level, described.contradicted) == ("alta", False) and "estadistica" not in plan(focus=None, stats=STATS[1:2]).supports
    no_proof = v1.build(inp(story=tuple(f for f in inp().story if f.code != "absence"), news=(news(102, "PROBABLE"),)))
    assert "contexto" not in plan(context=no_proof).supports, "a probable item and an open table are not certain"
    open_only = plan(context=context(story=tuple(f for f in inp().story if f.code != "absence"), news=(),
                                     scenarios=reading(home=[objective("evitar_descenso", "abierto", proved=False)])))
    assert "scenario.open" in {open_only.by_id()[i].kind for i in ids(open_only, "por_que_importa")}
    assert "contexto" not in open_only.supports, "an objective that is still open proves nothing"
    under = plan(focus=p2.Focus("OU", "Under", 2.5, 0.39, "calibrated_no_market", "r-under"))
    assert (under.by_id()[S(AWAY_ID, "over_2_5")].weight or 0) < -p2.STRONG_WEIGHT, "the away side goes over far LESS than its league"
    assert "estadistica" in under.supports and under.contradicted is False, "going down far enough is as strong as going up"
    assert "precio" not in plan(price=p2.PriceIn(2, 0.55, None, AT, 5)).supports
    assert "precio" not in plan(price=p2.PriceIn(6, 0.55, 1.818, AT - timedelta(hours=4), 181)).supports, "an old reference travels and does not support"
    assert "precio" in plan(price=p2.PriceIn(6, 0.55, 1.818, AT - timedelta(hours=3), 180)).supports
    assert "precio" not in plan(price=p2.PriceIn(6, 0.55, 1.818, None, None)).supports, "a reference of unknown age is not fresh"
    assert "busqueda" not in plan(coverage=p2.CoverageIn(False)).supports and "busqueda" not in plan(coverage=None).supports


def test_a_reading_that_observes_nothing_strong_is_never_high_whatever_else_is_known() -> None:
    weak = plan(stats=(replace(STATS[0], weight=1.5),))
    assert ids(weak, "que_observamos") == [S(HOME_ID, "win")], "it is observed: it is not strong"
    assert (weak.supports, weak.level, weak.contradicted) == (("contexto", "precio", "busqueda"), "media", False)
    assert weak.answer("que_conclusion").block["missing"] == ["estadistica"]
    blind = plan(stats=())
    assert (blind.supports, blind.level) == (("contexto", "precio", "busqueda"), "media")
    heavy_but_unrelated = plan(stats=(replace(STATS[0], weight=1.5), STATS[5]))
    assert abs(STATS[5].weight) > p2.STRONG_WEIGHT and "estadistica" not in heavy_but_unrelated.supports, "a trend that is no argument backs nothing"
    assert heavy_but_unrelated.contradicted is False, "nor does it contradict"


def test_a_contrary_fact_as_heavy_as_the_best_in_favour_contradicts_the_reading() -> None:
    heavier = (STATS[0], stat(AWAY_ID, "win", 16, 18, 30))  # the away side wins far more than its league: against, and heavier
    p = plan(stats=heavier)
    assert p.contradicted is True and p.level == "media" and len(p.supports) == 4
    lighter = plan()
    assert lighter.contradicted is False and abs(lighter.by_id()[LOSING].weight or 0) < abs(lighter.by_id()[S(HOME_ID, "win")].weight or 0)
    level = plan(stats=(STATS[0], replace(stat(AWAY_ID, "win", 16, 18, 30), weight=STATS[0].weight)))
    assert level.contradicted is True, "as heavy as the best in favour is enough"
    only_against = plan(stats=(stat(AWAY_ID, "win", 16, 18, 30),))
    assert only_against.contradicted is True and "estadistica" not in only_against.supports
    mixed = plan(stats=(STATS[0], replace(STATS[3], weight=1.2), STATS[6]))
    assert [round(abs(mixed.by_id()[i].weight or 0), 1) for i in ids(mixed, "que_observamos")] == [2.3, 1.2]
    assert 1.2 < abs(mixed.by_id()[LOSING].weight or 0) < 2.3 and mixed.contradicted is False, "weighed against the heaviest observed, not the lightest"
    assert plan(focus=None).contradicted is False, "a description has nothing to contradict"


def test_the_coverage_says_whether_the_web_was_searched_and_no_record_is_not_a_search() -> None:
    assert (plan().coverage, plan(coverage=p2.CoverageIn(False)).coverage, plan(coverage=None).coverage) == ("con_busqueda", "sin_busqueda", "sin_registro")
    assert p2.coverage_of(None) == p2.NO_RECORD and set(p2.COVERAGE) == {"con_busqueda", "sin_busqueda", "sin_registro"}
    assert plan(coverage=None).answer("que_conclusion").block["coverage"] == "sin_registro"


@pytest.mark.parametrize(("word", "state"), [
    ("APROBADO", "recomendada"), ("RECOMMENDED", "recomendada"), ("CAUTELA", "cautela"), ("CAUTION", "cautela"), ("INVESTIGACION", "en_estudio"),
    ("WATCH", "en_estudio"), ("RECHAZADO", "rechazada"), ("REJECTED", "rechazada"), ("ABSTAIN", "abstencion"), (" rechazado ", "rechazada"),
    ("OTRA_PALABRA", "en_estudio"),
])
def test_the_words_of_the_decision_engines_as_the_states_of_a_conclusion(word: str, state: str) -> None:
    assert p2.state_of(p2.DecisionIn(word, "decision-v1")) == state


def test_the_conclusion_is_the_code_of_a_template_by_state_and_level_and_with_no_decision_it_is_informative() -> None:
    c = plan().answer("que_conclusion")
    assert c.abstention is None and c.facts == ()
    assert c.block == {"template": "informativo_alta", "state": "informativo", "level": "alta", "supports": list(p2.SUPPORTS), "missing": [],
                       "contradicted": False, "coverage": "con_busqueda", "engine": None}
    assert p2.state_of(None) == "informativo"
    private = plan(decision=p2.DecisionIn("CAUTELA", "decision-v1"), coverage=None, price=None).answer("que_conclusion").block
    assert (private["template"], private["engine"], private["missing"]) == ("cautela_media", "decision-v1", ["precio", "busqueda"])
    low = plan(stats=(), coverage=None, price=None, context=NOTHING).answer("que_conclusion")
    assert low.block["template"] == "informativo_baja" and low.block["supports"] == []
    assert {f"{s}_{lv}" for s in p2.STATES for lv in p2.LEVELS} >= {c.block["template"], private["template"], low.block["template"]}


def test_without_a_focus_there_is_no_conclusion_about_a_selection() -> None:
    p = plan(focus=None)
    c = p.answer("que_conclusion")
    assert (c.abstention, c.block["template"]) == ("SIN_SELECCION", "sin_seleccion") and p.focus is None and p.as_json()["focus"] is None
    assert ids(p, "que_observamos") and ids(p, "por_que_importa"), "it still describes the match"
