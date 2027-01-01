"""The card of a competition (IA-488; Plan Maestro, first axis, 4.1 to 4.3): its sheet, its rules and what the provider gives of its season,
in ONE reading - and the daily watch of what must be read again.

WHY
---
On 21-dic-2026 the owner asked that each competition have «una ficha estructurada» (4.1), kept in a versioned base that is not researched again
before each match but checked again when it may have changed (4.2), and that its tables and statistics be read and validated, the system
«reconociendo la ausencia en lugar de inventarlos» (4.3). What PrediGol knew of a competition lived in five places: the catalogue, the
sheet (``fbi.competitions.sheet``), the rules (``fbi.competitions.rules``), the review of its zones (``fbi.ai.context``) and the tables of the
database. The card puts them together, and says of each statistic whether the provider gives it for that competition: ``available`` (nine
matches in ten or more), ``partial``, ``absent`` or ``unknown`` (no match played in the window). A statistic the provider does not give is
said absent - never filled.

WHAT
----
* ``CARD_SQL`` - one read-only query for the tracked competitions (or one): the newest season (current first), its dates, its teams, its
  rounds and the provider's current round, its matches (all, played, the next 14 days), the newest table (rows, groups, how many rows carry
  the form, the home and away split and the provider's zone words), the lists of leaders, the teams' season statistics (clean sheets), and the
  matches of the last ``WINDOW_DAYS`` days with each kind of statistic.
* ``card_of`` - the card itself (pure), from that row, the sheet and the rules.
* ``watch`` - what must be read again, today (pure): an entry past its date, a competition with no entry, a season its rules do not cover
  any more, a league that plays in the next 14 days with its zones unread, a table whose provider words changed since its review, a season
  whose teams are not the rules' teams, a reserve side where none may play or none does (IA-498). ``text_watch`` words it for the owner's morning report. Since IA-494 the watch also has the seasons
  the provider opens, the rulebooks whose table is no longer the provider's and the readings with a date
  (``fbi.competitions.season_watch``).

Nothing here writes anything or asks the provider or a model anything.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any, Final, Literal, get_args

from fbi.competitions import rules as rl
from fbi.competitions import sheet as sh
from fbi.competitions.reserves import has_own_name
from fbi.core.said_here import said_here

VERSION: Final = "competition-card-v1"
WINDOW_DAYS: Final = 60
"""The matches whose statistics say what the provider gives a competition: those played in the last 60 days."""
AVAILABLE_SHARE: Final = 0.9
NEXT_DAYS: Final = 14

CARD_SQL: Final = """
WITH comp AS (
  SELECT c.id, c.provider_league_id, c.name, c.country, c.competition_type, c.tier, c.gender, c.age_group,
         s.id AS season_id, s.season, s.start_date, s.end_date
    FROM core.competitions c
    LEFT JOIN LATERAL (SELECT cs.* FROM core.competition_seasons cs WHERE cs.competition_id = c.id
                        ORDER BY cs.is_current DESC, cs.season DESC LIMIT 1) s ON true
   WHERE c.is_tracked AND c.provider_league_id IS NOT NULL
     AND (%(league)s::int IS NULL OR c.provider_league_id = %(league)s::int)
)
SELECT comp.provider_league_id, comp.name, comp.country, comp.competition_type, comp.tier, comp.gender, comp.age_group,
       comp.season, comp.start_date, comp.end_date,
       coalesce(nullif((SELECT count(*) FROM core.team_season_memberships m WHERE m.competition_season_id = comp.season_id), 0),
                (SELECT count(DISTINCT x.team) FROM core.fixtures f
                  CROSS JOIN LATERAL (VALUES (f.home_team_id), (f.away_team_id)) x(team)
                  WHERE f.competition_season_id = comp.season_id)) AS teams,
       (SELECT array_agg(DISTINCT t.name ORDER BY t.name) FROM core.fixtures f
         CROSS JOIN LATERAL (VALUES (f.home_team_id), (f.away_team_id)) x(team)
         JOIN core.teams t ON t.id = x.team
        WHERE f.competition_season_id = comp.season_id
          AND (t.name ~ '( (II|III|B|U-?[0-9]{2}|Reserves?)$)|^Jong ' OR lower(t.name) = ANY(%(own_names)s))) AS reserve_sides,
       (SELECT count(*) FROM core.season_rounds_latest r WHERE r.competition_season_id = comp.season_id) AS rounds,
       (SELECT array_to_string(cr.rounds, ' | ') FROM core.season_current_round cr
         WHERE cr.competition_season_id = comp.season_id ORDER BY cr.observed_at DESC LIMIT 1) AS current_round,
       fx.total AS matches, fx.finished AS played, fx.ahead AS next_days,
       st.snapshot AS table_at, st.n AS table_rows, st.groups AS table_groups, st.with_form, st.with_home, st.with_words,
       (SELECT array_agg(DISTINCT l.list ORDER BY l.list) FROM core.season_leaders_latest l
         WHERE l.competition_season_id = comp.season_id) AS leaders,
       ts.n AS season_stats_teams, ts.with_clean_sheets,
       rc.n AS window_played, rc.team_stats, rc.shots, rc.corners, rc.fouls, rc.cards, rc.player_stats, rc.lineups
  FROM comp
  LEFT JOIN LATERAL (
    SELECT count(*) AS total, count(*) FILTER (WHERE f.status_group = 'finished') AS finished,
           count(*) FILTER (WHERE f.kickoff_at BETWEEN now() AND now() + make_interval(days => %(ahead)s)) AS ahead
      FROM core.fixtures f WHERE f.competition_season_id = comp.season_id) fx ON true
  LEFT JOIN LATERAL (
    SELECT max(x.snapshot_at) AS snapshot, count(*) AS n, count(DISTINCT x.group_key) AS groups,
           count(*) FILTER (WHERE x.form IS NOT NULL AND x.form <> '') AS with_form,
           count(*) FILTER (WHERE x.home_played IS NOT NULL) AS with_home,
           count(*) FILTER (WHERE x.description IS NOT NULL) AS with_words
      FROM core.standings x
     WHERE x.competition_season_id = comp.season_id
       AND x.snapshot_at = (SELECT max(y.snapshot_at) FROM core.standings y WHERE y.competition_season_id = comp.season_id)) st ON true
  LEFT JOIN LATERAL (
    SELECT count(*) AS n, count(*) FILTER (WHERE coalesce(t.clean_sheets_home, t.clean_sheets_away) IS NOT NULL) AS with_clean_sheets
      FROM core.team_season_stats_latest t WHERE t.competition_season_id = comp.season_id) ts ON true
  LEFT JOIN LATERAL (
    SELECT count(*) AS n,
           count(*) FILTER (WHERE EXISTS (SELECT 1 FROM core.fixture_team_stats a WHERE a.fixture_id = f.id)) AS team_stats,
           count(*) FILTER (WHERE EXISTS (SELECT 1 FROM core.fixture_team_stats a WHERE a.fixture_id = f.id AND a.shots IS NOT NULL)) AS shots,
           count(*) FILTER (WHERE EXISTS (SELECT 1 FROM core.fixture_team_stats a WHERE a.fixture_id = f.id AND a.corners IS NOT NULL)) AS corners,
           count(*) FILTER (WHERE EXISTS (SELECT 1 FROM core.fixture_team_stats a WHERE a.fixture_id = f.id AND a.fouls IS NOT NULL)) AS fouls,
           count(*) FILTER (WHERE EXISTS (SELECT 1 FROM core.fixture_team_stats a WHERE a.fixture_id = f.id
                                          AND a.yellow_cards IS NOT NULL)) AS cards,
           count(*) FILTER (WHERE EXISTS (SELECT 1 FROM core.fixture_player_stats p WHERE p.fixture_id = f.id)) AS player_stats,
           count(*) FILTER (WHERE EXISTS (SELECT 1 FROM core.fixture_lineups u WHERE u.fixture_id = f.id)) AS lineups
      FROM core.fixtures f JOIN core.competition_seasons x ON x.id = f.competition_season_id
     WHERE x.competition_id = comp.id AND f.status_group = 'finished'
       AND f.kickoff_at >= now() - make_interval(days => %(window)s)) rc ON true
 ORDER BY comp.competition_type, comp.country NULLS FIRST, comp.name
"""
"""The tracked competitions (``league`` None) or one, with their newest season and what the provider gives of it (module docstring). Its
teams are the ones the provider lists for the season; until it lists them (22 new seasons on 22-dic-2026), the ones on its calendar."""

TABLE_WORDS_SQL: Final = """
SELECT x.group_key, x.rank, x.description
  FROM core.standings x
  JOIN core.competition_seasons s ON s.id = x.competition_season_id
  JOIN core.competitions c ON c.id = s.competition_id
 WHERE c.provider_league_id = %(league)s AND s.season = %(season)s
   AND x.snapshot_at = (SELECT max(y.snapshot_at) FROM core.standings y WHERE y.competition_season_id = x.competition_season_id)
"""
"""The newest table of a league season: each row's group, rank and the provider's words (for ``words_as_reviewed``)."""

Availability = Literal["available", "partial", "absent", "unknown"]
STATS: Final = ("team_stats", "shots", "corners", "fouls", "cards", "player_stats", "lineups")
STAT_NAMES: Final[dict[str, str]] = {
    "team_stats": "estadística de equipo", "shots": "tiros", "corners": "córners", "fouls": "faltas", "cards": "tarjetas",
    "player_stats": "estadística de jugadores", "lineups": "alineaciones", "form": "forma reciente", "home_away": "local y visitante",
    "scorers": "goleadores", "assists": "asistentes", "clean_sheets": "arcos en cero", "table": "clasificación"}


ZONES_TOLD: Final[dict[str, str]] = {
    "none": "el proveedor no las escribe", "partial": "el proveedor no las escribe todas", "wrong": "el proveedor escribe otras",
    "halves": "el proveedor escribe los grupos que se juegan después, no lo que da cada puesto"}
"""``provider_zones.why`` (IA-497) in the owner's words."""
LEVEL_WORDS: Final[dict[str, str]] = {
    "points_over_legs": "los puntos de los dos partidos", "aggregate": "el marcador global", "away_goals": "los goles fuera de casa",
    "extra_time": "el tiempo extra", "penalties": "los penaltis", "better_league_position": "el mejor clasificado", "replay": "la repetición"}
"""``Knockout.level`` in the owner's words."""


KIND_WORDS: Final[dict[str, str]] = {
    "league": "liga", "cup": "copa", "league_cup": "copa de la liga", "supercup": "supercopa", "continental_clubs": "torneo continental de clubes",
    "continental_supercup": "supercopa continental", "intercontinental": "torneo intercontinental de clubes",
    "national_teams": "torneo de selecciones", "national_teams_qualifiers": "clasificación de selecciones", "friendlies": "amistosos"}
FORMAT_WORDS: Final[dict[str, str]] = {
    "league": "todos contra todos, sin fase final", "league_then_split": "todos contra todos y después la tabla se parte en grupos",
    "league_then_playoffs": "todos contra todos y fase final", "split_season": "varios torneos en la temporada, cada uno con su campeón",
    "groups_then_knockout": "grupos y eliminatorias", "ties_then_groups": "eliminatorias y después grupos",
    "league_phase_then_knockout": "fase de liga y eliminatorias", "knockout": "eliminatorias", "single_match": "un solo partido",
    "friendlies": "amistosos"}
LEGS_WORDS: Final[dict[str, str]] = {
    "single": "a partido único", "two_legged": "a ida y vuelta", "mixed": "unas a partido único y otras a ida y vuelta"}
AGGREGATE_WORDS: Final[dict[str, str]] = {
    "annual_table": "tabla anual", "averages": "promedios", "annual_and_averages": "tabla anual y promedios"}
RESERVES_WORDS: Final[dict[str, str]] = {
    "barred": "el reglamento no les deja jugarla o ascender", "allowed": "pueden jugarla",
    "none_playing": "no juega ninguno esta temporada; la regla no se encontró"}
VIA_WORDS: Final[dict[str, str]] = {
    "promotion": "asciende a", "relegation": "desciende a", "qualification": "clasifica para", "winner": "su campeón juega"}
AVAILABILITY_WORDS: Final[dict[str, str]] = {
    "available": "sí", "partial": "en parte", "absent": "el proveedor no la da", "unknown": "sin partidos para saberlo"}
GAP_WORDS: Final[dict[str, str]] = {
    "sheet": "la ficha", "division": "la división", "rules": "el reglamento", "zones": "revisar las zonas",
    "review": "leerla contra el documento del organizador", "unconfirmed": "confirmar un campo", "season": "la temporada",
    "table": "la clasificación", "words_changed": "volver a leer las palabras de la tabla"}
FIELD_WORDS: Final[dict[str, str]] = {
    "official": "nombre oficial", "aka": "otros nombres", "kind": "tipo", "confederation": "confederación", "organiser": "organizador",
    "format": "formato", "legs": "partidos por cruce", "final_phase": "fase final", "aggregate": "otras tablas", "reserves": "filiales",
    "feeds": "relaciones", "source": "fuente"}
HALF_WORDS: Final[dict[str | None, str]] = {
    None: "los puntos", "up": "la mitad de los puntos, redondeada hacia arriba,", "down": "la mitad de los puntos, redondeada hacia abajo,"}
NOT_CODED_WORDS: Final[dict[str, str]] = {
    "no_official_source_read": "no hay un documento oficial leído", "source_unreachable": "el documento no se pudo abrir",
    "not_yet_coded": "aún sin escribir", "season_not_covered": "los escritos son de otra temporada", "version_retired": "versión retirada",
    "outside_scope": "fuera de alcance", "pending_review": "en sombra, pendiente de una lectura", "no_season": "sin temporada"}
"""IA-498: the sheet's codes in the owner's words (``Card.text``)."""

RESERVE_SIDE: Final = re.compile(r"(?: (?:II|III|B|U-?\d{2}|Reserves?)$)|^Jong ")
NOT_RESERVES: Final = frozenset({"Willem II"})
"""First teams whose names end like a reserve side's."""


def reserve_sides(names: Iterable[str]) -> tuple[str, ...]:
    """IA-498: the names of a season's teams that read as a reserve side's (pure): «Benfica B», «Jong Ajax», «Barcelona U19»; and those of a
    second team with a name of its own, «FC Liefering» (IA-510, ``fbi.competitions.reserves``)."""
    return tuple(sorted({n for n in names if n not in NOT_RESERVES and (RESERVE_SIDE.search(n) or has_own_name(n))}))


def availability(have: int | None, of: int | None) -> Availability:
    """Whether the provider gives a thing: ``available`` for nine in ten or more, ``partial`` for some, ``absent`` for none, ``unknown``
    when there is nothing to count it on."""
    if not of:
        return "unknown"
    if not have:
        return "absent"
    return "available" if have / of >= AVAILABLE_SHARE else "partial"


@dataclass(frozen=True, slots=True)
class PhaseSummary:
    tournament: str
    phase: str
    format: str
    teams: int | None
    schedule: str
    legs: int | None
    tiebreakers: tuple[str, ...]
    zones: tuple[str, ...]
    level: tuple[str, ...] = ()
    """What decides a tie of a knock-out phase, in order; empty when the regulation read does not say it."""
    carries: tuple[str, ...] = ()
    """The earlier phases whose points its table keeps (IA-492)."""
    halved: str | None = None
    """``up`` or ``down``: only half of those points count, an odd one rounded that way (IA-500)."""


@dataclass(frozen=True, slots=True)
class RulesSummary:
    version: int
    points: tuple[int, int, int]
    phases: tuple[PhaseSummary, ...]
    sources: tuple[tuple[str, str], ...]
    """(title, the day it was read) of each source."""
    gaps: tuple[str, ...]
    shootout: int = 0
    """What the winner of the penalties after a level match of a table takes on top (IA-492)."""
    zones_told: str | None = None
    """Why the places of its tables are said by the rulebook and not by the provider's words (IA-497); None when the words are its own."""


def rules_summary(answer: rl.Answer | None) -> RulesSummary | None:
    """What a coded season's rules say, in short (pure): the points, each phase's format, size, schedule, legs, tie-breakers and zones,
    and the sources with the day they were read. None for a season not coded."""
    if not isinstance(answer, rl.Coded):
        return None
    r = answer.rules
    phases = []
    for t in r.tournaments:
        for p in t.phases:
            zones = tuple(
                f"{z.kind} {z.from_}-{z.to}" if z.from_ is not None else f"{z.kind} últimos {z.last}" for z in p.zones)
            phases.append(PhaseSummary(t.name, p.name, p.format, p.table_size, p.schedule,
                                       None if p.knockout is None else p.knockout.legs,
                                       () if p.ranking is None else tuple(str(tb.criterion) for tb in p.ranking.tiebreakers), zones,
                                       () if p.knockout is None else tuple(map(str, p.knockout.level)), tuple(q.name for q in t.carried(p)),
                                       None if p.halved is None else p.halved.odd))
    return RulesSummary(r.version, (r.points.win, r.points.draw, r.points.loss), tuple(phases),
                        tuple((s.title, s.checked_at.isoformat()) for s in r.sources), tuple(str(g.topic) for g in r.gaps), r.points.shootout,
                        None if r.provider_zones is None else r.provider_zones.why)


@dataclass(frozen=True, slots=True)
class Card:
    sheet: sh.Sheet
    start: date | None
    end: date | None
    teams: int
    rounds: int
    current_round: str | None
    matches: int
    played: int
    next_days: int
    table_at: str | None
    table_rows: int
    table_groups: int
    table_words: int
    rules: RulesSummary | None
    data: Mapping[str, Availability]
    """Each statistic: whether the provider gives it for this competition (``availability``)."""
    words_changed: bool | None = None
    """For a league season whose zones were reviewed: whether the provider words its newest table otherwise than at the review."""
    gaps: tuple[str, ...] = field(default=())
    reserve_sides: tuple[str, ...] = ()
    """The teams of the season whose names read as a reserve side's (IA-498)."""

    @property
    def league_id(self) -> int:
        return self.sheet.league_id

    def as_json(self) -> dict[str, Any]:
        r = self.rules
        return {"version": VERSION, **self.sheet.as_json(),
                "season_data": {"start": None if self.start is None else self.start.isoformat(),
                                "end": None if self.end is None else self.end.isoformat(), "teams": self.teams, "rounds": self.rounds,
                                "current_round": self.current_round, "matches": self.matches, "played": self.played,
                                "next_days": self.next_days, "reserve_sides": list(self.reserve_sides)},
                "table": {"at": self.table_at, "rows": self.table_rows, "groups": self.table_groups, "with_words": self.table_words,
                          "words_changed": self.words_changed},
                "rules_summary": None if r is None else {
                    "version": r.version, "points": list(r.points), "shootout_point": r.shootout, "zones_told": r.zones_told,
                    "sources": [list(s) for s in r.sources],
                    "gaps": list(r.gaps),
                    "phases": [{"tournament": p.tournament, "phase": p.phase, "format": p.format, "teams": p.teams, "schedule": p.schedule,
                                "legs": p.legs, "level": list(p.level), "carries": list(p.carries), "halved": p.halved,
                                "tiebreakers": list(p.tiebreakers),
                                "zones": list(p.zones)} for p in r.phases]},
                "data": dict(self.data), "card_gaps": list(self.gaps)}

    def text(self) -> str:
        """The card in Spanish, for a person."""
        s, e = self.sheet, self.sheet.entry
        lines = [f"{s.name} ({s.country or '-'}, {s.continent or 'continente sin dato'}) · liga {s.league_id} · temporada {s.season or '-'}"]
        if e is None:
            lines.append("Sin ficha en la base.")
        else:
            lines.append(f"Nombre oficial: {e.official}" + (f" · también: {', '.join(e.aka)}" if e.aka else ""))
            lines.append(f"Tipo: {KIND_WORDS[e.kind]} · confederación: {e.confederation or 'sin dato'} · organiza: {e.organiser or 'sin dato'}"
                         + (f" · división {e.division}" if e.division else ""))
            lines.append(f"Formato: {FORMAT_WORDS[e.format] if e.format else 'sin dato'}"
                         + (f" · eliminatorias: {LEGS_WORDS[e.legs]}" if e.legs else "")
                         + (f" · fase final: {said_here(e.final_phase)}" if e.final_phase else "")
                         + (f" · también deciden puestos: {AGGREGATE_WORDS[e.aggregate]}" if e.aggregate else "")
                         + (f" · filiales: {RESERVES_WORDS[e.reserves]}" if e.reserves else ""))
            if e.feeds:
                lines.append("Relaciones: " + "; ".join(f"{VIA_WORDS[f.via]} {f.to}" for f in e.feeds))
            lines.extend(f"Cambio en {c.season}{'' if c.official else ' (según la prensa)'}: {c.what}" for c in e.changes)
            lines.append(f"Fuente: {e.source.url if e.source else 'sin confirmar'} · revisar antes del {e.review_by.isoformat()}"
                         + (f" · sin confirmar: {', '.join(FIELD_WORDS[x] for x in e.unconfirmed)}" if e.unconfirmed else ""))
            if e.evidence:
                lines.append("Confirmado en: " + "; ".join(f"{FIELD_WORDS[v.field]}{'' if v.official else ' (no oficial)'} {v.url}"
                                                             for v in e.evidence))
        lines.append(f"Temporada del proveedor: {self.start or '-'} a {self.end or '-'} · {self.teams} equipos · {self.rounds} rondas"
                     f" · jugados {self.played} de {self.matches} · próximos {NEXT_DAYS} días: {self.next_days}")
        if self.rules is None:
            lines.append(f"Reglamento: no codificado ({NOT_CODED_WORDS[s.rules_reason] if s.rules_reason else '-'})")
        else:
            r = self.rules
            lines.append(f"Reglamento v{r.version}: puntos {r.points[0]}-{r.points[1]}-{r.points[2]}"
                         + (f", y {r.shootout} más al que gana los penaltis tras un empate" if r.shootout else "") + " · fuentes: "
                         + "; ".join(f"{t} ({d})" for t, d in r.sources))
            for p in r.phases:
                lines.append(f"  {p.tournament} / {p.phase}: {p.format}, {p.teams or '?'} equipos, {p.schedule}"
                             + (f", {p.legs} partido(s) por cruce, un empate lo decide: {', '.join(LEVEL_WORDS[x] for x in p.level) or 'no publicado'}"
                                if p.legs else "")
                             + (f", con {HALF_WORDS[p.halved]} de: {', '.join(p.carries)}" if p.carries else "")
                             + (f", desempate: {', '.join(p.tiebreakers)}" if p.tiebreakers else "")
                             + (f", zonas: {', '.join(p.zones)}" if p.zones else ""))
        zones = {True: "revisadas", False: "sin revisar", None: "no aplica"}[s.zones_reviewed]
        if self.rules is not None and self.rules.zones_told is not None:
            zones = f"las dice su reglamento, {ZONES_TOLD[self.rules.zones_told]}"
        lines.append(f"Zonas de la tabla: {zones}" + (" · el proveedor cambió sus palabras" if self.words_changed else ""))
        lines.append("Datos: " + " · ".join(f"{STAT_NAMES.get(k, k)}: {AVAILABILITY_WORDS[v]}" for k, v in self.data.items()))
        if self.reserve_sides:
            lines.append("Filiales en la temporada: " + ", ".join(self.reserve_sides))
        if s.gaps or self.gaps:
            lines.append("Falta: " + ", ".join(GAP_WORDS[g] for g in (*s.gaps, *self.gaps)))
        return "\n".join(lines)


def _int(row: Mapping[str, Any], key: str) -> int:
    v = row.get(key)
    return 0 if v is None else int(v)


def card_of(row: Mapping[str, Any], *, today: date, zones_reviewed: Callable[[tuple[int, int]], bool] | None = None,
            words_changed: bool | None = None, base: sh.Loaded | None = None, library: rl.Library | None = None) -> Card:
    """The card of one competition (pure), from a row of ``CARD_SQL``."""
    lib = library or rl.library()
    sheet = sh.sheet_of(row, today=today, zones_reviewed=zones_reviewed, base=base, library=lib)
    answer = None if sheet.season is None else lib.rules_for(sheet.league_id, sheet.season)
    league = sheet.kind == sh.LEAGUE
    rows, played_window = _int(row, "table_rows"), _int(row, "window_played")
    leaders = set(row.get("leaders") or ())
    data: dict[str, Availability] = {}
    if league or rows:
        data["table"] = "available" if rows else ("absent" if _int(row, "played") else "unknown")
        data["form"] = availability(_int(row, "with_form"), rows)
        data["home_away"] = availability(_int(row, "with_home"), rows)
    for k in STATS:
        data[k] = availability(_int(row, k), played_window)
    data["scorers"] = "available" if "topscorers" in leaders else ("absent" if _int(row, "played") else "unknown")
    data["assists"] = "available" if "topassists" in leaders else ("absent" if _int(row, "played") else "unknown")
    data["clean_sheets"] = availability(_int(row, "with_clean_sheets"), _int(row, "season_stats_teams")) if league else "unknown"
    gaps: list[str] = []
    if sheet.season is None:
        gaps.append("season")
    if league and not rows and _int(row, "played"):
        gaps.append("table")
    if words_changed:
        gaps.append("words_changed")
    start, end = row.get("start_date"), row.get("end_date")
    return Card(sheet=sheet, start=start if isinstance(start, date) else None, end=end if isinstance(end, date) else None,
                teams=_int(row, "teams"), rounds=_int(row, "rounds"), current_round=row.get("current_round"),
                matches=_int(row, "matches"), played=_int(row, "played"), next_days=_int(row, "next_days"),
                table_at=None if row.get("table_at") is None else str(row["table_at"]), table_rows=rows,
                table_groups=_int(row, "table_groups"), table_words=_int(row, "with_words"), rules=rules_summary(answer), data=data,
                words_changed=words_changed, gaps=tuple(gaps), reserve_sides=reserve_sides(row.get("reserve_sides") or ()))


Finding = Literal["review_planned", "season_open", "starts_soon", "points_differ", "result_missing", "order_differs", "zones_differ",
                  "rounds_unknown", "legs_differ", "phase_crowded", "reserve_listed", "decision_stale", "shadow_ready", "season_not_covered", "zones_unread",
                  "words_changed", "teams_differ", "entry_due", "no_sheet"]
"""What must be looked at. IA-494's (``fbi.competitions.season_watch``), IA-497's (``zones_differ``, ``fbi.ai.competition_watch``) and the
card's own (``watch``): the last six and ``reserve_listed`` (IA-498) - a team named as a reserve side in a competition where none may play
or none does, which is the provider's mistake or a rule that changed."""
FINDING_NAMES: Final[dict[str, str]] = {
    "review_planned": "lectura programada", "season_open": "el proveedor abrió una temporada", "starts_soon": "temporada sin reglamento",
    "points_differ": "puntos que no salen de los resultados", "result_missing": "partido sin resultado",
    "order_differs": "orden distinto entre igualados", "zones_differ": "se cuenta un puesto que no es el del reglamento",
    "rounds_unknown": "rondas que el reglamento no conoce", "legs_differ": "cruces con otro número de partidos",
    "phase_crowded": "dos series guardadas con el mismo nombre",
    "reserve_listed": "el proveedor pone un filial donde no juega ninguno",
    "decision_stale": "una decisión guardada ya no encaja", "shadow_ready": "reglamento en sombra listo para activar",
    "entry_due": "ficha vencida", "no_sheet": "sin ficha", "season_not_covered": "temporada nueva sin reglamento",
    "zones_unread": "juega con zonas sin revisar", "words_changed": "el proveedor cambió las palabras de la tabla",
    "teams_differ": "equipos distintos de los del reglamento"}
FINDING_ORDER: Final[dict[str, int]] = {f: i for i, f in enumerate(get_args(Finding))}
"""The order they are told in: what has a date or changes a table first, housekeeping last."""
OVER_DAYS: Final = 7
"""IA-494: a season that ended longer ago than this, with nothing left to play, is not asked to be read again for its table's words."""


@dataclass(frozen=True, slots=True)
class WatchItem:
    league_id: int
    name: str
    country: str | None
    finding: Finding
    detail: str
    next_days: int

    def line(self) -> str:
        where = "" if self.finding == "review_planned" else f" ({self.country or '-'}, {self.league_id})"
        return f"{self.name}{where}: {FINDING_NAMES[self.finding]}" + (f" - {self.detail}" if self.detail else "")


def _next_is_written(league: int, season: int | None, lib: rl.Library) -> bool:
    """IA-494: a rulebook of a later season is active: the one the card shows is over, and nobody will write its own (Ecuador and the
    Concacaf Champions Cup in December 2026, with 2027 already written)."""
    return season is not None and any(max(f.rules.seasons) > season and f.rules.state == "coded" for f in lib.versions(league))


def watch(cards: Sequence[Card], *, today: date, library: rl.Library | None = None) -> list[WatchItem]:
    """What must be read again today (pure; module docstring), the competitions that play soonest first."""
    lib = library or rl.library()
    out: list[WatchItem] = []
    for c in cards:
        s, e = c.sheet, c.sheet.entry

        def add(finding: Finding, detail: str = "", c: Card = c, s: sh.Sheet = s) -> None:
            out.append(WatchItem(s.league_id, s.name, s.country, finding, detail, c.next_days))

        if e is None:
            add("no_sheet")
        elif today > e.review_by:
            add("entry_due", f"revisar desde el {e.review_by.isoformat()}")
        if e is not None and e.reserves in ("barred", "none_playing") and c.reserve_sides:
            add("reserve_listed", ", ".join(c.reserve_sides))
        if s.rules_reason == "season_not_covered" and not _next_is_written(s.league_id, s.season, lib):
            add("season_not_covered", f"temporada {s.season}")
        if s.kind == sh.LEAGUE and s.zones_reviewed is False and c.next_days > 0:
            add("zones_unread", f"{c.next_days} partidos en {NEXT_DAYS} días")
        if c.words_changed and (c.next_days > 0 or c.end is None or c.end >= today - timedelta(days=OVER_DAYS)):
            add("words_changed", f"temporada {s.season}")
        if s.kind == sh.LEAGUE and c.rules is not None and c.teams and c.rules.phases:  # a cup's teams include its qualifiers
            first = c.rules.phases[0]
            if first.format in ("league", "league_phase") and first.teams and first.teams != c.teams:
                add("teams_differ", f"reglamento {first.teams}, proveedor {c.teams}")
    return sorted(out, key=lambda w: (-w.next_days, w.name, w.finding))


def by_urgency(items: Sequence[WatchItem]) -> list[WatchItem]:
    """IA-494: what has a date or changes a table first (``FINDING_ORDER``); within each, the competitions that play soonest."""
    return sorted(items, key=lambda w: (FINDING_ORDER[w.finding], -w.next_days, w.name))


def text_watch(items: Sequence[WatchItem], *, limit: int = 15) -> str:
    """The watch, in Spanish, for the owner's morning report: a count and the first ``limit`` items, the most urgent first."""
    if not items:
        return "Competiciones: nada que revisar hoy."
    soon = sum(1 for w in items if w.next_days > 0)
    head = f"Competiciones por revisar: {len(items)} ({soon} juegan en los próximos {NEXT_DAYS} días). Es trabajo de Intelligence."
    rest = [f"· {w.line()[:330]}" for w in by_urgency(items)[:limit]]
    if len(items) > limit:
        rest.append(f"· y {len(items) - limit} más (python -m scripts.ia_competition_sheets watch)")
    return "\n".join([head, *rest])


__all__ = ["CARD_SQL", "FINDING_NAMES", "FINDING_ORDER", "NEXT_DAYS", "STATS", "TABLE_WORDS_SQL", "VERSION", "WINDOW_DAYS", "Availability",
           "Card", "Finding", "PhaseSummary", "RulesSummary", "WatchItem", "availability", "by_urgency", "card_of", "reserve_sides", "rules_summary",
           "text_watch", "watch"]
