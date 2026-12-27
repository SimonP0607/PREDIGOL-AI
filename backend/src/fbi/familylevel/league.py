"""The cards, the yellow cards and the shots of a match with the level of its competition (sixth axis, IA-575) and, the cards, with the past
meetings of its two teams (IA-580): ``family-league-v2``.

WHAT IT IS. The board of prices gives a reader PrediGol's probability beside each price (IA-571) when its line passed a test against the
matches of a year - ALL the competitions together. Read one by one (26-dec-2026: 18,590 matches of 93 competitions), the corners, the shots
on target and the goals are said as well in one as in another; the cards and the shots are not. More than 5.5 cards was said of 41.4 % of
the matches of the Spanish second division and happened in 51.5 % of 445; more than 4.5 of 39.1 % of the Bundesliga's and in 31.1 % of 286.
A reader of that league would have been told wrong with a line that «passes». The owner: «no tratar a todos los mercados por igual en todas
las ligas» (25-dec-2026).

So these three counts are stated once more with one thing on top of what they had: the mean of both sides multiplied by the level of the
competition (``fbi.familylevel.level.leagues_at``: what was observed over what was predicted in its matches of the last eighteen weeks,
the newer counting for more, held to one by sixty matches). The week, its record, the fit, the referee's multiplier of the cards and the pass
are those of the counts no family states (``fbi.familylevel.own``, in an edition of its own).

AND THE PAST MEETINGS (IA-580). The owner: «sus estadísticas, su cara a cara» (26-dec-2026). What the same two teams did in their other matches says
nothing of the goals nor of the corners that the statistics of each do not say already; of the cards and the yellow cards it says a little, and
those two are stated with it (``fbi.familylevel.pairs``). ``family-league-v1``, of the same day, was this without them.

WHO READS IT. The board of prices (``fbi.api.services.reader_lines``), one line at a time and only the lines that passed their test stated
this way: for a reader the cards, the yellow cards and the shots come from here and nowhere else. No pick, parlay or decision does. The
version with the week's level alone stays beside the family (IA-564): the owner's scoreboard compares the two and is not moved.

``FBI_FAMILY_LEAGUE`` = ``off`` (the default; anything not understood is ``off``) or ``shadow``.
"""

from __future__ import annotations

from typing import Final

from fbi.families import forecast as family
from fbi.familylevel import own

VERSION: Final = "family-league-v2"
"""The ``version`` of the rows in the forecast table: the board of prices asks for it by name."""
SWITCH: Final = "FBI_FAMILY_LEAGUE"
COUNTS: Final = ("cards_lines_ft", "yellow_ft", "shots_ft")
"""The counts whose level is not the same in every competition (measured: the corners and the shots on target show no difference)."""
SPECS: Final[tuple[family.Spec, ...]] = tuple(s for key in COUNTS for s in (*family.SPECS, *own.SPECS) if s.key == key)
EDITION: Final = own.Edition(
    VERSION, "-league",
    "{what} | Stated with the mean of each side multiplied by what was observed over what was predicted in the {days} days before the week, in "
    "every competition, and by the same of its own competition, held to one; the cards, with what the past meetings of the two teams had over "
    "what was to be expected of them (IA-575, IA-580, family-league-v2). Read by the board of prices, one measured line at a time.", leagues=True, pairs=True)


__all__ = ["COUNTS", "EDITION", "SPECS", "SWITCH", "VERSION"]
