"""IA-645: a pick's page says each thing once and the same way - how strong its reasons are in the words of its card, and everyone who is in doubt."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from fbi.picks.ideas import answers, choose, reasons
from fbi.picks.ideas.catalogue import AWAY_BETTER

from .idea_matches import absent, better_away, sheet_of, usual_board

LOCALES = Path(__file__).resolve().parents[3] / "web" / "src" / "locales"


def kept(*doubts: str) -> dict[str, Any]:
    def change(c: dict[str, Any]) -> None:
        better_away(c)
        c["absences"]["away"]["players"] = [absent(name, player_id=50 + i, key=True, doubt=True) for i, name in enumerate(doubts)]

    sheet = sheet_of(change)
    choice = next(c for c in choose.decide(reasons.readings(sheet), sheet, usual_board(), at=sheet.at) if c.idea.name == AWAY_BETTER.name)
    assert choice.outcome == "pick", choice.why_not
    body: dict[str, Any] = json.loads(json.dumps(answers.content(choice, sheet)))
    return body


@pytest.mark.parametrize(("lang", "place"), [("es", 0), ("en", 1)])
def test_the_strength_of_the_reasons_is_said_in_the_words_of_the_card(lang: str, place: int) -> None:
    card = json.loads((LOCALES / lang / "ideas.json").read_text(encoding="utf-8"))["evidence"]
    assert {k: v[place] for k, v in answers.STRENGTH.items()} == {k: str(card[k]).lower() for k in ("alta", "media", "justa")}


def test_the_risk_says_it_so() -> None:
    body = kept()
    risk = next(a for a in body["answers"] if a["key"] == "risk")
    word = answers.STRENGTH[body["evidence"]]
    assert risk["es"][1].startswith(f"Las razones son {word[0]}: a favor hablan ") and risk["en"][1].startswith(f"The reasons are {word[1]}: ")
    assert not any("videncia" in line for a in body["answers"] for line in a["es"])


@pytest.mark.parametrize(("doubts", "es", "en"), [
    ((), "Falta la alineación oficial: cuando salga, lo volvemos a mirar.", "The official line-ups are still to come: when they are out we look at it again."),
    (("Iñaki Prieto",), "Falta la alineación oficial e Iñaki Prieto está en duda: cuando salga, lo volvemos a mirar.",
     "The official line-ups are still to come and Iñaki Prieto is a doubt: when they are out we look at it again."),
    (("Callum Ross", "Iñaki Prieto"), "Falta la alineación oficial, y Callum Ross e Iñaki Prieto están en duda: cuando salga, lo volvemos a mirar.",
     "The official line-ups are still to come and Callum Ross and Iñaki Prieto are doubts: when they are out we look at it again.")])
def test_everyone_in_doubt_is_named_in_the_last_sentence_as_among_the_risks(doubts: tuple[str, ...], es: str, en: str) -> None:
    body = kept(*doubts)
    said = body["text"][-1]
    assert said["role"] == "depends" and (said["es"], said["en"]) == (es, en)
    risk = " ".join(next(a for a in body["answers"] if a["key"] == "risk")["es"])
    assert all(name in risk for name in doubts)
