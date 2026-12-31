"""IA-618: THE TABLE A READER GETS WHEN THE PROVIDER'S IS NOT THE SEASON'S.

On 28-dec-2026 the leagues in play were compared with the tables their own leagues and the press publish. Of 110, nine were not the season's: eleven clubs
of Hong Kong without a match, with 53 played; a Tunisian table short of its sixth club; last season's in Bangladesh, whole; the finals added to the league
in Honduras; a club that never entered in Costa Rica; one that left, and whose results had been annulled, in India; and in France, Greece and Guatemala,
and in Honduras again, points or a result decided off the pitch weeks before.

The provider's snapshot is stored as it came, always. After it goes ONE MORE, made of what the season's matches say, in these cases and no other:

* unopened      every row counts nothing though matches of the season have been played.
* other_season  nearly every row counts more matches than its club has played, and clubs that have played are not in it: it is another season's.
* short         the places skip some number and as many clubs that have played are not in the table. Each gets its row in the place left empty; the others
                stay as they came. Only while the rows it does give say what the matches say (``AGREE``) and the order of points holds.
* stranger      a row counts nothing and its club plays no match of the season: it goes.
* knockouts     the rulebook ranks one phase and the table adds the matches of the ties that follow it.
* decided       a result or some points were decided off the pitch, the document is on file (``config/rules/<league>/decisions/<season>.yaml``) and the
                table does not count it. Only the figures of the clubs of that decision may change. While another club's result is not in, a rulebook cannot
                say the whole table: the points taken from a club still are, and the others stay in the provider's order (IA-677).
* withdrawn     the same for a club that left the season with its results annulled.

WHOSE ORDER. With an active rulebook, the one it gives (``fbi.competitions.season_tables``, the function the daily check compares with every table the
provider does give). Without one: points, goal difference and goals scored, the order the provider itself gives level clubs - and never in a season of more
than one stage. A season of two tournaments is not taken for unopened: the table of the second, not begun, has every right to count nothing.

A snapshot is never edited: the newest one is read, by the page, the chronicle and the stakes alike, so they all say the same. The words the provider writes
belong to a place, and stay in it. The rows carry no ``payload_hash`` - no payload says them - and each time they are written there is a row of
``audit.data_repairs`` (``RULE``). Nothing is written while the last snapshot already says it, and the provider's takes over the moment it gives the right
one. The daily watch goes on reading the provider's (``fbi.competitions.table_read``). No request is made.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from itertools import pairwise
from typing import Any, Final, Literal

import psycopg
from psycopg.rows import dict_row

from fbi.competitions import rules as rl
from fbi.competitions import season_tables as st
from fbi.competitions import table_check as tc
from fbi.competitions.phases import stage_of
from fbi.core.logging import get_logger
from fbi.ingestion.details import STANDING_COLUMNS, STANDING_SPLIT

log = get_logger(__name__)

RULE: Final = "standings_from_the_matches"
AGREE: Final = 0.8
"""How many of the clubs a table does give must have the figures the case expects."""
AFTER: Final = timedelta(seconds=1)
"""How long after the provider's answer ours is dated: the newest snapshot is the one everybody reads."""
FORM: Final = 5
"""The last results of a club, newest first, as the provider writes them."""
ONE_STAGE: Final = "Regular Season"
"""The label of a season of one stage: without a rulebook, the only one whose unopened table is filled."""

ROWS_SQL: Final = f"""
SELECT {', '.join('s.' + c for c in STANDING_COLUMNS)}, t.provider_team_id
  FROM core.standings s JOIN core.teams t ON t.id = s.team_id
 WHERE s.competition_season_id = %(cs)s AND s.snapshot_at = (
       SELECT max(x.snapshot_at) FROM core.standings x WHERE x.competition_season_id = %(cs)s AND (NOT %(given)s OR x.payload_hash IS NOT NULL))
 ORDER BY s.rank, s.team_id
"""
"""The newest snapshot of a season; ``given``: the newest the provider sent."""

MATCHES_SQL: Final = """
SELECT f.provider_fixture_id AS fixture, f.round, f.status_short, th.provider_team_id AS home, ta.provider_team_id AS away,
       r.goals_home, r.goals_away, r.pen_home, r.pen_away
  FROM core.fixtures f
  JOIN core.teams th ON th.id = f.home_team_id
  JOIN core.teams ta ON ta.id = f.away_team_id
  LEFT JOIN core.fixture_results r ON r.fixture_id = f.id
 WHERE f.competition_season_id = %(cs)s
 ORDER BY f.kickoff_at, f.id
"""

SEASONS_SQL: Final = """
SELECT cs.id, c.provider_league_id AS league, cs.season, c.name, c.country
  FROM core.competition_seasons cs JOIN core.competitions c ON c.id = cs.competition_id
 WHERE c.is_tracked AND cs.is_current AND c.provider_league_id IS NOT NULL
   AND EXISTS (SELECT 1 FROM core.standings s WHERE s.competition_season_id = cs.id)
   AND EXISTS (SELECT 1 FROM core.fixtures f WHERE f.competition_season_id = cs.id AND f.status_group = 'finished')
 ORDER BY c.provider_league_id
"""
"""The seasons in play that have a table and a match played: what the script goes through."""

NUMBERS: Final = ("rank", "points", "played", "wins", "draws", "losses", "goals_for", "goals_against")
GROUP: Final = '"group"'
Row = dict[str, Any]
Why = Literal["unopened", "other_season", "short", "stranger", "knockouts", "decided", "withdrawn"]

WHY: Final[dict[Why, tuple[str, str]]] = {
    "unopened": ("no match counted", "the provider's table counts nothing though matches have been played"),
    "other_season": ("another season's", "the provider's table counts more matches than its clubs have played, without some of the clubs that have"),
    "short": ("a club short", "the provider's table leaves out clubs that have played, and their places empty"),
    "stranger": ("a club too many", "the provider's table has a club that plays no match of the season"),
    "knockouts": ("the ties added", "the provider's table adds the matches of the ties that follow the ranked phase"),
    "decided": ("without the decision", "the provider's table does not count what the league decided off the pitch"),
    "withdrawn": ("with the club that left", "the provider's table counts the annulled matches of a club that left the season")}
"""What the provider's table had, and why it is not the season's."""


@dataclass(frozen=True, slots=True)
class Righted:
    """The table to write and why the provider's was not one."""

    why: tuple[Why, ...]
    rows: tuple[Row, ...]
    ours: tuple[int, ...]
    """The provider's ids of the clubs whose figures are ours."""


Found = tuple[Why, list[Row]]


# ── what the matches say ─────────────────────────────────────────────────────────────────────────────────────────────────────


def tallies(matches: Iterable[st.Match]) -> dict[int, Row]:
    """Each club's row as its matches say it, at home and away too; three points a win and one a draw. ``matches`` in the order they were played. Pure."""
    seen: dict[int, dict[str, Counter[str]]] = {}
    letters: dict[int, list[str]] = {}
    for m in matches:
        if not m.counts or m.home_goals is None or m.away_goals is None:
            continue
        for team, side, scored, against in ((m.home, "home", m.home_goals, m.away_goals), (m.away, "away", m.away_goals, m.home_goals)):
            n = seen.setdefault(team, {"home": Counter(), "away": Counter()})[side]
            how = "wins" if scored > against else "losses" if scored < against else "draws"
            letters.setdefault(team, []).append(how[0].upper())
            n["played"] += 1
            n[how] += 1
            n["goals_for"] += scored
            n["goals_against"] += against
    out: dict[int, Row] = {}
    for team, sides in seen.items():
        whole = sides["home"] + sides["away"]
        out[team] = {**{k: whole[k] for k in STANDING_SPLIT}, "points": 3 * whole["wins"] + whole["draws"],
                     "goals_diff": whole["goals_for"] - whole["goals_against"], "form": "".join(reversed(letters[team][-FORM:])),
                     **{f"{side}_{k}": n[k] for side, n in sides.items() for k in STANDING_SPLIT}}
    return out


NOTHING: Final[Row] = {**dict.fromkeys((*STANDING_SPLIT, "goals_diff", "points"), 0), "form": None}


def _team(r: Mapping[str, Any]) -> int:
    return int(r["provider_team_id"])


def _blank(team: int, group: str | None) -> Row:
    return {**dict.fromkeys(STANDING_COLUMNS), "provider_team_id": team, GROUP: group}


def _worth(r: Mapping[str, Any]) -> tuple[int, int, int]:
    """Points, goal difference and goals scored."""
    return int(r["points"]), int(r["goals_for"]) - int(r["goals_against"]), int(r["goals_for"])


def _as_far(r: Row, played: Sequence[st.Match]) -> Row | None:
    """What the first matches of a club say, as many as its row counts: a table some hours behind agrees with them all the same."""
    own, n = [m for m in played if _team(r) in (m.home, m.away)], int(r["played"])
    return tallies(own[:n])[_team(r)] if 0 < n <= len(own) else None


def _is(r: Row, said: Mapping[int, Row]) -> bool:
    """Whether the figures of a row are the ones ``said`` gives its club."""
    x = said.get(_team(r))
    return x is not None and all(int(r[k]) == x[k] for k in tc.FIGURES)


def _by_worth(clubs: Iterable[int], said: Mapping[int, Row], group: str | None, taken: Mapping[int, int]) -> list[Row]:
    """The table of a season with no rulebook, from its matches and the points on file (``taken``)."""
    rows = [{**_blank(t, group), **NOTHING, **said.get(t, {})} for t in sorted(clubs)]
    rows = [{**r, "points": int(r["points"]) + taken.get(_team(r), 0)} for r in rows]
    return [{**r, "rank": place} for place, r in enumerate(sorted(rows, key=_worth, reverse=True), start=1)]


def _by_the_book(rules: rl.CompetitionRules, season: int, matches: Sequence[st.Match], decisions: Mapping[int, st.Decisions], said: Mapping[int, Row],
                 group: str | None) -> list[Row] | None:
    """The table of the only phase the rulebook ranks; None when it ranks several, or none."""
    if sum(p.ranking is not None for _t, p in rules.phases()) != 1:
        return None
    phases = st.compute(rules, season, matches, decisions=decisions).phases
    if len(phases) != 1:
        return None
    return [{**_blank(int(x["team"]), group), **NOTHING, **said.get(int(x["team"]), {}), "rank": place, "points": int(x["points"])}
            for place, x in enumerate(phases[0].rows, start=1)]


def _placed(rows: Sequence[Row], order: Sequence[int], figures: Mapping[int, Mapping[str, Any]]) -> list[Row]:
    """The rows of one table in ``order``, some with other figures, and the words of each place where they were."""
    words = {int(r["rank"]): r["description"] for r in rows}
    of = {_team(r): r for r in rows}
    return [{**of[t], **figures.get(t, {}), "rank": place, "description": words.get(place)} for place, t in enumerate(order, start=1)]


def _by_label(rows: Sequence[Row]) -> dict[str, list[Row]]:
    out: dict[str, list[Row]] = {}
    for r in rows:
        out.setdefault(str(r[GROUP]), []).append(r)
    return out


# ── the cases of a season of one stage ───────────────────────────────────────────────────────────────────────────────────────


def suspect(given: Sequence[Row]) -> Literal["unopened", "short"] | None:
    """What a season's only table looks like by itself: one that counts nothing, one whose places skip a number, or a table. Pure."""
    if not given or len({r[GROUP] for r in given}) != 1:
        return None
    if all(not r["played"] and not r["points"] for r in given):
        return "unopened"
    ranks = {int(r["rank"]) for r in given}
    return "short" if len(ranks) == len(given) and max(ranks) > len(given) else None


@dataclass(frozen=True, slots=True)
class _Season:
    """One season as the cases read it: its matches as they were played and as they count, and what is on file of it."""

    season: int
    matches: tuple[st.Match, ...]
    settled: tuple[st.Match, ...]
    rules: rl.CompetitionRules | None
    decisions: Mapping[int, st.Decisions]

    @property
    def on_file(self) -> st.Decisions | None:
        return self.decisions.get(self.season)

    @property
    def taken(self) -> dict[int, int]:
        out: dict[int, int] = {}
        for a in self.on_file.adjustments if self.on_file is not None else ():
            out[a.team] = out.get(a.team, 0) + a.points
        return out

    @property
    def clubs(self) -> set[int]:
        return {t for m in self.matches for t in (m.home, m.away)}


def _opened(given: Sequence[Row], s: _Season, said: Mapping[int, Row]) -> Found | None:
    clubs, group = {_team(r) for r in given}, given[0][GROUP]
    if s.rules is not None:
        rows = _by_the_book(s.rules, s.season, s.matches, s.decisions, said, group)
    else:
        rows = _by_worth(clubs, said, group, s.taken) if {stage_of(m.round) for m in s.settled if m.counts} == {ONE_STAGE} else None
    return None if rows is None or {_team(r) for r in rows} != clubs or not set(said) <= clubs else ("unopened", rows)


def _of_this_season(given: Sequence[Row], s: _Season, said: Mapping[int, Row]) -> Found | None:
    if not set(said) - {_team(r) for r in given}:
        return None
    if sum(int(r["played"]) > int(said.get(_team(r), NOTHING)["played"]) for r in given) < AGREE * len(given):
        return None
    group = given[0][GROUP]
    rows = _by_worth(s.clubs, said, group, s.taken) if s.rules is None else _by_the_book(s.rules, s.season, s.matches, s.decisions, said, group)
    return None if rows is None else ("other_season", rows)


def _completed(given: Sequence[Row], s: _Season, said: Mapping[int, Row]) -> Found | None:
    ranks = {int(r["rank"]) for r in given}
    empty = sorted(set(range(1, max(ranks))) - ranks)
    absent = set(said) - {_team(r) for r in given}
    played = [m for m in s.settled if m.counts]
    agree = sum(x is not None and int(x["points"]) + s.taken.get(_team(r), 0) == int(r["points"]) for r in given for x in (_as_far(r, played),))
    if len(empty) != len(absent) or agree < AGREE * len(given):
        return None
    missing = sorted(absent, key=lambda t: _worth(said[t]), reverse=True)
    added = [{**_blank(t, given[0][GROUP]), **said[t], "rank": place} for t, place in zip(missing, empty, strict=True)]
    rows = sorted([*map(dict, given), *added], key=lambda r: int(r["rank"]))
    return None if any(int(a["points"]) < int(b["points"]) for a, b in pairwise(rows)) else ("short", rows)


def _voided(given: Sequence[Row], s: _Season, said: Mapping[int, Row]) -> Found | None:
    """Without the club that left: every row counts its annulled matches, or not, or is some hours behind."""
    gone = {x.team for x in s.on_file.withdrawn} if s.on_file is not None else set()
    against = Counter(t for m in s.matches if gone & {m.home, m.away} for t in (m.home, m.away))
    others = [r for r in given if _team(r) not in gone]
    more = {_team(r): int(r["played"]) - int(said.get(_team(r), NOTHING)["played"]) for r in others}
    as_played = [m for m in s.matches if m.counts]

    def explained(r: Row) -> bool:
        n, points = more[_team(r)], int(r["points"]) - s.taken.get(_team(r), 0)
        then = _as_far(r, as_played)
        return ((then is not None and then["points"] == points)
                or (0 <= n <= against[_team(r)] and 0 <= points - int(said.get(_team(r), NOTHING)["points"]) <= 3 * n))

    if not gone or not (len(others) < len(given) or any(n > 0 for n in more.values())) or sum(map(explained, others)) < AGREE * len(others):
        return None
    return "withdrawn", _by_worth({_team(r) for r in others}, said, given[0][GROUP], s.taken)


def _docked(given: Sequence[Row], s: _Season) -> Found | None:
    """With the points on file taken from (or given to) the clubs whose row still has all their results gave; the others in the provider's order."""
    played = [m for m in s.settled if m.counts]
    changed: dict[int, dict[str, Any]] = {}
    for team, points in s.taken.items():
        r = next((x for x in given if _team(x) == team), None)
        said = None if r is None else _as_far(r, played)
        if r is None or said is None:
            return None
        if said["points"] == int(r["points"]):
            changed[team] = {"points": int(r["points"]) + points}
    if not changed:
        return None
    order = [r for r in sorted(given, key=lambda r: int(r["rank"])) if _team(r) not in changed]
    for now in sorted(({**r, **changed[_team(r)]} for r in given if _team(r) in changed), key=_worth, reverse=True):
        order.insert(sum(_worth(x) > _worth(now) for x in order), now)
    return "decided", _placed(given, [_team(r) for r in order], changed)


# ── the cases a rulebook tells ───────────────────────────────────────────────────────────────────────────────────────────────


def _like(rows: Sequence[Row], reading: st.TableReading, s: _Season, clubs: Iterable[int]) -> list[Row]:
    """One table of the provider's in the order of ``reading`` - clubs it leaves level, in the provider's - with its figures for ``clubs``."""
    mine = {int(x["team"]): x for x in reading.rows}
    first = {t: min(i for i, x in enumerate(reading.rows) if int(x["team"]) in (t, *map(int, mine[t]["shared_with"]))) for t in mine}
    theirs = {_team(r): int(r["rank"]) for r in rows}
    said = tallies(m for m in s.settled if m.fixture in reading.fixtures)
    return _placed(rows, sorted(mine, key=lambda t: (first[t], theirs[t])), {t: {**said[t], "points": int(mine[t]["points"])} for t in clubs})


def _decided(tables: Mapping[str, Sequence[Row]], s: _Season, rules: rl.CompetitionRules) -> dict[str, list[Row]]:
    """The tables the rulebook gives otherwise than the provider, and only for what is on file, by the provider's label."""
    if s.on_file is None:
        return {}
    named = {*s.taken, *(t for x in s.on_file.decisions for t in (x.home, x.away))}
    provider = {label: [{"team": _team(r), **{k: int(r[k]) for k in ("rank", *tc.FIGURES)}} for r in rows] for label, rows in tables.items()}
    ranked = {f"{t.key}.{p.key}" for t, p in rules.phases()}
    found = [c for c in tc.check(rules, s.season, s.matches, provider, decisions=s.decisions) if c.table.partition(":")[0] in ranked]
    out: dict[str, list[Row]] = {}
    for c in found:
        clubs = {int(x["team"]) for x in c.differences}
        if not clubs or c.computed is None or not clubs <= named or sum(x.provider_table == c.provider_table for x in found) != 1:
            continue
        if any(x["provider"][0] != x["computed"][0] for x in c.differences):
            continue  # another number of matches: something else is not counted
        out[c.provider_table] = _like(tables[c.provider_table], c.computed, s, clubs)
    return out


def _without_the_ties(tables: Mapping[str, Sequence[Row]], s: _Season, rules: rl.CompetitionRules) -> dict[str, list[Row]]:
    """The tables whose rows are all the matches of a tournament as they were played - the phase it ranks and the ties after it -, by their label."""
    out: dict[str, list[Row]] = {}
    for t in rules.tournaments:
        ranked, after = [p for p in t.phases if p.ranking is not None], [p for p in t.phases if p.ranking is None]
        tied = {x for m in s.matches if m.counts and any(p.covers(m.round) for p in after) for x in (m.home, m.away)}
        if len(ranked) != 1 or any(p.format != "knockout" for p in after) or not tied:
            continue
        reading = next((x for x in st.compute(rules, s.season, s.matches, decisions=s.decisions).phases if x.key == f"{t.key}.{ranked[0].key}"), None)
        if reading is None:
            continue
        whole = tallies(m for m in s.matches if any(p.covers(m.round) for p in t.phases))
        clubs = {int(x["team"]) for x in reading.rows if x["played"]}
        for label, rows in tables.items():
            if {_team(r) for r in rows} == clubs and clubs & tied and all(_is(r, whole) for r in rows):
                out[label] = _like(rows, reading, s, clubs)
    return out


# ── the whole ────────────────────────────────────────────────────────────────────────────────────────────────────────────────


def _in_season(given: Sequence[Row], clubs: set[int]) -> list[Row]:
    """The rows without the clubs that play no match of the season and count none, in the tables where everybody else has played."""
    out: list[Row] = []
    for rows in _by_label(given).values():
        kept = [r for r in rows if r["played"] or r["points"] or _team(r) in clubs]
        whole = len(kept) == len(rows) or not all(r["played"] for r in kept)
        out.extend(rows if whole else _placed(rows, [_team(r) for r in sorted(kept, key=lambda r: int(r["rank"]))], {}))
    return out


def _case(given: Sequence[Row], s: _Season) -> Found | None:
    played = [m for m in s.settled if m.counts]
    if not given or not played:
        return None
    look, tables = suspect(given), _by_label(given)
    alone = len(tables) == 1 and len({stage_of(m.round) for m in played}) == 1
    if alone:
        said = tallies(played)
        if look == "unopened":
            return _opened(given, s, said)
        other = _of_this_season(given, s, said)
        if other is not None or look == "short":
            return other or _completed(given, s, said)
        if s.rules is None:
            return _voided(given, s, said) or _docked(given, s)
    if s.rules is None or look is not None:
        return None
    ties = _without_the_ties(tables, s, s.rules)
    off = {k: v for k, v in _decided(tables, s, s.rules).items() if k not in ties}
    if not ties and not off:
        return _docked(given, s) if alone else None
    return "knockouts" if ties else "decided", [r for label, rows in tables.items() for r in {**off, **ties}.get(label, rows)]


def righted(given: Sequence[Row], matches: Sequence[st.Match], *, season: int, rules: rl.CompetitionRules | None,
            decisions: Mapping[int, st.Decisions] | None = None) -> Righted | None:
    """The season's table when the provider's (``given``, its newest) is not the season's (module docstring); None when it is, or when what it should be
    cannot be said from the matches (``matches``, in the order they were played) and the documents on file. Pure."""
    mine = tuple(m for m in matches if m.season == season)
    own = {k: v for k, v in (decisions or {}).items() if k == season}
    s = _Season(season, mine, st.apply_decisions(mine, own).matches, rules, own)
    rows = _in_season(given, s.clubs)
    why: list[Why] = ["stranger"] if len(rows) < len(given) else []
    found = _case(rows, s)
    if found is not None:
        why.append(found[0])
        rows = found[1]
    if not why:
        return None

    def figures(of: Iterable[Row]) -> dict[tuple[str, int], tuple[Any, ...]]:
        return {(str(r[GROUP]), _team(r)): tuple(r[k] for k in ("points", *tc.FIGURES)) for r in of}

    before = figures(given)
    return Righted(tuple(why), tuple(rows), tuple(sorted({k[1] for k, v in figures(rows).items() if before.get(k) != v})))


# ── the database ─────────────────────────────────────────────────────────────────────────────────────────────────────────────


def _same(rows: Sequence[Row], last: Sequence[Row]) -> bool:
    def told(of: Sequence[Row]) -> set[tuple[Any, ...]]:
        return {(str(r[GROUP]), _team(r), *(int(r[k]) for k in NUMBERS)) for r in of}

    return told(rows) == told(last)


def _quoted(r: Mapping[str, Any]) -> Row:
    """A row by the names of ``STANDING_COLUMNS`` (the column ``group`` is a reserved word)."""
    return {(GROUP if k == "group" else k): v for k, v in r.items()}


def read(conn: psycopg.Connection[Any], cs_id: int, *, league: int, season: int) -> tuple[Righted | None, bool]:
    """What a season's table should say when the provider's is not it, and whether the last snapshot already says it (reading only)."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(ROWS_SQL, {"cs": cs_id, "given": True})
        given = [_quoted(r) for r in cur.fetchall()]
        if not given:
            return None, False
        cur.execute(MATCHES_SQL, {"cs": cs_id})
        matches = [st.Match(season=season, fixture=int(r["fixture"]), round=r["round"], status=str(r["status_short"]), home=int(r["home"]),
                            away=int(r["away"]), home_goals=r["goals_home"], away_goals=r["goals_away"], pen_home=r["pen_home"],
                            pen_away=r["pen_away"]) for r in cur.fetchall()]
        answer = rl.rules_for(league, season)
        found = righted(given, matches, season=season, rules=answer.rules if isinstance(answer, rl.Coded) else None, decisions=st.load_decisions(league))
        if found is None:
            return None, False
        cur.execute(ROWS_SQL, {"cs": cs_id, "given": False})
        return found, _same(found.rows, [_quoted(r) for r in cur.fetchall()])


def complete(conn: psycopg.Connection[Any], cs_id: int, *, league: int, season: int, at: datetime) -> Righted | None:
    """After the provider's table of a season was asked for at ``at``: one snapshot more when it is not the season's. None when it is, or when the last one
    already says it. The caller commits."""
    found, told = read(conn, cs_id, league=league, season=season)
    if found is None or told:
        return None
    moment = at + AFTER
    clubs = [_team(r) for r in found.rows]
    ids = {int(p): int(i) for p, i in conn.execute("SELECT provider_team_id, id FROM core.teams WHERE provider_team_id = ANY(%s)", (clubs,)).fetchall()}
    marks = ", ".join(["%s"] * len(STANDING_COLUMNS))
    for r in found.rows:
        row = {**r, "competition_season_id": cs_id, "team_id": ids[_team(r)], "snapshot_at": moment, "payload_hash": None}
        conn.execute(f"INSERT INTO core.standings ({', '.join(STANDING_COLUMNS)}) VALUES ({marks}) ON CONFLICT DO NOTHING",
                     tuple(row[c] for c in STANDING_COLUMNS))
    conn.execute(
        "INSERT INTO audit.data_repairs (rule, entity, entity_id, provider_ref, field, before_value, after_value, reason, evidence) "
        "VALUES (%s, 'core.standings', %s, %s, 'newest snapshot', %s, %s, %s, %s)",
        (RULE, cs_id, league, "; ".join(WHY[w][0] for w in found.why), f"{len(found.rows)} rows at {moment.isoformat()}, {len(found.ours)} from the season's matches",
         "; ".join(WHY[w][1] for w in found.why),
         f"league={league} season={season} clubs={','.join(map(str, found.ours[:30]))}; the provider's snapshot is kept as it came"))
    log.info("standings.from_the_matches", league=league, season=season, why=",".join(found.why), rows=len(found.rows), ours=len(found.ours))
    return found


__all__ = ["AFTER", "AGREE", "MATCHES_SQL", "NUMBERS", "ROWS_SQL", "RULE", "SEASONS_SQL", "WHY", "Righted", "complete", "read", "righted", "suspect", "tallies"]
