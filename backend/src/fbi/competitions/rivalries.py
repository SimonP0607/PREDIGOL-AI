"""The derbies and the clásicos, by a list a person wrote and not by the city of the two grounds (IA-531; the owner's third axis, «crónicas
profesionales antes de cada partido»: «Clásicos y derbis… Una lista escrita, con fuente», 22-dic-2026).

WHY
---
The packet called «derby» any match between two clubs whose grounds are in the same city. In a week of chronicles (16 to 22-dic-2026) 17
matches had the mark and 14 were of clubs that only share a big city (Enppi - El Geish, Wadi Degla - Ceramica Cleopatra); Real Madrid -
Barcelona, Inter - Juventus or Millonarios - Atlético Nacional, whose cities differ, had none, and a chronicle did not say what any reader
knows. And with no datum to look at, two chronicles called a match a derby out of the model's own memory.

WHAT
----
``config/competitions/rivalries.yaml`` names the matches, with their source (Wikidata, CC0, or a page that lists them), and ``between`` answers
the one two clubs play, or None: an ordinary match. The first entry with both clubs is the match's, so a pair with a name of its own goes
before the entry of several clubs it is also part of.

It is a NAME: what the match is called in Spanish and in English. It is no factor of any model, no reason for a pick and no evidence of how
the match will go (``fbi.ai.prompts``: «a story about a derby… is not a factor and not data»).

Pure: a file of the repository in, words out. No database, no clock, no model.
"""

from __future__ import annotations

import re
import unicodedata
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Any, Final, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

VERSION: Final = "rivalries-v1"
RIVALRIES_FILE: Final = Path(__file__).resolve().parents[3] / "config" / "competitions" / "rivalries.yaml"

Kind = Literal["derby", "classic"]
"""What the match is called in Spanish: «derbi» or «clásico». A name that says neither («el Old Firm», «la batalla de Flandes») is a derby when
the two are neighbours."""
KINDS: Final[tuple[Kind, ...]] = ("derby", "classic")

ARTICLE: Final[dict[str, re.Pattern[str]]] = {"es": re.compile(r"^(?:el|la|un|una|El) "), "en": re.compile(r"^(?:the|a|an) |^[A-Z]")}
"""How a name begins, so that «Es {name}.» and "It is {name}." are sentences: with its article or, a proper name, with a capital."""


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Rivalry(_Model):
    clubs: tuple[int, ...] = Field(min_length=2)
    """The provider's ids: that match, or any two of them."""
    who: str
    """Their names in the database, for a person to read the file by and for ``scripts.rivalries`` to hold to it."""
    kind: Kind
    es: str = Field(min_length=5, max_length=60)
    en: str = Field(min_length=5, max_length=60)
    source: tuple[str, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def _whole(self) -> Rivalry:
        if len(set(self.clubs)) != len(self.clubs) or len(self.names) != len(self.clubs):
            raise ValueError(f"{self.es}: a name for each club, and each club once")
        for lang, text in (("es", self.es), ("en", self.en)):
            if ARTICLE[lang].match(text) is None or text != text.strip() or text.endswith("."):
                raise ValueError(f"{text}: the name with its article, or a proper name")
        said = fold(self.es)
        if ("clasic" in said and self.kind != "classic") or ("derbi" in said and self.kind != "derby"):
            raise ValueError(f"{self.es}: its kind is what its name says")
        return self

    @property
    def names(self) -> tuple[str, ...]:
        return tuple(x.strip() for x in self.who.split(","))

    @property
    def params(self) -> dict[str, str]:
        """What a fact of the reading carries of it (``fbi.api.services.reading.match_kind``)."""
        return {"rivalry": self.kind, "rivalry_es": self.es, "rivalry_en": self.en}


class RivalriesFile(_Model):
    schema_: Literal["rivalries/1"] = Field(alias="schema")
    checked_at: date
    pages: dict[str, str]
    rivalries: tuple[Rivalry, ...]

    @model_validator(mode="after")
    def _once(self) -> RivalriesFile:
        found: set[frozenset[int]] = set()
        for r in self.rivalries:
            if len(r.clubs) == 2:
                pair = frozenset(r.clubs)
                if pair in found or any(pair <= several for several in found if len(several) > 2):
                    raise ValueError(f"{r.who}: named twice, or after an entry of several clubs that has both")
                found.add(pair)
            else:
                found.add(frozenset(r.clubs))
            unknown = [s for s in r.source if re.fullmatch(r"Q\d+", s) is None and s not in self.pages]
            if unknown:
                raise ValueError(f"{r.who}: a source is an item of Wikidata or one of the pages, not {', '.join(unknown)}")
        return self


_PLAIN: Final = str.maketrans("øØłŁđĐðÐ\u0131", "oOlLdDdDi")


def fold(text: str) -> str:
    """Lower case without accents, letter by letter as ``fbi.narrative.job.fold`` does it (a test holds the two together)."""
    return "".join(c for c in unicodedata.normalize("NFKD", text.translate(_PLAIN)) if not unicodedata.combining(c)).lower()


def read(path: Path = RIVALRIES_FILE) -> RivalriesFile:
    return RivalriesFile.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))


@lru_cache(maxsize=1)
def rivalries_file() -> RivalriesFile:
    return read()


@lru_cache(maxsize=1)
def _of_club() -> dict[int, tuple[Rivalry, ...]]:
    out: dict[int, list[Rivalry]] = {}
    for r in rivalries_file().rivalries:
        for club in r.clubs:
            out.setdefault(club, []).append(r)
    return {club: tuple(rs) for club, rs in out.items()}


def between(home: Any, away: Any) -> Rivalry | None:
    """The derby or clásico two clubs play, by the provider's ids: the first entry of the list that has both; None when none has."""
    if not isinstance(home, int) or not isinstance(away, int) or home == away:
        return None
    return next((r for r in _of_club().get(home, ()) if away in r.clubs), None)


def headless(name: str) -> str:
    """A name without its article, as a sentence may write it after another word: «derbi sevillano», "Seville derby". The article of a proper
    name stays («El Clásico», «De Klassieker»)."""
    return re.sub(r"^(?:el|la|un|una|the|an?) ", "", name)


ONE_OF_SEVERAL: Final = re.compile(r"^(?:un|una|an?) ")
"""How the name of one match among several of its kind begins: «un derbi londinense», "a London derby"."""


@lru_cache(maxsize=2)
def proper_names(lang: Literal["es", "en"]) -> tuple[str, ...]:
    """The names of the list that are ONE match's - «el derbi sevillano», "El Clásico", never «un derbi londinense» -, headless and folded, the
    longest first: what a sentence may not call another match."""
    names = (r.es if lang == "es" else r.en for r in rivalries_file().rivalries)
    return tuple(sorted({fold(headless(n)) for n in names if ONE_OF_SEVERAL.match(n) is None}, key=lambda x: (-len(x), x)))


def sources(rivalry: Rivalry) -> tuple[str, ...]:
    """The addresses its name was read at."""
    pages = rivalries_file().pages
    return tuple(pages.get(s, f"https://www.wikidata.org/wiki/{s}") for s in rivalry.source)


__all__ = ["KINDS", "RIVALRIES_FILE", "VERSION", "RivalriesFile", "Rivalry", "between", "fold", "headless", "proper_names", "read",
           "rivalries_file", "sources"]
