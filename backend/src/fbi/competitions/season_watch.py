"""The daily watch of the seasons and the rulebooks (IA-494; Plan Maestro 4.2: «verificar automáticamente lo que pueda haber cambiado»).

WHY
---
What PrediGol knows of a competition is good for a season. Three things could end that without anybody noticing: the provider opening the
next season (Libertadores, Sudamericana and twenty more had 2027 open on 21-dic-2026, days before their regulations were read), a decision
that changes a table after its rulebook was checked (a sanction, a result decided off the pitch), and a round the rulebook does not know
(the Primera B of Colombia counted the wrong final for three weeks). This module says each of them the morning it happens.

WHAT
----
* ``seasons`` - the newest season the provider lists of each competition PrediGol follows: said the day it is opened, and again from three weeks
  before it starts, while it has no rulebook or, a league, its table's zones unread. A competition whose organiser publishes no regulation
  (``coverage.yaml``: ``no_official_source_read``) or that is out of scope is not asked for again here: the review calendar does it.
* ``tables`` - every rulebook of a season being played against the provider's own table (``fbi.competitions.table_check``): points that are not
  the ones the results give, another order of level clubs than the one known, rounds no phase covers, pairings with other legs, and a
  rulebook in shadow whose table agrees, ready to be made active.
* ``results`` - the matches whose day went by and have no result: abandoned, interrupted, or never closed by the provider. Coquimbo Unido -
  Huachipato of 30-aug-2026 was completed on 16-sep (0-1, the ANFP's report); the provider left it interrupted, and its final table of
  Chile 2026 is one match and three points short.
* ``calendar`` - the readings of ``config/competitions/review_calendar.yaml`` whose day has come.

Pure: rows, rulebooks and checks in, findings (``fbi.competitions.card.WatchItem``) out. The reading of the database is
``fbi.ai.competition_watch``.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from datetime import date, datetime, timedelta
from typing import Any, Final
from zoneinfo import ZoneInfo

from fbi.competitions import rules as rl
from fbi.competitions import sheet as sh
from fbi.competitions import table_check as tc
from fbi.competitions.card import WatchItem
from fbi.competitions.review_calendar import Calendar

BOGOTA: Final = ZoneInfo("America/Bogota")
SOON_DAYS: Final = 21
"""A season without its rulebook or its zones is said again from this many days before it starts."""
NEW_DAYS: Final = 1
"""A season the provider listed for the first time yesterday or today is said as opened."""
OVER_DAYS: Final = 10
"""A season whose last match was longer ago is over: its table is not compared any more."""
AHEAD_DAYS: Final = 14
STARTED_DAYS: Final = 60
"""A season that started longer ago than this, with its last match past, is not one that opens."""
MISSING_FROM: Final = 3
MISSING_UNTIL: Final = 10
"""A match with no result is said from three days after it until ten; and again for ``OVER_DAYS`` once its season has no match left, when the
final table is short of it. In between, the organiser has it to be played again or decided."""

SEASONS_SQL: Final = """
SELECT c.provider_league_id AS id, c.name, c.country, s.season, s.start_date, s.end_date,
       (SELECT min(f.kickoff_at) FROM core.fixtures f WHERE f.competition_season_id = s.id) AS first_kickoff,
       (SELECT max(f.kickoff_at) FROM core.fixtures f WHERE f.competition_season_id = s.id) AS last_kickoff,
       (SELECT count(*) FROM core.fixtures f WHERE f.competition_season_id = s.id
         AND f.kickoff_at BETWEEN %(now)s AND %(now)s + make_interval(days => %(ahead)s)) AS ahead,
       (SELECT min(v.observed_at) FROM raw.league_coverage v WHERE v.provider_league_id = c.provider_league_id AND v.season = s.season) AS first_seen
  FROM core.competitions c
  JOIN LATERAL (SELECT cs.* FROM core.competition_seasons cs WHERE cs.competition_id = c.id ORDER BY cs.season DESC LIMIT 1) s ON true
 WHERE c.is_tracked AND c.provider_league_id IS NOT NULL
 ORDER BY c.provider_league_id
"""
"""The newest season the provider lists of each tracked competition, whether or not it calls it current."""

PLAYING_SQL: Final = """
SELECT c.provider_league_id AS id, c.name, c.country, s.season,
       count(*) FILTER (WHERE f.kickoff_at BETWEEN %(now)s AND %(now)s + make_interval(days => %(ahead)s)) AS ahead
  FROM core.fixtures f
  JOIN core.competition_seasons s ON s.id = f.competition_season_id
  JOIN core.competitions c ON c.id = s.competition_id
 WHERE c.provider_league_id = ANY(%(ids)s)
   AND f.kickoff_at BETWEEN %(now)s - make_interval(days => %(over)s) AND %(now)s + make_interval(days => %(ahead)s)
 GROUP BY 1, 2, 3, 4 ORDER BY 1, 4
"""
"""The seasons of the competitions with a rulebook that have a match in the days around now: the ones whose table is compared."""

RESULTS_SQL: Final = """
SELECT c.provider_league_id AS id, c.name, c.country, s.season, f.status_short AS status, f.kickoff_at, th.name AS home, ta.name AS away,
       l.last_kickoff, l.ahead
  FROM core.fixtures f
  JOIN core.competition_seasons s ON s.id = f.competition_season_id
  JOIN core.competitions c ON c.id = s.competition_id
  JOIN core.teams th ON th.id = f.home_team_id
  JOIN core.teams ta ON ta.id = f.away_team_id
  JOIN LATERAL (SELECT max(g.kickoff_at) AS last_kickoff,
                       count(*) FILTER (WHERE g.kickoff_at BETWEEN %(now)s AND %(now)s + make_interval(days => %(ahead)s)) AS ahead
                  FROM core.fixtures g WHERE g.competition_season_id = s.id) l ON true
 WHERE c.is_tracked AND f.kickoff_at < %(now)s - make_interval(days => %(from)s) AND f.kickoff_at > %(now)s - make_interval(days => 400)
   AND (f.status_group IN ('scheduled', 'live') OR f.status_short = 'ABD')
   AND NOT EXISTS (SELECT 1 FROM core.fixtures g
                    WHERE g.competition_season_id = f.competition_season_id AND g.id <> f.id AND g.round IS NOT DISTINCT FROM f.round
                      AND g.home_team_id = f.home_team_id AND g.away_team_id = f.away_team_id AND g.kickoff_at > f.kickoff_at)
 ORDER BY c.provider_league_id, f.kickoff_at
"""
"""The matches past their day that the provider never closed. One it wrote again under another number (the same round, the same clubs, the
same ground, a later day: Rangers - Aberdeen of 31-oct-2026, played on 24-nov) is not one of them."""

NOT_ASKED: Final = frozenset({"no_official_source_read", "outside_scope"})
"""Reasons of ``coverage.yaml`` that need no daily reminder: nothing was published, or nothing is to be written."""


def _day(value: Any) -> date | None:
    if isinstance(value, datetime):
        return value.date()
    return value if isinstance(value, date) else None


def _day_here(value: Any) -> date | None:
    """The day of a match for the owner: in Colombia (Coquimbo Unido - Huachipato, 31-aug 00:00 UTC, was played on 30-aug)."""
    return _day(value.astimezone(BOGOTA) if isinstance(value, datetime) else value)


def _short(day: date) -> str:
    return day.strftime("%d-%m-%Y")


def seasons(rows: Iterable[Mapping[str, Any]], *, today: date, zones_reviewed: Callable[[tuple[int, int]], bool],
            library: rl.Library | None = None, base: sh.Loaded | None = None) -> list[WatchItem]:
    """The newest seasons that need a reading (module docstring), from the rows of ``SEASONS_SQL``."""
    lib = library or rl.library()
    out: list[WatchItem] = []
    for r in rows:
        league, season = int(r["id"]), int(r["season"])
        entry = sh.entry_of(league, base=base)
        kind = None if entry is None else entry.kind
        starts = [d for d in (_day(r.get("start_date")), _day(r.get("first_kickoff"))) if d is not None]
        ends = [d for d in (_day(r.get("end_date")), _day(r.get("last_kickoff"))) if d is not None]
        if ends and max(ends) < today:
            continue
        start = min(starts) if starts else None
        last = _day(r.get("last_kickoff"))
        if start is not None and start < today - timedelta(days=STARTED_DAYS) and last is not None and last < today:
            continue  # played out, whatever closing day the provider gives it: a competition followed since its last matches
        versions = lib.versions(league)
        covered = any(season in f.rules.seasons and f.rules.state != "retired" for f in versions)
        cover = lib.coverage.entry(league)
        asked = cover is None or cover.reason not in NOT_ASKED
        missing = []
        if not covered and asked and (versions or kind in ("league", "continental_clubs")):
            missing.append("reglamento")
        if kind == "league" and not zones_reviewed((league, season)):
            missing.append("zonas de la tabla")
        if not missing:
            continue
        seen = _day(r.get("first_seen"))
        opened = seen is not None and seen >= today - timedelta(days=NEW_DAYS)
        soon = start is not None and start <= today + timedelta(days=SOON_DAYS)
        if not opened and not (soon and "reglamento" in missing):
            continue  # zones alone are said once its matches are near (fbi.competitions.card: zones_unread)
        when = "sin fecha de inicio" if start is None else f"{'empezó' if start <= today else 'empieza'} el {_short(start)}"
        out.append(WatchItem(league, str(r["name"]), None if r.get("country") is None else str(r["country"]),
                             "season_open" if opened else "starts_soon", f"temporada {season}, {when}; falta: {' y '.join(missing)}",
                             int(r.get("ahead") or 0)))
    return out


def tables(league: int, name: str, country: str | None, ahead: int, rules: rl.CompetitionRules, checks: Sequence[tc.Check],
           calendar: tc.Calendar, names: Mapping[int, str], *, problems: Sequence[str] = ()) -> list[WatchItem]:
    """What the comparison of one rulebook with the provider says (pure)."""
    out: list[WatchItem] = []

    def add(finding: Any, detail: str) -> None:
        out.append(WatchItem(league, name, country, finding, detail, ahead))

    def club(team: int) -> str:
        return names.get(team, f"#{team}")

    seen: set[int] = set()
    for c in checks:
        for d in c.wrong_points:
            team = int(d["team"])
            if team in seen:
                continue  # the same club in a phase and in the table that adds it up
            seen.add(team)
            add("points_differ", f"{club(team)}: {d['provider'][1]} puntos en el proveedor y {d['computed'][1]} por sus resultados "
                                 "(¿una sanción o un resultado de despacho sin leer?)")
        if c.wrong_order and rules.provider_order is None and rules.state != "shadow" and c.places:  # in shadow, ``pending`` says it
            _place, theirs, ours = c.places[0]
            add("order_differs", f"puesto {_place}: {club(theirs)} en el proveedor, {club(ours)} por el reglamento "
                                 f"({len(c.places)} puestos): comprobar la tabla oficial")
    if calendar.uncovered:
        add("rounds_unknown", "; ".join(f"«{label}» ({n} partidos)" for label, n in calendar.uncovered[:4]))
    if calendar.legs:
        first = calendar.legs[0]
        add("legs_differ", f"{first['round']}: {' - '.join(club(t) for t in first['teams'])}, {first['matches']} partidos y el reglamento dice "
                           f"{first['legs']}" + (f" (y {len(calendar.legs) - 1} cruces más)" if len(calendar.legs) > 1 else ""))
    if calendar.crowded:  # IA-661
        first = calendar.crowded[0]
        add("phase_crowded", f"«{first['round']}»: {first['clubs']} clubes y la fase es de {first['teams']}. ¿El proveedor guardó dos series con el mismo "
                             "nombre? Si es así, el reglamento necesita una versión para cada una, por sus fechas")
    if problems:
        add("decision_stale", str(problems[0])[:200])
    clean = calendar.holds and all(not c.differences and c.agrees for c in checks)
    if rules.state == "shadow" and clean and (checks or calendar.pairings):
        add("shadow_ready", f"reglamento v{rules.version}: su tabla o su cuadro coincide con el proveedor")
    return out


STATUS_WORDS: Final[dict[str, str]] = {"ABD": "abandonado", "INT": "interrumpido", "SUSP": "suspendido"}


def results(rows: Iterable[Mapping[str, Any]], *, today: date, base: sh.Loaded | None = None) -> list[WatchItem]:
    """One line per competition season with matches that never got their result (module docstring), from the rows of ``RESULTS_SQL``."""
    found: dict[tuple[int, int], list[Mapping[str, Any]]] = {}
    for r in rows:
        entry = sh.entry_of(int(r["id"]), base=base)
        day, last = _day_here(r["kickoff_at"]), _day_here(r["last_kickoff"])
        if day is None or last is None or (entry is not None and entry.kind == "friendlies"):
            continue
        recent = timedelta(days=MISSING_FROM) <= today - day <= timedelta(days=MISSING_UNTIL)
        ended = timedelta(0) < today - last <= timedelta(days=OVER_DAYS)
        if recent or ended:
            found.setdefault((int(r["id"]), int(r["season"])), []).append(r)
    out: list[WatchItem] = []
    for (league, _season), mine in found.items():
        said = [f"{r['home']} - {r['away']} del {_short(d)} ({STATUS_WORDS.get(str(r['status']), 'sin cerrar')})"
                for r in mine[:3] if (d := _day_here(r["kickoff_at"])) is not None]
        more = f" y {len(mine) - 3} más" if len(mine) > 3 else ""
        first = mine[0]
        out.append(WatchItem(league, str(first["name"]), None if first.get("country") is None else str(first["country"]), "result_missing",
                             f"{'; '.join(said)}{more}: ver qué decidió la liga", int(first.get("ahead") or 0)))
    return out


def calendar(cal: Calendar, *, today: date) -> list[WatchItem]:
    """The readings whose day has come, the ones already late said so."""
    out: list[WatchItem] = []
    for r in cal.due(today):
        late = r.late(today)
        out.append(WatchItem(r.leagues[0], r.title, None, "review_planned",
                             f"{'se necesitaba' if late else 'hace falta'} antes del {_short(r.before)}: {r.read}", 0))
    return out


def merge(card_items: Sequence[WatchItem], season_items: Sequence[WatchItem], *others: Sequence[WatchItem],
          dated: Iterable[int] = ()) -> list[WatchItem]:
    """One list, each thing once: a season said here takes the place of the card's own «new season without a rulebook» and «zones unread»,
    and a reading of the calendar already asked for (``dated``: its competitions) that of their sheets past their date."""
    said, asked = {w.league_id for w in season_items}, set(dated)
    kept = [w for w in card_items if not (w.league_id in said and w.finding in ("season_not_covered", "zones_unread"))
            and not (w.league_id in asked and w.finding == "entry_due")]
    return [*(w for o in others for w in o), *season_items, *kept]


__all__ = ["AHEAD_DAYS", "MISSING_FROM", "OVER_DAYS", "PLAYING_SQL", "RESULTS_SQL", "SEASONS_SQL", "SOON_DAYS", "calendar", "merge", "results",
           "seasons", "tables"]
