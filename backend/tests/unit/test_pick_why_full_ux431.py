"""UX-431 (láminas P22): the whole justification of a pick travels in the answer of its match; a list carries only the mark that there is one,
and an answer without it is the one of before, key by key. Pure."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest
from pydantic import ValidationError

from fbi.api.contracts.product import PickArguments, PickWhy
from fbi.api.services.pick_why import told

FULL: dict[str, Any] = {"data_at": datetime(2026, 12, 23, 22, 18, tzinfo=UTC), "sentences": [
    {"es": "Cordillera ganó sus últimos cinco partidos en casa.", "en": "Cordillera won their last five home matches.",
     "refs": ["P:results.home"], "side": "for"},
    {"es": "El empate es posible.", "en": "A draw is possible.", "refs": ["P:h2h"], "side": "against"}]}
KEPT: dict[str, Any] = {"verdict": "explicable", "es": "Uno.", "en": "One.", "facts": ["s1"], "against": False, "no_statistics": False}


def test_a_match_carries_the_text_and_a_list_only_the_mark() -> None:
    match = PickWhy(**told({**KEPT, "full": FULL}, match=True)).model_dump(mode="json")
    assert match["has_full"] and [s["side"] for s in match["full"]["sentences"]] == ["for", "against"]
    assert match["full"]["data_at"].startswith("2026-12-23T22:18")
    listed = PickWhy(**told({**KEPT, "full": FULL}, match=False)).model_dump(mode="json")
    assert listed["has_full"] is True and "full" not in listed
    assert listed["es"] == "Uno.", "the card's sentence is not touched"


@pytest.mark.parametrize("match", [True, False])
@pytest.mark.parametrize("why", [KEPT, {**KEPT, "full": None}, None])
def test_without_a_justification_the_answer_is_the_one_of_before(why: dict[str, Any] | None, match: bool) -> None:
    out = PickWhy(**told(why, match=match)).model_dump(mode="json")
    assert set(out) == {"verdict", "es", "en", "facts", "against", "no_statistics"}


def test_what_was_kept_is_not_changed() -> None:
    kept = {**KEPT, "full": FULL}
    told(kept, match=False)
    assert kept["full"] is FULL


def test_every_sentence_says_which_way_it_points() -> None:
    with pytest.raises(ValidationError):
        PickArguments.model_validate({"sentences": [{"es": "a", "en": "a", "side": "neutral"}]})
    with pytest.raises(ValidationError):
        PickArguments.model_validate({"sentences": [{"es": "a", "en": "a"}]})
