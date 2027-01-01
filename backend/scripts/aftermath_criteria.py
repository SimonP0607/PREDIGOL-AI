"""What the owner's eighth axis is closed with (IA-678): the nine criteria of the analysis he approved on 31-dic-2026, asked of what was kept and not of the code that made it.

    python -m scripts.aftermath_criteria [--days 14]

    1  every match with data has its seal before the kick-off, counted from the first one: 100 of 100
    2  the provisional account within two hours of the end and the firm one within thirty of the kick-off: 95 of 100 of each
    3  the figures of an account are the ones of its seal
    4  no sentence of an account, of a club's memory or of a Monday report says why something happened
    5  every unexpected match has its eight questions, each with its answer written
    6  no line of a club is called a tendency without its sample and without the proof that lines of its kind go on
    7  the cycle moves: no hypothesis waits for more than 31 days, no test with its sample waits for more than 48 hours, and there is a verdict that was not there
    8  the alarm of the calibration looks every night; that it tells a good correction from a bad one was measured before it went in (``fbi.intel.calibration_watch``)
    9  his own review, twenty accounts and five sheets: nobody can answer it for him

Read only. Each says how many were asked, how many hold and which do not, so that whoever reads it can go and look. Exit 0 when all of them hold, 1 when some does not.
"""

from __future__ import annotations

import argparse
import re
from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Final

import psycopg
from psycopg.rows import dict_row

READ_ONLY: Final = "-c TimeZone=UTC -c default_transaction_read_only=on -c statement_timeout=95000"
IN_TIME: Final = 0.95
WAITS: Final = timedelta(days=31)
CLOCK: Final = timedelta(hours=48)
NIGHT: Final = timedelta(hours=36)
AHEAD: Final = timedelta(days=2)
"""The matches whose memory is read as the owner would read it: the ones of the next days."""
MOST_WRONG: Final = 12
ROUNDED: Final = 0.002
"""A sheet keeps its figures rounded, and until 2-jan-2027 with three decimals."""

ACCOUNTS_SQL: Final = """
SELECT DISTINCT ON (a.fixture_id) a.fixture_id, a.content, s.content AS sealed FROM intel.match_accounts a LEFT JOIN intel.match_seals s ON s.id = a.seal_id
 WHERE a.kickoff_at >= %(since)s ORDER BY a.fixture_id, a.made_at DESC, a.id DESC
"""
SHEETS_SQL: Final = "SELECT s.team_id, s.competition_id, s.content FROM intel.club_sheets s ORDER BY s.team_id, s.competition_id"
AHEAD_SQL: Final = "SELECT f.id FROM core.fixtures f WHERE f.kickoff_at >= %(at)s AND f.kickoff_at < %(until)s AND f.status_group = 'scheduled' ORDER BY f.kickoff_at, f.id LIMIT 60"
WEEKS_SQL: Final = "SELECT r.week FROM intel.learning_reports r WHERE r.week >= %(since)s::date ORDER BY r.week"
WAITING_SQL: Final = "SELECT h.id FROM analytics.research_hypotheses h WHERE h.status = 'PROPOSED' AND h.created_at < %(before)s ORDER BY h.id"
CLOCK_SQL: Final = """
SELECT max(r.finished_at) AS at FROM raw.ingestion_runs r WHERE r.job_type = 'experiment_run' AND r.status = 'completed' AND r.params->>'job' = 'experiments_due'
   AND r.params->>'dry_run' IS DISTINCT FROM 'true' AND r.notes NOT LIKE 'refused%%'
"""
"""When the clock last looked at the tests: it ran the ones that were due, or none was. A launch that was refused looked at nothing."""
VERDICTS_SQL: Final = "SELECT v.experiment, v.verdict FROM analytics.experiment_verdicts v WHERE v.recorded_at >= %(began)s ORDER BY v.id"
NIGHT_SQL: Final = "SELECT max(r.finished_at) AS at FROM intel.runs r WHERE r.job = 'nightly' AND r.counts ? 'calibration'"
_MARKS: Final = re.compile(r"\s+(?:W|U-?\d+)$")


@dataclass
class Criterion:
    """One of the nine: what it asks, how many it was asked of and the ones that did not meet it."""

    number: int
    asks: str
    unit: str
    at_least: float = 1.0
    of: int = 0
    failed: int = 0
    wrong: list[str] = field(default_factory=list)
    note: str = ""

    def add(self, right: bool, what: object) -> None:
        self.count(1, 0 if right else 1, what)

    def count(self, of: int, failed: int, what: object) -> None:
        self.of += of
        self.failed += failed
        if failed:
            self.wrong.append(str(what) if failed == 1 else f"{what} ({failed})")

    @property
    def share(self) -> float | None:
        return None if not self.of else 1 - self.failed / self.of

    @property
    def holds(self) -> bool | None:
        """None: there is nothing to ask it of yet."""
        return None if self.share is None else self.share >= self.at_least

    def told(self) -> str:
        if self.share is None:
            return f"{self.number}. {self.asks}: todavía no hay {self.unit}."
        out = f"{self.number}. {self.asks}: {'se cumple' if self.holds else 'NO SE CUMPLE'}. {self.of - self.failed} de {self.of} {self.unit}"
        out += (f" ({100 * self.share:.1f} de cada 100)" if self.failed or self.at_least < 1 else "") + (f". {self.note}" if self.note else "")
        more = len(self.wrong) - MOST_WRONG
        return out + ("" if not self.wrong else f"\n   No cumplen: {', '.join(self.wrong[:MOST_WRONG])}" + (f" y {more} más" if more > 0 else ""))


# ── what each is asked of ─────────────────────────────────────────────────────────────────────────

def walk(node: Any) -> Iterator[Mapping[str, Any]]:
    """Every object of a content, from the outside in."""
    if isinstance(node, Mapping):
        yield node
        for v in node.values():
            yield from walk(v)
    elif isinstance(node, list | tuple):
        for v in node:
            yield from walk(v)


def causes(served: Mapping[str, Any]) -> tuple[int, list[str]]:
    """How many sentences an answer has, and the ones that say why. The names are taken out first: a club called Fortuna is no luck."""
    from fbi.api.services.aftermath import say

    names = {str(n["name"]) for n in walk(served) if isinstance(n.get("name"), str)}
    known = sorted({x for n in names for x in (n, _MARKS.sub("", n)) if len(x) > 2}, key=len, reverse=True)
    many, found = 0, []
    for n in walk(served):
        if not (isinstance(n.get("es"), str) and isinstance(n.get("en"), str)):
            continue
        for text in (n["es"], n["en"]):
            many += 1
            bare = text
            for name in known:
                bare = bare.replace(name, "·")
            if say.causal(bare):
                found.append(text)
    return many, found


def same_figures(content: Mapping[str, Any], sealed: Mapping[str, Any]) -> bool:
    """What the account says had been said is what the seal says: thing by thing, the houses beside, and the sums of its lines."""
    from fbi.api.services.aftermath import lines

    fields = ("market", "outcome", "line", "p", "houses")
    if [[e[f] for f in fields] for e in content["expected"]] != [[e[f] for f in fields] for e in lines.told(sealed, {})]:
        return False
    kept = content["lines"]
    return kept is None or {k: v for k, v in kept.items() if k != "graded"} == lines.tally(sealed, kept["graded"])


def proved(line: Mapping[str, Any]) -> bool:
    """A line called a tendency carries the proof of its kind and is further from its league than its error explains. The error is worked out only of a sample that is enough."""
    from fbi.stats import club_lines

    return tuple(line.get("proven") or ()) in club_lines.PROVEN.values() and bool(line["n"] and line["error"]) and abs(line["distance"]) >= club_lines.ERRORS * line["error"] - ROUNDED


def tendencies(content: Mapping[str, Any]) -> list[bool]:
    """Of every line of a sheet called a tendency, whether it may be. A cup has none: its kind of line was never studied."""
    from fbi.stats import club_sheet

    return [bool(content.get("table")) and proved(n) for n in walk(content) if n.get("tag") == club_sheet.TENDENCY]


# ── the nine ──────────────────────────────────────────────────────────────────────────────────────

def _rows(conn: psycopg.Connection[Any], sql: str, params: Mapping[str, Any]) -> list[dict[str, Any]]:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(sql, params)
        return cur.fetchall()


def _hours(at: datetime, then: datetime | None, did: str) -> str:
    """«corrió hace 5 h», «no ha corrido»."""
    past, never = did.split("|")
    return never if then is None else f"{past} hace {(at - then).total_seconds() / 3600:.0f} h"


def sealed(conn: psycopg.Connection[Any], since: datetime, at: datetime) -> Criterion:
    from scripts.match_seal import COVERAGE_SQL

    out = Criterion(1, "Sello antes del saque", "partidos")
    for r in _rows(conn, COVERAGE_SQL, {"since": since, "at": at}):
        without = [str(x) for x in r["without"] or ()]
        out.count(int(r["matches"]), len(without), f"{r['day']:%d-%m}: {' '.join(without)}")
    return out


def in_time(conn: psycopg.Connection[Any], since: datetime, at: datetime) -> list[Criterion]:
    from scripts.match_account import COVERAGE_SQL

    rows = _rows(conn, COVERAGE_SQL, {"since": since, "at": at})
    first, firm = Criterion(2, "Cuenta provisional a las dos horas del final", "partidos", IN_TIME), Criterion(2, "Cuenta firme a las treinta horas del saque", "partidos", IN_TIME)
    for r in rows:
        for c, asked, came in ((first, "asked_first", "in_time"), (firm, "asked_firm", "firm_in_time")):
            c.count(int(r[asked]), max(0, int(r[asked]) - int(r[came])), f"{r['day']:%d-%m}")
    return [first, firm]


def of_the_accounts(conn: psycopg.Connection[Any], since: datetime) -> tuple[Criterion, Criterion, Criterion]:
    """The figures, the words and the questions, match by match."""
    from fbi.api.services import match_account
    from fbi.api.services.aftermath import surprise

    figures = Criterion(3, "Las cifras de la cuenta son las del sello", "cuentas")
    words, questions = Criterion(4, "Ninguna frase dice por qué", "frases"), Criterion(5, "Los inesperados tienen sus ocho preguntas", "partidos inesperados")
    held: list[int] = []
    with conn.cursor(name="accounts", row_factory=dict_row) as cur:
        cur.itersize = 40
        for r in cur.execute(ACCOUNTS_SQL, {"since": since}):
            held.append(int(r["fixture_id"]))
            if r["sealed"] is not None:
                figures.add(same_figures(r["content"], r["sealed"]), r["fixture_id"])
    for fixture in held:
        served = match_account.private_match(conn, fixture).data.model_dump(mode="json")
        _words(words, served)
        what = served["surprise"]
        if what.get("unexpected") is True:
            answered = [q for q in what["questions"] if q["text"]["es"] and q["text"]["en"]]
            questions.add(tuple(q["key"] for q in answered) == surprise.QUESTIONS, fixture)
    return figures, words, questions


def _words(into: Criterion, served: Mapping[str, Any]) -> None:
    many, found = causes(served)
    into.of += many - len(found)
    for x in found:
        into.add(False, f"«{x}»")


def of_the_rest(conn: psycopg.Connection[Any], words: Criterion, since: datetime, at: datetime) -> None:
    """The words of the memory of the clubs that play in the next days, and the ones of the Monday reports."""
    from fbi.api.services import club_memory, learning_report

    for r in _rows(conn, AHEAD_SQL, {"at": at, "until": at + AHEAD}):
        _words(words, club_memory.private_match(conn, int(r["id"])).data.model_dump(mode="json"))
    for r in _rows(conn, WEEKS_SQL, {"since": since}):
        _words(words, learning_report.private_report(conn, r["week"]).data.model_dump(mode="json"))


def of_the_clubs(conn: psycopg.Connection[Any]) -> Criterion:
    out = Criterion(6, "Toda tendencia tiene su muestra y su prueba", "tendencias")
    with conn.cursor(name="sheets", row_factory=dict_row) as cur:
        cur.itersize = 200
        for r in cur.execute(SHEETS_SQL):
            for right in tendencies(r["content"]):
                out.add(right, f"{r['team_id']} en {r['competition_id']}")
    return out


def cycle(conn: psycopg.Connection[Any], at: datetime) -> Criterion:
    from fbi.chronicle.learning_job import BEGAN
    from fbi.core.calendar import day_start
    from fbi.research import exp_conditions

    waiting = [int(r["id"]) for r in _rows(conn, WAITING_SQL, {"before": at - WAITS})]
    ran = _rows(conn, CLOCK_SQL, {})[0]["at"]
    exp_conditions.load_plugins()
    due = [d.experiment for d in exp_conditions.due_now(conn, at=at)]
    verdicts = _rows(conn, VERDICTS_SQL, {"began": day_start(BEGAN)})
    out, clock = Criterion(7, "El ciclo se mueve", "condiciones"), f"el reloj de las pruebas {_hours(at, ran, 'corrió|no ha corrido')}"
    out.add(not waiting, f"{len(waiting)} hipótesis esperan más de {WAITS.days} días")
    out.add(ran is not None and at - ran <= CLOCK, clock)
    out.add(bool(verdicts), "ningún veredicto nuevo")
    judged = ", ".join(f"{v['experiment']} ({v['verdict']})" for v in verdicts)
    out.note = f"{clock[0].upper()}{clock[1:]}; con muestra y sin correr: {', '.join(due) or 'ninguna'}; veredictos nuevos: {judged or 'ninguno'}"
    return out


def alarm(conn: psycopg.Connection[Any], at: datetime) -> Criterion:
    ran = _rows(conn, NIGHT_SQL, {})[0]["at"]
    out, looked = Criterion(8, "La alarma de calibración mira cada noche", "noches"), _hours(at, ran, "miró|no ha mirado")
    out.add(ran is not None and at - ran <= NIGHT, looked)
    out.note = f"La alarma {looked}. Medida antes de entrar: de 100 correcciones buenas retira 2 en catorce días, y de 100 con cinco puntos de error encuentra 59"
    return out


def ask(conn: psycopg.Connection[Any], *, since: datetime, at: datetime) -> list[Criterion]:
    """The first eight, in their order."""
    figures, words, questions = of_the_accounts(conn, since)
    of_the_rest(conn, words, since, at)
    return [sealed(conn, since, at), *in_time(conn, since, at), figures, words, questions, of_the_clubs(conn), cycle(conn, at), alarm(conn, at)]


def holds(answers: Iterable[Criterion]) -> bool:
    return all(c.holds is not False for c in answers)


def main(argv: Sequence[str] | None = None) -> int:
    from fbi.core.clock import now
    from fbi.core.config import settings

    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("--days", type=int, default=14)
    args = parser.parse_args(argv)
    at = now()
    with psycopg.connect(settings.database.psycopg_url, options=READ_ONLY) as conn:
        answers = ask(conn, since=at - timedelta(days=args.days), at=at)
    print("\n".join(c.told() for c in answers))
    print("9. Su revisión de veinte cuentas y cinco hojas: la contesta usted.")
    return 0 if holds(answers) else 1


if __name__ == "__main__":
    raise SystemExit(main())
