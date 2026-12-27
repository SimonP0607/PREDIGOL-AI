"""What each man who starts a match will do in it (sixth axis, IA-584, ``starters-v1``): the arithmetic, the correction and the measurement file. No database."""

from __future__ import annotations

import json
import math
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from typing import Any

import numpy as np
import pytest
from apps.worker import scheduler
from scripts import ia_starters as script

from fbi.familylevel import starters, starters_job
from fbi.familylevel.starters import LINES, POSITIONS, STATS, Curve, Line, Past, Said, Stat

AT = datetime(2027, 1, 6, 18, 0, tzinfo=UTC)
HOW = Stat(20.0, 0.0, {"G": 0.0005, "D": 0.03, "M": 0.1, "F": 0.25, "?": 0.08})


def past(days: float, minutes: int = 90, *, started: bool = True, his: dict[str, int] | None = None, side: dict[str, int] | None = None) -> Past:
    return Past(AT - timedelta(days=days), minutes, started, his or {}, side or {})


def weighed(*matches: Past) -> list[tuple[Past, float]]:
    return [(p, starters.weight(p.kickoff, AT)) for p in matches]


# ── his part and his minutes ────────────────────────────────────────────────────────────────────────────────────

def test_his_part_is_what_he_takes_of_what_his_team_counts_while_he_is_on_held_to_his_position() -> None:
    assert starters.part([], "goals", "F", HOW) == pytest.approx(0.25), "nothing is known of him: he is a man of his position"
    today = weighed(past(0.0, his={"goals": 1}, side={"goals": 2}))
    assert starters.part(today, "goals", "F", HOW) == pytest.approx((1 + 20 * 0.25) / (2 + 20))
    half = weighed(past(0.0, 45, his={"goals": 1}, side={"goals": 2}))
    assert starters.part(half, "goals", "F", HOW) == pytest.approx((1 + 5) / (1 + 20)), "in half a match his team had one goal's worth of him"
    old = weighed(past(starters.HALF_LIFE_DAYS, his={"goals": 1}, side={"goals": 2}))
    assert starters.part(old, "goals", "F", HOW) == pytest.approx((0.5 + 5) / (1 + 20)), "ten months ago weighs half"


def test_a_match_that_does_not_bring_a_count_says_nothing_of_it_and_one_that_does_says_a_zero() -> None:
    none = weighed(past(0.0, his={"goals": 0}, side={"goals": 3}))
    assert starters.part(none, "shots_on", "F", HOW) == pytest.approx(0.25), "the shots of that match are not known"
    assert starters.part(none, "goals", "F", HOW) == pytest.approx(5 / 23), "his goals are: none of three"


def test_his_minutes_are_his_own_when_he_starts_held_to_the_usual_ones() -> None:
    assert starters.minutes_when_starting([], "F") == 80.0 and starters.minutes_when_starting([], "G") == 89.5
    seen = weighed(past(0.0, 60), past(0.0, 30, started=False))
    assert starters.minutes_when_starting(seen, "M") == pytest.approx((60 + 3 * 80) / 4), "the night he came on does not say how long he starts for"


def test_the_chance_of_passing_a_line_is_the_counts() -> None:
    assert float(starters.over(0.4, 0.0, 0.5)) == pytest.approx(1 - math.exp(-0.4))
    assert float(starters.over(0.4, 0.0, 1.5)) == pytest.approx(1 - math.exp(-0.4) * 1.4)
    r = 1 / 0.2
    none = (r / (r + 1.3)) ** r
    assert float(starters.over(1.3, 0.2, 0.5)) == pytest.approx(1 - none)
    assert float(starters.over(1.3, 0.2, 1.5)) == pytest.approx(1 - none - r * (1.3 / (r + 1.3)) * none)
    assert float(starters.over(0.0, 0.0, 0.5)) == starters.MIN_CHANCE, "never a zero"


# ── the correction ──────────────────────────────────────────────────────────────────────────────────────────────

def told(n: int, *, mean: float = 0.4, rate: float, position: str = "F", competition: int = 7, days: float = 10.0, seed: int = 3) -> Said:
    """``n`` starts of one kind that were said a mean and came in at ``rate``."""
    came = np.zeros(n)
    came[: round(n * rate)] = 1.0
    np.random.default_rng(seed).shuffle(came)
    return Said(np.full(n, mean), np.full(n, float(POSITIONS.index(position))), np.full(n, float(competition)), np.full(n, days), came)


def test_without_a_word_of_what_happened_the_correction_stays_as_it_was() -> None:
    before = Line({"F": Curve((0.1, 0.9, 0.0), ((50.0, 0, 0), (0, 50.0, 0), (0, 0, 50.0)))}, {7: (3.0, 100.0)})
    nobody = told(0, rate=0.0)
    after = starters.learnt(0.5, HOW, nobody, before, kept=0.5, kept_leagues=0.5)
    assert after.curves["F"].terms == pytest.approx((0.1, 0.9, 0.0)) and after.curves["F"].sure[0][0] == pytest.approx(25.0)
    assert after.leagues == {7: (1.5, 50.0)} and starters.learnt(0.5, HOW, nobody, before, kept=0.0, kept_leagues=0.0).leagues == {}


def test_it_learns_the_level_that_happened_and_a_competition_moves_it_less_the_less_it_has_been_seen() -> None:
    chance = float(starters.over(0.4, 0.0, 0.5))
    after = starters.learnt(0.5, HOW, told(20_000, rate=0.25), Line(), kept=0.0, kept_leagues=0.0)
    assert chance == pytest.approx(0.3297, abs=1e-4) and after.says(chance, "F", 99) == pytest.approx(0.25, abs=0.003)
    assert after.says(chance, "D", 99) == pytest.approx(chance), "of the defenders nothing was seen"

    both = [told(4000, rate=0.25), told(4000, rate=0.35, competition=8, seed=4)]
    said = Said(*(np.concatenate([getattr(b, name) for b in both]) for name in ("mean", "position", "competition", "days", "count")))
    after = starters.learnt(0.5, HOW, said, Line(), kept=0.0, kept_leagues=0.0)
    low, all_, high = (after.says(chance, "F", c) for c in (7, 99, 8))
    assert 0.25 < low < all_ < high < 0.35 and all_ == pytest.approx(0.30, abs=0.004)


def test_only_the_last_days_teach_a_line_and_what_was_known_weighs_what_is_left_of_it() -> None:
    chance = float(starters.over(0.4, 0.0, 0.5))
    late = told(5000, rate=0.20, days=starters.LEARN_DAYS + 5)
    assert starters.learnt(0.5, HOW, late, Line(), kept=0.0, kept_leagues=0.0).says(chance, "F", 99) == pytest.approx(chance), "too long ago for the line"
    assert starters.learnt(0.5, HOW, late, Line(), kept=0.0, kept_leagues=0.0).says(chance, "F", 7) < chance, "not for its competition"

    before = starters.learnt(0.5, HOW, told(20_000, rate=0.25), Line(), kept=0.0, kept_leagues=0.0)
    new = told(5000, rate=0.35, competition=99)
    held, half, gone = (starters.learnt(0.5, HOW, new, before, kept=k, kept_leagues=0.0).says(chance, "F", 1) for k in (1.0, 0.5, 0.0))
    assert 0.25 < held < half < gone == pytest.approx(0.35, abs=0.01)


def test_a_line_goes_to_json_and_back() -> None:
    line = starters.learnt(0.5, HOW, told(3000, rate=0.25), Line(), kept=0.0, kept_leagues=0.0)
    back = starters.line_from_json(json.loads(json.dumps(starters.line_as_json(line))))
    assert back.says(0.3, "F", 7) == pytest.approx(line.says(0.3, "F", 7), abs=1e-5) and set(back.curves) == set(POSITIONS)
    with pytest.raises(ValueError, match="does not exist"):
        starters.line_from_json({"curves": {"X": {"terms": [0, 1, 0], "sure": [[0, 0, 0]] * 3}}, "leagues": {}})


# ── the measurement file, and what is said with it ──────────────────────────────────────────────────────────────

def test_the_file_is_of_this_version_and_every_line_passed_the_test_of_a_readers_line() -> None:
    known = starters.load()
    assert known.measured["version"] == starters.VERSION and known.digest == known.file == starters.parse(known.measured).digest
    assert set(known.lines) == {(s, line) for s in STATS for line in LINES[s]} and datetime.fromisoformat(known.measured["at"]).weekday() == 0
    for s in STATS:
        for line in LINES[s]:
            m = known.measured["stats"][s]["lines"][str(line)]["measured"]
            assert m["passes"] and m["starts"] >= 100_000 and m["worst_stretch"] <= 0.02, (s, line)
            assert abs(m["said"] - m["happened"]) <= min(0.015, 0.5 * m["happened"]), (s, line)
            assert known.left_out[(s, line)] == frozenset(m["left_out"]) and len(m["left_out"]) <= 2
    assert known.stats["goals"].phi == 0.0 < known.stats["shots_on"].phi
    assert known.stats["goals"].base["F"] > known.stats["goals"].base["M"] > known.stats["goals"].base["D"] > known.stats["goals"].base["G"]


@pytest.mark.parametrize("change", [{"version": "starters-v0"}, {"stats": {}}])
def test_a_file_of_another_kind_is_refused(change: dict[str, Any]) -> None:
    with pytest.raises(ValueError, match=r"measurement is of|counts are"):
        starters.parse({**starters.load().measured, **change})


def test_two_or_more_is_never_likelier_than_one_or_more_and_a_line_is_not_said_where_it_did_not_say_well() -> None:
    known = starters.load()
    his = weighed(*(past(7.0 * i, his=dict.fromkeys(STATS, 1), side={"goals": 2, "assists": 2, "shots_on": 5, "fouls": 11, "cards": 2}) for i in range(1, 30)))
    for stat in STATS:
        for competition in (1, 48):
            c = starters.says(known, stat, side=4.0, past=his, position="F", competition=competition, minutes=85.0)
            said = [c.over[line] for line in LINES[stat] if line in c.over]
            assert said == sorted(said, reverse=True) and all(0 < p < 1 for p in said)
            assert set(c.over) == {line for line in LINES[stat] if competition not in known.left_out[(stat, line)]}
            assert c.mean == pytest.approx(4.0 * c.part * 85.0 / 90.0)


def test_a_man_who_scores_more_is_said_to_score_more_and_a_side_that_will_score_more_too() -> None:
    known = starters.load()

    def chance(goals: int, side: float, position: str = "F") -> float:
        his = weighed(*(past(7.0 * i, his={"goals": int(i <= goals)}, side={"goals": 2}) for i in range(1, 25)))
        return starters.says(known, "goals", side=side, past=his, position=position, competition=1, minutes=85.0).over[0.5]

    assert chance(2, 1.5) < chance(12, 1.5) < chance(12, 2.5) and chance(0, 1.5, "D") < chance(0, 1.5, "F")


# ── the walk of the script says what the module says ────────────────────────────────────────────────────────────

def test_the_walk_keeps_each_man_as_the_module_weighs_him() -> None:
    rng = np.random.default_rng(5)
    kicked = [AT - timedelta(days=300 - 9 * i) for i in range(30)]
    every: list[dict[str, Any]] = []
    for i, k in enumerate(kicked):
        men = [["h" if m < 11 else "a", 100 + m, bool((m + i) % 4), "GDMF"[m % 4], int(rng.integers(20, 91)), *(int(x) for x in rng.poisson(0.7, len(STATS))), True] for m in range(22)]
        every.append({"f": i, "c": 1, "k": k.isoformat(), "men": men})
    sides = {s: dict.fromkeys(range(30), (1.7, 1.1)) for s in STATS}
    hold = dict.fromkeys(STATS, 1e-9)
    rows, base = script.walk_rows(iter(every), sides, start=0.0, hold=hold)
    last = [r for r in rows if r[7] == 29]
    assert len(last) == len(STATS) * sum(1 for m in every[-1]["men"] if m[2]) and set(base) == set(STATS)
    flat = {s: Stat(1e-9, 0.0, dict.fromkeys(POSITIONS, 0.1)) for s in STATS}
    for column, mean, count, position, _, _, _, _, man in last:
        stat = STATS[int(column)]
        his = []
        for d in every[:-1]:
            side = next(m[0] for m in d["men"] if m[1] == man)
            me = next(m for m in d["men"] if m[1] == man)
            total = {s: sum(m[5 + j] for m in d["men"] if m[0] == side) for j, s in enumerate(STATS)}
            p = Past(datetime.fromisoformat(d["k"]), me[4], me[2], {s: me[5 + j] for j, s in enumerate(STATS)}, total)
            his.append((p, starters.weight(p.kickoff, kicked[-1])))
        where = POSITIONS[int(position)]
        said = (1.7 if man < 111 else 1.1) * starters.part(his, stat, where, flat[stat]) * starters.minutes_when_starting(his, where) / 90.0
        assert mean == pytest.approx(said, rel=1e-6), (man, stat)
        assert count == next(m for m in every[-1]["men"] if m[1] == man)[5 + int(column)]


def test_a_line_is_judged_in_all_in_its_worst_stretch_and_where_it_is_played() -> None:
    q, y = np.full(8000, 0.31), np.zeros(8000)
    y[::3] = 1.0
    where = np.repeat([1.0, 2.0], 4000)
    fine = script.judged(q, y, where)
    assert fine["passes"] is False and fine["worst_stretch"] == pytest.approx(0.0234, abs=1e-3), "two points and a third off in its stretch"
    fine = script.judged(np.full(8000, 0.333), y, where)
    assert fine["passes"] and fine["left_out"] == [] and fine["competitions"] == 2 and fine["starts"] == 8000
    y[:4000] = 0.0
    y[:4000:5] = 1.0
    y[4000:] = 0.0
    y[4000::2] = 1.0
    assert script.judged(np.full(8000, 0.35), y, where)["left_out"] == [1, 2], "right in all and wrong in each"


# ── the switch and the worker ───────────────────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize(("said", "mode"), [(None, "off"), ("", "off"), ("on", "off"), ("1", "off"), ("shadow", "shadow"), (" SHADOW ", "shadow")])
def test_the_switch_is_off_unless_it_says_shadow(said: str | None, mode: str) -> None:
    assert starters_job.mode({} if said is None else {starters_job.SWITCH: said}) == mode


def test_the_men_are_said_right_after_their_match_and_the_week_is_learnt_with_the_long_pass(monkeypatch: pytest.MonkeyPatch) -> None:
    from fbi.families import job as families
    from fbi.familylevel import match_job
    from fbi.market import catalogue

    ran: list[tuple[str, Any]] = []

    class Conn:
        @contextmanager
        def transaction(self) -> Any:
            yield

    @contextmanager
    def connect() -> Any:
        yield Conn()

    def matches(_conn: Any, *, now: datetime, code_version: str, every: bool) -> match_job.PassReport:
        ran.append(("match", every))
        return match_job.PassReport(now)

    def men(_conn: Any, *, now: datetime, code_version: str) -> starters_job.PassReport:
        ran.append(("men", now))
        return starters_job.PassReport(now, due=1)

    def week(_conn: Any, *, now: datetime, code_version: str) -> dict[str, Any]:
        ran.append(("week", now))
        return {"week": "", "learnt": True}

    monkeypatch.setattr(scheduler, "_connect", connect)
    monkeypatch.setattr(scheduler, "now", lambda: AT)
    monkeypatch.setattr(scheduler, "code_version", lambda: "test")
    monkeypatch.setattr(catalogue, "sync", lambda _conn: ran.append(("catalogue", None)) or catalogue.SyncReport(keys_written=4))  # type: ignore[func-returns-value]
    monkeypatch.setattr(families, "run_job", lambda *a, **k: ran.append(("families", k["now"])))
    monkeypatch.setattr(match_job, "run_pass", matches)
    monkeypatch.setattr(starters_job, "run_pass", men)
    monkeypatch.setattr(starters_job, "learn_week", week)
    monkeypatch.setenv(match_job.SWITCH, "shadow")
    monkeypatch.delenv("FBI_FAMILY_LEVEL", raising=False)

    monkeypatch.delenv(starters_job.SWITCH, raising=False)
    scheduler._family_forecasts_now()
    assert scheduler._starters_now(AT) == {} and [r[0] for r in ran] == ["catalogue", "families", "match"], "off, nothing of it runs"

    ran.clear()
    monkeypatch.setenv(starters_job.SWITCH, "shadow")
    scheduler._family_forecasts_now()
    assert ran[-2:] == [("match", True), ("week", AT)] and scheduler._starters_now(AT)["due"] == 1

    monkeypatch.setattr(starters_job, "run_pass", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("the database is away")))
    monkeypatch.setattr(starters_job, "learn_week", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("the database is away")))
    monkeypatch.setattr(catalogue, "sync", lambda _conn: (_ for _ in ()).throw(RuntimeError("the database is away")))
    ran.clear()
    scheduler._family_forecasts_now()
    assert [r[0] for r in ran] == ["families", "match"] and scheduler._starters_now(AT) == {} == scheduler._starters_week_now(AT), "it never stops the pass it hangs from"
