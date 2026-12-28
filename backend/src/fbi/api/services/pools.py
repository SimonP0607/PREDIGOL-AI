"""«La polla» (UX-563) as a reader sees it: their groups, the round they fill in, the table, a match that started, and who is in each group.

* Only a member reads a group: for anybody else it does not exist (404). A link says its name, its competition and how many are in it, and nobody's
  name (``invite``).
* What the others said of a match is told once it is being played or ended. PrediGol's score is written then, and not shown before either.
* The table counts the matches that ended on the pitch (``pools.tallies``); its arrows compare it with the one before the last round. PrediGol's
  own group may hold every reader: its sums are kept a minute, and it shows its first ``SHOWN`` and the reader.
* The round a group opens at (``_round_to_show``) is the one that asks for something: a match about to start without a score, then what is being
  played, then what comes.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Final

from fbi.api.cache import shared
from fbi.api.contracts.common import RoundName
from fbi.api.contracts.pools import (
    MatchState,
    PoolCard,
    PoolGame,
    PoolHead,
    PoolIn,
    PoolInvite,
    PoolLast,
    PoolMade,
    PoolMatch,
    PoolMissing,
    PoolOffer,
    PoolOption,
    PoolOptions,
    PoolPeople,
    PoolPerson,
    PoolRound,
    PoolRow,
    Pools,
    PoolSaid,
    PoolScore,
    PoolSheet,
    PoolSplit,
    PoolTable,
)
from fbi.api.contracts.product import CompetitionBadge, TeamBadge
from fbi.api.envelope import Envelope, ok
from fbi.api.problem import ApiError
from fbi.api.repositories import Conn, Row, fetch_all, fetch_one
from fbi.api.services.round_names import TOURNAMENTS, match_round
from fbi.auth.service import Principal
from fbi.competitions.stages import classify, match_day_of, phase_of, stage_of
from fbi.customer import favorites
from fbi.customer import pools as store
from fbi.customer.db import CustomerError
from fbi.statmath.score_game import Score, Tally, move, places, total, worth

SHOWN: Final = 50
KEPT_SECONDS: Final = 60.0
SOON: Final = timedelta(hours=48)
JUST_PLAYED: Final = timedelta(hours=14)
"""A round whose last match started this long ago is still the one to look at."""
OPTIONS_AHEAD: Final = timedelta(days=30)
CRESTS: Final = 3
PLAYED: Final = ("FT", "AET", "PEN")
MISSED: Final = "no such group"

MATCH_COLUMNS: Final = """f.id, f.round, f.kickoff_at, f.status_group, f.status_short, r.reg_goals_home, r.reg_goals_away, r.goals_home, r.goals_away,
       h.id AS home_id, h.name AS home_name, h.logo_url AS home_logo, a.id AS away_id, a.name AS away_name, a.logo_url AS away_logo"""
MATCHES_SQL: Final = f"""
SELECT {MATCH_COLUMNS}
  FROM customer.pools p
  JOIN core.fixtures f ON {store.IN_POOL}
  JOIN core.teams h ON h.id = f.home_team_id
  JOIN core.teams a ON a.id = f.away_team_id
  LEFT JOIN core.fixture_results r ON r.fixture_id = f.id
 WHERE p.id = %(pool)s
 ORDER BY f.kickoff_at, f.id
"""
ROUNDS_SQL: Final = f"""
SELECT f.round, min(f.kickoff_at) AS starts_at
  FROM customer.pools p JOIN core.fixtures f ON {store.IN_POOL}
  LEFT JOIN core.fixture_results r ON r.fixture_id = f.id
 WHERE p.id = %(pool)s GROUP BY f.round
HAVING count(*) FILTER (WHERE f.status_short = ANY(%(played)s) AND r.reg_goals_home IS NOT NULL AND r.reg_goals_away IS NOT NULL) > 0
 ORDER BY 2, 1
"""
"""The rounds of a group with a match that ended, in the order they began: one put off and played later keeps its place."""
SEASONS_SQL: Final = """
SELECT s.id AS season_id, s.season, c.id, c.name, c.country, c.logo_url, c.flag_url, c.provider_league_id, c.competition_type
  FROM core.competition_seasons s JOIN core.competitions c ON c.id = s.competition_id WHERE s.id = ANY(%(ids)s)
"""
CRESTS_SQL: Final = f"""
SELECT {MATCH_COLUMNS}
  FROM customer.pools p
  JOIN core.fixtures f ON {store.IN_POOL} AND f.status_group = 'scheduled' AND f.kickoff_at > %(at)s
  JOIN core.teams h ON h.id = f.home_team_id
  JOIN core.teams a ON a.id = f.away_team_id
  LEFT JOIN core.fixture_results r ON r.fixture_id = f.id
 WHERE p.id = %(pool)s ORDER BY f.kickoff_at, f.id LIMIT 4
"""
OPTIONS_SQL: Final = """
SELECT DISTINCT ON (c.id) c.id, c.name, c.country, c.logo_url, c.flag_url, c.provider_league_id, c.competition_type,
       s.id AS season_id, s.season, f.round, f.kickoff_at
  FROM core.fixtures f
  JOIN core.competition_seasons s ON s.id = f.competition_season_id
  JOIN core.competitions c ON c.id = s.competition_id AND c.is_tracked
 WHERE f.status_group = 'scheduled' AND f.kickoff_at > %(at)s AND f.kickoff_at <= %(until)s AND f.round IS NOT NULL
   AND (%(competition)s::bigint IS NULL OR c.id = %(competition)s)
 ORDER BY c.id, f.kickoff_at, f.id
"""
"""Each competition with a match to be played, and its next one."""


@dataclass(frozen=True, slots=True)
class Standing:
    """The table of a group: each one's sums, by their number in it."""

    total: Mapping[int, Tally]
    place: Mapping[int, int]
    before: Mapping[int, int] | None
    """Where each one was before the last round; None while there was no table."""
    last: str | None
    of_last: Mapping[int, Tally]
    last_place: Mapping[int, int]
    rounds: int


def tournament_of(label: str | None) -> str | None:
    """Of a season with two champions, the one a round is of («Apertura»)."""
    phase = phase_of(stage_of(label))
    return phase if phase in TOURNAMENTS else None


# ── the pieces ────────────────────────────────────────────────────────────────────────

def _seasons(conn: Conn, ids: Sequence[int]) -> dict[int, Row]:
    return {int(r["season_id"]): r for r in fetch_all(conn, SEASONS_SQL, {"ids": sorted(set(ids))})} if ids else {}


def _badge(c: Row) -> CompetitionBadge:
    return CompetitionBadge(id=int(c["id"]), name=c["name"], country=c["country"], logo_url=c["logo_url"], flag_url=c["flag_url"])


def _name(c: Row, label: str | None) -> RoundName | None:
    return match_round(c["provider_league_id"], c["season"], label, c["competition_type"]) if label else None


def _head(p: store.Pool, people: int, c: Row, user_id: int) -> dict[str, Any]:
    return {"id": p.id, "name": p.name, "official": p.official, "mine": p.owner_id == user_id, "competition": _badge(c), "tournament": p.tournament,
            "round": p.round, "round_name": _name(c, p.round), "state": p.state, "predigol": p.predigol, "people": people,
            "players": people + int(p.predigol)}


def _state(m: Row, at: datetime) -> MatchState:
    group, short = m["status_group"], m["status_short"]
    if group == "scheduled":
        return "ahead" if m["kickoff_at"] > at else "closed"
    if group == "finished":
        return "finished" if short in PLAYED else "void"
    return {"live": "live", "postponed": "postponed"}.get(group, "void")  # type: ignore[return-value]


def _final(m: Row) -> Score | None:
    """The score of the ninety minutes of a match that ended on the pitch."""
    if m["status_short"] not in PLAYED or m["reg_goals_home"] is None or m["reg_goals_away"] is None:
        return None
    return Score(int(m["reg_goals_home"]), int(m["reg_goals_away"]))


def _wire(s: Score | None) -> PoolScore | None:
    return None if s is None else PoolScore(home=s.home, away=s.away)


def _match(m: Row, said: Score | None, at: datetime) -> PoolMatch:
    state, final = _state(m, at), _final(m)
    so_far = Score(int(m["goals_home"]), int(m["goals_away"])) if state == "live" and m["goals_home"] is not None and m["goals_away"] is not None else None
    return PoolMatch(
        fixture_id=int(m["id"]), kickoff_at=m["kickoff_at"], state=state, said=_wire(said), score=_wire(final or so_far),
        points=None if final is None else worth(said, final).points,
        home=TeamBadge(id=int(m["home_id"]), name=m["home_name"], logo_url=m["home_logo"]),
        away=TeamBadge(id=int(m["away_id"]), name=m["away_name"], logo_url=m["away_logo"]))


def _mine(conn: Conn, user_id: int, pool_id: int) -> store.Mine:
    found = store.of(conn, user_id, pool_id)
    if found is None:
        raise ApiError(404, "not_found", MISSED)
    return found


# ── the table ─────────────────────────────────────────────────────────────────────────

def standing(conn: Conn, pool_id: int, predigol: bool) -> Standing:
    everybody = [*store.members(conn, pool_id), *([store.PREDIGOL] if predigol else [])]
    rounds = [str(r["round"] or "") for r in fetch_all(conn, ROUNDS_SQL, {"pool": pool_id, "played": list(PLAYED)})]
    of = store.tallies(conn, pool_id)
    sums = {who: total(of.get(who, {}).values()) for who in everybody}
    last = rounds[-1] if rounds else None
    before = {who: total(t for r, t in of.get(who, {}).items() if r != last) for who in everybody} if len(rounds) > 1 else None
    of_last = {who: of.get(who, {}).get(last, Tally()) for who in everybody} if last is not None else {}
    return Standing(total=sums, place=places(sums), before=None if before is None else places(before), last=last, of_last=of_last,
                    last_place=places(of_last), rounds=len(rounds))


kept_standing = shared(KEPT_SECONDS)(standing)


def _standing(conn: Conn, p: store.Pool) -> Standing:
    """PrediGol's own may hold every reader: its sums are kept a minute."""
    return (kept_standing if p.official else standing)(conn, p.id, p.predigol)


def _row(s: Standing, who: int, me: int, name: str) -> PoolRow:
    t = s.total[who]
    return PoolRow(place=s.place[who], name=name, me=who == me, predigol=who == store.PREDIGOL, points=t.points, exact=t.exact,
                   move=None if s.before is None else move(s.before.get(who), s.place[who]))


def table(conn: Conn, user_id: int, pool_id: int) -> Envelope[PoolTable]:
    found = _mine(conn, user_id, pool_id)
    p, me = found.pool, found.member
    c, s = _seasons(conn, [p.season_id])[p.season_id], _standing(conn, p)
    order = sorted(s.total, key=lambda who: (s.place[who], who))
    first = order[:SHOWN] if p.official else order
    names = store.names(conn, [w for w in {*first, me} if w != store.PREDIGOL])

    def key(who: int) -> tuple[int, str, int]:
        return s.place[who], names.get(who, "").casefold(), who

    rows = [_row(s, w, me, names.get(w, "")) for w in sorted(first, key=key)]
    last = None
    if s.last is not None and me in s.of_last:
        last = PoolLast(round=s.last, round_name=_name(c, s.last), points=s.of_last[me].points, exact=s.of_last[me].exact, place=s.last_place[me])
    return ok(PoolTable(pool=PoolHead(**_head(p, found.people, c, user_id)), code=p.code, rounds=s.rounds, players=found.people + int(p.predigol), rows=rows,
                        me=_row(s, me, me, names.get(me, "")) if me in s.total and me not in first else None, last=last))


# ── the reader's groups ───────────────────────────────────────────────────────────────

def of_reader(conn: Conn, principal: Principal, at: datetime) -> Envelope[Pools]:
    user_id = principal.user_id
    groups, gone = store.mine(conn, user_id), store.missing(conn, user_id, at=at)
    offer = store.official(conn, user_id)
    seasons = _seasons(conn, [*(g.pool.season_id for g in groups), *([offer[0].season_id] if offer else [])])
    cards = []
    for g in groups:
        s = _standing(conn, g.pool) if g.place is None else None
        cards.append(PoolCard(**_head(g.pool, g.people, seasons[g.pool.season_id], user_id),
                              place=g.place if s is None else s.place.get(g.member) if s.rounds else None,
                              missing=sum(x.pool_id == g.pool.id for x in gone)))
    first = min(gone, key=lambda x: x.kickoff_at) if gone else None
    asked = None
    if first is not None:
        row = fetch_one(conn, "SELECT round FROM core.fixtures WHERE id = %(id)s", {"id": first.fixture_id})
        asked = PoolMissing(count=len({x.fixture_id for x in gone}), first_at=first.kickoff_at, pool_id=first.pool_id, round=row["round"] if row else None)
    return ok(Pools(
        seen_as=principal.display_name, must_name=store.must_name(principal.display_name, principal.email, principal.role), missing=asked, pools=cards,
        official=None if offer is None else PoolOffer(**_head(offer[0], offer[1], seasons[offer[0].season_id], user_id), code=offer[0].code)))


# ── a round ───────────────────────────────────────────────────────────────────────────

def _round_to_show(rows: Sequence[Row], said: Mapping[int, Score], at: datetime) -> str | None:
    """The round a group opens at (module). Pure."""
    if not rows:
        return None
    ahead = [m for m in rows if m["status_group"] == "scheduled" and m["kickoff_at"] > at]
    asked = [m for m in ahead if int(m["id"]) not in said]
    soon = next((m for m in asked if m["kickoff_at"] <= at + SOON), None)
    now_on = next((m for m in reversed(rows) if m["status_group"] in ("live", "finished") and m["kickoff_at"] > at - JUST_PLAYED), None)
    week = next((m for m in asked if m["kickoff_at"] <= at + store.AHEAD), None)
    chosen = soon or now_on or week or next(iter(ahead), None) or rows[-1]
    return str(chosen["round"] or "")


def _rounds(rows: Sequence[Row], said: Mapping[int, Score], c: Row, at: datetime) -> list[PoolRound]:
    """In the order they begin."""
    of: dict[str, list[Row]] = {}
    for m in rows:
        of.setdefault(str(m["round"] or ""), []).append(m)
    return [PoolRound(round=label, round_name=_name(c, label), starts_at=ms[0]["kickoff_at"], ends_at=ms[-1]["kickoff_at"], matches=len(ms),
                      missing=sum(m["status_group"] == "scheduled" and m["kickoff_at"] > at and int(m["id"]) not in said for m in ms),
                      finished=sum(_final(m) is not None for m in ms)) for label, ms in of.items()]


def sheet(conn: Conn, user_id: int, pool_id: int, round_: str | None, at: datetime) -> Envelope[PoolSheet]:
    found = _mine(conn, user_id, pool_id)
    p = found.pool
    c, rows = _seasons(conn, [p.season_id])[p.season_id], fetch_all(conn, MATCHES_SQL, {"pool": pool_id})
    said = store.said_by(conn, user_id, [int(m["id"]) for m in rows])
    rounds = _rounds(rows, said, c, at)
    shown = round_ if any(r.round == round_ for r in rounds) else _round_to_show(rows, said, at)
    return ok(PoolSheet(pool=PoolHead(**_head(p, found.people, c, user_id)), code=p.code, rounds=rounds, round=shown,
                        matches=[_match(m, said.get(int(m["id"])), at) for m in rows if str(m["round"] or "") == shown]))


# ── a match, one by one ───────────────────────────────────────────────────────────────

def game(conn: Conn, user_id: int, pool_id: int, fixture_id: int, at: datetime, *, predigols: Callable[[Conn, int, datetime], Score | None]) -> Envelope[PoolGame]:
    """What each one said of a match. 409 ``match_not_started`` until it is being played. ``predigols``: its own score of a match that started
    (``pool_keeper.call_of``)."""
    found = _mine(conn, user_id, pool_id)
    p, me = found.pool, found.member
    m = next((r for r in fetch_all(conn, MATCHES_SQL, {"pool": pool_id}) if int(r["id"]) == fixture_id), None)
    if m is None:
        raise ApiError(404, "not_found", "no such match in this group")
    if _state(m, at) not in ("live", "finished"):
        raise ApiError(409, "match_not_started", "what the others said is told once the match starts")
    said: dict[int, Score | None] = dict(store.said_of(conn, pool_id, fixture_id))
    if p.predigol:
        said[store.PREDIGOL] = predigols(conn, fixture_id, m["kickoff_at"])
    everybody = [*store.members(conn, pool_id), *([store.PREDIGOL] if p.predigol else [])]
    final = _final(m)
    order = sorted(everybody, key=lambda w: (-worth(said.get(w), final).points, said.get(w) is None, w not in (me, store.PREDIGOL), w))
    shown = [w for i, w in enumerate(order) if i < SHOWN or w in (me, store.PREDIGOL)] if p.official else order
    names = store.names(conn, [w for w in shown if w != store.PREDIGOL])

    def key(who: int) -> tuple[int, bool, str, int]:
        return -worth(said.get(who), final).points, said.get(who) is None, names.get(who, "").casefold(), who

    signs = [x.sign for x in said.values() if x is not None]
    c = _seasons(conn, [p.season_id])[p.season_id]
    return ok(PoolGame(
        pool=PoolHead(**_head(p, found.people, c, user_id)), match=_match(m, said.get(me), at),
        rows=[PoolSaid(name=names.get(w, ""), me=w == me, predigol=w == store.PREDIGOL, said=_wire(said.get(w)),
                       points=None if final is None else worth(said.get(w), final).points) for w in sorted(shown, key=key)],
        split=PoolSplit(home=signs.count(1), draw=signs.count(0), away=signs.count(-1))))


# ── who is in it ──────────────────────────────────────────────────────────────────────

def people(conn: Conn, user_id: int, pool_id: int) -> Envelope[PoolPeople]:
    found = _mine(conn, user_id, pool_id)
    p = found.pool
    c = _seasons(conn, [p.season_id])[p.season_id]
    owner = p.owner_id == user_id
    rows = [] if p.official else store.people(conn, pool_id, with_out=owner)
    return ok(PoolPeople(pool=PoolHead(**_head(p, found.people, c, user_id)), code=p.code, most=None if p.official else store.MOST_PEOPLE,
                         people=[PoolPerson(member=x.member, name=x.name, me=x.user_id == user_id, owner=x.user_id == p.owner_id, out=x.out) for x in rows]))


# ── making one, and its link ──────────────────────────────────────────────────────────

def _options(conn: Conn, at: datetime, competition: int | None = None) -> list[Row]:
    """The competitions with a match to be played: not the friendlies, which are of nothing."""
    rows = fetch_all(conn, OPTIONS_SQL, {"at": at, "until": at + OPTIONS_AHEAD, "competition": competition}, prepare=False)
    return [r for r in rows if classify(stage_of(r["round"]), numbered=match_day_of(r["round"]) is not None).kind != "friendly"]


def options(conn: Conn, principal: Principal, at: datetime) -> Envelope[PoolOptions]:
    """The competitions a group may be of, the reader's before."""
    chosen = favorites.chosen(conn, principal.user_id)
    leagues = chosen.leagues if chosen is not None and chosen.leagues else favorites.suggested(conn).leagues
    said = [PoolOption(competition=_badge(r), tournament=tournament_of(r["round"]), round=r["round"], round_name=_name(r, r["round"]),
                       starts_at=r["kickoff_at"], followed=int(r["id"]) in leagues) for r in _options(conn, at)]
    said.sort(key=lambda o: (not o.followed, leagues.index(o.competition.id) if o.followed else 0, o.competition.country or "", o.competition.name))
    return ok(PoolOptions(seen_as=principal.display_name, must_name=store.must_name(principal.display_name, principal.email, principal.role), options=said))


def _named(principal: Principal) -> None:
    if store.must_name(principal.display_name, principal.email, principal.role):
        raise ApiError(409, "name_needed", "the others would see part of this reader's address, or a name nobody may take: they choose one first")


def make(conn: Conn, principal: Principal, said: PoolIn, at: datetime) -> Envelope[PoolMade]:
    """A group of the reader's. 409 ``nothing_to_play`` for a competition without a match to be played, ``name_needed`` while the name they are
    seen by says part of their address, or is one nobody may take (SEG-044)."""
    _named(principal)
    found = _options(conn, at, said.competition_id)
    if not found:
        raise ApiError(409, "nothing_to_play", "this competition has no match to be played")
    c = found[0]
    try:
        pool = store.make(principal.user_id, name=said.name, season_id=int(c["season_id"]), tournament=None if said.only_round else tournament_of(c["round"]),
                          round_=c["round"] if said.only_round else None, predigol=said.predigol, at=at)
    except CustomerError as exc:
        raise ApiError(exc.status, exc.code, str(exc)) from exc
    return ok(PoolMade(id=pool.id))


def invite(conn: Conn, code: str, at: datetime) -> Envelope[PoolInvite]:
    """What a link says to anybody: the group, its competition and how many are in it; nobody's name."""
    found = store.by_code(conn, code)
    if found is None:
        raise ApiError(404, "not_found", MISSED)
    p, inside = found
    c = _seasons(conn, [p.season_id])[p.season_id]
    crests: dict[int, TeamBadge] = {}
    for m in fetch_all(conn, CRESTS_SQL, {"pool": p.id, "at": at}):
        for side in ("home", "away"):
            crests.setdefault(int(m[f"{side}_id"]), TeamBadge(id=int(m[f"{side}_id"]), name=m[f"{side}_name"], logo_url=m[f"{side}_logo"]))
    return ok(PoolInvite(name=p.name, official=p.official, competition=_badge(c), tournament=p.tournament, round=p.round, round_name=_name(c, p.round),
                         state=p.state, people=inside, predigol=p.predigol, full=not p.official and inside >= store.MOST_PEOPLE,
                         teams=list(crests.values())[:CRESTS]))


def join(principal: Principal, code: str, at: datetime) -> Envelope[PoolMade]:
    _named(principal)
    try:
        return ok(PoolMade(id=store.join(principal.user_id, code, at=at)))
    except CustomerError as exc:
        raise ApiError(exc.status, exc.code, str(exc)) from exc


__all__ = ["KEPT_SECONDS", "SHOWN", "Standing", "game", "invite", "join", "kept_standing", "make", "of_reader", "options", "people", "sheet", "standing",
           "table", "tournament_of"]
