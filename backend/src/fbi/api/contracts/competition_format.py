"""How a competition is played (UX-392): ``GET /competitions/{id}/format``.

Version 1.1.0 (``FormatStep.pairing`` and ``home``, UX-406). Codes, never prose: the web writes the words in the reader's language. What
it holds is what PrediGol has read - the regulation of the season as data (``fbi.competitions.rules``) and the competition's sheet
(``fbi.competitions.sheet``) -, and a field nobody read is null or empty. ``text`` and the text of a change are the only sentences, in
Spanish, as the sheet has them. The days a phase is played on are the ones of its matches in the season's calendar.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import Field

from fbi.api.contracts.common import Contract
from fbi.competitions import rules as rl
from fbi.competitions import sheet as sh


class FormatCompetition(Contract):
    """Another competition, as the sheet or the regulation names it."""

    id: int | None = Field(description="Null for one PrediGol does not follow.")
    name: str
    country: str | None = Field(description="The provider's country, `World` included. Null for one PrediGol does not follow.")


class FormatPlace(Contract):
    """What some places of a phase's table give."""

    kind: rl.ZoneKind
    first: int | None = Field(description="From this place, counted from the top. Null when counted from the bottom.")
    last: int | None = Field(description="To this place, counted from the top.")
    bottom: int | None = Field(description="The last so many places.")
    per_group: bool = Field(description="The places are of each group, not of the whole table.")
    conditional: bool = Field(description="It depends on something the table does not say: other results, a licence.")
    enters: str | None = Field(description="The round it goes on to, in the provider's words for rounds; of ``to`` when there is one. Null when "
                                           "the regulation does not name it.")
    to: FormatCompetition | None = Field(description="The followed competition the places lead to, when the regulation names it.")


class FormatName(Contract):
    es: str
    en: str


class FormatVenue(Contract):
    name: str
    city: str | None


Stake = Literal["title", "promotion", "stay_up", "continental"]
"""What a knock-out phase is played for. The provider files as «Final» the ties of a league whose champion is the first of its table."""


class FormatStep(Contract):
    """A phase of a tournament, in the order they are played."""

    kind: Literal["league", "groups", "league_phase", "knockout"]
    stake: Stake | None = Field(description="Of a knock-out phase: what it is played for. Null when the regulation read does not tell it.")
    rounds: list[str] = Field(description="The provider's name of its rounds, without the matchday: `Apertura`, `Quarter-finals`.")
    names: list[FormatName | None] = Field(
        description="Of a knock-out phase, for each of `rounds`: what the competition's rules call it where the provider's label is not its "
                    "name - a league files its promotion play-off as «Final» -, as the header of its matches says it (IA-504). Null where "
                    "the label says it.")
    teams: int | None
    groups: int | None
    group_size: int | None
    matches: int | None = Field(description="How many each team plays in the phase.")
    twice: bool = Field(description="Every pair of a table meets home and away.")
    carries: bool = Field(description="Its table counts the points of the phase before it.")
    halved: bool = Field(description="Only half of those points count.")
    places: list[FormatPlace]
    ties: list[str] = Field(description="What tells apart teams level on points, in order. `goal_difference:earlier`: on the matches of the "
                                        "phase before; `:own`: on this phase's alone; `playoff:decisive`: only when something is at stake; "
                                        "`:complete`: only once the phase is over; `:h2h_complete`: only once the level teams have played "
                                        "each other every match.")
    ties_of_two: list[str] = Field(description="The same when only two are level, where the regulation has another list.")
    ties_live: list[str] = Field(description="The same while the phase is being played, where the regulation has another list.")
    h2h: Literal["all_played", "equal_played"] | None = Field(
        description="When the matches between the level teams count: once they have played all of them, or once every pair of them has "
                    "played as many. Null: always, or the list looks at none.")
    h2h_up_to: int | None = Field(description="They are not looked at when more teams than this are level.")
    legs: Literal[1, 2, 3] | None = Field(description="1: a single match. 2: home and away. 3: best of three.")
    pairing: Literal["by_rank", "draw", "bracket"] | None = Field(
        description="Who meets whom (IA-528): by the places of a table or a ranking, by a draw for the round, or by what was fixed before it. Null "
                    "when the regulation read does not say it.")
    home: Literal["higher_seed", "lower_division", "higher_division", "draw", "neutral", "fixed"] | None = Field(
        description="Who is at home, in the second match of a tie of two (IA-528). `neutral`: a ground neither club chooses. `fixed`: the "
                    "regulation or the bracket names which of the two. Null when the regulation read does not say it.")
    decides: list[str] = Field(description="What decides a level tie, in order. Empty when the regulation read does not say it.")
    first: datetime | None = Field(description="The kick-off of its first match in the season's calendar; null while it has none.")
    last: datetime | None = Field(description="The kick-off of the last one the calendar has.")
    now: bool = Field(description="It is being played: its first match has kicked off and one is still to be played.")
    venue: FormatVenue | None = Field(description="Of a single match, the final at one ground: where it is played, once the calendar says it.")


class FormatTaker(Contract):
    """Who takes places of another competition, in the regulation's order."""

    source: Literal["champion", "cup_winner", "table_rank"] = Field(description="`table_rank`: the best placed with no place yet.")
    places: int
    tournament: int | None = Field(description="Of a champion: which of `tournaments`, from 0.")
    cup: FormatCompetition | None = Field(description="Of a cup winner: the cup.")


class FormatSpots(Contract):
    """The places in another competition that the season gives, and who takes them."""

    kind: Literal["continental", "promotion"]
    to: FormatCompetition | None
    takers: list[FormatTaker]


class FormatWindow(Contract):
    """A club whose average counts other seasons than the rest: one that came up."""

    name: str = Field(description="As the regulation names it.")
    seasons: list[int]


class FormatTable(Contract):
    """A table that adds up more than a phase and gives places."""

    kind: Literal["final", "year", "average"] = Field(description="`final`: of a league that splits. `year`: of the season's tournaments. "
                                                                  "`average`: of several seasons.")
    seasons: int = Field(description="How many seasons it counts.")
    per_match: bool = Field(description="It is ranked on points per match, not on points.")
    adds: Literal["everything", "tables", "first"] | None = Field(
        description="What it adds up of the tournaments it counts: every match, knock-out ties included; the matches of their tables; only "
                    "the first phase of each. Null: another part.")
    halves: bool = Field(description="The clubs of each group of the split keep its places, whatever their points.")
    ties: list[str] = Field(description="What tells level clubs apart in it, in order, as in a phase.")
    ties_over: Literal["season", "seasons"] | None = Field(
        description="Of an average: its ties are broken on this season's matches, or over the seasons the level clubs have both counted.")
    clubs: list[FormatWindow] = Field(description="Of an average: the clubs that count other seasons.")
    places: list[FormatPlace]
    spots: list[FormatSpots]


class FormatTournament(Contract):
    name: str = Field(description="As the regulation calls it.")
    steps: list[FormatStep]
    table: FormatTable | None = Field(description="The final table, when it adds up the phases.")


class FormatPoints(Contract):
    win: int
    draw: int
    loss: int
    shootout: int = Field(description="What the winner of the penalties after a level match of a table takes on top.")


class FormatLink(Contract):
    """Another competition this one leads to."""

    via: sh.Via
    competition: FormatCompetition


class FormatChange(Contract):
    season: int
    text: str = Field(description="In Spanish.")
    text_en: str | None = Field(default=None, description="The same, in English (IA-592). Absent before that release.")
    official: bool = Field(description="False: the press says it.")
    url: str | None


class FormatSource(Contract):
    title: str | None = Field(description="The document's title, with what it is in Spanish; null when only the organiser's page was read.")
    title_en: str | None = Field(default=None, description="IA-592: the title with what it is in English, when it says it. Absent before that release.")
    publisher: str | None
    url: str
    read_on: date | None


class CompetitionFormatOut(Contract):
    version: Literal["competition-format-v1"]
    competition_id: int
    season: int | None = Field(description="The season these rules are of; null when no regulation was read.")
    current_season: int | None
    format: sh.Format | None
    legs: sh.Legs | None
    aggregate: sh.Aggregate | None = Field(description="The tables beyond the season's own that decide places.")
    text: str | None = Field(description="In Spanish, how it ends; only while no regulation was read.")
    organiser: str | None
    official: str | None = Field(description="The official name, when it is not the one the catalogue shows.")
    aka: list[str] = Field(description="The other names it goes by: its sponsor's, the one of the street.")
    confederation: sh.Confederation | None
    division: int | None = Field(description="Of a league: its level in its country, from 1.")
    reserves: Literal["allowed", "barred"] | None = Field(description="Whether reserve and B sides may play in it, by a rule somebody read.")
    points: FormatPoints | None
    tournaments: list[FormatTournament]
    tables: list[FormatTable] = Field(description="The ones that add up several tournaments or seasons.")
    links: list[FormatLink]
    changes: list[FormatChange] = Field(description="Of the season shown and of later ones, the earliest first.")
    source: FormatSource | None = Field(description="The regulation, or the organiser's page while none was read.")
    documents: list[FormatSource] = Field(description="The other documents read beside the regulation, in the order they were filed.")
