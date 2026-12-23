"""What a knock-out tie is called for the reader and what it decides, said by the competition's rules and not by the provider's label
(IA-504; the owner's second axis, «qué se juega cada partido», 22-dic-2026: «Rondas con su nombre y lo que deciden»).

WHY
---
A reader is told the round of a match from the words of the provider's label («Final», «Semi-finals», «Round of 32»). In a cup they are the
round's name. In a league they are not: the provider files as «Final» the promotion play-off of a second division, the tie that keeps a club
in the first one, or the match for the last European place. Of the 15 chronicles written between 22-nov and 21-dic-2026 of a league's tie for
one of those, 14 told a final, and some a title («Atlético Goianiense y Vila Nova… con el título en juego», of a tie for a place in Brazil's
Serie A). Some cups go wrong too: the preliminary round of Qatar's Emir Cup, of 8 clubs, is filed as «Round of 32», and so is the first
knock-out round of UEFA's league phases, which gives a place in the round of 16.

WHAT
----
``config/competitions/round_words.yaml`` names, tie by tie, what each one is and what it decides, from the rulebooks of ``config/rules``: a
label belongs to a phase of the season's rules (``CompetitionRules.phase_of_round``), and the phase has its words. ``told`` answers one of:

* ``None``: the label says what the round is - a match day, a round of a cup called by its size, a play-off for the league's own title -, and
  the readers of labels go on reading it (``fbi.narrative.job.round_named``);
* a ``RoundTold`` with ``words``: what to call the tie, what it decides, which rounds a sentence about it may name and with which words. The
  final of a cup is one of them when its title gives a place somewhere (``finals``, IA-505: «el título, que da una plaza en la fase liga de la
  próxima Europa League»);
* a ``RoundTold`` without them: a knock-out tie of a league that nothing here says what it is - no rulebook for the season, or a phase the
  rulebook does not have. Its round is named by nobody: a play-off told as «eliminatoria» is short, told as «la final» it is false.

In a season no rulebook covers (the ones before we read them, and the leagues whose next regulation is not published yet) a league's label
stands only when it is known to be of the play-offs for its title: the file lists such labels (``labels``), or the rulebook of another season
has it as one of them. ``since`` says from which earlier season on the ties are the ones of the rulebook we have.

Pure: the repository's files in, words out. No database, no clock, no model.
"""

from __future__ import annotations

import fnmatch
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Any, Final, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

from fbi.competitions import rules as rl
from fbi.competitions.context import reading_of

VERSION: Final = "round-words-v1"
WORDS_FILE: Final = Path(__file__).resolve().parents[3] / "config" / "competitions" / "round_words.yaml"
LABELLED: Final = "title"

RoundClass = Literal["final", "semi", "quarter", "r16", "r32", "r64", "r128", "n1", "n2", "n3", "n4", "n5", "n6", "n7", "n8", "n9",
                     "p1", "p2", "p3", "q1", "q2", "q3", "q4"]
"""The rounds a sentence can name, by the class ``fbi.narrative.job`` reads them as (``ROUND_SAID``, ``NTH_ROUND_SAID``): by size, or numbered
(``n``), preliminary (``p``) and qualifying (``q``)."""


Decides = Literal["title", "promotion", "stay_up", "place", "position", "advance"]
"""IA-519: what a tie is for, as a code for the web to word (asked by UX on 22-dic-2026): the competition's ``title``; ``promotion`` -
any round of a play-off to the division above; ``stay_up`` - a play-out between clubs of one division; ``place`` - a place somewhere
its words name (a division after a play-off between clubs of two, a competition abroad, the next stage or edition); ``position`` - a
final place of the table or of the competition (the third place, the seventh); ``advance`` - who goes on to the next round, and
nothing else is named."""


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, populate_by_name=True)


class Division(_Model):
    """The division a tie gives a place in, with its article: «la Serie A», "Serie A"."""

    es: str = Field(min_length=2, max_length=80)
    en: str = Field(min_length=2, max_length=80)


class Words(_Model):
    """The words of one tie (the file's header says what each is)."""

    es: str = Field(min_length=4, max_length=120)
    en: str = Field(min_length=4, max_length=120)
    decides_es: str | None = Field(default=None, min_length=4, max_length=160)
    decides_en: str | None = Field(default=None, min_length=4, max_length=160)
    decides: Decides | None = None
    said: tuple[RoundClass, ...] = ()
    own_es: tuple[str, ...] = ()
    own_en: tuple[str, ...] = ()
    title: bool = False
    last: bool = False
    of: bool = True

    @model_validator(mode="after")
    def _whole(self) -> Words:
        if (self.decides_es is None) != (self.decides_en is None):
            raise ValueError(f"{self.es}: what it decides is said in both languages or in none")
        if self.decides_es is not None and self.decides is None:
            raise ValueError(f"{self.es}: what it decides has its code too (title, promotion, stay_up, place, position, advance)")
        if not self.es.startswith(("el ", "la ", "los ", "las ")) or not (self.en.startswith("the ") or self.en[0].isupper()):
            raise ValueError(f"{self.es}: a tie is named with its article (or, in English, by its proper name)")
        if self.title and (self.own_es or self.own_en):
            raise ValueError(f"{self.es}: a round on the way to the title needs no word of its own")
        if not self.title and bool(self.said) != bool(self.own_es and self.own_en):
            raise ValueError(f"{self.es}: a sentence that names a round of a tie that is not the title's says which")
        return self

    @property
    def fields_with_text(self) -> tuple[str, ...]:
        return tuple(x for x in (self.es, self.en, self.decides_es, self.decides_en) if x is not None)

    def own(self, lang: str) -> tuple[str, ...]:
        return self.own_es if lang == "es" else self.own_en

    def label(self, lang: str) -> str:
        """The name alone, for a list or a header: «la final del playoff de ascenso» -> «Final del playoff de ascenso»."""
        text = self.es if lang == "es" else self.en
        article, _, rest = text.partition(" ")
        bare = rest if article in ("el", "la", "los", "las", "the") else text
        return bare[0].upper() + bare[1:]

    def to(self, division: Division | None) -> Words:
        """The same words with the division of the competition in the place of ``{to}``."""
        if not any("{to}" in x for x in self.fields_with_text):
            return self
        if division is None:
            raise ValueError(f"{self.es}: gives a place in a division nobody named")
        return self.model_copy(update={
            "es": self.es.replace("{to}", division.es), "en": self.en.replace("{to}", division.en),
            "decides_es": None if self.decides_es is None else self.decides_es.replace("{to}", division.es),
            "decides_en": None if self.decides_en is None else self.decides_en.replace("{to}", division.en)})


class NamedTie(_Model):
    """One of the file's ``ties``, for a division other than the competition's own ``to``."""

    tie: str
    to: Division | None = None


class CompetitionWords(_Model):
    to: Division | None = None
    title: tuple[str, ...] = ()
    """The phases of a league the provider's label names well: the play-offs for its title (``phase`` or ``tournament.phase``)."""
    labels: tuple[str, ...] = ()
    """The provider's labels of a league's play-offs for its title, as shell patterns, where no rulebook of the season has them."""
    since: int | None = Field(default=None, ge=1990, le=2100)
    """The first season whose play-offs are the ones of the competition's oldest rulebook, under the same labels."""
    rounds: dict[str, str | NamedTie | Words] = Field(default_factory=dict)


class Prize(_Model):
    """What the title of a cup gives besides the title (IA-505; the owner's second axis: «qué da ganar»): a place in a competition, after «una
    plaza en» / "a place in". It is the one of a season: another season's title may give another."""

    season: int = Field(ge=1990, le=2100)
    es: str = Field(min_length=4, max_length=100)
    en: str = Field(min_length=4, max_length=100)
    source: str = Field(pattern=r"^https://[^\s]+$", max_length=400)

    def words(self) -> Words:
        """The words of the final whose title gives it."""
        return Words(es="la final", en="the final", decides_es=f"el título, que da una plaza en {self.es}",
                     decides_en=f"the title, which gives a place in {self.en}", decides="title", said=("final",), title=True, last=True)


class Stage(_Model):
    """What a stage of match days is called, for a list or a header."""

    es: str = Field(min_length=4, max_length=60)
    en: str = Field(min_length=4, max_length=60)


class RoundWordsFile(_Model):
    schema_: Literal["round-words/1"] = Field(alias="schema")
    checked_at: date
    ties: dict[str, Words]
    finals: dict[int, Prize] = Field(default_factory=dict)
    title_alone: tuple[int, ...] = ()
    stages: dict[str, Stage] = Field(default_factory=dict)
    competitions: dict[int, CompetitionWords]

    @model_validator(mode="after")
    def _named(self) -> RoundWordsFile:
        if set(self.title_alone) & set(self.finals) or len(set(self.title_alone)) != len(self.title_alone):
            raise ValueError("a cup's title gives a place or it does not, and is listed once")
        for league, c in self.competitions.items():
            if not c.title and not c.rounds and not c.labels:
                raise ValueError(f"{league}: nothing said of it")
            for key in c.rounds:
                self.words(league, key)  # every tie named exists, and has its division
            if set(c.title) & set(c.rounds):
                raise ValueError(f"{league}: a phase is named by its label or by its words, not by both")
        return self

    def words(self, league: int, key: str) -> Words:
        """The words of one of a competition's ``rounds``, with its division in them."""
        c = self.competitions[league]
        value = c.rounds[key]
        if isinstance(value, Words):
            return value.to(c.to)
        name, to = (value, c.to) if isinstance(value, str) else (value.tie, value.to or c.to)
        if name not in self.ties:
            raise ValueError(f"{league}.{key}: no tie is called {name!r}")
        return self.ties[name].to(to)


@dataclass(frozen=True, slots=True)
class RoundTold:
    """What is told of a knock-out tie the provider's label does not name well."""

    words: Words | None
    """What to call it; None when nothing says what it is: its round is never named."""
    phase: str | None = None
    """``tournament.phase`` of the season's rules, when they have it."""
    legs: int | None = None
    """How many matches the rules give the tie."""
    sized: bool = False
    """Whether the round has as many clubs as its label says: the FA Trophy's third round, of 64, is the «Round of 64» too."""


def read(path: Path = WORDS_FILE) -> RoundWordsFile:
    return RoundWordsFile.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))


@lru_cache(maxsize=1)
def words_file() -> RoundWordsFile:
    return read()


def keys(tournament: str, phase: str, label: str) -> tuple[str, ...]:
    """The keys the words of a label may be under, the most precise first. A label is also known by its last part: «Promotion Play-offs -
    Semi-finals» is that phase's «Semi-finals»."""
    last = label.rsplit(" - ", 1)[-1].strip()
    where = (f"{tournament}.{phase}", phase)
    return tuple(dict.fromkeys([*(f"{w}/{x}" for x in (label, last) for w in where), *where]))


def _found(names: Mapping[str, Any] | Iterable[str], wanted: Iterable[str]) -> str | None:
    have = set(names)
    return next((k for k in wanted if k in have), None)


def _before(lib: rl.Library, league: int, season: int, since: int | None) -> rl.CompetitionRules | None:
    """The oldest rulebook of a competition, for a season before it whose play-offs were the same (``CompetitionWords.since``)."""
    files = [f for f in lib.versions(league) if f.rules.state == "coded"]
    oldest = min(files, key=lambda f: min(f.rules.seasons), default=None)
    if oldest is None or since is None or not since <= season < min(oldest.rules.seasons):
        return None
    return oldest.rules


def is_tie(label: str | None) -> bool:
    """Whether the words of a label say a knock-out round (a final, a play-off, a qualifying round), whatever its competition."""
    reading = reading_of(label)
    return reading is not None and reading.kind in ("knockout", "qualifying")


def stage_called(league: int | None, season: int | None, label: str | None, *, library: rl.Library | None = None,
                 file: RoundWordsFile | None = None) -> Stage | None:
    """What a match day's stage is called when its label says another thing, by the season's rulebook (``Phase.stage_called``); else None."""
    if league is None or season is None or not label:
        return None
    answer = (library or rl.library()).rules_for(int(league), int(season))
    found = answer.rules.phase_of_round(label.strip()) if isinstance(answer, rl.Coded) else None
    return None if found is None or found[1].stage_called is None else (file or words_file()).stages.get(found[1].stage_called)


def league_itself(league: int | None, season: int | None, label: str | None, *, on: date | None = None,
                  library: rl.Library | None = None) -> bool:
    """IA-515: whether a match day belongs to the competition itself: by the season's rulebook, the file has one tournament, the label is of a
    league phase of it and that phase's first place is the champion (``Tournament.titled_by``) - whatever play-offs for promotion or against
    relegation come after it. The Premier League's «Regular Season» is the league; the Liga MX's, the MLS's or Colombia's is a phase before the
    one that gives the title. False when the rules do not say (a season without a rulebook, a label they do not have)."""
    if league is None or season is None or not label or not label.strip():
        return False
    answer = (library or rl.library()).rules_for(int(league), int(season), on=on)
    if not isinstance(answer, rl.Coded) or len(answer.rules.tournaments) != 1:
        return False
    found = answer.rules.phase_of_round(label.strip())
    return found is not None and found[1].format == "league" and found[0].titled_by == found[1].key


def told(league: int | None, season: int | None, label: str | None, *, kind: str | None = None, on: date | None = None,
         library: rl.Library | None = None, file: RoundWordsFile | None = None) -> RoundTold | None:
    """What is told of the round of a match: ``None`` when its label says it. ``league`` and ``season`` are the provider's; ``kind`` is the
    competition's type as we store it (``league``, ``cup``), read when the coverage of the rulebooks does not list it."""
    if league is None or season is None or not label or not label.strip():
        return None
    lib, words = library or rl.library(), file or words_file()
    mine = words.competitions.get(int(league), CompetitionWords())
    answer = lib.rules_for(int(league), int(season), on=on)
    rules = answer.rules if isinstance(answer, rl.Coded) else _before(lib, int(league), int(season), mine.since)
    found = None if rules is None else rules.phase_of_round(label)
    if found is not None and found[1].format != "knockout":
        return None  # a match day of a table
    entry = lib.coverage.entry(int(league))
    of_a_league = (entry.type if entry is not None else (kind or "").strip().lower()) == "league"
    if found is not None:
        tournament, phase = found
        ref, legs = f"{tournament.key}.{phase.key}", None if phase.knockout is None else phase.knockout.legs
        wanted = keys(tournament.key, phase.key, label.strip())
        if (key := _found(mine.rounds, wanted)) is not None:
            reading = reading_of(label)
            sized = reading is not None and reading.teams is not None and reading.teams == phase.teams
            return RoundTold(words.words(int(league), key), ref, legs, sized)
        prize, reading = None if of_a_league else words.finals.get(int(league)), reading_of(label)
        if prize is not None and prize.season == int(season) and reading is not None and reading.role == "final":
            return RoundTold(prize.words(), ref, legs)
        return None if not of_a_league or _found(mine.title, wanted) is not None else RoundTold(None, ref, legs)
    if not of_a_league or not is_tie(label):
        return None  # a round of a cup is called as its label says, and a match day is no tie
    if any(fnmatch.fnmatchcase(label.strip(), pattern) for pattern in mine.labels):
        return None
    if rules is None:  # another season's rulebook: only what it has as a play-off for the title
        others = (file.rules.phase_of_round(label) for file in reversed(lib.versions(int(league))))
        t_and_p = next((x for x in others if x is not None), None)
        if t_and_p is not None and _found(mine.title, keys(t_and_p[0].key, t_and_p[1].key, label.strip())) is not None:
            return None
    return RoundTold(None)


__all__ = ["VERSION", "WORDS_FILE", "CompetitionWords", "Decides", "Division", "NamedTie", "Prize", "RoundTold", "RoundWordsFile", "Stage", "Words",
           "is_tie", "keys",
           "league_itself", "read", "stage_called", "told", "words_file"]
