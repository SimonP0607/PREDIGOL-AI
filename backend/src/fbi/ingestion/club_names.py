"""The clubs the provider names wrongly (IA-498).

WHY
---
On 22-dic-2026 the review of the reserve sides (Plan Maestro, first axis, 4.1) found «East Bengal II» in the Indian Super League: the provider
files the first team's matches there under the id of its second team, so a reader saw the champion of India named as its reserve side, and what
is searched about it was searched under that name. And it calls Boca Juniors de Cali, a finalist of Colombia's second division, «Popayan»:
another club's name.

WHAT
----
``config/api_football/club_names.yaml`` - one line per club, with what the provider says, the right name, the page that says it and the day it was
read. ``corrected`` answers the right name only while the provider writes exactly the wrong one that was read: a name it changes later is its
own, and is kept. The two places that write ``core.teams.name`` ask it (``fixtures.FixtureRepository.ensure_teams`` and
``identity.apply_teams``), so every reader - the page, the chronicle, the searches - has one name. Nothing else of the club changes: its id, its
matches and its table are the provider's.

IA-509: the same day the 1,764 names of the 104 leagues were read one by one, and 31 clubs had one they no longer play under («SHANGHAI SIPG»,
«Future FC», «York United»). Half of them were out of season, in no calendar that is read until spring: ``apply`` writes the right name on the
clubs stored with the wrong one, once a day, with the catalogue (``catalogue_refresh``).

IA-510: that reading missed some, in Colombia too - «Depor FC» is Atlético FC, of Cali, and «Ind. Yumbo» is Independiente Valle del Cauca since
July -, so the names were read again, this time against each league's own list: 43 more, 14 of them with a name that is not today's and the rest
cut short or typed wrongly («Vasco DA Gama», «Argentinos JRS», «Accrington ST»). Two things read a name's ending and keep doing it: « W» marks a
women's side (IA-360; ``fbi.ai.packet.MENS_SIDE`` ties the ones whose men's side is called otherwise) and a second team with a name of its own is
in ``fbi.competitions.reserves``.

IA-516 (23-dic-2026, asked by UX): Colombia's clubs were written without their accents, as the provider sends them - «America de Cali»,
«Atletico Nacional», «Independiente Medellin» -, the first thing a Colombian reader sees. Nine more lines, read in the league's own press.

IA-609 (27-dic-2026, asked by UX): and those of Spain, Portugal and the rest of Latin America - «Penarol», «U. Catolica», «U.N.A.M. - Pumas» -, read
name by name in each league's list: 150 more lines. Whatever compares names does it without accents, and knows each club by its other names too
(``core.entity_aliases_live``), so none of them stops being found in the news nor on the exchanges (``test_club_names_ia609.py``).

IA-614 (28-dic-2026): the 595 clubs of the 43 leagues that came in the day before, against each league's own list: 56 more lines. «Home United» is
Lion City Sailors since 2020 and «Pusamania Borneo», Borneo FC Samarinda; «Imigresen» was told by its matches, the ones the league files as Star City
FC's; and the match of Borneo with Madura on 28 December was the only one of our calendar that none of the three exchanges could place.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Any, Final, Literal

import psycopg
import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

FILE: Final = Path(__file__).resolve().parents[3] / "config" / "api_football" / "club_names.yaml"


class ClubNamesError(ValueError):
    pass


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, populate_by_name=True)


class ClubName(_Model):
    provider_team_id: int = Field(ge=1)
    provider_says: str = Field(min_length=2, max_length=120)
    name: str = Field(min_length=2, max_length=120)
    earlier: tuple[str, ...] = ()
    """IA-516: names this file gave the club before (a line whose ``name`` was corrected again): ``apply`` writes today's on a club
    stored with one of them. The provider never wrote them, so ``corrected`` does not read them."""
    why: str = Field(min_length=20, max_length=400)
    source: str = Field(pattern=r"^https://[^\s]+$", max_length=300)
    checked_on: date

    @model_validator(mode="after")
    def _coherent(self) -> ClubName:
        if self.name == self.provider_says:
            raise ValueError(f"{self.provider_team_id}: the corrected name is the provider's")
        if self.name in self.earlier or self.provider_says in self.earlier:
            raise ValueError(f"{self.provider_team_id}: an earlier name is today's or the provider's")
        return self


class ClubNames(_Model):
    schema_: Literal["provider-club-names/1"] = Field(alias="schema")
    names: tuple[ClubName, ...]

    @model_validator(mode="after")
    def _coherent(self) -> ClubNames:
        ids = [n.provider_team_id for n in self.names]
        if len(set(ids)) != len(ids):
            raise ValueError("a club is listed twice")
        return self


def read(path: Path = FILE) -> dict[int, ClubName]:
    try:
        found = ClubNames.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
    except (OSError, yaml.YAMLError, ValidationError) as exc:
        raise ClubNamesError(f"{path.name}: {exc}") from exc
    return {n.provider_team_id: n for n in found.names}


@lru_cache(maxsize=1)
def loaded() -> Mapping[int, ClubName]:
    return read()


def corrected(provider_team_id: int, name: str, *, base: Mapping[int, ClubName] | None = None) -> str:
    """The club's right name when the provider writes the wrong one that was read; otherwise the provider's (pure)."""
    known = (loaded() if base is None else base).get(provider_team_id)
    return known.name if known is not None and known.provider_says == name else name


def apply(conn: psycopg.Connection[Any], *, base: Mapping[int, ClubName] | None = None) -> int:
    """Write the right name on every club stored with the wrong one that was read; how many it wrote. The caller commits."""
    written = 0
    for club in (loaded() if base is None else base).values():
        # IA-516: … and on a club stored with a name this file gave it before (``earlier``)
        written += conn.execute("UPDATE core.teams SET name = %s, updated_at = now() WHERE provider_team_id = %s AND name = ANY(%s)",
                                (club.name, club.provider_team_id, [club.provider_says, *club.earlier])).rowcount
    return written


__all__ = ["FILE", "ClubName", "ClubNames", "ClubNamesError", "apply", "corrected", "loaded", "read"]
