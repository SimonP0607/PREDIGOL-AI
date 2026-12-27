"""Match Center detail, Live, Players and the private Admin view.

Every block is a Section: a match with no line-ups says so with a reason
instead of rendering an empty table that reads as "nobody played".
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import Field

from fbi.api.contracts.common import COMPETITION_COUNTRY, Contract, RoundName
from fbi.api.envelope import Section

Side = Literal["home", "away"]
TableKind = Literal["full", "group", "ranking", "aggregate", "other"]
TableSelection = Literal["fixture_stage", "phase_league_stage", "previous_stage"]
RowZone = Literal["title", "europe", "promotion", "playoff", "relegation"]
"""IA-391: the kinds of zone of ``fbi.ai.context.ZONE_KINDS`` (a test keeps them equal)."""
RowPlace = Literal["title", "ucl", "uel", "uecl", "libertadores", "sudamericana", "concacaf_cl", "leagues_cup", "afc_cl", "caf_cl",
                   "continental", "promotion", "playoff", "relegation", "relegation_playoff"]
"""IA-391: the concrete places of stakes-v6 (``fbi.ai.context.PLACE_CODES``; a test keeps them equal)."""


class TeamStatLine(Contract):
    side: Side
    shots: int | None
    shots_on_target: int | None
    shots_off_target: int | None
    shots_blocked: int | None
    shots_inside_box: int | None
    shots_outside_box: int | None
    corners: int | None
    fouls: int | None
    offsides: int | None
    yellow_cards: int | None
    red_cards: int | None
    saves: int | None
    possession_pct: Decimal | None
    passes: int | None
    passes_accurate: int | None
    expected_goals: Decimal | None
    fetched_at: datetime
    source: str | None = Field(default=None, description="Where these numbers come from: api-football, or "
                                                         "football-data.co.uk when it is the only source.")


class MatchEvent(Contract):
    seq: int
    minute: int
    extra_minute: int | None
    side: Side | None
    player: str | None = Field(description="Who the event is about. In a substitution, who goes off (UX-413).")
    player_id: int | None = Field(description="core.players id when the provider's player is known to us.")
    assist: str | None = Field(description="Who gave the assist. In a substitution, who comes on.")
    assist_id: int | None = Field(default=None, description="core.players id of ``assist`` when he is known to us.")
    type: str
    detail: str | None
    comments: str | None


class MatchPlayerSeason(Contract):
    """The season of a player for this match's team in this competition, counted from its matches as his own page counts it (UX-384);
    where too few of them tell who played, the provider's aggregate. ``team_matches``: the team's finished matches in it, to read the
    share. ``observed_at``: the last match counted, or when the provider's aggregate was read."""

    appearances: int | None
    lineups: int | None = Field(description="Matches started.")
    minutes: int | None
    goals: int | None
    assists: int | None
    yellow_cards: int | None
    red_cards: int | None
    team_matches: int | None = None
    observed_at: datetime


class LineupPlayer(Contract):
    provider_player_id: int
    player_id: int | None
    name: str | None
    number: int | None
    position: str | None
    grid: str | None
    starter: bool
    photo_url: str | None = Field(default=None, description="The provider's photo URL as stored (profiles); "
                                  "null when none is stored - pages show initials, never a guessed URL.")
    season: MatchPlayerSeason | None = Field(default=None, description="His season in this competition, as the provider "
                                                                  "aggregates it; null when not stored.")


class TeamLineup(Contract):
    side: Side
    formation: str | None
    coach: str | None
    players: list[LineupPlayer]
    coach_provider_id: int | None = None
    coach_photo_url: str | None = Field(default=None, description="The coach's photo URL as /coachs stored it; "
                                        "null when none is stored.")


class PlayerLine(Contract):
    """What a player did in the match, from the provider's player statistics. A counter it left empty on a sheet with player
    statistics is the 0 it is (``fbi.api.services.player_lines``, the rule of BE-125); null is «not measured»."""

    provider_player_id: int
    player_id: int | None
    side: Side
    name: str | None
    minutes: int | None
    rating: Decimal | None
    goals: int | None
    assists: int | None
    shots: int | None
    shots_on: int | None
    passes: int | None
    key_passes: int | None
    tackles: int | None
    yellow_cards: int | None
    red_cards: int | None
    saves: int | None
    substitute: bool | None
    photo_url: str | None = None
    position_played: str | None = Field(default=None, description="The position he played in this match (G, D, "
                                        "M, F), from the provider's player statistics.")
    offsides: int | None = None
    dribbled_past: int | None = None
    penalties_won: int | None = None
    penalties_committed: int | None = None
    penalties_saved: int | None = None
    duels_total: int | None = None
    duels_won: int | None = None
    dribbles_attempts: int | None = None
    dribbles_success: int | None = None
    fouls_drawn: int | None = None
    goals_conceded: int | None = None


class MatchFacts(Contract):
    """What the fixture's payloads say beyond the score (core.fixture_facts, newest change)."""

    referee: str | None = Field(description="The referee's name: the person's (the same man under every spelling the provider "
                                "used) when the identity is up to date with the newest observation, otherwise the string the "
                                "provider wrote.")
    referee_country: str | None
    referee_id: int | None = Field(default=None, description="The referee's id in `core.referees`; null when the identity has "
                                   "not caught up with the newest observation (the string is shown as it came) or nobody is named.")
    home_winner: bool | None = Field(description="The provider's winner flag: the side that won, or went through "
                                     "on penalties; null for a draw or a match not over.")
    away_winner: bool | None
    first_half_at: datetime | None
    second_half_at: datetime | None
    observed_at: datetime
    payload_hash: str
    normalizer_version: str


class IdleSpell(Contract):
    """BE-141 (PM-05-06): how long he had not played for this team at the kick-off, counted in its matches that we follow
    (``fbi.api.services.idle_spells``). It is about matches, not about his health: he may have been on the bench before he was out."""

    last_played_at: datetime | None = Field(description=(
        "The kick-off of the last match he played for the team before this one. Null: none of the ones counted (60 at most, of the last 400 days)."))
    missed: int = Field(description="The team's matches since then without him, in a row; 0 when he played the last one.")
    unknown: int = Field(description="The team's matches since then that do not tell whether he played: above 0, he may have played after that day.")


class AbsenceCause(Contract):
    """IA-587: why a player is out whose reason the provider does not give («Inactive»), as a page read for this match told it."""

    reason: str = Field(description="In the provider's own vocabulary («Knee Injury», «Illness», «Suspended»): the page words it as any other reason.")
    source_name: str = Field(description="The outlet that told it.")
    source_url: str | None = None


class Absence(Contract):
    side: Side | None
    player: str | None
    player_id: int | None
    type: str | None
    reason: str | None
    photo_url: str | None = None
    position: str | None = Field(default=None, description="The player's position as the provider files it.")
    fetched_at: datetime | None = Field(default=None, description="When the provider reported this absence.")
    season: MatchPlayerSeason | None = Field(default=None, description="How much he plays: his season in this "
                                                                  "competition, as the provider aggregates it.")
    importance: list[Literal["keeper", "scorer", "starter"]] = Field(default_factory=list, description=(
        "IA-275 (C-13): why this absence weighs (fbi.api.services.absence_importance): a first-choice goalkeeper, the absent player "
        "with most goals of his side (three at least), a regular starter (at least half of the team's matches started). Empty without the season."))
    idle: IdleSpell | None = Field(default=None, description="How long he had not played for the team: null when nothing tells who he is or the "
                                                             "team has no earlier match.")
    cause: AbsenceCause | None = Field(default=None, description=(
        "IA-587: only when `reason` says nothing (none, «Inactive», «Unknown») and a page PrediGol read for this match told why, of this very player: what "
        "to show in its place, with the outlet's name and link."))


class StandingLine(Contract):
    side: Side
    team: str
    rank: int
    points: int
    played: int
    wins: int
    draws: int
    losses: int
    goals_for: int
    goals_against: int
    form: str | None
    group: str | None
    snapshot_at: datetime
    before_kickoff: bool = Field(description="False when the only table we hold was taken after kick-off.")
    description: str | None = Field(default=None, description="The provider's zone: 'Promotion - Champions League'.")
    checked_at: datetime | None = Field(default=None, description="When the provider was last asked for this table.")
    table_state: Literal["FRESH", "STALE", "UNKNOWN", "UNAVAILABLE"] = Field(
        default="UNKNOWN", description="Whether the table reflects every match played before this one.")
    table_reason: str = Field(default="no_table", description="no_match_yet, reflects_last_match, "
                              "provider_not_updated or not_asked_since (fbi.truth.freshness.table_reason).")
    table: str | None = Field(default=None, description="The provider's label of the table this row comes from "
                              "('Clausura', 'Apertura - Group A', 'Eastern Conference'). A season can hold several "
                              "tables; a row is never taken from another phase's table.")
    table_key: str | None = Field(default=None, description="The stored table key (the label, '#n' for the n-th "
                                  "table under a repeated label).")
    table_kind: TableKind | None = Field(default=None, description="full, group, ranking, aggregate or other "
                                         "(fbi.competitions.phases).")
    table_teams: int | None = Field(default=None, description="Teams in that table.")
    stage: str | None = Field(default=None, description="The stage the table ranks ('Clausura', 'Group Stage').")
    phase: str | None = Field(default=None, description="Its phase ('Clausura'); null for an aggregate.")
    fixture_stage: str | None = Field(default=None, description="This match's stage, from its round label.")
    selection: TableSelection | None = Field(
        default=None, description="fixture_stage: the match's own stage's table; phase_league_stage: a knock-out "
        "round shown with its phase's league table; previous_stage: a knock-out round shown with the last league "
        "stage before it (a single-phase season).")
    team_logo: str | None = None


class FormMatch(Contract):
    fixture_id: int
    kickoff_at: datetime
    opponent: str
    venue: Literal["H", "A"]
    goals_for: int
    goals_against: int
    result: Literal["W", "D", "L"]


class TeamForm(Contract):
    side: Side
    team: str
    matches: list[FormMatch]


class H2HMatch(Contract):
    """One earlier meeting of the two sides, as it was played and as it weighs for this match (``fbi.intel.h2h``, plan F6)."""

    fixture_id: int
    kickoff_at: datetime
    competition: str
    competition_country: str | None = Field(default=None, description=COMPETITION_COUNTRY)
    home: str
    away: str
    goals_home: int = Field(description="The final score, extra time in, shoot-out out.")
    goals_away: int
    regulation_goals_home: int = Field(
        description="The 90 minutes: what the head-to-head record counts and what every market settles on.")
    regulation_goals_away: int
    after_extra_time: bool = Field(description="True when it was not decided in the 90 minutes: a shoot-out (``penalties_*``), with an extra time "
                                              "before it or straight after the 90, or an extra time known to have been played (IA-527).")
    penalties_home: int | None = Field(default=None, description="The shoot-out, when there was one.")
    penalties_away: int | None = None
    scope: Literal["same_competition", "same_kind", "other_official", "friendly"] = Field(
        description="What kind of meeting it was, against the match: the same competition, the same kind of competition "
                    "(league, cup, continental, international), another official one, or a friendly.")
    home_side_was: Literal["home", "away", "neutral"] = Field(
        description="Where this match's HOME side played that day: at home, away or on neutral ground.")
    weight: float = Field(
        description="What the meeting weighs for this match, 0 to 1: fixed round numbers for how recent it is, the competition, "
                    "the ground and the coaches. A description, not a fitted signal.")


class LiveState(Contract):
    observed_at: datetime
    source: Literal["fixture_feed", "odds_feed"]
    status: str
    elapsed: int | None
    extra: int | None
    goals_home: int | None
    goals_away: int | None


class LiveQuote(Contract):
    market_key: str | None = Field(description="Null for an in-play bet with no market of ours; its price is kept.")
    provider_bet_id: int
    selection: str
    line: Decimal
    odds: Decimal | None = Field(description="Null: the selection was withdrawn at this instant.")
    suspended: bool
    main_line: bool | None
    captured_at: datetime
    minute: int | None


class LiveMove(Contract):
    market_key: str | None
    selection: str
    line: Decimal
    captured_at: datetime
    minute: int | None
    score: str | None
    previous_odds: Decimal | None
    odds: Decimal | None
    delta: Decimal | None
    kind: Literal["moved", "withdrawn", "offered", "suspended", "available", "other"]


StageKind = Literal["league", "knockout", "qualifying", "friendly", "unresolved"]
StageRole = Literal["league", "group", "knockout", "playoff", "final", "third_place", "placement", "qualifying",
                    "friendly", "unresolved"]
TieFormat = Literal["single", "two_legged", "replay", "series"]
TieState = Literal["scheduled", "in_progress", "decided", "unresolved"]
TieDecidedBy = Literal["normal_time", "extra_time", "penalties", "aggregate", "away_goals", "tiebreak", "walkover",
                       "series"]


class MatchStage(Contract):
    """The stage of the competition this match belongs to: what the words of its round label say, read by the one
    classifier of round labels (``fbi.competitions.stages``) and stored in ``core.competition_stages``."""

    name: str = Field(description="The round without its match day: 'Round of 16', 'Regular Season', 'Group Stage'.")
    kind: StageKind
    role: StageRole
    round_key: str | None = Field(default=None, description="'round_of_16', 'quarter_final', 'final'...: null when the "
                                                           "round has no standard name.")
    is_replay: bool = Field(default=False, description="The stage is the replay of a round whose first match was level.")
    ordinal: int = Field(description="Its place among the competition season's stages, in order of play.")


class TieScore(Contract):
    home: int = Field(description="Goals of the side that hosts THIS match.")
    away: int = Field(description="Goals of the side that visits in THIS match.")


class TieLeg(Contract):
    """One match of the tie, as it was played (home and away of THAT match)."""

    fixture_id: int
    leg: int | None
    kickoff_at: datetime
    home: str
    away: str
    status: str
    status_group: str
    goals_home: int | None = Field(description="Final goals, extra time included; null when no result is stored.")
    goals_away: int | None
    extra_time: bool = False
    shootout_home: int | None = None
    shootout_away: int | None = None
    is_this: bool = Field(description="This is the match the page is about.")


class TieOutcome(Contract):
    """Who went through, said only once THIS match is over and the tie is decided."""

    winner: Side = Field(description="'home' or 'away' of THIS match.")
    decided_by: TieDecidedBy
    shootout: TieScore | None = Field(default=None, description="The shoot-out, when the tie was decided by it.")
    contradicted: bool = Field(default=False, description="The provider's winner flag disagrees with the goals "
                                                         "(an administrative decision): the sporting winner is shown.")


class MatchTie(Contract):
    """The tie this match belongs to (``core.ties``), told as of now: the legs that have a final result, and who went
    through only when the tie is decided and this match is over. Scores are from THIS match's home and away."""

    format: TieFormat
    state: TieState
    leg: int | None = Field(description="This match's place in the tie (1 = first), when known.")
    legs: int = Field(description="Matches the format plans (2 for a two-legged tie).")
    played: int = Field(description="Matches of the tie with a final result.")
    aggregate_before: TieScore | None = Field(
        description="The legs played before this one, summed (extra time in, shoot-out out); null when there are none "
                    "or no aggregate applies (a single match, a replay, a series).")
    aggregate: TieScore | None = Field(
        description="Every leg with a final result, this one included once it is over; null when none applies or the "
                    "sum would mislead (a leg decided at the table, a shoot-out that contradicts the goals).")
    outcome: TieOutcome | None = None
    legs_list: list[TieLeg] = Field(default_factory=list)


class MatchCenter(Contract):
    fixture_id: int
    status_group: str
    statistics: Section[list[TeamStatLine]]
    events: Section[list[MatchEvent]]
    lineups: Section[list[TeamLineup]]
    players: Section[list[PlayerLine]]
    absences: Section[list[Absence]]
    standings: Section[list[StandingLine]]
    standings_tables: list[StandingsTable] = Field(
        default_factory=list, description="The whole table(s) the two rows come from (one, or each team's group).")
    facts: MatchFacts | None = None
    stage: MatchStage | None = Field(default=None, description="The stage of the competition; null when the "
                                                               "competition season has not been built (F2).")
    tie: MatchTie | None = Field(default=None, description="The tie this match is a leg of; null for a league match.")
    form: Section[list[TeamForm]]
    h2h: Section[list[H2HMatch]]
    live_states: Section[list[LiveState]]
    live_odds: Section[list[LiveQuote]]
    live_movement: Section[list[LiveMove]]


class LiveTeam(Contract):
    id: int
    name: str
    logo_url: str | None = None


class LiveCompleteness(Contract):
    """How much of the match we can actually show, from what is stored - not a guess.

    Weights (sum 100): score 10, minute 10, key events 15, team statistics 20, line-ups 10,
    player ratings 10, in-play prices 15, in-play market breadth 10.
    """

    score: int = Field(ge=0, le=100)
    level: Literal["rich", "partial", "basic"]
    signals: dict[str, bool]


class LiveMatch(Contract):
    fixture_id: int
    kickoff_at: datetime
    competition: str
    country: str | None
    country_code: str | None = Field(default=None, description="ISO code of the competition's country (GB-ENG for "
                                                               "a home nation): the client names it in the "
                                                               "reader's language.")
    competition_id: int | None = None
    competition_logo: str | None = None
    competition_flag: str | None = None
    home: LiveTeam
    away: LiveTeam
    status: str
    elapsed: int | None
    extra: int | None
    goals_home: int | None
    goals_away: int | None
    state_at: datetime
    state_source: Literal["fixture_feed", "odds_feed"]
    state_age_seconds: int
    odds_feed_at: datetime | None
    markets_offered: int | None
    values_suspended: int | None
    events: list[MatchEvent]
    statistics: list[TeamStatLine]
    main_odds: list[LiveQuote]
    data_status: Literal["ok", "stale", "no_odds"] = Field(
        description="stale: no state for 3 minutes; no_odds: in play but nobody quotes it in play.")
    has_lineups: bool = False
    has_player_stats: bool = False
    completeness: LiveCompleteness | None = None


class LiveBoard(Contract):
    matches: list[LiveMatch]
    followed_by_fixture_feed: int
    priced_by_odds_feed: int
    last_fixture_feed_at: datetime | None
    last_odds_feed_at: datetime | None


class PlayerSummary(Contract):
    id: int
    provider_player_id: int
    name: str
    nationality: str | None
    position: str | None
    birth_date: date | None
    photo_url: str | None = None
    team_logo: str | None = None
    national_team_logo: str | None = None
    #: The player's CLUB now: the club whose newest squad lists him (``club_source`` "squad"), else the
    #: club of his last appearance ("appearances"). Never a national team.
    team_id: int | None
    team: str | None
    club_source: str | None = None
    national_team_id: int | None = None
    national_team: str | None = None
    #: Whoever he last played for (a club or a national side) - kept apart from the club.
    last_team_id: int | None = None
    last_team: str | None = None
    #: His number in the club's squad; only in a team's list (UX-350).
    shirt_number: int | None = None
    #: Matches he played (minutes > 0) - an unused substitute is not an appearance. In a club's list, for that club and this season; null
    #: there when too many of its matches do not tell who played (UX-385).
    apps: int | None
    minutes: int | None
    goals: int | None
    assists: int | None
    avg_rating: Decimal | None
    last_played: datetime | None


class PlayerSeason(Contract):
    competition: str
    competition_country: str | None = Field(default=None, description=COMPETITION_COUNTRY)
    season: int
    team: str | None
    national: bool | None = None
    #: These three are null when too many matches of his team do not tell who played (UX-385): he may have played more than the ones that name him.
    apps: int | None
    starts: int | None
    minutes: int | None
    goals: int | None
    assists: int | None
    yellow_cards: int | None
    red_cards: int | None
    avg_rating: Decimal | None
    current: bool | None = Field(default=None, description=(
        "UX-502: whether it belongs to the season he is in, the one of the club's competition he has played most lately - not the highest number, "
        "which the qualifiers of a cup of next year bear."))


class PlayerMatch(Contract):
    fixture_id: int
    kickoff_at: datetime
    competition: str
    competition_country: str | None = Field(default=None, description=COMPETITION_COUNTRY)
    team: str | None
    opponent: str | None
    minutes: int | None
    rating: Decimal | None
    goals: int | None
    assists: int | None
    substitute: bool | None


class PlayerAbsence(Contract):
    fixture_id: int | None
    kickoff_at: datetime | None
    type: str | None
    reason: str | None


class Provenance(Contract):
    """Where reference rows come from: the provider endpoint, the payload, when it was fetched and when
    PrediGol last asked (an answer can be old and still be the newest one)."""

    source: str
    observed_at: datetime | None = None
    payload_hash: str | None = None
    normalizer_version: str | None = None
    checked_at: datetime | None = None


class PlayerTransfer(Contract):
    transfer_date: date | None
    type: str | None = Field(description="The provider's text: a fee, 'Loan', 'Free', 'N/A'.")
    team_in_id: int | None
    team_in_provider_id: int | None
    team_in: str | None
    team_out_id: int | None
    team_out_provider_id: int | None
    team_out: str | None


class PlayerSidelined(Contract):
    type: str | None
    start: date | None
    end: date | None


class PlayerTrophy(Contract):
    league: str | None
    country: str | None
    season: str | None
    place: str | None


class PlayerProviderSeason(Contract):
    """The PROVIDER's season aggregate of a player for one team in one competition (/players?league&season), as sent.
    Its rating is the provider's own metric. PrediGol's aggregate from the per-match statistics is ``PlayerSeason``;
    the two can differ (the provider counts matches PrediGol may not hold), and the audit compares them."""

    season: int
    provider_league_id: int
    competition_id: int | None = None
    competition: str | None = None
    provider_team_id: int
    team_id: int | None = None
    team: str | None = None
    national: bool | None = None
    appearances: int | None = None
    lineups: int | None = None
    minutes: int | None = None
    goals: int | None = None
    assists: int | None = None
    yellow_cards: int | None = None
    red_cards: int | None = None
    rating: Decimal | None = None
    observed_at: datetime


class PlayerCareerTeam(Contract):
    """One team of a player's career as /players/teams lists it, with the seasons (newest first)."""

    provider_team_id: int | None = None
    team_id: int | None = None
    team: str | None = None
    team_logo: str | None = None
    national: bool | None = Field(default=None, description="PrediGol's classification of the side (core.team_kind), "
                                  "else the provider's flag; null when the team is not held.")
    seasons: list[int] = Field(default_factory=list)


class PlayerClubSpell(Contract):
    """A streak at a club (plan F3, ``core.player_spells``), built from squad sheets, statistics and transfers: when he arrived,
    when he left, how it is known, and the last day anything placed him there. Newest first."""

    provider_team_id: int
    team_id: int | None = Field(default=None, description="PrediGol's team when the club is held.")
    team: str | None = None
    valid_from: date | None = Field(default=None, description="First day of the streak; null: he was already there when the "
                                    "facts begin (the start is not known).")
    valid_to: date | None = Field(default=None, description="The day he left (exclusive); null: he is still there as far as "
                                  "the facts say.")
    source: Literal["transfer", "lineup", "squad"] = Field(description="What gives the streak its start: a transfer, a line-up "
                                                          "or a squad list.")
    matches: int = Field(description="Matches (line-ups and statistics) that place him at the club in the streak.")
    last_evidence: date = Field(description="The last day anything placed him there.")
    via: str | None = Field(default=None, description="The provider's text of the transfer that gives the start ('Free', 'Loan'...).")


class PlayerNationalCap(Contract):
    """A finished match of a SENIOR national team whose squad sheet carries the player (plan F3, ``core.player_national_caps``):
    youth and Olympic sides are not caps. Newest first, the last 200."""

    fixture_id: int
    kickoff_at: datetime
    team_id: int
    team: str
    opponent_id: int | None = None
    opponent: str | None = None
    competition: str | None = None
    is_starter: bool
    appeared: bool | None = Field(description="true: he played; false: he stayed on the bench; null: the statistics of the match "
                                  "have not arrived yet, so it cannot be said.")
    minutes: int | None = Field(default=None, description="Only when he played.")
    goals_for: int | None = Field(default=None, description="From the point of view of his team; null while the result is not stored.")
    goals_against: int | None = None


class PlayerDetail(Contract):
    player: PlayerSummary
    firstname: str | None
    lastname: str | None
    height_cm: int | None
    weight_kg: int | None
    seasons: Section[list[PlayerSeason]]
    matches: Section[list[PlayerMatch]]
    absences: Section[list[PlayerAbsence]]
    transfers: Section[list[PlayerTransfer]] | None = None
    sidelined: Section[list[PlayerSidelined]] | None = None
    trophies: Section[list[PlayerTrophy]] | None = None
    provider_seasons: Section[list[PlayerProviderSeason]] | None = None
    career: Section[list[PlayerCareerTeam]] | None = None
    club_history: Section[list[PlayerClubSpell]] | None = None
    national_caps: Section[list[PlayerNationalCap]] | None = None
    provenance: dict[str, Provenance] = Field(default_factory=dict, description="Per list (transfers, sidelined, "
                                              "trophies, provider_seasons, career): the payload and time it comes "
                                              "from.")


class AdminCount(Contract):
    label: str
    value: int | None
    at: datetime | None = None
    note: str | None = None
    #: Stable machine name of the count (the label is English text); the UI translates by it.
    key: str | None = None


class BackfillProgress(Contract):
    kind: str
    total: int
    done: int
    pending: int
    running: int
    failed: int
    other: int
    last_completed_at: datetime | None


class AdminError(Contract):
    run_id: int
    job_type: str
    status: str
    started_at: datetime
    error: str | None


class BackupFile(Contract):
    name: str
    location: str
    bytes: int
    modified_at: datetime


class AdminOverview(Contract):
    backend_version: str
    code_version: str
    schema_revision: str | None
    database_bytes: int | None
    worker: dict[str, object]
    quota: dict[str, object]
    jobs_next: dict[str, str | None]
    migration: Section[list[BackfillProgress]]
    captures: list[AdminCount]
    errors: Section[list[AdminError]]
    quality: list[AdminCount]
    backups: Section[list[BackupFile]]


class TableSplit(Contract):
    """A row's home or away games (the provider gives no points for them: 3 a win, 1 a draw)."""

    played: int | None
    wins: int | None
    draws: int | None
    losses: int | None
    goals_for: int | None
    goals_against: int | None


class TableRow(Contract):
    rank: int
    team_id: int
    team: str
    played: int
    wins: int
    draws: int
    losses: int
    goals_for: int
    goals_against: int
    points: int
    form: str | None
    group: str | None
    team_logo: str | None = None
    goals_diff: int | None = None
    description: str | None = Field(default=None, description="The provider's zone ('Promotion - Libertadores').")
    zone_status: str | None = Field(default=None, description="The provider's move since the last round: same, up, down.")
    home: TableSplit | None = None
    away: TableSplit | None = None
    zone: RowZone | None = Field(default=None, description=(
        "IA-391: the row's zone as the reading tells it of that side (fbi.ai.context.row_zones): title, europe, promotion, playoff "
        "or relegation. Only in a season whose zones were read against its rules (IA-375) and while the provider words the table as "
        "at that review (IA-379); null in any other, and for a row in no zone or a side with no match and no point yet. The "
        "provider's own words stay in description."))
    place: RowPlace | None = Field(default=None, description=(
        "IA-391: the row's concrete place (stakes-v6), only with FBI_CONTEXT_PLACES on, as the reading gives it: ucl, uecl, "
        "promotion, playoff, relegation_playoff..."))


class SeasonStage(Contract):
    """One stage of the season, from the fixtures' round labels ("Clausura - 12" -> Clausura)."""

    name: str
    phase: str
    kind: Literal["league", "knockout", "qualifying", "friendly"]
    first_kickoff: datetime | None
    last_kickoff: datetime | None
    fixtures: int
    finished: int
    last_finished: datetime | None = Field(default=None, description="Kick-off of its last finished match.")
    tables: int = Field(description="Tables of the shown snapshot that rank this stage.")
    is_current: bool = Field(description="The league stage being played now (the last one started).")


class StageMatchday(Contract):
    """PM-05-08 (BE-121): «Jornada X de Y» of the league stage a table ranks. Given only when the provider holds the WHOLE calendar of
    the stage - as many rounds, for its number of sides, as the same stage had the season before (``fbi.ai.context.whole_calendar``,
    IA-347). A calendar loaded in parts would make Y a lie (on 11-dic-2026 the provider had 16 of the 30 rounds of the UAE's Division 1)."""

    current: int = Field(ge=1, description="X: the match day of the stage being played - the provider's current round of the stage - "
                                           "or its last one once every match of the stage is decided.")
    total: int = Field(ge=1, description="Y: the match days of the stage in its whole calendar.")
    basis: Literal["current_round", "stage_finished"] = Field(
        description="Where X comes from: the provider's current round of this stage, or the stage's last match day when every one of "
                    "its matches is decided.")


class StandingsTable(Contract):
    """One table of the provider's answer, kept apart from the season's other tables."""

    key: str
    label: str
    stage: str | None = Field(description="The stage it ranks; null for an aggregate or an unmapped table.")
    stages: list[str] = Field(description="Every stage it counts (several for an aggregate).")
    phase: str | None
    kind: TableKind
    method: Literal["label", "games", "single", "unmapped"] = Field(
        description="How its stage was found: its label names it, its games played agree with the stage's "
                    "matches, the season's only league stage, or not found.")
    agreement: str = Field(description="Rows whose games played agree with the stage's finished matches ('20/20').")
    note: str = ""
    is_current: bool
    rows: list[TableRow]
    zones_reviewed: bool = Field(default=False, description=(
        "IA-391: whether the rows' zone and place were read with the season's rules (a league stage's table of a season reviewed "
        "against them, worded as at that review). True: a row with zone null is in no zone, and the provider's description is not a "
        "zone to paint. False: no row carries a zone; the provider's words are all there is."))
    matchday: StageMatchday | None = Field(default=None, description=(
        "PM-05-08 (BE-121): «Jornada X de Y» of the stage this table ranks, for its header. Null for a table that ranks no single league "
        "stage, when the stage's calendar is not known to be whole or its current match day is not known, and while "
        "FBI_MATCH_IMPORTANCE_FACTS is off. Only in the competition's tables (GET /competitions/{id}/standings); a match's "
        "tables leave it null."))


class CompetitionTable(Contract):
    competition_id: int
    season: int
    snapshot_at: datetime
    seasons: list[int] = Field(default_factory=list, description="Seasons of this competition with a stored table.")
    stages: list[SeasonStage] = Field(default_factory=list)
    tables: list[StandingsTable] = Field(default_factory=list, description="Each table apart, in stage order.")
    mapping_version: str = ""
    computed: bool = Field(default=False, description=(
        "IA-514: the provider gives no table of this season. These are PrediGol's, from its matches and the competition's rulebook "
        "(fbi.api.services.computed_standings)."))
    rows: list[TableRow] = Field(description="Deprecated: every table's rows flattened (use tables).")


LeaderListName = Literal["topscorers", "topassists", "topyellowcards", "topredcards"]


class Leader(Contract):
    rank: int
    provider_player_id: int
    player_id: int | None
    name: str | None
    photo_url: str | None
    team_id: int | None
    provider_team_id: int | None
    team: str | None
    team_logo: str | None
    appearances: int | None
    minutes: int | None
    goals: int | None
    assists: int | None
    penalties_scored: int | None
    yellow_cards: int | None = Field(description="One per match: the second one of a dismissal is the dismissal.")
    yellowred_cards: int | None = Field(description="The dismissals for two yellows, as far as the provider tells them apart.")
    red_cards: int | None = Field(description="In a list counted from the matches, every dismissal; in the provider's own, the "
                                              "straight red cards.")
    rating: Decimal | None = Field(description="The provider's rating (its own metric), as sent; none for its 0 "
                                               "(not rated).")
    unrated_matches: int = Field(0, description="Matches of this season in which the provider played him but sent a "
                                                "rating of 0 (it did not rate him): its season rating counts each "
                                                "as 0.")


class LeaderList(Contract):
    kind: LeaderListName
    rows: list[Leader]
    provenance: Provenance
    matches: int | None = Field(None, description="The matches of the season the list is counted from (IA-503); none: the provider's own "
                                                  "list, of a season with no match stored to check it with.")
    unnamed: int | None = Field(None, description="In the scorers counted from the matches: the goals nobody is named for.")
    season: int | None = Field(None, description="The season the list is of when it is not the answer's (IA-508): the one the provider has "
                                                 "just opened has no match played yet, and the list is the last season's.")


class SeasonRound(Contract):
    ordinal: int
    round: str
    round_name: RoundName | None = Field(default=None, description="As ``MatchSummary.round_name`` (IA-504, IA-526).")
    stage: str
    phase: str
    dates: list[date]
    is_current: bool


class CompetitionReference(Contract):
    """The leaders of a competition season (scorers, assists and cards, counted from its matches: IA-503) and the provider's round
    calendar (with the round it calls current). Each list says where it comes from; one the season does not record is not given."""

    competition_id: int
    season: int
    leaders: Section[list[LeaderList]]
    rounds: Section[list[SeasonRound]]
    rounds_provenance: Provenance | None = None
    current_rounds: list[str] = Field(default_factory=list)


class ProviderPrediction(Contract):
    observed_at: datetime
    winner_team_id: int | None = Field(description="The provider's team id it expects to win (or not lose).")
    winner_name: str | None
    winner_comment: str | None
    win_or_draw: bool | None
    under_over: str | None
    goals_home: str | None
    goals_away: str | None
    advice: str | None
    percent_home: Decimal | None
    percent_draw: Decimal | None
    percent_away: Decimal | None
    comparison: dict[str, Any] | None
    payload_hash: str
    normalizer_version: str


class ProviderPredictionView(Contract):
    fixture_id: int
    label: str = ("API-Football's own forecast (Poisson, form, comparison; no odds). Auxiliary: not PrediGol's "
                  "model, not the market, never a model input or a pick.")
    history: list[ProviderPrediction]
    checks: int = Field(default=0, description="How many times PrediGol asked for it.")
