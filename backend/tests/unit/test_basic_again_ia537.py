"""IA-537: the code's chronicle is written again when the code writes something else of its story than the row a reader is shown - a
wording corrected by a release reaches the chronicles already shown, not only the stories still to come. Pure (``basic.due``); the pass
that stores it and what the API shows are ``tests/integration/test_user_narrative.py``."""

from __future__ import annotations

import copy
import json
from typing import Any

from fbi.narrative import basic
from fbi.narrative import job as un

from .test_basic_narrative import story

REFUSED = un.Verdict(None, [un.Problem("home", "", "no sentence of this side stands")], [], [])
TAKEN_BACK: dict[str, Any] = {"es": [], "en": [], "sources": [], un.WITHDRAWN: True, un.RECHECKED: {"of": 7, "at": "2026-12-23T22:40:00+00:00"}}


def row(content: dict[str, Any] | None, *, status: str = "ok") -> dict[str, Any]:
    """A row of the story as ``basic.SHOWN_SQL`` reads it - its content as the database gives it back."""
    return {"id": 7, "status": status, "content": None if content is None else json.loads(json.dumps(content))}


def today() -> un.Verdict:
    verdict = basic.told(story())
    assert verdict.ok and verdict.content is not None, verdict.problems
    return verdict


def test_a_story_is_written_once_while_the_code_writes_the_same() -> None:
    now = today()
    assert basic.due(None, now) == "first", "no row of the story yet"
    assert basic.due(row(now.content), now) is None, "the row says what the code writes today: nothing to do"
    traced = {**(now.content or {}), un.RECHECKED: {"of": 3, "at": "2026-12-23T22:40:00+00:00"}}
    assert basic.due(row(traced), now) is None, "… whatever row it was made from: what a reader reads is what counts"
    assert basic.due(None, REFUSED) == "first", "a story that cannot be told leaves its refusal, once"
    assert basic.due(row(None, status="rejected"), REFUSED) is None, "… and is not refused again at every look"


def test_a_row_with_other_words_is_written_again() -> None:
    now = today()
    assert now.content is not None
    old = copy.deepcopy(now.content)
    old["es"][1]["sentences"][-1]["text"] = "De este partido PrediGol no tiene el parte de bajas de su proveedor de datos."
    assert basic.due(row(old), now) == "again", "a wording of before, in one language"
    fewer = copy.deepcopy(now.content)
    for lang in ("es", "en"):
        fewer[lang][1]["sentences"].pop()
    assert basic.due(row(fewer), now) == "again", "a sentence the code writes since"
    more = copy.deepcopy(now.content)
    for lang in ("es", "en"):
        more[lang][2]["sentences"].append({"text": "Una frase que el código ya no escribe.", "refs": ["P:form.away"]})
    assert basic.due(row(more), now) == "again", "a sentence the code no longer writes, or one today's checks take out"
    other = copy.deepcopy(now.content)
    other["en"][0]["sentences"][0]["refs"] = ["P:standings"]
    assert basic.due(row(other), now) == "again", "the fact a sentence stands on is part of what it says"
    for lang in ("es", "en"):
        fewer[lang] = [sec for sec in fewer[lang] if sec["key"] != "h2h"]
    assert basic.due(row(fewer), now) == "again", "a paragraph the code writes since"


def test_a_chronicle_the_checks_cannot_keep_is_taken_back_and_a_refused_story_that_can_be_told_is_written() -> None:
    now = today()
    assert basic.due(row(now.content), REFUSED) == "withdrawn", "a reader is shown what today's code would not write"
    assert basic.due(row(TAKEN_BACK), REFUSED) is None, "taken back already: nothing more to do"
    assert basic.due(row(TAKEN_BACK), now) == "first", "… and written again, as a chronicle of today, once the code can tell it"
    assert basic.due(row(None, status="rejected"), now) == "first", "a story refused before that can be told today"
