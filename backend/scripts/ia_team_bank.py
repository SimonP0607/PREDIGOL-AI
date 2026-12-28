"""The bank of a team (IA-561, ``fbi.ai.team_bank``): what is known of who can play for a team across its matches, and how true it is.

    python -m scripts.ia_team_bank show --team ID [--at ISO]        the bank of a team for its next match (with none ahead, as of now)
    python -m scripts.ia_team_bank show --fixture ID [--at ISO]     the bank of the two teams of a match, as it stood before its kick-off
    python -m scripts.ia_team_bank due [--hours 72]                 what should be asked again: absences carried to the matches ahead
    python -m scripts.ia_team_bank measure [--days 35]              the bank set against the official lists of the matches played
    python -m scripts.ia_team_bank provenance [--days 7]            what each stored fact keeps of what every fact must keep (8.2)

READ ONLY: no provider, no search, no model, nothing written. ``measure`` reads every team of 60 days and tells the players of the
facts stored before IA-553 from their names: it takes minutes. ``--json`` prints the same as one document. Run it inside the
worker's image. Hours are Colombia's.
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Mapping, Sequence
from dataclasses import asdict
from datetime import UTC, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import psycopg

from fbi.ai import team_bank
from fbi.core.config import settings

READ_ONLY = "-c default_transaction_read_only=on -c statement_timeout=170000 -c TimeZone=UTC"
BOGOTA = ZoneInfo("America/Bogota")
MONTHS = ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic")

STATE = {"out": "baja", "doubtful": "duda", "available": "disponible"}
KIND = {"injury": "lesión", "suspension": "sanción", "doubtful": "duda"}
REGULAR = {"usual": "suele estar convocado", "sometimes": "convocado a veces", "never": "no venía convocado", "unknown": "sin historial de convocatorias"}
REASON = {"said_for_this_match": "dicho para este partido", "nothing_new_since": "sin noticia nueva", "newer_word": "una noticia más reciente lo cambia",
          "suspension_of_another_match": "sanción de otro partido", "too_old": "más de 60 días sin noticia"}
CHANGE = {"told_out": "baja", "told_doubtful": "duda", "told_available": "disponible", "listed": "convocado", "not_listed": "no convocado"}
BLOCKS = (("current", "DICHO PARA ESTE PARTIDO"), ("carried", "ARRASTRADO DE PARTIDOS ANTERIORES (nadie ha vuelto a hablar de él)"),
          ("superseded", "YA NO VALE: UNA NOTICIA MÁS RECIENTE DICE OTRA COSA"), ("expired", "YA NO VALE: CADUCÓ"))
MEASURES = (("carried_and_said_again", "la investigación del partido lo vuelve a dar de baja"),
            ("carried_nothing_new", "arrastrada: nadie ha vuelto a hablar de él"),
            ("carried_by_lists_missed", "  … por convocatorias perdidas desde la noticia"),
            ("carried_by_regular", "  … por lo que venía jugando antes"),
            ("carried_by_age", "  … por la antigüedad de la última noticia"),
            ("carried_and_newer_word", "la investigación del partido dice otra cosa"),
            ("suspension_of_another_match", "sanción dicha para un partido anterior"),
            ("expired", "caducada"),
            ("new_at_this_match", "baja que aparece por primera vez en este partido"))
VALUE = {"usual": "venía convocado en la mitad o más de las listas", "sometimes": "venía convocado en menos de la mitad",
         "never": "no venía convocado", "unknown": "sin historial de convocatorias", "30 days or less": "30 días o menos",
         "more than 30 days": "más de 30 días", "available": "dice que está disponible", "doubtful": "dice que es duda",
         "too_old": "más de 60 días sin noticia"}
LEFT = {"player not told": "sin jugador identificado", "says nothing of who plays": "que no dicen quién juega",
        "of neither team": "de ningún equipo del partido"}
NINE = (("source", "1 · fuente original"), ("link", "2 · enlace o identificador"), ("published", "3 · fecha y hora de publicación"),
        ("event", "4 · fecha del acontecimiento (el partido)"), ("event_day", "    … y día del hecho, cuando la página lo dice"),
        ("about", "5 · partido o entidad relacionada"), ("match", "    … partido"), ("team", "    … equipo"),
        ("player_told", "    … jugador identificado (de los que nombran a uno)"),
        ("status", "6 · nivel de confirmación"), ("rights", "8 · derechos y permisos de uso, copiados al dato"),
        ("may_be_shown", "    … de ellos, con permiso para mostrarse (resumen o enlace)"), ("checked_again", "9 · vuelto a comprobar después de leído"))


def day(moment: datetime | None) -> str:
    if moment is None:
        return "—"
    local = moment.astimezone(BOGOTA)
    return f"{local.day}-{MONTHS[local.month - 1]}"


def hour(moment: datetime) -> str:
    local = moment.astimezone(BOGOTA)
    return f"{day(moment)} {local.hour % 12 or 12}:{local.minute:02d} {'a. m.' if local.hour < 12 else 'p. m.'}"


def told_by(line: team_bank.Entry) -> str:
    parts = ([f"{len(line.sources)} fuente{'s' if len(line.sources) != 1 else ''} ({', '.join(line.sources[:3])}{'…' if len(line.sources) > 3 else ''})"]
             if line.sources else []) + (["el parte del proveedor"] if line.by_provider else [])
    return " y ".join(parts) or "sin fuente"


def line_text(line: team_bank.Entry, *, at: datetime) -> str:
    """One line of the bank in the owner's words. ``at``: the moment the bank was read at - an absence whose first word is at the
    edge of what is read (``team_bank.HISTORY``) began «at least» then: the day it began is never made up."""
    what = STATE[line.state] + (f" ({', '.join(KIND.get(k, k) for k in line.kinds)})" if line.state == "out" else "")
    bits = [f"{line.name or '(sin nombre)'} [{line.player}]", what, told_by(line)]
    if line.validity != "current":
        bits.append(f"dicho para el partido del {day(line.told_at)}")
    if line.state == "out" and line.since is not None and line.since != line.told_at:
        edge = line.since - (at - team_bank.HISTORY) < timedelta(days=7)
        bits.append(f"de baja {'al menos ' if edge else ''}desde el {day(line.since)}")
    if line.state == "out" and line.validity in ("current", "carried"):
        bits.append(f"convocatorias perdidas desde la noticia: {line.missed}" + (f" (última comprobada: {day(line.checked_at)})" if line.checked_at else ""))
        bits.append(REGULAR[line.regular])
    if line.validity in ("superseded", "expired"):
        bits.append(REASON[line.reason])
    return " · ".join(bits)


def sheet_lines(sheet: team_bank.Sheet, name: str, news: Sequence[Mapping[str, Any]], *, top: int) -> list[str]:
    head = (f"para el partido contra {sheet.match.rival} del {hour(sheet.match.kickoff)}" if sheet.match is not None
            else f"sin partido por delante: lo que arrastra a {hour(sheet.at)}")
    out = [f"{team_bank.VERSION} · {name} [{sheet.team}] · {head} · última convocatoria oficial leída: {day(sheet.last_list_at)}"]
    for validity, title in BLOCKS:
        mine = [line for line in sheet.lines if line.validity == validity]
        if mine:
            out.append(f"  {title} ({len(mine)})")
            out.extend(f"    {line_text(line, at=sheet.at)}" for line in mine[:top])
            if len(mine) > top:
                out.append(f"    … y {len(mine) - top} más")
    if not sheet.lines:
        out.append("  Nadie ha dicho nada de quién juega en este equipo en 60 días.")
    told = {line.player: line.name for line in sheet.lines}
    steps = [(player, changes) for player, changes in sheet.history.items() if player in told and len(changes) > 1]
    if steps:
        out.append("  HISTORIAL")
        for player, changes in steps[:top]:
            out.append(f"    {told[player]}: " + " → ".join(f"{day(c.at)} {CHANGE[c.what]}" + (f" ({c.sources})" if c.sources else "") for c in changes[-8:]))
    if news:
        out.append(f"  NOTICIAS DEL EQUIPO (14 días; {len(news)})")
        for n in news[:top]:
            out.append(f"    {day(n['retrieved_at'])} · {n['news_type']} · nivel {n['news_level'] or '—'} · {str(n['status']).lower()} · "
                       f"{n['source_domain']} · {str(n['claim'])[:160]}")
    return out


def rate(pair: Sequence[int]) -> str:
    return f"{pair[1]:>6} de {pair[0]:<6} {100 * pair[1] / pair[0]:5.1f} %" if pair[0] else "     — "


def measure_lines(tally: team_bank.Tally, *, days: int, teams: int, left: Mapping[str, int]) -> list[str]:
    out_of = ", ".join(f"{n} {LEFT.get(why, why)}" for why, n in sorted(left.items())) or "ninguno"
    out = [f"{team_bank.VERSION}: cada baja que el banco llevó a un partido, contra la convocatoria oficial de ese partido · partidos de "
           f"{days} días · {teams} equipos · datos que no entraron: {out_of}",
           f"  {'qué dijo de él la investigación del partido nuevo':<88} no estuvo en la convocatoria"]
    for what, title in MEASURES:
        for (name, value), pair in sorted(tally.items()):
            if name == what:
                label = title if value in ("all", "out") else f"{title}: {VALUE.get(value, value)}"
                out.append(f"  {label:<88} {rate(pair)}")
    return out


def provenance_lines(rows: Sequence[Mapping[str, Any]], *, days: int) -> list[str]:
    who = {("provider", False, False): "parte del proveedor", ("web", False, False): "web · quién juega", ("web", True, False): "web · noticias",
           ("web", True, True): "noticias generales"}
    cols = [(who.get((str(r["origin"]), bool(r["news"]), bool(r["general"])), f"{r['origin']}"), r) for r in rows]
    out = [f"{team_bank.VERSION}: lo que guarda cada dato escrito en {days} días, de lo que el dueño pidió que guarde (8.2)",
           "  " + " " * 62 + "".join(f"{name:>24}" for name, _ in cols),
           "  " + f"{'datos':<62}" + "".join(f"{int(r['facts']):>24}" for _, r in cols)]
    for key, title in NINE:
        cells = []
        for _, r in cols:
            base = int(r["names_player"]) if key == "player_told" else int(r["rights"]) if key == "may_be_shown" else int(r["facts"])
            cells.append(f"{int(r[key]):>10} {100 * int(r[key]) / base:5.1f} %".rjust(24) if base else "—".rjust(24))
        out.append("  " + f"{title:<62}" + "".join(cells))
    out.append("  7 · estado de vigencia: no se guarda, se calcula al leer (vigente, arrastrada, superada o caducada): `show`.")
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="ia_team_bank", description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("command", choices=("show", "due", "measure", "provenance"))
    parser.add_argument("--team", type=int)
    parser.add_argument("--fixture", type=int)
    parser.add_argument("--at")
    parser.add_argument("--hours", type=int, default=72)
    parser.add_argument("--days", type=int)
    parser.add_argument("--top", type=int, default=25)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    at = datetime.fromisoformat(args.at) if args.at else datetime.now(UTC)
    if at.tzinfo is None:
        parser.error("--at needs its offset (2026-12-26T15:00:00+00:00)")
    # autocommit: telling players from names takes minutes between two statements, and a session idle inside a transaction is closed
    with psycopg.connect(settings.database.psycopg_url, options=READ_ONLY, autocommit=True) as conn:
        if args.command == "show":
            if (args.team is None) == (args.fixture is None):
                parser.error("show needs --team ID or --fixture ID")
            if args.fixture is not None:
                row = conn.execute("SELECT home_team_id, away_team_id, kickoff_at FROM core.fixtures WHERE id = %s", (args.fixture,)).fetchone()
                if row is None:
                    parser.error(f"no such fixture: {args.fixture}")
                teams = [int(row[0]), int(row[1])]
                at = min(at, row[2])  # a match already played: what the bank said before its kick-off
            else:
                teams = [args.team]
            got = team_bank.read(conn, teams, at=at)
            called = team_bank.names(conn, teams)
            sheets = [team_bank.sheet(got, team, fixture_id=args.fixture) for team in teams]
            told = {s.team: team_bank.news(conn, s.team, [m.fixture_id for m in got.matches.get(s.team, ())], at=at) for s in sheets}
            if args.json:
                print(json.dumps([{"team": s.team, "name": called.get(s.team), "at": s.at, "match": None if s.match is None else asdict(s.match),
                                   "last_list_at": s.last_list_at, "lines": [asdict(line) for line in s.lines],
                                   "history": {str(p): [asdict(c) for c in steps] for p, steps in s.history.items()}, "news": told[s.team]}
                                  for s in sheets], ensure_ascii=False, default=_plain))
            else:
                print("\n\n".join("\n".join(sheet_lines(s, called.get(s.team, "?"), told[s.team], top=args.top)) for s in sheets))
            return 0
        if args.command == "due":
            within = timedelta(hours=args.hours)
            fixtures = team_bank.ahead(conn, at=at, within=within)
            teams = sorted({int(f[side]) for f in fixtures for side in ("home_team_id", "away_team_id")})
            got = team_bank.read(conn, teams, at=at, ahead=within)
            found = team_bank.due(got, fixtures)
            called = team_bank.names(conn, {team for _, team, _ in found})
            kickoff = {int(f["id"]): f["kickoff_at"] for f in fixtures}
            if args.json:
                print(json.dumps({"hours": args.hours, "matches": len(fixtures), "matches_with_one": len({fid for fid, _, _ in found}),
                                  "absences": [{"fixture": fid, "team": team, "name": called.get(team), **asdict(line)} for fid, team, line in found]},
                                 ensure_ascii=False, default=_plain))
            else:
                print(f"{team_bank.VERSION}: {len(fixtures)} partidos en {args.hours} h · {len({fid for fid, _, _ in found})} con alguna baja "
                      f"arrastrada de un jugador que venía convocado · {len(found)} bajas por confirmar")
                for fid, team, line in found[:args.top]:
                    print(f"  {hour(kickoff[fid])} · partido {fid} · {called.get(team, '?')} · {line_text(line, at=at)}")
            return 0
        if args.command == "provenance":
            days = args.days or 7
            rows = team_bank.provenance(conn, at=at, days=days)
            print(json.dumps(rows, ensure_ascii=False, default=_plain) if args.json else "\n".join(provenance_lines(rows, days=days)))
            return 0
        days = args.days or 35
        got = team_bank.read(conn, None, at=at, ahead=timedelta(0))
    tally: team_bank.Tally = {}
    for team, matches in got.matches.items():
        team_bank.judge(matches, got.words.get(team, {}), since=at - timedelta(days=days), into=tally)
    if args.json:
        print(json.dumps({"version": team_bank.VERSION, "at": at, "days": days, "teams": len(got.matches), "left": got.left,
                          "tally": [{"what": k[0], "value": k[1], "cases": v[0], "not_listed": v[1]} for k, v in sorted(tally.items())]},
                         ensure_ascii=False, default=_plain))
    else:
        print("\n".join(measure_lines(tally, days=days, teams=len(got.matches), left=got.left)))
    return 0


def _plain(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, (frozenset, set)):
        return sorted(value)
    raise TypeError(type(value).__name__)


if __name__ == "__main__":
    raise SystemExit(main())
