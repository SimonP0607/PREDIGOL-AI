"""IA-615 (28-dec-2026): three more rulebooks of the first batch are active - Costa Rica, Guatemala and Vietnam -, and what kept two of them waiting.

``tests/fixtures/competitions/ia615_two_leagues.json`` is what production held that day of the Apertura of Costa Rica and of Guatemala."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any

from fbi.competitions import round_words as rw
from fbi.competitions import rules as rl
from fbi.competitions import season_tables as st
from fbi.competitions import table_check as tc

ROOT = Path(__file__).resolve().parents[2]
SEASONS: dict[str, Any] = json.loads((ROOT / "tests" / "fixtures" / "competitions" / "ia615_two_leagues.json").read_text(encoding="utf-8"))["seasons"]
LIBERIA = 826
MIXCO, XELAJU, COMUNICACIONES = "Mixco", "Xelajú", "Comunicaciones"


def held(key: str) -> tuple[rl.CompetitionRules, list[st.Match], dict[str, list[dict[str, Any]]], dict[int, str]]:
    x = SEASONS[key]
    league, season = map(int, key.split("/"))
    found = rl.rules_for(league, season)
    assert isinstance(found, rl.Coded)
    provider = {label: [dict(zip(("team", "rank", "played", "points", "goals_for", "goals_against"), row, strict=True), snapshot_at="2026-12-28") for row in rows]
                for label, rows in x["tables"].items()}
    return found.rules, [st.Match(season, *m) for m in x["matches"]], provider, {int(k): v for k, v in x["teams"].items()}


def test_a_club_that_is_not_in_the_season_does_not_stop_the_comparison() -> None:
    rules, matches, provider, _names = held("162/2026")
    (label,) = provider
    assert [r["team"] for r in provider[label]][-1] == LIBERIA and len(provider[label]) == 11
    checks = tc.check(rules, 2026, matches, provider, decisions=st.load_decisions(162))
    assert {c.table for c in checks} >= {"apertura.regular"} and all(c.agrees and not c.differences and c.rows == 10 for c in checks)
    assert len(provider[label]) == 11, "what was read stays as it came"


def test_only_a_club_with_nothing_to_play_is_left_out() -> None:
    a, b, gone = 1, 2, 3
    rows = [{"team": t, "rank": i, "played": n} for i, (t, n) in enumerate(((a, 1), (b, 0), (gone, 0)), start=1)]
    to_come = [st.Match(2026, 10, "Regular Season - 1", "NS", a, b, None, None), st.Match(2025, 9, "Regular Season - 1", "FT", a, gone, 1, 0)]
    assert [r["team"] for r in tc.in_season({"x": rows}, to_come, 2026)["x"]] == [a, b], "one that has not started is in it; last season's is not"
    assert [r["team"] for r in tc.in_season({"x": [{**rows[2], "played": 4}]}, to_come, 2026)["x"]] == [gone], "with matches counted it is compared"


def test_guatemala_s_table_is_the_league_s_own_and_not_the_provider_s() -> None:
    """ligagt.org, 27-dec-2026: Mixco 38 points and third, Comunicaciones 29 and eighth. The provider counts their match as the 1-1 played."""
    rules, matches, _provider, names = held("339/2026")
    whole = st.compute(rules, 2026, matches, decisions=st.load_decisions(339))
    table = next(t for t in whole.phases if t.key == "apertura.clasificacion")
    place = {names[int(r["team"])]: (i, r["points"]) for i, r in enumerate(table.rows, start=1)}
    assert (place[MIXCO], place[XELAJU][0], place[COMUNICACIONES]) == ((3, 38), 4, (8, 29))


def test_the_last_ties_have_their_name() -> None:
    # IA-659: the provider files the Gran Final under the final's label, so each is read by the rules of its days; «segunda fase», as UNAFUT says
    final = rw.told(162, 2026, "Apertura - Final", kind="league", on=date(2026, 12, 24))
    grand = rw.told(162, 2026, "Apertura - Gran Final", kind="league")
    assert final is not None and grand is not None
    assert "segunda fase" in str(final) and "Gran Final" in str(grand)
    assert isinstance(rl.rules_for(340, 2027), rl.Coded) and isinstance(rl.rules_for(340, 2026), rl.NotCoded)
