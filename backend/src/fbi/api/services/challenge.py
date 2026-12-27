"""El reto del día (UX-526) for one reader: the clues that are open, what they tried and, once it ended, who he was.

What is closed never leaves the server: the clubs still to open, the country before the first miss and the player before the end. A try is
judged here. Another man of the same name and country is as good as him: the reader said the name.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Final

from fbi.api.contracts.challenge import (
    Challenge,
    ChallengeClub,
    ChallengeGuess,
    ChallengeMiss,
    ChallengeName,
    ChallengeOpens,
    ChallengePlayer,
    ChallengeRecord,
    ChallengeState,
    ChallengeStop,
)
from fbi.api.envelope import DataStatus, Envelope, ok, unavailable
from fbi.api.problem import ApiError
from fbi.api.repositories import Conn, Row, fetch_all, fetch_one
from fbi.api.repositories import search_v2 as search
from fbi.api.services import challenge_choice as choice
from fbi.customer import challenge as store
from fbi.customer.db import CustomerError
from fbi.statmath.player_path import (
    TRIES,
    Stop,
    age_on,
    country_open,
    same_name,
    spoken_name,
    stops_open,
)

NAMES_SHOWN: Final = 8

MEN_SQL: Final = "SELECT p.id, p.name, p.firstname, p.nationality, p.photo_url FROM core.players p WHERE p.id = ANY(%(ids)s)"
CLUBS_SQL: Final = "SELECT t.id, t.name, t.logo_url FROM core.teams t WHERE t.id = ANY(%(ids)s)"

NAMES_SQL: Final = """
WITH words AS (
    SELECT to_tsquery('simple', string_agg(quote_literal(w) || ':*', ' & ')) AS tq
      FROM regexp_split_to_table(%(key)s, ' ') AS w WHERE w <> ''
), hits AS (
    SELECT e.entity_id, e.popularity, e.alias_rank, 1.0::real AS closeness
      FROM core.search_entries e WHERE e.kind = 'player' AND e.name_key LIKE %(prefix)s
    UNION ALL
    SELECT e.entity_id, e.popularity, e.alias_rank, 0.95::real
      FROM core.search_entries e, words WHERE %(words)s AND e.kind = 'player' AND to_tsvector('simple'::regconfig, e.name_key) @@ words.tq
    UNION ALL
    SELECT e.entity_id, e.popularity, e.alias_rank, 0.8::real * public.word_similarity(%(key)s, e.name_key)
      FROM core.search_entries e WHERE %(trigrams)s AND e.kind = 'player' AND e.name_key OPERATOR(public.%%>) %(key)s
), best AS (
    SELECT entity_id, max(closeness - 0.02 * alias_rank + 0.35 * least(1.0, ln(1 + popularity) / ln(101.0))) AS rank
      FROM hits GROUP BY entity_id ORDER BY rank DESC, entity_id LIMIT %(limit)s
)
SELECT p.id, p.name, p.firstname, p.nationality, extract(year FROM p.birth_date)::int AS born
  FROM best JOIN core.players p ON p.id = best.entity_id
 ORDER BY best.rank DESC, p.id
"""
"""The players whose name goes with what is typed, as ``fbi.api.repositories.search_v2`` finds them: it begins so, each word begins one of its
words, or it is close; the ones whose club plays the most followed matches first."""


def _spoken(row: Row) -> str:
    return spoken_name(str(row["name"]), row["firstname"])


def _state(play: store.Play) -> ChallengeState:
    return "solved" if play.solved else "lost" if play.finished else "open"


def _stops(conn: Conn, stops: tuple[Stop, ...], open_now: int) -> list[ChallengeStop]:
    ids = [s.team_id for s in stops[:open_now] if s.team_id is not None]
    held = {int(r["id"]): r for r in fetch_all(conn, CLUBS_SQL, {"ids": ids})} if ids else {}
    out = []
    for place, stop in enumerate(stops):
        if place < open_now:
            club = held.get(stop.team_id) if stop.team_id is not None else None
            out.append(ChallengeStop(since=stop.since, opens=None, club=ChallengeClub(
                id=None if club is None else int(club["id"]), name=stop.name if club is None else club["name"],
                logo_url=None if club is None else club["logo_url"])))
        else:
            opens: ChallengeOpens = "last" if place == len(stops) - 1 else "miss"
            out.append(ChallengeStop(since=stop.since, club=None, opens=opens))
    return out


def _record(record: store.Record) -> ChallengeRecord:
    return ChallengeRecord(streak=record.streak, played=record.played, solved=record.solved,
                           mean_tries=round(record.tries / record.solved, 1) if record.solved else None)


def _told(conn: Conn, hidden: store.Hidden, play: store.Play, record: store.Record) -> Challenge:
    state = _state(play)
    over = state != "open"
    said = {int(r["id"]): r for r in fetch_all(conn, MEN_SQL, {"ids": [*play.tried, *([hidden.player_id] if over else [])]})}
    missed = play.tried[:-1] if play.solved else play.tried
    him = said.get(hidden.player_id)
    return Challenge(
        number=hidden.number, day=hidden.day, next_at=store.ends_at(hidden.day), tries=TRIES, tries_used=len(play.tried), state=state,
        position=hidden.position, age=age_on(hidden.born, hidden.day), country=hidden.country if over or country_open(play.misses) else None,
        stops=_stops(conn, hidden.stops, len(hidden.stops) if over else stops_open(len(hidden.stops), play.misses)),
        missed=[ChallengeMiss(id=i, name=_spoken(said[i])) for i in missed if i in said],
        answer=ChallengePlayer(id=hidden.player_id, name=hidden.name, country=hidden.country, photo_url=him["photo_url"] if him else None)
        if over else None,
        record=_record(record))


def of_reader(conn: Conn, user_id: int, at: datetime) -> Envelope[Challenge | None]:
    """Today's challenge as this reader has it; ``empty`` on a day nobody could be hidden."""
    day = store.day_of(at)
    hidden = choice.of_day(conn, day)
    if hidden is None:
        return unavailable(None, "There is no challenge today.", status=DataStatus.EMPTY)
    return ok(_told(conn, hidden, store.play_of(conn, user_id, day), store.record_of(conn, user_id, day)))


def _is_him(conn: Conn, hidden: store.Hidden, player_id: int) -> bool:
    row = fetch_one(conn, "SELECT p.name, p.firstname, p.nationality FROM core.players p WHERE p.id = %(id)s", {"id": player_id})
    if row is None:
        raise ApiError(404, "player_not_found", "no such player")
    return player_id == hidden.player_id or (row["nationality"] == hidden.country and same_name(_spoken(row), hidden.name))


def guess(conn: Conn, user_id: int, said: ChallengeGuess, at: datetime) -> Envelope[Challenge | None]:
    """One try of today's. 409 ``challenge_over`` for the game of another day, ``challenge_finished`` for one that ended."""
    day = store.day_of(at)
    hidden = choice.of_day(conn, day) if said.day == day else None
    if hidden is None:
        raise ApiError(409, "challenge_over", "that game is not today's")
    right = _is_him(conn, hidden, said.player_id)
    try:
        play = store.guess(user_id, day, said.player_id, right=right, at=at)
    except CustomerError as exc:
        raise ApiError(exc.status, exc.code, str(exc)) from exc
    return ok(_told(conn, hidden, play, store.record_of(conn, user_id, day)))


def names(conn: Conn, q: str) -> Envelope[list[ChallengeName]]:
    """The players to say for what is typed, the most followed first."""
    state, key = search.index_state(conn), search.search_key(conn, q.strip())
    if not key or state is None or not state["populated"]:
        return ok([])
    words, trigrams = search.passes_for(key)
    conn.execute("SELECT set_config('pg_trgm.word_similarity_threshold', %s, true)", (str(search.TRIGRAM_THRESHOLD),))
    params: dict[str, Any] = {"key": key, "prefix": search.like_prefix(key), "words": words, "trigrams": trigrams, "limit": NAMES_SHOWN}
    return ok([ChallengeName(id=int(r["id"]), name=_spoken(r), country=r["nationality"], born=r["born"]) for r in fetch_all(conn, NAMES_SQL, params)])


__all__ = ["guess", "names", "of_reader"]
