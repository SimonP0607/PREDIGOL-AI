"""How far from home a side plays a match (IA-524, ``trips-v1``; the owner's second axis, 5.2: «Viajes y congestión del calendario cuando
existan datos»; the stadiums' coordinates, from Wikidata - CC0 -, on the owner's yes of 23-dic-2026).

WHAT IS SAID AND WHAT IS NOT
----------------------------
The distance in a straight line between the ground where a club plays its home matches and the ground of the match. Not a journey: where
the squad slept, whether it flew and how long it took are not known and never said. A fact of geography; whether it tells anything of a
result is measured apart (``fbi.research.context_ab``), and no forecast reads it.

A STADIUM IS WHAT THE PAYLOAD SAYS, NEVER THE ID ALONE
------------------------------------------------------
On 23-dic-2026 the last home matches of Dinamo Zagreb pointed at the Khalifa International Stadium of Qatar while their payload named the
«Stadion Maksimir» of Zagreb: a 4,000 km trip for every visitor of that league. So the ground of an id counts only when the match's own
payload names it or its city (``Ground.named``: as our table, Wikidata and the payloads of its own clubs call them, «Lisbon» and
«Lisboa»). When it does not, the match was at the club's own ground if the payload names THAT one (``Home.at``), and else at a place we do
not know.

WHERE A CLUB'S HOME IS (``base_of``)
------------------------------------
Where it PLAYED at home in the year before the match: a club that has been moved (Kharkiv at Zhytomyr, 542 km from the ground the provider
still calls its own) plays at home where it has moved to. The ground of most of its home matches, with at least ``MIN_HOMES`` of them; with
fewer, the ground the provider gives the club. Either way at least half of the home matches whose payload says where they were have to be
there. Else no home is known, and nothing is told.

THE GROUND OF THE MATCH, AND WHOSE TRIP IT IS (``trips``)
---------------------------------------------------------
The one its payload names. When the payload names none - most league matches of the next weeks -, or only a place the home side's home is
known by, it is the home side's home; a match that names no place and is not of a domestic league (a cup's single match, a friendly in a
training camp) has no ground until it does (``assumed``). A match that is not neutral has one trip, the visitor's, and only when it is
played at the home side's home (``AT_HOME_KM``): anywhere else the data contradict each other, or the home side has just moved. At a
neutral ground (``core.fixture_venue_class``: only on positive evidence) each side has its own. Clubs only: a national side has no ground
to leave from.

Pure, but for ``grounds`` and ``load``, which read ``core.venue_geo_live``, ``core.venues``, ``core.teams`` and ``core.fixtures`` through
``core.fixture_venue_resolved``. No request, no forecast.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Final

import psycopg
from psycopg.rows import dict_row

from fbi.core.places import cities_agree, place_key, same_place, split_place
from fbi.venues.rules import km_between

VERSION: Final = "trips-v1"
HOME_WINDOW: Final = timedelta(days=365)
MIN_HOMES: Final = 3
AREA_KM: Final = 50.0
"""Two grounds this close are one home: a club that plays a cup tie at the big stadium of its own city has not moved."""
AT_HOME_KM: Final = 100.0
"""A match that is not neutral is the visitor's trip only when its ground is this close to the home side's home."""


@dataclass(frozen=True, slots=True)
class Ground:
    """A stadium of ours with its coordinates, and every name it and its city go by."""

    id: int
    latitude: float
    longitude: float
    names: tuple[str, ...]
    cities: tuple[str, ...]

    def km(self, other: Ground) -> float:
        return km_between((self.latitude, self.longitude), (other.latitude, other.longitude))

    def named(self, name: str | None, city: str | None) -> bool:
        """Whether a payload that says ``name`` and ``city`` means this ground, or another one of its city."""
        said, where = split_place(name, city)
        return any(same_place(said, n) for n in self.names) or any(cities_agree(where, c) for c in self.cities)


@dataclass(frozen=True, slots=True)
class Home:
    """Where a match was played: what its payload says, and the ground its id (or its inferred link) points at when it has coordinates."""

    name: str | None
    city: str | None
    ground: Ground | None = None

    @property
    def says(self) -> bool:
        """Whether the payload names a place at all."""
        return any(split_place(self.name, self.city))

    def at(self, own: Ground | None = None) -> Ground | None:
        """The ground: the id's when the payload agrees with it, else the club's ``own`` when it is the one the payload names (module)."""
        for ground in (self.ground, own):
            if ground is not None and self.says and ground.named(self.name, self.city):
                return ground
        return None


@dataclass(frozen=True, slots=True)
class Base:
    """A club's home: its ground, and what the payloads called the places its home matches there were at."""

    ground: Ground
    names: frozenset[str] = field(default_factory=frozenset)
    cities: frozenset[str] = field(default_factory=frozenset)

    def knows(self, name: str | None, city: str | None) -> bool:
        """Whether a payload names this home: the ground, its city, or a place its own home matches were said to be at."""
        said, where = split_place(name, city)
        return self.ground.named(name, city) or place_key(said) in self.names or place_key(where) in self.cities


def base_of(homes: Sequence[Home], own: Ground | None) -> Base | None:
    """A club's home at a moment: ``homes``, its home matches of the year before (``HOME_WINDOW``); ``own``, the ground the provider gives
    the club. None when neither says it (module). Pure."""
    told = [(h, h.at(own)) for h in homes if h.says]
    located = [g for _h, g in told if g is not None]
    if len(located) >= MIN_HOMES:
        # most matches in its area, then most at the ground itself; a tie, the lowest id: the same answer every time
        best = max({g.id: g for g in located}.values(),
                   key=lambda g: (sum(g.km(x) <= AREA_KM for x in located), sum(x.id == g.id for x in located), -g.id))
    elif own is not None:
        best = own
    else:
        return None
    here = [split_place(h.name, h.city) for h, g in told if g is not None and g.km(best) <= AREA_KM]
    base = Base(best, _keys(n for n, _c in here), _keys(c for _n, c in here))
    at_home = sum(1 for h, g in told if (g.km(best) <= AREA_KM if g is not None else base.knows(h.name, h.city)))
    return base if 2 * at_home >= len(told) else None


def _keys(names: Iterable[str | None]) -> frozenset[str]:
    return frozenset(k for n in names if (k := place_key(n)))


@dataclass(frozen=True, slots=True)
class Trip:
    """A side's distance from its home to the ground of a match."""

    km: float
    home: int
    """The ground it leaves from (``core.venues.id``)."""
    ground: int
    neutral: bool

    def as_dict(self) -> dict[str, Any]:
        return {"km": round(self.km), "home": self.home, "ground": self.ground, "neutral": self.neutral}


def trips(match: Home, home: Base | None, away: Base | None, *, neutral: bool, assumed: bool = False) -> dict[str, Trip]:
    """Whose trip the match is and how far (module), by side; empty when nothing of it is known for sure. ``assumed``: a match whose payload
    names no place is at the home side's home (a domestic league's). Pure."""
    ground = match.at()
    if ground is None and home is not None and not neutral and (home.knows(match.name, match.city) if match.says else assumed):
        ground = home.ground
    if ground is None:
        return {}
    if neutral:
        return {side: Trip(b.ground.km(ground), b.ground.id, ground.id, True) for side, b in (("home", home), ("away", away)) if b is not None}
    if home is None or away is None or home.ground.km(ground) > AT_HOME_KM:
        return {}
    return {"away": Trip(away.ground.km(ground), away.ground.id, ground.id, False)}


# ── the database side ───────────────────────────────────────────────────────────────────────────────

GROUNDS_SQL: Final = """
SELECT g.venue_id, v.name, v.city, g.latitude, g.longitude, g.evidence->'wikidata_names' AS wd_names,
       g.evidence->'wikidata_places' AS wd_places, g.evidence->'called' AS called
  FROM core.venue_geo_live g JOIN core.venues v ON v.id = g.venue_id WHERE g.latitude IS NOT NULL
"""
"""Every ground with coordinates: a few thousand rows, read once a run (``grounds``)."""
_NEUTRAL: Final = "EXISTS (SELECT 1 FROM core.fixture_venue_class k WHERE k.fixture_id = f.id AND k.neutral)"
HOMES_SQL: Final = f"""
SELECT f.id AS fixture_id, f.home_team_id, f.kickoff_at, f.venue_name, f.venue_city, r.venue_id
  FROM core.fixtures f
  JOIN core.fixture_venue_resolved r ON r.fixture_id = f.id
 WHERE f.home_team_id = ANY(%(teams)s) AND f.kickoff_at >= %(since)s AND f.kickoff_at < %(until)s
   AND f.status_group = 'finished' AND NOT f.is_neutral AND NOT {_NEUTRAL}
 ORDER BY f.kickoff_at, f.id
"""
"""The home matches of some clubs, with the ground each points at. A match at a neutral ground is nobody's home."""
MATCH_SQL: Final = f"""
SELECT f.id AS fixture_id, f.home_team_id, f.away_team_id, f.kickoff_at, f.venue_name, f.venue_city, r.venue_id,
       (c.competition_type = 'domestic_league') IS TRUE AS league, (f.is_neutral OR c.neutral_venue OR {_NEUTRAL}) IS TRUE AS neutral
  FROM core.fixtures f
  JOIN core.competition_seasons s ON s.id = f.competition_season_id
  JOIN core.competitions c ON c.id = s.competition_id
  JOIN core.fixture_venue_resolved r ON r.fixture_id = f.id
 WHERE f.id = ANY(%(fixtures)s)
"""
OWN_SQL: Final = """
SELECT t.id, t.venue_id, COALESCE(k.is_national, t.is_national, false) AS national
  FROM core.teams t LEFT JOIN core.team_kind k ON k.team_id = t.id WHERE t.id = ANY(%(teams)s)
"""


def ground_of(row: Mapping[str, Any]) -> Ground:
    """A ground of ``GROUNDS_SQL``, with the names and cities Wikidata and the payloads of its own clubs give it (the evidence of its load)
    and our table's, when either agrees with them - the provider files PSV's ground as the «Johan Cruijff ArenA» of Amsterdam. Pure."""
    called = [split_place(n, c) for n, c in row["called"] or []]
    names = dict.fromkeys(n for n in (*(row["wd_names"] or []), *(n for n, _c in called)) if n)
    cities = dict.fromkeys(c for c in (*(row["wd_places"] or []), *(c for _n, c in called)) if c)
    name, city = split_place(row["name"], row["city"])
    if any(same_place(name, n) for n in names) or any(cities_agree(city, c) for c in cities):
        names |= {name: None} if name else {}
        cities |= {city: None} if city else {}
    return Ground(int(row["venue_id"]), float(row["latitude"]), float(row["longitude"]), tuple(names), tuple(cities))


def grounds(conn: psycopg.Connection[Any]) -> dict[int, Ground]:
    """Every ground of ours with coordinates, by its id."""
    with conn.cursor(row_factory=dict_row) as cur:
        return {int(r["venue_id"]): ground_of(r) for r in cur.execute(GROUNDS_SQL).fetchall()}


def home_of(row: Mapping[str, Any], known: Mapping[int, Ground]) -> Home:
    return Home(row["venue_name"], row["venue_city"], known.get(int(row["venue_id"] or 0)))


def load(conn: psycopg.Connection[Any], fixture_id: int, at: datetime, known: Mapping[int, Ground]) -> dict[str, Trip]:
    """The trips of one match as known at ``at``, by side; empty for a match of national sides and when nothing is known for sure.
    ``known``: every ground (``grounds``), read once by the caller."""
    with conn.cursor(row_factory=dict_row) as cur:
        match = cur.execute(MATCH_SQL, {"fixtures": [fixture_id]}).fetchone()
        if match is None:
            return {}
        home, away = int(match["home_team_id"]), int(match["away_team_id"])
        own = {int(r["id"]): r for r in cur.execute(OWN_SQL, {"teams": [home, away]}).fetchall()}
        if any(r["national"] for r in own.values()):
            return {}
        rows = cur.execute(HOMES_SQL, {"teams": [home, away], "since": match["kickoff_at"] - HOME_WINDOW,
                                       "until": min(match["kickoff_at"], at)}).fetchall()
    homes: dict[int, list[Home]] = {home: [], away: []}
    for r in rows:
        homes[int(r["home_team_id"])].append(home_of(r, known))
    bases = [base_of(homes[t], known.get(int(own[t]["venue_id"] or 0))) for t in (home, away)]
    return trips(home_of(match, known), bases[0], bases[1], neutral=match["neutral"], assumed=match["league"])


__all__ = ["AREA_KM", "AT_HOME_KM", "GROUNDS_SQL", "HOMES_SQL", "HOME_WINDOW", "MATCH_SQL", "MIN_HOMES", "OWN_SQL", "VERSION", "Base", "Ground",
           "Home", "Trip", "base_of", "ground_of", "grounds", "home_of", "load", "trips"]
