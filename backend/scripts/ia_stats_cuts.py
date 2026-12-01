"""PrediGol Intelligence - RP-6.3: the report of the cuts of the statistics over the real documents, with the cut by the rival's strength.

    python -m scripts.ia_stats_cuts [--days 7] [--at 2026-12-01T12:00:00+00:00] [--scope season] [--min-sample 3] [--json]
    python -m scripts.ia_stats_cuts --team 1137 --season 412 [--at ...] [--scope season] [--min-sample 3]     # one team, to check by hand

For the teams that play in the next days: which of the six cuts each one can use (at home, away, by halves, and against the strongest, the
middle and the weakest third of its league) and how its series splits by the strength of the rival - the matches placed in a third and the
ones left out, with the reason. ``--team`` and ``--season`` are ``core.teams.id`` and ``core.competition_seasons.id``. Read only: the
connection refuses writes; nothing here is read by a decision, a forecast or a page. Exit 0 when it ran, 2 when it cannot.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any, Final

import psycopg

from fbi.stats import cuts, cuts_report, rival_strength

OK, CANNOT = 0, 2
READ_ONLY: Final = "-c TimeZone=UTC -c default_transaction_read_only=on -c statement_timeout=95000"
SCOPES: Final = ("season", "u5", "u10", "u20")
"""The scopes the nightly pass writes a document for (``fbi.stats.team.SCOPES``; a test keeps them equal)."""
CUT_ES: Final = {"home": "en casa", "away": "fuera", "halves": "por mitades", "rival_top": "contra el tercio fuerte",
                 "rival_mid": "contra el tercio medio", "rival_bottom": "contra el tercio flojo"}
STATE_ES: Final = {"ok": "disponible", "insuficiente": "muestra insuficiente", "sin_datos": "sin datos", "sin_documento": "sin documento"}
SPLIT_ES: Final = {"matches": "partidos de la serie", "placed": "colocados en un tercio", "top": "contra el tercio fuerte",
                   "mid": "contra el tercio medio", "bottom": "contra el tercio flojo"}
REASON_ES: Final = {
    rival_strength.NO_RUN: "no hay una corrida de fuerza calculada hasta ese momento",
    rival_strength.RIVAL_UNRATED: "el rival no tiene fuerza medida antes de ese partido",
    rival_strength.RIVAL_FEW_MATCHES: f"el rival tenía menos de {rival_strength.MIN_RATED} partidos medidos",
    rival_strength.FEW_TEAMS: f"la liga tenía menos de {rival_strength.MIN_TEAMS} equipos con fuerza medida",
    cuts.UNREADABLE: "el documento no dice el rival, la fecha o el marcador",
    cuts.NO_SERIES: "el documento no trae la serie de partidos",
    cuts.NO_MATCHES: "ningún partido contra ese tercio",
    cuts.NOT_IN_DOCUMENTS: "sin la fuerza de la liga",
    "no_document": "no hay documento",
    "after_cutoff": "el documento es posterior al momento pedido",
    "sin_datos": "el documento no trae ese dato",
    "sin_cobertura": "los partidos no informan ese dato lo bastante",
}
"""The reasons a cut can give: the ones of the strength, the ones of the cuts and the two a document gives for a block it does not publish."""


def _states(counts: dict[str, int]) -> str:
    return ", ".join(f"{STATE_ES.get(state, state)} {n}" for state, n in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))) or "ninguno"


def _reasons(counts: dict[str, int]) -> str:
    return "; ".join(f"{REASON_ES.get(reason, reason)}: {n}" for reason, n in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))) or "ninguno"


def render(r: dict[str, Any]) -> str:
    """The report of the coming days, in the owner's words."""
    lines = [f"Cortes de las estadísticas · {r['version']} ({r['cuts_version']}, {r['strength_version']}) · momento {r['as_of']} · próximos "
             f"{r['days']} días · ámbito {r['scope']} · muestra mínima {r['min_sample']}",
             f"  Partidos: {r['matches']} · equipos: {r['teams']} · competiciones-temporada: {r['seasons']} (sin corrida de fuerza a ese "
             f"momento: {r['seasons_without_strength_run']}) · corridas de fuerza leídas: {', '.join(r['elo_runs']) or 'ninguna'}"]
    if not r["teams"]:
        return "\n".join([*lines, "  SIN DATO: ningún partido programado en la ventana."]) + "\n"
    team, match, split = r["available_per_team"], r["available_per_match"], r["rival_split"]
    lines.append(f"  Cortes disponibles (de {len(cuts_report.CUT_NAMES)} por equipo): media por equipo {team['mean']} · media por partido "
                 f"{match['mean']} (de {2 * len(cuts_report.CUT_NAMES)}) · equipos según cuántos tienen: "
                 + ", ".join(f"{k} → {n}" for k, n in team["distribution"].items()))
    for name in cuts_report.CUT_NAMES:
        lines.append(f"    {CUT_ES[name]}: {_states(r['cuts'][name])}")
    share = "sin dato" if split["placed_share"] is None else f"{100 * split['placed_share']:.1f} %"
    lines += [
        f"  Reparto por fuerza del rival: partidos de las series {split['series_matches']} · colocados en un tercio {split['placed']} ({share}) · "
        + " · ".join(f"{SPLIT_ES[third]} {n}" for third, n in split["by_third"].items()),
        f"    Partidos sin colocar, por motivo: {_reasons(split['left_out'])}",
        f"    Equipos según el reparto: {_states(split['by_state'])}" + (f" · motivos: {_reasons(split['by_reason'])}" if split["by_reason"] else ""),
        f"  Un rival cuenta con {r['min_rated']} partidos medidos o más antes del partido; los tercios, con {r['min_teams']} equipos medidos o más. "
        "Un tercio describe contra quién se hicieron las cifras: no es un pronóstico.",
    ]
    return "\n".join(lines) + "\n"


def _n(value: float) -> str:
    return f"{value:.3f}".rstrip("0").rstrip(".")


def _third(v: dict[str, float]) -> str:
    """The figures of a third, per match, in words."""
    if not v:
        return "sin cifras"
    said = (f"por partido: goles a favor {_n(v['goals_for'])}, en contra {_n(v['goals_against'])}, puntos {_n(v['points'])} · victorias "
            f"{int(v['wins'])}, empates {int(v['draws'])}, derrotas {int(v['losses'])}")
    if "xg_matches" in v:
        said += f" · goles esperados a favor {_n(v['xg_for'])}, en contra {_n(v['xg_against'])} (medidos en {int(v['xg_matches'])} partidos)"
    return said


def render_team(r: dict[str, Any]) -> str:
    """One team's cuts, to be checked by hand."""
    lines = [f"Cortes del equipo {r['team_id']} en la competición-temporada {r['competition_season_id']} · {r['cuts_version']} · momento "
             f"{r['as_of']} · ámbito {r['scope']} · disponibles {r['available']}"]
    for name in cuts_report.CUT_NAMES:
        c = r["cuts"].get(name)
        if c is None:
            lines.append(f"  {CUT_ES[name]}: no se cortó (ver el reparto)")
            continue
        why = f" ({REASON_ES.get(c['reason'], c['reason'])})" if c["reason"] else ""
        figures = _third(c["values"]) if name in cuts.RIVAL_THIRDS else f"cifras del documento: {len(c['values'])}"
        lines.append(f"  {CUT_ES[name]}: {STATE_ES.get(c['state'], c['state'])}{why} · muestra {c['sample']} · {figures}")
    s = r["rival_strength"]
    why = f" ({REASON_ES.get(s['reason'], s['reason'])})" if s["reason"] else ""
    lines.append(f"  Reparto por fuerza del rival: {STATE_ES.get(s['state'], s['state'])}{why} · corrida de fuerza {s['basis'] or 'ninguna'} · "
                 + (", ".join(f"{SPLIT_ES.get(k) or REASON_ES.get(k, k)}: {int(v)}" for k, v in s["values"].items()) or "sin partidos"))
    return "\n".join(lines) + "\n"


def run(conn: psycopg.Connection[Any], *, at: datetime, days: int, scope: str, min_sample: int, team: int | None,
        season: int | None) -> dict[str, Any]:
    """What the command answers: one team's cuts when a team is named, the report of the coming days otherwise."""
    if team is not None and season is not None:
        return cuts_report.one_team(conn, team_id=team, competition_season_id=season, at=at, scope=scope, min_sample=min_sample)
    return cuts_report.report(conn, at=at, days=days, scope=scope, min_sample=min_sample)


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    ap.add_argument("--days", type=int, default=cuts_report.UPCOMING_DAYS, help="days of coming matches (default 7)")
    ap.add_argument("--at", default=None, help="the moment asked, ISO 8601 with its offset; now by default")
    ap.add_argument("--scope", choices=SCOPES, default="season")
    ap.add_argument("--min-sample", type=int, default=cuts.MIN_MATCHES, help="matches a cut needs to be available (default 3)")
    ap.add_argument("--team", type=int, default=None, help="core.teams.id (with --season): that team's cuts")
    ap.add_argument("--season", type=int, default=None, help="core.competition_seasons.id (with --team)")
    ap.add_argument("--json", action="store_true", dest="as_json")
    ap.add_argument("--dsn", default=None)
    args = ap.parse_args(argv)
    try:
        at = datetime.fromisoformat(args.at) if args.at else datetime.now(UTC)
        if at.tzinfo is None:
            raise ValueError("--at needs its offset (…+00:00)")
        if not 1 <= args.days <= 31:
            raise ValueError("--days is between 1 and 31")
        if args.min_sample < 1:
            raise ValueError("--min-sample is at least one")
        if (args.team is None) != (args.season is None):
            raise ValueError("--team and --season go together")
        if args.dsn:
            dsn = args.dsn
        else:
            from fbi.core.config import settings

            dsn = settings.database.psycopg_url
        with psycopg.connect(dsn, options=READ_ONLY) as conn:
            out = run(conn, at=at, days=args.days, scope=args.scope, min_sample=args.min_sample, team=args.team, season=args.season)
    except (psycopg.Error, ValueError) as exc:
        sys.stderr.write(f"cannot run: {type(exc).__name__}: {exc}\n")
        return CANNOT
    if args.as_json:
        sys.stdout.write(json.dumps(out, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
    else:
        sys.stdout.write(render_team(out) if "team_id" in out else render(out))
    return OK


if __name__ == "__main__":
    raise SystemExit(main())
