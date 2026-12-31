"""IA-689 (UX, 31 Dec 2026): what the audits of the data wrote, in Spanish beside it. Every sentence is read from the code that writes it, so a new one
without its Spanish fails here and not on the owner's page."""

from __future__ import annotations

import ast
import json
import re
from collections.abc import Callable, Iterable, Iterator
from functools import cache
from pathlib import Path

import pytest

from fbi.api import audit_words
from fbi.api.audit_words import (
    SAID,
    each_in_spanish,
    fix_in_spanish,
    in_spanish,
    reasons_in_spanish,
)
from fbi.api.contracts.truth import EvidenceEntry
from fbi.api.services import truth as service
from fbi.catalog import team_kind
from fbi.ingestion import own_table
from fbi.providers.api_football.contract import endpoints
from fbi.providers.api_football.integration import USES
from fbi.truth.v2 import leagues

BACKEND = Path(__file__).parents[2]
SRC = BACKEND / "src" / "fbi"
ENGLISH = re.compile(r"\b(the|and|of|with|our|from|is|are|was|not|it|its|to|for|by|match|matches|provider|fixture|row|rows)\b", re.I)
INSIDE = re.compile(r"\bcore\.|\braw\b|\bRAW\b|migraci|\bNULL\b|scripts\.|python|FBI_|\.sh\b|proveedor|backtest|shadow|api-football|normaliz|\bpayload|\bbe-\d|_", re.I)
"""What the owner's Spanish never carries: the names of tables, endpoints and code, which stay in the English."""

PALMASECA = "pitch invasion at Palmaseca; Dimayor sanction; the table counts 0-3 to Pasto"
POINTS = "points differ from the results for 1 team(s) - a deduction or an award; to confirm with the official table"
COUNTED = "1 match(es) decided off the pitch (AWD/WO) counted by the table"
AGREE = f"2 row(s) agree once results decided off the pitch are counted: fixture 12: official 3-0, stored 1-1 ({PALMASECA}); {COUNTED}"
TWINS = "the provider's table names team 12; its fixtures name team(s) [33] for the same games; the provider's table names team 13; its fixtures name team(s) " \
        "[34, 35] for the same games"
GAP = USES["/fixtures/statistics"].gaps[0]

SAMPLES: dict[str, tuple[str, ...]] = {
    "diffs or 'no rows at all'": ("{'goals': [3, 2]}", "no rows at all"), "diffs": ("{'appearances': [30, 29], 'minutes': [None, 905]}",),
    "', '.join(diffs)": ("played.home, goals_for.total",), "', '.join(bad_api)": ("goals, minutes",), "parts": ("{'fixtures': 0.99, 'external': None}",),
    "v.recheck.get('our_match_rows')": ("{'appearances': 10}",), "v.recheck.get('provider_matches_now')": ("{'appearances': 11}",),
    "a.last_finished": ("2026-12-28 20:00:00+00:00",), "s.last_finished": ("2026-12-28 20:00:00+00:00",),
    "db.get('source_fetched_at') or db.get('updated_at')": ("2026-12-28 20:00:00.123456+00:00", "None"), "m['fetched_at']": ("2026-10-04 02:57:20+00:00",),
    "snap['snapshot_at'].isoformat()": ("2026-10-04T02:57:20+00:00",), "p['problem'].replace('_', ' ')": ("hash mismatch", "empty"), "dataset": ("fixtures",),
    "fld": ("kickoff_at",), "kind": ("stale",), "name": ("teams",), "said": ("national", "a club"), "ours@audit_teams": ("a club",), "d['ids']": ("[12, 13]",),
    "m['basis']": ("plays competitive club football",), "x['status'].lower()": ("covered", "partial"), "o.basis": (PALMASECA,), "m.gh": ("3",), "m.ga": ("0",),
    "stored_text": ("no result", "1-1"), "twins": ("[33, 34]",), "'; '.join(x['gaps'])": (GAP,), "x['notes']": (GAP,), "f.entity": ("fixture",), "klass": ("STALE",),
    "PASS": ("99.5%",), "gap": ("12%",), "why": ("no table stored",), "cause": ("our country differs from the provider's",),
    "klass.lower().replace('_', ' ')": ("unsupported field", "dropped useful field"), "label@audit_teams": ("a logo", "a squad read in the last 14 days"),
    "'; '.join((n for r in ids for n in r.notes))": (TWINS,), "'; '.join(parts)": (POINTS, AGREE, f"{POINTS}; {AGREE}"),
    "'; '.join(decided[:2])": (f"the provider's table does not count fixture 7, decided off the pitch: official 3-0 ({PALMASECA})",),
    "'; '.join(decided[:3])": (f"{COUNTED}; {COUNTED}",), "(current_club or {}).get('name', 'unknown')": ("Arsenal", "unknown"),
    "'; '.join(why)": ("no fixture payload names a city for this ground",), "homes": ("Spain, unknown",), "cities": ("'Valencia' x17, 'Valdivia' x1",),
    "', '.join(foreign)": ("Chile, Costa-Rica",), "g.country": ("Spain",), "role.value.lower()": ("required", "optional")}
"""What stands in a sentence where the code puts a value, when «7» would not do."""


def _samples(value: ast.FormattedValue, where: str) -> tuple[str, ...]:
    said = ast.unparse(value.value)
    if (found := SAMPLES.get(f"{said}@{where}") or SAMPLES.get(said)) is not None:
        return found
    spec = "" if value.format_spec is None else "".join(str(x.value) for x in ast.walk(value.format_spec) if isinstance(x, ast.Constant))
    return ("2026-12-28 20:00" if "%Y" in spec else "28 Dec 20:00" if "%b" in spec else "20:00" if "%H" in spec else "12%" if "%" in spec else "7",)


class Module:
    """One module's sentences: what it writes in the places a page shows, with what varies filled in."""

    def __init__(self, path: Path) -> None:
        self.where, self.tree = path.stem, ast.parse(path.read_text(encoding="utf-8"))
        self.functions = [f for f in ast.walk(self.tree) if isinstance(f, ast.FunctionDef | ast.AsyncFunctionDef)]

    def around(self, node: ast.expr) -> ast.AST:
        inside = [f for f in self.functions if f.lineno <= node.lineno <= (f.end_lineno or 0)]
        return max(inside, key=lambda f: f.lineno) if inside else self.tree

    @staticmethod
    def values(name: str, scope: ast.AST) -> list[ast.expr]:
        found = []
        for a in ast.walk(scope):
            for target, value in _assigned(a):
                if isinstance(target, ast.Name) and target.id == name:
                    found.append(value)
                elif isinstance(target, ast.Tuple) and isinstance(value, ast.Tuple) and len(target.elts) == len(value.elts):
                    found += [v for t, v in zip(target.elts, value.elts, strict=True) if isinstance(t, ast.Name) and t.id == name]
        return found

    def given(self, name: str, node: ast.expr) -> list[ast.expr]:
        """What a name may hold where it is used: in its function, or in the module."""
        return self.values(name, self.around(node)) or self.values(name, self.tree)

    def texts(self, node: ast.expr, deep: int = 0) -> list[str]:
        if deep > 5:
            return []
        if isinstance(node, ast.Call) and ast.unparse(node) in SAMPLES:
            return list(SAMPLES[ast.unparse(node)])
        if isinstance(node, ast.Constant):
            return [node.value] if isinstance(node.value, str) else []
        if isinstance(node, ast.JoinedStr):
            out = [""]
            for v in node.values:
                more = [str(v.value)] if isinstance(v, ast.Constant) else [*_samples(v, self.where)] if isinstance(v, ast.FormattedValue) else []
                if isinstance(v, ast.FormattedValue) and isinstance(v.value, ast.Name) and v.value.id in ("bounded", "spelled"):
                    more = self.texts(v.value, deep + 1)
                out = [o + m for o in out for m in more]
            return out
        if isinstance(node, ast.IfExp):
            return self.texts(node.body, deep + 1) + self.texts(node.orelse, deep + 1)
        if isinstance(node, ast.BoolOp):
            return [t for v in node.values for t in self.texts(v, deep + 1)]
        if isinstance(node, ast.List):
            return [t for v in node.elts for t in self.texts(v, deep + 1)]
        if isinstance(node, ast.ListComp):
            return self.texts(node.elt, deep + 1)
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
            return [a + b for a in self.texts(node.left, deep + 1) for b in self.texts(node.right, deep + 1)]
        if isinstance(node, ast.Name):
            return [t for v in self.given(node.id, node) for t in self.texts(v, deep + 1)]
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "strip":
            return [t.strip() for t in self.texts(node.func.value, deep + 1)]
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            return [t for f in self.functions if f.name == node.func.id for r in ast.walk(f) if isinstance(r, ast.Return) and r.value is not None
                    for t in self.texts(r.value, deep + 1)]
        return []

    def keywords(self, called: Iterable[str], names: Iterable[str]) -> Iterator[tuple[int, str]]:
        for call in (c for c in ast.walk(self.tree) if isinstance(c, ast.Call) and ast.unparse(c.func) in called):
            for k in call.keywords:
                if k.arg is not None and k.arg in names:
                    yield from ((k.value.lineno, t) for t in self.texts(k.value))

    def appended(self, lists: Iterable[str]) -> Iterator[tuple[int, str]]:
        for call in (c for c in ast.walk(self.tree) if isinstance(c, ast.Call) and isinstance(c.func, ast.Attribute) and c.func.attr == "append"):
            assert isinstance(call.func, ast.Attribute)
            if ast.unparse(call.func.value).split(".")[-1] in lists:
                yield from ((call.lineno, t) for a in call.args for t in self.texts(a))

    def second(self, function: str) -> Iterator[tuple[int, str]]:
        """What a function says beside its verdict: the second of the pair it returns or keeps."""
        for f in (f for f in self.functions if f.name == function):
            for pair in (t for t in ast.walk(f) if isinstance(t, ast.Tuple) and len(t.elts) == 2 and isinstance(t.ctx, ast.Load)):
                yield from ((pair.lineno, t) for t in self.texts(pair.elts[1]))


    def returned(self, function: str) -> Iterator[tuple[int, str]]:
        for f in (f for f in self.functions if f.name == function):
            for said in (r.value for r in ast.walk(f) if isinstance(r, ast.Return) and r.value is not None):
                yield from ((said.lineno, t) for t in self.texts(said.elts[-1] if isinstance(said, ast.Tuple) else said))


def _assigned(node: ast.AST) -> list[tuple[ast.expr, ast.expr]]:
    if isinstance(node, ast.Assign):
        return [(t, node.value) for t in node.targets]
    return [(node.target, node.value)] if isinstance(node, ast.AnnAssign) and node.value is not None else []


def _in(path: str, read: Callable[[Module], Iterable[tuple[int, str]]]) -> list[tuple[str, str]]:
    return [(f"{path}:{line}", t) for line, t in read(Module(BACKEND / path)) if re.search(r"[a-z]{3,}", t)]


def _repairs(m: Module) -> Iterator[tuple[int, str]]:
    """The reason goes before the evidence, which is the last value of the row."""
    for call in (c for c in ast.walk(m.tree) if isinstance(c, ast.Call) and isinstance(c.func, ast.Attribute) and c.func.attr == "execute" and len(c.args) == 2):
        statement, row = call.args
        if isinstance(row, ast.Tuple) and "data_repairs" in " ".join(m.texts(statement)) and len(row.elts) > 2:
            yield from ((call.lineno, t) for t in m.texts(row.elts[-2]) if " " in t)


@cache
def written() -> tuple[tuple[str, str], ...]:
    out: list[tuple[str, str]] = []
    for path in sorted([*(SRC / "truth").rglob("*.py"), *(SRC / "api" / "audits").glob("*.py"), *(BACKEND / "scripts").glob("audit_*.py")]):
        name = str(path.relative_to(BACKEND))
        out += _in(name, lambda m: m.keywords(("Finding.of", "Finding"), ("note",)))
        out += _in(name, lambda m: m.keywords(("Evidence",), ("claim", "root_cause", "fix")))
    out += _in("src/fbi/truth/venues.py", lambda m: m.appended(("why",)))
    out += [x for x in _in("src/fbi/truth/v2/standings.py", lambda m: m.appended(("notes",))) if "off the pitch" in x[1] or "names team" in x[1] or "stored" in x[1]]
    out += _in("src/fbi/truth/register.py", lambda m: m.appended(("blockers",)))
    out += _in("src/fbi/truth/register.py", lambda m: m.returned("classify"))
    out += _in("src/fbi/truth/register.py", lambda m: ((f.lineno, t) for f in m.functions if f.name == "build" for name in ("reason", "notes")
                                                      for v in m.values(name, f) for t in m.texts(v)))
    out += _in("src/fbi/market/coverage.py", lambda m: m.returned("is_critical"))
    out += _in("src/fbi/truth/freshness.py", lambda m: m.keywords(("out.add", "lineups.add", "detail.add", "d.add"), ("example",)))
    for name, function in (("freshness", "price_state"), ("freshness", "table_state"), ("gate", "_evaluate")):
        out += [x for x in _in(f"src/fbi/truth/{name}.py", lambda m, f=function: m.second(f)) if " " in x[1]]  # type: ignore[misc]
    out += _in("src/fbi/quality/metrics.py", lambda m: m.appended(("notes",)))
    for path in sorted([*(SRC / "ingestion").glob("*.py"), *(BACKEND / "scripts").glob("*.py")]):
        if "INSERT INTO audit.data_repairs" in path.read_text(encoding="utf-8"):
            out += _in(str(path.relative_to(BACKEND)), _repairs)
    return tuple(out)


@cache
def listed() -> tuple[tuple[str, str], ...]:
    """What is kept in a table and not in a call: the notes of the checks inside the database, the causes of the audits of leagues and of the histories of the
    teams, why a table of ours stands for the provider's, the official decisions and what is not used of each endpoint."""
    internal, history = Module(SRC / "truth" / "internal.py"), Module(SRC / "truth" / "v2" / "team_history.py")
    out = [("internal.py", t) for x in ast.walk(internal.tree) if isinstance(x, ast.Lambda) and isinstance(x.body, ast.Tuple) and len(x.body.elts) == 4
           for t in internal.texts(x.body.elts[3]) if t]
    meta = [v for f in history.functions for a in ast.walk(f) for target, v in _assigned(a) if isinstance(target, ast.Name) and target.id == "meta"]
    out += [("team_history.py", t) for d in meta if isinstance(d, ast.Dict) for v in d.values if isinstance(v, ast.Tuple) for e in v.elts[2:] for t in history.texts(e)]
    out += [("leagues.py", cause) for _severity, _fault, cause in leagues.META.values()]
    out += [("own_table.py", why) for _before, why in own_table.WHY.values()]
    decisions = json.loads((BACKEND / "config" / "truth" / "official_decisions.json").read_text(encoding="utf-8"))["decisions"]
    out += [("official_decisions.json", d["basis"]) for d in decisions]
    out += [("integration.py", g) for use in USES.values() if use.status in ("PARTIAL", "COVERED") for g in use.gaps]
    out += [("integration.py", use.notes) for use in USES.values() if use.status == "MISSING" and use.utility in ("high", "medium") and use.notes]
    text = Path(team_kind.__file__).read_text(encoding="utf-8")
    out += [("team_kind.py", t.replace("''", "'")) for t in re.findall(r"(?:THEN|ELSE) '((?:[^']|'')+)'", text)]
    out += [("match_teams.py", "the provider names the teams that played it"), ("0047", "the provider spells some short statuses in mixed case (Canc, Abd); the group "
             "map was case-sensitive and defaulted them to scheduled")]
    return tuple(out)


def test_every_sentence_of_the_audits_has_its_spanish() -> None:
    assert len(written()) > 230 and len(listed()) > 40, "the sentences are read from the code: with none found, this test holds nothing"
    missing = sorted({t for _where, t in (*written(), *listed()) if reasons_in_spanish(t) is None})
    assert not missing, "say each one in fbi.api.audit_words"


def test_every_sentence_said_is_one_that_is_written() -> None:
    """A sentence nobody writes any more leaves the table, or goes to ``KEPT`` if the ledger still has it."""
    texts = {t for _where, t in (*written(), *listed())}
    dead = [en for (anchor, pattern, _es), (en, es) in zip(audit_words._TABLE, SAID, strict=True)
            if (en, es) not in audit_words.KEPT and not any(anchor in t and pattern.fullmatch(t) for t in texts)]
    assert not dead, "nobody writes it"


@pytest.mark.parametrize(("en", "es"), SAID)
def test_what_is_said_is_plain_spanish(en: str, es: str) -> None:
    braces = re.compile(r"\{(\w+)\}")
    assert set(braces.findall(es)) <= set(braces.findall(en)), "the Spanish says nothing the English does not"
    plain = braces.sub("", es)
    assert es.endswith((".", "{each}", "{cause}")) and not ENGLISH.search(plain) and not INSIDE.search(plain), es


def test_what_is_made_of_parts() -> None:
    said = ("Partido 12: el resultado oficial es 3-0 y teníamos 1-1. Hubo invasión de la cancha en Palmaseca. La Dimayor sancionó, y la tabla cuenta 0-3 para Pasto. "
            "La tabla cuenta partidos decididos fuera de la cancha: 1.")
    assert in_spanish(f"Liga 2024 (239): {AGREE}") == f"Liga 2024 (239): hay filas que salen bien al contar lo decidido fuera de la cancha (2). {said}"
    both = in_spanish(f"Liga 2024 (239): {POINTS}; {AGREE}")
    assert both is not None and both.startswith("Liga 2024 (239): los puntos no salen de los resultados (equipos: 1).") and both.endswith(said)
    assert in_spanish(f"Liga 2024 (239): {POINTS}") == ("Liga 2024 (239): los puntos no salen de los resultados (equipos: 1). Es una sanción o son puntos dados: hay que "
                                                        "confirmarlo con la tabla oficial.")


@pytest.mark.parametrize(("en", "es"), [
    ("Bukayo Saka (1460) - Arsenal in Premier League 2026: same appearances, different figures ({'goals': [3, 2], 'minutes': [None, 905]})",
     "Bukayo Saka (1460), Arsenal, Premier League 2026: los mismos partidos jugados y cifras distintas (goles, 3 allí y 2 aquí; minutos, sin dato allí y 905 aquí)."),
    ("Arsenal (42) in league 39 2026: same games, different figures (played.home, goals_for.total)",
     "Arsenal (42) en la liga 39, temporada 2026: los mismos partidos y cifras distintas en partidos jugados de local, goles a favor en total."),
    ("Ligue 1 2025: golden checks below 99.5%: {'fixtures': 1.0, 'results': 0.998, 'table': 0.9444, 'external': None}",
     "Ligue 1 2025: hay comprobaciones de referencia por debajo del 99,5 %. Coinciden así: partidos, 100 %; resultados, 99,8 %; tabla, 94,4 %; otra fuente, sin dato."),
    ("Serie A 2026 (71): the provider's table and its own fixtures name different teams for the same games (" + TWINS + ")",
     "Serie A 2026 (71): para los mismos partidos, la tabla de la fuente y sus partidos dan equipos distintos. La tabla dice el equipo 12 y los partidos dicen [33]. "
     "La tabla dice el equipo 13 y los partidos dicen [34, 35]."),
    ("the newest stored provider record of the venue (/teams 2026-09-01) says 'Valencia'; 1 of the 18 fixture payloads that name this ground give this city ('Valencia' "
     "x17, 'Valdivia' x1); 'Valdivia' is otherwise the city of grounds in Chile only, none in Spain. Not corrected here (scripts.repair_venue_city)",
     "La última ficha del estadio que da la fuente dice «Valencia». Partidos que nombran este estadio, 18; los que dan esta ciudad, 1 («Valencia» 17, «Valdivia» 1). "
     "«Valdivia» solo es la ciudad de estadios de Chile, y de ninguno de España. Aquí solo se avisa: no se corrige."),
    ("not asked again since the match should have ended (last asked 2026-12-28 20:00Z)",
     "No se ha vuelto a preguntar desde que el partido debió terminar. La última vez fue el 28 de diciembre de 2026, 3:00 p. m."),
    ("played, stored as NS (the provider spells it 'Ft')", "Ya se jugó (la fuente lo escribe 'Ft'), y lo tenemos guardado como NS."),
    ("12,345 competition-season(s) stale: the provider has newer data", "Hay temporadas sin actualizar, y la fuente tiene datos más nuevos (12.345)."),
    ("newest price 13.4 h old; the T-12 h window passed without a capture",
     "La última cuota tiene 13,4 horas, y la lectura de 12 horas antes del inicio pasó sin traer ninguna."),
    ("RAW payload 0123456789ab (/fixtures {\"live\": \"all\"}, fetched 2026-10-04 02:57:20.123456+00:00) is missing: None bytes on disk, 3411 recorded; 12 normalized rows "
     "name it and cannot be re-derived from it",
     "La respuesta 0123456789ab, guardada el 3 de octubre de 2026, 9:57 p. m., está perdida: no está en el disco, y constan 3411. Las filas que salieron de ella no se "
     "pueden volver a sacar (12)."),
])
def test_what_varies_is_told_as_a_person_says_it(en: str, es: str) -> None:
    assert in_spanish(en) == es


@pytest.mark.parametrize("text", [None, "", "A sentence nobody has written yet.", "3 tracked competitions: a cause nobody has written yet",
                                  "Arsenal (42): same games, different figures (played.home, a_new_figure)", "7 fixtures findings on a_new_field (stale)",
                                  "the provider flags Arsenal as a planet; it plays competitive club football - PrediGol treats it as a club (core.team_kind) and the "
                                  "product never shows it in the other role"])
def test_what_nobody_has_said_in_spanish_stays_without_it(text: str | None) -> None:
    """Whole or not at all: a sentence with a part in English would read worse than the English one."""
    assert in_spanish(text) is None


def test_a_list_keeps_its_places_and_what_the_owner_adds_to_a_fix_is_his() -> None:
    assert each_in_spanish(["7 fixture(s) never read", "nobody has written this"]) == ["Hay partidos sin leer nunca (7).", None]
    assert fix_in_spanish("fetch their profiles (/players/profiles?player) | lo miro en enero") == "Pedir sus perfiles. | lo miro en enero"
    assert fix_in_spanish(None) is None and fix_in_spanish("nobody has written this | nota") is None
    assert reasons_in_spanish("; ".join(own_table.WHY[w][1] for w in ("short", "stranger"))) == (
        "La tabla de la fuente deja fuera a clubes que ya jugaron, con su puesto vacío. La tabla de la fuente tiene un club que no juega ningún partido de la temporada.")
    assert reasons_in_spanish("") is None


def test_an_entry_of_the_ledger_carries_both() -> None:
    row = {"code": "E-001", "key": "leagues:WRONG_TYPE", "area": "leagues", "issue_type": "WRONG_TYPE", "severity": "medium", "at_fault": "predigol", "entity": None,
           "claim": "3 tracked competitions: our league/cup type differs from the provider's", "api_evidence": None, "db_evidence": None, "external_evidence": None,
           "root_cause": "our league/cup type differs from the provider's", "fix": None, "test": None, "status": "OPEN", "first_seen_at": "2026-10-04T00:00:00Z",
           "last_seen_at": "2026-12-31T00:00:00Z", "times_seen": 2}
    entry = service._entry(row)
    assert isinstance(entry, EvidenceEntry) and entry.claim == row["claim"], "the English stays as it was written"
    assert entry.claim_es == "Competiciones que seguimos: 3. La tenemos como liga y para la fuente es copa, o al revés."
    assert (entry.root_cause_es, entry.fix_es) == ("La tenemos como liga y para la fuente es copa, o al revés.", None)


def test_the_paths_of_the_contract_are_what_an_endpoint_is_called() -> None:
    """A sentence about an endpoint keeps its path: it is the only name it has."""
    path = endpoints()[0].path
    assert in_spanish(f"{path}: 7 field(s) with values have no decision (store or ignore)") == f"{path}: hay datos con valor de los que falta decidir si se guardan o no (7)."
