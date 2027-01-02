"""⚽ Partidos y equipos (UX-605): what the reader follows, and everything the page knows of a team and its match - where it is shown, who plays, who does not, how it
arrives, its league's table, its news. Never a price, a probability nor who will win.

A question about a team ends here with its card (``say_team``); from it, each thing is one button. What is said is what the page says, read by the page's own functions."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Final

from psycopg.rows import dict_row

from fbi.api.bot import tv
from fbi.api.bot.turn import DASH, Turn, does, ids, may_see, points, press, who
from fbi.api.errors import ApiError
from fbi.api.services import absence_words, center, competition_words, news_v2, player_leaders
from fbi.api.services.news_v2 import Filters
from fbi.core import match_state
from fbi.core.suggestions import KNOWN_LEAGUES, SUGGESTED_LEAGUES
from fbi.customer import bot_teams, favorites, push
from fbi.customer.bot_help import nearly
from fbi.customer.bot_say import Key, b, e
from fbi.customer.db import CustomerError
from fbi.messaging.templates import MONTHS

MATCHES_SHOWN: Final = 8
TEAMS_SHOWN: Final = 6
FORM: Final = 5
TABLE_SHOWN: Final = 8
LEADERS_SHOWN: Final = 8
NEWS_SHOWN: Final = 4
MEETINGS: Final = 5
LINEUPS_BEFORE: Final = timedelta(hours=1)
"""How long before the match the line-ups usually come out."""
WAY: Final[Mapping[str, str]] = {"W": "✅", "D": "\u2796", "L": "❌"}


@dataclass(frozen=True, slots=True)
class Fixture:
    """A match, with what its answers name: its teams, its league and whether it has been played."""

    id: int
    kickoff_at: datetime
    status: str
    home: bot_teams.Team
    away: bot_teams.Team
    competition_id: int
    competition: str
    country: str | None
    league: int
    season: int
    goals: tuple[int, int] | None

    @property
    def over(self) -> bool:
        return self.status in match_state.FINISHED

    def other(self, team_id: int) -> bot_teams.Team:
        return self.away if team_id == self.home.id else self.home


FIXTURE_SQL: Final = """
SELECT f.id, f.kickoff_at, f.status_short, f.competition_season_id, c.id AS competition_id, c.name AS competition, c.country, c.provider_league_id,
       th.id AS home_id, th.name AS home, COALESCE(th.is_national, false) AS home_national, th.country AS home_country,
       ta.id AS away_id, ta.name AS away, COALESCE(ta.is_national, false) AS away_national, ta.country AS away_country, r.goals_home, r.goals_away
  FROM core.fixtures f
  JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
  JOIN core.competitions c ON c.id = cs.competition_id
  JOIN core.teams th ON th.id = f.home_team_id
  JOIN core.teams ta ON ta.id = f.away_team_id
  LEFT JOIN core.fixture_results r ON r.fixture_id = f.id
 WHERE f.id = %s
"""


def fixture(turn: Turn, fixture_id: int) -> Fixture | None:
    with turn.conn.cursor(row_factory=dict_row) as cur:
        r = cur.execute(FIXTURE_SQL, (fixture_id,)).fetchone()
    if r is None:
        return None
    return Fixture(int(r["id"]), r["kickoff_at"], str(r["status_short"]), bot_teams.Team(int(r["home_id"]), str(r["home"]), bool(r["home_national"]), r["home_country"]),
                   bot_teams.Team(int(r["away_id"]), str(r["away"]), bool(r["away_national"]), r["away_country"]), int(r["competition_id"]), str(r["competition"]), r["country"],
                   int(r["provider_league_id"]), int(r["competition_season_id"]), None if r["goals_home"] is None else (int(r["goals_home"]), int(r["goals_away"])))


def called(turn: Turn, team: bot_teams.Team) -> str:
    return bot_teams.called(team, turn.locale)


def _called(turn: Turn, team_id: int, name: str) -> str:
    """The same, of a team another answer names."""
    found = bot_teams.team(turn.conn, team_id)
    return name if found is None else called(turn, found)


def versus(turn: Turn, f: Fixture) -> str:
    """«Junior \u2013 Atlético Nacional», as every page writes it."""
    return f"{called(turn, f.home)} {DASH} {called(turn, f.away)}"


def scored(turn: Turn, f: Fixture) -> str:
    """«Junior 2-1 Atlético Nacional»; the match alone while it has no score."""
    return versus(turn, f) if f.goals is None else f"{called(turn, f.home)} {f.goals[0]}{DASH}{f.goals[1]} {called(turn, f.away)}"


def league(turn: Turn, name: str, country: str | None) -> str:
    return competition_words.told(name, country)[0 if turn.locale == "es" else 1]


def _hour_said(turn: Turn, m: Mapping[str, Any]) -> str | None:
    """What a league has not said yet of when a match is, by the rule of every screen; None when it is all known."""
    return "mt_no_hour" if m["status_short"] == "TBD" else "mt_unsaid" if bot_teams.unsaid(turn.conn, m, turn.at) else None


def when_of(turn: Turn, m: Mapping[str, Any]) -> str:
    """«mañana a las 8:20 pm»; the day alone while its hour is not known, and «hacia el sábado 23 de enero» while neither is."""
    lacks = _hour_said(turn, m)
    if lacks is None:
        return turn.when(m["kickoff_at"])
    return turn.day(m["kickoff_at"]) if lacks == "mt_no_hour" else turn.t["e_around"].format(day=turn.day(m["kickoff_at"]))


def _row(f: Fixture) -> Mapping[str, Any]:
    return {"id": f.id, "status_short": f.status, "kickoff_at": f.kickoff_at, "competition_season_id": f.season}


def when_is(turn: Turn, fixture_id: int, kickoff_at: datetime) -> str:
    """The same, of a match only its id is known of."""
    f = fixture(turn, fixture_id)
    return turn.when(kickoff_at) if f is None else when_of(turn, _row(f))


def seeing(turn: Turn) -> bool:
    """Whether this reader may be told of matches; if not, the way in has been said."""
    return who(turn) is not None and may_see(turn)


# ── the door ────────────────────────────────────────────────────────────────

@does("g", door="football")
def _mine(turn: Turn, _: str) -> None:
    """What they follow and when each one plays, the nearest first."""
    if not seeing(turn):
        return
    assert turn.reader is not None
    mine = favorites.chosen(turn.conn, turn.reader.user_id)
    find = [turn.key("k_mt_find", "g.b"), turn.key("k_mt_table", "g.t")]
    days = [turn.key("k_mt_today", "d"), turn.key("k_mt_tomorrow", "d1")]
    if mine is None or not (mine.teams or mine.leagues):
        turn.say(turn.said("mt_none"), [turn.key("k_follow", page="/profile/football", main=True)], days, find, [turn.back])
        return
    coming = []
    for t in (bot_teams.team(turn.conn, i) for i in mine.teams):
        if t is not None:
            m, was = bot_teams.next_match(turn.conn, t.id, at=turn.at), _ended_today(turn, t)
            first = was or m
            coming.append((first is None, first["kickoff_at"] if first else turn.at, t.name, t, m, was))
    coming.sort(key=lambda x: x[:3])
    lines = [turn.said("mt_one", team=called(turn, t), when=_said_of(turn, t, m, was)) for *_, t, m, was in coming[:TEAMS_SHOWN]]
    if len(coming) > TEAMS_SHOWN:
        lines.append(turn.said("mt_more", n=len(coming) - TEAMS_SHOWN))
    blocks = [f"{turn.bold('mt_follow_1' if len(coming) == 1 else 'mt_follow', n=len(coming))}\n{points(lines)}"] if coming else [turn.bold("mt_no_team")]
    if mine.leagues:
        rows = turn.conn.execute("SELECT name, country FROM core.competitions WHERE id = ANY(%s) ORDER BY tier, name", (list(mine.leagues),)).fetchall()
        blocks.append(turn.said("mt_leagues", leagues=turn.joined([competition_words.said(str(n), c)[0 if turn.locale == "es" else 1] for n, c in rows][:4])))
    turn.say("\n\n".join(blocks), days, find, [turn.key("k_mt_follow", "g.a"), turn.key("k_mt_stop", "g.u")], [turn.key("k_mt_calendar", "g.c")], [turn.back])


def _ended_today(turn: Turn, t: bot_teams.Team) -> Mapping[str, Any] | None:
    """The match a team has already played today."""
    m = bot_teams.last_match(turn.conn, t.id, at=turn.at)
    return m if m is not None and m["kickoff_at"].astimezone(turn.zone).date() == turn.at.astimezone(turn.zone).date() else None


def _said_of(turn: Turn, t: bot_teams.Team, m: Mapping[str, Any] | None, was: Mapping[str, Any] | None) -> str:
    """«mañana a las 8:20 pm con Atlético Nacional», «jugando ahora», «ganó hoy 2-1 a Westerlo», «sin partidos programados»."""
    if was is not None:
        way, score, rival = _ended(turn, t, was)
        ended = turn.t[{"W": "mt_today_won", "D": "mt_today_drawn", "L": "mt_today_lost"}[way]].format(score=score, rival=rival)
        return ended if m is None else turn.t["mt_after"].format(ended=ended, when=_said_of(turn, t, m, None))
    if m is None:
        return turn.t["mt_when_none"]
    sides = bot_teams.sides(m, turn.locale)
    rival = sides[1] if sides[0] == called(turn, t) else sides[0]
    if m["status_short"] in match_state.IN_PLAY or m["kickoff_at"] <= turn.at:
        return turn.t["mt_when_now"].format(rival=rival)
    return turn.t["mt_when"].format(when=when_of(turn, m), rival=rival)


@does("g.b", door="football")
def _find(turn: Turn, _: str) -> None:
    if seeing(turn):
        turn.say(turn.said("mt_which"), ask=turn.t["mt_which_hint"])


@does("g.a", door="football")
def _follow_another(turn: Turn, _: str) -> None:
    if seeing(turn):
        turn.say(turn.said("mt_which_follow"), ask=turn.t["mt_which_hint"])


@does("g.c", door="football")
def _calendar(turn: Turn, _: str) -> None:
    turn.say(f"{turn.bold('mt_calendar')}\n{turn.said('mt_calendar_how')}", [turn.key("k_mt_calendar_make", page="/profile/football", main=True)], [turn.key("k_d_football", "g"), turn.back])


# ── a day ───────────────────────────────────────────────────────────────────

@does("d", door="football")
def _today(turn: Turn, _: str) -> None:
    _day(turn, 0)


@does("d1", door="football")
def _tomorrow(turn: Turn, _: str) -> None:
    _day(turn, 1)


def _day(turn: Turn, ahead: int) -> None:
    """What is played today - from now on - or tomorrow, whoever the reader follows: theirs first."""
    if not seeing(turn):
        return
    assert turn.reader is not None
    since, until = push.day_bounds(push.local_day(turn.at, turn.reader.timezone) + timedelta(days=ahead), turn.reader.timezone)
    found = bot_teams.day_matches(turn.conn, since if ahead else turn.at, until, limit=MATCHES_SHOWN, user_id=turn.reader.user_id, playing=not ahead)
    see = [turn.key("k_see_matches", page="/matches", main=True)]
    name = "day_1" if ahead else "day"
    if not found:
        turn.say(turn.said(f"{name}_0"), see, [turn.key("k_d_football", "g"), turn.back])
        return
    lines = [turn.bold(name), *(_line(turn, m) for m in sorted(found, key=lambda m: (m["kickoff_at"], m["id"])))]
    if int(found[0]["total"]) > len(found):
        lines += ["", turn.said("more", n=int(found[0]["total"]) - len(found))]
    turn.say("\n".join(lines), see, [turn.key("k_d_football", "g"), turn.back])


def _line(turn: Turn, m: Mapping[str, Any]) -> str:
    status = str(m["status_short"])
    said = bot_teams.versus(m, turn.locale)
    if status in match_state.POSTPONED:
        return f"{e(said)}, {turn.t['put_off']}"
    if status == "TBD":
        return f"{e(said)}, {turn.t['mt_hour_later']}"
    return f"{e(said)}, {turn.t['live']}" if status in match_state.IN_PLAY else f"{turn.clock(m['kickoff_at'])}  {e(said)}"


# ── a team ──────────────────────────────────────────────────────────────────

def plays(turn: Turn, q: bot_teams.Question) -> bool:
    """The answer to a question about a team. False when nobody is called so: the help may know what it is about."""
    found, rival = look(turn, q)
    if not found:
        return False
    turn.door = "football"
    if seeing(turn):
        say_team(turn, found[0], q=q, rival=rival, others=[] if rival else found[1:])
    return True


def look(turn: Turn, q: bot_teams.Question) -> tuple[list[bot_teams.Team], bot_teams.Team | None]:
    r = turn.reader
    return bot_teams.about(turn.conn, q, user_id=r.user_id if r else None, zone=r.timezone if r else None, at=turn.at)


def say_team(turn: Turn, team: bot_teams.Team, *, q: bot_teams.Question | None = None, rival: bot_teams.Team | None = None, others: Sequence[bot_teams.Team] = ()) -> None:
    """When a team plays and how its last match ended, with everything else at one tap."""
    assert turn.reader is not None
    card = bot_teams.card(turn.conn, team, turn.t, locale=turn.locale, zone=turn.zone, zone_name=str(turn.zone), form=turn.form(), at=turn.at, q=q, rival=rival)
    lines = [b(card.title), *(e(line) for line in card.lines)]
    match = card.match_id
    rows: list[list[Key]] = [[turn.key("k_see_match", page=f"/matches/{match}", main=True)]] if match is not None else []
    if match is not None:
        rows.append([turn.key("k_mt_where", f"g.v:{match}"), turn.key("k_mt_out", f"g.q:{match}")])
    if rival is None:
        rows.append([turn.key("k_mt_form", f"g.f:{team.id}", team=called(turn, team)), turn.key("k_mt_news", f"g.n:{team.id}")])
        mine = favorites.chosen(turn.conn, turn.reader.user_id)
        if mine is None or team.id not in mine.teams:
            rows.append([turn.key("k_e_follow", f"ef:{team.id}")])
    elif match is not None:
        rows.append([turn.key("k_mt_meetings", f"g.h:{match}")])
    turn.say("\n".join(lines), *rows, [*([turn.key("k_e_other", f"eo:{','.join(str(x.id) for x in others)}")] if others else []), turn.back])


@does("e", door="football")
def _team(turn: Turn, rest: str) -> None:
    team = next((bot_teams.team(turn.conn, i) for i in ids(rest)[:1]), None)
    if team is None:
        press(turn, "m")
    elif seeing(turn):
        say_team(turn, team)


@does("eo", door="football")
def _which_team(turn: Turn, rest: str) -> None:
    """«No es ese»: the other teams with that name, each with its country."""
    found = [x for x in (bot_teams.team(turn.conn, i) for i in ids(rest)[:bot_teams.OTHERS]) if x is not None]
    if not found:
        press(turn, "m")
        return
    turn.say(turn.said("e_which"), *[[Key(bot_teams.of_country(x, turn.locale), data=f"e:{x.id}")] for x in found], [turn.back])


@does("ef", door="football")
def _follow(turn: Turn, rest: str) -> None:
    """One more team in what the reader follows, with what they had - or with what was suggested to them, if they had not chosen."""
    r, team = who(turn), next((bot_teams.team(turn.conn, i) for i in ids(rest)[:1]), None)
    if r is None or team is None:
        return
    mine = favorites.chosen(turn.conn, r.user_id) or favorites.suggested(turn.conn)
    try:
        favorites.replace(r.user_id, mine.leagues, [*mine.teams, team.id], at=turn.at)
    except CustomerError:
        turn.say(turn.said("e_too_many"), [turn.key("k_mt_stop", "g.u")], [turn.back])
        return
    turn.say(turn.said("e_followed", team=called(turn, team)), [turn.key("k_d_football", "g"), turn.back])


@does("g.u", door="football")
def _stop(turn: Turn, _: str) -> None:
    """Which one they no longer want to follow."""
    r = who(turn)
    if r is None:
        return
    mine = favorites.chosen(turn.conn, r.user_id)
    found = [t for t in (bot_teams.team(turn.conn, i) for i in (mine.teams if mine else ())) if t is not None]
    if not found:
        turn.say(turn.said("mt_none"), [turn.key("k_follow", page="/profile/football", main=True)], [turn.back])
        return
    keys = [Key(called(turn, t), data=f"g.x:{t.id}") for t in found]
    turn.say(turn.said("mt_stop"), *[keys[i:i + 2] for i in range(0, len(keys), 2)], [turn.key("k_d_football", "g"), turn.back])


@does("g.x", door="football")
def _stopped(turn: Turn, rest: str) -> None:
    r, team = who(turn), next((bot_teams.team(turn.conn, i) for i in ids(rest)[:1]), None)
    if r is None or team is None:
        return
    mine = favorites.chosen(turn.conn, r.user_id)
    if mine is not None and team.id in mine.teams:
        favorites.replace(r.user_id, mine.leagues, [i for i in mine.teams if i != team.id], at=turn.at)
    turn.say(turn.said("mt_stopped", team=called(turn, team)), [turn.key("k_mt_again", f"ef:{team.id}")], [turn.key("k_d_football", "g"), turn.back])


# ── what is asked in words ──────────────────────────────────────────────────

AROUND: Final = """
alineacion alineaciones alinean titulares once inicial nomina bajas lesionado lesionados lesionada lesionadas suspendido suspendidos ausentes ausencias faltan falta pierde pierden canal canales tv tele
donde quien quienes dan veo ver vemos pasan sale transmiten transmite televisan television historial cara entre ellos ellas enfrentamientos les ido viene vienen llega llegan anda andan racha forma ultimos
ultimas cinco partidos resultados tabla posiciones clasificacion puesto puntos goleador goleadores maximo maximos artilleros noticia noticias rumores fichajes dice dicen hay ya tiene tienen que en la el los las
de del se me con por al hoy manana sobre como esta estan va van quiero saber muestrame dame ligas liga grupo grupos lineup lineups starting eleven xi injured injuries suspended out missing where watch channel show
shows form last five matches results head to standings table league scorers top news about of for who is are the what s who's
"""
SPOKEN: Final = frozenset(AROUND.split())
"""The words these questions are made with: what is left is the name."""
LEAGUES: Final[Mapping[str, int]] = {
    "betplay": 239, "liga betplay": 239, "liga colombiana": 239, "liga de colombia": 239, "futbol colombiano": 239, "liga aguila": 239, "primera a": 239, "torneo betplay": 240, "copa betplay": 241,
    "champions": 2, "la champions": 2, "champions league": 2, "libertadores": 13, "copa libertadores": 13, "sudamericana": 11, "copa sudamericana": 11, "europa league": 3, "conference": 848,
    "conference league": 848, "premier": 39, "premier league": 39, "liga inglesa": 39, "laliga": 140, "la liga": 140, "liga espanola": 140, "liga de espana": 140, "serie a": 135, "liga italiana": 135,
    "bundesliga": 78, "liga alemana": 78, "ligue 1": 61, "liga francesa": 61, "mundial": 1, "world cup": 1, "eliminatorias": 34, "liga argentina": 128, "brasileirao": 71, "liga brasilena": 71,
    "liga mx": 262, "liga mexicana": 262, "mls": 253, "liga portuguesa": 94, "eredivisie": 88, "liga holandesa": 88, "liga arabe": 307, "liga saudi": 307}
"""The leagues as they are called here, by the number their source gives them: «la betplay», «la premier»."""
ALL_LEAGUES_SQL: Final = "SELECT id, name, country, provider_league_id, tier FROM core.competitions WHERE is_tracked"


def league_named(turn: Turn, name: str) -> int | None:
    """The league somebody names, by how it is called here, by its own name or by almost it."""
    said = " ".join(bot_teams.words(name))
    if len(said) < 3:
        return None
    known = LEAGUES.get(said) or next((n for x, n in LEAGUES.items() if len(said) >= 5 and nearly(said, x)), None)
    rows = turn.conn.execute(ALL_LEAGUES_SQL).fetchall()
    if known is not None:
        return next((int(r[0]) for r in rows if r[3] == known), None)

    def fits(row: Any) -> int:
        names = {" ".join(bot_teams.words(x)) for x in (str(row[1]), *competition_words.told(str(row[1]), row[2]))}
        whole = set(said.split())
        return 3 if said in names else 2 if any(whole <= set(x.split()) for x in names) and len(said) >= 5 else 0

    order = {n: i for i, n in enumerate(KNOWN_LEAGUES)}
    best = min(((-fits(r), order.get(r[3], len(order)), r[4] or 99, int(r[0])) for r in rows if fits(r)), default=None)
    return None if best is None else best[3]


def _name_in(said: str) -> str:
    """What is left of a question without the words it is made with: «el nacional de uruguay» keeps its «de»."""
    found = bot_teams.words(said)
    kept = [w not in SPOKEN for w in found]
    return " ".join(w for i, w in enumerate(found) if kept[i] or (w in ("de", "del") and 0 < i < len(found) - 1 and kept[i - 1] and kept[i + 1]))


def about(turn: Turn, kind: str, said: str) -> bool:
    """A thing asked in words of a team or a league: where it is shown, who plays, who is out, how it arrives, a table, its scorers, its news. False when what it names is
    nobody's: the help may know what it is about."""
    name, spoken = _name_in(said), " ".join(bot_teams.words(said))
    if kind in ("table", "scorers"):
        return _of_a_league(turn, kind, name, spoken)
    q = bot_teams.named(name) if name else None
    found, rival = look(turn, q) if q is not None else ([], None)
    if q is not None and not found:
        return False
    if turn.reader is None and not found:
        return False
    turn.door = "football"
    if not seeing(turn):
        return True
    if not found:
        _whose(turn, kind)
        return True
    _tell(turn, kind, found[0], rival)
    return True


def _of_a_league(turn: Turn, kind: str, name: str, spoken: str) -> bool:
    """«Tabla de la betplay», «goleadores de la premier», «en qué puesto va Junior»; without a name, which one."""
    after = spoken.rsplit(" de ", 1)[-1] if " de " in spoken else name
    found = league_named(turn, after.removeprefix("la ")) or league_named(turn, after) or (league_named(turn, name) if name else None)
    team = None
    if found is None and name:
        q = bot_teams.named(name)
        team = next(iter(look(turn, q)[0] if q is not None else []), None)
        if team is None:
            return False
        m = bot_teams.next_match(turn.conn, team.id, at=turn.at) or bot_teams.last_match(turn.conn, team.id, at=turn.at)
        f = fixture(turn, int(m["id"])) if m is not None else None
        found = f.competition_id if f is not None else None
    if turn.reader is None and found is None:
        return False
    turn.door = "football"
    if not seeing(turn):
        return True
    if found is None:
        _which_league(turn, "g.t" if kind == "table" else "g.s")
    elif kind == "table":
        table(turn, found, team)
    else:
        scorers(turn, found)
    return True


def _tell(turn: Turn, kind: str, team: bot_teams.Team, rival: bot_teams.Team | None) -> None:
    if kind == "form":
        form(turn, team)
        return
    if kind == "news":
        news(turn, team)
        return
    m = bot_teams.next_match(turn.conn, team.id, at=turn.at, rival=rival.id if rival else None) or (
        bot_teams.last_match(turn.conn, team.id, at=turn.at, rival=rival.id if rival else None) if kind == "meetings" or rival else None)
    f = fixture(turn, int(m["id"])) if m is not None else None
    if f is None:
        say_team(turn, team, rival=rival)  # it has none ahead: that is what is said
        return
    if kind == "where":
        where(turn, f, team if rival is None else None)
    else:
        {"lineups": lineups, "out": absences, "meetings": meetings}[kind](turn, f)


def _whose(turn: Turn, kind: str) -> None:
    """Of which team: the ones they follow, or its name."""
    assert turn.reader is not None
    mine = favorites.chosen(turn.conn, turn.reader.user_id)
    teams = [t for t in (bot_teams.team(turn.conn, i) for i in (mine.teams if mine else ())[:TEAMS_SHOWN]) if t is not None]
    keys: list[Key] = []
    for t in teams:
        m = None if kind in ("form", "news") else bot_teams.next_match(turn.conn, t.id, at=turn.at)
        to = f"g.{'f' if kind == 'form' else 'n'}:{t.id}" if kind in ("form", "news") else None if m is None else f"g.{WAYS[kind]}:{m['id']}"
        if to is not None:
            keys.append(Key(called(turn, t), data=to))
    if len(keys) == 1:  # they follow one: it is that one
        press(turn, keys[0].data or "g")
        return
    turn.say(turn.said("mt_whose"), *[keys[i:i + 2] for i in range(0, len(keys), 2)], [turn.key("k_mt_find", "g.b"), turn.back])


WAYS: Final = {"where": "v", "lineups": "l", "out": "q", "meetings": "h"}


A_HOUSE_TOO: Final = frozenset({"betplay"})
"""A league's name that is a bookmaker's before anything else: on its own, the help answers it."""


def only_a_league(turn: Turn, said: str) -> bool:
    """Whether a message is nothing but how a league is called here («la champions», «liga colombiana»), and it was answered with its table."""
    name = " ".join(bot_teams.words(said))
    name = name if name in LEAGUES else name.removeprefix("la ").removeprefix("el ")
    found = league_named(turn, name) if name in LEAGUES and name not in A_HOUSE_TOO else None
    if found is None:
        return False
    turn.door = "football"
    if seeing(turn):
        table(turn, found)
    return True


def only_a_name(turn: Turn, said: str) -> bool:
    """Whether a message is nothing but a team's name, or a league's, and it was answered."""
    name = bot_teams.only_a_name(said)
    if name is None:
        return False
    if plays(turn, bot_teams.Question((name,))):
        return True
    found = league_named(turn, name)
    if found is None:
        return False
    turn.door = "football"
    if seeing(turn):
        table(turn, found)
    return True


TELLS: Final = """
no gol goles golazo autogol penal penales penalti tarjeta tarjetas roja rojas amarilla amarillas minuto minutos marcador resultado mal esta estan error dato datos equivocado equivocada equivocados hora fecha
estadio arbitro alineacion jugador cambio expulsion sale dice aparece muestra hizo metio marco anoto era eran fueron jugo partido en pagina wrong mistake incorrect goal goals was were not card score says shows
"""
LATELY: Final = timedelta(days=14)
LOOKED: Final = 6
"""How many runs of words of a sentence are looked for among the names of the teams."""


def match_in(turn: Turn, text: str) -> Fixture | None:
    """The match a sentence tells of: the one of the two teams it names or, of one, the one being played, or the last one if it was not long ago."""
    assert turn.reader is not None
    besides = frozenset(TELLS.split())
    teams = [t for name in bot_teams.runs(text, besides)[:LOOKED]
             for t in bot_teams.find(turn.conn, name, user_id=turn.reader.user_id, zone=turn.reader.timezone, at=turn.at, exactly=True)[:1]]
    for i, one in enumerate(teams):
        for other in teams[i + 1:]:
            m = None if one.id == other.id else _near(turn, one, other)
            if m is not None:
                return fixture(turn, int(m["id"]))
    mine = favorites.chosen(turn.conn, turn.reader.user_id)
    for t in sorted(teams, key=lambda t: mine is None or t.id not in mine.teams):
        m = _near(turn, t, None)
        if m is not None:
            return fixture(turn, int(m["id"]))
    return None


def _near(turn: Turn, team: bot_teams.Team, rival: bot_teams.Team | None) -> bot_teams.Match | None:
    ahead, before = (look_(turn.conn, team.id, at=turn.at, rival=rival.id if rival else None) for look_ in (bot_teams.next_match, bot_teams.last_match))
    if ahead is not None and ahead["kickoff_at"] <= turn.at:
        return ahead
    if before is not None and before["kickoff_at"] > turn.at - LATELY:
        return before
    return ahead


def told(turn: Turn, f: Fixture) -> str:
    """«Junior 2\u20131 Atlético Nacional, ayer», in bold."""
    return b(f"{scored(turn, f)}, {turn.day(f.kickoff_at)}")


# ── a match ─────────────────────────────────────────────────────────────────

def _about(turn: Turn, rest: str) -> Fixture | None:
    """The match of a button, for who may be told of it."""
    found = next((fixture(turn, i) for i in ids(rest)[:1]), None)
    if found is None:
        press(turn, "m")
        return None
    return found if seeing(turn) else None


def _head(turn: Turn, f: Fixture) -> str:
    """«Junior - Atlético Nacional, Liga BetPlay»."""
    return e(f"{versus(turn, f)}, {league(turn, f.competition, f.country)}")


def _of_the_match(turn: Turn, f: Fixture, *, but: str) -> list[list[Key]]:
    """The other things a match answers, without the one just said."""
    keys = [k for name, k in (("v", turn.key("k_mt_where", f"g.v:{f.id}")), ("l", turn.key("k_mt_lineups", f"g.l:{f.id}")), ("q", turn.key("k_mt_out", f"g.q:{f.id}")),
                              ("h", turn.key("k_mt_meetings", f"g.h:{f.id}"))) if name != but and not (f.over and name == "v")]
    return [[turn.key("k_see_match", page=f"/matches/{f.id}", main=True)], *[keys[i:i + 2] for i in range(0, len(keys), 2)], [turn.back]]


@does("g.v", door="football")
def _where(turn: Turn, rest: str) -> None:
    f = _about(turn, rest)
    if f is not None:
        where(turn, f)


def where(turn: Turn, f: Fixture, team: bot_teams.Team | None = None) -> None:
    """Who shows a match, with its day and hour. The channels are Colombia's, which are the ones PrediGol knows. ``team``: the one that was asked for."""
    match, name, lacks = versus(turn, f), league(turn, f.competition, f.country), None
    if f.over:
        title = turn.bold("mt_match_was", match=scored(turn, f), day=turn.day(f.kickoff_at))
    elif f.status in match_state.IN_PLAY or f.kickoff_at <= turn.at:
        title = turn.bold("mt_match_now", match=match)
    else:
        lacks = _hour_said(turn, _row(f))
        if team is not None:
            title, name = turn.bold("mt_team_plays", team=called(turn, team), when=when_of(turn, _row(f))), f"{match}, {name}"
        else:
            title = turn.bold("mt_match_when", match=match, when=when_of(turn, _row(f)))
    lines = [title, f"{e(name)}.", *([turn.said(lacks)] if lacks else []), *([turn.said("mt_over")] if f.over else _channels(turn, f))]
    if not f.over and _has_lineups(turn, f):
        lines.append(turn.said("mt_lineups_out"))
    turn.say("\n".join(lines), *_of_the_match(turn, f, but="v"))


def _channels(turn: Turn, f: Fixture) -> list[str]:
    found = tv.where(f.league, f.kickoff_at)
    if found is None:
        return [turn.said("mt_tv_none")]
    if found.how == "all":
        said = turn.said("mt_tv_all" if len(found.on) == 1 else "mt_tv_all_n", channels=turn.joined(found.on))
    else:
        said = turn.said(f"mt_tv_{found.how}", channels=_either(turn, found.on) if found.how == "split" else turn.joined(found.on))
    return [said, *([] if str(turn.zone) == "America/Bogota" else [turn.said("mt_tv_colombia")])]


def _either(turn: Turn, names: Sequence[str]) -> str:
    """«ESPN, Disney+, DSports o DGO»."""
    return f"{', '.join(names[:-1])} {'o' if turn.locale == 'es' else 'or'} {names[-1]}"


def _has_lineups(turn: Turn, f: Fixture) -> bool:
    row = turn.conn.execute("SELECT count(DISTINCT team_side) FROM core.fixture_lineup_players WHERE fixture_id = %s AND is_starter", (f.id,)).fetchone()
    return row is not None and int(row[0]) == 2


@does("g.l", door="football")
def _lineups(turn: Turn, rest: str) -> None:
    f = _about(turn, rest)
    if f is not None:
        lineups(turn, f)


def lineups(turn: Turn, f: Fixture) -> None:
    """The eleven of each side as soon as they are out; before, when they usually are."""
    page = center.match_center(turn.conn, f.id).data if _has_lineups(turn, f) else None
    found = {x.side: x for x in page.lineups.data or ()} if page is not None else {}
    if len(found) < 2:
        soon = f.kickoff_at - LINEUPS_BEFORE
        lines = [turn.bold("mt_lineups_never"), f"{_head(turn, f)}."] if f.over else [
            turn.bold("mt_lineups_0"), f"{_head(turn, f)}.", turn.said("mt_lineups_soon", when=turn.when(soon)) if soon > turn.at and _hour_said(turn, _row(f)) is None else turn.said("mt_lineups_late")]
        turn.say("\n".join(lines), *_of_the_match(turn, f, but="l"))
        return
    blocks = [f"{turn.bold('mt_lineups_1')}\n{_head(turn, f)}."]
    for x, team in ((found["home"], f.home), (found["away"], f.away)):
        eleven = [p.name for p in x.players if p.starter and p.name]
        blocks.append(f"{b(called(turn, team) + (f', {x.formation}' if x.formation else ''))}\n{e(', '.join(eleven))}")
    turn.say("\n\n".join(blocks), *_of_the_match(turn, f, but="l"))


@does("g.q", door="football")
def _out(turn: Turn, rest: str) -> None:
    f = _about(turn, rest)
    if f is not None:
        absences(turn, f)


def absences(turn: Turn, f: Fixture) -> None:
    """Who misses a match and who may miss it, as the page's «Bajas»."""
    page = center.match_center(turn.conn, f.id).data
    by: dict[str, list[str]] = {"home": [], "away": []}
    lang = 0 if turn.locale == "es" else 1
    for a in (page.absences.data if page is not None else None) or ():
        if a.side is None or not a.player:
            continue
        said = absence_words.label(a.reason)
        why = turn.t["mt_doubt"] if a.type == "Questionable" else said[lang].lower() if said is not None and lang == 0 else said[lang] if said is not None else turn.t["mt_out"]
        if a.type == "Questionable" and said is not None:
            why = f"{why} ({said[lang].lower() if lang == 0 else said[lang]})"
        by[a.side].append(e(f"{a.player}: {why}"))
    blocks = [turn.bold("mt_out_title"), f"{_head(turn, f)}."]
    if not any(by.values()):
        turn.say("\n".join([*blocks, turn.said("mt_out_none")]), *_of_the_match(turn, f, but="q"))
        return
    parts = ["\n".join(blocks), *(f"{b(called(turn, team))}\n{points(by[side])}" for side, team in (("home", f.home), ("away", f.away)) if by[side])]
    turn.say("\n\n".join(parts), *_of_the_match(turn, f, but="q"))


@does("g.h", door="football")
def _meetings(turn: Turn, rest: str) -> None:
    f = _about(turn, rest)
    if f is not None:
        meetings(turn, f)


def meetings(turn: Turn, f: Fixture) -> None:
    """How the two sides of a match have done against each other."""
    played = _last_matches(turn, f.home.id, rival=f.away.id, limit=MEETINGS)
    if not played:
        turn.say(f"{b(versus(turn, f))}\n{turn.said('mt_never_met')}", *_of_the_match(turn, f, but="h"))
        return
    lines = [e(f"{_score_of(turn, m)}, {_month(turn, m['kickoff_at'])}") for m in played]
    said = f"{turn.bold('mt_met_1')}\n{lines[0]}" if len(played) == 1 else (
        f"{turn.bold('mt_met', n=_n(turn, len(played)))}\n{points(lines)}\n\n{e(_balance(turn, f.home, f.away, played))}")
    turn.say(said, *_of_the_match(turn, f, but="h"))


def _score_of(turn: Turn, m: Mapping[str, Any]) -> str:
    return bot_teams.score(m, turn.t, turn.locale)


def _month(turn: Turn, moment: datetime) -> str:
    """«agosto de 2026»."""
    local = moment.astimezone(turn.zone)
    name = MONTHS[turn.locale][local.month - 1]
    return f"{name} de {local.year}" if turn.locale == "es" else f"{name} {local.year}"


def _balance(turn: Turn, one: bot_teams.Team, other: bot_teams.Team, played: Sequence[Mapping[str, Any]]) -> str:
    """«Junior ganó 2, empataron 1 y Atlético Nacional ganó 2.»"""
    ways = [_way(one, m) for m in played]
    won, drawn, lost = ways.count("W"), ways.count("D"), ways.count("L")
    parts = [*([turn.t["mt_won"].format(team=called(turn, one), n=won)] if won else []), *([turn.t["mt_drawn"].format(n=drawn)] if drawn else []),
             *([turn.t["mt_won"].format(team=called(turn, other), n=lost)] if lost else [])]
    said = turn.joined(parts)
    return f"{said[:1].upper()}{said[1:]}."


# ── how a team arrives ──────────────────────────────────────────────────────

LAST_SQL: Final = bot_teams.MATCH_SQL + " WHERE r.goals_home IS NOT NULL ORDER BY f.kickoff_at DESC, f.id LIMIT %(limit)s"


def _last_matches(turn: Turn, team_id: int, *, rival: int | None = None, limit: int = FORM) -> list[dict[str, Any]]:
    with turn.conn.cursor(row_factory=dict_row) as cur:
        return cur.execute(LAST_SQL, {"team": team_id, "rival": rival, "since": turn.at - timedelta(days=400 if rival is None else 3650), "until": turn.at,
                                      "states": bot_teams.PLAYED, "limit": limit}).fetchall()


def _way(team: bot_teams.Team, m: Mapping[str, Any]) -> str:
    """How it went for one of the sides: a shoot-out does not change a draw."""
    ours, theirs = (m["goals_home"], m["goals_away"]) if m["home"] == team.name else (m["goals_away"], m["goals_home"])
    return "W" if ours > theirs else "D" if ours == theirs else "L"


def _ended(turn: Turn, team: bot_teams.Team, m: Mapping[str, Any]) -> tuple[str, str, str]:
    """How it went for a team, its score with its own goals first - and the shoot-out, if there was one - and its rival."""
    home = m["home"] == team.name
    ours, theirs = (("home", "away") if home else ("away", "home"))
    score = f"{m[f'goals_{ours}']}{DASH}{m[f'goals_{theirs}']}"
    if m["status_short"] == "PEN" and m["pen_home"] is not None and m["pen_away"] is not None:
        score = turn.t["mt_pens"].format(score=score, pens=f"{m[f'pen_{ours}']}{DASH}{m[f'pen_{theirs}']}")
    return _way(team, m), score, bot_teams.sides(m, turn.locale)[1 if home else 0]


@does("g.f", door="football")
def _form(turn: Turn, rest: str) -> None:
    team = next((bot_teams.team(turn.conn, i) for i in ids(rest)[:1]), None)
    if team is None:
        press(turn, "m")
    elif seeing(turn):
        form(turn, team)


def form(turn: Turn, team: bot_teams.Team) -> None:
    """Its last five, its place in the table of the league it plays next, and how it has done against its next rival."""
    name, last = called(turn, team), _last_matches(turn, team.id)
    if not last:
        turn.say(turn.said("mt_form_none", team=name), [turn.back])
        return
    lines = []
    for m in last:
        way, score, rival = _ended(turn, team, m)
        lines.append(f"{WAY[way]} {turn.said('mt_with' if way == 'D' else 'mt_to' if way == 'W' else 'mt_from', score=score, rival=rival)}")
    blocks = [turn.bold("mt_form" if len(last) > 1 else "mt_form_1", team=name, n=_n(turn, len(last))) + "\n" + "\n".join(lines)]
    ahead = bot_teams.next_match(turn.conn, team.id, at=turn.at)
    f = fixture(turn, int(ahead["id"])) if ahead is not None else fixture(turn, int(last[0]["id"]))
    more: list[str] = []
    if f is not None:
        place = _place(turn, f.competition_id, team.id)
        if place is not None:
            more.append(turn.said("mt_place", rank=_ordinal(turn, place[0]), league=league_said(turn, f), points=turn.points(place[1])))
        if ahead is not None:
            rival_team = f.other(team.id)
            met = _last_matches(turn, team.id, rival=rival_team.id, limit=MEETINGS)
            if met:
                ways = [_way(team, m) for m in met]
                each = "mt_v" if len(met) > 1 else "mt_v1"
                parts = [turn.t[f"{each}_{how}"].format(n=n) for how, n in (("won", ways.count("W")), ("drawn", ways.count("D")), ("lost", ways.count("L"))) if n]
                more.append(turn.said("mt_versus" if len(met) > 1 else "mt_versus_1", rival=called(turn, rival_team), n=_n(turn, len(met)), how=turn.joined(parts)))
    if more:
        blocks.append("\n".join(more))
    turn.say("\n\n".join(blocks), [*([turn.key("k_mt_the_table", f"g.t:{f.competition_id}")] if f is not None else []), turn.key("k_mt_news", f"g.n:{team.id}")],
             [turn.key("k_mt_next", f"e:{team.id}"), turn.back])


def league_said(turn: Turn, f: Fixture) -> str:
    """The league with its article, after «en»."""
    return competition_words.said(f.competition, f.country)[0 if turn.locale == "es" else 1]


def _ordinal(turn: Turn, n: int) -> str:
    if turn.locale == "es":
        return f"{n}.º"
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


# ── a table ─────────────────────────────────────────────────────────────────

def _tables(turn: Turn, competition_id: int) -> list[Any]:
    """The tables being played of a league: the ones of its current stage or, if none says so, its first."""
    data = center.competition_table(turn.conn, competition_id).data
    if data is None:
        return []
    ranked = [t for t in data.tables if t.rows and t.kind in ("full", "group")]
    now_ = [t for t in ranked if t.is_current]
    return now_ or ranked[:1]


def _place(turn: Turn, competition_id: int, team_id: int) -> tuple[int, int] | None:
    return next(((r.rank, r.points) for t in _tables(turn, competition_id) for r in t.rows if r.team_id == team_id and r.played), None)


@does("g.t", door="football")
def _table(turn: Turn, rest: str) -> None:
    if not seeing(turn):
        return
    found = next(iter(ids(rest)), None)
    if found is None:
        _which_league(turn, "g.t")
    else:
        table(turn, found)


LEAGUES_SQL: Final = """
SELECT c.id, c.name, c.country FROM core.competitions c
 WHERE c.is_tracked AND (c.id = ANY(%(mine)s) OR c.provider_league_id = ANY(%(known)s))
 ORDER BY c.id = ANY(%(mine)s) DESC, array_position(%(known)s::int[], c.provider_league_id) NULLS LAST, c.tier, c.name LIMIT 8
"""


def _which_league(turn: Turn, to: str) -> None:
    """The leagues they follow and the best known ones; any other, by its name."""
    assert turn.reader is not None
    mine = favorites.chosen(turn.conn, turn.reader.user_id)
    rows = turn.conn.execute(LEAGUES_SQL, {"mine": list(mine.leagues) if mine else [], "known": list(SUGGESTED_LEAGUES)}).fetchall()
    keys = [Key(league(turn, str(n), c), data=f"{to}:{i}") for i, n, c in rows]
    turn.say(turn.said("mt_which_league"), *[keys[i:i + 2] for i in range(0, len(keys), 2)], [turn.key("k_d_football", "g"), turn.back])


def table(turn: Turn, competition_id: int, of: bot_teams.Team | None = None) -> None:
    """The first ones of a league's table, with the reader's teams wherever they are. ``of``: the team whose place was asked for, which is said first."""
    row = turn.conn.execute("SELECT name, country FROM core.competitions WHERE id = %s", (competition_id,)).fetchone()
    found = _tables(turn, competition_id) if row is not None else []
    page = f"/competitions/{competition_id}"
    if row is None or not found:
        turn.say(turn.said("mt_no_table"), [turn.key("k_mt_open_league", page=page if row else "/competitions")], [turn.key("k_mt_table", "g.t"), turn.back])
        return
    assert turn.reader is not None
    chosen = favorites.chosen(turn.conn, turn.reader.user_id)
    mine = set(chosen.teams) if chosen else set()
    name = league(turn, str(row[0]), row[1])
    # of a competition of groups, the ones with a team of theirs, and if there are none, the first
    asked = mine if of is None else {of.id}
    own = [t for t in found if any(r.team_id in asked for r in t.rows)] if len(found) > 1 else found
    place = next((r for t in found for r in t.rows if of is not None and r.team_id == of.id and r.played), None)
    blocks, starred = [], False
    if of is not None and place is not None:
        blocks.append(turn.bold("mt_team_place", team=called(turn, of), rank=_ordinal(turn, place.rank), points=turn.points(place.points)))
    for t in (own or found)[:2]:
        day = t.matchday
        title = name + (turn.t["mt_round"].format(n=day.current) if day is not None else "") if len(found) == 1 else f"{name}, {_group_name(turn, t.label)}"
        shown = [r for r in t.rows if r.rank <= TABLE_SHOWN] + [r for r in t.rows if r.rank > TABLE_SHOWN and r.team_id in mine | asked]
        lines = []
        for r in shown:
            star = r.team_id in mine
            starred = starred or star
            lines.append(f"{r.rank}. {e(_called(turn, r.team_id, r.team))}{' ⭐' if star else ''}, {r.points}")
        blocks.append(f"{b(title)}\n" + "\n".join(lines))
    foot = [*([_who_goes_on(turn, found[0])] if len(found) == 1 else []), *([turn.t["mt_starred"]] if starred else [])]
    if said := " ".join(x for x in foot if x):
        blocks.append(e(said))
    turn.say("\n\n".join(blocks), [turn.key("k_mt_whole_table", page=page, main=True)], [turn.key("k_mt_scorers", f"g.s:{competition_id}"), turn.key("k_mt_table", "g.t")], [turn.back])


def _group_name(turn: Turn, label: str) -> str:
    """«Grupo B» of what the source calls «Group B»."""
    last = label.split(":")[-1].strip()
    return last.replace("Group", "Grupo") if turn.locale == "es" else last


NUMBERS: Final = {"es": ("cero", "uno", "dos", "tres", "cuatro", "cinco", "seis", "siete", "ocho", "nueve", "diez"),
                  "en": ("none", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten")}


def _n(turn: Turn, n: int) -> str:
    """A small figure as a word: «sus últimos cinco»."""
    return NUMBERS[turn.locale][n] if n < len(NUMBERS[turn.locale]) else str(n)


def _who_goes_on(turn: Turn, t: Any) -> str:
    """«Los ocho primeros clasifican.», when the first ones of a table go on to a play-off by the league's own rules; nothing of any other prize."""
    first = 0
    for r in t.rows:
        if r.zone != "playoff":
            break
        first += 1
    return turn.t["mt_go_on"].format(n=_n(turn, first)) if t.zones_reviewed and 2 <= first <= 10 else ""


@does("g.s", door="football")
def _scorers(turn: Turn, rest: str) -> None:
    if not seeing(turn):
        return
    found = next(iter(ids(rest)), None)
    if found is None:
        _which_league(turn, "g.s")
    else:
        scorers(turn, found)


def scorers(turn: Turn, competition_id: int) -> None:
    row = turn.conn.execute("SELECT name, country FROM core.competitions WHERE id = %s", (competition_id,)).fetchone()
    try:
        lists = player_leaders.leaders(turn.conn, competition_id, None, LEADERS_SHOWN).lists if row is not None else []
    except ApiError:  # no season of it has its players' figures
        lists = []
    goals = next((x for x in lists if x.metric == "goals" and x.mode == "total"), None)
    page = turn.key("k_mt_open_league", page=f"/competitions/{competition_id}", main=True)
    if row is None or goals is None or not goals.entries:
        turn.say(turn.said("mt_no_scorers"), [page] if row is not None else [], [turn.key("k_mt_table", "g.t"), turn.back])
        return
    name = competition_words.said(str(row[0]), row[1])[0 if turn.locale == "es" else 1]
    lines = [e(f"{x.rank}. {x.player_name}{f' ({_called(turn, x.team.id, x.team.name)})' if x.team else ''}, {round(x.value)}") for x in goals.entries]
    turn.say(f"{turn.bold('mt_scorers', league=name)}\n" + "\n".join(lines), [page], [turn.key("k_mt_the_table", f"g.t:{competition_id}"), turn.back])


# ── its news ────────────────────────────────────────────────────────────────

@does("g.n", door="football")
def _news(turn: Turn, rest: str) -> None:
    team = next((bot_teams.team(turn.conn, i) for i in ids(rest)[:1]), None)
    if team is None:
        press(turn, "m")
    elif seeing(turn):
        news(turn, team)


def news(turn: Turn, team: bot_teams.Team) -> None:
    """The last headlines of a team, each with its button: PrediGol's own words, as in «Noticias»."""
    name = called(turn, team)
    try:
        data = news_v2.search(turn.conn, Filters(team=team.id, limit=NEWS_SHOWN), user_id=None, public=True).data
    except ApiError:  # the news are switched off: there are none to tell
        data = None
    hits = data.search.results.items if data is not None and getattr(data.search, "results", None) is not None else []

    def title(x: Any) -> str | None:
        said = x.headline_en if turn.locale == "en" else x.headline_es
        return said if isinstance(said, str) else None

    told = [(t, x) for x in hits if (t := title(x)) is not None]
    page = [turn.key("k_mt_team_page", page=f"/teams/{team.id}")]
    if not told:
        turn.say(turn.said("mt_no_news", team=name), page, [turn.key("k_mt_next", f"e:{team.id}"), turn.back])
        return
    lines = [f"{n}. {e(t)}" if len(told) > 1 else e(t) for n, (t, _) in enumerate(told, start=1)]
    turn.say(f"{turn.bold('mt_news', team=name)}\n" + "\n".join(lines), [Key(turn.t["k_mt_read"] if len(told) == 1 else str(n), page=f"/news/{x.story_id}") for n, (_, x) in enumerate(told, start=1)], page,
             [turn.key("k_mt_next", f"e:{team.id}"), turn.back])
