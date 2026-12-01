"""Cuts of the statistics by context, and a player's rates (plan RP-6.3, finding H32): ``stats-cuts-v2``.

The documents of the nightly pass already hold, for every team, a body per scope (the season and the last 5, 10 and 20) and per context
(``all``, ``home``, ``away``), the goals of each half, and for every player his minutes, starts and rates per 90. This module reads those
SAME documents (through ``fbi.stats.reading``: nothing is recomputed) and arranges them as cuts, each with its own sample:

* **venue**: the team at home and the team away, each a cut of its own document with its own sample and its own trend facts
  (``fbi.stats.facts``, so the league's reference and the interval travel with them);
* **halves**: the goals for and against of the first and the second half per match, over the matches that have both halves;
* **rival strength** (v2): the matches of the document's own ``series`` - the SAME matches its sample is made of - split by the third of the
  league the rival stood in at the date of each match, with the goals, the points and the expected goals per match of each third. How strong a
  rival was is not in the document: it is the stored Elo (``fbi.stats.rival_strength``), read as known at the same cut-off. A match whose
  rival cannot be placed is left out of the thirds and counted with its reason; a third with no match has no figures;
* **player**: minutes, appearances, starts, the share of appearances he started, and every rate per 90 with the minutes behind it.

A cut under the minimum sample is marked ``insuficiente`` and keeps its figures (a reader can see how little there is); it is never filled in
and never dropped silently. A player's cut is DESCRIPTIVE: it carries no forecast, and nothing here is public. Without the strength of the
league (a caller that only has the documents) the cut by rival strength still says ``not_in_documents`` rather than inventing it.

It writes nothing and decides nothing.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Final, TypeGuard

import psycopg

from fbi.statmath import formulas as fx
from fbi.stats import facts, reading, rival_strength, team
from fbi.stats.reading import Document
from fbi.stats.rival_strength import LeagueStrength

VERSION: Final = "stats-cuts-v2"

VENUES: Final = ("home", "away")
MIN_MATCHES: Final = team.MIN_MATCHES
"""The sample a team cut is read on: the one the statistics pages use. A halves cut counts the matches that have both halves."""
MIN_MINUTES: Final = 450
"""Five full matches: under it a player's rates per 90 are marked ``insuficiente`` (the pages' own ``min_nineties`` is 5 nineties for a percentile)."""
NOT_IN_DOCUMENTS: Final = "not_in_documents"
INSUFFICIENT: Final = "insuficiente"
OK: Final = "ok"
NO_SERIES: Final = "sin_serie"
NO_MATCHES: Final = "sin_partidos"
UNREADABLE: Final = "partido_ilegible"
"""A point of the series that does not say who, when and the score: counted, never repaired."""
RIVAL_THIRDS: Final = tuple(f"rival_{third}" for third in rival_strength.THIRDS)
"""The names of the three cuts by the rival's strength: ``rival_top``, ``rival_mid``, ``rival_bottom``."""
XG_COVERAGE: Final = team.COVERAGE
"""The share of a third's matches that must report expected goals for their mean to be given: the documents' own rule for a figure."""


@dataclass(frozen=True, slots=True)
class Cut:
    """One cut: what it is, how much it stands on, whether that is enough, and its figures (a plain mapping, citable)."""

    name: str
    sample: int
    state: str
    document_id: str | None = None
    computed_at: datetime | None = None
    values: Mapping[str, float] = field(default_factory=dict)
    reason: str | None = None
    facts: tuple[facts.Fact, ...] = ()
    basis: str | None = None
    """What the cut stands on besides the document: the Elo run of a cut by the rival's strength (``elo-v2.0:412``)."""


@dataclass(frozen=True, slots=True)
class TeamCuts:
    scope: str
    home: Cut
    away: Cut
    halves: Cut
    rival_strength: Cut
    """How the series was split: the matches, how many stood against each third, and how many were left out and why."""
    rival_thirds: tuple[Cut, ...] = ()
    """The team against the strongest, the middle and the weakest third of its league, in that order. Empty when nothing could be split."""


@dataclass(frozen=True, slots=True)
class PlayerRates:
    player_id: int
    cut: Cut
    appearances: int = 0
    starts: int = 0
    minutes: int = 0
    start_share: float | None = None
    rates: Mapping[str, float] = field(default_factory=dict)
    forecast: None = None
    """Descriptive only: a player's cut never carries a forecast."""


def state_of(sample: int, minimum: int) -> str:
    return OK if sample >= minimum else INSUFFICIENT


def venue_cut(doc: Document, *, min_sample: int = MIN_MATCHES) -> Cut:
    """The team at home (or away) from the document of that context: its sample is the document's, its facts are the document's trends."""
    if doc.status != "ok":
        return Cut(doc.context, 0, "sin_documento", doc.document_id, doc.computed_at, reason=doc.status)
    found, _dropped = facts.facts_of(doc, min_sample=min_sample)
    return Cut(doc.context, doc.sample, state_of(doc.sample, min_sample), doc.document_id, doc.computed_at,
               {r.key: r.value for r in doc.readings if r.value is not None}, facts=tuple(found))


def halves_cut(doc: Document, *, min_sample: int = MIN_MATCHES) -> Cut:
    """The goals of each half per match, over the matches that have both halves. The block is the document's ``halves``."""
    block = doc.body.get("halves") if doc.status == "ok" else None
    if not isinstance(block, Mapping) or "missing_reason" in block or not isinstance(block.get("matches_with_data"), int):
        why = block.get("missing_reason") if isinstance(block, Mapping) else None
        return Cut("halves", 0, "sin_datos", doc.document_id, doc.computed_at, reason=str(why) if why else doc.status)
    n = int(block["matches_with_data"])
    keys = ("goals_for_1h", "goals_against_1h", "goals_for_2h", "goals_against_2h")
    values = {k: float(block[k]) for k in keys if isinstance(block.get(k), (int, float))}
    return Cut("halves", n, state_of(n, min_sample), doc.document_id, doc.computed_at, values)


def rival_strength_cut() -> Cut:
    """Thirds of the rival's strength with only the documents in hand: they do not carry it, so the cut says so instead of guessing."""
    return Cut("rival_strength", 0, "sin_datos", reason=NOT_IN_DOCUMENTS)


@dataclass(frozen=True, slots=True)
class _Match:
    """One match of a document's series, as the document holds it."""

    fixture_id: int | None
    kickoff: datetime
    rival_id: int
    goals_for: int
    goals_against: int
    xg_for: float | None
    xg_against: float | None


def _whole(x: Any) -> TypeGuard[int]:
    return isinstance(x, int) and not isinstance(x, bool)


def _number(x: Any) -> float | None:
    return float(x) if isinstance(x, (int, float)) and not isinstance(x, bool) else None


def _match(point: Any) -> _Match | None:
    """A point of the series as a match, or None when it does not say who the rival was, when it kicked off (with its zone) and the score."""
    if not isinstance(point, Mapping):
        return None
    rival = point.get("opponent")
    rival_id = rival.get("id") if isinstance(rival, Mapping) else None
    goals_for, goals_against, when = point.get("goals_for"), point.get("goals_against"), point.get("kickoff_at")
    if not (_whole(rival_id) and _whole(goals_for) and _whole(goals_against) and isinstance(when, str)):
        return None
    try:
        kickoff = datetime.fromisoformat(when)
    except ValueError:
        return None
    if kickoff.tzinfo is None:
        return None
    fixture_id = point.get("fixture_id")
    return _Match(fixture_id if _whole(fixture_id) else None, kickoff, rival_id, goals_for, goals_against, _number(point.get("xg_for")),
                  _number(point.get("xg_against")))


def _third_cut(name: str, matches: Sequence[_Match], doc: Document, basis: str | None, min_sample: int) -> Cut:
    """The team against one third of its league: per match, over the matches of the series whose rival stood in that third."""
    n = len(matches)
    if n == 0:
        return Cut(name, 0, "sin_datos", doc.document_id, doc.computed_at, reason=NO_MATCHES, basis=basis)
    wins = sum(1 for m in matches if m.goals_for > m.goals_against)
    draws = sum(1 for m in matches if m.goals_for == m.goals_against)
    values = {"goals_for": fx.half_up(sum(m.goals_for for m in matches) / n, 3),
              "goals_against": fx.half_up(sum(m.goals_against for m in matches) / n, 3),
              "points": fx.half_up((3 * wins + draws) / n, 3), "wins": float(wins), "draws": float(draws), "losses": float(n - wins - draws)}
    measured = [m for m in matches if m.xg_for is not None and m.xg_against is not None]
    if len(measured) >= XG_COVERAGE * n:
        k = len(measured)
        values |= {"xg_for": fx.half_up(sum(m.xg_for or 0.0 for m in measured) / k, 3),
                   "xg_against": fx.half_up(sum(m.xg_against or 0.0 for m in measured) / k, 3), "xg_matches": float(k)}
    return Cut(name, n, state_of(n, min_sample), doc.document_id, doc.computed_at, values, basis=basis)


def rival_cuts(doc: Document, strength: LeagueStrength | None, *, min_sample: int = MIN_MATCHES) -> tuple[Cut, tuple[Cut, ...]]:
    """The document's series split by the third of the league each rival stood in at the date of its match: how it was split, and the three
    cuts (strongest third first). ``strength`` None is a caller with only the documents. Pure."""
    if doc.status != "ok":
        return Cut("rival_strength", 0, "sin_documento", doc.document_id, doc.computed_at, reason=doc.status), ()
    if strength is None:
        return rival_strength_cut(), ()
    if strength.competition_season_id != doc.competition_season_id:
        raise ValueError(f"the strength of season {strength.competition_season_id} cannot cut a document of season {doc.competition_season_id}")
    series = doc.body.get("series")
    if not isinstance(series, list) or not series:
        return Cut("rival_strength", 0, "sin_datos", doc.document_id, doc.computed_at, reason=NO_SERIES), ()
    basis = strength.run_id
    placed: dict[str, list[_Match]] = {third: [] for third in rival_strength.THIRDS}
    left: Counter[str] = Counter()
    for point in series:
        match = _match(point)
        if match is None:
            left[UNREADABLE] += 1
            continue
        where = strength.place(match.rival_id, match.kickoff, fixture_id=match.fixture_id)
        if where.third is None:
            left[where.reason or rival_strength.NO_RUN] += 1
        else:
            placed[where.third].append(match)
    n = sum(len(v) for v in placed.values())
    values = {"matches": float(len(series)), "placed": float(n)} | {third: float(len(placed[third])) for third in rival_strength.THIRDS}
    values |= {reason: float(k) for reason, k in sorted(left.items())}
    if n == 0:
        why = max(sorted(left), key=lambda reason: left[reason])
        return Cut("rival_strength", 0, "sin_datos", doc.document_id, doc.computed_at, values, why, basis=basis), ()
    thirds = tuple(_third_cut(name, placed[third], doc, basis, min_sample) for name, third in zip(RIVAL_THIRDS, rival_strength.THIRDS, strict=True))
    return Cut("rival_strength", n, state_of(n, min_sample), doc.document_id, doc.computed_at, values, basis=basis), thirds


def team_cuts(docs: Mapping[str, Document], *, scope: str = "season", min_sample: int = MIN_MATCHES,
              strength: LeagueStrength | None = None) -> TeamCuts:
    """The cuts of a team from its documents by context (``home``, ``away``); the halves come from the document of the home cut's twin ``all``,
    and so does the series the cut by rival strength splits (only from ``all``: the series of one venue is not the team's). ``strength``: what
    the Elo says of its league at the same cut-off; without it that cut is not made."""
    anywhere = docs.get("all") or next(iter(docs.values()), None)
    missing = Document("no_document", "team", 0, 0, scope, "all")
    split, thirds = rival_cuts(docs.get("all", missing), strength, min_sample=min_sample)
    return TeamCuts(scope, venue_cut(docs.get("home", missing), min_sample=min_sample),
                    venue_cut(docs.get("away", missing), min_sample=min_sample),
                    halves_cut(anywhere or missing, min_sample=min_sample), split, thirds)


def read_team_cuts(conn: psycopg.Connection[Any], *, team_id: int, competition_season_id: int, scope: str = "season",
                   as_of: datetime | None = None, min_sample: int = MIN_MATCHES, strength: LeagueStrength | None = None) -> TeamCuts:
    """Read the team's three documents (``all``, ``home``, ``away``) at the cut-off and arrange the cuts. Read only: three indexed SELECTs, and
    three more for the strength of the league when the caller does not hand it over (``strength``: loaded once for the teams of a season, and
    never one that knows more than the cut-off)."""
    docs = {c: reading.read(conn, kind="team", entity_id=team_id, competition_season_id=competition_season_id, scope=scope, context=c, as_of=as_of)
            for c in ("all", *VENUES)}
    if strength is not None and as_of is not None and (strength.at is None or strength.at > as_of):
        raise ValueError("the strength handed over knows more than the cut-off asked for")
    if strength is None and docs["all"].status == "ok":
        strength = rival_strength.load(conn, competition_season_id=competition_season_id, at=as_of)
    return team_cuts(docs, scope=scope, min_sample=min_sample, strength=strength)


def player_rates(doc: Document, *, min_minutes: int = MIN_MINUTES) -> PlayerRates:
    """A player's minutes, starts and rates per 90 from his document. Under ``min_minutes`` the cut is marked ``insuficiente``; no forecast."""
    pid = doc.entity_id
    if doc.status != "ok":
        return PlayerRates(pid, Cut("player", 0, "sin_documento", doc.document_id, doc.computed_at, reason=doc.status))
    body = doc.body
    appearances = int(body["appearances"]) if isinstance(body.get("appearances"), int) else 0
    starts = int(body["starts"]) if isinstance(body.get("starts"), int) else 0
    minutes = int(body["minutes"]) if isinstance(body.get("minutes"), int) else 0
    rates = {r.key: r.value for r in doc.readings if r.unit == "por_90" and r.value is not None}
    share = round(starts / appearances, 4) if appearances > 0 else None
    cut = Cut("player", minutes, state_of(minutes, min_minutes), doc.document_id, doc.computed_at, rates,
              None if minutes >= min_minutes else "minutos_insuficientes")
    return PlayerRates(pid, cut, appearances, starts, minutes, share, rates)


def read_player_rates(conn: psycopg.Connection[Any], *, player_id: int, competition_season_id: int, scope: str = "season",
                      as_of: datetime | None = None, min_minutes: int = MIN_MINUTES) -> PlayerRates:
    doc = reading.read(conn, kind="player", entity_id=player_id, competition_season_id=competition_season_id, scope=scope, context="all", as_of=as_of)
    return player_rates(doc, min_minutes=min_minutes)


def available(cuts: Sequence[Cut]) -> int:
    """How many cuts a match can use: the ones with enough sample (the indicator «cuts available per match»)."""
    return sum(1 for c in cuts if c.state == OK)


__all__ = ["INSUFFICIENT", "MIN_MATCHES", "MIN_MINUTES", "NOT_IN_DOCUMENTS", "NO_MATCHES", "NO_SERIES", "OK", "RIVAL_THIRDS", "UNREADABLE",
           "VERSION", "XG_COVERAGE", "Cut", "PlayerRates", "TeamCuts", "available", "halves_cut", "player_rates", "read_player_rates",
           "read_team_cuts", "rival_cuts", "rival_strength_cut", "state_of", "team_cuts", "venue_cut"]
