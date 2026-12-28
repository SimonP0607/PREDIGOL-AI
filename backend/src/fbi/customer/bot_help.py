"""What PrediGol's bot in Telegram answers with (UX-537): the page's own help, word for word, found the way the page's assistant finds it.

``help.json`` is the web's copy of its questions, its glossary, its «Cómo funciona» and of what its assistant understands - the synonyms, the steps, what it
never answers (web/src/product/help/botHelp.ts; its test holds the two equal). Here is only the search, the same as web/src/product/help/helpSearch.ts:
``tests/unit/test_bot_help_ux537.py`` asks both the same questions. It writes nothing of its own and calls no AI, and to a request for a forecast or a bet it
says what the page says.
"""

from __future__ import annotations

import json
import re
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Any, Final, Literal

Locale = Literal["es", "en"]
Kind = Literal["greeting", "thanks", "bye", "menu", "flow", "found", "blocked", "none"]
MAX_ANSWERS: Final = 3
FILE: Final = Path(__file__).resolve().parent / "help.json"


@dataclass(frozen=True, slots=True)
class Answer:
    id: str
    title: str
    text: str
    page: str
    open: str | None = None
    """The words of the button that opens ``page``, when it does what the answer describes; None: the page only holds the same text."""


@dataclass(frozen=True, slots=True)
class Topic:
    id: str
    label: str
    intro: str
    answers: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Step:
    ask: str
    options: tuple[tuple[str, str], ...]
    """What each button says and where it leads: «faq:renew», «step:locked», «person»."""


@dataclass(frozen=True, slots=True)
class Found:
    kind: Kind
    answers: tuple[Answer, ...] = ()
    flow: str | None = None


@cache
def _file() -> dict[str, Any]:
    data: dict[str, Any] = json.loads(FILE.read_text(encoding="utf-8"))
    return data


@cache
def answers(locale: Locale) -> tuple[Answer, ...]:
    return tuple(Answer(**a) for a in _file()[locale]["answers"])


def answer(locale: Locale, answer_id: str) -> Answer | None:
    return next((a for a in answers(locale) if a.id == answer_id), None)


@cache
def topics(locale: Locale) -> tuple[Topic, ...]:
    return tuple(Topic(t["id"], t["label"], t["intro"], tuple(t["answers"])) for t in _file()[locale]["topics"])


def step(locale: Locale, flow: str, name: str) -> Step | None:
    raw = _file()[locale]["flows"].get(flow, {}).get(name)
    return Step(raw["ask"], tuple((label, leads) for label, leads in raw["options"])) if raw else None


def talk(locale: Locale, kind: Literal["greeting", "thanks", "bye"]) -> str:
    return str(_file()[locale]["talk"][kind])


def blocked(locale: Locale) -> str:
    return str(_file()[locale]["blocked"])


def suggested(locale: Locale) -> list[Answer]:
    return [a for a in (answer(locale, i) for i in _file()["understands"]["suggested"]) if a is not None]


# ── the search ────────────────────────────────────────────────────────────────────────

@cache
def _understands() -> dict[str, Any]:
    raw = _file()["understands"]
    return {"stop": frozenset(raw["stop"]), "synonyms": raw["synonyms"], "blocked": [re.compile(r) for r in raw["blocked"]],
            "menu": re.compile(raw["menu"]), "talk": {k: frozenset(v) for k, v in raw["talk"].items()},
            "flows": {k: [re.compile(r) for r in v] for k, v in raw["flows"].items()}}


def fold(text: str) -> str:
    """Without accents and in lower case, as the page compares its texts."""
    return "".join(c for c in unicodedata.normalize("NFD", text) if not unicodedata.combining(c)).lower()


def _plain(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]+", " ", fold(text))).strip()


def _tokens(text: str) -> list[str]:
    return [w for w in re.split(r"[^a-z0-9ñ]+", fold(text)) if w]


def _words(question: str) -> list[str]:
    return [w for w in _tokens(question) if len(w) >= 3 and w not in _understands()["stop"]]


def nearly(a: str, b: str) -> bool:
    """Whether two words differ by one letter at most (a typo): one inserted, left out, changed or swapped."""
    if a == b:
        return True
    if abs(len(a) - len(b)) > 1:
        return False
    if len(a) == len(b):
        wrong = [i for i, (x, y) in enumerate(zip(a, b, strict=True)) if x != y]
        if len(wrong) == 1:
            return True
        return len(wrong) == 2 and wrong[1] == wrong[0] + 1 and a[wrong[0]] == b[wrong[1]] and a[wrong[1]] == b[wrong[0]]
    long, short = (a, b) if len(a) > len(b) else (b, a)
    i = next((i for i, (x, y) in enumerate(zip(long, short, strict=False)) if x != y), len(short))
    return long[i + 1:] == short[i:]


def _score(words: Sequence[str], title: str, body: str) -> int:
    """3 for each word of the question in the title, 1 for each in the text; nothing unless a word is in the title or every word is somewhere."""
    synonyms = _understands()["synonyms"]

    def hits(word: str, text: str, tokens: list[str]) -> bool:
        for v in (word, *synonyms.get(word, ())):
            if (v[:-2] if len(v) > 5 else v) in text:  # the root of a long word: «renovar» finds «renovación»
                return True
            if len(v) >= 5 and any(nearly(v, t) or (len(t) > 5 and nearly(v, t[:len(v)])) for t in tokens):
                return True
        return False

    head, rest, head_tokens, rest_tokens = fold(title), fold(body), _tokens(title), _tokens(body)
    in_title = [hits(w, head, head_tokens) for w in words]
    in_body = [not t and hits(w, rest, rest_tokens) for w, t in zip(words, in_title, strict=True)]
    found = sum(in_title) + sum(in_body)
    return 3 * sum(in_title) + sum(in_body) if any(in_title) or found == len(words) else 0


def ask(question: str, locale: Locale, *, reach: str) -> Found:
    """What the bot has for a question, in the order of the page's assistant: small talk, the topics, what it never answers, the steps of the three things
    readers ask most, and the help's answers. ``reach``: how to write to a person, said where an answer sends the reader to one."""
    known, plain = _understands(), _plain(question)
    for kind, said in known["talk"].items():
        if plain and plain in said:
            return Found(kind)
    if known["menu"].fullmatch(plain):
        return Found("menu")
    if any(r.search(plain) for r in known["blocked"]):
        return Found("blocked")
    for flow, triggers in known["flows"].items():
        if any(r.search(plain) for r in triggers):
            return Found("flow", flow=flow)
    words = _words(question)
    if not words:
        return Found("none")
    ranked = sorted(((-_score(words, a.title, a.text.replace("{reach}", reach)), i, a) for i, a in enumerate(answers(locale))), key=lambda r: r[:2])
    best = tuple(a for points, _, a in ranked[:MAX_ANSWERS] if points < 0)
    return Found("found", best) if best else Found("none")
