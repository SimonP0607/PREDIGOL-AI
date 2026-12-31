"""The reading of a match on one sheet (IA-635; the first step of the owner's seventh axis): what a pick may be born from.

It is the material of the chronicle and nothing else: the facts ``fbi.api.services.story`` reads from the match's packet, the packet's own blocks for the
counts a fact does not carry, and the news as the page of the match gives them to a reader (their level decided by the server). A pick and the chronicle of its
match cannot tell two different stories if they read the same page.

Read only. The figures of the page and the prices are ``fbi.picks.ideas.prices``: they are a condition of a pick, never a reason for one.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Final

from fbi.ai import context as ctx
from fbi.ai import count_form
from fbi.ai.packet import SQUAD_STATS_SQL, squad_of
from fbi.api.repositories import Conn, fetch_all, fetch_one
from fbi.api.services import news as news_service
from fbi.api.services import reading as reading_service
from fbi.api.services import story as story_service
from fbi.api.services.story import Fact
from fbi.picks.ideas.catalogue import MET_YEARS, MIN_WITH_STATS, SIDES, Count, Layer, Side

STAKES: Final = frozenset({"stakes_zone", "stakes_gap_up", "stakes_gap_down", "stakes_pressure", "match_stake", "table_rivals", "next_phase_enough",
                           "next_phase_secured", "table_move", "tie_outlook", "first_leg"})
"""The facts of what each side plays for."""
OF_WHO_PLAYS: Final = frozenset({"injury", "suspension", "doubtful", "lineup"})


@dataclass(frozen=True, slots=True)
class NewsLine:
    """One item of news of the match, as its page gives it to a reader."""

    id: str
    kind: str
    news_type: str | None
    status: str
    confirmed_by: str | None
    relevance: str
    assertion: str | None
    side: str | None
    player: str | None
    person: str | None
    es: str | None
    en: str | None
    outlet: str | None
    tier: str | None
    seen_at: datetime
    man: int | None = None
    """Who its player is, by the provider's id the two squads told (IA-553). None: nobody was told."""

    @property
    def firm(self) -> bool:
        """Whether it is told as a fact of the match: confirmed. A probable one is told with its level; a rumour is neither."""
        return self.status == "CONFIRMED"


@dataclass(frozen=True, slots=True)
class Told:
    """A player of a side whom the news of the match give out or in doubt, and what he is for it, as the packet marks the ones of the provider's report."""

    side: Side
    id: int
    player: str
    out: bool
    """Confirmed and out. False: probable, told both ways or in doubt - the line-up will say."""
    kind: str | None
    ref: str
    mark: str | None = None
    """keeper or starter; None: he weighs little, or nobody knows (``weighed``)."""
    weighed: bool = False
    """Whether his season with the side is known, and so what he weighs."""
    firm: bool = False
    """Whether the news is confirmed: a confirmed doubt is enough to put in doubt who the report has out (IA-642)."""
    back: bool = False
    """The news say he can play. He is nobody's absence; and where the report still has him out, the two do not agree and he is a doubt (IA-642)."""


@dataclass(frozen=True, slots=True)
class Expected:
    """What PrediGol sees as likeliest of a market: ``home``, ``over``, ``yes``…"""

    outcome: str
    probability: float
    line: float | None = None


@dataclass(frozen=True, slots=True)
class Referee:
    """The referee named for the match, by the matches of his that came with statistics."""

    name: str
    cards: float
    """A match: a yellow is one and a red is one more, as the houses count them."""
    matches: int


@dataclass(frozen=True, slots=True)
class Scorer:
    id: int | None
    name: str
    goals: int
    matches: int


def obj(x: Any) -> Mapping[str, Any]:
    return x if isinstance(x, Mapping) else {}


def whole(x: Any) -> int | None:
    return int(x) if isinstance(x, int | float) and not isinstance(x, bool) and float(x).is_integer() else None


def number(x: Any) -> float | None:
    return float(x) if isinstance(x, int | float) and not isinstance(x, bool) else None


@dataclass(frozen=True, slots=True)
class Sheet:
    fixture_id: int
    kickoff_at: datetime
    home: str
    away: str
    competition: str
    national: bool
    facts: tuple[Fact, ...]
    content: Mapping[str, Any]
    news: tuple[NewsLine, ...]
    packet_id: int
    data_at: datetime
    at: datetime
    expects: Mapping[str, Expected] = field(default_factory=dict)
    """What «Qué puede esperarse» of the chronicle is written from, by market: the calibrated forecast the reading's conclusion states."""
    referee: Referee | None = None
    told: tuple[Told, ...] = ()
    """Who is out or in doubt by the news of the match: in most leagues nobody reports it but the press."""
    called: Mapping[tuple[str, str], int] = field(default_factory=dict)
    """Who is each player the news of the match name, by his side and his name - also in the news that are over: the official line-up ends them, and it says he plays."""
    counted: Mapping[str, Mapping[str, int]] = field(default_factory=dict)
    """In how many of the last ten matches of each side each statistic is known (``KNOWN_SQL``). The packet counts the matches with a sheet of statistics, and in the
    small leagues that sheet comes with one figure and the rest empty: eight matches «with statistics» gave a mean of the shots of ONE of them (IA-642)."""

    def team(self, side: Side) -> str:
        return self.home if side == "home" else self.away

    def all(self, code: str) -> tuple[Fact, ...]:
        return tuple(f for f in self.facts if f.code == code)

    def fact(self, code: str, side: Side | None = None) -> Fact | None:
        return next((f for f in self.facts if f.code == code and (side is None or f.params.get("side") == side)), None)

    # ── what the packet counts and no fact carries ─────────────────────────────────────────────────────────────────────────────────

    def last_ten(self, side: Side) -> Mapping[str, Any]:
        """The dossier's count of a side's last ten matches, of any competition."""
        return obj(obj(obj(obj(self.content.get("dossier")).get("teams")).get(side)).get("all"))

    def at_ground(self, side: Side) -> Mapping[str, Any]:
        """The same of its last five where it plays today: at home, or away."""
        return obj(obj(obj(obj(self.content.get("dossier")).get("teams")).get(side)).get(side))

    def count(self, name: Count) -> Mapping[str, Any]:
        """The corners, the cards or the shots of the two sides' last matches beside what is usual in the competition (``fbi.ai.count_form``)."""
        form = obj(self.content.get("count_form"))
        return obj(obj(form.get("counts")).get(name)) if form.get("v") == count_form.VERSION else {}

    def of_count(self, name: Count, side: Side) -> Mapping[str, Any]:
        return obj(self.count(name).get(side))

    def row(self, side: Side) -> Mapping[str, Any]:
        """A side's row of its table, when the match has one."""
        return obj(obj(self.content.get("standings")).get(side))

    def with_stats(self, side: Side) -> int:
        """The matches of its last ten whose shots are known: a sheet of statistics that has none is not one."""
        return self.known(side, "shots")

    def known(self, side: Side, statistic: str) -> int:
        """In how many of its last ten matches a statistic is known: ``shots``, ``sot`` (of the two sides) or ``corners`` (of the two sides)."""
        listed, counted = whole(self.last_ten(side).get("n_stats")) or 0, self.counted.get(side)
        return listed if counted is None else min(listed, counted.get(statistic, 0))

    def matches(self, side: Side) -> int:
        """The matches there are to read of a side: the ones of its table, or the last ten where it has none."""
        return max(whole(self.row(side).get("played")) or 0, whole(self.last_ten(side).get("n")) or 0)

    def meetings(self) -> list[Mapping[str, Any]]:
        """The meetings of the two in the last ``MET_YEARS`` years, newest first, with their goals after ninety minutes."""
        listed = obj(self.content.get("h2h")).get("meetings")
        return [m for m in (listed if isinstance(listed, Sequence) and not isinstance(listed, str) else ())
                if isinstance(m, Mapping) and (days := whole(m.get("days_ago"))) is not None and days <= MET_YEARS * 365
                and whole(m.get("goals_home_side")) is not None and whole(m.get("goals_away_side")) is not None]

    def eleven(self, side: Side) -> frozenset[int] | None:
        """The players of a side's official line-up, by their provider ids; None until it is in."""
        block = obj(self.content.get("lineups"))
        found = obj(block.get(side)).get("starters") if block.get("confirmed") is True else None
        return frozenset(int(x) for x in found) if isinstance(found, list) and found else None

    def scorer(self, side: Side) -> Scorer | None:
        """The player of a side with the most goals in its last ten matches, as the chronicle names him (``reading.recent_scorer``)."""
        found = reading_service.recent_scorer(obj(obj(self.content.get("dossier")).get("players")).get(side))
        goals, matches = (None, None) if found is None else (whole(found.get("goals")), whole(found.get("apps")))
        return None if found is None or goals is None or matches is None else Scorer(whole(found.get("id")) or None, reading_service.spelled(found["name"]), goals, matches)

    @property
    def neutral(self) -> bool:
        intro = self.fact("match_intro")
        return bool(intro is not None and intro.params.get("neutral"))

    @property
    def kind(self) -> str | None:
        """What sort of match it is: a final, a second leg, a knockout, a friendly, a derby; None for an ordinary one."""
        found = self.fact("match_kind")
        return None if found is None else str(found.params.get("kind"))

    @property
    def lineups(self) -> bool:
        """Whether both official line-ups are in the packet."""
        return all(self.eleven(s) is not None for s in SIDES)

    @property
    def gaps(self) -> tuple[str, ...]:
        """What PrediGol does not have of the match, as its chronicle says it (``story.GAPS``)."""
        found = self.fact("not_known")
        return () if found is None else tuple(str(g) for g in found.params.get("gaps") or ())

    @property
    def has_stats(self) -> bool:
        """Whether both sides' matches come with statistics: a league without them gives no pick."""
        return all(self.with_stats(s) >= MIN_WITH_STATS for s in SIDES)

    @property
    def looked(self) -> frozenset[Layer]:
        """The layers of this match that had something to look at, whatever they say."""
        found: set[Layer] = set()
        if self.fact("match_intro") is not None or self.kind is not None:
            found.add("formato")
        if any(f.code in STAKES for f in self.facts) or all(obj(obj(self.content.get("stakes")).get(s)) for s in SIDES):
            found.add("en_juego")
        if all(self.fact("form", s) is not None for s in SIDES):
            found.add("llegada")
        if self.has_stats or self.meetings():
            found.add("estadistica")
        if self.news or "absences" not in self.gaps:
            found.add("noticias")
        return frozenset(found)


def expected_of(sections: Iterable[Any]) -> dict[str, Expected]:
    """The likeliest outcome of each market in the conclusion of a match's reading, the calibrated ones alone: what a reader sees and the chronicle tells in words
    (``fbi.narrative.job.outlook_told``)."""
    out: dict[str, Expected] = {}
    for section in sections:
        for f in section.facts if section.key == "conclusion" else ():
            p = f.params
            market, outcome, chance = p.get("market"), p.get("outcome"), number(p.get("probability"))
            if f.code == "likely" and p.get("calibrated") is True and isinstance(market, str) and isinstance(outcome, str) and chance is not None:
                out.setdefault(market, Expected(outcome, chance, None if p.get("line") is None else float(p["line"])))
    return out


def news_lines(items: Sequence[Any], men: Mapping[str, int] | None = None) -> tuple[NewsLine, ...]:
    """The items of a match's news, one line each, without the outdated: they were superseded, or came to nothing. ``men``: who the player of each is."""
    out: list[NewsLine] = []
    for i in items:
        if i.status == "OUTDATED":
            continue
        claim = i.claims[0] if i.claims else None
        source = claim.sources[0] if claim is not None and claim.sources else None
        out.append(NewsLine(
            id=str(i.id), kind=str(i.kind), news_type=i.news_type, status=str(i.status), confirmed_by=i.confirmed_by, relevance=str(i.relevance),
            assertion=None if claim is None else str(claim.assertion), side=None if i.team is None else str(i.team.side), player=i.player, person=i.person,
            es=i.headline_es or (None if claim is None else claim.text), en=i.headline_en or (None if claim is None else claim.text_en),
            outlet=None if source is None else source.name, tier=None if source is None else str(source.tier), seen_at=i.seen_at, man=(men or {}).get(str(i.id))))
    return tuple(out)


KNOWN_SQL: Final = """
WITH m AS (
    SELECT s.side, x.id, CASE WHEN x.home_team_id = s.team THEN 'home' ELSE 'away' END AS own
      FROM (VALUES ('home', %(home)s::bigint), ('away', %(away)s::bigint)) AS s(side, team)
      CROSS JOIN LATERAL (
        SELECT f.id, f.home_team_id FROM core.fixtures f JOIN core.fixture_results r ON r.fixture_id = f.id
         WHERE (f.home_team_id = s.team OR f.away_team_id = s.team) AND f.kickoff_at < %(kickoff)s AND f.kickoff_at >= %(kickoff)s - interval '400 days' AND r.settled_at <= %(at)s
         ORDER BY f.kickoff_at DESC LIMIT %(n)s) x
), known AS (
    SELECT DISTINCT ON (t.fixture_id, t.team_side) t.fixture_id, t.team_side, t.shots, t.shots_on_target, t.corners
      FROM core.fixture_team_stats t WHERE t.fixture_id IN (SELECT id FROM m) AND t.fetched_at <= %(at)s
     ORDER BY t.fixture_id, t.team_side, (t.source = 'api-football') DESC, t.fetched_at DESC
)
SELECT m.side, count(*) FILTER (WHERE a.shots IS NOT NULL OR a.shots_on_target IS NOT NULL) AS shots,
       count(*) FILTER (WHERE a.shots_on_target IS NOT NULL AND b.shots_on_target IS NOT NULL) AS sot,
       count(*) FILTER (WHERE a.corners IS NOT NULL AND b.corners IS NOT NULL) AS corners
  FROM m LEFT JOIN known a ON a.fixture_id = m.id AND a.team_side = m.own LEFT JOIN known b ON b.fixture_id = m.id AND b.team_side <> m.own
 GROUP BY m.side"""
"""The same matches the packet counts of each side (``fbi.intel.dossier``: its last ten with a result, of any competition), by the statistic that is asked."""
LAST: Final = 10

AWAY: Final = frozenset({"injury", "suspension", "doubtful"})
SIDES_SQL: Final = """
SELECT f.home_team_id, f.away_team_id, th.provider_team_id AS home_provider_id, ta.provider_team_id AS away_provider_id, cs.season, c.provider_league_id
  FROM core.fixtures f JOIN core.teams th ON th.id = f.home_team_id JOIN core.teams ta ON ta.id = f.away_team_id
  JOIN core.competition_seasons cs ON cs.id = f.competition_season_id JOIN core.competitions c ON c.id = cs.competition_id
 WHERE f.id = %(f)s"""


def told_out(lines: Sequence[NewsLine], squads: Mapping[Side, Sequence[ctx.PlayerSeason]] | None = None) -> tuple[Told, ...]:
    """Who is out or in doubt by the news of a match, each player once: out only when it is confirmed. A rumour is nothing (``CONTRADICTORY`` is a doubt: somebody says he
    plays). What each is for his side comes from his season with it, the rule of the packet (``fbi.ai.context.importance``); and he is called as the provider calls
    him, so that its report naming him later is not news."""
    out: dict[tuple[Side, int], Told] = {}
    for n in sorted(lines, key=lambda n: n.assertion not in ("out", "doubtful")):  # who misses it first: who is back is read only where nobody says he is out
        if n.kind not in (*AWAY, "lineup") or n.man is None or n.player is None or n.status not in ("CONFIRMED", "PROBABLE", "CONTRADICTORY"):
            continue
        side = next((s for s in SIDES if s == n.side), None)
        if side is None:
            continue
        if n.assertion in ("available", "starts"):
            if n.firm and (side, n.man) not in out:
                squad = (squads or {}).get(side) or ()
                out[side, n.man] = Told(side, n.man, _name(n.man, n.player, squad), False, None, f"E:{n.id.lstrip('n')}", firm=True, back=True)
            continue
        if n.assertion not in ("out", "doubtful") or n.kind not in AWAY:
            continue
        firm = n.firm and n.assertion == "out"
        if (was := out.get((side, n.man))) is not None and (was.out or not firm):
            continue
        squad = (squads or {}).get(side) or ()
        weight = ctx.importance(squad).get(n.man) or {}
        out[side, n.man] = Told(side, n.man, _name(n.man, n.player, squad), firm, n.kind if n.kind != "doubtful" else None, f"E:{n.id.lstrip('n')}",
                                "keeper" if weight.get("first_choice_gk") else "starter" if weight.get("key") else None, bool(weight), firm=n.firm)
    return tuple(out.values())


def _name(man: int, written: str, squad: Sequence[ctx.PlayerSeason]) -> str:
    """What a player is called: as the provider calls him («J. Mateta»), or as the news wrote him where the provider has not seen him play."""
    return reading_service.spelled(next((p.name for p in squad if p.provider_player_id == man and p.name), written))


def _called(items: Sequence[Any], men: Mapping[str, int], squads: Mapping[Side, Sequence[ctx.PlayerSeason]]) -> dict[tuple[str, str], int]:
    return {(side, _name(men[str(i.id)], str(i.player), squads.get(side) or ())): men[str(i.id)] for i in items for side in SIDES
            if i.player and i.team is not None and i.team.side == side and str(i.id) in men}


def _squads(conn: Conn, fixture_id: int, items: Sequence[Any], men: Mapping[str, int], at: datetime) -> dict[Side, Sequence[ctx.PlayerSeason]]:
    """The season of the squads the news speak of: nothing is asked of a side nobody is named of."""
    sides = [s for s in SIDES if any(i.team is not None and i.team.side == s and str(i.id) in men for i in items)]
    f = fetch_one(conn, SIDES_SQL, {"f": fixture_id}) if sides else None
    return {} if f is None else {s: squad_of(fetch_all(conn, SQUAD_STATS_SQL, {
        "provider_team": f[f"{s}_provider_id"], "team": f[f"{s}_team_id"], "season": f["season"], "league": f["provider_league_id"], "at": at})) for s in sides}


REFEREE_SQL: Final = "SELECT p.content->'dossier'->'referee' AS referee FROM ai.match_packets p WHERE p.id = %(p)s"
"""The one block of the packet the reading of a match does not take (``reading.PACKET_SQL``): the cards are read with it (IA-636)."""


def referee_of(block: Any) -> Referee | None:
    """The referee of a packet, when it says who he is and what he does."""
    he = obj(block)
    cards, n = number(he.get("cards_per_match")), whole(he.get("with_stats"))
    return None if not he.get("name") or cards is None or n is None else Referee(str(he["name"]), cards, n)


def read(conn: Conn, fixture_id: int, *, at: datetime) -> Sheet | None:
    """The sheet of a match at ``at``, or None: it has no packet yet, or no story that can be told (``Story.thin``)."""
    basis = reading_service.reading_basis(conn, fixture_id, at=at)
    if basis.packet_id is None or basis.data_at is None:
        return None
    fixture = basis.fixture
    told = story_service.story_of(conn, content=basis.content, home_id=int(fixture["home_team_id"]), away_id=int(fixture["away_team_id"]),
                                  kickoff=fixture["kickoff_at"], data_at=basis.data_at)
    if told.thin:
        return None
    men: dict[str, int] = {}
    shown = news_service.match_news(conn, fixture_id, at=at, men=men).data
    items = () if shown is None else shown.items
    lines, squads = news_lines(items, men), _squads(conn, fixture_id, items, men, at)
    referee = fetch_one(conn, REFEREE_SQL, {"p": basis.packet_id})
    counted = {str(r["side"]): {k: int(r[k]) for k in ("shots", "sot", "corners")} for r in fetch_all(conn, KNOWN_SQL, {
        "home": int(fixture["home_team_id"]), "away": int(fixture["away_team_id"]), "kickoff": fixture["kickoff_at"], "at": at, "n": LAST})}
    return Sheet(fixture_id=fixture_id, kickoff_at=fixture["kickoff_at"], home=str(fixture["home_name"]), away=str(fixture["away_name"]),
                 competition=str(fixture["competition"]), national=bool(fixture.get("home_is_national")), facts=told.facts, content=basis.content,
                 news=lines, packet_id=basis.packet_id, data_at=basis.data_at, at=at, expects=expected_of(basis.sections),
                 referee=referee_of(None if referee is None else referee["referee"]), told=told_out(lines, squads), called=_called(items, men, squads),
                 counted=counted)
