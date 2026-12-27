"""C-14, the probabilities by market of a match (plan EA, pieces EA-002 and EA-201): the three marks, never mixed without a label.

For every market of the match with a price in force (the same markets, keys and selections as ``/matches/{id}/markets/catalog``) and
every selection and line:

* ``model`` ▮ - PrediGol's probability, sealed (``Probability``). The public projection carries it for a market the catalogue
  (IA-070) holds ``evaluable``, from the published forecast (``forecast-v1``), and since 1.5 for every line that was measured on its own
  against matches already played and passed (``reader_lines-v1``, IA-571, the owner's decision of 26-dec-2026: «quiero que cada cuota
  tenga su probabilidad…, siempre y cuando pase por todos los análisis y todas las correcciones»), whatever the state of its market: the
  state says whether the market can be offered, never whether a measured figure may be read. Any other selection says why it has none
  (D-EA-2, 18-nov-2026). A figure under half a point travels with ``pct`` 0 and one over 99.5 with ``pct`` 100: they are what hardly ever happens
  and what nearly always does, and are read «<1 %» and «>99 %», never «0 %» or «100 %» (IA-597: that saying is what was measured). The private
  projection adds ``model_shadow``: the figure of the model still in calibration, labelled.
* ``implied`` │ - the consensus without margin of the houses whose price is in force (the margin taken out of each house by Shin's method since
  1.5, IA-573 - a double chance, whose outcomes overlap, keeps the proportional share -, mean over houses), with how many houses and since when.
* ``history`` ● - how often the selection would have won in the last ``window`` matches of the home side at home and of the away side
  away (a market of one side: that side's only), counted with the settlement rule of IA-070, with its Wilson interval.

``parlay`` says whether Mi parlay accepts the selection and, if not, why. The per-team trends matrix travels with C-13 (the same
documents). Routes: ``GET /api/v1/matches/{fixture_id}/market-probs`` (404 while ``FBI_MARKET_PROBS`` is off) and its private
``GET /api/v1/admin/intelligence/matches/{fixture_id}/market-probs``.
"""

from __future__ import annotations

from typing import ClassVar, Literal

from pydantic import Field, model_validator

from fbi.api.contracts.intelligence.base import (
    IntelligenceContract,
    IntelligenceModel,
    ItemList,
    Missing,
    Probability,
    UtcDatetime,
    _absent,
    private,
)
from fbi.api.contracts.intelligence.stats_profile import Ref
from fbi.api.contracts.intelligence.vocab import FigureBase, MarketState

MEASURED_ORIGIN = "reader_lines-v1"
"""The ``origin`` of a figure whose own line passed its measurement (``fbi.market.reader_lines.VERSION``; a test holds the two equal)."""

ParlayReason = Literal["ok", "interruptor_apagado", "sin_regla", "no_ofrecer", "menos_de_3_casas", "linea_de_cuarto",
                       "empezado", "sin_cobertura", "precio_atipico"]
"""Why Mi parlay would not take a selection; ``ok`` when it would. ``precio_atipico`` (1.4, IA-230): the best price is more than 25 % above
its fair price, the check the server makes when the leg comes in (``fbi.userdata.records.validate_parlay``, ``outlier_price``) - before, the
mark said ``ok`` and the server refused the leg."""
HistoryWindow = Literal["u10_contexto"]


PriceReference = Literal["consenso_vigente"]
"""What the figure of ``implied`` is the reference of: the consensus of the houses whose price is in force now (not the closing one)."""


class Implied(IntelligenceModel):
    value: float = Field(ge=0, le=1)
    pct: int = Field(ge=0, le=100)
    books: int = Field(ge=1)
    as_of: UtcDatetime = Field(description="The newest price among the houses it averages.")
    method: Literal["proporcional_media_casas", "shin_media_casas"] = Field(
        default="shin_media_casas",
        description="How each house's margin is taken out before the mean: Shin's method since 1.5 (IA-573), which leaves more of it on what "
                    "hardly ever happens; the proportional share for a double chance and in answers of before.")
    reference: PriceReference | None = Field(
        default=None, exclude_if=_absent,
        description="1.3: which reference of the market this is (RP-10.1): the consensus in force now. The previous reference (about three hours "
                    "before the kick-off) and the real close are other names and never travel here.")
    fair_odds: float | None = Field(
        default=None, exclude_if=_absent, gt=1,
        description="1.3: the fair odds equivalent to ``value`` (one over it), the price without the houses' margin.")
    age_minutes: int | None = Field(
        default=None, exclude_if=_absent, ge=0,
        description="1.3: minutes between ``as_of`` and the moment the answer was built.")


class HistoryMark(IntelligenceModel):
    hits: int = Field(ge=0)
    n: int = Field(ge=1)
    pct: int = Field(ge=0, le=100)
    wilson_low: int = Field(ge=0, le=100)
    wilson_high: int = Field(ge=0, le=100)
    window: HistoryWindow
    rule_key: str = Field(min_length=1)

    @model_validator(mode="after")
    def _consistent(self) -> HistoryMark:
        if self.hits > self.n or not self.wilson_low <= self.pct <= self.wilson_high:
            raise ValueError("hits within n and pct inside its Wilson interval")
        return self


class ParlayFlag(IntelligenceModel):
    allowed: bool
    reason: ParlayReason

    @model_validator(mode="after")
    def _agree(self) -> ParlayFlag:
        if self.allowed != (self.reason == "ok"):
            raise ValueError("a selection is allowed exactly when its reason is ok")
        return self


class DistBin(IntelligenceModel):
    """One count of a total (``k``; the last one is «k or more»), its probability under the model."""

    k: int = Field(ge=0)
    or_more: bool
    p: float = Field(ge=0, le=1)


class SelectionMarks(IntelligenceModel):
    selection: str = Field(min_length=1)
    line: float
    best_odds: float = Field(gt=1)
    bookmaker: str = Field(min_length=1)
    model: Probability | Missing
    implied: Implied | Missing
    history: HistoryMark | Missing
    parlay: ParlayFlag
    best_implied: float | None = Field(
        default=None, exclude_if=_absent, gt=0, lt=1,
        description="1.3: the implied probability of ``best_odds`` (one over them), with the house's margin inside; not a fair probability.")
    price_age_minutes: int | None = Field(
        default=None, exclude_if=_absent, ge=0,
        description="1.3: minutes between the capture of ``best_odds`` and the moment the answer was built.")
    figure_base: FigureBase | None = Field(
        default=None, exclude_if=_absent,
        description="1.2: what the figure in ``model`` rests on (raw, calibrated_no_market or calibrated_with_market); absent when there is no "
                    "``model`` or the row was written before the label (RP-2.1).")


class SelectionMarksPrivate(SelectionMarks):
    model_shadow: Probability | Missing = private(description="The figure of the model still in calibration (family-v1 ...), "
                                                              "for the owner's evaluation only.")
    shadow_base: FigureBase | None = private(
        default=None, exclude_if=_absent,
        description="1.2: what the figure in ``model_shadow`` rests on, for the owner's evaluation only.")


class SettlementRule(IntelligenceModel):
    """With which convention PrediGol settles the market and whether the reader's own house may count differently (RP-10.4, RP-10.1)."""

    rule: str = Field(min_length=1, description="The rule's key, ``measure@vN``.")
    text_es: str = Field(min_length=1)
    text_en: str = Field(min_length=1)
    may_differ: bool
    differ_es: str | None = Field(default=None, exclude_if=_absent)
    differ_en: str | None = Field(default=None, exclude_if=_absent)


class MarketMarks(IntelligenceModel):
    key: str = Field(min_length=1, description="The market's stable key in the catalogue of prices: code.period.subject.")
    unit: str = Field(min_length=1, description="The catalogue's key (IA-070): 1X2, OU, CORNERS_OU, bet_<id>.")
    category: str = Field(min_length=1)
    kind: str = Field(min_length=1)
    period: str
    subject: str
    state: MarketState
    state_reason: str = Field(min_length=1)
    rule_key: str | Missing
    model_origin: str | Missing = Field(description="What would compute the model's figure: forecast-v1, family-v1 ... Each figure of ``model`` "
                                                    "says its own (``origin``): a market can carry the forecast's and the measured lines'.")
    distribution: list[DistBin] | Missing = Field(description="The model's distribution of the total, when it gives one and the "
                                                              "figure is published.")
    selections: list[SelectionMarks] = Field(min_length=1)
    settlement: SettlementRule | None = Field(
        default=None, exclude_if=_absent,
        description="1.3: the settlement rule of the market in the reader's words, and where the houses may count differently (RP-10.4).")

    @model_validator(mode="after")
    def _model_only_when_evaluable_or_measured(self) -> MarketMarks:
        if self.state != "evaluable" and any(isinstance(s.model, Probability) and s.model.origin != MEASURED_ORIGIN for s in self.selections):
            raise ValueError(f"{self.unit} is {self.state}: no model figure reaches a reader but the one of a measured line")
        return self


class MarketMarksPrivate(MarketMarks):
    selections: list[SelectionMarksPrivate] = Field(min_length=1)  # type: ignore[assignment]
    distribution_shadow: list[DistBin] | Missing = private(description="The distribution of the model in calibration.")


WhoPlaysBasis = Literal["alineaciones_oficiales", "bajas_conocidas"]
"""How it is known who plays: the two official line-ups of the match, or, before them, the men reported out."""


class WhoPlays(IntelligenceModel):
    """What the figures of the corners, the cards and the shots know of who plays this match (IA-578)."""

    basis: WhoPlaysBasis
    as_of: UtcDatetime = Field(description="When those figures were last computed with it.")


class MarketProbs(IntelligenceContract):
    CONTRACT_ID: ClassVar[str] = "C-14"
    CONTRACT_VERSION: ClassVar[str] = "1.6.0"

    fixture_id: int
    kickoff_at: UtcDatetime
    home: Ref
    away: Ref
    catalog_version: str = Field(min_length=1)
    markets: ItemList[MarketMarks]
    who_plays: WhoPlays | None = Field(
        default=None, exclude_if=_absent,
        description="1.6: present when the figures of the corners, the cards and the shots take into account who is missing from each side "
                    "(``FBI_FAMILY_MATCH``, IA-578): by the official line-ups, about an hour before the match, or by the men reported out before "
                    "them. Absent when nobody is known to be missing or the figures do not know it.")


class MarketProbsPrivate(MarketProbs):
    markets: ItemList[MarketMarksPrivate]  # type: ignore[assignment]
