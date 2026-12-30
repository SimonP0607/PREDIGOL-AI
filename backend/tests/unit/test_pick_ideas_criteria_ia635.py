"""What the owner's seventh axis is closed with, asked of the picks kept (IA-635): nothing told twice, the ten answers, two layers and what goes against it, the line-ups,
and no pick that says the contrary of the chronicle's «Qué puede esperarse» - read from every sentence the chronicle can write of it."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import pytest

from fbi.api.services import reading
from fbi.narrative import job as narrative
from fbi.picks.ideas import answers, choose, criteria, reasons
from tests.unit.idea_matches import AT, KICKOFF, better_away, sheet_of, usual_board
from tests.unit.test_user_narrative import inp

Life = list[tuple[float, str]]


def row(i: int, idea: str = "superior:away", *, fixture: int = 1, life: Life | None = None, lineups: bool | None = None, **more: Any) -> dict[str, Any]:
    steps = [{"at": (AT + timedelta(hours=h)).isoformat(), "event": e, "lineups": lineups if n else False} for n, (h, e) in enumerate(life or [(0, "publicado")])]
    return {"id": i, "fixture_id": fixture, "idea": idea, "family": "resultado" if idea.startswith("superior") else "goles", "market_key": "1X2", "life": steps, "kickoff_at": KICKOFF,
            "lineups_came": lineups is not None} | more


def test_two_picks_of_one_family_never_stand_together() -> None:
    assert criteria.repeated([row(1), row(2, "abierto"), row(3, fixture=2)]).as_dict() == {"of": 2, "right": 2, "share": 1.0, "wrong": []}
    both = criteria.repeated([row(1), row(2, "superior:home")])
    assert both.wrong == ["1: 1+2"] and both.share == 0.0
    changed = criteria.repeated([row(1, life=[(0, "publicado"), (2, "cambiado")]), row(2, "superior:home", life=[(2, "publicado")])])
    assert changed.wrong == [], "one took the place of the other"
    back = criteria.repeated([row(1, life=[(0, "publicado"), (1, "retirado"), (3, "confirmado")]), row(2, "superior:home", life=[(2, "publicado")])])
    assert back.wrong == ["1: 1+2"], "one that stands again while another took its place is told twice"


def test_the_answers_the_reasons_and_what_goes_against_it() -> None:
    sheet = sheet_of(better_away)
    pick = next(c for c in choose.decide(reasons.readings(sheet), sheet, usual_board(), at=AT) if c.outcome == "pick")
    kept = answers.content(pick, sheet)
    assert criteria.answered([row(1, content=kept)]).wrong == [] and criteria.reasoned([row(1, content=kept)]).wrong == []
    silent = {**kept, "answers": [*kept["answers"][:9], {"n": 10, "key": "unknown", "es": [], "en": []}]}
    invented = {**kept, "text": [*kept["text"], {"role": "reason", "es": "Ganó 77 partidos.", "en": "77 won.", "refs": []}]}
    assert criteria.answered([row(1, content=silent), row(2, content=invented)]).wrong == ["1: answers", "2: ['77']"]
    one_sided = {**kept, "text": [s for s in kept["text"] if s["role"] != "against"]}
    assert criteria.reasoned([row(1, content=one_sided), row(2, content={**kept, "reasons": kept["reasons"][:1]})]).wrong == ["1", "2"]


def test_the_picks_of_a_match_whose_line_ups_came_are_looked_at_with_them() -> None:
    seen = row(1, life=[(0, "publicado"), (7, "confirmado")], lineups=True)
    unseen = row(2, life=[(0, "publicado"), (3, "confirmado")], lineups=False)
    replaced = row(3, life=[(0, "publicado"), (3, "cambiado")], lineups=False)
    asked = criteria.looked_with_lineups([seen, unseen, replaced, row(4)])
    assert (asked.of, asked.wrong) == (2, ["2"]), "one changed for another had nothing left to look at, and a match without line-ups is not asked"


# ── the chronicle, in every sentence it can write ───────────────────────────────────────────────────────

@pytest.mark.parametrize(("market", "outcome", "p", "reads"), [
    *(("1X2", side, p, side) for side in ("home", "away", "draw") for p in (0.65, 0.55, 0.42)),
    *(("OU", side, p, side) for side in ("over", "under") for p in (0.65, 0.57)), ("OU", "over", 0.52, None),
    *(("BTTS", side, p, side) for side in ("yes", "no") for p in (0.65, 0.57)), ("BTTS", "yes", 0.52, None)])
@pytest.mark.parametrize("seed", [100, 101, 102])
def test_what_the_chronicle_expects_is_read_from_its_own_words(monkeypatch: pytest.MonkeyPatch, market: str, outcome: str, p: float, reads: str | None, seed: int) -> None:
    monkeypatch.setenv(reading.OUTLOOK_SWITCH, "on")
    given = inp(forecast=(narrative.Likely(market, outcome, p, 2.5 if market == "OU" else None),), fixture_id=seed)
    told = narrative.outlook_told(given)
    assert (told is None) == (market == "BTTS" and p < 0.55), "of both sides scoring alone, near half, it says nothing"
    assert criteria.expected_by(told["es"] if told else [], given.home, given.away) == ({} if reads is None else {market: reads})


def test_a_name_that_begins_like_the_other_is_not_taken_for_it() -> None:
    said = [{"text": "Lo más probable es la victoria de Inter Miami: unas 6 de cada 10 veces.", "refs": ["P:forecast.1X2"]}]
    assert criteria.expected_by(said, "Inter", "Inter Miami") == {"1X2": "away"} and criteria.expected_by(said, "Inter Miami", "Inter") == {"1X2": "home"}


@pytest.mark.parametrize(("idea", "market", "expected", "is_"), [
    ("superior:away", "1X2", {"1X2": "away", "OU": "under"}, False), ("superior:away", "AH", {"1X2": "home"}, True), ("superior:home", "1X2", {"1X2": "draw"}, True),
    ("superior:home", "1X2", {}, False), ("abierto", "OU", {"OU": "under"}, True), ("abierto", "OU", {"BTTS": "no"}, False), ("abierto", "BTTS", {"BTTS": "no"}, True),
    ("abierto", "BTTS", {"OU": "over", "BTTS": "yes"}, False), ("cerrado", "OU", {"OU": "over"}, True), ("cerrado", "OU", {"OU": "under", "BTTS": "yes"}, False)])
def test_when_a_pick_says_the_contrary_of_it(idea: str, market: str, expected: dict[str, str], is_: bool) -> None:
    assert criteria.contrary({"idea": idea, "market_key": market}, expected) is is_
