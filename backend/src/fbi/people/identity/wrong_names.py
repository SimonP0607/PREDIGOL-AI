"""The names a public register gives to a club that is not it (IA-612): ``config/identity/wrong_names.yaml``.

The other names of our clubs (IA-071) come from Reep and Wikidata, which anybody edits. On 27-dic-2026 «Manchester City» was also Enisey, of Russia, and
«Emelec» was Instituto de Córdoba: the search showed them, and a news page that named one had two clubs to choose from. The file has them one by one;
``store`` never stages one of them and hides those a load already brought. How they were found: the names two clubs of two countries share, read by eye."""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Final, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from fbi.people.identity.names import alias_key
from fbi.people.identity.rules import AliasRow

FILE: Final = Path(__file__).resolve().parents[4] / "config" / "identity" / "wrong_names.yaml"


class WrongNamesError(ValueError):
    pass


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, populate_by_name=True)


class WrongName(_Model):
    provider_team_id: int = Field(ge=1)
    club: str = Field(min_length=2, max_length=120)
    register_: Literal["reep", "wikidata"] = Field(alias="register")
    """Who gives it: ``AliasRow.source``."""
    alias: str | None = Field(default=None, min_length=2, max_length=200)
    """None: every name that register gives the club."""
    why: str = Field(min_length=20, max_length=300)
    checked_on: date


class WrongNames(_Model):
    schema_: Literal["wrong-club-names/1"] = Field(alias="schema")
    names: tuple[WrongName, ...]

    @model_validator(mode="after")
    def _coherent(self) -> WrongNames:
        keys = [(n.provider_team_id, n.register_, alias_key(n.alias) if n.alias else None) for n in self.names]
        if len(set(keys)) != len(keys):
            raise ValueError("a name is listed twice")
        return self


def read(path: Path = FILE) -> tuple[WrongName, ...]:
    try:
        return WrongNames.model_validate(yaml.safe_load(path.read_text(encoding="utf-8"))).names
    except (OSError, yaml.YAMLError, ValidationError) as exc:
        raise WrongNamesError(f"{path.name}: {exc}") from exc


@lru_cache(maxsize=1)
def loaded() -> tuple[WrongName, ...]:
    return read()


Keys = frozenset[tuple[int, str, str | None]]
"""Our id of the club, the register, and the key of the name (None: every one)."""


def keys(teams: Mapping[int, int], names: Sequence[WrongName] | None = None) -> Keys:
    """The names of the file by our own ids. ``teams``: the provider's id of a club -> ours."""
    return frozenset((teams[n.provider_team_id], n.register_, alias_key(n.alias) if n.alias else None)
                     for n in (loaded() if names is None else names) if n.provider_team_id in teams)


def is_wrong(entity_type: str, entity_id: int, source: str, key: str, wrong: Keys) -> bool:
    return entity_type == "team" and ((entity_id, source, key) in wrong or (entity_id, source, None) in wrong)


def without(rows: Iterable[AliasRow], wrong: Keys) -> Iterable[AliasRow]:
    """The rows that are not one of them (pure)."""
    return (r for r in rows if not is_wrong(r.entity_type, r.entity_id, r.source, r.alias_key, wrong))


__all__ = ["FILE", "Keys", "WrongName", "WrongNames", "WrongNamesError", "is_wrong", "keys", "loaded", "read", "without"]
