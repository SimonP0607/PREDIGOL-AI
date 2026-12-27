"""Who is missing from each side and what it does to its corners, its cards and its shots (sixth axis, IA-578, ``family-match-v1``): the pure half -
what a man is of his team, what a sheet or a list leaves out, the factor and the file it is read from -, the stored rows of a count read back and
stated again, and what a reader gets. The pass over a real database is in tests/integration/test_family_squad_ia578.py."""

from __future__ import annotations

import json
import math
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest
from apps.worker import scheduler

from fbi.api import switches
from fbi.api.services import market_probs, reader_lines
from fbi.families.fit import Dispersion, prediction
from fbi.familylevel import league, level, match_job, own, squad
from fbi.market import half_corners
from fbi.market import reader_lines as rl
from fbi.ops.run_watchdog import timeout_for

AT = datetime(2026, 12, 27, 12, tzinfo=UTC)
ELEVEN = range(1, 12)
MATCH = {man: (90, 2 if man <= 5 else 0) for man in ELEVEN} | {12: (0, 0), 13: (0, 0)}
"""Eleven men who play every minute; the first five take the ten shots."""


def team_of(*past: dict[int, tuple[int, int]]) -> squad.Usual:
    found = squad.usual(past)
    assert found is not None
    return found


TEAM = team_of(*[MATCH] * 8)


def sheet(starting: Any, seated: Any = range(20, 27)) -> dict[int, bool]:
    return {**dict.fromkeys(starting, True), **dict.fromkeys(seated, False)}


# ── what a man is of his team ─────────────────────────────────────────────────────────────────────────────────

def test_the_parts_of_a_team_add_up_to_one_and_the_shots_are_held_to_the_minutes() -> None:
    assert TEAM.matches == 8 and set(TEAM.parts) == set(ELEVEN), "a man who never played is no part of it"
    assert (sum(m for m, _ in TEAM.parts.values()), sum(s for _, s in TEAM.parts.values())) == pytest.approx((1.0, 1.0))
    minutes, shots = TEAM.parts[1]
    assert minutes == pytest.approx(1 / 11) and shots == pytest.approx((16 + squad.HOLD / 11) / (80 + squad.HOLD))
    assert TEAM.parts[11][1] == pytest.approx(squad.HOLD / 11 / (80 + squad.HOLD)), "who never shot is still a little of the shots"
    assert TEAM.of([1, 2, 99]) == pytest.approx((2 / 11, 2 * shots)), "one who had not played adds nothing"


def test_too_few_matches_or_half_a_sheet_say_nothing_and_only_the_window_counts() -> None:
    assert squad.usual([MATCH] * (squad.MIN_MATCHES - 1)) is None
    half = dict.fromkeys(range(1, 9), (90, 1))
    assert squad.usual([half] * 10) is None and squad.usual([half, *[MATCH] * squad.MIN_MATCHES]) == squad.usual([MATCH] * squad.MIN_MATCHES)
    older = {man + 100: v for man, v in MATCH.items()}
    team = squad.usual([MATCH] * squad.WINDOW + [older] * 5)
    assert team is not None and team.matches == squad.WINDOW and all(man < 100 for man in team.parts)


# ── what is missing ──────────────────────────────────────────────────────────────────────────────────────────

def test_the_sheet_says_who_is_not_there_and_who_sits() -> None:
    found = squad.off_the_sheet(TEAM, sheet([*range(3, 12), 30, 31], [2, *range(20, 27)]))
    assert found is not None
    gone, seated = TEAM.parts[1], TEAM.parts[2]
    assert found.row() == pytest.approx((gone[0], gone[1], seated[0], seated[1])), "man 1 is not in the squad and man 2 is on the bench"
    assert squad.off_the_sheet(TEAM, sheet(ELEVEN)) == squad.NOBODY


@pytest.mark.parametrize("half", [sheet(range(1, 11)), sheet(range(1, 13)), sheet(ELEVEN, range(20, 24))])
def test_a_sheet_that_is_not_whole_says_nothing(half: dict[int, bool]) -> None:
    assert squad.off_the_sheet(TEAM, half) is None


def test_the_list_says_who_is_out_and_nothing_of_the_bench() -> None:
    found = squad.listed_out(TEAM, {1, 2, 77})
    assert (found.minutes_out, found.shots_out) == pytest.approx(TEAM.of([1, 2])) and (found.minutes_seated, found.shots_seated) == (0.0, 0.0)


OTHER = team_of(*[{man + 50: v for man, v in MATCH.items()}] * 8)
MINE, THEIRS = sheet(ELEVEN), sheet(range(51, 62), range(70, 77))


def test_two_sheets_filed_under_the_other_side_are_read_the_right_way() -> None:
    assert not squad.crossed(TEAM, OTHER, MINE, THEIRS) and squad.crossed(TEAM, OTHER, THEIRS, MINE)
    right = squad.squads(TEAM, OTHER, sheets={"home": MINE, "away": THEIRS})
    assert right == squad.squads(TEAM, OTHER, sheets={"home": THEIRS, "away": MINE}) == squad.Squads("sheet", squad.NOBODY, squad.NOBODY)


def test_the_sheets_come_first_then_the_list_and_nothing_known_says_nothing() -> None:
    both = {"home": MINE, "away": THEIRS}
    assert squad.squads(TEAM, OTHER, sheets=both, absent={1}).basis == "sheet", "the list is not read once the sheets are there"  # type: ignore[union-attr]
    listed = squad.squads(TEAM, OTHER, sheets={"home": MINE}, absent={1})
    assert listed is not None and listed.basis == "list" and listed.home.minutes_out == pytest.approx(1 / 11) and listed.away == squad.NOBODY
    assert squad.squads(TEAM, OTHER) is None and squad.squads(None, OTHER, sheets=both, absent={1}) is None


# ── what it does ─────────────────────────────────────────────────────────────────────────────────────────────

WAY = {"used": True, "matches": 9000, "own": {"minutes_out": 0.0, "shots_out": -0.4}, "rival": {"minutes_out": 0.3},
       "own_usual": {"minutes_out": 0.1, "shots_out": 0.1}, "rival_usual": {"minutes_out": 0.1}, "limits": [0.9, 1.1]}
BODY = {"version": squad.VERSION, "from": "2025-12-18", "to": "2026-12-25",
        "counts": {key: {"sheet": WAY, "list": {**WAY, "used": key != "yellow_ft"}} for key in match_job.READ_FROM}}
EFFECTS = squad.parse(BODY)


def test_an_average_match_keeps_its_mean_and_the_factor_stays_inside_what_was_measured() -> None:
    effect = EFFECTS.of("shots_ft", "sheet")
    assert effect is not None
    usual = squad.Missing(minutes_out=0.1, shots_out=0.1)
    assert effect.factor(usual, usual) == pytest.approx(1.0)
    assert effect.factor(squad.Missing(minutes_out=0.3, shots_out=0.2), usual) == pytest.approx(math.exp(-0.04)), "its shooters are out: it shoots less"
    assert effect.factor(usual, squad.Missing(minutes_out=0.3)) == pytest.approx(math.exp(0.06)), "its rival's men are out: it shoots more"
    assert effect.factor(squad.Missing(shots_out=0.9), usual) == 0.9 and effect.factor(squad.NOBODY, squad.Missing(minutes_out=1.0)) == 1.1


def test_a_way_that_gained_nothing_is_not_used_and_a_file_of_something_else_is_refused() -> None:
    assert EFFECTS.of("yellow_ft", "list") is None and EFFECTS.of("yellow_ft", "sheet") is not None
    with pytest.raises(ValueError, match="not of squad-v1"):
        squad.parse({**BODY, "version": "squad-v0"})
    with pytest.raises(ValueError, match="does not exist"):
        squad.parse({**BODY, "counts": {"shots_ft": {"sheet": {**WAY, "own": {"goals_out": 1.0}}}}})
    assert squad.parse({**BODY, "counts": {**BODY["counts"], "corners_ft": {}}}).digest != EFFECTS.digest  # type: ignore[dict-item]


def test_the_file_in_use_was_measured_for_every_count_and_says_what_one_expects_of_it() -> None:
    kept = json.loads(squad.FILE.read_text(encoding="utf-8"))
    effects = squad.load()
    assert set(kept["counts"]) == set(match_job.READ_FROM) and kept["window"] == squad.WINDOW and kept["window_days"] == squad.WINDOW_DAYS
    for count, ways in kept["counts"].items():
        for basis, m in ways.items():
            assert m["used"] == (effects.of(count, basis) is not None) and (m["matches"] >= 3000 or not m["used"]), (count, basis)
            assert not m["used"] or (m["gain"] >= 2 * m["gain_error"] - 0.02 and m["ahead"] > 0), (count, basis)
            assert 0.7 < m["limits"][0] < 1.0 < m["limits"][1] < 1.4, (count, basis)
    depleted, whole = squad.Missing(minutes_out=0.45, shots_out=0.45), squad.NOBODY
    for count in ("corners_ft", "shots_ft", "shots_on_target_ft"):
        effect = effects.of(count, "sheet")
        assert effect is not None and effect.factor(depleted, whole) < 0.97 < 1.03 < effect.factor(whole, depleted), count


# ── a stored count, read back and stated again ─────────────────────────────────────────────────────────────

SHOTS = next(s for s in match_job.SPECS if s.key == "shots_ft")
KEYS = frozenset({"SHOTS_OU", "SHOTS_OU_HOME", "SHOTS_OU_AWAY", "SHOTS_1X2", "SHOTS_DC"})


def rows_of(home: float, away: float, spread: Dispersion) -> match_job.Sets:
    return {(m.market_key, Decimal(str(m.line))): {s: Decimal(str(round(p, 6))) for s, p in m.outcomes}
            for m in SHOTS.build([prediction(home, away, spread)], KEYS)}


@pytest.mark.parametrize("spread", [Dispersion(0.058, 0.066, 0.016), Dispersion(0.0, 0.0, 0.0), Dispersion(0.03, 0.0, 0.0)])
def test_the_count_behind_the_stored_rows_is_found_and_with_a_factor_of_one_they_are_the_same(spread: Dispersion) -> None:
    stored = rows_of(13.2, 10.4, spread)
    found = match_job.told(SHOTS, stored)
    assert found is not None and (found.mean_home, found.mean_away) == pytest.approx((13.2, 10.4), abs=1e-3)
    again = {(m.market_key, Decimal(str(m.line))): dict(m.outcomes) for m in SHOTS.build([found.with_factors(1.0, 1.0)], KEYS)}
    assert again.keys() == stored.keys() and all(abs(float(p) - again[k][s]) < 1e-4 for k, ps in stored.items() for s, p in ps.items())
    more = {(m.market_key, Decimal(str(m.line))): dict(m.outcomes) for m in SHOTS.build([found.with_factors(1.1, 1.0)], KEYS)}
    line = ("SHOTS_OU_HOME", Decimal("12.5"))
    assert more[line]["Over"] > again[line]["Over"] + 0.05 and more[("SHOTS_OU_AWAY", Decimal("10.5"))] == again[("SHOTS_OU_AWAY", Decimal("10.5"))]


def test_a_ladder_of_two_passes_is_read_and_one_of_another_kind_of_count_is_not() -> None:
    old, new = rows_of(13.2, 10.4, Dispersion(0.058, 0.066, 0.016)), rows_of(13.3, 10.4, Dispersion(0.058, 0.066, 0.016))
    mixed = {k: new[k] if any(abs(new[k][s] - p) >= Decimal("0.005") for s, p in ps.items()) else ps for k, ps in old.items()}
    assert mixed not in (old, new)
    found = match_job.told(SHOTS, mixed)
    assert found is not None and found.mean_home == pytest.approx(13.3, abs=0.05), "the middle of the ladder is the newest, and it is what is read"
    humps: match_job.Sets = {**old, **{("SHOTS_OU_HOME", Decimal(str(x))): {"Over": Decimal(str(p)), "Under": 1 - Decimal(str(p))}
                       for x, p in ((7.5, 0.97), (8.5, 0.55), (9.5, 0.54), (10.5, 0.53), (11.5, 0.52), (12.5, 0.51), (13.5, 0.5), (14.5, 0.08))}}
    assert match_job.told(SHOTS, humps) is None and match_job.told(SHOTS, {k: p for k, p in old.items() if k[0] != "SHOTS_OU_AWAY"}) is None


def test_the_ladder_behind_a_half_is_read_when_its_rows_are_of_two_passes() -> None:
    """The newest rows of a ladder are of two passes as soon as the middle moves by half a point and its ends do not (IA-578: 62 of 1,776 ladders of
    production were, hours after the first pass, and no half, handicap or odd-or-even was read off them)."""
    kept = {Decimal(x): p for x, p in (("0.5", 0.860443), ("1.5", 0.591353), ("2.5", 0.320689), ("3.5", 0.137376), ("4.5", 0.049924))}
    found = half_corners.recover(kept)
    assert found is not None and found[0] == pytest.approx(1.99, abs=0.01)


# ── what a reader gets ───────────────────────────────────────────────────────────────────────────────────────

def one_set(p: float) -> reader_lines._Set:
    return reader_lines._Set({"Over": p, "Under": 1 - p}, AT)


def test_a_count_is_read_whole_from_one_version() -> None:
    a, b = Decimal("9.5"), Decimal("10.5")
    base = {("CORNERS_OU", a): one_set(0.5), ("CORNERS_OU", b): one_set(0.4)}
    shots = {("SHOTS_OU", a): one_set(0.9)}
    again = {("CORNERS_OU", a): one_set(0.6), ("CORNERS_OU", b): one_set(0.5), ("FOULS_OU", a): one_set(0.1)}
    assert reader_lines.counts_of(base, {}, shots, {}) == {**base, **shots} == reader_lines.counts_of(base, {}, shots)
    told = reader_lines.counts_of(base, {}, shots, again)
    assert told == {("CORNERS_OU", a): again[("CORNERS_OU", a)], ("CORNERS_OU", b): again[("CORNERS_OU", b)], **shots}, "nothing the base does not state"
    assert reader_lines.counts_of(base, {}, shots, {("CORNERS_OU", a): one_set(0.6)}) == {**base, **shots}, "never a line of one and the next of the other"


def test_the_answer_says_how_it_is_known_who_plays() -> None:
    a, b, later = Decimal("9.5"), Decimal("10.5"), AT + timedelta(hours=2)
    plain, listed = one_set(0.5), reader_lines._Set({"Over": 0.4}, AT, "family-corners_ft-match-list")
    assert reader_lines.who_plays({("CORNERS_OU", a): plain}) is None
    assert reader_lines.who_plays({("SHOTS_OU", a): plain, ("CORNERS_OU", b): listed}) == ("bajas_conocidas", AT)
    sheeted = reader_lines._Set({"Over": 0.4}, later, match_job.model_of(SHOTS, "sheet"))
    assert reader_lines.who_plays({("CORNERS_OU", b): listed, ("SHOTS_OU", a): sheeted}) == ("alineaciones_oficiales", later)
    lines = reader_lines.ReaderLines(gate=rl.Gate(), stated={}, signed={}, counts={("SHOTS_OU", a): sheeted})
    told = market_probs._who_plays(lines)
    assert told is not None and (told.basis, told.as_of) == ("alineaciones_oficiales", later) and market_probs._who_plays(None) is None


def test_the_names_the_board_reads_are_those_of_the_versions_and_only_on_opens_them(monkeypatch: pytest.MonkeyPatch) -> None:
    assert reader_lines.MATCH_ORIGIN == match_job.VERSION and switches.FAMILY_MATCH == match_job.SWITCH
    assert {f"{s.family}_" for s in match_job.SPECS} == set(reader_lines.MATCH_COUNTS)
    assert {"corners_ft": level.VERSION, **dict.fromkeys(("shots_on_target_ft", "fouls_ft"), own.VERSION), **dict.fromkeys(league.COUNTS, league.VERSION)} == match_job.READ_FROM
    assert (reader_lines.LEVEL_ORIGIN, reader_lines.OWN_ORIGIN, reader_lines.LEAGUE_ORIGIN) == (level.VERSION, own.VERSION, league.VERSION)
    for value, runs, read in (("off", "off", False), ("shadow", "shadow", False), ("on", "on", True), (" ON ", "on", True), ("sí", "off", False), ("", "off", False)):
        monkeypatch.setenv(match_job.SWITCH, value)
        assert (match_job.mode(), switches.family_match_on()) == (runs, read), value
    monkeypatch.delenv(match_job.SWITCH)
    assert match_job.mode() == "off" and not switches.family_match_on()


# ── the worker ───────────────────────────────────────────────────────────────────────────────────────────────

class NoDatabase:
    def __enter__(self) -> NoDatabase:
        return self

    def __exit__(self, *_: object) -> None:
        return None


def test_the_clock_runs_it_after_the_passes_it_starts_from_and_a_fault_stays_in_the_log(monkeypatch: pytest.MonkeyPatch) -> None:
    ran: list[tuple[str, Any]] = []
    monkeypatch.setattr(scheduler, "_connect", NoDatabase)
    monkeypatch.setattr("fbi.families.job.run_job", lambda *_a, **_k: ran.append(("families", None)))
    for name in ("_family_level_now", "_family_own_now", "_family_league_now"):
        monkeypatch.setattr(scheduler, name, lambda *_a, name=name, **_k: ran.append((name, None)))

    def a_pass(_conn: Any, *, now: datetime, every: bool, **_: Any) -> match_job.PassReport:
        ran.append(("squads", every))
        return match_job.PassReport(now)

    monkeypatch.setattr(match_job, "run_pass", a_pass)
    monkeypatch.setenv(match_job.SWITCH, "shadow")
    scheduler._family_forecasts_now()
    assert [name for name, _ in ran] == ["families", "_family_level_now", "_family_own_now", "_family_league_now", "squads"] and ran[-1][1] is True
    scheduler._family_match_now(AT, every=False)
    assert ran[-1] == ("squads", False)

    def broken(*_: Any, **__: Any) -> None:
        raise RuntimeError("the database went away")

    monkeypatch.setattr(match_job, "run_pass", broken)
    assert scheduler._family_match_now(AT) == {}
    monkeypatch.setenv(match_job.SWITCH, "off")
    ran.clear()
    scheduler._family_forecasts_now()
    assert "squads" not in dict(ran) and scheduler._family_match_now(AT) == {}


def test_the_job_is_in_the_ledger_and_has_a_deadline() -> None:
    assert "family_match" in scheduler.WORKER_JOB_TYPES and timeout_for("family_match") == timedelta(minutes=10)


def test_the_pass_in_the_log_says_how_many_and_between_what_factors() -> None:
    report = match_job.PassReport(AT, targets=119, unknown=60, markets_written=900, rows_written=2100, unchanged=40)
    report.by_basis["list"] = 59
    report.factors["shots_ft"] += [0.93, 1.06, 1.0]
    said = report.as_log()
    assert (said["version"], said["targets"], said["by_list"], said["shots_ft_factor"]) == ("family-match-v1", 119, 59, [0.93, 1.06])
    assert "not_understood" not in said and "skipped" not in said
