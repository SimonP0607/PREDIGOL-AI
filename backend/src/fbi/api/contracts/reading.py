"""The structured reading of a match (plan UX, A9): six sections of facts, each a stable code with its parameters and the
reference of where it comes from. The web writes them in the reader's language; no prose travels here - but for the narrative
(plan UX, A11; its v2, UX-025, is the chronicle), written in Spanish and English by PrediGol's AI and checked sentence by
sentence against the match's facts and its news before it may be shown."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import Field

from fbi.api.contracts.common import Contract, TeamRef

SectionKey = Literal["summary", "context", "data", "market", "risks", "conclusion"]
NarrativeKey = Literal["summary", "home", "away", "h2h", "markets", "outlook", "risks"]
"""The sections of the chronicle (narrative v2): the lead, a paragraph for each side, the head-to-head and the risks. IA-535,
IA-538: ``markets`` - the markets to watch: in how many of each side's last matches there were more than 2.5 goals and both sides
scored, what is usual in the match's competition and, of two sides at the same end, what such matches went on to be; written by the
code, in every chronicle; only with FBI_NARRATIVE_MARKETS on (the owner's yes of 23-dic-2026). IA-546: ``outlook`` - what may be
expected: PrediGol's calibrated forecast of the match, the one the reading's conclusion states, said in words with how often it
comes («casi 6 de cada 10 veces»), whether the two sides' last matches go with it and that it is no certainty; written by the code;
only with FBI_NARRATIVE_OUTLOOK on, which waits for the owner's yes."""
ReadingSectionKey = Literal["summary", "context", "data", "market", "risks", "conclusion", "key_points", "value", "factors"]


class ReadingFact(Contract):
    code: str = Field(description="What the fact says, as a stable name the web has a template for (e.g. ``form``, "
                                  "``stakes_pressure``, ``likely``).")
    params: dict[str, str | int | float | bool | list[str] | None] = Field(
        description="The values the template fills in: names, counts, probabilities as shares of one (0.523).")
    ref: str = Field(description="Where it comes from: ``packet:<block>`` (the match packet PrediGol Intelligence stored), "
                                 "``forecast:<market>`` (PrediGol's forecast), ``prices:<market>`` (the houses' prices in force, as "
                                 "Mercados tells them) or ``pick:<id>`` (a pick PrediGol published, with the numbers it was "
                                 "frozen with) - every figure has one.")


class ReadingSection(Contract):
    key: ReadingSectionKey
    facts: list[ReadingFact]


class NarrativeSentence(Contract):
    text: str = Field(description="One sentence in the section's language.")
    refs: list[str] = Field(description="What it rests on: ``P:<block>`` - a fact of this reading (``P:form.home``, "
                                        "``P:forecast.1X2``) - or ``E:<id>``, a news item of the match. Never empty.")


class NarrativeSection(Contract):
    key: NarrativeKey
    sentences: list[NarrativeSentence] = Field(description="The paragraph: its sentences in order, each with what it rests on.")


class NarrativeSource(Contract):
    name: str = Field(description="The outlet of a piece of news the chronicle tells, as PrediGol recorded it.")


class ReadingNarrative(Contract):
    version: str = Field(description="The prompt and the checks that wrote it: user-narrative-v3 (the chronicle).")
    written_at: datetime = Field(description="When PrediGol's AI wrote it.")
    data_at: datetime = Field(description="The moment of the data it was written from: «Escrito con datos de las 12:30».")
    es: list[NarrativeSection] = Field(description="The sections in Spanish, in order: summary, home, away, h2h, markets, outlook, "
                                                   "risks - each only when the match has something to say there. markets (IA-535, "
                                                   "IA-538): counts of each side's last matches next to what is usual in the "
                                                   "competition, and what such matches went on to be; no forecast and no price; only "
                                                   "with FBI_NARRATIVE_MARKETS on. outlook (IA-546): the calibrated forecast of the "
                                                   "reading's conclusion in words, never a price nor a pick; only with "
                                                   "FBI_NARRATIVE_OUTLOOK on.")
    en: list[NarrativeSection] = Field(description="The same sections in English: the same sentences, references and numbers.")
    sources: list[NarrativeSource] = Field(default_factory=list, description=(
        "The outlets of the news the chronicle tells (none when it tells none): «Fuentes» under the text."))
    kept_from_before_kickoff: bool = Field(default=False, description=(
        "True once the match has started and the last pre-match data told a slightly different story than this chronicle: it is "
        "the newest chronicle written before kick-off, kept as it was («Análisis previo al partido, escrito a las …»). Nothing "
        "that happened after kick-off is in it (IA-261)."))
    refreshing: bool = Field(default=False, description=(
        "IA-589. True for the minutes in which the data of the match already say something this chronicle does not: it is the one written "
        "before, with its own ``data_at``, and the next one is on its way («Estamos actualizando esta crónica»)."))
    level: Literal["full", "basic"] = Field(default="full", description=(
        "IA-343. full: the chronicle PrediGol's AI wrote and every check let through. basic: the match has none, and this is what "
        "its facts say, sentence by sentence, written by the code with no model - no news, no context beyond the table and the "
        "results; same sections, same checks (its version is user-narrative-v0). Only with FBI_USER_NARRATIVE_BASIC on."))


Standing = Literal["behind", "level", "above"]
"""Where a rival ends against a side: behind it on points, level with it, or above it."""
SideResult = Literal["win", "draw", "loss"]
ResultState = Literal["in", "out", "level", "others"]
ObjectiveCode = Literal["title", "promotion", "promotion_direct", "stay_up", "stay_up_direct", "advance", "advance_direct", "advance_playoff"]
PhaseCode = Literal["final", "semi_finals", "quarter_finals", "round_of_16", "round_of_32", "semi_final_groups", "title_group"]


class CombinationMatch(Contract):
    fixture_id: int
    home: TeamRef
    away: TeamRef
    kickoff_at: datetime | None = Field(default=None, description="Its kick-off as the calendar has it now.")


class CombinationRival(Contract):
    team: TeamRef
    points: int = Field(description="The points it has, before the matches it has left.")
    left: int = Field(description="The matches it has left in this table: 1 almost always.")
    match: CombinationMatch | None = Field(description="The one match it has left; null when it has more than one.")
    if_wins: Standing | None = Field(description="Where it ends if it wins that match, against the side with THIS result of its own. Null with "
                                                 "more than one match left: then ``level_with`` and ``above_with`` say it.")
    if_draws: Standing | None
    if_loses: Standing | None
    level_with: int | None = Field(description="The points it would take from its matches left to end level (null: it cannot end level).")
    above_with: int | None = Field(description="The fewest points from its matches left that put it above (null: it can end level at most).")


class CombinationResult(Contract):
    result: SideResult = Field(description="The side's result in this match, the last it has left in the table.")
    state: ResultState = Field(description=(
        "in: with this result the objective is reached whatever the others do; out: it is lost whatever they do; level: the side ends level on "
        "points for the place with clubs that have no match left, so no other result decides it but the regulation's criteria "
        "(``MatchCombinations.ties``); others: it depends on them, and the fields below say how."))
    points: int | None = Field(default=None, description="The points the side ends with. Only with ``others``.")
    behind: int | None = Field(default=None, description=(
        "At least so many of ``rivals`` have to end BEHIND the side for the objective to be reached for sure, whatever the tie-breaks. "
        "Null when no combination does it (``certain`` false) - and with ``others`` and no ``rivals``: the engine did not count it exactly, "
        "and nothing more than «it depends on other results» is said."))
    not_above: int | None = Field(default=None, description=(
        "At least so many of ``rivals`` have to end NOT ABOVE the side (behind or level), or the objective is lost. With enough not above and "
        "not enough behind, clubs end level on points for the place and the regulation's criteria decide (``MatchCombinations.ties``)."))
    certain: bool | None = Field(default=None, description=(
        "False: no combination of the matches left puts enough of them behind (two rivals play each other): the most the side can get is to end "
        "level on points for the place and win on the criteria."))
    rivals: list[CombinationRival] = Field(default_factory=list, description=(
        "Every club whose order with the side is still open, most points first. The rest are already above it or behind it for good, and "
        "``behind`` counts them."))


class CombinationObjective(Contract):
    code: ObjectiveCode = Field(description=(
        "What finishing within the first ``within`` places gives. The ``_direct`` ones: another way stays open below that line (a play-off); "
        "advance_playoff: a place in the play-off at least."))
    phase: PhaseCode | None = Field(description="Of the advance ones: the phase it leads to, when the regulation names it.")
    within: int
    es: str = Field(description="The objective as something to reach, in the chronicle's own words: «clasificarse directamente para los octavos "
                                "de final, sin pasar por el playoff».")
    en: str
    results: list[CombinationResult] = Field(description="win, draw, loss - always the three, in this order.")


class CombinationSide(Contract):
    team: TeamRef
    place: int | None = Field(description="Its place in this table now, by the regulation's criteria.")
    place_shared: bool = Field(description="Level with another club after every criterion: the place is not decided.")
    points: int
    objectives: list[CombinationObjective] = Field(description="Those still open, the tightest first.")


class MatchCombinations(Contract):
    """IA-525 (the owner, 23-dic-2026): what each side's LAST match of its table needs of the other matches, as rows a page can draw."""

    computed_at: datetime = Field(description="When the engine read the season; the table is only given while no result known since changes it.")
    ties: list[str] = Field(description="The regulation's criteria for clubs level on points, in their order, with the codes of the «Formato» tab "
                                        "(``goal_difference``, ``h2h_points``).")
    ties_of_two: list[str] = Field(default_factory=list, description="Its other list when only two clubs are level; empty: the same.")
    home: CombinationSide | None = Field(description="Null: nothing of this side depends on the others, or it has more than one match left.")
    away: CombinationSide | None


class MatchReading(Contract):
    fixture_id: int
    version: str = Field(description="The rules that chose the facts: reading-v1.")
    complete: bool = Field(description="False: PrediGol has not gathered this match's context yet; the reading has only the "
                                       "forecast and says so in its risks.")
    data_at: datetime | None = Field(description="The moment of the data the context, the figures and the market come from.")
    forecast_at: datetime | None = Field(description="When PrediGol said the forecast the summary and the conclusion read.")
    sections: list[ReadingSection] = Field(description=(
        "In order: summary, context, data, market, risks, conclusion - a section without facts is left out (risks never "
        "is) - and then the three derived from them (plan de cierre UX, 2.1), each only when it has facts: key_points (three "
        "to five, never padded), value (why a pick PrediGol published for this match has value: only with such a pick that a "
        "reader may see) and factors (what stands out). The narrative never reads them."))
    narrative: ReadingNarrative | None = Field(default=None, description=(
        "The narrative (A11): the same reading written as prose, Spanish and English, by PrediGol's AI from these facts and the "
        "match's verified news, and shown only once every sentence passed the server's checks. Null while there is none for "
        "THIS reading (written from another packet or other facts), while the owner keeps it off (FBI_USER_NARRATIVE) or "
        "when it failed its checks - the web then shows the facts above."))
    narrative_state: Literal["written", "pending", "insufficient"] | None = Field(default=None, description=(
        "IA-366 (proposed by Intelligence, accepted by UX on 13-dic-2026): whether this match's chronicle can be shown. written: "
        "``narrative`` carries it. pending: the match has a story to tell and its chronicle is not shown (not written yet, being "
        "written again, or it failed its checks) - nothing more is said. insufficient: the match has no story to tell - a side "
        "lacks its last results and nothing else of the match can be checked (IA-532: with something to check, such a match gets "
        "a brief chronicle of ``level`` basic that says what is not known) -, so no chronicle is written for it; it is never "
        "shown as one. Null while the readers' chronicle is off (FBI_USER_NARRATIVE) and for a match with no packet yet "
        "(``complete`` false)."))
    combinations: MatchCombinations | None = Field(default=None, description=(
        "IA-525 (the owner, 23-dic-2026): the combinations of results, as a table. Only where this match is a side's LAST in its table and "
        "what it plays for depends on other matches too: for each result of its own, how many of which rivals have to end behind it, and where "
        "each result of each rival's match leaves it. Counted by the scenarios engine on points, ties against the claim: no probability, and "
        "nothing where the calendar may not be whole. Null everywhere else, which is nearly always. As the chronicle, it is of before "
        "kick-off."))
