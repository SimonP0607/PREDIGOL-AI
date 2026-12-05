"""The EXPLANATION of a pick or of a parlay's leg, in six parts, written only from facts (plan RP-7.1/7.2/10, finding of the captures of
1-Dec-2026; ``pick-explanation-v1``).

The owner's brief: say WHY a selection was considered - the facts that back it, the facts that contradict it, the price and what is
uncertain - never only WHAT was chosen, and never a reason made up after the choice. This module is the pure part:

    A  seleccion     the selection in plain language (the quick reading's own wording)
    B  fundamento    the statistical facts the plan of six questions observes in its favour (at most ``MAX_FACTS``), each with its sample
    C  en_contra     the contrary fact of most weight the plan holds, and the CONFLICTS between what was decided and what the evidence says:
                     the pick's figure against the single figure, the models that disagree, a review that downgraded it, inputs that were
                     old when it was chosen
    D  cuota         the odds taken, the market's fair probability (only with ``MIN_HOUSES`` houses), the calibrated probability and the
                     difference in points - with the sentence that a difference is not proof of value
    E  limites       whether it is a selection of evaluation and why, how far the web was searched, the smallest sample behind a fact,
                     the level of evidence
    F  auditoria     what happened to the record - kick-off changes, the reviews in order, when it was chosen and with which data - apart
                     from the sporting argument: an audit fact is never a reason

It chooses no pick, changes no figure and calls no model: no free text exists here, so nothing is invented. The same inputs give the same
explanation. ``verdict`` says whether the selection CAN be explained: ``sin_respaldo`` when the plan holds no fact in its favour (the text
then says there is none: a justification is not fabricated and a pick that cannot be explained is a candidate to abstain), ``en_conflicto``
when something above contradicts the decision, ``explicable`` otherwise.

Everything about the moment is as of the pick's decision: the plan is built with the data known then (``fbi.chronicle.plan_v2_inputs``), the
reviews are the ones before kick-off and the audit is shown as it was, never rewritten with what the match turned out to be.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Final

from fbi.chronicle import plan_v2, quick_reading
from fbi.picks.why import WHY_VERSION, why_short_of

VERSION: Final = "pick-explanation-v2"
"""v2 (IA-286): the plan relates double chance, Asian handicaps and totals off the counted lines (``plan_v2.relation_of``)."""
LANGS: Final = ("es", "en")
PARTS: Final = ("seleccion", "fundamento", "en_contra", "cuota", "limites", "auditoria")
MAX_FACTS: Final = 3
MIN_HOUSES: Final = plan_v2.MIN_BOOKS
"""Houses a market reference needs: fewer than three are not called a consensus."""
DISAGREE: Final = 0.05
"""Probability points from which two figures for the same selection are said to disagree."""
STALE: Final = timedelta(hours=24)
"""Data older than this when the pick was chosen are said to be old."""
DOWNGRADES: Final = frozenset({"DOWNGRADE", "REJECT"})

EXPLICABLE: Final = "explicable"
EN_CONFLICTO: Final = "en_conflicto"
SIN_RESPALDO: Final = "sin_respaldo"
VERDICTS: Final = (EXPLICABLE, EN_CONFLICTO, SIN_RESPALDO)

ES, EN = 0, 1


@dataclass(frozen=True, slots=True)
class PickIn:
    """The pick as it was stored when it was chosen. Nothing here is read after the match."""

    pick_id: int
    fixture_id: int
    market: str
    selection: str
    line: float
    odds: float
    decided_at: datetime
    data_cutoff: datetime | None
    p_calibrated: float | None
    p_fair: float | None
    """The market's fair probability the pick was compared with."""
    houses: int | None
    """Houses behind that consensus when the pick was chosen (None: not recorded)."""
    mode: str
    qualified: bool
    reasons: tuple[str, ...] = ()
    """Why a selection of evaluation did not qualify, as the pick stored it."""


@dataclass(frozen=True, slots=True)
class ReviewIn:
    engine: str
    decision: str
    reviewed_at: datetime
    reason: str | None = None


@dataclass(frozen=True, slots=True)
class SiblingIn:
    """The same selection as another model version of the same moment gave it."""

    model_version_id: int
    p: float
    data_cutoff: datetime | None


@dataclass(frozen=True, slots=True)
class Statement:
    code: str
    params: Mapping[str, Any]
    es: str
    en: str
    facts: tuple[str, ...] = ()
    """The plan's item ids this statement names (``F:`` for the figure, ``P:`` for the price): what it stands on."""

    def as_json(self) -> dict[str, Any]:
        return {"code": self.code, "params": dict(self.params), "es": self.es, "en": self.en, "facts": list(self.facts)}


@dataclass(frozen=True, slots=True)
class Part:
    code: str
    statements: tuple[Statement, ...]

    def as_json(self) -> dict[str, Any]:
        return {"code": self.code, "statements": [s.as_json() for s in self.statements]}


@dataclass(frozen=True, slots=True)
class Explanation:
    pick_id: int
    fixture_id: int
    verdict: str
    parts: tuple[Part, ...]
    plan_hash: str
    conflicts: tuple[str, ...] = field(default=())
    version: str = VERSION

    def part(self, code: str) -> Part:
        return next(p for p in self.parts if p.code == code)

    def codes(self, part: str) -> tuple[str, ...]:
        return tuple(s.code for s in self.part(part).statements)

    @property
    def may_explain(self) -> bool:
        """False when nothing backs the selection: the explanation says so and the pick is not justified with filler."""
        return self.verdict != SIN_RESPALDO

    def as_json(self) -> dict[str, Any]:
        parts = [p.as_json() for p in self.parts]
        return {"version": self.version, "pick_id": self.pick_id, "fixture_id": self.fixture_id, "verdict": self.verdict,
                "conflicts": list(self.conflicts), "plan_hash": self.plan_hash, "parts": parts,
                "why_short": why_short_of({"parts": parts})}


# ── numbers, as they are written ─────────────────────────────────────────────────────────────────────────────

def points(p: float) -> int:
    """A probability in whole percentage points, rounded half up (the same rule everywhere a figure is written)."""
    return int(Decimal(str(round(p * 100, 6))).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def _odds(value: float) -> str:
    return f"{Decimal(str(value)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP):.2f}"


def _comma(text: str) -> str:
    return text.replace(".", ",")


def _stamp(moment: datetime) -> str:
    return moment.strftime("%Y-%m-%d %H:%M UTC")


# ── the six parts ────────────────────────────────────────────────────────────────────────────────────────────

def _selection(plan: plan_v2.Plan) -> Part:
    es, en = (quick_reading.selection_text(plan, lang) for lang in LANGS)
    return Part(PARTS[0], (Statement("seleccion", {"name_es": es, "name_en": en}, f"Selección: {es}.", f"Selection: {en}."),))


FACT_KEYS: Final = ("key", "team", "hits", "n", "line", "scope", "context", "league_pct", "direction")
"""IA-277 (second audit, C-01): what a statistical fact carries into the explanation so that a reader's sentence can be written from it -
who (the chosen side or the rival), what, how often, against its league - instead of a bare «X perdió 5 de 7»."""


def fact_params(item: plan_v2.Item, plan: plan_v2.Plan) -> dict[str, Any]:
    """The item's own figures, its side and whose it is for the selection: ``chosen`` (the side the selection backs), ``rival`` or None."""
    out: dict[str, Any] = {k: item.params[k] for k in FACT_KEYS if item.params.get(k) is not None}
    out["side"] = item.side
    focus = plan.focus
    backed = None if focus is None else BACKS.get((focus.market, focus.selection))
    out["subject"] = None if backed is None or item.side not in ("home", "away") else ("chosen" if item.side == backed else "rival")
    if item.relation is not None:
        out["relation"] = item.relation
    return out


BACKS: Final = {("1X2", "Home"): "home", ("1X2", "Away"): "away", ("DC", "1X"): "home", ("DC", "X2"): "away", ("AH", "Home"): "home",
                ("AH", "Away"): "away"}
"""The side a selection backs (None: a draw, «12», goals, both teams to score)."""


def _fundamento(plan: plan_v2.Plan) -> tuple[Part, int | None]:
    told = plan.quick(plan_v2.QUESTIONS[0])[:MAX_FACTS]
    if not told:
        return Part(PARTS[1], (Statement(
            "sin_respaldo", {}, "Ningún dato estadístico de los dos equipos respalda esta selección: no se inventa una razón.",
            "No statistic of the two teams backs this selection: no reason is made up."),)), None
    out = tuple(Statement("hecho_a_favor", {"id": i.id, "kind": i.kind, "sample": i.sample, **fact_params(i, plan)},
                          quick_reading.fact_text(i, "es") + ".", quick_reading.fact_text(i, "en") + ".", (i.id,)) for i in told)
    samples = [i.sample for i in told if i.sample is not None]
    return Part(PARTS[1], out), (min(samples) if samples else None)


def _conflicts(pick: PickIn, plan: plan_v2.Plan, reviews: Sequence[ReviewIn], siblings: Sequence[SiblingIn],
               kickoff: datetime | None) -> list[Statement]:
    out: list[Statement] = []
    focus = plan.focus
    if pick.p_calibrated is not None and focus is not None and focus.stated and focus.p is not None \
            and abs(pick.p_calibrated - focus.p) >= DISAGREE:
        a, b = points(pick.p_calibrated), points(focus.p)
        out.append(Statement(
            "cifra_distinta", {"pick": a, "single": b},
            f"La cifra con que se eligió la selección ({a} %) y la cifra única del partido ({b} %) difieren en {abs(a - b)} puntos.",
            f"The figure the selection was chosen with ({a} %) and the match's single figure ({b} %) differ by {abs(a - b)} points.", (f"F:{focus.reading_id}",)))
    figures = [s.p for s in siblings] + ([] if pick.p_calibrated is None else [pick.p_calibrated])
    if len(figures) >= 2 and max(figures) - min(figures) >= DISAGREE:
        lo, hi = points(min(figures)), points(max(figures))
        old = [s for s in siblings if s.data_cutoff is not None and pick.decided_at - s.data_cutoff > STALE]
        out.append(Statement(
            "modelos_en_desacuerdo", {"low": lo, "high": hi, "models": len(figures), "old": len(old)},
            f"{len(figures)} versiones del modelo dan entre {lo} % y {hi} % a esta selección"
            + (f"; {len(old)} con datos de más de un día." if old else "."),
            f"{len(figures)} model versions give between {lo} % and {hi} % to this selection"
            + (f"; {len(old)} with data more than a day old." if old else ".")))
    before = [r for r in reviews if kickoff is None or r.reviewed_at < kickoff]
    seen: dict[tuple[str, str, str | None], int] = {}
    for r in sorted(before, key=lambda x: x.reviewed_at):
        if r.decision in DOWNGRADES:
            seen[(r.engine, r.decision, r.reason)] = seen.get((r.engine, r.decision, r.reason), 0) + 1
    for (engine, decision, reason), times in seen.items():
        again_es = f" (la misma revisión, {times} veces)" if times > 1 else ""
        again_en = f" (the same review, {times} times)" if times > 1 else ""
        out.append(Statement(
            "revision_la_rebaja", {"engine": engine, "decision": decision, "times": times},
            f"Una revisión ({engine}) la rebajó antes del partido" + (f": {reason}" if reason else ".") + again_es,
            f"A review ({engine}) downgraded it before the match" + (f": {reason}" if reason else ".") + again_en))
    if pick.data_cutoff is not None and pick.decided_at - pick.data_cutoff > STALE:
        hours = int((pick.decided_at - pick.data_cutoff).total_seconds() // 3600)
        out.append(Statement(
            "datos_viejos", {"hours": hours},
            f"Los datos de la selección eran de {hours} horas antes de elegirla.", f"The selection's data were {hours} hours old when it was chosen."))
    return out


def _en_contra(plan: plan_v2.Plan, conflicts: Sequence[Statement]) -> Part:
    answer = plan.answer(plan_v2.QUESTIONS[3])
    contrary = plan.by_id().get(str(answer.block.get("contrary")))
    out: list[Statement] = []
    if contrary is not None:
        out.append(Statement("hecho_en_contra", {"id": contrary.id, "kind": contrary.kind, "sample": contrary.sample,
                                                 **fact_params(contrary, plan)},
                             quick_reading.fact_text(contrary, "es") + ".", quick_reading.fact_text(contrary, "en") + ".", (contrary.id,)))
    out.extend(conflicts)
    if not out:
        out.append(Statement("sin_dato_en_contra", {}, "Ningún dato de los dos equipos va en contra de la selección.",
                             "No datum of the two teams goes against the selection."))
    return Part(PARTS[2], tuple(out))


def _cuota(pick: PickIn) -> Part:
    taken = _odds(pick.odds)
    implied = 1 / pick.odds if pick.odds > 0 else None
    stated = Statement("cuota_tomada", {"odds": pick.odds}, f"Cuota al elegirla: {_comma(taken)}.", f"Odds when chosen: {taken}.")
    houses = pick.houses
    if pick.p_fair is None or houses is None or houses < MIN_HOUSES:
        n = "sin dato" if houses is None else str(houses)
        return Part(PARTS[3], (stated, Statement(
            "referencia_insuficiente", {"houses": houses},
            f"No hay referencia de mercado suficiente ({n} casas; hacen falta {MIN_HOUSES}): no se compara con el mercado.",
            f"There is no sufficient market reference ({n} houses; {MIN_HOUSES} are needed): it is not compared with the market.")))
    fair = points(pick.p_fair)
    out = [stated]
    if implied is not None:
        out.append(Statement("probabilidad_implicita", {"implied": round(implied, 4)}, f"La cuota implica {points(implied)} %.",
                             f"The odds imply {points(implied)} %."))
    out.append(Statement("mercado_justo", {"fair": fair, "houses": houses}, f"Probabilidad justa del mercado: {fair} % ({houses} casas).",
                         f"The market's fair probability: {fair} % ({houses} houses).", ("P:consenso_vigente",)))
    if pick.p_calibrated is None:
        out.append(Statement("sin_cifra_calibrada", {}, "Sin cifra calibrada propia: no hay diferencia que comparar.",
                             "No calibrated figure of our own: there is no difference to compare."))
    else:
        mine = points(pick.p_calibrated)
        out.append(Statement(
            "diferencia", {"mine": mine, "fair": fair, "points": mine - fair},
            f"Cifra calibrada: {mine} %; diferencia con el mercado: {mine - fair:+d} puntos. Una diferencia no prueba por sí sola que la cuota esté mal puesta.",
            f"Calibrated figure: {mine} %; difference from the market: {mine - fair:+d} points. A difference alone does not prove the odds are mistaken."))
    return Part(PARTS[3], tuple(out))


def _limites(pick: PickIn, plan: plan_v2.Plan, smallest: int | None) -> Part:
    out: list[Statement] = []
    if not pick.qualified or pick.mode != "published":
        why = "; ".join(pick.reasons) if pick.reasons else "sin motivo guardado"
        out.append(Statement("seleccion_de_evaluacion", {"mode": pick.mode, "reasons": list(pick.reasons)},
                             f"Es una selección de evaluación, no una recomendación ({why}).",
                             f"This is an evaluation selection, not a recommendation ({'; '.join(pick.reasons) or 'no reason stored'})."))
    k = quick_reading
    out.append(Statement("busqueda_web", {"coverage": plan.coverage}, k.COVERAGE[plan.coverage][ES].capitalize() + ".",
                         k.COVERAGE[plan.coverage][EN].capitalize() + "."))
    if smallest is not None:
        out.append(Statement("muestra_minima", {"sample": smallest}, f"El dato con menos partidos se apoya en {smallest}.",
                             f"The datum with the fewest matches rests on {smallest}."))
    level = k.LEVEL[plan.level]
    out.append(Statement("nivel_de_evidencia", {"level": plan.level}, f"Nivel de evidencia: {level[ES]}.", f"Level of evidence: {level[EN]}."))
    return Part(PARTS[4], tuple(out))


def _auditoria(pick: PickIn, reviews: Sequence[ReviewIn], kickoff_changes: int, kickoff: datetime | None) -> Part:
    out = [Statement("elegido", {"decided_at": pick.decided_at.isoformat(),
                                 "data_cutoff": None if pick.data_cutoff is None else pick.data_cutoff.isoformat()},
                     f"Elegido el {_stamp(pick.decided_at)}" + ("" if pick.data_cutoff is None else f" con datos hasta el {_stamp(pick.data_cutoff)}") + ".",
                     f"Chosen on {_stamp(pick.decided_at)}" + ("" if pick.data_cutoff is None else f" with data up to {_stamp(pick.data_cutoff)}") + ".")]
    if kickoff_changes:
        out.append(Statement("cambio_de_horario", {"changes": kickoff_changes},
                             f"La hora de inicio cambió {kickoff_changes} vez(veces) después de elegir la selección: es un dato de auditoría, no un argumento deportivo.",
                             f"The kick-off changed {kickoff_changes} time(s) after the selection: an audit fact, not a sporting argument."))
    for r in sorted(reviews, key=lambda x: x.reviewed_at):
        if kickoff is not None and r.reviewed_at >= kickoff:
            continue
        out.append(Statement("revision", {"engine": r.engine, "decision": r.decision, "at": r.reviewed_at.isoformat()},
                             f"Revisión {r.engine}: {r.decision} ({_stamp(r.reviewed_at)}).", f"Review {r.engine}: {r.decision} ({_stamp(r.reviewed_at)})."))
    return Part(PARTS[5], tuple(out))


def explain(pick: PickIn, plan: plan_v2.Plan, *, reviews: Sequence[ReviewIn] = (), siblings: Sequence[SiblingIn] = (),
            kickoff_changes: int = 0, kickoff: datetime | None = None) -> Explanation:
    """The six parts of the explanation of a pick. Pure: the same inputs give the same explanation."""
    fundamento, smallest = _fundamento(plan)
    conflicts = _conflicts(pick, plan, reviews, siblings, kickoff)
    parts = (_selection(plan), fundamento, _en_contra(plan, conflicts), _cuota(pick), _limites(pick, plan, smallest),
             _auditoria(pick, reviews, kickoff_changes, kickoff))
    if fundamento.statements[0].code == "sin_respaldo":
        verdict = SIN_RESPALDO
    elif conflicts:
        verdict = EN_CONFLICTO
    else:
        verdict = EXPLICABLE
    return Explanation(pick.pick_id, pick.fixture_id, verdict, parts, plan.hash, tuple(s.code for s in conflicts))


__all__ = [
    "DISAGREE",
    "DOWNGRADES",
    "EN_CONFLICTO",
    "EXPLICABLE",
    "MAX_FACTS",
    "MIN_HOUSES",
    "PARTS",
    "SIN_RESPALDO",
    "STALE",
    "VERDICTS",
    "VERSION",
    "WHY_VERSION",
    "Explanation",
    "Part",
    "PickIn",
    "ReviewIn",
    "SiblingIn",
    "Statement",
    "explain",
    "points",
    "why_short_of",
]
