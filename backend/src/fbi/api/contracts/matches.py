from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import Field

from fbi.api.contracts.common import (
    CompetitionRef,
    Contract,
    Lineage,
    MatchPhase,
    ResultWaitCode,
    RivalryName,
    RoundName,
    Score,
    StatusGroup,
    TeamRef,
    VenueRef,
)
from fbi.api.contracts.forecast import Calibration
from fbi.api.envelope import Section


class OddsSummary(Contract):
    snapshots: int
    bookmakers: int
    markets: int
    first_captured_at: datetime | None
    last_captured_at: datetime | None
    near_close_snapshots: int
    books_now: int | None = Field(default=None, description=(
        "UX-502: the houses that price it now, as its page and Cuotas count them; null while the book of current prices holds nothing of it. The rest of "
        "the block counts the captures, up to a day older."))


class ListForecast(Contract):
    """PrediGol's result forecast (1X2) of a match, for a list (lámina P01; IA-231): the three probabilities a reader sees on the match's own page
    (``GET /matches/{id}/forecast``, market 1X2) - the same store, version and moment, nothing computed for the list."""

    home: Decimal = Field(description="Probability of the home win, a share of one.")
    draw: Decimal = Field(description="Probability of the draw.")
    away: Decimal = Field(description="Probability of the away win.")
    calibration: Calibration = Field(description="UNCALIBRATED: the model's own number, labelled «estimación preliminar»; CALIBRATED: a "
                                                 "champion calibrator was applied. The match page's own label.")
    known_at: datetime = Field(description="When this forecast was made.")


class MatchSummary(Contract):
    id: int
    provider_fixture_id: int
    kickoff_at: datetime
    hour_unsaid: bool = Field(
        default=False,
        description="The league has not said the hour yet (UX-582): ``kickoff_at`` holds the day and an hour to begin with. A state without one "
                    "(TBD), or a whole round more than a week ahead written at one hour.")
    status_short: str
    status_group: StatusGroup
    round: str | None
    competition: CompetitionRef
    home: TeamRef
    away: TeamRef
    score: Score | None
    odds: OddsSummary
    predictions: int
    round_name: RoundName | None = Field(
        default=None, description="The round by its competition's rules, when ``round`` (the provider's label) is not its name: shown instead of "
                                  "it (IA-504); and the final whose label is its name, with the code of what it decides (IA-526). Null: the label "
                                  "says it.")
    rivalry: RivalryName | None = Field(
        default=None, description="The derby or the clásico the match is, by its name (UX-412). Null: an ordinary match.")
    awaiting_result: bool = Field(
        description="Kicked off and the row has not moved on: still scheduled 15 minutes after kick-off, "
                    "or still live 3.5 hours after it. A match being played is live, not awaiting."
    )
    phase: MatchPhase = Field(
        default="unknown",
        description="The state every screen shows (fbi.core.match_state): the provider's code, unless it is too old "
                    "to believe - still scheduled 15 minutes after kick-off or in play 3.5 hours after it is "
                    "'awaiting'. A suspended, postponed, cancelled, abandoned or awarded match says so; none is "
                    "'finished'.")
    result_wait: ResultWaitCode | None = Field(
        default=None,
        description="Why a match that should be over has no result, by owner: provider_pending (the provider, read "
                    "after the match should have ended, still says it is not over), provider_silent (no read since), "
                    "jobs_stalled (our result jobs are not running), provider_conflict (finished with a kick-off "
                    "ahead), result_missing (finished with no stored score). None when nothing is wrong.")
    provider_read_at: datetime | None = Field(
        default=None, description="When the provider last told us about this match (the fixture's source fetch).")
    forecast: ListForecast | None = Field(
        default=None,
        description="Only in the list (GET /matches): PrediGol's result forecast as a reader sees it on the match's page. None when there "
                    "is none a reader may see - no forecast of the match yet, an incomplete one, or readers do not see the forecast "
                    "(FBI_FORECAST_USERS=0) - and in every other answer that carries a match.")
    has_pick: bool = Field(
        default=False,
        description="Only in the list (GET /matches): the Picks tab of this match shows a reader a pick now - one RECOMMENDED at the best "
                    "price now for a match still to be played, or one taken before the kick-off of a match of today («solo verde», "
                    "UX-002). Never a pick in evaluation nor one a reader is not shown; false for a match of a past day and in every "
                    "other answer that carries a match.")


class MarketQuote(Contract):
    """One bookmaker's latest price for one selection: in the match's page, the newest reading - the capture's or the book's (UX-501)."""

    bookmaker_id: int
    bookmaker: str
    market_key: str
    selection: str
    line: Decimal
    odds_decimal: Decimal
    implied_probability: Decimal = Field(description="1/odds. Raw: the bookmaker margin is still in it.")
    captured_at: datetime = Field(description="When the price was last read.")
    minutes_to_ko: int
    source: Literal["prematch", "live"]
    payload_hash: str


class PredictionRow(Contract):
    model: str
    model_version: str
    kind: Literal["backtest", "forecast"] = Field(
        description="'backtest': a historical replay, made walk-forward with data up to data_cutoff_ts. "
                    "'forecast': made in real time before kick-off.")
    backtest_session_id: int | None
    market_key: str
    selection: str
    line: Decimal
    p_raw: Decimal
    p_calibrated: Decimal
    p_lo: Decimal | None = Field(description="Null when no interval was computed - never a zero-width interval.")
    p_hi: Decimal | None
    data_cutoff_ts: datetime
    feature_set_hash: str
    created_at: datetime


class TimelineEvent(Contract):
    key: str
    label: str
    detail: str
    at: datetime | None
    state: Literal["done", "pending", "skipped", "failed"]
    code: str | None = Field(default=None, description="A stable name for what happened (window_done, "
                                                        "window_provider_empty, window_missed, extra_capture, "
                                                        "final_prematch, near_close_off, kickoff_seen, "
                                                        "result_provider_pending...): the page says it in its "
                                                        "reader's language with ``vars``.")
    vars: dict[str, str] = Field(default_factory=dict)


class MatchDetail(Contract):
    match: MatchSummary
    venue: VenueRef | None
    lineage: Lineage
    markets: Section[list[MarketQuote]]
    predictions: Section[list[PredictionRow]]
    timeline: list[TimelineEvent]


class ModelNoPriceView(Contract):
    """The model's own number for a market no bookmaker of ours prices (rule no-price-watch-v1).
    Never a pick and never a bookmaker's price: the odds at which the decision rule would accept
    the bet, for a reader who can see a price we cannot."""

    status: Literal["MODEL_INTERESTING_NO_PRICE", "PRICE_UNAVAILABLE"]
    selection: str
    probability: Decimal
    fair_odds: Decimal = Field(description="1 / the model's probability.")
    min_odds: Decimal = Field(description="(1 + the rule's minimum expected value) / the pessimistic "
                                          "probability: the lowest price with the edge the rule asks for.")
    model: str
    rule_version: str
    evaluation_mode: bool = Field(description="True while no model version has beaten the market in its backtest.")
    data_cutoff_ts: datetime


class MarketPriceStatus(Contract):
    market_key: str
    line: Decimal
    status: Literal["PRICED", "THIN_PRICE", "PRICE_PENDING", "PRICE_UNAVAILABLE", "NOT_COVERED"]
    bookmakers: int
    last_capture: datetime | None
    model_view: ModelNoPriceView | None = None


class MatchView(Contract):
    """What the product shows for a fixture: the match, where it is played, and its prices.
    Model output, lineage and the capture timeline belong to the Admin Console's MatchDetail."""

    match: MatchSummary
    venue: VenueRef | None
    markets: Section[list[MarketQuote]]
    price_status: list[MarketPriceStatus] = Field(
        default_factory=list, description="Before kick-off: whether each core market (1X2, Over/Under 2.5, BTTS) "
                                          "has a price, and if not, why - with the model's view when no price "
                                          "exists at all.")
