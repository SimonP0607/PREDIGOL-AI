"""The provider's list of who misses a match, as every page tells it (IA-647): each man as what is known of him by now (``fbi.ai.absence_word``), the same answer
its chronicle and its picks are written from. The «Bajas» of a match and the reader's own players read it here; nobody shows the list as it came."""

from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping, Sequence
from datetime import UTC, date, datetime, time
from typing import Any, Final

from fbi.ai import absence_word, news_certainty
from fbi.api.cache import shared
from fbi.api.repositories import Conn, Row, fetch_value
from fbi.core.clock import now

KEPT_SECONDS: Final = 3600.0
"""The record of the list is of the matches played before today: it does not change until tomorrow."""


@shared(KEPT_SECONDS)
def list_fails(conn: Conn, season_id: int, day: date) -> frozenset[absence_word.Kind]:
    """What the list fails in, in a season of a competition, as of a day (``absence_word.record``)."""
    return absence_word.record(conn, season_id, at=datetime.combine(day, time(), tzinfo=UTC))


def as_known(conn: Conn, fixture_id: int, rows: Sequence[Row], *, over: bool = False, at: datetime | None = None) -> list[Row]:
    """The rows of the list of a match (``provider_player_id``, ``player``, ``side``, ``type``, ``reason``), without who plays it and each with the type to tell.
    ``over``: it has been played, and only the official squad says anything else than the list."""
    if not rows:
        return []
    moment = at or now()
    season = None if over else fetch_value(conn, "SELECT competition_season_id FROM core.fixtures WHERE id = %(f)s", {"f": fixture_id})
    failed = frozenset[absence_word.Kind]() if season is None else list_fails(conn, int(season), moment.astimezone(UTC).date())
    known = absence_word.known_of(conn, fixture_id, at=moment, failed=failed)
    return [{**r, "type": told} for r, told, _ in absence_word.read(rows, known, over=over)]


def of_the_news(conn: Conn, ids: Collection[int], evidence: Iterable[Mapping[str, Any]], certainty: Any) -> list[dict[str, Any]]:
    """What the pieces of news a chronicle cites say of who plays, each with its man, his side and whether the chronicle told it as confirmed (``firm``; IA-718). ``evidence`` and
    ``certainty``: those blocks of the packet it was written from. What a piece is held to be now is another thing: the official line-ups answer it."""
    sure = {int(e["id"]) for e in evidence if news_certainty.told(e, certainty) == "CONFIRMED"}
    return [{**told, "firm": int(told["id"]) in sure} for told in absence_word.cited(conn, ids)]
