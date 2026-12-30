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
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from functools import cache
from pathlib import Path
from typing import Any, Final, Literal, cast

Locale = Literal["es", "en"]
Talk = Literal["greeting", "thanks", "bye", "wish", "who"]
Kind = Literal[Talk, "menu", "flow", "found", "blocked", "none", "person", "crisis"]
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
    tells: bool = False
    """For a person: what they wrote is already what that person has to read."""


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


def talk(locale: Locale, kind: Talk) -> str:
    return str(_file()[locale]["talk"][kind])


def blocked(locale: Locale) -> str:
    return str(_file()[locale]["blocked"])


def crisis(locale: Locale) -> str:
    """Where to call right now: free lines, open at any hour."""
    return str(_file()[locale]["crisis"])


def suggested(locale: Locale) -> list[Answer]:
    return [a for a in (answer(locale, i) for i in _file()["understands"]["suggested"]) if a is not None]


# ── the search ────────────────────────────────────────────────────────────────────────

@dataclass(frozen=True, slots=True)
class Intent:
    """What a question is about when it is said the way readers say it: the answers it opens, a person (``tells``: what they wrote is already what that person
    has to read) or where to call right now."""

    when: tuple[re.Pattern[str], ...]
    answers: tuple[str, ...] = ()
    person: bool = False
    tells: bool = False
    crisis: bool = False
    first: bool = False
    """Before anything else, a request for a pick included: somebody the game is hurting."""


@dataclass(frozen=True, slots=True)
class Understands:
    stop: frozenset[str]
    short: frozenset[str]
    asking: tuple[str, ...]
    """The words a question is made with, read with one letter wrong too: «cuanod» is «cuando»."""
    vocatives: frozenset[str]
    endings: frozenset[str]
    synonyms: Mapping[str, Sequence[str]]
    blocked: tuple[re.Pattern[str], ...]
    menu: re.Pattern[str]
    how: re.Pattern[str]
    talk: Mapping[str, tuple[re.Pattern[str], ...]]
    flows: Mapping[str, tuple[re.Pattern[str], ...]]
    intents: tuple[Intent, ...]


def _patterns(raw: Sequence[str]) -> tuple[re.Pattern[str], ...]:
    return tuple(re.compile(r) for r in raw)


@cache
def _understands() -> Understands:
    raw = _file()["understands"]
    return Understands(
        stop=frozenset(raw["stop"]), short=frozenset(raw["short"]), asking=tuple(raw["asking"]), vocatives=frozenset(raw["vocatives"]), endings=frozenset(raw["endings"]),
        synonyms=raw["synonyms"], blocked=_patterns(raw["blocked"]), menu=re.compile(raw["menu"]), how=re.compile(raw["how"]),
        talk={kind: _patterns(said) for kind, said in raw["talk"].items()}, flows={flow: _patterns(said) for flow, said in raw["flows"].items()},
        intents=tuple(Intent(_patterns(i["when"]), tuple(i.get("answers", ())), **{k: bool(i.get(k)) for k in ("person", "tells", "crisis", "first")})
                      for i in raw["intents"]))


def fold(text: str) -> str:
    """Without accents and in lower case, as the page compares its texts."""
    return "".join(c for c in unicodedata.normalize("NFD", text) if not unicodedata.combining(c)).lower()


def _spelt(word: str) -> str:
    known = _understands()
    if len(word) < 5 or word in known.stop or word in known.asking:
        return word
    return next((w for w in known.asking if nearly(word, w)), word)


def _plain(text: str) -> str:
    return " ".join(_spelt(w) for w in re.sub(r"[^a-z0-9 ]+", " ", fold(text)).split())


def _tokens(text: str) -> list[str]:
    return [w for w in re.split(r"[^a-z0-9ñ]+", fold(text)) if w]


def _words(question: str) -> list[str]:
    known = _understands()
    return list(dict.fromkeys(w for w in map(_spelt, _tokens(question)) if (len(w) >= 3 or w in known.short) and w not in known.stop))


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


def same_word(a: str, b: str) -> bool:
    """Whether two words are the same one said another way («cuota» and «cuotas», «renovar» and «renovación»): they begin alike and only the ending changes."""
    if a == b:
        return True
    alike = next((i for i, (x, y) in enumerate(zip(a, b, strict=False)) if x != y), min(len(a), len(b)))
    endings = _understands().endings
    return alike >= 4 and a[alike:] in endings and b[alike:] in endings


def _misspelt(a: str, b: str) -> bool:
    """A word with one wrong letter: «membrecia», «notificasiones»."""
    return len(a) >= 5 and (nearly(a, b) or (len(b) - len(a) <= 2 and nearly(a, b[:len(a)])))


def _best(words: Sequence[str], texts: Sequence[Answer], *, asks_how: bool) -> list[Answer]:
    """Which texts answer, the best first: the page explains how (helpSearch.ts, ``best``), and this does the same."""
    known = _understands()
    read = [(_tokens(a.title), _tokens(a.text)) for a in texts]
    points, titled, found = [0] * len(texts), [False] * len(texts), [0] * len(texts)
    more = [{w for w in head if len(w) >= 3 and w not in known.stop} for head, _ in read]
    for word in words:
        said = (word, *known.synonyms.get(word, ()))

        def same(token: str, said: tuple[str, ...] = said) -> bool:
            return any(same_word(w, token) for w in said)

        def misspelt(token: str, word: str = word) -> bool:
            return _misspelt(word, token)

        hears = same if any(same(t) for head, rest in read for t in (*head, *rest)) else misspelt
        places = [3 if any(hears(t) for t in head) else 1 if any(hears(t) for t in rest) else 0 for head, rest in read]
        having = sum(p > 0 for p in places)
        weight = 4 if having <= 2 else 3 if having <= 6 else 2 if having <= 15 else 1
        for i, p in enumerate(places):
            if p:
                points[i] += p * weight
                found[i] += 1
                titled[i] = titled[i] or p == 3
                more[i] = {t for t in more[i] if not hears(t)}
    last = [asks_how and not a.id.startswith("faq:") for a in texts]
    asked = len(words)

    def answers_it(i: int) -> bool:
        return (titled[i] and found[i] * 3 >= asked * 2) or (found[i] == asked >= 2) or (titled[i] and not more[i] and found[i] * 2 >= asked)

    order = sorted((i for i in range(len(texts)) if answers_it(i)), key=lambda i: (-points[i], last[i], len(more[i]), i))
    return [texts[i] for i in order if points[i] * 2 >= points[order[0]]][:MAX_ANSWERS]


def _about(intent: Intent, locale: Locale) -> Found:
    if intent.crisis:
        return Found("crisis")
    if intent.person:
        return Found("person", tells=intent.tells)
    return Found("found", tuple(a for a in (answer(locale, i) for i in intent.answers) if a is not None))


def hurt(question: str, locale: Locale) -> Found | None:
    """What is answered before anything else: somebody who may hurt themselves, or whom the game is hurting."""
    plain = _plain(question)
    intent = next((i for i in _understands().intents if i.first and any(r.search(plain) for r in i.when)), None)
    return _about(intent, locale) if intent else None


def ask(question: str, locale: Locale, *, reach: str) -> Found:
    """What the bot has for a question, in the order of the page's assistant: small talk, the topics, somebody it is hurting, what it never answers, what is
    asked the way readers say it, the steps of the three things they ask most, and what the help's texts hold. ``reach``: how to write to a person, said where
    an answer sends the reader to one."""
    known, plain = _understands(), _plain(question)
    said = " ".join(w for w in plain.split(" ") if w not in known.vocatives)
    for kind, patterns in known.talk.items():
        if said and any(r.search(said) for r in patterns):
            return Found(cast(Kind, kind))
    if known.menu.search(plain):
        return Found("menu")
    harm = hurt(question, locale)
    if harm is not None:
        return harm
    if any(r.search(plain) for r in known.blocked):
        return Found("blocked")
    intent = next((i for i in known.intents if any(r.search(plain) for r in i.when)), None)
    if intent is not None:
        return _about(intent, locale)
    for flow, triggers in known.flows.items():
        if any(r.search(plain) for r in triggers):
            return Found("flow", flow=flow)
    words = _words(question)
    if not words:
        return Found("none")
    texts = [replace(a, text=a.text.replace("{reach}", reach)) for a in answers(locale)]
    best = _best(words, texts, asks_how=bool(known.how.search(fold(question))))
    return Found("found", tuple(a for a in (answer(locale, x.id) for x in best) if a is not None)) if best else Found("none")
