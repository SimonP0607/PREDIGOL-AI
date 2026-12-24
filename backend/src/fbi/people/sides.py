"""Which side of a match a man was on (plan F3, ``sides-v1`` and ``sides-v2``): the lists that say it, and the ones the provider crossed.

The provider tells us who played a match twice: in the SQUAD SHEETS (``core.fixture_lineup_players``: who started, who sat on the
bench) and in the PLAYER STATISTICS (``core.fixture_player_stats``: what each one did). Both name a side, ``home`` or ``away``. They
agree almost always. In 202 of the 137,400 matches that have both - mostly of 2025, almost none since the spring of 2026 - the
provider gave EACH TEAM THE OTHER'S SHEET: Nashville's eleven under Inter Miami and the other way round, while the statistics of the
same match have every man on his own side. (The raw answer shows it: the lineup of team 9569 lists the players of team 9568, with the
right coach beside them; the statistics blocks are right.) The mistake is the provider's, it is made by whole sheets and never by
single men: of the 274,813 sheets that share men with the statistics, 274,367 agree on every man, 404 (both sheets of those 202
matches) disagree on all but one - none in between - and the other 42 differ on a single man, listed in BOTH sheets of his match.

So the rule is the one a person would apply:

* **The statistics win.** A man the statistics place is on the side they say, whatever his sheet says. (Measured against the club he
  played for in the matches around it, they are right in 97.7 % of the disagreements; the sheet, in the rest.)
* **A sheet the statistics turn round is the other side's.** When at least ``MIN_MEN`` of its men are in the statistics and at least
  ``APART_PERCENT`` of them are placed on the other side, the sheet is crossed: every man of it who is NOT in the statistics (a
  substitute who never got on, the matches the statistics miss for one man) is on the other side too.
* **A man in both sheets and not in the statistics is nowhere**: nothing says which side is his, and a wrong guess puts him in a
  club he never played for. A sheet with few men in the statistics is not turned on so little evidence.
* **A match with no statistics** says nothing of its own sheet, and about one in five recent matches has none. Its men do: ``sides-v2``.

A THIRD WITNESS: THE OTHER MATCHES OF THE SAME MEN (``sides-v2``, BE-136; decision 9 of the owner, 18-dic-2026)
------------------------------------------------------------------------------------------------------------
The rule above compares two lists of one match, so it is blind when one of them is missing (the qualifying rounds of the Conference League
of July 2025: sheets and no statistics) and when both are the wrong way round (the EFL Trophy of 6-oct-2026: Bradford's eleven under
Rotherham in the sheets AND in the statistics). It also trusts the statistics when they are the ones that came crossed (Manchester City -
Newcastle of 4-feb-2026: Haaland's «Newcastle»). What settles all of it is who those men play for in their other matches:

* **A man's witness** is his nearest other match with one of the two teams, against anybody else (a second leg between the same two is no
  witness: the provider crosses both): did he play it with the team this list puts him in, or with its rival?
* **A list is turned round** when at least ``MIN_MEN`` of its men have a witness and at least ``APART_PERCENT`` of them played for the
  rival, and neither of its two sides says otherwise (``VETO_MEN``). It is always the whole list, both teams: so is the provider's mistake.
* **The matches before are asked first**, and when enough men have one they decide alone: what is known at the kick-off. Only without them
  are the matches after looked at, and then the answer is known since the kick-off of the one that completed it (``Verdict.known_from``): a
  reader that asks what was known at a past moment must not use it before.
* **The sheets follow the statistics** of their match, once these are the right way round, by the rule above; without them, their own men.
* **The coaches** do not go with the men: the provider gets them right in 386 of the 391 matches with the sheets turned, and the other matches of the
  coach say when it does not (a final on neutral ground, mostly).
* **The events** name men too, and each kind of them - the goals, the cards, the substitutions, the video reviews - comes whole on one side or
  the other: in 371 of those 391 matches the substitutions are the other way round too, and the goals in 6. A kind
  is turned when the lists, once right, put its men on the other side. In a match with a list turned, one man is enough; in any other, the kinds
  turned must have ``MIN_MEN`` between them, and their men's other matches must answer for the lists: events against lists nothing answers for do not
  say which of the two is wrong. An own goal is filed under the team that gets it, so its man is expected on the other side.
* **The score has the last word.** When the goals, turned, would give the match to the team that lost it, no list of that match is turned: either the
  provider has the two TEAMS in the other order (Real Sociedad 0-1 Athletic, the cup final of 2021 that Real Sociedad won; UCD - Drogheda of 7-nov-2026) or
  the match that answers for those men is the wrong one (Volcan Club - La Passe, 2022). A person has to look at it (``Report.against_the_score``).

What the rules find is kept in ``core.side_corrections`` (``fbi.people.side_corrections``), one row per list of a match, and the provider's rows stay as
they came. Every reader takes the side from the views ``core.fixture_*_sided``.

Pure: the reads of the database are in ``fbi.people.side_corrections``.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from itertools import groupby
from typing import Final

VERSION: Final = "sides-v1"
"""The rule of the statistics over the sheet of the same match (``is_crossed``)."""
TURNED_VERSION: Final = "sides-v2"
"""That rule and the third witness (``judge``): the version of the rows of ``core.side_corrections``."""

MIN_MEN: Final = 5
"""Men of a sheet that must be in the statistics before the statistics may say the sheet is the other side's; and men of a list that must have
a witness."""
APART_PERCENT: Final = 80
"""Share (percent) of those men the statistics, or their witnesses, must place on the other side."""
VETO_MEN: Final = 3
"""Men of one side with a witness that are enough to say the list is not the other way round, whatever the other side's say."""

STATISTICS: Final = "statistics"
LINEUPS: Final = "lineups"
COACHES: Final = "coaches"
GOALS: Final = "goals"
CARDS: Final = "cards"
SUBSTITUTIONS: Final = "substitutions"
REVIEWS: Final = "reviews"
KINDS: Final[Mapping[str, str]] = {"Goal": GOALS, "Card": CARDS, "subst": SUBSTITUTIONS, "Var": REVIEWS}
"""The kinds of events (``core.fixture_events.event_type``), each a list of its own."""
BLOCKS: Final = (STATISTICS, LINEUPS, COACHES, *KINDS.values())
"""The provider's lists that name a side for each man, in the order they are judged."""

HOME: Final = "home"
AWAY: Final = "away"
SIDES: Final = (HOME, AWAY)

_OTHER: Final = {HOME: AWAY, AWAY: HOME}


def other(side: str) -> str:
    """The other side of the match."""
    return _OTHER[side]


def is_crossed(men: int, apart: int, *, least: int = MIN_MEN) -> bool:
    """Is a squad sheet the other side's? ``men`` of its men are in the statistics of the match and ``apart`` of them are placed there
    on the other side."""
    return men >= least and apart * 100 >= men * APART_PERCENT


@dataclass(frozen=True, slots=True)
class Witness:
    """One man of a list and what his other matches say of the side it puts him on."""

    side: str
    before: bool | None = None
    """In his last match with one of the two teams he played for the rival of the team this list puts him in (True), or for this one (False);
    None: he has none."""
    after: bool | None = None
    """The same of his next one."""
    after_at: datetime | None = None
    """Its kick-off."""


@dataclass(frozen=True, slots=True)
class Verdict:
    """What the witnesses of a list say, when there are enough of them."""

    men: int
    apart: int
    turned: bool
    """The list is the other way round; False: it is as it should be."""
    known_from: datetime
    """Since when that is known."""


Vote = tuple[str, bool]
"""(side, apart): a man with a witness."""


def _is_turned(votes: Sequence[Vote]) -> bool:
    """The whole list is the rival's: enough of its men say so, and most of those of each side that has some to say it."""
    if not is_crossed(len(votes), sum(apart for _, apart in votes)):
        return False
    by_side = [[apart for s, apart in votes if s == side] for side in SIDES]
    return all(2 * sum(his) > len(his) for his in by_side if len(his) >= VETO_MEN)


def judge(witnesses: Iterable[Witness], kickoff: datetime) -> Verdict | None:
    """Whether a list of a match that started at ``kickoff`` is the other way round; None when too few of its men have a witness. The matches
    before decide alone when they are enough. The order of the men does not matter."""
    men = list(witnesses)
    votes: list[Vote] = [(w.side, w.before) for w in men if w.before is not None]
    turned, since = _is_turned(votes), kickoff
    if len(votes) < MIN_MEN:
        later = sorted((w.after_at, w.side, w.after) for w in men if w.before is None and w.after is not None and w.after_at is not None)
        known = False
        for at, group in groupby(later, key=lambda x: x[0]):
            votes += [(side, apart) for _, side, apart in group]
            if len(votes) >= MIN_MEN and (not known or _is_turned(votes) != turned):
                known, turned, since = True, _is_turned(votes), at
    return Verdict(len(votes), sum(apart for _, apart in votes), turned, since) if len(votes) >= MIN_MEN else None
