"""C-20 (IA-672): the account of a match, for the owner alone. The examples UX draws with are made here, by the functions that serve the contract, over a match of invented clubs
(``FBI_WRITE_EXAMPLES=1`` rewrites them); the generic tests (``test_intelligence_contract_*.py``) validate them and look for leaks."""

from __future__ import annotations

import json
import os
from collections.abc import Mapping
from datetime import timedelta
from pathlib import Path
from typing import Any, get_args

import pytest
from pydantic import ValidationError

from fbi.api.contracts.intelligence import match_account as c20
from fbi.api.contracts.intelligence.base import Missing
from fbi.api.services import match_account as service
from fbi.api.services.aftermath import account, happened, say, seal, surprise
from fbi.knowledge import events as ev

from .account_matches import (
    KICKOFF,
    NAMES,
    NEXT,
    OUTCOME,
    PICK,
    READ,
    SEALED,
    STATS,
    TEAMS,
    content,
    finished,
    the_account,
)

EXAMPLES = Path(__file__).resolve().parents[1] / "fixtures" / "contracts" / "intelligence" / "C-20"
PEOPLE = {number: 5000 + number for number in NAMES if number != 45}
"""The page each man has; one of them has none."""
NO_CARDS_YET = {**OUTCOME, "cards_lines_ft_home": None, "cards_lines_ft_away": None}


def served(kept: Mapping[str, Any], stage: str, *, sealed: Mapping[str, Any] | None = None, changes: list[dict[str, Any]] | None = None) -> c20.MatchAccount:
    """What the route answers of an account kept in the table."""
    made = {"provisional": READ + timedelta(minutes=21), "firme": NEXT + timedelta(minutes=22), "corregida": NEXT + timedelta(days=2)}[stage]
    r = {"id": 1, "stage": stage, "version": account.VERSION, "made_at": made, "data_at": made - timedelta(minutes=21), "content": kept, "changes": changes or [],
         "sealed_at": None if sealed is None else SEALED, "complete": None if sealed is None else True, "sealed": sealed, "fixture_id": 4242, "kickoff_at": KICKOFF, "home_id": 11,
         "home_name": TEAMS["home"], "home_is_national": False, "away_id": 22, "away_name": TEAMS["away"], "competition_id": 3, "competition_name": "Liga del Litoral",
         "competition_country": "Litoral", "competition_flag": None}
    return service.sheet(r, PEOPLE, {901: PICK}, moment=made + timedelta(minutes=5))


def provisional() -> c20.MatchAccount:
    """About an hour after the end: nobody has counted the cards yet, and the pick is waiting to be settled."""
    first = the_account(outcome=NO_CARDS_YET)
    first["picks"][0] |= {"result": None, "profit": None, "clv": None}
    return served(first, "provisional", sealed=content())


def firm() -> c20.MatchAccount:
    """The next day: a match that was not expected, with its eight questions and, apart, its hypotheses."""
    return served(the_account(), "firme", sealed=content())


def corrected() -> c20.MatchAccount:
    now = the_account(stats={"home": {**STATS["home"], "shots": 8}, "away": STATS["away"]})
    return served(now, "corregida", sealed=content(), changes=account.changes(the_account(), now))


def without_a_seal() -> c20.MatchAccount:
    """Nothing was kept before it: there is only what happened."""
    return served(json.loads(json.dumps(account.account(None, finished()), default=str)), "firme")


CASES = {"provisional": provisional, "firme_inesperado": firm, "corregida": corrected, "sin_sello": without_a_seal}


@pytest.mark.parametrize("case", sorted(CASES))
def test_each_example_is_what_the_service_makes(case: str) -> None:
    path, data = EXAMPLES / f"{case}.private.json", CASES[case]().model_dump(mode="json")
    if os.environ.get("FBI_WRITE_EXAMPLES") == "1":
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    assert json.loads(path.read_text(encoding="utf-8")) == data, f"{path.name}: run with FBI_WRITE_EXAMPLES=1"


def test_the_words_of_the_contract_are_the_ones_the_account_is_made_of() -> None:
    assert get_args(c20.QuestionKey) == surprise.QUESTIONS and get_args(c20.HypothesisKey) == surprise.HYPOTHESES and tuple(say.ASKED) == surprise.QUESTIONS
    assert len(surprise.QUESTIONS) == c20.QUESTIONS and get_args(c20.StatKey) == happened.STATS
    assert set(get_args(c20.EventKind)) == happened.TOLD and set(service.HOW.values()) == set(get_args(c20.How))
    assert get_args(c20.Stage) == (account.PROVISIONAL, account.FIRM, account.CORRECTED)


def test_every_line_of_the_seal_comes_with_how_it_was_settled() -> None:
    answer = firm()
    assert isinstance(answer.lines, c20.Lines)
    found = {m.code: [(r.selection, r.line, r.pct, r.houses_pct, r.how) for r in m.rows] for m in answer.lines.markets.items}
    assert found["goals_over_under.FT.match"][:3] == [("Over", 1.5, 79, 78, "se_dio"), ("Over", 2.5, 58, 56, "se_dio"), ("Over", 2.75, 50, Missing(missing_reason="sin_datos"), "se_dio_a_medias")]
    assert sum(len(rows) for rows in found.values()) == sum(1 for _ in seal.lines(content()))
    early = provisional()
    assert isinstance(early.lines, c20.Lines)
    assert {r.how for m in early.lines.markets.items if m.unit == "CARDS_OU" for r in m.rows} == {"sin_datos"}, "nobody has counted them yet, and it says so"


def test_an_idea_nothing_spoke_for_is_not_told() -> None:
    kept = the_account()
    told = {(i.key, i.side) for i in firm().reading.items}
    silent = {(i["idea"], i["side"]) for i in kept["reading"] if not i["gave_a_pick"] and not any(f["weight"] for f in i["for"])}
    assert silent and not told & silent and ("superior", "away") in told
    assert all(i.reasons.items for i in firm().reading.items)


def test_the_first_account_says_when_the_firm_one_is_due() -> None:
    assert provisional().firm_at == KICKOFF + timedelta(hours=28) and firm().firm_at is None
    pick = provisional().picks.items[0]
    assert isinstance(pick.result, Missing) and firm().picks.items[0].result == "loss" and firm().picks.items[0].closing_value_pct == 3.1


def test_a_man_with_no_page_keeps_his_name() -> None:
    on = next(e for e in firm().happened.events.items if e.kind == "sub")
    assert (on.player.id, on.player.name) == (None, "Elías Norte") and on.other is not None and on.other.id == 5033


def test_without_a_seal_there_is_only_what_happened() -> None:
    bare = without_a_seal()
    assert isinstance(bare.seal, Missing) and bare.expected.items == [] and isinstance(bare.surprise, Missing) and isinstance(bare.lines, Missing) and bare.happened.result.score.home == 2
    with pytest.raises(ValidationError, match="without a seal nothing is told of before"):
        c20.MatchAccount.model_validate(firm().model_dump() | {"seal": {"missing_reason": "sin_datos"}})


def test_hypotheses_are_never_put_forward_of_a_match_that_went_as_expected() -> None:
    given = firm().surprise
    assert isinstance(given, c20.Surprise) and given.unexpected is True and len(given.hypotheses.items) == 5
    with pytest.raises(ValidationError, match="only put forward of a match that was not expected"):
        c20.Surprise.model_validate(given.model_dump() | {"unexpected": False})


def test_no_text_of_the_answer_says_why() -> None:
    def texts(x: Any) -> list[str]:
        if isinstance(x, dict):
            return [x["es"], x["en"]] if set(x) == {"es", "en"} else [t for v in x.values() for t in texts(v)]
        return [t for v in x for t in texts(v)] if isinstance(x, list) else []

    found = [t for case in CASES.values() for t in texts(case().model_dump(mode="json"))]
    assert len(found) > 200 and [t for t in found if say.causal(t)] == []


def test_the_men_of_an_account_are_found_wherever_they_are() -> None:
    assert {7, 9, 14, 33, 40, 48, 90} <= service._numbers(the_account())


def test_every_kind_of_event_has_a_name_for_the_reader_of_the_contract() -> None:
    assert ev.OWN_GOAL in get_args(c20.EventKind) and ev.YELLOW not in get_args(c20.EventKind), "a booking is a figure, not a line of the story"
