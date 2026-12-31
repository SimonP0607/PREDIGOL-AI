"""The rule that classifies the hypotheses waiting for a decision (IA-670, ``triage-v2``; the first one, RP-8.2, 15 Dec 2026).

The owner approved the RULE once, on 31 December 2026 (his axis 8, fifth decision), and not each hypothesis: «las repetidas se juntan, la que no tiene muestra mínima se
archiva, y las del método de antes se archivan». Until then a triage was a list he signed whole, by its fingerprint, and the next fifty waited for him to do it again: the
oldest had been waiting for 80 days. Now it runs every night by itself (``fbi.intel.cycle``), over what waits, in this order:

* ``duplicada``: the same variable pushed the same way as another that waits or is already being tested: merged into it, and both pieces of evidence are kept. What the ones that
  repeat each other saw is counted TOGETHER before asking about the sample;
* ``sin_muestra``: fewer than ``MIN_MATCHES`` matches behind;
* ``metodo_de_antes``: it speaks of the picks, the reviewer or the signals of the method the owner replaced on 28 December 2026;
* ``ya_respondida``: a measurement in force answers it;
* ``no_comprobable`` (asks for a datum that does not exist and will not be acquired) and ``fuera_de_alcance`` (proposes lowering a threshold or touching a probability without an
  experiment): the two of the first triage that are still needed;
* a hypothesis with its test written and registered before looking (``fbi.research.exp_protocol``) goes to ``experiment``: it runs by itself the day its sample is there;
* one with sample and no test is KEPT, and archived (``sin_prueba``) when it has waited ``WAITS`` for one: nothing waits for ever.

What the owner opened himself, or took out of the archive, is his: the rule never moves it. Archiving is a state, never a deletion, and is undone with ``reopen``.

APART FROM THE RULE, a list he signed (``SETTLED``, IA-694): twelve hypotheses he had accepted, or left being looked into, between October and November 2026, before there was a
cycle to run them. None ever had a test of its own, and what was built afterwards has answered them one by one. They are put away with that answer, and what stays alive is only
what has its test written.

AND THE CYCLE CLOSES (``judged``, IA-694): the day a test says its word, the hypotheses it answers pass to DONE with the verdict beside them. Until then nothing told them, and they
would have gone on «waiting for their turn». A verdict promotes nothing: a good one is a proposal for the owner to sign (``fbi.proposals``).

Nothing here changes a model, a probability, a pick or a threshold, and the rule neither promotes nor publishes anything: that is the owner's, hypothesis by hypothesis. The
groups come from keyword rules, deliberately plain: what they cannot read stands alone and is never merged by guess.
"""

from __future__ import annotations

import re
import unicodedata
from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any, Final, Literal

import psycopg
from psycopg.rows import tuple_row
from psycopg.types.json import Jsonb

from fbi.core.calendar import local_day
from fbi.research import cycle_state, evolution, exp_protocol, verdicts

VERSION: Final = "triage-v2"
APPROVED_ON: Final = date(2026, 12, 31)
"""The day the owner approved the rule. What it writes carries it: a hypothesis put away by a rule says whose rule it was."""
MIN_MATCHES: Final = 200
"""With two hundred matches a difference of ten points in a hundred is three errors away from chance (3·√(0,25/200) = 10,6). With fewer, nothing a hypothesis of this
kind could show would be told from it: the ones a language model opened rested on 6 to 18."""
WAITS: Final = timedelta(days=31)
"""The plan's own limit for a hypothesis without a decision."""
UNTRIAGED_LIMIT: Final = 20
"""The permanent threshold of the plan: never more than this many proposed hypotheses without a triage."""

Destination = Literal["experiment", "keep", "archive"]
Rule = Literal["duplicada", "sin_muestra", "metodo_de_antes", "ya_respondida", "no_comprobable", "fuera_de_alcance", "sin_prueba"]
RULES: Final[tuple[Rule, ...]] = ("duplicada", "sin_muestra", "metodo_de_antes", "ya_respondida", "no_comprobable", "fuera_de_alcance", "sin_prueba")
DESTINATIONS: Final[tuple[Destination, ...]] = ("experiment", "keep", "archive")
UNCLASSIFIED: Final = "sin_clasificar"
FINDERS_OF_BEFORE: Final = frozenset({"patterns-v1"})
"""The finders that read the picks, the reviews and the losses of the method of before (``evidence.pattern_version``)."""
KEYS_OF_BEFORE: Final = ("pattern:", "audit:")
"""And how the key of what they opened begins: the patterns of its picks and the audit of them."""
ANSWERED: Final[Mapping[str, str]] = {
    "blend:": "la cifra de la página ya es esa mezcla del modelo con las casas (cal-logit2-v1), y cada noche se mide si mejora",
}
"""What a measurement in force already answers, by the beginning of the group."""


@dataclass(frozen=True, slots=True)
class Settled:
    """Why one of the twelve is put away: what has answered it since."""

    rule: Rule
    reason: str
    into: str | None = None
    """The key of the one that asks the same and has its test written."""


UNREPORTED: Final = "ai:485bcb5f89c0c1013829f3b2"
"""The one of the regulars missing that nobody had announced: EXP-E10."""
_CORRECTED: Final = "la corrección de cada noche ya le quita esa exageración a la cifra del modelo, que queda casi igual a la de las casas y no les gana"
"""Walk-forward of 25 to 30-dec-2026 (log loss, raw -> corrected, the houses): 1X2 0,614 -> 0,595, 0,595 (5.925); more or less goals 0,668 -> 0,627, 0,626 (28.370)."""
_WHO_PLAYS: Final = "pregunta lo mismo que la número {id}, que tiene su prueba escrita: qué cambia cuando falta un titular y nadie lo había dicho"
SETTLED_ON: Final = date(2026, 12, 31)
"""The day the owner said yes to the list."""
SETTLED: Final[Mapping[str, Settled]] = {
    "audit:price_only:v1": Settled("metodo_de_antes", "medía los picks del método de antes; hoy un pick sale de la lectura del partido y tiene su cuota mínima"),
    "audit:close_capture:v1": Settled("ya_respondida", "está hecho: desde el 27 de noviembre se guarda aparte lo que dan las casas en la última hora antes del saque"),
    "plan:E4:shots": Settled("ya_respondida", "se probó una sola vez, el 11 de noviembre, en 2.738 partidos: los tiros y los goles esperados no le añadieron nada al modelo "
                                              "frente a lo que dicen las casas"),
    "plan:E6:lineups": Settled("duplicada", _WHO_PLAYS, UNREPORTED),
    "plan:totals_history": Settled("ya_respondida", "está hecho: el total de goles y «marcan los dos» se comparan cada semana con lo que dicen las casas"),
    "pattern:loss:CONTEXT_ERROR": Settled("metodo_de_antes", "sale de veinte picks perdidos del método de antes; hoy cada pick se mira otra vez con la alineación oficial"),
    "pattern:loss:MARKET_ERROR": Settled("metodo_de_antes", "sale de veinte picks perdidos del método de antes; hoy el precio de cada pick se compara con el de cierre"),
    "pattern:loss:EXECUTION_ERROR": Settled("metodo_de_antes", "sale de los picks perdidos del método de antes; hoy cada pick se mira otra vez antes del saque, con su precio"),
    "pattern:loss:MODEL_ERROR": Settled("ya_respondida", _CORRECTED),
    "ai:71a539422d83da91ae450592": Settled("ya_respondida", _CORRECTED),
    "ai:9aa9886d30470464f3632d8d": Settled("ya_respondida", _CORRECTED),
    "ai:2901db1713b784bf6b6ca5ae": Settled("duplicada", _WHO_PLAYS, UNREPORTED),
}
"""By ``dedup_key``. The test of the shots is ``docs/owner/IA_039_E4_TIROS_XG.md``; the price of the last hour, ``market.near_close_consensus``; the correction of every night,
``cal-logit2-v1``; the week beside the houses, ``scripts/ia_reader_lines_score.py --houses``."""


def plain(text: str) -> str:
    """Lower case, without accents, one space: what the rules read."""
    folded = unicodedata.normalize("NFKD", text.lower())
    return re.sub(r"\s+", " ", "".join(c for c in folded if not unicodedata.combining(c))).strip()


@dataclass(frozen=True, slots=True)
class Item:
    """A hypothesis as the rule reads it."""

    id: int
    title: str
    text: str
    status: str
    proposed_by: str
    target: str
    n_matches: int | None = None
    key: str | None = None
    finder: str | None = None
    seen: frozenset[int] = frozenset()
    """The records it cites, when it cites them one by one: two that repeat each other are counted once."""
    since: datetime | None = None
    reopened: bool = False
    """The owner took it out of the archive."""
    noted: tuple[str, str] | None = None
    """The destination and the reason the rule last wrote on it: what does not change is not written every night."""

    def words(self) -> str:
        return plain(f"{self.title} {self.text}")

    @property
    def of_before(self) -> bool:
        return self.finder in FINDERS_OF_BEFORE or (self.key or "").startswith(KEYS_OF_BEFORE)

    @property
    def his(self) -> bool:
        """The owner's own, or one he put back: the rule never moves it."""
        return self.proposed_by == "owner" or self.reopened


@dataclass(frozen=True, slots=True)
class Decision:
    id: int
    destination: Destination
    group: str
    direction: str
    reason: str
    rule: Rule | None = None
    merged_into: int | None = None
    sample: int | None = None
    """The matches behind it and the ones it was joined with."""


# ── the variable and the direction ──────────────────────────────────────────────────────────────────────────────────────────────────────────

_SIGNAL = re.compile(r"la senal '([a-z_]+)' anticipa perdidas")
_FILTER = re.compile(r"filtro de rechazo por ([a-z_]+)")
"""IA-373: «Evaluar un filtro de rechazo por market_against_strong …» asks for a signal as a filter, as ``_SIGNAL`` does - not to relax the
reviewer, which is what its word «rechazo» read as."""
_BLEND = re.compile(r"^([a-z_0-9]+) adds information to the close in ([a-z_]+): test a blend")
_LEAGUE = re.compile(r"^el modelo es (mejor|peor) que el mercado en (.+)$")
"""IA-670: each league is its own question. Six of them waited as «sin_clasificar»."""
_SHRINK: Final = r"sobre|infla|calibr|encog|contrac|sesgo|extrem|limit|por encima"

_RULES: Final[tuple[tuple[str, str, str], ...]] = (
    ("kickoff_changed", "usar_como_senal", r"kickoff_changed|cambios? de hora(rio)?|cambio de hora del partido"),
    ("price_move_against", "usar_como_feature",
     r"movimiento (del? )?precio.*(feature|senal|caracteristica)|(feature|senal|caracteristica).*movimiento (del? )?precio"
     r"|(price|line) movement.*(feature|signal)"),
    ("unreported_absences", "usar_como_feature", r"ausencias? no reportadas?|alertas? de ausencia no reportada"),
    ("correlated_lines", "tratar_como_una_sola", r"lineas? (ah|ah/dc) correlacionadas|ah/dc correlacionadas"),
    ("reviewer_too_lenient", "endurecer_el_revisor", r"revisor.*(aprueb|approve|sobreconfiad|falla)|(aprueba|approve) .*sin senales"),
    ("reviewer_too_strict", "relajar_el_revisor", r"revisor|rechaz|reject|downgrade|degrada|penalizacion"),
    ("p_model_draw", "encoger_hacia_el_mercado", rf"empate.*({_SHRINK})|({_SHRINK}).*empate|empates"),
    ("p_model_lines_under_ah", "encoger_hacia_el_mercado", rf"(under|asian|asiatic|\bah\b|handicap|btts no|over/under|\bou\b).*({_SHRINK})|({_SHRINK}).*(under|asian|\bah\b|handicap)"),
    ("p_model_high_odds", "encoger_hacia_el_mercado", r"cuotas? (altas?|largas?)|cuota alta|>=3|≥3"),
    ("p_model_divergence", "encoger_hacia_el_mercado", r"divergencia|discrepancia|p_model/p_close"),
)

_NOT_CHECKABLE: Final = re.compile(r"clima|lluvia|meteorolog|estado del campo|cesped|terreno de juego")
_OUT_OF_SCOPE: Final = re.compile(r"(bajar|rebajar|relajar|reducir) (el )?umbral|umbral a la baja|aplicar (directamente|sin experimento)|sin experimento")


def classify(item: Item) -> tuple[str, str]:
    """The variable and the direction a hypothesis is about, or (``sin_clasificar``, ``?``) when no rule reads it.

    IA-373: the TITLE is read first, by every rule, and the text only when no rule reads the title. Until 13-dic-2026 each rule read the
    title or the text in turn, so a rule early in the list that met a word in the text beat the rule the title is about: of the 26
    «duplicadas» of the triage of that day, 5 were merged into a hypothesis that says the opposite or speaks of another variable -
    «Sobreconfianza del modelo en selecciones contrarias al mercado (cuotas largas, AH y Under)» and «Encoger p_model en cuotas largas … hacia
    el mercado» into «relajar el revisor» (their texts say «penalización», «rechazo»), «Usar el movimiento de precio contra el modelo como
    feature» into the unreported absences."""
    words = item.words()
    title = plain(item.title)
    if m := _SIGNAL.search(title) or _FILTER.search(title):
        return f"signal:{m.group(1)}", "exigir_como_filtro"
    if m := _BLEND.search(title):
        return f"blend:{m.group(1)}:{m.group(2)}", "mezclar_con_el_cierre"
    if m := _LEAGUE.search(title):
        return f"model_in_league:{m.group(2)}", m.group(1)
    for text in (title, words):
        for key, direction, pattern in _RULES:
            if re.search(pattern, text):
                return key, direction
    return UNCLASSIFIED, "?"


# ── the rule ──────────────────────────────────────────────────────────────────────────────────

def _rank(item: Item) -> tuple[int, int]:
    """Best evidenced first (most matches), then the oldest."""
    return (-(item.n_matches or 0), item.id)


def joined(members: Sequence[Item]) -> int:
    """The matches behind some hypotheses that say the same: the ones cited one by one are counted once, however many of them cite it."""
    cited = frozenset[int]().union(*(m.seen for m in members)) if members else frozenset[int]()
    return len(cited) + sum(m.n_matches or 0 for m in members if not m.seen)


WHERE_IT_IS: Final[Mapping[str, str]] = {
    cycle_state.PROPOSED: "que la representa", cycle_state.INVESTIGATING: "que está en investigación", cycle_state.ACCEPTED: "que está aceptada y espera su prueba",
    cycle_state.RUNNING: "que está en prueba", cycle_state.SHADOW: "que está en prueba", cycle_state.DONE: "que ya tiene su resultado",
}


def _alone(it: Item, members: Sequence[Item], key: str, direction: str, at: datetime) -> Decision:
    """What becomes of the one that stands for its group."""
    sample = joined(members)
    many = f", contando las {len(members)} que dicen lo mismo," if len(members) > 1 else ""

    def put(destination: Destination, reason: str, rule: Rule | None = None) -> Decision:
        return Decision(it.id, destination, key, direction, reason, rule, sample=sample)

    words = it.words()
    if sample < MIN_MATCHES:
        also = " Además es del método de antes." if it.of_before else ""
        return put("archive", f"tiene {sample} casos detrás{many} y la regla pide {MIN_MATCHES} partidos: con menos no se distingue del azar.{also}", "sin_muestra")
    if it.of_before:
        return put("archive", "habla de los picks, del revisor o de las señales del método de antes, que ya no decide nada", "metodo_de_antes")
    if (cover := next((why for begins, why in ANSWERED.items() if key.startswith(begins)), None)) is not None:
        return put("archive", f"ya está respondida: {cover}", "ya_respondida")
    if _NOT_CHECKABLE.search(words):
        return put("archive", "pide un dato que no existe y no se va a adquirir (clima o estado del campo)", "no_comprobable")
    if _OUT_OF_SCOPE.search(words):
        return put("archive", "propone bajar un umbral o tocar una probabilidad sin experimento", "fuera_de_alcance")
    if (protocol := exp_protocol.protocol_for(it.key)) is not None:
        return put("experiment", f"su prueba está escrita y registrada antes de mirar los datos ({protocol}): corre sola el día que llega su muestra")
    if it.since is None or at - it.since <= WAITS:
        until = local_day(at if it.since is None else it.since) + WAITS
        return put("keep", f"tiene muestra y le falta su prueba, escrita antes de mirar los datos; si no la tiene el {until:%d/%m/%Y}, se archiva")
    return put("archive", f"lleva más de {WAITS.days} días sin que se escriba su prueba", "sin_prueba")


def propose(items: Iterable[Item], *, at: datetime) -> list[Decision]:
    """What the rule does with every hypothesis that waits, with its reason. The ones being tested are read too: a new one that says the same is merged into it."""
    read_ = sorted(items, key=lambda i: i.id)
    out: dict[int, Decision] = {}
    groups: dict[tuple[str, str], list[Item]] = defaultdict(list)
    tested: dict[tuple[str, str], Item] = {}
    for it in read_:
        key, direction = classify(it)
        if key == UNCLASSIFIED:
            key = f"{UNCLASSIFIED}:{it.id}"  # nothing is merged by guess
        if it.status != cycle_state.PROPOSED:
            if it.status in cycle_state.OPEN:
                tested.setdefault((key, direction), it)
        elif it.his:
            whose = "la sacó usted del archivo" if it.reopened else "la abrió usted"
            out[it.id] = Decision(it.id, "keep", key, direction, f"{whose}: la regla no la mueve", sample=joined([it]))
        else:
            groups[(key, direction)].append(it)
    for (key, direction), members in groups.items():
        members.sort(key=_rank)
        ahead = tested.get((key, direction))
        first, rest = (ahead, members) if ahead is not None else (members[0], members[1:])
        if ahead is None:
            out[first.id] = _alone(first, members, key, direction, at)
        for other in rest:
            out[other.id] = Decision(other.id, "archive", key, direction,
                                     f"dice lo mismo que la número {first.id}, {WHERE_IT_IS[first.status]}: se juntan y se guarda la evidencia de las dos",
                                     "duplicada", merged_into=first.id, sample=joined([other]))
    return [out[i] for i in sorted(out)]


def summary(decisions: Sequence[Decision]) -> dict[str, Any]:
    """The counts the owner decides on: by destination, by rule, and one row per group."""
    by_destination = {d: sum(1 for x in decisions if x.destination == d) for d in DESTINATIONS}
    by_rule = {r: sum(1 for x in decisions if x.rule == r) for r in RULES}
    groups: dict[tuple[str, str], list[Decision]] = defaultdict(list)
    for d in decisions:
        groups[(d.group, d.direction)].append(d)
    rows = [{"group": g, "direction": s, "n": len(ds), "representative": next((d.id for d in ds if d.destination != "archive"), None),
             "destinations": sorted({d.destination for d in ds})} for (g, s), ds in sorted(groups.items(), key=lambda kv: (-len(kv[1]), kv[0]))]
    return {"version": VERSION, "total": len(decisions), "by_destination": by_destination, "by_rule": by_rule, "groups": rows}


def lines(decisions: Sequence[Decision], items: Mapping[int, Item] | None = None) -> list[str]:
    s = summary(decisions)
    out = [f"Clasificación de hipótesis por regla ({VERSION}): {s['total']} en espera", "  destino: " + ", ".join(f"{k} {v}" for k, v in s["by_destination"].items()),
           "  reglas de archivo: " + ", ".join(f"{k} {v}" for k, v in s["by_rule"].items()), "Grupos (variable, sentido, cuántas):"]
    for g in s["groups"]:
        out.append(f"  {g['n']:>3}  {g['group']} · {g['direction']}  → {'/'.join(g['destinations'])}" + (f"  (representante #{g['representative']})" if g["representative"] else ""))
    if items:
        out.append("Una por una:")
        for d in decisions:
            title = items[d.id].title[:80] if d.id in items else ""
            out.append(f"  #{d.id:<4} {d.destination:<10} {d.rule or '-':<16} {title} — {d.reason}")
    return out


# ── reading and applying ────────────────────────────────────────────────────────────────────────────────────────────────────────────────────

READ_SQL: Final = """
SELECT h.id, h.title, COALESCE(h.hypothesis, '') || ' ' || COALESCE(h.rationale, ''), h.status, h.proposed_by, h.target, h.dedup_key, h.created_at,
       h.evidence->>'pattern_version', COALESCE(h.evidence->>'n_matches', h.evidence->>'played'), h.evidence->'memory_refs',
       EXISTS (SELECT 1 FROM jsonb_array_elements(h.stage_history) e WHERE e->>'from' = 'ARCHIVED'),
       (SELECT s.step FROM jsonb_array_elements(h.stage_history) WITH ORDINALITY AS s(step, n) WHERE s.step ? 'triage' ORDER BY s.n DESC LIMIT 1)
  FROM analytics.research_hypotheses h WHERE h.status = ANY(%(open)s) ORDER BY h.id
"""


def _count(value: Any) -> int | None:
    try:
        return None if value is None else int(float(value))
    except (TypeError, ValueError):
        return None


def read(conn: psycopg.Connection[Any]) -> list[Item]:
    """Every hypothesis alive, as the rule reads it: the ones that wait, and the ones being tested that a new one may repeat."""
    out: list[Item] = []
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute(READ_SQL, {"open": sorted(cycle_state.OPEN)})
        for r in cur.fetchall():
            refs = r[10] if isinstance(r[10], list) else []
            last = (r[12] or {}).get("triage") or {}
            noted = (str(last.get("destination")), str((r[12] or {}).get("note"))) if last.get("version") == VERSION else None
            out.append(Item(int(r[0]), str(r[1]), str(r[2]), str(r[3]), str(r[4]), str(r[5]), _count(r[9]), r[6], r[8],
                            frozenset(int(x) for x in refs if isinstance(x, int)), r[7], bool(r[11]), noted))
    return out


def untriaged(conn: psycopg.Connection[Any]) -> int:
    """How many proposed hypotheses carry no triage in their history: the plan's permanent threshold is ``UNTRIAGED_LIMIT``."""
    with conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM analytics.research_hypotheses h WHERE h.status = 'PROPOSED' AND NOT EXISTS ("
                    "SELECT 1 FROM jsonb_array_elements(h.stage_history) e WHERE e ? 'triage')")
        row = cur.fetchone()
    return 0 if row is None else int(row[0])


def _note(reason: str) -> str:
    return f"Por la regla que usted aprobó el {APPROVED_ON:%d/%m/%Y}: {reason}"[:500]


def apply(conn: psycopg.Connection[Any], items: Sequence[Item], decisions: Sequence[Decision], *, at: datetime) -> dict[str, Any]:
    """Write what the rule says, in one transaction, each move through ``cycle_state.check`` as the RULE's. One that is no longer waiting when it is written - the owner decided
    on it a moment before - is left as he left it. Returns the counts by destination and by rule of archive."""
    done: dict[str, int] = dict.fromkeys(DESTINATIONS, 0)
    by_rule: dict[str, int] = {}
    known = {i.id: i.noted for i in items}
    with conn.transaction(), conn.cursor(row_factory=tuple_row) as cur:
        for d in decisions:
            cur.execute("SELECT status FROM analytics.research_hypotheses WHERE id = %s FOR UPDATE", (d.id,))
            row = cur.fetchone()
            if row is None or row[0] != cycle_state.PROPOSED:
                continue
            target = {"experiment": cycle_state.ACCEPTED, "archive": cycle_state.ARCHIVED, "keep": cycle_state.PROPOSED}[d.destination]
            note = _note(d.reason)
            entry = {"from": cycle_state.PROPOSED, "to": target, "at": at.isoformat(), "by": "rule", "note": note,
                     "triage": {"version": VERSION, "destination": d.destination, "group": d.group, "direction": d.direction, "rule": d.rule,
                                "merged_into": d.merged_into, "sample": d.sample}}
            done[d.destination] += 1
            if d.destination == "keep":
                if known.get(d.id) != (d.destination, note):
                    cur.execute("UPDATE analytics.research_hypotheses SET stage_history = stage_history || %s::jsonb WHERE id = %s", (Jsonb([entry]), d.id))
                continue
            cycle_state.check(cycle_state.PROPOSED, target, by="rule")
            if d.rule is not None:
                by_rule[d.rule] = by_rule.get(d.rule, 0) + 1
            cur.execute("UPDATE analytics.research_hypotheses SET status = %s, decided_at = %s, decided_by = NULL, decision_note = %s, "
                        "stage_history = stage_history || %s::jsonb WHERE id = %s", (target, at, note, Jsonb([entry]), d.id))
    return {**done, "by_rule": by_rule}


SETTLED_SQL: Final = """
SELECT h.id, h.status, h.dedup_key FROM analytics.research_hypotheses h
 WHERE h.dedup_key = ANY(%(keys)s) AND h.status = ANY(%(open)s) AND cardinality(h.experiment_ids) = 0
   AND NOT EXISTS (SELECT 1 FROM jsonb_array_elements(h.stage_history) e WHERE e->>'from' = 'ARCHIVED')
 ORDER BY h.id FOR UPDATE
"""
"""The ones of the list still open. One the owner has taken out of the archive since is his."""


def settle(conn: psycopg.Connection[Any], *, at: datetime) -> list[int]:
    """Put away the ones of the list the owner signed, each with what answered it. The second time there is nothing left to do. Returns the ones put away."""
    done: list[int] = []
    with conn.transaction(), conn.cursor(row_factory=tuple_row) as cur:
        cur.execute(SETTLED_SQL, {"keys": sorted(SETTLED), "open": sorted(cycle_state.OPEN)})
        found = [(int(i), str(status), str(key)) for i, status, key in cur.fetchall()]
        cur.execute("SELECT id FROM analytics.research_hypotheses WHERE dedup_key = %s", (UNREPORTED,))
        alive = cur.fetchone()
        for hypothesis, status, key in found:
            why = SETTLED[key]
            if why.into is not None and alive is None:
                continue  # the one it says the same as is not here: there is nothing to join it to
            into = None if why.into is None or alive is None else int(alive[0])
            cycle_state.check(status, cycle_state.ARCHIVED, by="owner")
            note = f"Con su sí del {SETTLED_ON:%d/%m/%Y}: {why.reason.format(id=into)}"[:500]
            entry = {"from": status, "to": cycle_state.ARCHIVED, "at": at.isoformat(), "by": "owner", "note": note,
                     "triage": {"version": VERSION, "destination": "archive", "group": key, "direction": "?", "rule": why.rule, "merged_into": into, "sample": None}}
            cur.execute("UPDATE analytics.research_hypotheses SET status = %s, decided_at = %s, decision_note = %s, stage_history = stage_history || %s::jsonb WHERE id = %s",
                        (cycle_state.ARCHIVED, at, note, Jsonb([entry]), hypothesis))
            done.append(hypothesis)
    return done


SAID: Final[Mapping[str, str]] = {"exito": "que sí", "abandono": "que no", "insuficiente": "que no alcanza para decidir"}
IN_TEST: Final = (cycle_state.ACCEPTED, cycle_state.RUNNING, cycle_state.SHADOW)
SIGNAL: Final = "pattern:signal:"


def judged(conn: psycopg.Connection[Any], *, at: datetime) -> list[int]:
    """The hypotheses whose test has said its word: each passes to DONE with the verdict, and one about a signal with the figures of its own. The tests of ``exp_protocol.TESTS``
    look once at their whole sample, so «not enough to decide» is their last word too; a look that found the sample short computed nothing and is not one."""
    done: list[int] = []
    for experiment, keys in exp_protocol.TESTS.items():
        last = next(iter(verdicts.history(conn, experiment)), None)
        if last is None or (last.verdict == "insuficiente" and last.population.get("looked") is not True):
            continue
        with conn.transaction(), conn.cursor(row_factory=tuple_row) as cur:
            cur.execute("SELECT id, dedup_key FROM analytics.research_hypotheses WHERE dedup_key = ANY(%s) AND status = ANY(%s) ORDER BY id FOR UPDATE", (list(keys), list(IN_TEST)))
            for hypothesis, key in cur.fetchall():
                outcome = {"experiment": experiment, "verdict_id": last.id, "verdict": last.verdict, "reason": last.reason, "n": last.n, "mean": last.mean, "low": last.low,
                           "high": last.high, "gate_passed": False}
                if str(key).startswith(SIGNAL):
                    outcome["signal"] = (last.population.get("signals") or {}).get(str(key).removeprefix(SIGNAL))
                evolution.advance(conn, int(hypothesis), stage=cycle_state.DONE, at=at, outcome=outcome, note=f"Su prueba ya se hizo y dice {SAID[last.verdict]}: {last.reason}"[:500])
                done.append(int(hypothesis))
    return done


def run(conn: psycopg.Connection[Any], *, at: datetime) -> dict[str, Any]:
    """The step of the night: what its test has judged, the list he signed, and the rule over what waits now."""
    answered, settled = judged(conn, at=at), settle(conn, at=at)
    items = read(conn)
    return {**apply(conn, items, propose(items, at=at), at=at), "judged": len(answered), "settled": len(settled)}


def reopen(conn: psycopg.Connection[Any], hypothesis_id: int, *, user_id: int, note: str, at: datetime) -> None:
    """The owner takes one out of the archive: it waits again, and the rule does not move it any more."""
    cycle_state.check(cycle_state.ARCHIVED, cycle_state.PROPOSED, by="owner")
    entry = {"from": cycle_state.ARCHIVED, "to": cycle_state.PROPOSED, "at": at.isoformat(), "by": user_id, "note": note[:500]}
    with conn.cursor() as cur:
        cur.execute("UPDATE analytics.research_hypotheses SET status = %s, decided_at = NULL, decided_by = NULL, decision_note = NULL, "
                    "stage_history = stage_history || %s::jsonb WHERE id = %s AND status = %s", (cycle_state.PROPOSED, Jsonb([entry]), hypothesis_id, cycle_state.ARCHIVED))
        if cur.rowcount != 1:
            raise cycle_state.TransitionRefusedError(f"la hipótesis {hypothesis_id} no está en el archivo")


__all__ = [
    "APPROVED_ON",
    "DESTINATIONS",
    "MIN_MATCHES",
    "RULES",
    "SETTLED",
    "SETTLED_ON",
    "UNCLASSIFIED",
    "UNTRIAGED_LIMIT",
    "VERSION",
    "WAITS",
    "Decision",
    "Item",
    "Settled",
    "apply",
    "classify",
    "joined",
    "judged",
    "lines",
    "plain",
    "propose",
    "read",
    "reopen",
    "run",
    "settle",
    "summary",
    "untriaged",
]
