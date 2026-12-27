"""IA-594 (UX's point 24 of 26 Dec 2026): why an answer has nothing in it, in Spanish. Every reason the API writes is read from its own code, so a new one
without its Spanish fails here and not in the owner's console."""

from __future__ import annotations

import ast
import re
from collections.abc import Iterable, Mapping
from pathlib import Path

import pytest

from fbi.api import reason_words
from fbi.api.envelope import DataStatus, Envelope, Section, listing, section, unavailable

API = Path(reason_words.__file__).parent
SPANISH = re.compile(r"[áéíóúñ¿¡]|(^|\s)(el|la|los|las|de|del|que|una?|en|por|para|con|sin|hay)(\s|$)", re.I)
"""The web's own rule for a sentence a Spanish page may show (``web/src/components/system/sectionCode.ts``)."""


class Said:
    """What a module of the API may write as a reason: also the one kept in a constant, in a variable of its function, in a table or returned by a
    function of its own, or passed to one (``reason=NO_MARKET_DATA``, ``code, reason = _why_none(...)``, ``_REASONS[state]``)."""

    def __init__(self, tree: ast.Module, constants: Mapping[str, list[ast.expr]]) -> None:
        self.names: dict[str, list[ast.expr]] = {k: list(v) for k, v in constants.items()}
        self.returned = {f.name: [r.value for r in ast.walk(f) if isinstance(r, ast.Return) and r.value is not None]
                         for f in ast.walk(tree) if isinstance(f, ast.FunctionDef)}
        for target, value in _assigned(tree):
            if isinstance(target, ast.Name):
                self.names.setdefault(target.id, []).append(value)
            elif isinstance(target, ast.Tuple):
                for i, one in enumerate(target.elts):
                    if isinstance(one, ast.Name):
                        self.names.setdefault(one.id, []).extend(x.elts[i] for x in self._whole(value) if isinstance(x, ast.Tuple) and len(x.elts) > i)
        functions = {f.name: [a.arg for a in f.args.posonlyargs + f.args.args] for f in ast.walk(tree) if isinstance(f, ast.FunctionDef)}
        for call in ast.walk(tree):
            if not (isinstance(call, ast.Call) and isinstance(call.func, ast.Name) and call.func.id in functions):
                continue
            for param, given in [*zip(functions[call.func.id], call.args, strict=False), *((k.arg, k.value) for k in call.keywords if k.arg)]:
                self.names.setdefault(param, []).append(given)  # what a function of its own is called with (``_sec(events, "No event recorded.")``)

    def _whole(self, value: ast.expr) -> list[ast.expr]:
        return self.returned.get(value.func.id, []) if isinstance(value, ast.Call) and isinstance(value.func, ast.Name) else [value]

    def texts(self, node: ast.expr, deep: int = 0) -> list[str]:
        def each(nodes: Iterable[ast.expr]) -> list[str]:
            return [t for x in nodes for t in self.texts(x, deep + 1)] if deep < 6 else []

        if isinstance(node, ast.Constant):
            return [node.value] if isinstance(node.value, str) else []
        if isinstance(node, ast.JoinedStr):  # what varies stands as a word
            return ["".join(str(x.value) if isinstance(x, ast.Constant) else "7" for x in node.values)]
        if isinstance(node, ast.IfExp):
            return each([node.body, node.orelse])
        if isinstance(node, ast.BoolOp):
            return each(node.values)
        if isinstance(node, ast.BinOp):
            return [a + b for a in self.texts(node.left, deep + 1) for b in self.texts(node.right, deep + 1)]
        if isinstance(node, ast.Dict):
            return each(node.values)
        if isinstance(node, ast.Subscript):
            return self.texts(node.value, deep + 1)
        if isinstance(node, ast.Name):
            return each(self.names.get(node.id, []))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            return each(self.returned.get(node.func.id, []))
        return []


def _assigned(tree: ast.AST) -> list[tuple[ast.expr, ast.expr]]:
    return [(t, n.value) for n in ast.walk(tree) if isinstance(n, ast.Assign) for t in n.targets] + \
        [(n.target, n.value) for n in ast.walk(tree) if isinstance(n, ast.AnnAssign) and n.value is not None]


ENVELOPES = frozenset({"Envelope", "Section", "listing", "section", "unavailable"})
"""What carries ``reason_es`` beside its ``reason``."""


def written() -> list[tuple[str, str]]:
    """(where, the sentence) of every reason in English the API writes: those with two words together, for a code is not a sentence."""
    trees = {path: ast.parse(path.read_text(encoding="utf-8")) for path in sorted(API.rglob("*.py"))}
    constants: dict[str, list[ast.expr]] = {}
    for tree in trees.values():  # a constant is told by its name wherever it is imported
        for target, value in _assigned(ast.Module(body=[x for x in tree.body if isinstance(x, ast.Assign | ast.AnnAssign)], type_ignores=[])):
            if isinstance(target, ast.Name) and target.id.isupper():
                constants.setdefault(target.id, []).append(value)
    out = []
    for path, tree in trees.items():
        said = Said(tree, constants)
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            name = ast.unparse(node.func).split("[")[0].split(".")[-1]
            values = [k.value for k in node.keywords if k.arg in ("reason", "empty_reason")] + (node.args[1:2] if name == "unavailable" else [])
            out += [(f"{path.relative_to(API)}:{node.lineno}", t) for v in values for t in said.texts(v)
                    if name in ENVELOPES and re.search(r"[A-Za-z]{2,} [a-z]{2,}", t) and not SPANISH.search(t)]
    return out


def test_every_reason_of_the_api_has_its_spanish() -> None:
    sentences = written()
    assert len(sentences) > 200, "the reasons are read from the code: with none found, this test holds nothing"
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
