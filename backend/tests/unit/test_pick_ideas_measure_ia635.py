"""How the picks born from a reading are measured (IA-635): the two things the owner asked for before a reader sees one, registered before the first pick was given.

What is held here: the protocol says the numbers of the code; days are drawn whole; a look is refused until its sample is there, reads the first two hundred and no
other, and says one of three words; and what the simulation and the script count is what a reading said."""

from __future__ import annotations

import random
from datetime import UTC, date, datetime, timedelta
from typing import Any

import pytest
from scripts import ia_pick_ideas as tool

from fbi.picks.ideas import answers, choose, measure, reasons
from fbi.picks.ideas import catalogue as cat
from fbi.picks.ideas.measure import Settled
from fbi.research import protocol
from tests.unit.idea_matches import (
    AT,
    KICKOFF,
    better_away,
    goals,
    open_match,
    result,
    sheet_of,
    usual_board,
)
from tests.unit.idea_matches import board_of as board

FINGERPRINT = "65d15bba85f268ac06e1ee05a440406c1875823c9d0624147187684406c91d4e"
FIRST = date(2026, 12, 30)


def pick(i: int, *, day: int = 0, said: float = 0.55, won: bool = True, odds: float = 1.9, closing: float | None = 0.54) -> Settled:
    return Settled(pick_id=i, day=FIRST + timedelta(days=day), idea="abierto", band="prioridad", evidence="alta", layers=3, confirmed=False, stood=True, said=said, houses=0.53,
                   odds=odds, second=odds - 0.03, won=won, closing=closing)


def many(n: int, *, said: float, happens: float, value: float, days: int = 30, seed: int = 7) -> list[Settled]:
    """``n`` picks of ``said`` that happen ``happens`` of the times, at a price worth ``value`` more than nothing at the close, five points up or down."""
    rng = random.Random(seed)
    return [pick(i, day=i % days, said=said, won=rng.random() < happens, odds=1.9, closing=(1 + value + (0.05 if i // 5 % 2 else -0.05)) / 1.9) for i in range(n)]


# ── the protocol ────────────────────────────────────────────────────────────────────────�

def test_it_is_registered_before_the_first_pick_and_says_the_numbers_of_the_code() -> None:
    p = protocol.require(measure.PROTOCOL)
    assert protocol.fingerprint(p) == FINGERPRINT == protocol.stamp(measure.PROTOCOL)["fingerprint"]
    assert p.registered_on == "2027-01-01" and "tras este registro" in p.data and "1,5 puntos" in p.question and cat.BEHIND == 0.015
    assert cat.VERSION in p.unit and cat.VERSION in p.question and "Prospectivo" in p.split
    assert f"{measure.LOOKS[0]} picks" in p.min_sample and str(measure.LOOKS[1]) in p.min_sample and f"{measure.MIN_DAYS} días" in p.min_sample
    assert "2.000 remuestreos" in p.primary_metric and measure.DRAWS == 2000
    assert "-1 %" in p.pass_rule and measure.V_FLOOR == -0.01
    assert "Pasar no publica nada" in p.pass_rule and "él decide" in p.pass_rule, "readers see a pick when the owner says so"
    assert "también el que después se confirmó, se cambió o se retiró" in p.unit.replace("  ", " "), "a pick is never left out for how it went"


def test_the_first_protocol_was_closed_as_it_was_written_and_its_picks_count_for_no_other() -> None:
    """A new version of the ideas carries its own protocol (IA-712): the picks of ``ideas-v1`` are kept, told and settled, and only counted."""
    first = protocol.require(measure.CLOSED)
    assert (first.registered_on, datetime(2026, 12, 30, 5, tzinfo=UTC)) == ("2026-12-28", tool.SINCE) and cat.FIRST in first.unit and "30-dic-2026 a las 05:00 UTC" in first.data
    assert "una versión nueva de las ideas lleva su propio protocolo" in first.reject_rule
    assert cat.OF_THE_IDEAS == (cat.FIRST, cat.VERSION) and cat.FIRST not in cat.VERSIONS and set(cat.GIVEN) == {cat.FIRST, *cat.VERSIONS}
    assert cat.FIRST not in tool.PROTOCOLS and measure.CLOSED not in tool.PROTOCOLS.values()
    for x in ("null", "alternative", "primary_metric", "pass_rule", "reject_rule", "min_sample", "exclusions", "stopping"):
        assert getattr(protocol.require(measure.PROTOCOL), x) == getattr(first, x), x


# ── what is measured ───────────────────────────────────────────────────────────────────�

def test_what_was_said_what_happened_and_what_the_price_was_worth() -> None:
    rows = [pick(1, said=0.6, won=True, odds=2.0, closing=0.52), pick(2, day=1, said=0.5, won=False, odds=1.8, closing=0.5), pick(3, day=2, said=0.55, won=True, odds=1.9, closing=None)]
    s = measure.summary(rows, seed=1, draws=200)
    assert (s["picks"], s["days"], s["with_close"]) == (3, 3, 2)
    assert s["said"] == pytest.approx(0.55) and s["happened"] == pytest.approx(2 / 3) and s["difference"] == pytest.approx(2 / 3 - 0.55)
    assert s["value_at_close"] == pytest.approx((0.04 - 0.1) / 2) and s["profit"] == pytest.approx((1.0 - 1 + 0.9) / 3)
    assert s["profit_second"] == pytest.approx((0.97 - 1 + 0.87) / 3)
    assert measure.summary([], seed=1) == {"picks": 0}


def test_the_days_are_drawn_whole_and_the_same_each_time() -> None:
    """Ten picks of one afternoon are one afternoon: what is drawn again is the day."""
    one_day_all_won = [pick(i, day=0, won=True) for i in range(10)] + [pick(10 + i, day=1, won=False) for i in range(10)]
    low, high = measure.interval(one_day_all_won, lambda r: float(r.won), seed=3) or (9, 9)
    assert (low, high) == (0.0, 1.0), "with two days the interval is as wide as the two"
    assert measure.interval(one_day_all_won, lambda r: float(r.won), seed=3) == (low, high)
    assert measure.interval(one_day_all_won[:10], lambda r: float(r.won), seed=3) is None, "one day says nothing of the next"


def test_a_look_is_refused_until_its_sample_is_there() -> None:
    rows = many(199, said=0.55, happens=0.55, value=0.01)
    assert measure.ready(rows) is None and measure.ready([*rows, pick(999, day=3)]) == 200
    assert measure.ready([pick(i, day=i % 20) for i in range(300)]) is None, "twenty days are not twenty-one"
    assert measure.ready([*rows, *(pick(1000 + i, day=i % 30, closing=None) for i in range(50))]) is None, "one without a closing price does not count"
    assert measure.ready(many(400, said=0.55, happens=0.55, value=0.01), taken=1) == 400 and measure.ready(many(900, said=0.5, happens=0.5, value=0), taken=2) is None
    with pytest.raises(LookupError, match="no permite mirar"):
        measure.verdict(rows, seed=1)


@pytest.mark.parametrize(("happens", "value", "word"), [(0.55, 0.01, "PASA"), (0.38, 0.01, "NO PASA"), (0.55, -0.03, "NO PASA"), (0.55, -0.003, "INCONCLUSO")])
def test_the_verdict_is_one_of_three_words(happens: float, value: float, word: str) -> None:
    """What we say has to happen and the price has to hold; half a point under at the close is neither."""
    found = measure.verdict(many(260, said=0.55, happens=happens, value=value, seed=11), seed=protocol.require(measure.PROTOCOL).seed)
    assert (found["verdict"], found["size"], found["picks"], found["look"]) == (word, 200, 200, 1)


def test_the_look_reads_the_first_two_hundred_and_no_other() -> None:
    first = many(200, said=0.55, happens=0.55, value=0.01)
    later = [pick(5000 + i, day=i % 30, won=False, closing=0.3) for i in range(150)]
    assert measure.verdict([*later, *first], seed=5) == measure.verdict(first, seed=5)


# ── the script ─────────────────────────────────────────────────────────────────────────�

def read(*changes: Any, prices: Any = None, score: tuple[int, int] | None = None) -> dict[str, Any]:
    """A match as the script writes it down, without a database."""
    sheet = sheet_of(*changes)
    choices = choose.decide(reasons.readings(sheet), sheet, prices or usual_board(), at=AT)
    picks = [{"idea": c.idea.name, "outcome": c.outcome, "unbacked": answers.unbacked(k), "content": k} for c in choices if c.outcome != "sin_pick" for k in (answers.content(c, sheet),)]
    return {"fixture": 1, "home": sheet.home, "away": sheet.away, "competition": sheet.competition, "kickoff": KICKOFF.isoformat(), "read_at": AT.isoformat(), "kind": None,
            "has_stats": sheet.has_stats, "lineups": False, "looked": sorted(sheet.looked), "ideas": [tool.summed(c, sheet) for c in choices], "picks": picks, "seconds": 0.2,
            **({} if score is None else {"score": list(score)})}


def test_it_counts_what_the_readings_said() -> None:
    clear = read(better_away)
    plain = read()
    short = read(better_away, prices=usual_board(away_odds=1.72))
    said = tool.counted([clear, plain, short])
    assert (said["matches"], said["with_stats"], said["given"], said["matches_with_a_pick"], said["by_idea"]) == (3, 3, 1, 1, {"superior:away": 1})
    assert said["ideas_that_hold"] == 2 and said["why_not_of_those_that_hold"] == {"precio_corto": 1} and said["unbacked"] == []
    assert "Braga" in tool.tell(clear) and ">> " in tool.tell(clear) and ">> " not in tool.tell(short)
    assert "Lectura clara, sin pick: la mejor cuota es 1,72 y lo justo es 1,82." in tool.tell(short), "why there is none is said as the page says it"
    one = next(i for i in short["ideas"] if i["idea"] == "superior:away")
    assert (one["label"], one["why_not"], one["why"]) == ("Braga es superior", "precio_corto", "Lectura clara, sin pick: la mejor cuota es 1,72 y lo justo es 1,82.")


def test_a_simulated_pick_is_graded_and_has_no_closing_price() -> None:
    won, lost = read(better_away, score=(0, 1)), read(better_away, score=(2, 2))
    done = tool.simulated([won, lost, read(score=(5, 0))])
    assert [(r.idea, r.won, r.odds, r.said, r.closing) for r in done] == [("superior:away", True, 1.86, 0.55, None), ("superior:away", False, 1.86, 0.55, None)]
    assert done[0].day == (KICKOFF - timedelta(hours=5)).date() and done[0].second == pytest.approx(1.83)
    both = tool.simulated([read(open_match, prices=board(*result(0.4, 0.27, 0.33), *goals(0.6, odds=(1.8, 2.1))), score=(2, 1))])
    assert [(r.idea, r.won) for r in both] == [("abierto", True)]


def kept(i: int, **changes: Any) -> dict[str, Any]:
    return {"id": i, "known_at": datetime(2027, 1, 4, 3, tzinfo=UTC), "idea": "abierto", "scope": "pick", "band": "prioridad", "odds": 1.9, "second_odds": None, "p_page": 0.55, "p_houses": 0.53,
            "content": {"evidence": "alta", "layers_for": ["estadistica", "llegada"], "reasons": [{"confirmed": False}, {"confirmed": True}]}, "event": "confirmado", "status": "win",
            "closing_fair": 0.54} | changes


def test_a_pick_is_read_as_it_was_given_and_only_when_it_was_won_or_lost() -> None:
    rows = [kept(1), kept(2, status="loss", event="retirado", closing_fair=None), kept(3, status="push"), kept(4, status=None), kept(5, status="void"), kept(6, scope="estudio")]
    done = tool.settled(rows)
    assert [(r.pick_id, r.won, r.stood, r.confirmed, r.closing) for r in done] == [(1, True, True, True, 0.54), (2, False, False, True, None)], "a withdrawn pick counts like the rest"
    assert done[0].day == date(2027, 1, 3), "the day is Bogotá's"
    assert tool.progress(rows) == {"protocol": "SA-IA712-IDEAS2", "given": 5, "settled": 2, "with_close": 1, "days": 1, "needs": {"picks": [200, 400], "days": 21}}


def test_the_look_of_the_script_refuses_and_says_how_many_there_are(capsys: pytest.CaptureFixture[str]) -> None:
    assert tool._the_look([kept(1)], second=False) == tool.NOT_YET and "1 picks con cierre en 1 días" in capsys.readouterr().out
    rows = [kept(i, known_at=datetime(2027, 1, 1, 15, tzinfo=UTC) + timedelta(days=i % 25), status="win" if i % 9 < 5 else "loss") for i in range(220)]
    assert tool._the_look(rows, second=False) == tool.OK
    out = capsys.readouterr().out
    assert '"verdict": "PASA"' in out and FINGERPRINT in out and '"by_band"' in out
