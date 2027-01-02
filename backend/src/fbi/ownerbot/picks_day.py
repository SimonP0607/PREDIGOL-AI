"""The picks of the day, told to the owner (UX-603): one message when the first one is there, which fills up by itself as they end; and what the rest of the day's
matches lacked to give one.

WHICH PICKS. The ones his page shows him, told as it tells them. While ``FBI_PICK_IDEAS`` is ``on`` they are the ones born from the reading of a match, in evaluation: no
reader sees them, and the message says so. They come from ``fbi.picks.ideas.day.told`` (IA-661), which serves the page too: nothing is read, worded or rounded a second time
here, and what the page already shows withdrawn is not told as standing. When PrediGol publishes picks to its readers (``picks.daily_shown``), those of the day are told first
and as what they are.

WHY NOT. Of every match read that day with a price, by the idea that got furthest, as the page counts them (``day.without``), in the four words of the message.

Everything here is read only."""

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

from fbi.ai.day import universe
from fbi.core import selection_words
from fbi.core.country_names import club_side, team_names
from fbi.notify import service, words
from fbi.picks.ideas import day as page
from fbi.picks.ideas.job import mode
from fbi.picks.ideas.prices import least_odds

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


def _rows(conn: psycopg.Connection[Any], sql: str, params: Mapping[str, Any]) -> list[dict[str, Any]]:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(sql, params)
        return [dict(r) for r in cur.fetchall()]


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
    odds: Decimal | None
    """The price of the last look, and of a match that began the one it was given at; None when no house has it now."""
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


SIDES_SQL: Final = """
SELECT f.id, th.name AS home, th.is_national AS home_national, ta.name AS away, ta.is_national AS away_national, r.reg_goals_home, r.reg_goals_away
  FROM core.fixtures f
  JOIN core.teams th ON th.id = f.home_team_id
  JOIN core.teams ta ON ta.id = f.away_team_id
  LEFT JOIN core.fixture_results r ON r.fixture_id = f.id
 WHERE f.id = ANY(%(ids)s)
"""
"""Who plays each match, and how it ended."""

READERS_SQL: Final = """
SELECT i.pick_id AS id, i.fixture_id, i.market_key, i.selection, i.line, i.odds, coalesce(b.name, '') AS bookmaker, i.p_model AS p_page, f.kickoff_at, th.name AS home, th.is_national AS home_national, ta.name AS away, ta.is_national AS away_national,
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


def _sides(r: Mapping[str, Any]) -> tuple[str, str]:
    return side(str(r["home"]), bool(r["home_national"])), side(str(r["away"]), bool(r["away_national"]))


def _score(r: Mapping[str, Any]) -> tuple[int, int] | None:
    return None if r["reg_goals_home"] is None or r["reg_goals_away"] is None else (int(r["reg_goals_home"]), int(r["reg_goals_away"]))


def _how(result: str | None) -> str | None:
    """How a pick ended; None while it has not."""
    return None if not result or result.upper() not in ENDINGS else result.upper()


def _of_readers(r: Mapping[str, Any]) -> Pick:
    """A pick PrediGol published."""
    home, away = _sides(r)
    says = selection_words.whole(str(r["market_key"]), str(r["selection"]), r["line"], home=home, away=away, lang="es")
    return Pick(int(r["id"]), int(r["fixture_id"]), home, away, r["kickoff_at"], says[:1].upper() + says[1:], Decimal(r["odds"]), str(r["bookmaker"]), float(r["p_page"]),
                _how(r["ended"]), _score(r))


def _of_the_page(told_: page.Told, match: Mapping[str, Any]) -> Pick:
    """A pick of his page: its words, its price and its figure are the ones it shows."""
    says = told_.selection[0]
    return Pick(told_.pick_id, told_.fixture_id, *_sides(match), told_.kickoff_at, says[:1].upper() + says[1:], None if told_.odds is None else Decimal(str(told_.odds)),
                told_.bookmaker or "", (told_.pct or 0) / 100, _how(told_.result), _score(match))


def _matches_of(conn: psycopg.Connection[Any], ids: Sequence[int]) -> dict[int, dict[str, Any]]:
    return {int(r["id"]): r for r in _rows(conn, SIDES_SQL, {"ids": sorted(set(ids))})} if ids else {}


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


def picks(conn: psycopg.Connection[Any], day: date, *, at: datetime) -> Picks:
    """The day's picks: the readers' if there are any, and if not the owner's, in evaluation."""
    shown = [_of_readers(r) for r in _rows(conn, READERS_SQL, {"day": day})]
    if shown or mode() != "on":
        return Picks(tuple(shown))
    said = page.told(conn, day, moment=at)
    of = _matches_of(conn, [x.fixture_id for x in (*said.standing, *said.moved)])
    stands = {x.fixture_id for x in said.standing}
    back = {x.fixture_id: x for x in said.moved if x.state == page.WITHDRAWN and x.fixture_id not in stands}  # one that changed has another in its place
    return Picks(tuple(_of_the_page(x, of[x.fixture_id]) for x in said.standing), tuple(_of_the_page(x, of[x.fixture_id]) for x in back.values()), evaluation=True)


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
LACK_OF: Final[Mapping[str, Lack]] = {
    **dict.fromkeys(("sin_cuota", "pocas_casas", "cuota_vieja", "cuota_atipica", "cuota_baja", "precio_corto", "cifra_atrasada", "condiciones",
                     "en_estudio"), "price"), "en_duda": "doubt",
    **dict.fromkeys(("otra_idea", "amistoso", "sin_razones", "en_contra", "razones_ajenas", "cifra_en_contra", "contra_cronica"), "reasons"),
    **dict.fromkeys(("sin_estadistica", "sin_buscar", "sin_cifra"), "data")}
"""Each reason of the page in the words of the message. ``retirado`` has none: a match whose pick was taken back is told apart, by its name."""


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


def _nearest(conn: psycopg.Connection[Any], rows: Sequence[Mapping[str, Any]], *, limit: int) -> list[Near]:
    """The matches whose reading was clear and whose price fell short, the closest first, each by its best idea."""
    best: dict[int, tuple[Decimal, Mapping[str, Any], Decimal, Decimal]] = {}
    for r in rows:
        for i in r["ideas"] or ():
            price = i.get("price") or {}
            if i.get("why_not") != "precio_corto" or not price.get("page") or not price.get("odds"):
                continue
            paid, fair = Decimal(str(price["odds"])), least_odds(float(price["page"]))
            if int(r["fixture_id"]) not in best or paid / fair > best[int(r["fixture_id"])][0]:
                best[int(r["fixture_id"])] = (paid / fair, price, paid, fair)
    first = sorted(best.items(), key=lambda b: -b[1][0])[:limit]
    of, out = _matches_of(conn, [f for f, _ in first]), []
    for fixture, (_, price, paid, fair) in first:
        home, away = _sides(of[fixture])
        says = selection_words.whole(str(price["market"]), str(price["selection"]), Decimal(str(price["line"])), home=home, away=away, lang="es")
        out.append(Near(f"{home} {words.DASH} {away}", says, paid, fair))
    return out


def _read(conn: psycopg.Connection[Any], day: date) -> list[dict[str, Any]]:
    start, end = bounds(day)
    return _rows(conn, page.READ_SQL, {"start": start, "end": end})


def _gave(r: Mapping[str, Any]) -> bool:
    return any(i.get("outcome") == "pick" for i in r["ideas"] or ())


def closest(conn: psycopg.Connection[Any], day: date, *, limit: int = 5) -> list[Near]:
    """The matches of a day that came closest to a pick and gave none."""
    return _nearest(conn, [r for r in _read(conn, day) if not _gave(r)], limit=limit)


def matches(conn: psycopg.Connection[Any], day: date, *, at: datetime) -> Matches:
    """How many matches of the day had a price, how many were read and what the ones without a pick lacked."""
    every = [f for f in universe(conn, day=day, at=min(at, bounds(day)[1]), scheduled_only=False) if f.has_market]
    with_price = {f.fixture_id for f in every}
    rows = [r for r in _read(conn, day) if int(r["fixture_id"]) in with_price]
    said = page.told(conn, day, moment=at)
    stands = {x.fixture_id for x in said.standing}
    lacks: Counter[Lack] = Counter()
    for w in page.without(rows, said.standing, said.moved):
        if w.code in LACK_OF:
            lacks[LACK_OF[w.code]] += w.matches
    return Matches(priced=len(every), read=len(rows), gave=sum(int(r["fixture_id"]) in stands for r in rows), first=min((f.kickoff_at for f in every), default=None), lacks=lacks,
                   near=next(iter(_nearest(conn, [r for r in rows if not _gave(r)], limit=1)), None))


# ── the message ──────────────────────────────────────────────────────────────────────────────────────────────────────────


def _line(rank: int, p: Pick) -> tuple[str, str]:
    """A pick to be played, and what goes in bold of it."""
    head = f"{rank}. {p.match}"
    price = "" if p.odds is None else f", a {words.number(p.odds)}" + (f" en {p.bookmaker}" if p.bookmaker else "")
    asks = "" if p.odds is None else f" La cuota pide {round(100 / float(p.odds))} %."
    return f"{head}, {words.clock(p.kickoff_at)}\n{p.says}{price}\nProbabilidad {round(p.page * 100)} %.{asks}", head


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
    found = picks(conn, day, at=at)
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
