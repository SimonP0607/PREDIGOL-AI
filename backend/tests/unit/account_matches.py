"""A match written by hand for the tests of the account (IA-672): Costa Verde 2-1 Puerto Azul, that the page gave to Puerto Azul with 61 %. What was said before is a seal with the
shapes ``fbi.api.services.aftermath.seal`` keeps; the reading is a real one, read off an invented packet (``idea_matches``); what happened goes through Match Knowledge.

An early goal, a man of the eleven off in the twentieth minute, a missed penalty, a sending-off, a goal of a man who had come on, an own goal; a regular missing and nobody had said
so, an absence that held and a doubt."""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any

from fbi.api.services.aftermath import account, happened, lines, played, seal
from fbi.knowledge import layers
from fbi.knowledge.events import RawEvent
from fbi.picks.ideas import catalogue as cat
from fbi.picks.ideas import choose, counts, reasons, store

from .idea_matches import KICKOFF as KICKOFF
from .idea_matches import sheet_of
from .test_idea_picks_contract_ia635 import NEWS, invented, prices

TEAMS = {"home": "Costa Verde", "away": "Puerto Azul"}
SEALED = KICKOFF - timedelta(minutes=6)
READ = KICKOFF + timedelta(hours=3)
"""When what happened was last read, of the provisional account."""
NEXT = KICKOFF + timedelta(hours=26)
NAMES = {1: "Abel Mora", 4: "Lino Vara", 8: "Bruno Oca", 9: "Teo Rial", 11: "Saúl Prat", 13: "Omar Luz", 14: "Nico Faro", 7: "Iván Ferro", 31: "Mario Soto", 33: "Beto Lira",
         36: "Dani Cruz", 40: "Ugo Mar", 41: "Raúl Peña", 42: "Joel Vidal", 45: "Elías Norte", 48: "Gael Roca", 90: "Lucas Prado"}
HOME = played.Squad(frozenset(range(1, 7)) | frozenset(range(8, 13)) - {12} | {17}, frozenset({12, 14, 15, 16, 18}), frozenset({14}))
AWAY = played.Squad(frozenset({7, *range(32, 40), 41, 42}), frozenset({31, 43, 44, 45, 46}), frozenset({45}))
STATS: Mapping[str, Mapping[str, float]] = {
    "home": {"shots": 7, "shots_on_target": 3, "expected_goals": 0.9, "possession_pct": 38.0, "corners": 2, "fouls": 14, "offsides": 1, "yellow_cards": 3, "red_cards": 0, "saves": 5,
             "shots_off_target": 2, "shots_blocked": 2, "shots_inside_box": 5, "shots_outside_box": 2, "passes": 312, "passes_accurate": 236},
    "away": {"shots": 18, "shots_on_target": 5, "expected_goals": 2.1, "possession_pct": 62.0, "corners": 9, "fouls": 10, "offsides": 3, "yellow_cards": 1, "red_cards": 1, "saves": 1,
             "shots_off_target": 8, "shots_blocked": 5, "shots_inside_box": 11, "shots_outside_box": 7, "passes": 538, "passes_accurate": 471}}
OUTCOME: Mapping[str, Any] = {"goals_ft_home": 2, "goals_ft_away": 1, "goals_1h_home": 1, "goals_1h_away": 0, "goals_2h_home": 1, "goals_2h_away": 1, "corners_ft_home": 2,
                              "corners_ft_away": 9, "cards_lines_ft_home": 3, "cards_lines_ft_away": 2, "shots_ft_home": 7, "shots_ft_away": 18}
"""The numbers every market is settled on. The cards are counted a day later: ``provisional`` leaves them out."""


def event(seq: int, minute: int, side: str, kind: str, detail: str, player: int | None, other: int | None = None, *, extra: int | None = None) -> RawEvent:
    return RawEvent(seq, minute, extra, side, kind, detail, None, player, None if player is None else NAMES.get(player), other, None if other is None else NAMES.get(other))


EVENTS = (
    event(0, 9, "home", "Goal", "Normal Goal", 9, 8), event(1, 20, "away", "subst", "Substitution 1", 33, 45), event(2, 34, "away", "Goal", "Missed Penalty", 7),
    event(3, 58, "away", "Card", "Red Card", 36), event(4, 61, "home", "subst", "Substitution 1", 9, 14), event(5, 77, "home", "Goal", "Normal Goal", 14),
    event(6, 90, "away", "Goal", "Own Goal", 4, extra=3))


def inputs(*, events: Sequence[RawEvent] | None = EVENTS, stats: Mapping[str, Mapping[str, float]] = STATS, score: tuple[int, int] = (2, 1), half: tuple[int, int] | None = (1, 0),
           read: datetime = READ) -> layers.Inputs:
    return layers.Inputs(
        fixture=layers.Fixture(id=4242, kickoff_at=KICKOFF, status="FT", home_team_id=11, away_team_id=22),
        result=layers.Result(goals_home=score[0], goals_away=score[1], reg_home=score[0], reg_away=score[1], settled_at=KICKOFF + timedelta(minutes=128),
                             ht_home=None if half is None else half[0], ht_away=None if half is None else half[1], fetched_at=read),
        team_stats=[layers.TeamStats(side=side, values=v, fetched_at=read) for side, v in stats.items()], events=list(events or ()), events_fetched_at=None if events is None else read)


def man(number: int, side: str, minutes: int, *, substitute: bool = False, **did: Any) -> dict[str, Any]:
    """A row of ``account_job.MEN_SQL``."""
    return {"provider_player_id": number, "side": side, "name": NAMES.get(number), "minutes": minutes, "substitute": substitute, "rating": None, "goals": None, "assists": None, "shots": None,
            "shots_on": None, "fouls": None, "yellow_cards": None, "red_cards": None, "saves": None} | did


MEN = (man(9, "home", 61, goals=1, shots=2, shots_on=2, rating=Decimal("7.8"), passes=14, duels_total=11, duels_won=6, dribbles_success=1),
       man(8, "home", 90, assists=1, rating=Decimal("7.1"), passes=31, passes_key=2, tackles=4, duels_total=9, duels_won=5), man(14, "home", 29, substitute=True, goals=1, shots=1, shots_on=1),
       man(7, "away", 90, shots=6, shots_on=3, rating=Decimal("6.2")), man(36, "away", 58, red_cards=1, fouls=3), man(45, "away", 70, substitute=True, shots=2), man(31, "away", 0, substitute=True))


def what(**changes: Any) -> dict[str, Any]:
    """What happened, as the account keeps it."""
    given = inputs(**changes)
    return happened.happened(given, layers.build(given), MEN)


# ── what had been said ─────────────────────────────────────────────────────────

KEYS: Mapping[str, str] = {"1X2": "result_1x2.FT.match", "OU": "goals_over_under.FT.match", "BTTS": "goals_btts.FT.match", "CORNERS_OU": "corners_over_under.FT.match",
                           "CARDS_OU": "cards_over_under.FT.match"}
"""The keys of the page (C-14)."""


def market(unit: str, rows: Mapping[str, Sequence[Sequence[Any]]]) -> dict[str, Any]:
    """A market of the seal: by selection, ``[line, page, evaluation, houses, how many, best price]``."""
    bet = lines.bets()[unit]
    return {"key": KEYS[unit], "unit": unit, "kind": bet.kind, "state": "evaluable", "rule": bet.rule.key, "by": ["reader_lines-v1"], "at": SEALED.isoformat(),
            "rows": {s: [list(r) for r in given] for s, given in rows.items()}}


def figures() -> list[dict[str, Any]]:
    return [
        market("1X2", {"Home": [[0, 1700, None, 1800, 9, 5.4]], "Draw": [[0, 2200, None, 2300, 9, 4.2]], "Away": [[0, 6100, None, 5500, 9, 1.8]]}),
        market("OU", {"Over": [[1.5, 7900, None, 7800, 9, 1.25], [2.5, 5800, None, 5600, 9, 1.75], [2.75, 5000, None, None, None, 1.95]],
                      "Under": [[1.5, 2100, None, 2200, 9, 4.0], [2.5, 4200, None, 4400, 9, 2.1], [2.75, 5000, None, None, None, 1.9]]}),
        market("BTTS", {"Yes": [[0, 5200, None, 5300, 8, 1.8]], "No": [[0, 4800, None, 4700, 8, 1.95]]}),
        market("CORNERS_OU", {"Over": [[8.5, 6300, None, 6100, 4, 1.6]], "Under": [[8.5, 3700, None, 3900, 4, 2.3]]}),
        market("CARDS_OU", {"Over": [[4.5, 3800, None, None, None, 2.4]], "Under": [[4.5, 6200, None, None, None, 1.55]]})]


def reading() -> dict[str, Any]:
    """The reading of the match, as ``intel.pick_readings`` keeps it."""
    sheet, board = sheet_of(invented, news=NEWS, names=(TEAMS["home"], TEAMS["away"])), prices()
    return {"id": 700, "version": cat.VERSION, "ideas": json.loads(json.dumps([store.as_row(c) for c in choose.decide((*reasons.readings(sheet), *counts.readings(sheet)), sheet, board, at=sheet.at)]))}


PICK = {"es": "gana Puerto Azul", "en": "Puerto Azul to win"}


def content(**changes: Any) -> dict[str, Any]:
    """The seal of the match; ``changes`` takes the place of a block."""
    def told(market: str, line: float, calibrated: bool = True, **p: int) -> dict[str, Any]:
        return {"market": market, "line": line, "p": p, "calibrated": calibrated, "model": "poisson", "basis": "champion", "label": "calibrated", "known_at": SEALED.isoformat(), "data_at": None}

    blocks = {
        "match": {"home": {"id": 11, "name": TEAMS["home"]}, "away": {"id": 22, "name": TEAMS["away"]}, "competition": {"id": 3, "name": "Liga del Litoral"}, "season": 2026, "kind": "League",
                  "round": "Regular Season - 16", "neutral": False},
        "figures": figures(),
        "stated": [told("1X2", 0, Home=1700, Draw=2200, Away=6100), told("OU", 2.5, Over=5800, Under=4200), told("BTTS", 0, Yes=5200, No=4800)],
        "expects": {"1X2": {"outcome": "away", "line": None, "p": 6100}, "OU": {"outcome": "over", "line": 2.5, "p": 5800}, "BTTS": {"outcome": "yes", "line": None, "p": 5200},
                    "corners": {"outcome": "over", "line": 8.5, "p": 6300}, "cards": {"outcome": "under", "line": 4.5, "p": 6200}, "goals_1h": {"outcome": "over", "line": 0.5, "p": 7300}},
        "reading": [{"id": 700, "version": cat.VERSION, "known_at": SEALED.isoformat(), "outcome": "picks"}],
        "picks": [{"id": 901, "idea": "superior:away", "family": "resultado", "scope": "pick", "market": "1X2", "selection": "Away", "line": 0, "given_at": SEALED.isoformat(), "p": 6100, "odds": 1.8,
                   "least": 1.72, "state": "confirmado", "since": SEALED.isoformat(), "moved_by": "alineacion", "with_lineups": True, "stands": True, "now": {"p": 6100, "odds": 1.8, "at": None}}],
        "chronicle": {"version": "user-narrative-v3", "level": "full", "written_at": (KICKOFF - timedelta(hours=5, minutes=30)).isoformat(), "data_at": None, "refreshing": False,
                      "sections": ["summary", "home", "away", "outlook"], "sentences": 31, "outlets": 2, "with_news": 3, "outlook": [], "announced": ["1X2", "OU", "corners"]},
        "absences": [absence(90, "home", key=True), absence(48, "away", by=("informe", "noticias")), absence(31, "away", level="doubt", firm=False)],
        "line_ups": {"home": {"official": official(HOME), "expected": expected({**dict.fromkeys(range(1, 7), 9000), 8: 8800, 9: 9100, 10: 8700, 13: 8400, 17: 6000})},
                     "away": {"official": official(AWAY), "expected": expected({7: 9300, **dict.fromkeys(range(32, 40), 9000), 40: 8600, 31: 6200})}},
        "accounts": {"code": "prueba"}}
    return json.loads(json.dumps({**seal.whole_sheet(blocks), **changes}))


def absence(number: int, side: str, *, level: str = "out", by: Sequence[str] = ("informe",), firm: bool = True, key: bool = False, told: bool = True) -> dict[str, Any]:
    return {"side": side, "id": number, "name": NAMES.get(number), "level": level, "from": list(by), "firm": firm, "key": key, "keeper": False, "reason": "Injury", "minutes": 0.6, "told": told}


def official(s: played.Squad) -> dict[str, Any]:
    return {"seen_at": (KICKOFF - timedelta(minutes=48)).isoformat(), "formation": "4-3-3", "coach": None, "coach_id": None, "eleven": sorted(s.eleven), "bench": sorted(s.bench)}


def expected(men: Mapping[int, int]) -> dict[str, Any]:
    return {"known_at": (KICKOFF - timedelta(hours=20)).isoformat(), "version": "lineup-estimate-v1", "confirmed": False, "eleven": [[m, p] for m, p in men.items()]}


def said(number: int, side: str, level: str, *, by: Sequence[str] = ("informe",), firm: bool = True) -> dict[str, Any]:
    return {"side": side, "id": number, "name": NAMES.get(number), "level": level, "firm": firm, "by": list(by)}


SAID = (said(33, "away", "out"), said(48, "away", "out", by=("informe", "noticias")), said(31, "away", "doubt", by=("noticias",), firm=False), said(90, "home", "out"),
        said(14, "home", "out", by=("noticias",), firm=False))
"""Who the chronicle had out or in doubt before the line-ups were in: of the three it had out as certain one began the match, and one it told in the mouth of an outlet came on."""


def finished(*, outcome: Mapping[str, Any] = OUTCOME, after: played.After | None = None, **changes: Any) -> account.Finished:
    return account.Finished(
        kickoff_at=KICKOFF, happened=what(**changes), outcome=outcome, after=after or played.After({"home": HOME, "away": AWAY}, NAMES), readings=(reading(),),
        results={901: account.Pick(901, "loss", -1.0, 0.031)}, attempts={"written": 4, "refused": 1, "sentences": 2}, said=SAID)


def the_account(seal_content: Mapping[str, Any] | None = None, **changes: Any) -> dict[str, Any]:
    """The whole account, as it comes back from the table."""
    return json.loads(json.dumps(account.account(content() if seal_content is None else seal_content, finished(**changes)), default=str))
