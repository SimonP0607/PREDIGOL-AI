"""The address of an image: five forms and no other (SEG-039), and the small one of a crest, which is ours (UX-611).

The provider publishes the address of each crest, flag and photo, and the database keeps it as it came. One that has one of these forms has the same path under ``/media/`` of the
site, and the front door serves those five, the small one, and nothing else (deploy/vps/Caddyfile; a test holds the two together). Any other address is nobody's: it is not asked for."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Final

HOST: Final = "media.api-sports.io"
FLAGS: Final = "flags"
KINDS: Final = ("teams", "leagues", "players", "coachs", FLAGS)
"""As the provider writes them, `coachs` too."""
LISTED: Final = ("leagues", "teams")
"""What a list draws small, next to a name: each has beside it the same picture at that size (``fbi.images.small``), a file of ours that the provider does not have."""
SMALL: Final = ".s.png"
"""How the name of the small one ends: ``football/teams/33.s.png``."""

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


def small_of(name: str) -> str | None:
    """The name of the small one of a crest, or None for what has none: a photo, a flag, and a crest that came as a JPEG."""
    folder, _, file = name.rpartition("/")
    return f"{folder}/{file.removesuffix('.png')}{SMALL}" if folder.removeprefix("football/") in LISTED and file.endswith(".png") else None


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
