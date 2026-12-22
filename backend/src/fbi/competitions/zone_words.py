"""What the places of a league table give, said by its regulation where the provider's words do not say it (IA-497; the owner's first axis,
21-dic-2026, 4.1: «Clasificación para finales y torneos internacionales · Descenso directo, promoción y ascenso», and 4.3: «Las tablas y
escenarios deben calcularse utilizando las reglas reales de la competición, la temporada y la fase correspondiente»).

WHY
---
A reader is told what a side plays for from the words the provider writes on each place of the table («Promotion - Championship»,
«Relegation»), read against the season's rules (``fbi.ai.context.REVIEWED_ZONES``). On 22-dic-2026 those words were compared with the zones
of the 124 active rulebooks, table by table:

* eight leagues had NO words at all - the four step-3 leagues of England, South Africa's Premiership, the Saudi First Division, the Slovak
  2. liga, Qatar's second tier - and no group table of the CAF Confederation Cup or of the two AFC Champions Leagues had any: a side's page
  and its chronicle gave its position and nothing else;
* eleven leagues that split (Scotland, Switzerland, Austria, Denmark's two, Bulgaria, Serbia, Cyprus, Slovakia, Czechia, Israel, Egypt)
  carried the words of the halves, which say which group a side would play in and not what its place gives (IA-297): the last of the
  table was told nothing of the relegation place it is in;
* one was WRONG: the provider words the 11th and the 12th of Hungary's NB I «Relegation»; the 11th plays a match against the runner-up of
  the second division to stay up (MLSZ, NB I 2026/27, points 9 and 10);
* the leader of four first divisions (the WSL, the Frauen-Bundesliga, Poland, Russia) had no words on its place and was told as any other
  side: «Dynamo es 1.º en la tabla», one point above Zenit.

In the nine days measured (15 to 24-dic-2026) 388 of 1,008 league sides were told their position and nothing else.

IA-499, the same day: the places abroad. No national regulation fixes them - they are the confederation's list and the federation's
decision -, so the rulebooks of the leagues above left them out, and those of six more were withheld because the provider words last season's
(``fbi.ai.context.WITHHELD_ZONES``). Read now where they are published: UEFA's lists for 2027/28 (Circulars 54/2026 and 66/2026), the Saudi
federation's and the J.League's decisions and CAF's regulations. Fourteen more leagues say their places, and three of those whose federation
has not shared them yet (the UAE, Qatar, Thailand) their title and their relegation only.

WHAT
----
A rulebook whose ``provider_zones`` lists the provider's tables (``fbi.competitions.rules.ToldTable``) says what each of their places gives.
``words`` turns them into words the reading of a table already knows (``fbi.ai.context.table_zones``), one per place, and
``fbi.competitions.standing_order`` puts them on the rows every reader of a table gets: the page of the competition, of the team and of the
match, the chronicle's packet, the reason of a pick. Nothing downstream changes: the same zones and places, the same Spanish and English.

* Only the tables a person listed, by the provider's name of each and its number of rows: any other table of the season keeps the
  provider's words, and is told only if it was reviewed (IA-375, IA-379).
* Only places the same file has as a zone (``CompetitionRules`` refuses the file otherwise). A place that depends on something the table does
  not show - how many go down from the division above, whether a licence comes - is left out by whoever writes the file.
* Counted from the table's first row, not by its rank: the provider ranks the second group of a split league 7 to 12 in some leagues
  and 1 to 6 in others.

Pure: the repository's rulebooks in, words out. No database, no clock, no model.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Final

from fbi.competitions import rules as rl

VERSION: Final = "zone-words-v1"

WORDS: Final[dict[str, str]] = {
    "title": "Title",
    "promotion": "Promotion",
    "promotion_playoff": "Promotion Play-offs",
    "next_phase": "Next Round",
    "relegation_playoff": "Relegation Play-offs",
    "relegation": "Relegation",
    "champions_league": "Promotion - Champions League",
    "europa_league": "Promotion - Europa League",
    "conference_league": "Promotion - Conference League",
    "libertadores": "Promotion - Copa Libertadores",
    "sudamericana": "Promotion - Copa Sudamericana",
    "concacaf_champions_cup": "Promotion - CONCACAF Champions Cup",
    "afc_champions_league": "Promotion - AFC Champions League",
    "caf_champions_league": "Promotion - CAF Champions League",
    "caf_confederation_cup": "Promotion - Confederation Cup",
}
"""Each place told, in words of the provider's kind: ``fbi.ai.context`` reads them as that zone and that exact place, in a table of any
combination of them (``tests/unit/test_zone_words_ia497.py`` reads every one of them back). The CAF Confederation Cup has no name of its own
among the reader's places: it is told as a place abroad (``continental``)."""


def told_table(league: int | None, season: int | None, label: str | None, teams: int, *, library: rl.Library | None = None
               ) -> rl.ToldTable | None:
    """The provider's table of that name and size in the active rulebook of the season, when the rulebook says what its places give."""
    if league is None or season is None or label is None:
        return None
    answer = (library or rl.library()).rules_for(int(league), int(season))
    if not isinstance(answer, rl.Coded) or answer.rules.provider_zones is None:
        return None
    return next((t for t in answer.rules.provider_zones.tables if t.covers(label, teams)), None)


def said_by_the_rulebook(league: int | None, season: int | None, *, library: rl.Library | None = None) -> bool:
    """Whether the active rulebook of the season says what the places of any of its tables give."""
    if league is None or season is None:
        return False
    answer = (library or rl.library()).rules_for(int(league), int(season))
    return isinstance(answer, rl.Coded) and answer.rules.provider_zones is not None


def words(table: rl.ToldTable, ranks: Iterable[int]) -> dict[int, str]:
    """The words of each rank of a table (``ranks``: every rank the provider gives it), only the ranks whose place gives something."""
    first = min(ranks, default=1)
    return {first + place - 1: WORDS[told] for place, told in table.by_place().items()}


def compared(told: Mapping[int, tuple[str, str | None]], rules: rl.CompetitionRules, teams: int) -> list[str]:
    """How the zones told of a table (rank -> zone and exact place, ``fbi.ai.context.row_zones``) differ from the ones of a league that is one
    table from the first round to the last, in Spanish, one sentence a place. Empty when they agree, and for a league that splits, a
    group stage or a file with a place that depends on something else at that end of the table: nothing is compared there."""
    ranked = [p for _t, p in rules.phases() if p.ranking is not None]
    if len(ranked) != 1 or ranked[0].format != "league" or (ranked[0].teams or teams) != teams:
        return []
    zones = ranked[0].zones
    out: list[str] = []
    for zone, kinds, name in (("relegation", {"relegation": "relegation", "relegation_playoff": "relegation_playoff"}, "abajo"),
                              ("promotion", {"promotion": "promotion", "playoff_place": "playoff"}, "arriba")):
        mine = [z for z in zones if z.kind in kinds]
        if not mine or any(z.conditional for z in mine):
            continue
        by_rules = {n: kinds[z.kind] for z in mine for n in z.positions(teams)}
        by_words = {rank: place or zone for rank, (z, place) in told.items() if z == zone}
        out.extend(f"{n}.º ({name}): {NAMES[by_words.get(n)]} en lo que se cuenta, {NAMES[by_rules.get(n)]} en el reglamento"
                   for n in sorted(set(by_rules) | set(by_words)) if by_rules.get(n) != by_words.get(n))
    return out


NAMES: Final[dict[str | None, str]] = {
    None: "nada", "relegation": "descenso directo", "relegation_playoff": "promoción por la permanencia", "promotion": "ascenso directo",
    "playoff": "playoff de ascenso"}


__all__ = ["VERSION", "WORDS", "compared", "said_by_the_rulebook", "told_table", "words"]
