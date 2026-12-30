"""The picks of the day, told to the owner (UX-603): one message when the first one is there, which fills up by itself as they end; and what the rest of the day's
matches lacked to give one.

WHICH PICKS. The ones his page shows him. While ``FBI_PICK_IDEAS`` is ``on`` they are the ones born from the reading of a match (``fbi.picks.ideas``), in evaluation:
no reader sees them, and the message says so. When PrediGol publishes picks to its readers (``picks.daily_shown``), those of the day are told first and as what they
are. Nothing is computed here: a pick is told with the figure and the price it was given with, and how it ended is what was settled.

WHY NOT. Of every match read that day, its last reading says why each idea gave no pick (``intel.pick_readings``); a match counts once, by the idea that came closest.

The worker's: it reads what the messenger may not. Everything here is read only."""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Any, Final, Literal

import psycopg
import structlog
from psycopg.rows import dict_row, tuple_row

from fbi.core import selection_words
from fbi.core.country_names import club_side, team_names
from fbi.notify import service, words

log = structlog.get_logger(__name__)

KIND: Final = "picks_day"
SHOWN: Final = 8
"""The most picks written one by one; how many more there are is said."""
FROM: Final = time(6, 0)
"""Before this hour the day has just begun: the picks of a match at dawn are told with the others."""
Ending = Literal["WIN", "HALF_WIN", "PUSH", "VOID", "HALF_LOSS", "LOSS"]
ENDINGS: Final[Mapping[str, tuple[str, str, str]]] = {
    "WIN": ("✅", "ganado", "ganados"), "HALF_WIN": ("✅", "medio ganado", "medio ganados"), "LOSS": ("❌", "perdido", "perdidos"),
    "HALF_LOSS": ("❌", "medio perdido", "medio perdidos"), "PUSH": ("↩️", "devuelto", "devueltos"), "VOID": ("↩️", "anulado", "anulados")}
"""How a pick ended: its drawing and its word, one and several."""


def key(day: date) -> str:
    return f"{KIND}:{day.isoformat()}"


def bounds(day: date) -> tuple[datetime, datetime]:
    start = datetime.combine(day, time(), tzinfo=words.ZONE)
    return start, start + timedelta(days=1)


def side(name: str, national: bool) -> str:
    """A side as the page calls it in Spanish."""
    return (next((x.text for x in team_names(name) if x.language == "es"), name) if national else club_side(name, "es")) or name


@dataclass(frozen=True, slots=True)
class Pick:
    """A pick of the day, as it was given, and how it ended if it did."""

    id: int
    fixture_id: int
    home: str
    away: str
    kickoff_at: datetime
    says: str
    odds: Decimal
    bookmaker: str
    page: float
    ended: str | None = None
    score: tuple[int, int] | None = None

    @property
    def match(self) -> str:
        return f"{self.home} {words.DASH} {self.away}"

    @property
    def result(self) -> str:
        """The sides with their score between them."""
        return self.match if self.score is None else f"{self.home} {self.score[0]}{words.DASH}{self.score[1]} {self.away}"


IDEAS_SQL: Final = """
SELECT p.id, p.fixture_id, p.market_key, p.selection, p.line, p.odds, p.bookmaker, p.p_page, p.content->'pick'->>'es' AS says, last.event,
       f.kickoff_at, th.name AS home, th.is_national AS home_national, ta.name AS away, ta.is_national AS away_national,
       res.status AS ended, r.reg_goals_home, r.reg_goals_away
  FROM intel.idea_picks p
  JOIN core.fixtures f ON f.id = p.fixture_id
  JOIN core.teams th ON th.id = f.home_team_id
  JOIN core.teams ta ON ta.id = f.away_team_id
  JOIN LATERAL (SELECT e.event FROM intel.idea_pick_events e WHERE e.pick_id = p.id ORDER BY e.at DESC, e.id DESC LIMIT 1) last ON true
  LEFT JOIN core.fixture_results r ON r.fixture_id = f.id
  LEFT JOIN LATERAL (SELECT x.status FROM intel.idea_pick_results x WHERE x.pick_id = p.id ORDER BY x.settled_at DESC, x.id DESC LIMIT 1) res ON true
 WHERE p.scope = 'pick' AND f.kickoff_at >= %(start)s AND f.kickoff_at < %(end)s
 ORDER BY p.version DESC, p.strength DESC, f.kickoff_at, p.id
"""
"""The result and the goals first (``ideas-v1``), the counts after them, each in the order of their reasons: as his page has them."""

READERS_SQL: Final = """
SELECT i.pick_id AS id, i.fixture_id, i.market_key, i.selection, i.line, i.odds, coalesce(b.name, '') AS bookmaker, i.p_model AS p_page, NULL AS says,
       'publicado' AS event, f.kickoff_at, th.name AS home, th.is_national AS home_national, ta.name AS away, ta.is_national AS away_national,
       nullif(i.status, 'PENDING') AS ended, r.reg_goals_home, r.reg_goals_away
  FROM picks.daily_shown d
  JOIN picks.daily_sets s ON s.day = d.day AND s.source = 'qualified'
  JOIN picks.daily_set_items i ON i.set_id = s.id AND i.rank = d.rank
  JOIN core.fixtures f ON f.id = i.fixture_id
  JOIN core.teams th ON th.id = f.home_team_id
  JOIN core.teams ta ON ta.id = f.away_team_id
  LEFT JOIN picks.picks p ON p.id = i.pick_id
  LEFT JOIN market.bookmakers b ON b.id = p.bookmaker_id
  LEFT JOIN core.fixture_results r ON r.fixture_id = f.id
 WHERE d.day = %(day)s ORDER BY d.rank
"""


def _pick(r: Mapping[str, Any]) -> Pick:
    home, away = side(str(r["home"]), bool(r["home_national"])), side(str(r["away"]), bool(r["away_national"]))
    if r["says"]:
        from fbi.core import side_names
        from fbi.core.said_here import said_here

        says = said_here(side_names.told(str(r["says"]), side_names.marks(str(r["home"]), str(r["away"]), national=bool(r["home_national"])), spanish=True))
    else:
        says = selection_words.whole(str(r["market_key"]), str(r["selection"]), r["line"], home=home, away=away, lang="es")
    score = None if r["reg_goals_home"] is None or r["reg_goals_away"] is None else (int(r["reg_goals_home"]), int(r["reg_goals_away"]))
    return Pick(int(r["id"]), int(r["fixture_id"]), home, away, r["kickoff_at"], says[:1].upper() + says[1:], Decimal(r["odds"]), str(r["bookmaker"]), float(r["p_page"]),
                r["ended"] and str(r["ended"]).upper(), score)


@dataclass(frozen=True, slots=True)
class Picks:
    """The picks of a day: the ones that stand or were played, and how many were taken back before their match."""

    given: tuple[Pick, ...] = ()
    withdrawn: tuple[Pick, ...] = ()
    evaluation: bool = False
    """Whether nobody but the owner sees them."""

    @property
    def over(self) -> bool:
        return bool(self.given) and all(p.ended for p in self.given)

    def ways(self) -> str:
        """«2 ganados y 1 perdido»; the ones still to end, last."""
        ended = Counter(p.ended for p in self.given if p.ended)
        left = sum(p.ended is None for p in self.given)
        return words.listed([*(words.n(ended[code], one, many) for code, (_, one, many) in ENDINGS.items() if ended[code]),
                             *([f"{left} por terminar"] if left else [])])


def ideas_on() -> bool:
    from fbi.picks.ideas.job import mode

    return mode() == "on"


def picks(conn: psycopg.Connection[Any], day: date) -> Picks:
    """The day's picks: the readers' if there are any, and if not the owner's, in evaluation."""
    start, end = bounds(day)
    with conn.cursor(row_factory=dict_row) as cur:
        shown = [_pick(r) for r in cur.execute(READERS_SQL, {"day": day}).fetchall()]
        if shown or not ideas_on():
            return Picks(tuple(shown))
        rows = cur.execute(IDEAS_SQL, {"start": start, "end": end}).fetchall()
    stands = [r for r in rows if r["event"] in ("publicado", "confirmado") or r["ended"]]
    played = {r["fixture_id"] for r in stands}
    back = {r["fixture_id"]: r for r in rows if r["event"] == "retirado" and r["fixture_id"] not in played}  # one that changed has another in its place
    return Picks(tuple(_pick(r) for r in stands), tuple(_pick(r) for r in back.values()), evaluation=True)


# ── the day's matches, and why the others gave none ──────────────────────────────────────────────────────────────────────


@dataclass(frozen=True, slots=True)
class Near:
    """The match that came closest: its reading was clear and its price too short."""

    match: str
    says: str
    paid: Decimal
    fair: Decimal

    def text(self, *, now: bool = False) -> str:
        """The match, what was looked for, «Pagaba 1,80 y tenía que pagar 1,86»."""
        says = self.says[:1].lower() + self.says[1:] if self.says.startswith(("Más", "Menos", "Marcan", "Ambos", "Gana", "Empate")) else self.says
        pays, asks = ("Paga", "tiene") if now else ("Pagaba", "tenía")
        return f"{self.match}, {says}. {pays} {words.number(self.paid)} y {asks} que pagar {words.number(self.fair)}"


Lack = Literal["price", "doubt", "reasons", "data"]
LACKS: Final[Mapping[Lack, tuple[str, str]]] = {
    "price": ("no pagaba lo suficiente", "no pagaban lo suficiente"), "doubt": ("quedó en duda", "quedaron en duda"),
    "reasons": ("no tenía razones suficientes", "no tenían razones suficientes"), "data": ("no tenía datos", "no tenían datos")}
"""What a match lacked, the nearest to a pick first."""
_PRICE: Final = frozenset({"sin_cuota", "pocas_casas", "cuota_vieja", "cuota_atipica", "cuota_baja", "precio_corto", "condiciones", "en_estudio"})
_DOUBT: Final = frozenset({"en_duda"})
_DATA: Final = frozenset({"sin_estadistica", "sin_buscar", "sin_cifra"})


def lack_of(ideas: Sequence[Mapping[str, Any]]) -> Lack:
    """What a match lacked, by the idea that came closest: a clear reading at a short price, one that waits for a player, one without the reasons - or none could be
    looked for, because the league brings no figures."""
    why = {str(i["why_not"]) for i in ideas if i.get("why_not")}
    return "price" if why & _PRICE else "doubt" if why & _DOUBT else "data" if why and why <= _DATA else "reasons"


@dataclass(frozen=True, slots=True)
class Matches:
    """A day of football as the picks see it."""

    priced: int = 0
    read: int = 0
    gave: int = 0
    first: datetime | None = None
    lacks: Counter[Lack] = field(default_factory=Counter)
    near: Near | None = None

    def gave_words(self) -> str:
        """«De 72 partidos con cuotas, se analizaron 58 y 3 dieron un pick.»"""
        return (f"De {words.n(self.priced, 'partido', 'partidos')} con cuotas, se {'analizó' if self.read == 1 else 'analizaron'} {self.read} y "
                f"{words.n(self.gave, 'dio un pick', 'dieron un pick') if self.gave else 'ninguno dio un pick'}.")

    def why(self) -> str:
        """«18 no pagaban lo suficiente, 5 quedaron en duda y 9 no tenían datos»."""
        return words.listed([f"{self.lacks[k]} {one if self.lacks[k] == 1 else many}" for k, (one, many) in LACKS.items() if self.lacks[k]]) if self.lacks else ""


READINGS_SQL: Final = """
SELECT DISTINCT ON (r.fixture_id) r.fixture_id, r.ideas, th.name AS home, th.is_national AS home_national, ta.name AS away, ta.is_national AS away_national,
       EXISTS (SELECT 1 FROM intel.idea_picks p WHERE p.fixture_id = r.fixture_id AND p.scope = 'pick') AS gave
  FROM core.fixtures f
  JOIN intel.pick_readings r ON r.fixture_id = f.id AND r.version = %(version)s
  JOIN core.teams th ON th.id = f.home_team_id
  JOIN core.teams ta ON ta.id = f.away_team_id
 WHERE f.kickoff_at >= %(start)s AND f.kickoff_at < %(end)s
 ORDER BY r.fixture_id, r.known_at DESC
"""


def _nearest(rows: Sequence[Mapping[str, Any]]) -> list[Near]:
    """The matches whose reading was clear and whose price fell short, the closest first, each by its best idea."""
    from fbi.picks.ideas.prices import least_odds

    best: dict[int, tuple[Decimal, Near]] = {}
    for r in rows:
        for i in r["ideas"]:
            price = i.get("price") or {}
            if i.get("why_not") != "precio_corto" or not price.get("page") or not price.get("odds"):
                continue
            home, away = side(str(r["home"]), bool(r["home_national"])), side(str(r["away"]), bool(r["away_national"]))
            paid, fair = Decimal(str(price["odds"])), least_odds(float(price["page"]))
            near = Near(f"{home} {words.DASH} {away}", selection_words.whole(str(price["market"]), str(price["selection"]), Decimal(str(price["line"])), home=home, away=away, lang="es"),
                        paid, fair)
            if int(r["fixture_id"]) not in best or paid / fair > best[int(r["fixture_id"])][0]:
                best[int(r["fixture_id"])] = (paid / fair, near)
    return [x for _, x in sorted(best.values(), key=lambda b: -b[0])]


def _read(conn: psycopg.Connection[Any], day: date) -> list[dict[str, Any]]:
    from fbi.picks.ideas.catalogue import VERSION

    start, end = bounds(day)
    with conn.cursor(row_factory=dict_row) as cur:
        return cur.execute(READINGS_SQL, {"start": start, "end": end, "version": VERSION}).fetchall()


def closest(conn: psycopg.Connection[Any], day: date, *, limit: int = 5) -> list[Near]:
    """The matches of a day that came closest to a pick and gave none."""
    return _nearest([r for r in _read(conn, day) if not r["gave"]])[:limit]


def matches(conn: psycopg.Connection[Any], day: date, *, at: datetime) -> Matches:
    """How many matches of the day had a price, how many were read and what the ones without a pick lacked."""
    from fbi.ai.day import universe

    every = [f for f in universe(conn, day=day, at=min(at, bounds(day)[1]), scheduled_only=False) if f.has_market]
    rows = _read(conn, day)
    with_price = {f.fixture_id for f in every}
    rows = [r for r in rows if int(r["fixture_id"]) in with_price]
    none = [r for r in rows if not r["gave"]]
    return Matches(priced=len(every), read=len(rows), gave=len(rows) - len(none), first=min((f.kickoff_at for f in every), default=None),
                   lacks=Counter(lack_of(r["ideas"]) for r in none), near=next(iter(_nearest(none)), None))


# ── the message ──────────────────────────────────────────────────────────────────────────────────────────────────────────


def _line(rank: int, p: Pick) -> tuple[str, str]:
    """A pick to be played, and what goes in bold of it."""
    head = f"{rank}. {p.match}"
    price = f", a {words.number(p.odds)}" + (f" en {p.bookmaker}" if p.bookmaker else "")
    return (f"{head}, {words.clock(p.kickoff_at)}\n{p.says}{price}\n"
            f"Probabilidad {round(p.page * 100)} %. La cuota pide {round(100 / float(p.odds))} %."), head


def _ended(p: Pick) -> str:
    return f"{ENDINGS[str(p.ended)][0]} {p.result}. {p.says}"


def message(day: date, found: Picks, seen: Matches) -> service.Draft:
    """Pure: the whole message, as it is now."""
    total = len(found.given)
    title = f"Picks de hoy: {total}" if not found.over else f"El pick de hoy: {found.ways()[2:]}" if total == 1 else f"Picks de hoy: {found.ways()}"
    bold: list[str] = []
    if found.over:
        blocks = ["\n".join(_ended(p) for p in sorted(found.given, key=lambda p: (p.kickoff_at, p.id))[:SHOWN * 2])]
    else:
        ended = [p for p in found.given if p.ended]
        blocks = [seen.gave_words()] if seen.read else []
        if ended:
            blocks.append("\n".join(_ended(p) for p in ended[:SHOWN]))
        to_play = [(i, p) for i, p in enumerate(found.given, start=1) if p.ended is None]
        for rank, p in to_play[:SHOWN]:
            text, head = _line(rank, p)
            blocks.append(text)
            bold.append(head)
        if len(to_play) > SHOWN:
            blocks.append(f"Y {len(to_play) - SHOWN} más, en la página.")
    if found.withdrawn:
        blocks.append(f"{'Se retiró' if len(found.withdrawn) == 1 else 'Se retiraron'} antes del partido: {words.listed([p.match for p in found.withdrawn[:4]])}.")
    if not found.over and seen.lacks:
        others = sum(seen.lacks.values())
        blocks.append(f"{'El otro' if others == 1 else f'Los otros {others}'}: {seen.why()}.")
    if found.evaluation:
        blocks.append("En evaluación: solo los ves tú.")
    buttons = [[["Ver los picks", "/picks", *([] if found.over else [service.DO])]], [["Ver lo analizado", f"{service.ASK}seen:{day.isoformat()}"]]]
    return service.Draft(KIND, key(day), title, "\n\n".join(blocks), {"day": day.isoformat(), "bold": bold, "buttons": buttons, **({"done": True} if found.over else {})})


def told(conn: psycopg.Connection[Any], day: date, *, at: datetime) -> service.Draft | None:
    """The message of a day as it is now; None when the day has no pick, neither standing nor played."""
    found = picks(conn, day)
    return message(day, found, matches(conn, day, at=at)) if found.given else None


def drafts(conn: psycopg.Connection[Any], *, at: datetime) -> list[service.Draft]:
    """The message of today's picks, once: the first time there is one."""
    local = at.astimezone(words.ZONE)
    if local.time() < FROM:
        return []
    with conn.cursor(row_factory=tuple_row) as cur:
        if cur.execute("SELECT 1 FROM audit.notifications WHERE dedup_key = %s", (key(local.date()),)).fetchone():
            return []
    try:
        with conn.transaction():
            now_ = told(conn, local.date(), at=at)
    except Exception as exc:
        log.error("picks_day.failed", error=type(exc).__name__)
        return []
    return [] if now_ is None else [now_]
