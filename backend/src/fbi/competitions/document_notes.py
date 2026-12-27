"""IA-592 (UX, 23-dic-2026): the title of a document PrediGol read, for a reader in Spanish.

A document keeps the title it has in its own language, and beside it whoever read it wrote what it is, in English and in parentheses: «天皇杯 JFA … 大会要項
(competition outline)». The page «Formato» showed 112 of those to a reader in Colombia. ``title_es`` puts the note in Spanish
(``config/competitions/document_notes.yaml``) and a date written in English as well, and leaves the title itself alone. Pure: a file of the repository in, a
text out."""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path
from typing import Final, Literal

import yaml
from pydantic import BaseModel, ConfigDict

NOTES_FILE: Final = Path(__file__).resolve().parents[3] / "config" / "competitions" / "document_notes.yaml"
NOTE: Final = re.compile(r"\(([^()]*)\)")
_MONTHS: Final = {"January": "enero", "February": "febrero", "March": "marzo", "April": "abril", "May": "mayo", "June": "junio", "July": "julio", "August": "agosto",
                  "September": "septiembre", "October": "octubre", "November": "noviembre", "December": "diciembre"}
_LEAD: Final = {"as at ": "al ", "file of ": "archivo del ", "": ""}
_DATE: Final = re.compile(rf", (as at |file of |)(\d{{1,2}}) ({'|'.join(_MONTHS)}) (\d{{4}})$")
"""A date PrediGol wrote after the title: «…, 22 June 2026», «…, file of 18 December 2026»."""


class NotesFile(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    version: Literal["document-notes/1"]
    notes: dict[str, str]
    kept: tuple[str, ...] = ()


@lru_cache(maxsize=1)
def notes_file() -> NotesFile:
    return NotesFile.model_validate(yaml.safe_load(NOTES_FILE.read_text(encoding="utf-8")))


def title_es(title: str) -> str:
    """The title with its note, and the date written after it, in Spanish. A note that is not in the file stays as it is."""
    notes = notes_file().notes
    said = NOTE.sub(lambda m: f"({notes.get(m.group(1), m.group(1))})", title)
    return _DATE.sub(lambda m: f", {_LEAD[m.group(1)]}{m.group(2)} de {_MONTHS[m.group(3)]} de {m.group(4)}", said)


__all__ = ["NOTE", "NOTES_FILE", "NotesFile", "notes_file", "title_es"]
