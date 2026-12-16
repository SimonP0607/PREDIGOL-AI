"""IA-416: a side's expected goals are told with the matches they are of. The dossier averages the expected goals of the matches that have
them among the side's last ten; the fact's ``n`` was the matches with any statistic, so Inter Kashi's one match of May was told as «2,18
for and 0,63 against in 10 matches» (the v4 sample of 16-dic-2026). Now ``n`` is the packet's ``stats.<side>.n_xg`` and the fact needs
C-13's minimum of matches and at least half of the matches with statistics. Pure."""

from __future__ import annotations

from typing import Any

from fbi.api.services import reading
from fbi.stats import team as team_stats


def content(n_stats: int, n_xg: int | None) -> dict[str, Any]:
    stats: dict[str, Any] = {"n": n_stats, "xg": 2.18, "xg_against": 0.63}
    if n_xg is not None:
        stats["n_xg"] = n_xg
    return {"fixture": {"home": {"name": "Chennaiyin"}, "away": {"name": "Inter Kashi"}},
            "dossier": {"teams": {"home": {"all": {}},
                                  "away": {"all": {"xg_for": 2.18, "xg_against": 0.63, "n_stats": n_stats}}}},
            "stats": {"home": {"n": 10, "n_xg": 0, "xg": None}, "away": stats}}


def xg_facts(c: dict[str, Any]) -> list[dict[str, Any]]:
    r = reading.Reading()
    reading.data(r, c)
    return [dict(f.params) for f in r.sections["data"] if f.code == "xg"]


def test_the_expected_goals_are_told_with_the_matches_that_have_them_ia416() -> None:
    assert xg_facts(content(10, 1)) == [], "Inter Kashi: one match of May, not «10 matches»"
    assert xg_facts(content(4, 2)) == [], "two matches: under C-13's minimum, even half of them"
    assert xg_facts(content(10, 4)) == [], "four of ten: the few that have them are not the side's now"
    assert xg_facts(content(10, 5)) == [{"side": "away", "team": "Inter Kashi", "xg_for": 2.18, "xg_against": 0.63, "n": 5}]
    assert xg_facts(content(5, 3))[0]["n"] == 3, "three of five: C-13's minimum and more than half"
    assert xg_facts(content(10, 9))[0]["n"] == 9, "the matches with expected goals, not the ten with any statistic"
    assert xg_facts(content(10, 10))[0]["n"] == 10
    assert xg_facts(content(10, None)) == [], "a packet that does not count them tells none"


def test_the_minimum_is_c13s_ia416() -> None:
    assert reading.XG_MIN_MATCHES == team_stats.MIN_MATCHES
