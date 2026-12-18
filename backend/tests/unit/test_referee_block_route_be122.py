"""BE-122 (PM-08-02): what the readers' route does with a block «Árbitro designado» - the same switch word as the block, 404 while it is off,
a figure the matrix does not grade B or better sent without its numbers, and the reason the envelope gives when there is nothing to draw."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from fbi.api import switches
from fbi.api.contracts.auth import Me
from fbi.api.contracts.referees import REFEREE_BLOCK_VERSION, RefereeBlockOut
from fbi.api.problem import ApiError
from fbi.api.services import referee_block as svc
from fbi.people import referee_block as rb

AT = datetime(2026, 12, 18, 9, 0, tzinfo=UTC)


def block(visibility: dict[str, str], *, state: str = "construido") -> rb.RefereeBlock:
    figures = [rb.rate("cards_per_match", 49, 12, 65, 20), rb.share("red_card_share", 1, 12, 2, 20),
               rb.share("penalty_share", 3, 12, 4, 20)] if state == "construido" else []
    ref = (7, "Michael Oliver", "England") if state == "construido" else (None, None, None)
    return rb.RefereeBlock(1557464, AT, state, ref[0], ref[1], ref[2], 12 if figures else 0, figures, visibility,
                           {"referee": "A", "yellow_cards": "A", "events": "B"})


ALL_VISIBLE = dict.fromkeys(rb.NEEDS, "visible")


def test_the_route_and_the_block_read_the_same_word() -> None:
    assert switches.REFEREE_BLOCK == rb.SWITCH == "FBI_REFEREE_BLOCK"


@pytest.mark.parametrize("value", ["", "0", "off", "no", "maybe"])
def test_off_the_route_answers_404_before_reading_anything(monkeypatch: pytest.MonkeyPatch, value: str) -> None:
    monkeypatch.setenv("FBI_REFEREE_BLOCK", value)
    with pytest.raises(ApiError) as refused:
        svc.match(None, 1557464)  # type: ignore[arg-type]  # the connection is never touched
    assert refused.value.status == 404


@pytest.mark.parametrize("value", ["1", "on", "true", "yes"])
def test_the_switch_on(monkeypatch: pytest.MonkeyPatch, value: str) -> None:
    monkeypatch.setenv("FBI_REFEREE_BLOCK", value)
    assert switches.referee_block_on() and rb.mode() == "on"


def test_the_switch_absent_is_off_and_reaches_the_web_off(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("FBI_REFEREE_BLOCK", raising=False)
    assert not switches.referee_block_on() and rb.mode() == "off"
    assert Me.model_fields["referee_block"].default is False


def test_a_visible_block_is_served_whole_and_exposed() -> None:
    out = svc.served(block(ALL_VISIBLE))
    assert isinstance(out, RefereeBlockOut) and out.exposed is True and out.version == "referee-block-v1"
    f = {x.key: x for x in out.figures}
    assert f["cards_per_match"].value == pytest.approx(round(49 / 12, 3)) and f["cards_per_match"].interval95 is not None
    assert f["cards_per_match"].league.value == pytest.approx(round(65 / 20, 3))
    assert out.referee is not None and out.referee.name == "Michael Oliver"
    assert svc.reason(block(ALL_VISIBLE)) is None
    assert REFEREE_BLOCK_VERSION == "1.1.0"


def test_a_figure_the_matrix_does_not_grade_b_goes_without_its_numbers() -> None:
    visibility = {"cards_per_match": "visible", "red_card_share": "visible", "penalty_share": "sin_cobertura"}
    out = svc.served(block(visibility))
    f = {x.key: x for x in out.figures}
    assert f["penalty_share"].value is None and f["penalty_share"].interval95 is None and f["penalty_share"].league.value is None
    assert f["penalty_share"].n == 12, "the sample says nothing of the person and stays"
    assert f["cards_per_match"].value is not None and f["red_card_share"].value is not None
    assert out.visibility == visibility
    assert svc.reason(block(visibility)) is None, "one figure may be shown: the block is drawn"


def test_nothing_to_draw_says_why() -> None:
    assert svc.reason(block(dict.fromkeys(rb.NEEDS, "sin_cobertura"))) == "sin_cobertura"
    assert svc.reason(block(dict.fromkeys(rb.NEEDS, "sin_medir"))) == "sin_medir"
    mixed = {"cards_per_match": "sin_medir", "red_card_share": "sin_cobertura", "penalty_share": "sin_medir"}
    assert svc.reason(block(mixed)) == "sin_cobertura"
    hidden = svc.served(block(dict.fromkeys(rb.NEEDS, "sin_cobertura")))
    assert all(x.value is None and x.interval95 is None and x.league.value is None for x in hidden.figures)
    for state in ("sin_arbitro", "sin_identidad"):
        empty = block(dict.fromkeys(rb.NEEDS, "visible"), state=state)
        assert svc.reason(empty) == state
        out = svc.served(empty)
        assert out.referee is None and out.figures == [] and out.state == state


def test_the_owners_script_still_says_not_exposed() -> None:
    assert block(ALL_VISIBLE).as_json()["exposed"] is False
    assert block(ALL_VISIBLE).as_json(exposed=True)["exposed"] is True
