"""The address of an image: five forms and no other (SEG-039).

The provider publishes the address of each crest, flag and photo, and the database keeps it as it came. One that has one of these forms has the same path under ``/media/`` of the
site, and the front door serves those five forms only (deploy/vps/Caddyfile; a test holds the two together). Any other address is nobody's: it is not asked for."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Final

HOST: Final = "media.api-sports.io"
FLAGS: Final = "flags"
KINDS: Final = ("teams", "leagues", "players", "coachs", FLAGS)
"""As the provider writes them, `coachs` too."""

_PATH: Final = re.compile(r"football/(teams|leagues|players|coachs)/([1-9][0-9]{0,8})\.png|flags/([a-z]{2}(?:-[a-z]{2,3})?)\.svg")


@dataclass(frozen=True, slots=True, order=True)
class Address:
    kind: str
    key: str

    @property
    def path(self) -> str:
        """The path at the provider and under ``/media/``."""
        return f"{FLAGS}/{self.key}.svg" if self.kind == FLAGS else f"football/{self.kind}/{self.key}.png"

    @property
    def source(self) -> str:
        return f"https://{HOST}/{self.path}"


def of_path(path: str) -> Address | None:
    found = _PATH.fullmatch(path)
    if found is None:
        return None
    kind, number, country = found.groups()
    return Address(kind, number) if kind else Address(FLAGS, country)


def parse(url: str | None) -> Address | None:
    """The image that an address of the database names, or None when it is not one of the five forms."""
    prefix = f"https://{HOST}/"
    return of_path(url[len(prefix):]) if url and url.startswith(prefix) else None
