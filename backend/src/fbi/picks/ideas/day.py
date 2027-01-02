"""The picks of a day as the owner is told them (IA-661): what a message «Picks de hoy» says, made with the reading that serves the page.

WHY. The owner's message of the day and his page of Picks are two places that speak of the same picks. A message that read the tables by itself would word a
selection its own way, round a figure its own way, and call «standing» what the page already shows withdrawn. So the message is given this, and reads nothing else:
every pick here is the one of contract C-19 (``fbi.api.services.idea_picks.pick``) - its selection as the page writes it, its price and its figure of the last look,
how it stands and the words of each step of its life - and the five of the front are the day's set of Inicio (``idea_board.day_set``). The review of every half an
hour (``fbi.api.audits.one_account``) puts this beside the page.

WHAT IT GIVES, of the matches that kick off on one day of Bogotá:

    standing   the picks that stand, in the order of the page: the result and the goals by what is behind them, and then the corners, cards and shots
    moved      the ones withdrawn or changed, with the words of that step: why
    studied    how many are kept to be studied (over 3,00): no pick
    without    of the matches read that have no pick standing, how many and why - by the reason of the idea that got furthest

Read only, and nothing is computed here: no figure, no price and no reason is worked out again.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Final

from fbi.api.contracts.intelligence import idea_picks as c19
from fbi.api.contracts.intelligence.base import Missing
from fbi.api.repositories import Conn, fetch_all
from fbi.api.services import idea_board, idea_picks
from fbi.core.clock import now
from fbi.picks.daily import day_bounds
from fbi.picks.ideas import catalogue as cat
from fbi.picks.ideas import words
from fbi.picks.ideas.words import Pair
from fbi.statmath import formulas as fx

STANDS: Final = ("a_la_espera", "confirmado")
WITHDRAWN: Final = "retirado"
"""The reason of a match whose only picks were withdrawn or changed: it had one."""

REACHED: Final[tuple[str, ...]] = (
    "otra_idea", "amistoso", "sin_estadistica", "sin_buscar", "sin_razones", "en_contra", "razones_ajenas", "sin_cuota", "sin_cifra", "cifra_en_contra", "contra_cronica",
    "pocas_casas", "cuota_vieja", "cuota_atipica", "en_estudio", "cuota_baja", "precio_corto", "cifra_atrasada", "condiciones", "en_duda")
"""How far an idea got before it gave no pick, the nearest to one last (``fbi.picks.ideas.choose.choose`` asks in this order; what is kept to be studied, over 3,00,
before the ones the price alone stopped). A match is told by the idea that got furthest: «lectura clara, sin pick» says more of it than the idea nothing spoke for.
``otra_idea`` is of a match that has a pick, and is first: it never tells a match without one unless nothing else does. A test holds every reason of the catalogue here
(``tests/unit/test_picks_of_the_day_ia661.py``)."""

READ_SQL: Final = """
WITH last AS (
    SELECT DISTINCT ON (r.fixture_id, split_part(r.version, '-', 1)) r.fixture_id, r.version, r.known_at, r.ideas
      FROM intel.pick_readings r JOIN core.fixtures f ON f.id = r.fixture_id
     WHERE f.kickoff_at >= %(start)s AND f.kickoff_at < %(end)s
     ORDER BY r.fixture_id, split_part(r.version, '-', 1), r.known_at DESC, r.id DESC)
SELECT l.fixture_id, max(l.known_at) AS known_at, jsonb_agg(i ORDER BY l.version DESC, n) AS ideas
  FROM last l, jsonb_array_elements(l.ideas) WITH ORDINALITY AS x(i, n)
 GROUP BY l.fixture_id
"""
"""The last reading of each match of the day, the two catalogues together (``idea_picks.READING_SQL``, of every match of a day)."""


@dataclass(frozen=True, slots=True)
class Told:
    """One pick as its page tells it."""

    pick_id: int
    fixture_id: int
    kickoff_at: datetime
    competition: str
    home: str
    away: str
    selection: Pair
    """As the page writes it: «Rangers gana por dos goles o más»."""
    odds: float | None
    """The best price of the last look; of a match that has started, or of a pick nobody has looked at again, the one it was given at. None: nobody prices it now."""
    bookmaker: str | None
    """Whose that price is."""
    pct: int | None
    """The page's figure, of the same look."""
    pays: bool | None
    """Whether that price still pays its least odds; None once the match has started."""
    state: str
    """``a_la_espera`` (of the official line-ups), ``confirmado`` (looked at with them), ``retirado`` or ``cambiado``."""
    note: Pair | None
    """Of one that stands, what it waits for or how the last look at it ended; of one withdrawn or changed, why."""
    apart: bool
    """A corner, a card or a shot: in evaluation in its match and never among the five of the front."""
    front: bool
    """One of the five of the day (Inicio's)."""
    result: str | None
    """How it ended, once settled: ``win``, ``loss``, ``push``…"""
    units: float | None = None
    """How much of a unit it was given with (IA-722): 1, 0,5 or 0,25; 0, when a limit left it no room; None, when it carries none or is of before the rule. Of the owner alone (D8)."""


@dataclass(frozen=True, slots=True)
class Without:
    """Matches without a pick, of one reason."""

    code: str
    matches: int
    text: Pair


@dataclass(frozen=True, slots=True)
class Day:
    day: date
    at: datetime
    read_at: datetime | None
    """When the last match of the day was read; None: none has been."""
    standing: tuple[Told, ...]
    moved: tuple[Told, ...]
    studied: int
    matches: int
    """The matches of the day that were read."""
    without: tuple[Without, ...]
    """The most frequent reason first."""


def _said(w: c19.Words) -> Pair:
    return w.es, w.en


def _given(x: Any) -> Any | None:
    return None if isinstance(x, Missing) else x


def one(p: c19.IdeaPickPrivate, row: Mapping[str, Any], *, front: bool) -> Told:
    """A pick of C-19 as the message tells it. Pure."""
    standing = p.stands in STANDS
    looked = p.now if isinstance(p.now, c19.Now) else None
    first = int(fx.half_up(float(row["p_page"]) * 100))
    odds, pct = (p.selection.odds, first) if looked is None else (_given(looked.odds), _given(looked.pct) or first)  # as its card: a look without a figure keeps the one it was given with
    whose = p.selection.bookmaker if looked is None else _given(looked.bookmaker)
    note = next(((s.es, s.en) for s in p.text if s.role == "depends"), None) if standing else _said(p.life[-1].text)
    return Told(
        pick_id=p.id, fixture_id=p.match.fixture_id, kickoff_at=p.match.kickoff_at, competition=p.match.competition.name, home=p.match.home.name, away=p.match.away.name,
        selection=_said(p.selection.label), odds=odds, bookmaker=whose, pct=pct, pays=None if looked is None else looked.pays, state=p.stands, note=note, apart=p.idea.apart,
        front=front, result=p.result.result if isinstance(p.result, c19.Result) else None, units=None if p.stake is None else p.stake.units)


def furthest(ideas: Sequence[Mapping[str, Any]]) -> Mapping[str, Any] | None:
    """The idea of a match that got nearest to a pick without giving one (``REACHED``); None when every one gave one. Pure."""
    left = [i for i in ideas if i.get("outcome") != "pick" and i.get("why_not") in REACHED]
    return max(left, key=lambda i: REACHED.index(str(i["why_not"])), default=None)


def of_many(code: str) -> Pair:
    """A reason said of several matches at once: the sentence of the page (``words.why_not``) without the figures of one of them."""
    if code == WITHDRAWN:
        return "Tenían un pick y se retiró o se cambió.", "They had a pick and it was withdrawn or changed."
    if code in _OF_MANY:
        es, en = _OF_MANY[code]
        said = [{"lowest": words.odds(cat.LOWEST, spanish), "priority": words.odds(cat.PRIORITY_TO, spanish), "highest": words.odds(cat.HIGHEST, spanish)}
                for spanish in (True, False)]
        return es.format(**said[0]), en.format(**said[1])
    return words.why_not({"why_not": code})


_OF_MANY: Final[dict[str, Pair]] = {
    "cifra_en_contra": ("La lectura lo dice y nuestra cifra no.", "The reading says so and our figure does not."),
    "cuota_baja": ("Paga menos de {lowest}: no sale como pick suelto.", "It pays under {lowest}: it is no pick by itself."),
    "precio_corto": ("Lectura clara, sin pick: la mejor cuota no llega a lo justo.", "A clear reading, no pick: the best price is short of the fair one."),
    "cifra_atrasada": ("Las casas se movieron después de nuestra cifra, y un pick no sale con una cifra atrasada.",
                       "The houses moved after our figure was made, and no pick is given with a figure that is behind."),
    "condiciones": ("De {priority} a {highest} pedimos más, y no lo cumple.", "From {priority} to {highest} we ask for more, and it falls short."),
    "en_estudio": ("Paga más de {highest}: queda en estudio.", "It pays over {highest}: it is kept to be studied."),
    "en_duda": ("Depende de un jugador en duda: espera a la alineación oficial.", "It depends on a player in doubt: it waits for the official line-ups.")}
"""The reasons whose sentence carries the figures of one match (its price, its figure, who is in doubt), said without them."""


def without(read: Sequence[Mapping[str, Any]], standing: Sequence[Told], moved: Sequence[Told]) -> tuple[Without, ...]:
    """Of the matches read with no pick standing, how many of each reason; the most frequent first, and then as near to a pick as it got. Pure."""
    has, had = {t.fixture_id for t in standing}, {t.fixture_id for t in moved}
    count: Counter[str] = Counter()
    for r in read:
        match = int(r["fixture_id"])
        if match in has:
            continue
        if match in had:
            count[WITHDRAWN] += 1
        elif (far := furthest(r["ideas"] or ())) is not None:
            count[str(far["why_not"])] += 1
    order = (*REACHED, WITHDRAWN)
    return tuple(Without(code, n, of_many(code)) for code, n in sorted(count.items(), key=lambda x: (-x[1], -order.index(x[0]))))


def told(conn: Conn, day: date, *, moment: datetime | None = None) -> Day:
    """The picks of the matches of one day of Bogotá, as the page tells them at ``moment`` (now)."""
    at = moment or now()
    start, end = day_bounds(day)
    rows = fetch_all(conn, idea_picks.PICKS_SQL, {"fixture": None, "since": start, "until": end})
    given = [r for r in rows if r["scope"] == "pick"]
    of_the_day = idea_board.day_set(conn, day, moment=at)
    five = set() if of_the_day is None else {i.pick_id for i in of_the_day.items}
    all_ = [one(idea_picks.pick(r, at), r, front=int(r["id"]) in five) for r in given]
    standing = sorted((t for t in all_ if t.state in STANDS), key=lambda t: t.apart)  # the counts after the others, each in the order of their reasons
    moved = [t for t in all_ if t.state not in STANDS]
    read = fetch_all(conn, READ_SQL, {"start": start, "end": end})
    return Day(day=day, at=at, read_at=max((r["known_at"] for r in read), default=None), standing=tuple(standing), moved=tuple(moved),
               studied=sum(1 for r in rows if r["scope"] == "estudio"), matches=len(read), without=without(read, standing, moved))


__all__ = ["REACHED", "STANDS", "Day", "Told", "Without", "furthest", "of_many", "one", "told", "without"]
