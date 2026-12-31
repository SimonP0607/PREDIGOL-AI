"""What the match itself says of each of its counts (sixth axis, IA-582): the pure part - the parts of a match, the factor of each side, the file of the
measurement - and what one pass makes of them with who is missing. The pass over a real database is in tests/integration/test_family_squad_ia578.py, and
the learning, on made-up matches, is here too."""

from __future__ import annotations

import json
import math
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from scripts import ia_family_cross as lab
from scripts import ia_reader_lines as board
from scripts.ia_family_squad import measure_one

from fbi.families import evaluate, variants
from fbi.families.fit import Dispersion
from fbi.familylevel import cross, match_job, squad
from fbi.familylevel.match_job import Told
from fbi.people import two_numbers

AT = datetime(2026, 12, 26, tzinfo=UTC)


def body(**counts: dict[str, Any]) -> dict[str, Any]:
    plain = {c: {"used": True, "other": o, "matches": 18000, "level": [0.0, 0.0], "weights": dict.fromkeys(cross.PARTS if o else cross.PARTS[:4], 0.0),
                 "usual": dict.fromkeys(cross.PARTS if o else cross.PARTS[:4], 0.0), "limits": [0.5, 2.0], "spread": [1.0, 1.0, 1.0]} for c, o in cross.OTHER.items()}
    return {"version": cross.VERSION, "from": "2025-12-01", "to": "2026-12-20", "counts": {c: {**m, **counts.get(c, {})} for c, m in plain.items()}}


def test_the_stronger_side_is_the_one_the_ratings_expect_more_of_with_its_ground() -> None:
    assert cross.strength(1500, 1500, advantage=0) == 0 and cross.strength(1500, 1500, advantage=65) > 0
    expected = 1 / (1 + 10 ** ((1500 - (1650 + 65)) / 400))
    assert cross.strength(1650, 1500, advantage=65) == pytest.approx(math.log(expected / (1 - expected)))


def test_each_side_reads_the_match_from_its_own_end() -> None:
    home, away = cross.parts(0.8, (6.0, 4.0), (14.0, 9.0))
    assert tuple(home) == cross.PARTS and home["strength"] == -away["strength"] == 0.8 and home["uneven"] == away["uneven"] == 0.8
    assert (home["own"], home["rival"], home["other"], home["other_rival"]) == tuple(math.log(x) for x in (6.0, 4.0, 14.0, 9.0))
    assert (away["own"], away["rival"], away["other"], away["other_rival"]) == tuple(math.log(x) for x in (4.0, 6.0, 9.0, 14.0))
    assert tuple(cross.parts(-0.3, (6.0, 4.0), None)[0]) == cross.PARTS[:4], "a count no other says anything of"


def test_the_mean_of_each_side_is_moved_and_never_beyond_what_was_seen() -> None:
    weights = {"strength": 0.1, "uneven": -0.05, "own": -0.5, "rival": 0.0, "other": 0.3, "other_rival": 0.0}
    usual = {"strength": 0.0, "uneven": 0.4, "own": math.log(5.0), "rival": 0.0, "other": math.log(12.0), "other_rival": 0.0}
    effect = cross.parse(body(corners_ft={"weights": weights, "usual": usual, "level": [0.01, -0.02], "limits": [0.8, 1.2]})).of("corners_ft")
    assert effect is not None
    home, away = effect.factors(1.0, (5.0, 5.0), (12.0, 12.0))
    assert home == pytest.approx(math.exp(0.01 + 0.1 - 0.05 * 0.6)) and away == pytest.approx(math.exp(-0.02 - 0.1 - 0.05 * 0.6))
    more = effect.factors(1.0, (5.0, 5.0), (15.0, 12.0))
    assert more[0] > home and more[1] == away, "the side that is said to shoot more"
    assert effect.factors(9.0, (5.0, 5.0), (12.0, 12.0)) == (1.2, 0.8)


def test_the_measurement_kept_is_whole_and_says_what_the_guide_says() -> None:
    kept = json.loads(cross.FILE.read_text(encoding="utf-8"))
    effects = cross.load()
    assert set(kept["counts"]) == set(cross.OTHER) == set(match_job.READ_FROM) == {s.key for s in match_job.SPECS}
    for count, m in kept["counts"].items():
        effect = effects.of(count)
        assert effect is not None and m["used"] and m["matches"] >= 17000 and m["gain"] > 5 * m["gain_error"] and m["ahead"] > 3 * m["ahead_error"], count
        assert 0.7 < effect.limits[0] < 1 < effect.limits[1] < 1.3 and all(0.8 < x <= 1.01 for x in effect.spread), count
        assert effect.weights["own"] < 0, "what a side is said to do is more spread than what it does"
    strength = {c: m["weights"]["strength"] for c, m in kept["counts"].items()}
    assert min(strength[c] for c in ("corners_ft", "shots_ft", "shots_on_target_ft")) > 0.05 and max(strength[c] for c in ("cards_lines_ft", "yellow_ft")) < -0.05
    assert all(kept["counts"][c]["weights"]["other"] > 0.25 for c, o in cross.OTHER.items() if o is not None)


@pytest.mark.parametrize("wrong", [{"version": "cross-v0"}, {"counts": {**body()["counts"], "corners_ft": {**body()["counts"]["corners_ft"], "other": "fouls_ft"}}},
                                   {"counts": {**body()["counts"], "offsides_ft": body()["counts"]["shots_ft"]}}])
def test_a_measurement_of_something_else_is_refused(wrong: dict[str, Any]) -> None:
    with pytest.raises(ValueError):
        cross.parse({**body(), **wrong})


def test_a_count_that_was_not_said_better_is_left_out() -> None:
    effects = cross.parse(body(fouls_ft={"used": False}))
    assert effects.of("fouls_ft") is None and effects.of("shots_ft") is not None


# ── one pass, with who is missing ───────────────────────────────────────────────────────────────────────────────

WAY = {"used": True, "matches": 9000, "own": {"shots_out": -0.5}, "rival": {"minutes_out": 0.5}, "own_usual": {"shots_out": 0.0}, "rival_usual": {"minutes_out": 0.0},
       "limits": [0.5, 2.0]}
SQUAD = squad.parse({"version": squad.VERSION, "from": "2026-01-01", "to": "2026-12-20", "counts": {"corners_ft": {"sheet": WAY, "list": {**WAY, "used": False}}}})
COUNTS = {"corners_ft": Told(5.4, 4.4, Dispersion(0.08, 0.1, 0.03)), "shots_ft": Told(13.0, 11.0, Dispersion(0.05, 0.05, 0.02))}


def test_the_match_and_who_is_missing_multiply_and_each_is_left_out_when_it_is_not_known() -> None:
    effects = match_job.Measured(cross.parse(body(corners_ft={"level": [math.log(1.1), 0.0], "spread": [0.9, 0.8, 0.5]})), SQUAD)
    out = squad.Squads("sheet", squad.Missing(0.2, 0.4), squad.NOBODY)
    both = match_job.again("corners_ft", COUNTS, 0.3, out, effects)
    assert both.match == pytest.approx((1.1, 1.0)) and both.men == pytest.approx((math.exp(-0.2), math.exp(0.1))) and both.basis == "sheet"
    assert both.factors == pytest.approx((1.1 * math.exp(-0.2), math.exp(0.1)))
    assert both.count.dispersion == Dispersion(0.08 * 0.9, 0.1 * 0.8, 0.03 * 0.5) and both.count.means == (5.4, 4.4)

    unrated = match_job.again("corners_ft", COUNTS, None, out, effects)
    assert unrated.match is None and unrated.count == COUNTS["corners_ft"] and unrated.factors == unrated.men
    alone = match_job.again("corners_ft", {"corners_ft": COUNTS["corners_ft"]}, 0.3, None, effects)
    assert (alone.match, alone.men, alone.basis, alone.factors) == (None, None, None, (1.0, 1.0)), "the corners are read beside the shots, which are not there"
    assert match_job.again("shots_ft", COUNTS, 0.3, None, effects).match == (1.0, 1.0), "the shots beside nothing"
    listed = match_job.again("corners_ft", COUNTS, 0.3, replace(out, basis="list"), effects)
    assert listed.men is None and listed.basis is None and listed.match is not None, "a way of knowing that says nothing of a count is not said to be used"


def test_the_name_of_the_model_says_what_was_known() -> None:
    corners = next(s for s in match_job.SPECS if s.key == "corners_ft")
    names = [match_job.model_of(corners, b) for b in (None, "sheet", "list")]
    assert names == ["family-corners_ft-match", "family-corners_ft-match-sheet", "family-corners_ft-match-list"]
    assert match_job.bases_of(names[:1]) == set() and match_job.bases_of(names) == {"sheet", "list"}
    effects = match_job.Measured(cross.parse(body()), SQUAD)
    assert match_job.spec_of(corners, None, effects) == f"{corners.spec},match={effects.cross.digest}"
    assert match_job.spec_of(corners, "sheet", effects).endswith(f",squad=sheet:{SQUAD.digest},men={two_numbers.RULE}"), "and who is one man with two numbers (IA-680)"
    assert match_job.spec_of(corners, "list", effects).endswith(f",squad=list:{SQUAD.digest}")


# ── what is learnt ──────────────────────────────────────────────────────────────────────────────────────────────

def test_what_the_match_does_is_learnt_back_and_left_beside_the_walk(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    rng = np.random.default_rng(582)
    n = 6000
    start = AT - timedelta(days=364)
    stronger = {i: float(x) for i, x in enumerate(rng.normal(0.35, 0.9, n))}
    window = variants.Window(start, start, AT, 7)
    walks: dict[str, board.Walk] = {}
    means = {c: rng.lognormal(math.log(m), 0.15, (n, 2)) for c, m in {"corners_ft": 5.0, "shots_ft": 12.0, "shots_on_target_ft": 4.4, "cards_lines_ft": 2.2, "yellow_ft": 2.1,
                                                                     "fouls_ft": 12.0}.items()}
    for c, mu in means.items():
        other = cross.OTHER[c]
        rows = []
        for i in range(n):
            x = cross.parts(stronger[i], (mu[i, 0], mu[i, 1]), None if other is None else (means[other][i, 0], means[other][i, 1]))
            true = [mu[i, k] * math.exp(0.1 * p["strength"] - 0.3 * (p["own"] - math.log(mu.mean())) + (0.0 if other is None else 0.4 * (p["other"] - math.log(means[other].mean()))))
                    for k, p in enumerate(x)]
            rows.append(evaluate.Row(i, 1, start + timedelta(days=364 * i / n), int(rng.poisson(true[0])), int(rng.poisson(true[1])), mu[i, 0], mu[i, 1], mu[i, 0], mu[i, 1]))
        walks[c] = board.Walk(c, rows, window, rows)
    monkeypatch.setattr(board.Walk, "read", classmethod(lambda _cls, path, **_: walks[path.stem.removeprefix("walk_")]))
    found = lab.measure(tmp_path, stronger, measured_at=AT)
    effects = cross.parse(found)
    for c, other in cross.OTHER.items():
        effect = effects.of(c)
        assert effect is not None, c
        assert effect.weights["strength"] == pytest.approx(0.1, abs=0.03) and effect.weights["own"] == pytest.approx(-0.3, abs=0.1) and abs(effect.weights["rival"]) < 0.1, c
        assert other is None or effect.weights["other"] == pytest.approx(0.4, abs=0.12), c
        beside = json.loads((tmp_path / f"cross_{c}.json").read_text(encoding="utf-8"))
        assert len(beside["factors"]) == n and len(beside["spread"]) == 3
    s = lab.sample(walks["corners_ft"], lab.Known.of(walks, stronger))
    judged = lab.factors(s, measure_one(lab.centred(s), by_side=True), (0.5, 2.0))
    now = effects.of("corners_ft")
    assert now is not None
    means_of = [((means["corners_ft"][i, 0], means["corners_ft"][i, 1]), (means["shots_ft"][i, 0], means["shots_ft"][i, 1])) for i in range(n)]
    apart = [abs(judged[i][0] / now.factors(stronger[i], *means_of[i])[0] - 1) for i in range(0, n, 50)]
    assert 0 < max(apart) < 0.1, "each match is judged with what the OTHER stretches teach: near what production says, never the same number"
