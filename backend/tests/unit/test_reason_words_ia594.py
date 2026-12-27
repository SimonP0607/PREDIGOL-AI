"""IA-594 (UX's point 24 of 26 Dec 2026): why an answer has nothing in it, in Spanish. Every reason the API writes is read from its own code, so a new one
without its Spanish fails here and not in the owner's console."""

from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest

from fbi.api import reason_words
from fbi.api.envelope import DataStatus, Envelope, Section, listing, section, unavailable

API = Path(reason_words.__file__).parent
SPANISH = re.compile(r"[áéíóúñ¿¡]|(^|\s)(el|la|los|las|de|del|que|una?|en|por|para|con|sin|hay)(\s|$)", re.I)
"""The web's own rule for a sentence a Spanish page may show (``web/src/components/system/sectionCode.ts``)."""


def _texts(node: ast.expr) -> list[str]:
    if isinstance(node, ast.Constant):
        return [node.value] if isinstance(node.value, str) else []
    if isinstance(node, ast.JoinedStr):  # what varies stands as a word
        return ["".join(str(x.value) if isinstance(x, ast.Constant) else "7" for x in node.values)]
    if isinstance(node, ast.IfExp):
        return _texts(node.body) + _texts(node.orelse)
    if isinstance(node, ast.BoolOp):
        return [t for x in node.values for t in _texts(x)]
    if isinstance(node, ast.BinOp):
        return [a + b for a in _texts(node.left) for b in _texts(node.right)]
    return []


def written() -> list[tuple[str, str]]:
    """(where, the sentence) of every reason in English the API writes: those with two words together, for a code is not a sentence."""
    out = []
    for path in sorted(API.rglob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if not isinstance(node, ast.Call):
                continue
            name = ast.unparse(node.func).split("[")[0].split(".")[-1]
            values = [k.value for k in node.keywords if k.arg in ("reason", "empty_reason")] + (node.args[1:2] if name == "unavailable" else [])
            out += [(f"{path.relative_to(API)}:{node.lineno}", t) for v in values for t in _texts(v) if re.search(r"[A-Za-z]{2,} [a-z]{2,}", t) and not SPANISH.search(t)]
    return out


def test_every_reason_of_the_api_has_its_spanish() -> None:
    sentences = written()
    assert len(sentences) > 90, "the reasons are read from the code: with none found, this test holds nothing"
    missing = [(where, t) for where, t in sentences if reason_words.in_spanish(t) is None]
    assert not missing, "add each one to fbi.api.reason_words.SAID"


@pytest.mark.parametrize(("en", "es"), reason_words.SAID)
def test_what_is_said_is_plain_spanish(en: str, es: str) -> None:
    assert SPANISH.search(es), "the web shows it in a Spanish page only if it reads as Spanish"
    assert es.endswith(".") and not re.search(r"scripts\.|python|FBI_|\.sh\b|\bAPI\b|LLM|proveedor|backtest|shadow|api-football", es, re.I), es


def test_an_answer_carries_both() -> None:
    empty: Envelope[list[int]] = listing([], empty_reason="No open session.")
    assert (empty.reason, empty.reason_es) == ("No open session.", "No hay ninguna sesión abierta.")
    asked = unavailable(None, "No research report for 2026-12-27 yet: it is written at 06:00 Bogotá, or on demand.")
    assert asked.reason_es == "Todavía no hay informe del 27 de diciembre de 2026: se escribe a las 6:00 a. m. de Colombia, o cuando se pide."
    assert section([], status=DataStatus.EMPTY, reason="No price has been captured for this match yet.").reason_es == "Todavía no hay cuotas de este partido."


@pytest.mark.parametrize("reason", [None, "no_live_matches", "Todavía no hay nada.", "A sentence nobody has written yet."])
def test_a_code_a_spanish_sentence_and_none_have_nothing_beside(reason: str | None) -> None:
    status = DataStatus.OK if reason is None else DataStatus.EMPTY
    assert Envelope[int](status=status, data=1, reason=reason).reason_es is None and Section[int](status=status, data=1, reason=reason).reason_es is None
