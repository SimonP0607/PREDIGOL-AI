"""The table manifest of ``deploy/vps/db/grants.sql`` (SEG-008, H-BD-05), read the way the file's own block reads it.

Each line between ``-- manifest:begin`` and ``-- manifest:end`` is ``'schema.relation  class  worker  api',``: the class of the relation
and the letters of what the worker and the API may do with it (a INSERT, r SELECT, w UPDATE, d DELETE; ``-`` nothing). The unit tests
check the lines themselves; ``tests/integration/test_db_roles.py`` checks them against the migrated database.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

GRANTS = Path(__file__).resolve().parents[1] / "deploy" / "vps" / "db" / "grants.sql"
CLASSES = ("futbol", "interno", "auditoria", "usuario", "cliente", "credencial", "sistema")
ROLES = ("predigol_worker", "predigol_api")
LETTERS = {"a": "INSERT", "r": "SELECT", "w": "UPDATE", "d": "DELETE"}
LINE = re.compile(r"^\s*'(?P<body>[^']*)',?\s*$")
PERSONAL = re.compile(
    r"^([a-z_]*user_id|email|[a-z_]+_email|ip|user_agent|phone[a-z0-9_]*|payer_name|first_name|last_name|display_name)$")
"""A column that holds an account's id or a person's data: its table must be classed usuario, cliente or credencial."""
PERSONAL_CLASSES = frozenset({"usuario", "cliente", "credencial"})


@dataclass(frozen=True, slots=True)
class Line:
    relation: str
    klass: str
    worker: str
    api: str

    def letters(self, role: str) -> str:
        return {"predigol_worker": self.worker, "predigol_api": self.api}[role]

    def may(self, role: str, privilege: str) -> bool:
        """Whether the line gives ``role`` the privilege (INSERT, SELECT, UPDATE, DELETE)."""
        return any(LETTERS[letter] == privilege for letter in self.letters(role) if letter in LETTERS)

    def suggestion(self) -> str:
        return f"'{self.relation}  {self.klass}  {self.worker}  {self.api}',"


def raw_lines(text: str | None = None) -> list[str]:
    """The text of each line of the manifest, as written (without the quotes and the comma)."""
    source = GRANTS.read_text(encoding="utf-8") if text is None else text
    block = source.split("-- manifest:begin", 1)[1].split("-- manifest:end", 1)[0]
    found: list[str] = []
    for line in block.splitlines():
        if not line.strip() or line.strip().startswith("--"):
            continue
        match = LINE.match(line)
        if match is None:
            raise ValueError(f"not a manifest line: {line!r}")
        found.append(match["body"])
    return found


def lines(text: str | None = None) -> list[Line]:
    out: list[Line] = []
    for body in raw_lines(text):
        fields = body.split()
        if len(fields) != 4:
            raise ValueError(f"a manifest line has four fields: {body!r}")
        out.append(Line(*fields))
    return out


def by_relation(text: str | None = None) -> dict[str, Line]:
    return {line.relation: line for line in lines(text)}
