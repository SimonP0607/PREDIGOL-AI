"""The bot finds in the help what the page's assistant finds (UX-537): the cases are the page's own answers, written by its test
(web/src/product/help/botHelp.test.ts, WRITE_BOT_HELP=1)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from fbi.customer import bot_help as h

CASES = json.loads((Path(__file__).resolve().parents[1] / "fixtures" / "help_cases.json").read_text(encoding="utf-8"))
REACH: dict[h.Locale, str] = {"es": "escríbenos desde Ayuda", "en": "write to us from Help"}
"""What the page says where no channel is published: the words its cases were found with."""


@pytest.mark.parametrize("case", CASES, ids=lambda c: f"{c['locale']}: {c['asked']}")
def test_the_same_question_has_the_same_answer_as_on_the_page(case: dict[str, object]) -> None:
    locale: h.Locale = "en" if case["locale"] == "en" else "es"
    found = h.ask(str(case["asked"]), locale, reach=REACH[locale])
    assert (found.kind, found.flow, [a.id for a in found.answers]) == (case["kind"], case.get("flow"), case.get("answers", []))


def test_every_step_and_topic_leads_somewhere_in_both_languages() -> None:
    for locale in ("es", "en"):
        ids = {a.id for a in h.answers(locale)}
        for topic in h.topics(locale):
            assert set(topic.answers) <= ids and len(topic.label) <= 40
        for flow in ("signin", "nopicks", "pay"):
            waiting = ["start"]
            while waiting:
                step = h.step(locale, flow, waiting.pop())
                assert step is not None and len(step.options) >= 2
                for label, leads in step.options:
                    assert label and (leads == "person" or leads in ids or leads.startswith("step:")), leads
                    if leads.startswith("step:"):
                        waiting.append(leads.removeprefix("step:"))
        assert len(h.suggested(locale)) == 3


@pytest.mark.parametrize(("a", "b", "same"), [("renuebo", "renuevo", True), ("membrecia", "membresia", True), ("membersia", "membresia", True),
                                              ("pick", "picks", True), ("correo", "carrer", False), ("si", "si", True), ("abc", "abcde", False)])
def test_a_typo_of_one_letter_is_still_the_word(a: str, b: str, same: bool) -> None:
    assert h.nearly(a, b) is same
