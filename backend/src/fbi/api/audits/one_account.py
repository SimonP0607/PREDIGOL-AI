"""«Un solo relato» (IA-650): of every match about to be played, each part of the page is asked the same questions and the answers are put side by side.

WHY. On 30 Dec 2026 the owner wrote: «todo debe tener un orden y una coherencia, ya que está la información de la API, la información de las noticias y las fuentes, la
redacción de la crónica, el análisis de las estadísticas del mercado y el pick». That morning a chronicle had told as out six players their clubs only doubted, and in the
afternoon the first pick named one house for its price where the market sheet beside it named another. Each was found by a person reading. A person does not read 150
matches a day.

HOW. Nothing here knows which part is right. Each part of the page is read through the service that serves it - the analysis with its chronicle, the tabs of the match,
the forecast, the market sheet, the pick - and turned into plain statements: «of this, I say that» (``Said``). Two parts that say something of the same thing are compared;
when they do not say the same, it is a difference. To add a part is to write what it says; the comparison does not change.

    place, points   a side's place in the table and its points          the analysis · the table · the pick
    form            its last six results, and the points they gave      the analysis · the results tab · the pick
    met             the meetings of the two                             the analysis · the results tab
    man             whether a player is out, in doubt or plays          the chronicle · the news it cites · the absences tab · the press · the tab of news · the official squad · the pick
    pct             PrediGol's figure of a selection                    the analysis · the forecast · the market sheet · the pick
    tenths          the same as «Qué puede esperarse» puts it in words  the chronicle · the forecast
    houses          what the houses give a selection                    the analysis · the pick
    odds, house     the best price of a selection, and whose it is      the market sheet · the pick
    chances         the expected goals a side makes and allows          the analysis · the pick · the ideas of the reading
    total           what the chances of the two are worth a match       the analysis · the ideas of the goals · the ones of the counts
    words           whether the chronicle is of the data of now         the chronicle · the analysis
    written         whether a match with a story to tell has a chronicle the analysis · the chronicle (IA-659: Cartaginés - Saprissa, the first leg of Costa
                    Rica's Gran Final, had none for three days - the checks refused the code's own opening - and nobody was told)
    waits           whether the official line-ups are still to come     the pick · the official squad
    board           the picks of Inicio, of Picks and of the match      they are the same ones, and of one method; and the message of the day (IA-661) tells
                    the ones of Picks, with the price and the figure of their cards

THE IDEAS OF THE READING (IA-720). A match has its ideas whether they gave a pick or not, and they are asked what a pick is: the place, the points, the last six, the chances and who is
out. Their two catalogues - the result and the goals, and the corners, cards and shots - are two parts, because each is kept on its own: on 1 January 2027 eight matches of eleven said
the same thing twice with two numbers, and nobody had asked them.

A DIFFERENCE IS NOT YET A FAULT. The analysis is written from the data of a moment (its packet), and a tab reads the ones of now: when a result comes in, they part until
the analysis is built again. So each difference keeps since when it is seen (``since``, carried from one look to the next), and it is told to the owner only when it has
lasted (``fbi.notify.coherence``).

Kept in ``intel.audit_checks``: a row for each thing compared, with how many times it was asked, how many of them differed and which. Read only but for that: it changes no
page, no pick and no chronicle, asks no provider and calls no language model.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from collections.abc import Callable, Collection, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any, Final, get_args

import structlog
from psycopg.types.json import Jsonb

from fbi.ai import absence_word
from fbi.ai.evidence import WHOLE_LIST
from fbi.api.contracts.intelligence.base import Missing
from fbi.api.contracts.market_catalog import CatalogCategory
from fbi.api.contracts.news import NewsItem
from fbi.api.contracts.reading import MatchReading
from fbi.api.problem import ApiError
from fbi.api.repositories import Conn, Row, fetch_all
from fbi.api.repositories import product as repo
from fbi.api.services import (
    center,
    forecast,
    idea_board,
    idea_picks,
    market_catalog,
    market_probs,
    news,
    product,
    reading,
    records,
    story,
)
from fbi.api.switches import pick_ideas_on
from fbi.core.spoken import told as spoken
from fbi.picks.daily import day_bounds, product_day
from fbi.picks.ideas import day as picks_day
from fbi.picks.ideas.catalogue import BY_NAME
from fbi.statmath import formulas as fx

log = structlog.get_logger(__name__)

VERSION: Final = "one-account-v1"
EVERY: Final = timedelta(minutes=25)
"""A look every half an hour: it goes with one of every two passes of the picks."""
AHEAD: Final = timedelta(hours=12)
MATCHES: Final = 70
"""The matches of a look, the nearest first."""
SECONDS: Final = 200.0
"""What a look may take: the matches it does not reach are the farthest, and the next look begins again with the nearest."""
KEPT: Final = 60
SIDES: Final = ("home", "away")
PARTS: Final[Mapping[str, str]] = {
    "analisis": "el análisis", "cronica": "la crónica", "noticia": "la crónica, con una noticia,", "tabla": "la tabla", "partidos": "los últimos partidos", "bajas": "la lista de bajas", "convocatoria": "la convocatoria oficial",
    "prensa": "la prensa", "noticias": "la pestaña Noticias",
    "pronostico": "el pronóstico", "mercados": "la pestaña Mercados", "pick": "el pick", "lectura": "la lectura del partido", "conteos": "la lectura de córners, tarjetas y tiros", "inicio": "Inicio", "picks": "Picks", "mensaje": "el mensaje del día"}
"""Each part of the page, as the owner calls it."""
UNREADABLE: Final = (ApiError, ValueError, LookupError, ArithmeticError, TypeError, AttributeError, AssertionError)


@dataclass(frozen=True, slots=True)
class Said:
    """What one part of the page says of one thing."""

    what: str
    of: str
    part: str
    value: Any
    name: str = ""
    """How that thing is told: a team, a player, «la victoria de Rangers»."""


@dataclass(frozen=True, slots=True)
class Difference:
    what: str
    match: int
    of: str
    a: Said
    b: Said

    @property
    def key(self) -> str:
        return f"{self.match}:{self.what}:{self.of}:{self.a.part}:{self.b.part}"


@dataclass
class Look:
    """What a look found."""

    at: datetime
    matches: list[int] = field(default_factory=list)
    unread: Counter[str] = field(default_factory=Counter)
    checked: Counter[str] = field(default_factory=Counter)
    differences: list[Difference] = field(default_factory=list)

    def as_log(self) -> dict[str, Any]:
        return {"matches": len(self.matches), "checked": sum(self.checked.values()), "differences": len(self.differences), "unread": dict(self.unread),
                "by": dict(Counter(d.what for d in self.differences))}


# ── what is the same ──────────────────────────────────────────────────────────────────────

def _equal(a: Any, b: Any) -> bool:
    return bool(a == b)


def _near(within: float) -> Callable[[Any, Any], bool]:
    return lambda a, b: abs(float(a) - float(b)) <= within + 1e-9


def _pair(within: float) -> Callable[[Any, Any], bool]:
    return lambda a, b: len(a) == len(b) and all(abs(float(x) - float(y)) <= within + 1e-9 for x, y in zip(a, b, strict=True))


def _in_words(a: Any, b: Any) -> bool:
    """A figure and the tenths it was put into words with - «casi 5 de cada 10 veces» -, whichever comes first: with a hundredth and a half on each side, for the words were
    chosen from the figure of a few minutes before."""
    (low, high), p = (a, b) if isinstance(a, tuple) else (b, a)
    return bool(low - 0.015 <= float(p) <= high + 0.015)


SAME: Final[Mapping[str, Callable[[Any, Any], bool]]] = {
    "pct": _near(0.006), "houses": _near(0.02), "chances": _pair(0.011), "total": _near(0.011), "tenths": _in_words, "odds": lambda a, b: Decimal(str(a)) == Decimal(str(b))}
"""When two values are the same; of what is not here, when they are equal."""


def compared(match: int, said: Iterable[Said]) -> tuple[Counter[str], list[Difference]]:
    """How many things two parts or more say something of, and the ones they do not say the same of: one difference a thing, of the first two that part. Pure."""
    by: dict[tuple[str, str], list[Said]] = defaultdict(list)
    for s in said:
        by[(s.what, s.of)].append(s)
    checked: Counter[str] = Counter()
    found: list[Difference] = []
    for (what, of), all_ in by.items():
        parts = list({s.part: s for s in reversed(all_)}.values())[::-1]
        if len(parts) < 2:
            continue
        checked[what] += 1
        same = SAME.get(what, _equal)
        apart = next(((a, b) for i, a in enumerate(parts) for b in parts[i + 1:] if not same(a.value, b.value)), None)
        if apart is not None:
            found.append(Difference(what, match, of, *apart))
    return checked, found


# ── what each part says ──────────────────────────────────────────────────────────────────────

_RANKED: Final = frozenset({"stakes_zone", "stakes_gap_up", "stakes_gap_down", story.RANK_CODE})
_SELECTION: Final[Mapping[tuple[str, str], str]] = {(market, outcome): selection for (market, selection), outcome in reading.OUTCOMES.items()}
_WORDS_OF: Final[Mapping[str, tuple[str, ...]]] = {"home": ("la victoria de {home}",), "away": ("la victoria de {away}",), "draw": ("el empate",)}
_TENTHS: Final[tuple[tuple[re.Pattern[str], Callable[[int], tuple[float, float]]], ...]] = (
    (re.compile(r"más de 9 de cada 10 veces"), lambda n: (0.915, 1.0)),
    (re.compile(r"algo más de (\d+) de cada 10 veces"), lambda n: (n / 10 + 0.015, n / 10 + 0.040)),
    (re.compile(r"entre (\d+) y \d+ de cada 10 veces"), lambda n: (n / 10 + 0.040, n / 10 + 0.060)),
    (re.compile(r"casi (\d+) de cada 10 veces"), lambda n: (n / 10 - 0.040, n / 10 - 0.015)),
    (re.compile(r"unas (\d+) de cada 10 veces"), lambda n: (n / 10 - 0.015, n / 10 + 0.015)),
)
"""What a reader understands of each of the ways the chronicle says a probability (``fbi.narrative.job._times``), read back from its words."""


def tenths(text: str) -> tuple[float, float] | None:
    """Between what and what a sentence of «Qué puede esperarse» leaves a probability; None when it says none, or more than one."""
    found: list[tuple[float, float]] = []
    left = text
    for pattern, between in _TENTHS:
        for m in pattern.finditer(left):
            found.append(between(int(m.group(1)) if m.groups() else 9))
        left = pattern.sub(" ", left)
    return found[0] if len(found) == 1 else None


def _of(market: str, selection: str, line: Any = 0) -> str:
    return f"{market}|{selection}|{float(line or 0):g}"


def _points(sequence: str) -> int:
    return 3 * sequence.count("W") + sequence.count("D")


def of_reading(r: MatchReading, facts: Sequence[story.Fact], content: Mapping[str, Any]) -> Iterator[Said]:
    """The analysis: its figures, and what its chronicle tells. ``facts``: the ones the chronicle was written from; of a player, only the ones it cites. A chronicle that is
    being written again was written from others: that it is from before is all that is asked of it, for it may only be so for a while."""
    names = {side: str((content.get("fixture") or {}).get(side, {}).get("name") or "") for side in SIDES}
    told = () if r.narrative is None or r.narrative.refreshing else r.narrative.es
    cited = {ref for sec in told for s in sec.sentences for ref in s.refs}
    if r.narrative is not None:
        yield Said("words", "", "analisis", "now")
        yield Said("words", "", "cronica", "before" if r.narrative.refreshing else "now")
    elif r.narrative_state == "pending":  # IA-659: a story to tell and nothing told; «insufficient» - nothing to check of a side - is not this
        yield Said("written", "", "analisis", "yes")
        yield Said("written", "", "cronica", "no")
    made: dict[str, tuple[Any, Any]] = {}
    for f in [f for sec in r.sections for f in sec.facts]:
        side, p = str(f.params.get("side") or ""), f.params
        if f.code in _RANKED and side in SIDES and isinstance(p.get("rank"), int):
            yield Said("place", side, "analisis", p["rank"], names[side])
        elif f.code == "form" and side in SIDES:
            run = str(p.get("sequence") or "")
            if len(run) == 6:
                yield Said("form", side, "analisis", run, names[side])
        elif f.code == "xg" and side in SIDES:
            yield Said("chances", side, "analisis", (p["xg_for"], p["xg_against"]), names[side])
            made[side] = (p["xg_for"], p["xg_against"])
        elif f.code == "h2h":
            yield Said("met", str(p["n"]), "analisis", (p["home_wins"], p["draws"], p["away_wins"]), "")
        elif f.code == "likely" and (selection := _SELECTION.get((str(p.get("market")), str(p.get("outcome"))))) is not None:
            yield Said("pct", _of(str(p["market"]), selection, p.get("line")), "analisis", p["probability"], _named(str(p["outcome"]), names))
        elif f.code == "market_favourite" and p.get("outcome") in _WORDS_OF:
            yield Said("houses", _of("1X2", _SELECTION[("1X2", str(p["outcome"]))]), "analisis", p["probability"], _named(str(p["outcome"]), names))
    if len(made) == len(SIDES):
        yield Said("total", "", "analisis", round(sum(float(x) for pair in made.values() for x in pair) / 2, 2))
    for fact in facts:
        if fact.code == story.RANK_CODE and fact.ref in cited:
            yield Said("place", str(fact.params["side"]), "cronica", fact.params["rank"], names[str(fact.params["side"])])
        elif fact.code == "absence" and fact.ref in cited and (who := _man(fact.ref, content)) is not None:
            yield Said("man", str(who), "cronica", str(fact.params["status"]), str(fact.params["player"]))
    outlook = next((sec for sec in told if sec.key == reading.OUTLOOK_KEY), None)
    for sentence in () if outlook is None else outlook.sentences:
        markets = [x.rsplit(".", 1)[1] for x in sentence.refs if x.startswith("P:forecast.")]
        if len(markets) == 1 and (between := tenths(sentence.text)) is not None:
            yield Said("tenths", markets[0], "cronica", between, "")


def _named(outcome: str, names: Mapping[str, str]) -> str:
    """«la victoria de Rangers», «más de 2,5 goles»."""
    return {"home": f"la victoria de {names['home']}", "away": f"la victoria de {names['away']}", "draw": "el empate", "over": "más de 2,5 goles", "under": "menos de 2,5 goles",
            "yes": "que marquen los dos", "no": "que no marquen los dos"}.get(outcome, outcome)


def _man(ref: str, content: Mapping[str, Any]) -> int | None:
    """The player a fact of the absences is about, by the number the provider knows him by."""
    found = re.fullmatch(r"P:absences\.(home|away)\.(\d+)", ref)
    if found is None:
        return None
    listed = ((content.get("absences") or {}).get(found.group(1)) or {}).get("players") or []
    i = int(found.group(2)) - 1
    who = listed[i].get("player_id") if 0 <= i < len(listed) else None
    return None if who is None else int(who)


def of_tabs(c: Any, numbers: Mapping[int, int]) -> Iterator[Said]:
    """The tabs of the match: its table, its last matches, the meetings of the two and the list of absences. ``numbers``: a player's own number in PrediGol, and the one the
    provider knows him by - the chronicle and the pick name him by the second."""
    for line in c.standings.data or ():
        yield Said("place", line.side, "tabla", line.rank, line.team)
        yield Said("points", line.side, "tabla", line.points, line.team)
    for team in c.form.data or ():
        last = "".join(m.result for m in sorted(team.matches, key=lambda m: m.kickoff_at))[-6:]
        if len(last) == 6:
            yield Said("form", team.side, "partidos", last, team.team)
            yield Said("six", team.side, "partidos", _points(last), team.team)
    met = sorted(c.h2h.data or (), key=lambda m: m.kickoff_at, reverse=True)
    for n in range(1, len(met) + 1):
        won = Counter(_winner(m) for m in met[:n])
        yield Said("met", str(n), "partidos", (won["home"], won["draw"], won["away"]), "")
    for a in c.absences.data or ():
        if a.player_id is not None and (who := numbers.get(int(a.player_id))) is not None:
            yield Said("man", str(who), "bajas", "doubtful" if str(a.type or "").startswith("Quest") else "out", str(a.player or ""))


def of_press(known: absence_word.Known) -> Iterator[Said]:
    """What the news of the match say of who plays it: out when it is confirmed, in doubt when nobody gives him out. Nothing once the official squads are in: they have the
    last word, and yesterday's news of a doubt is not an error of today's page. Nor of who «can play»: a confirmed return leaves an injury the list still has in doubt."""
    if known.squad:
        return
    for who in sorted(known.confirmed):
        yield Said("man", str(who), "prensa", "out")
    for who in sorted(known.doubt - known.out):
        yield Said("man", str(who), "prensa", "doubtful")


def of_news(cited: Iterable[Mapping[str, Any]]) -> Iterator[Said]:
    """What the news the chronicle cites say of who plays (IA-654): in doubt, or out when it is confirmed. A probable absence is told in its outlet's mouth, and the list may
    have him in doubt all the same."""
    for c in cited:
        if c["player"] is not None and (c["assertion"] == "doubtful" or (c["assertion"] == "out" and c["status"] == "CONFIRMED")):
            yield Said("man", str(c["player"]), "noticia", str(c["assertion"]), str(c["name"] or ""))


def of_news_tab(items: Iterable[NewsItem], men: Mapping[str, int]) -> Iterator[Said]:
    """What the match's tab of news says of who plays, as a reader sees it (IA-655): in doubt or out, of the ones it holds as true. Asked once the official squads are in:
    until then each outlet says its own there, and ``of_press`` tells what they add up to."""
    for item in items:
        who, said = men.get(item.id), item.claims[0].assertion if item.claims else "info"
        if who is not None and item.news_type is None and item.status in ("CONFIRMED", "PROBABLE") and said in ("out", "doubtful"):
            yield Said("man", str(who), "noticias", said, str(item.player or ""))


def of_squad(rows: Iterable[Row], said: Iterable[Said]) -> Iterator[Said]:
    """The official squad: who is in it plays; and with the two squads in and whole, of a man the news have in doubt and neither names, that he is out."""
    squads: dict[str, set[str]] = defaultdict(set)
    for r in rows:
        squads[str(r["side"])].add(str(r["who"]))
        yield Said("man", str(r["who"]), "convocatoria", "plays", str(r["name"] or ""))
    if len(squads) == len(SIDES) and all(len(men) >= WHOLE_LIST for men in squads.values()):
        for s in said:
            if s.what == "man" and s.part in ("noticia", "noticias") and not any(s.of in men for men in squads.values()):
                yield Said("man", s.of, "convocatoria", "out", s.name)


def _winner(m: Any) -> str:
    """Which side of today's match won an earlier meeting, in its ninety minutes."""
    home, away = (m.regulation_goals_home, m.regulation_goals_away) if m.home_side_was != "away" else (m.regulation_goals_away, m.regulation_goals_home)
    return "home" if home > away else "away" if away > home else "draw"


def of_forecast(f: Any) -> Iterator[Said]:
    for m in f.forecast.data or ():
        for o in m.outcomes:
            yield Said("pct", _of(m.market, o.selection, m.line), "pronostico", float(o.probability), "")
        likely = next((o for o in m.outcomes if o.likely), None)
        if likely is not None and (m.market != "OU" or float(m.line) == 2.5):
            yield Said("tenths", m.market, "pronostico", float(likely.probability), "")


def of_pick(r: Row) -> Iterator[Said]:
    """A pick that stands: its figure and its price of the last look, and every figure its reasons tell."""
    kept, chosen = r["content"], r["content"]["pick"]
    of, name = _of(str(r["market_key"]), str(r["selection"]), r["line"]), str(chosen["es"])
    looked = bool(r["looked"])
    page = r["now_page"] if looked and r["now_page"] is not None else r["p_page"]  # as its card does (``idea_board.card``): the price of now whether there is a figure or not
    houses, odds, house = (r["now_houses"], r["now_odds"], r["now_bookmaker"]) if looked else (r["p_houses"], r["odds"], r["bookmaker"])
    yield Said("pct", of, "pick", float(page), name)
    yield Said("pct", _of(str(chosen["key"]), str(r["selection"]), r["line"]), "pick", float(page), name)
    if houses is not None:
        yield Said("houses", of, "pick", float(houses), name)
    if odds is not None:
        yield Said("odds", _of(str(chosen["key"]), str(r["selection"]), r["line"]), "pick", Decimal(str(odds)), name)
        yield Said("house", f"{_of(str(chosen['key']), str(r['selection']), r['line'])}@{Decimal(str(odds)).normalize()}", "pick", str(house), name)
    yield Said("waits", str(r["pick_id"]), "pick", "in" if r["step"]["lineups"] else "to_come", name)
    yield from of_facts((*kept["reasons"], *kept["against"]), "pick")


def of_facts(facts: Iterable[Mapping[str, Any]], part: str) -> Iterator[Said]:
    """Every figure the facts behind an idea tell: of a pick, as it was given; of the reading, as it was last kept."""
    for x in facts:
        p, side = x["params"], x["side"]
        if x["code"] == "table_gap" and side in SIDES:
            rival = "away" if side == "home" else "home"
            for who, rank, points, team in ((side, "rank", "points", "team"), (rival, "rival_rank", "rival_points", "rival")):
                yield Said("place", who, part, p[rank], str(p[team]))
                yield Said("points", who, part, p[points], str(p[team]))
        elif x["code"] in ("form_good", "form_bad") and p.get("n") == 6:
            yield Said("six", str(side), part, p["points"], str(p["team"]))
        elif x["code"] == "chances_ahead" and side in SIDES:
            rival = "away" if side == "home" else "home"
            yield Said("chances", side, part, (p["made"], p["allowed"]), str(p["team"]))
            yield Said("chances", rival, part, (p["rival_made"], p["rival_allowed"]), str(p["rival"]))
        elif x["code"] in ("absent", "keeper_out", "scorer_out"):
            named = [str(n["name"]) for n in p.get("players") or ()] or [str(p.get("player") or "")]
            for i, who in enumerate(x["who"]):
                yield Said("man", str(who), part, "out", named[i] if i < len(named) else str(p.get("team") or ""))
        elif x["code"] in ("chances_total", "chances_volume"):
            yield Said("total", "", part, p["total"])


def of_ideas(ideas: Iterable[Mapping[str, Any]]) -> Iterator[Said]:
    """The ideas of the reading in force, the ones that gave no pick too, as the owner's page has them (C-19)."""
    for i in ideas:
        yield from of_facts((*i["for"], *i["against"]), "lectura" if BY_NAME[str(i["idea"])].axis in ("result", "goals") else "conteos")


def of_marks(items: Iterable[Any], keys: Collection[str]) -> Iterator[Said]:
    """The figure the market sheet has beside each price."""
    for m in items:
        for s in m.selections if m.key in keys else ():
            if not isinstance(s.model, Missing):
                yield Said("pct", _of(m.key, s.selection, s.line), "mercados", float(s.model.value), "")


def of_prices(conn: Conn, fixture_id: int, keys: Collection[str], *, at: datetime) -> Iterator[Said]:
    """The market sheet of the match, of the markets a pick is made of: the best price, the house it names and PrediGol's figure beside it."""
    if not keys:
        return
    yield from of_marks(market_probs.build(conn, fixture_id, at=at, histories=False).markets.items, keys)
    for category in get_args(CatalogCategory):
        found = market_catalog.match_market_catalog(conn, fixture_id, category).data
        for m in () if found is None else found.markets:
            if m.key not in keys:
                continue
            for s in m.selections:
                of = _of(m.key, s.selection, s.line)
                yield Said("odds", of, "mercados", Decimal(s.best_odds), "")
                yield Said("house", f"{of}@{Decimal(s.best_odds).normalize()}", "mercados", s.bookmaker, "")


def _off_the_list(said: Sequence[Said]) -> Iterator[Said]:
    """Of a player the chronicle takes from the list of absences and the list does not have any more: that is what the list says. One the press alone tells of was never in
    it, and there it says nothing (``of_reading``: the chronicle's players are the ones of the list)."""
    listed = {s.of for s in said if s.part == "bajas"}
    for s in said:
        if s.what == "man" and s.part == "cronica" and s.of not in listed:
            yield Said("man", s.of, "bajas", "off", s.name)


SQUAD_SQL: Final = """
SELECT l.team_side AS side, l.provider_player_id AS who, max(l.player_name) AS name FROM core.fixture_lineup_players l
 WHERE l.fixture_id = %(f)s AND l.provider_player_id IS NOT NULL GROUP BY 1, 2
"""
SIDES_SQL: Final = "SELECT count(*) AS n FROM core.fixture_lineups l WHERE l.fixture_id = %(f)s AND coalesce(l.first_seen_at, l.fetched_at) <= %(at)s"
"""How many of the two sides have their official line-up."""
NUMBERS_SQL: Final = "SELECT p.id, p.provider_player_id AS who FROM core.players p WHERE p.id = ANY(%(ids)s) AND p.provider_player_id IS NOT NULL"


def of_match(conn: Conn, fixture_id: int, *, at: datetime, unread: Counter[str]) -> list[Said]:
    """Everything the page says of a match. A part that cannot be read is counted and the others are compared all the same."""
    out: list[Said] = []

    def ask(part: str, what: Callable[[], Iterable[Said]]) -> None:
        try:
            with conn.transaction():
                out.extend(what())
        except UNREADABLE as exc:
            unread[part] += 1
            log.warning("one_account.unread", part=part, fixture_id=fixture_id, error=type(exc).__name__)

    def analysis() -> Iterable[Said]:
        r = reading.match_reading(conn, fixture_id, preview=False, at=at).data
        if r is None or not r.complete:
            return ()
        basis = reading.reading_basis(conn, fixture_id, at=at)
        told = story.story_of(conn, content=basis.content, home_id=int(basis.fixture["home_team_id"]), away_id=int(basis.fixture["away_team_id"]),
                              kickoff=basis.fixture["kickoff_at"], data_at=basis.data_at or at)
        words = () if r.narrative is None or r.narrative.refreshing else r.narrative.es
        cited = {int(ref[2:]) for sec in words for s in sec.sentences for ref in s.refs if re.fullmatch(r"E:\d+", ref)}
        return [*of_reading(r, told.facts, basis.content), *of_news(absence_word.cited(conn, cited))]

    def tabs() -> Iterable[Said]:
        c = center.match_center(conn, fixture_id).data
        if c is None:
            return ()
        ids = [int(a.player_id) for a in c.absences.data or () if a.player_id is not None]
        numbers = {int(r["id"]): int(r["who"]) for r in (fetch_all(conn, NUMBERS_SQL, {"ids": ids}) if ids else ())}
        known = absence_word.known_of(conn, fixture_id, at=at)
        men: dict[str, int] = {}
        shown = news.match_news(conn, fixture_id, at=at, men=men).data if known.squad else None
        told = [] if shown is None else list(of_news_tab(shown.items, men))
        return [*of_tabs(c, numbers), *of_press(known), *told, *of_squad(fetch_all(conn, SQUAD_SQL, {"f": fixture_id}), [*out, *told])]

    def expected() -> Iterable[Said]:
        f = forecast.match_forecast(conn, fixture_id, preview=False, at=at, counts=False).data
        return () if f is None else list(of_forecast(f))

    def picks() -> Iterable[Said]:
        rows = repo.idea_picks(conn, now=at, until=at + timedelta(days=3), fixture_id=fixture_id) if pick_ideas_on() else []
        said = [s for r in rows for s in of_pick(r)]
        if rows and fetch_all(conn, SIDES_SQL, {"f": fixture_id, "at": at})[0]["n"] == len(SIDES):
            said += [Said("waits", str(r["pick_id"]), "convocatoria", "in") for r in rows]
        return [*said, *of_prices(conn, fixture_id, {s.of.split("|", 1)[0] for s in said if s.what == "odds"}, at=at)]

    def ideas() -> Iterable[Said]:
        rows = fetch_all(conn, idea_picks.READING_SQL, {"f": fixture_id}) if pick_ideas_on() else []
        return list(of_ideas(rows[0]["ideas"] or ())) if rows else ()

    for part, what in (("analisis", analysis), ("partido", tabs), ("pronostico", expected), ("pick", picks), ("lectura", ideas)):
        ask(part, what)
    return [*out, *_off_the_list(out)]


# ── the picks of Inicio, of Picks and of the match ──────────────────────────────────────────────────

def boards(conn: Conn, *, at: datetime) -> tuple[int, list[Difference]]:
    """The owner's boards: every pick of the day of Inicio is in Picks or has started, none of the method of before is beside them, and no parlay of it either. The ones born of the readings of
    their matches (IA-726) are of this method, whatever their selections are picks or not."""
    if not pick_ideas_on():
        return 0, []
    board = product.picks_board(conn, include_shadow=True, competition_id=None, market=None, min_odds=None, max_odds=None, hours=168, at=at).data
    day = records.daily_board(conn, day=product_day(at), include_shadow=True, at=at).data
    if board is None or day is None:
        return 0, []
    known = {p.pick_id for p in board.picks} | {p.pick_id for p in board.started}
    found: list[Difference] = []
    n = 0

    def ask(match: int, of: str, right: bool, a: tuple[str, str], b: tuple[str, str]) -> None:
        nonlocal n
        n += 1
        if not right:
            found.append(Difference("board", match, of, Said("board", of, a[0], a[1]), Said("board", of, b[0], b[1])))

    for i in day.set.items if day.set is not None else ():
        ask(i.match.fixture_id, str(i.pick_id), i.pick_id in known or i.match.kickoff_at <= at, ("inicio", "lo enseña"), ("picks", "no lo tiene"))
    for match, pick in (*((p.fixture_id, p.pick_id) for p in board.picks), *((p.fixture_id, p.pick_id) for p in board.started)):
        ask(match, str(pick), idea_board.ours(pick), ("picks", "enseña uno del método anterior"), ("inicio", "no"))
    for kind, parlay in (("daily", day.daily_parlay), ("multiday", day.multiday_parlay)):
        ask(0, kind, parlay is None or parlay.reading is not None, ("inicio", "enseña un parlay del método anterior"), ("picks", "no tiene sus picks"))  # IA-726: one born of the readings says so
    try:  # IA-661: what the message of the day tells, beside the cards of Picks
        told_ = [t for t in picks_day.told(conn, product_day(at), moment=at).standing if t.kickoff_at >= at]
    except UNREADABLE as exc:
        log.warning("one_account.message_unreadable", error=type(exc).__name__)
        ask(0, "mensaje", False, ("mensaje", "no se pudo leer"), ("picks", "sí"))
        return n, found
    start, end = day_bounds(product_day(at))
    cards = {p.pick_id: p for p in board.picks if start <= p.kickoff_at < end}
    for t in told_:
        ask(t.fixture_id, str(t.pick_id), t.pick_id in cards, ("mensaje", "lo da en pie"), ("picks", "no lo tiene"))
    for p in cards.values():
        ask(p.fixture_id, str(p.pick_id), any(t.pick_id == p.pick_id for t in told_), ("picks", "lo enseña"), ("mensaje", "no lo trae"))
    for t in told_:
        if (card := cards.get(t.pick_id)) is not None:
            here = (None if card.best_odds is None else round(float(card.best_odds), 3), int(fx.half_up(float(card.p_model) * 100)))
            ask(t.fixture_id, f"{t.pick_id}|cifras", (t.odds, t.pct) == here, ("mensaje", f"da {_figures(t.odds, t.pct)}"), ("picks", f"da {_figures(*here)}"))
    return n, found


def _figures(odds: float | None, pct: int | None) -> str:
    return f"{'sin cuota' if odds is None else _price(odds)} y {pct} %"


# ── a look ─────────────────────────────────────────────────────────────────────

AHEAD_SQL: Final = """
SELECT f.id FROM core.fixtures f
 WHERE f.status_group = 'scheduled' AND f.kickoff_at > %(at)s AND f.kickoff_at <= %(until)s
   AND EXISTS (SELECT 1 FROM ai.match_packets p WHERE p.fixture_id = f.id)
 ORDER BY f.kickoff_at, f.id LIMIT %(n)s
"""
LAST_SQL: Final = """
SELECT DISTINCT ON (rule) rule, checked_at, examples FROM intel.audit_checks
 WHERE version = %(version)s AND day >= %(day)s ORDER BY rule, checked_at DESC, id DESC
"""
KEEP_SQL: Final = """
INSERT INTO intel.audit_checks (day, checked_at, version, rule, n_checked, n_violations, examples)
VALUES (%(day)s, %(at)s, %(version)s, %(rule)s, %(n)s, %(bad)s, %(examples)s) ON CONFLICT DO NOTHING
"""
NAMES_SQL: Final = """
SELECT f.id, f.kickoff_at, h.name AS home, a.name AS away FROM core.fixtures f JOIN core.teams h ON h.id = f.home_team_id JOIN core.teams a ON a.id = f.away_team_id
 WHERE f.id = ANY(%(ids)s)
"""
SEEN: Final = "matches"
"""The row that says which matches a look read: ``n_checked`` how many, and their numbers among its examples."""


def look(conn: Conn, *, at: datetime, clock: Callable[[], float], fixture_ids: Sequence[int] | None = None, most: int = MATCHES) -> Look:
    """The matches of the next hours, the nearest first, each in a transaction that writes nothing."""
    found, began = Look(at), clock()
    ids = [int(r["id"]) for r in fetch_all(conn, AHEAD_SQL, {"at": at, "until": at + AHEAD, "n": most})] if fixture_ids is None else list(fixture_ids)
    for fid in ids:
        if clock() - began > SECONDS:
            found.unread["no_time"] += len(ids) - len(found.matches)
            break
        checked, apart = compared(fid, of_match(conn, fid, at=at, unread=found.unread))
        found.checked += checked
        found.differences += apart
        found.matches.append(fid)
    n, wrong = boards(conn, at=at)
    found.checked["board"] += n
    found.differences += wrong
    return found


MAN_IN: Final[Mapping[str, str]] = {"out": "lo da por fuera", "doubtful": "lo da en duda", "plays": "lo trae", "off": "ya no lo tiene"}


def told(d: Difference) -> str:
    """A difference in a sentence: «El pick dice que Falkirk es 5.º y la tabla, que es 6.º». Pure."""
    a, b = PARTS[d.a.part], PARTS[d.b.part]
    name = d.a.name or d.b.name
    x, y = d.a.value, d.b.value
    if d.what == "place":
        text = f"{a} dice que {name} es {x}.º y {b}, que es {y}.º"
    elif d.what == "points":
        text = f"{a} le da {x} puntos a {name} y {b}, {y}"
    elif d.what == "six":
        text = f"{a} cuenta {x} puntos de {name} en sus últimos seis partidos y {b}, {y}"
    elif d.what == "form":
        text = f"{a} y {b} no cuentan los mismos seis últimos resultados de {name}"
    elif d.what == "met":
        text = f"{a} y {b} no cuentan lo mismo de los últimos {d.of} partidos entre los dos"
    elif d.what == "man":
        state = {"out": "por fuera", "doubtful": "en duda"}
        text = f"{a} da a {name} {state.get(x, 'disponible')} y {b} {MAN_IN.get(y, '')}".rstrip()
    elif d.what in ("pct", "houses"):
        whose = "" if d.what == "pct" else ", según las casas,"
        text = f"{a} le da{whose} {fx.half_up(float(x) * 100):.0f} % a «{name}» y {b}, {fx.half_up(float(y) * 100):.0f} %"
    elif d.what == "tenths":
        (low, high), p = (x, y) if isinstance(x, tuple) else (y, x)
        text = f"la crónica pone en palabras entre {fx.half_up(low * 100):.0f} % y {fx.half_up(high * 100):.0f} % lo que el pronóstico da en {fx.half_up(float(p) * 100):.0f} %"
    elif d.what == "odds":
        text = f"{a} paga {_price(x)} por «{name}» y {b}, {_price(y)}"
    elif d.what == "house":
        text = f"la mejor cuota de «{name}» es de {x} en {a} y de {y} en {b}"
    elif d.what == "chances":
        text = f"{a} y {b} no dan los mismos goles esperados de {name}"
    elif d.what == "total":
        text = f"{a} da ocasiones para {_price(x)} goles entre los dos y {b}, para {_price(y)}"
    elif d.what == "waits":
        text = f"el pick «{name}» sigue a la espera de una alineación oficial que ya salió"
    elif d.what == "words":
        text = "la crónica es de antes de los últimos datos, que el análisis ya tiene"
    elif d.what == "written":
        text = "el análisis tiene los datos del partido y la crónica no está a la vista"
    else:
        text = f"{a} {x} y {b} {y}"
    text = spoken(text)
    return f"{text[:1].upper()}{text[1:]}."


def _price(x: Any) -> str:
    return f"{Decimal(str(x)):.2f}".replace(".", ",")


def since(conn: Conn, *, at: datetime) -> dict[str, str]:
    """Since when each difference of the last look is seen, by its key; none of a look of long ago: whoever stopped looking does not know."""
    rows = fetch_all(conn, LAST_SQL, {"version": VERSION, "day": product_day(at - timedelta(days=1))})
    return {str(x["key"]): str(x["since"]) for r in rows if at - r["checked_at"] <= 3 * EVERY for x in r["examples"] or () if isinstance(x, Mapping)}


def lines(conn: Conn, found: Look) -> list[tuple[str, dict[str, Any]]]:
    """Each difference as it is kept: the thing, and of what match, since when and in what words."""
    seen = since(conn, at=found.at)
    names = {int(r["id"]): r for r in fetch_all(conn, NAMES_SQL, {"ids": sorted({d.match for d in found.differences})})}
    out: list[tuple[str, dict[str, Any]]] = []
    for d in found.differences:
        r = names.get(d.match)
        home, away = ("", "") if r is None else (str(r["home"]), str(r["away"]))
        out.append((d.what, {"key": d.key, "match": d.match, "home": home, "away": away, "kickoff": None if r is None else r["kickoff_at"].isoformat(),
                             "since": seen.get(d.key, found.at.isoformat()), "es": told(d)}))
    return out


def keep(conn: Conn, found: Look) -> int:
    """A row for each thing compared, and one with the matches that were read. How many rows."""
    day = product_day(found.at)
    by: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for what, line in lines(conn, found):
        by[what].append(line)
    rows: list[tuple[str, int, int, list[Any]]] = [(what, found.checked[what], len(by[what]), by[what][:KEPT]) for what in sorted(found.checked)]
    rows.append((SEEN, len(found.matches), 0, found.matches))
    with conn.cursor() as cur:
        for rule, n, bad, examples in rows:
            cur.execute(KEEP_SQL, {"day": day, "at": found.at, "version": VERSION, "rule": rule, "n": n, "bad": bad, "examples": Jsonb(examples)})
    return len(rows)


DUE_SQL: Final = "SELECT max(checked_at) AS last FROM intel.audit_checks WHERE version = %(version)s AND day >= %(day)s"


def run(conn: Conn, *, at: datetime, clock: Callable[[], float], commit: bool = True) -> dict[str, Any] | None:
    """A look and what it found, kept; None when the last one is of a moment ago. ``commit``: False leaves the caller's transaction as its own (the tests)."""
    last = fetch_all(conn, DUE_SQL, {"version": VERSION, "day": product_day(at - timedelta(days=1))})[0]["last"]
    if last is not None and at - last < EVERY:
        return None
    found = look(conn, at=at, clock=clock)
    keep(conn, found)
    if commit:
        conn.commit()
    return found.as_log()
