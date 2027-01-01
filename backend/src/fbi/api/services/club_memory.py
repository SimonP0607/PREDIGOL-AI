"""C-21 and C-22 served (IA-673): the memory of a club, from the sheets the worker keeps (``intel.club_sheets``) and from the account of its last match (``intel.match_accounts``).
Read only, for the owner alone: nothing is worked out here but which third of the table a rival stands in, from the sheets of its competition."""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping, Sequence
from datetime import datetime, timedelta
from typing import Any, Final, cast

from fbi.api.contracts.intelligence import club_memory as c21
from fbi.api.contracts.intelligence.base import Freshness, ItemList, Missing
from fbi.api.contracts.intelligence.idea_picks import Competition, Match, Words
from fbi.api.contracts.intelligence.stats_profile import Ref
from fbi.api.envelope import Envelope, ok
from fbi.api.problem import ApiError
from fbi.api.repositories import Conn, Row, fetch_all, fetch_one
from fbi.api.services import competition_words
from fbi.api.services.aftermath import club_say, say
from fbi.api.services.aftermath.happened import named
from fbi.api.services.aftermath.seen import seen
from fbi.catalog.scopes import FRIENDLY_LEAGUES
from fbi.core.clock import now

NOTHING: Final = Missing(missing_reason="sin_datos")
NO_DIFFERENCE: Final = ("Sin diferencia clara", "No clear difference")
"""What «normal» is called of a line that has no league to be set against: a man who starts or does not."""
MOST_HINTS: Final = 2
SAME: Final[Mapping[str, str]] = {"over_1_5": "goles", "over_2_5": "goles", "over_3_5": "goles"}
"""The markets that say the same thing twice: of these only the one that stands apart most is told."""
FAVOURITE: Final = 0.50
RECENT: Final = timedelta(days=45)
"""Nobody «comes from» a match of longer ago."""
MET: Final = timedelta(days=365)
"""Two sides that met longer ago have changed: their past meetings are counted in the chronicle, and this one is not told as the last time."""
IN_PLAY: Final = timedelta(days=120)
"""A sheet whose competition ended longer than this before the club's newest one is of another season: a club that went up keeps the one of the second division (IA-709)."""
LEAST_RIVALS: Final = 3
"""Matches against a third of the table from which its record is told before a match."""

TEAM_SQL: Final = "SELECT id, name FROM core.teams WHERE id = %(t)s"
SHEETS_SQL: Final = """
SELECT DISTINCT ON (s.competition_id) s.competition_id, s.season, s.version, s.as_of, s.made_at, s.matches, s.content, c.name AS competition, c.country, c.flag_url
  FROM intel.club_sheets s JOIN core.competitions c ON c.id = s.competition_id WHERE s.team_id = %(t)s ORDER BY s.competition_id, s.season DESC, s.version DESC
"""
MATCH_SQL: Final = """
SELECT f.id, f.kickoff_at, cs.season, h.id AS home_id, h.name AS home, a.id AS away_id, a.name AS away, c.id AS competition_id, c.name AS competition, c.country, c.flag_url
  FROM core.fixtures f JOIN core.teams h ON h.id = f.home_team_id JOIN core.teams a ON a.id = f.away_team_id
  JOIN core.competition_seasons cs ON cs.id = f.competition_season_id JOIN core.competitions c ON c.id = cs.competition_id WHERE f.id = %(f)s
"""
TABLE_SQL: Final = """
SELECT DISTINCT ON (s.team_id) s.team_id, s.content FROM intel.club_sheets s WHERE s.competition_id = %(competition)s AND s.season = %(season)s ORDER BY s.team_id, s.version DESC
"""
LAST_SQL: Final = """
SELECT f.id AS fixture_id, f.kickoff_at, f.home_team_id = %(t)s AS at_home, h.id AS home_id, h.name AS home, w.id AS away_id, w.name AS away, c.name AS competition,
       c.country, c.id AS competition_id, c.provider_league_id AS league, r.goals_home, r.goals_away, r.reg_goals_home, r.reg_goals_away, r.pen_home, r.pen_away, a.unexpected, a.content
  FROM core.fixtures f JOIN core.fixture_results r ON r.fixture_id = f.id JOIN core.teams h ON h.id = f.home_team_id JOIN core.teams w ON w.id = f.away_team_id
  JOIN core.competition_seasons cs ON cs.id = f.competition_season_id JOIN core.competitions c ON c.id = cs.competition_id
  LEFT JOIN LATERAL (SELECT x.unexpected, x.content FROM intel.match_accounts x WHERE x.fixture_id = f.id AND x.kickoff_at = f.kickoff_at ORDER BY x.made_at DESC, x.id DESC LIMIT 1) a ON true
 WHERE (f.home_team_id = %(t)s OR f.away_team_id = %(t)s) AND f.status_group = 'finished' AND f.kickoff_at < %(before)s AND f.kickoff_at >= %(since)s
 ORDER BY f.kickoff_at DESC, f.id DESC LIMIT 1
"""
"""The last match of a side, with an account or without one: «it comes from» is never said of the one before the last."""
MET_SQL: Final = """
SELECT f.id AS fixture_id, f.kickoff_at, coalesce(f.is_neutral, false) AS neutral, h.id AS home_id, h.name AS home, w.id AS away_id, w.name AS away, c.name AS competition,
       c.country, c.id AS competition_id, c.provider_league_id AS league, r.goals_home, r.goals_away, r.reg_goals_home, r.reg_goals_away, r.pen_home, r.pen_away, a.unexpected, a.content,
       sh.expected_goals::float8 AS xg_home, sa.expected_goals::float8 AS xg_away, sh.shots_on_target AS on_target_home, sa.shots_on_target AS on_target_away
  FROM core.fixtures f JOIN core.fixture_results r ON r.fixture_id = f.id JOIN core.teams h ON h.id = f.home_team_id JOIN core.teams w ON w.id = f.away_team_id
  JOIN core.competition_seasons cs ON cs.id = f.competition_season_id JOIN core.competitions c ON c.id = cs.competition_id
  LEFT JOIN core.fixture_team_stats sh ON sh.fixture_id = f.id AND sh.team_side = 'home' AND sh.source = 'api-football'
  LEFT JOIN core.fixture_team_stats sa ON sa.fixture_id = f.id AND sa.team_side = 'away' AND sa.source = 'api-football'
  LEFT JOIN LATERAL (SELECT x.unexpected, x.content FROM intel.match_accounts x WHERE x.fixture_id = f.id AND x.kickoff_at = f.kickoff_at ORDER BY x.made_at DESC, x.id DESC LIMIT 1) a ON true
 WHERE ((f.home_team_id = %(one)s AND f.away_team_id = %(other)s) OR (f.home_team_id = %(other)s AND f.away_team_id = %(one)s)) AND f.status_group = 'finished'
   AND f.kickoff_at < %(before)s AND f.kickoff_at >= %(since)s
 ORDER BY (c.provider_league_id = ANY(%(friendly)s::int[])), f.kickoff_at DESC, f.id DESC LIMIT 1
"""
"""The last time the two met, whoever was at home - a friendly only when they met in nothing else -; with the figures of the match, that a meeting of before the accounts has too."""
PEOPLE_SQL: Final = "SELECT provider_player_id AS number, name FROM core.players WHERE provider_player_id = ANY(%(men)s::bigint[]) AND name IS NOT NULL"
TEAMS_SQL: Final = "SELECT id, name FROM core.teams WHERE id = ANY(%(ids)s::bigint[])"


def _words(pair: tuple[str, str]) -> Words:
    return Words(es=pair[0], en=pair[1])


def _line(code: str, label: tuple[str, str], told: tuple[str, str], sample: int, *, usual: tuple[str, str] | None = None, tag: str | None = None,
          proof: Sequence[float] | None = None, normal: tuple[str, str] | None = None) -> c21.MemoryLine:
    """``proof``: what was proved of the kind of a tendency, as the sheet carries it: how much remains, and between what and what. A line with no match of this season has no word but
    that one (IA-709)."""
    if tag is not None and not sample:
        tag, proof = "sin_muestra", None
    proven = None if proof is None else club_say.proven(*proof)
    name = None if tag is None else normal if tag == "normal" and normal is not None else club_say.TAGS[tag]
    return c21.MemoryLine(code=code, label=_words(label), told=_words(told), usual=NOTHING if usual is None else _words(usual), sample=sample, tag=cast(c21.Tag | None, tag),
                          tag_text=None if name is None else _words(name), proven=None if proven is None else _words(proven))


def _join(*pairs: tuple[str, str] | None) -> tuple[str, str]:
    kept = [p for p in pairs if p is not None]
    return " ".join(p[0] for p in kept), " ".join(p[1] for p in kept)


def _rivals(rows: Iterable[Mapping[str, Any]]) -> list[c21.MemoryLine]:
    return [_line(f"tercio_{r['third']}", club_say.THIRDS[r["third"]], club_say.record(r), r["n"], usual=club_say.usual_points(r["usual"]), tag=r["tag"]) for r in rows]


def _home_away(rows: Iterable[Mapping[str, Any]], league: bool) -> list[c21.MemoryLine]:
    return [_line(r["where"], club_say.WHERE[r["where"]], _join(club_say.record(r), club_say.worth(r["chances"], r["allowed"])), r["n"], usual=club_say.usual_points(r["usual"], league), tag=r["tag"])
            for r in rows]


def _markets(rows: Iterable[Mapping[str, Any]], league: bool) -> list[c21.MemoryLine]:
    return [_line(r["key"], club_say.market(r["key"], r["over"]), club_say.times(r["times"], r["n"]), r["n"], usual=club_say.of_100(r["usual"], league), tag=r["tag"]) for r in rows]


def _conditions(rows: Iterable[Mapping[str, Any]], league: bool) -> list[c21.MemoryLine]:
    return [_line(r["key"], club_say.CONDITIONS[r["key"]], club_say.record(r), r["n"], usual=club_say.usual_points(r["usual"], league), tag=r["tag"]) for r in rows]


Told = tuple[list[c21.MemoryLine], tuple[str, str] | None]
"""The lines of a block and what has to be said of all of them."""


def _both_seasons(counts: bool) -> tuple[str, str]:
    """That a block is told over this season and the one before; ``counts``: whether the sheet has just said that last season counts."""
    return club_say.TWO_SEASONS if counts else club_say.HERE_TOO


def _coach(c: Mapping[str, Any] | None, counts: bool) -> Told:
    if c is None:
        return [], None
    since, name = club_say.day(c["since"]), c.get("name") or "—"
    # a sheet is of one competition: he can have come in three days before in another one
    label = (f"Con {name}, desde el {since[0]} en esta competición", f"With {name}, in this competition since {since[1]}") if c["came_in"] else (f"Con {name}", f"With {name}")
    out = [_line("con_el", label, _join(club_say.record(c["with_him"]), club_say.worth(c["with_him"]["chances"], c["with_him"]["allowed"])), c["with_him"]["n"])]
    if c["before"] is not None:
        out.append(_line("antes", ("Antes de él", "Before him"), _join(club_say.record(c["before"]), club_say.worth(c["before"]["chances"], c["before"]["allowed"])), c["before"]["n"]))
    return out, _both_seasons(counts) if c["old"] else None


def _attack_defence(b: Mapping[str, Any], league: bool) -> Told:
    out = []
    for name in ("chances", "allowed"):
        r = b[name]
        if r["value"] is not None:
            told, usual = club_say.chances(r["value"], r["usual"], name == "chances", league)
            out.append(_line(name, club_say.CHANCES[name], told, r["n"], usual=usual, tag=r["tag"], proof=r["proven"]))
    for i, five in enumerate(b["fives"], start=1):
        label, told = club_say.stretch(five)
        out.append(_line(f"tramo_{i}", label, told, five["n"]))
    return out, club_say.FIVES if b["fives"] and len(out) > len(b["fives"]) else None


def _absences(b: Mapping[str, Any], people: Mapping[int, str], counts: bool) -> Told:
    """With each regular and without him. One nobody can name is told among the ones there is nothing to tell of."""
    out, nameless = [], 0
    for r in b["men"]:
        name = people.get(int(r["id"])) or r.get("name")
        if not name:
            nameless += 1
            continue
        without, with_him = club_say.record(r["without"]), club_say.record(r["with_him"])
        out.append(_line(f"sin_{r['id']}", (f"Sin {name}", f"Without {name}"), _join(without, (f"Con él: {with_him[0][0].lower()}{with_him[0][1:]}", f"With him: {with_him[1][0].lower()}{with_him[1][1:]}")),
                         r["without"]["n"], tag=r["tag"], normal=NO_DIFFERENCE))
    few = club_say.hardly_missed(b["few"] + nameless)
    if not out and few is None:
        return out, club_say.NO_LINE_UPS
    notes = [n for n in (_both_seasons(counts) if b["old"] and out else None, few) if n is not None]
    return out, _join(*notes) if notes else None


def _expected(e: Mapping[str, Any] | None, teams: Mapping[int, str], club: str) -> list[c21.MemoryLine]:
    if e is None:
        return []

    def given(r: Mapping[str, Any]) -> tuple[str, str]:
        rival = teams.get(int(r["rival"]), "")
        return say.given_to(r, {"home": club if r["home"] else rival, "away": rival if r["home"] else club})

    out = [_line(key, label, told, n) for key, (label, told, n) in zip(("lo_mas_probable", "favorito"), club_say.expected(e), strict=False)]
    return out + [_line(f"inesperado_{r['match']}", label, told, 1) for r, (label, told) in zip(e["unexpected"], club_say.surprises(e["unexpected"], teams, given), strict=True)]


def sheet(r: Mapping[str, Any], club: str, people: Mapping[int, str], teams: Mapping[int, str]) -> c21.ClubSheet:
    """A kept sheet in the words of the contract. Pure."""
    b, before = r["content"], r["content"]["before"]
    league = bool(b["table"])
    lines: Mapping[str, Told] = {
        "rivales": (_rivals(b["rivales"]), None if league else club_say.NO_TABLE), "casa_fuera": (_home_away(b["casa_fuera"], league), None), "mercados": (_markets(b["mercados"], league), None),
        "condiciones": (_conditions(b["condiciones"], league), None), "tecnico": _coach(b["tecnico"], bool(before["counts"])), "ataque_defensa": _attack_defence(b["ataque_defensa"], league),
        "ausencias": _absences(b["ausencias"], people, bool(before["counts"])), "lo_esperado": (_expected(b["lo_esperado"], teams, club), None)}
    why = None if before["counts"] or not before["matches"] or before["restart"] is None else club_say.RESTART[before["restart"]]
    return c21.ClubSheet(
        competition=Competition(id=int(r["competition_id"]), name=r["competition"], country=r["country"], flag_url=r["flag_url"]), season=int(r["season"]), version=r["version"], as_of=r["as_of"],
        made_at=r["made_at"], matches=int(r["matches"]), record=_words(club_say.record(b["record"])),
        before=c21.SeasonBefore(season=int(before["season"]), matches=int(before["matches"]), counts=bool(before["counts"]), text=None if why is None else _words(why)),
        blocks=[c21.MemoryBlock(key=cast(c21.BlockKey, key), title=_words(title), note=None if lines[key][1] is None else _words(cast(tuple[str, str], lines[key][1])),
                                lines=ItemList[c21.MemoryLine](items=lines[key][0], missing_reason=None if lines[key][0] else "sin_datos")) for key, title in club_say.BLOCKS.items()])


def _people(conn: Conn, contents: Iterable[Mapping[str, Any]]) -> dict[int, str]:
    men = sorted({int(r["id"]) for c in contents for r in c["ausencias"]["men"]})
    return {int(p["number"]): name for p in fetch_all(conn, PEOPLE_SQL, {"men": men}) if (name := named(p["name"])) is not None} if men else {}


def _teams(conn: Conn, contents: Iterable[Mapping[str, Any]]) -> dict[int, str]:
    ids = sorted({int(r["rival"]) for c in contents if c["lo_esperado"] is not None for r in c["lo_esperado"]["unexpected"]})
    return {int(t["id"]): str(t["name"]) for t in fetch_all(conn, TEAMS_SQL, {"ids": ids})} if ids else {}


def in_play(rows: Sequence[Row]) -> list[Row]:
    """The sheets of what a club plays now, the one with most matches first. Out of season, the ones of the season that ended."""
    newest = max((r["as_of"] for r in rows), default=None)
    return sorted((r for r in rows if newest - r["as_of"] <= IN_PLAY), key=lambda r: (-int(r["matches"]), int(r["competition_id"])))


def private_team(conn: Conn, team_id: int) -> Envelope[c21.ClubMemory]:
    team = fetch_one(conn, TEAM_SQL, {"t": team_id})
    if team is None:
        raise ApiError(404, "not_found", "no such team")
    rows = in_play(fetch_all(conn, SHEETS_SQL, {"t": team_id}))
    contents = [r["content"] for r in rows]
    people, teams = _people(conn, contents), _teams(conn, contents)
    made = [sheet(r, str(team["name"]), people, teams) for r in rows]
    return ok(c21.ClubMemory(freshness=Freshness(generated_at=now(), stale=False), team=Ref(id=int(team["id"]), name=str(team["name"])),
                             sheets=ItemList[c21.ClubSheet](items=made, missing_reason=None if made else "sin_datos")))


# ── what it leaves for the chronicle of a match ───────────────────────────────────────────────────

def thirds(sheets: Mapping[int, Mapping[str, Any]]) -> dict[int, str]:
    """The third of the table each club stands in, from the records of the sheets of a competition: points, goal difference and goals."""
    def rank(club: int) -> tuple[float, ...]:
        r = sheets[club]["record"]
        return (-(3 * r["won"] + r["drawn"]), -(float(r["scored"] or 0) - float(r["conceded"] or 0)) * r["n"], -float(r["scored"] or 0) * r["n"], club)

    order, k = sorted(sheets, key=rank), round(len(sheets) / 3)
    return {club: "alto" if i < k else "bajo" if i >= len(order) - k else "medio" for i, club in enumerate(order)}


def _score(r: Mapping[str, Any]) -> tuple[int, int]:
    """Its goals and theirs, at the very end."""
    home, away = int(r["goals_home"]), int(r["goals_away"])
    return (home, away) if r["at_home"] else (away, home)


def last_match(r: Mapping[str, Any], competition: int | None = None) -> tuple[str, str]:
    """The last match of a side, as facts: the score from the result and, when the match has its account, what the page saw before it and what the side did in it. ``competition``: the
    one of the match it is told before; another one is named."""
    c, side = r["content"], "home" if r["at_home"] else "away"
    f = None if c is None or c["surprise"] is None else c["surprise"]["favourite"]
    figures = {} if c is None else {s["key"]: s[side] for s in c["happened"]["stats"]}
    clear = f if f is not None and f["p"] >= FAVOURITE else None
    shootout = None if r["pen_home"] is None or r["pen_away"] is None else (int(r["pen_home"]), int(r["pen_away"]))
    own, theirs = _score(r)
    return club_say.last_match(own=own, theirs=theirs, rival=str(r["away"] if r["at_home"] else r["home"]), at_home=bool(r["at_home"]),
                               of=_of(r, competition),
                               extra=(r["goals_home"], r["goals_away"]) != (r["reg_goals_home"], r["reg_goals_away"]),
                               shootout=shootout if shootout is None or r["at_home"] else (shootout[1], shootout[0]), favourite=None if clear is None else clear["side"] == side,
                               p=None if f is None else float(f["p"]), shots=figures.get("shots"), on_target=figures.get("on_target"), ball=figures.get("possession"))


def _plainest(rows: Iterable[Mapping[str, Any]]) -> list[Mapping[str, Any]]:
    """The markets that stand apart from their league, the furthest first by what chance would do with those matches, and one of each thing."""
    def far(r: Mapping[str, Any]) -> float:
        n, usual = float(r["n"]), float(r["usual"])
        return abs(float(r["times"]) / n - usual) / max(1e-9, math.sqrt(usual * (1 - usual) / n))

    told: dict[str, Mapping[str, Any]] = {}
    for r in sorted((r for r in rows if r["tag"] == "indicio" and r["n"] and r["usual"] is not None), key=far, reverse=True):
        told.setdefault(SAME.get(r["key"], r["key"]), r)
    return list(told.values())[:MOST_HINTS]


def sentences(content: Mapping[str, Any] | None, last: Mapping[str, Any] | None, third_of_rival: str | None, competition: int | None = None) -> list[c21.MemorySentence]:
    """Its last match as a fact, its tendencies by their name and, as plain counts, the lines that stand apart most plainly and its record against the third its rival is in."""
    told: list[tuple[str, tuple[str, str]]] = [("ultimo_partido", last_match(last, competition))] if last is not None else []
    if content is not None:
        told += [("tendencia", club_say.tendency(name, r["value"], r["usual"])) for name in ("chances", "allowed")
                 if (r := content["ataque_defensa"][name])["tag"] == "tendencia" and r["value"] is not None and r["usual"] is not None]
        told += [("conteo", club_say.counted(r["key"], r["over"], r["times"], r["n"], r["usual"], bool(content["table"]))) for r in _plainest(content["mercados"])]
        told += [("conteo", club_say.against(r["third"], r)) for r in content["rivales"] if r["third"] == third_of_rival and r["n"] >= LEAST_RIVALS]
    return [c21.MemorySentence(kind=cast(c21.SentenceKind, kind), text=_words(text)) for kind, text in told]


def _of(r: Mapping[str, Any], competition: int | None) -> tuple[str, str] | None:
    """How the competition of a past match is called beside it, when it is not the one of the match it is told before: by the name the page gives it («EFL Cup», not «League Cup»)."""
    if r["league"] in FRIENDLY_LEAGUES:
        return "amistoso", "friendly"
    return None if competition is None or r["competition_id"] == competition else competition_words.told(r["competition"], r["country"])


def _figures(r: Mapping[str, Any]) -> dict[str, Any]:
    """What a meeting of before the accounts has of its figures, in the shape of the account's."""
    went_on = r["pen_home"] is not None or (r["goals_home"], r["goals_away"]) != (r["reg_goals_home"], r["reg_goals_away"])
    goals = {"home": r["goals_home"], "away": r["goals_away"]}
    return {"result": goals | ({"final": goals} if went_on else {}), "events": None, "stats": [{"key": k, "home": r.get(f"{k}_home"), "away": r.get(f"{k}_away")} for k in ("xg", "on_target")]}


def meeting(r: Mapping[str, Any], competition: int | None = None, *, before: datetime) -> c21.Meeting:
    """The last time the two met, as facts (IA-705), told before the match of ``before``: the owner asked for what a match leaves to be taken into account «sea con estos dos mismos equipos» as well as club by club."""
    teams, c = {"home": str(r["home"]), "away": str(r["away"])}, r["content"]
    goals, kicks = (int(r["goals_home"]), int(r["goals_away"])), None if r["pen_home"] is None or r["pen_away"] is None else (int(r["pen_home"]), int(r["pen_away"]))
    told = [club_say.met(home=teams["home"], away=teams["away"], goals=goals, on=r["kickoff_at"], before=before, neutral=bool(r["neutral"]), of=_of(r, competition),
                         extra=goals != (r["reg_goals_home"], r["reg_goals_away"]), shootout=kicks)]
    was = None if c is None else c["surprise"]
    if c is not None and was is not None:
        f, least = was["favourite"], was["least"]
        if f is not None:
            told.append(club_say.seen_before(teams[f["side"]] if f["p"] >= FAVOURITE else None, float(f["p"])))
        if was["unexpected"] and least is not None:
            told.append(say.unexpected(least, teams))
    there, _ = seen({"market": "1X2", "outcome": "home"}, _figures(r) if c is None else c["happened"], teams)
    if there is not None:
        told.append(there)
    return c21.Meeting(fixture_id=int(r["fixture_id"]), kickoff_at=r["kickoff_at"], competition=r["competition"], home=Ref(id=int(r["home_id"]), name=teams["home"]),
                       away=Ref(id=int(r["away_id"]), name=teams["away"]), home_goals=goals[0], away_goals=goals[1],
                       unexpected=NOTHING if r["unexpected"] is None else bool(r["unexpected"]), sentences=[_words(t) for t in told])


def side_memory(team: Ref, content: Mapping[str, Any] | None, last: Mapping[str, Any] | None, third_of_rival: str | None, competition: int | None = None, *,
                met: int | None = None) -> c21.SideMemory:
    """``met``: the match told as the last time the two met. A side whose last match it was does not tell it twice."""
    told = sentences(content, None if last is not None and met == int(last["fixture_id"]) else last, third_of_rival, competition)
    was: c21.LastMatch | Missing = NOTHING
    if last is not None:
        rival = (last["away_id"], last["away"]) if last["at_home"] else (last["home_id"], last["home"])
        own, theirs = _score(last)
        was = c21.LastMatch(fixture_id=int(last["fixture_id"]), kickoff_at=last["kickoff_at"], competition=last["competition"], rival=Ref(id=int(rival[0]), name=str(rival[1])),
                            at_home=bool(last["at_home"]), own=own, theirs=theirs, unexpected=NOTHING if last["unexpected"] is None else bool(last["unexpected"]))
    return c21.SideMemory(team=team, last=was, sentences=ItemList[c21.MemorySentence](items=told, missing_reason=None if told else "sin_datos"))


def match_memory(r: Row, sheets: Mapping[int, Mapping[str, Any]], last: Mapping[int, Mapping[str, Any] | None], met: Mapping[str, Any] | None = None, *, moment: datetime) -> c21.MatchMemory:
    """What the two sides bring to a match, from their sheets and the account of their last one, and the last time they met. Pure."""
    place, there = thirds(sheets), None if met is None else int(met["fixture_id"])
    home, away = Ref(id=int(r["home_id"]), name=str(r["home"])), Ref(id=int(r["away_id"]), name=str(r["away"]))
    return c21.MatchMemory(
        freshness=Freshness(generated_at=moment, stale=False),
        match=Match(fixture_id=int(r["id"]), kickoff_at=r["kickoff_at"], competition=Competition(id=int(r["competition_id"]), name=r["competition"], country=r["country"], flag_url=r["flag_url"]),
                    home=home, away=away),
        between=None if met is None else meeting(met, int(r["competition_id"]), before=r["kickoff_at"]),
        home=side_memory(home, sheets.get(home.id), last.get(home.id), place.get(away.id), int(r["competition_id"]), met=there),
        away=side_memory(away, sheets.get(away.id), last.get(away.id), place.get(home.id), int(r["competition_id"]), met=there))


def private_match(conn: Conn, fixture_id: int) -> Envelope[c21.MatchMemory]:
    r = fetch_one(conn, MATCH_SQL, {"f": fixture_id})
    if r is None:
        raise ApiError(404, "not_found", "no such match")
    sheets: dict[int, Mapping[str, Any]] = {int(s["team_id"]): s["content"] for s in fetch_all(conn, TABLE_SQL, {"competition": r["competition_id"], "season": r["season"]})}
    last: dict[int, Mapping[str, Any] | None] = {int(r[k]): fetch_one(conn, LAST_SQL, {"t": r[k], "before": r["kickoff_at"], "since": r["kickoff_at"] - RECENT}) for k in ("home_id", "away_id")}
    met = fetch_one(conn, MET_SQL, {"one": r["home_id"], "other": r["away_id"], "before": r["kickoff_at"], "since": r["kickoff_at"] - MET, "friendly": sorted(FRIENDLY_LEAGUES)})
    return ok(match_memory(r, sheets, last, met, moment=now()))


__all__: Sequence[str] = ["in_play", "last_match", "match_memory", "meeting", "private_match", "private_team", "sentences", "sheet", "side_memory", "thirds"]
