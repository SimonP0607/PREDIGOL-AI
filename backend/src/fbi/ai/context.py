"""Football context computed from stored data - pure functions, no database, unit-tested.

Everything here is DATA or a deterministic INFERENCE from data, labelled as such where it is shown:

* rest and congestion: days since each side's previous match, matches in the last 14 days, the
  next match within 7 days (rotation risk is an inference, said as one). Read from the competitions
  we FOLLOW they are bounds, not facts: the real rest is at most the recorded one, the real number of
  matches at least the recorded one (plan F0, defect 10). Where a team's own list of matches in every
  competition was read recently (plan F4, ``fbi.competitions.team_calendar``) they are the team's real
  figures, and ``calendar_scope`` says which of the two readings a packet is;
* what the match is worth: the zones of the table (from the provider's own row descriptions -
  champions, continental places, relegation), the points to the nearest zone boundary above and
  below and the most the team can still gain; "settled" only when nothing the table gives can change for the
  team any more and the calendar it was counted on is whole (``nothing_left``, IA-347);
  for knockout rounds, the round itself;
* key players: from the season's minutes, goals, assists and rating of the team's own players -
  an absence is weighed by who is missing, never by how many;
* travel: the away side's own ground city and country against the venue's (no coordinates are
  stored, so no distance is ever claimed).
"""

from __future__ import annotations

import math
import os
import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime
from itertools import pairwise
from typing import Any, Final, Literal

from fbi.ai.reviewed_words import REVIEWED_WORDS
from fbi.competitions import zone_words
from fbi.competitions.reserves import has_own_name

# ── rest and congestion ──────────────────────────────────────────────────────

def rest_days(kickoff: datetime, previous: datetime | None) -> float | None:
    if previous is None:
        return None
    return round((kickoff - previous).total_seconds() / 86400, 1)


SHORT_REST_DAYS = 3.0
REST_GAP_DAYS = 3.0


def rest_flags(home_rest: float | None, away_rest: float | None) -> list[str]:
    """Inferences about rest, never facts about fitness - ASSUMING the calendar the rests were read from is complete."""
    flags: list[str] = []
    for side, rest, other in (("home", home_rest, away_rest), ("away", away_rest, home_rest)):
        if rest is not None and rest < SHORT_REST_DAYS:
            flags.append(f"{side}_short_rest")
        if rest is not None and other is not None and other - rest >= REST_GAP_DAYS:
            flags.append(f"{side}_rest_disadvantage")
    return flags


def rest_flags_recorded(home_rest: float | None, away_rest: float | None) -> list[str]:
    """The inferences about rest that stay true when the calendar is INCOMPLETE (plan F0, defect 10).

    The matches we know are those of the competitions we follow; a cup or a continental tie we do not follow is not
    there. The real rest is therefore at most the recorded one. "Short rest" holds (the real rest is shorter still);
    "X has three days less rest than Y" does not (Y's real rest may be as short as X's), so it is not claimed."""
    return [f"{side}_short_rest" for side, rest in (("home", home_rest), ("away", away_rest))
            if rest is not None and rest < SHORT_REST_DAYS]


CALENDAR_SCOPE: dict[str, Any] = {
    "scope": "tracked_competitions",
    "complete": None,
    "rest_days": "at_most",
    "matches_last_14d": "at_least",
    "next_match": "known_only",
    "note": ("Only the competitions this platform follows are certain to be in the calendar (a team's other competitions are "
             "in it only where its list was read, see home and away); a match in any other competition may be missing. So "
             "the real rest is at most rest_days, the real number of matches in 14 days is at least matches_last_14d, and "
             "a missing next_match does not mean there is none. Do not read a long rest as a fact, nor compare the two "
             "sides' rest."),
}
"""How to read the schedule block of a packet when nothing says the calendar is whole (``complete`` null in packet-v6, where
that was always the case; packet-v7 states it per side, see ``calendar_scope``)."""

CALENDAR_WHOLE_NOTE = (
    "The calendar is every competition the data provider lists for each team, read recently (home.fetched_at, "
    "away.fetched_at): rest_days, the matches in 7, 14 and 30 days and next_match count all of them, and outside_last_14d "
    "says how many of the fortnight's matches were in a competition this platform does not follow. Rest is counted from the "
    "kick-off of the previous match. A competition the provider does not list is still absent: present rest as what the "
    "calendar shows, not as a certainty.")
CALENDAR_MIXED_NOTE = (
    "Only a side whose calendar says complete: true (see home and away) has it whole: for it rest_days is exact and the "
    "matches in 14 days are all of them. For the other side the real rest is at most rest_days, the real number of matches "
    "at least the count, and a missing next_match does not mean there is none. Do not compare the two sides' rest.")


def calendar_scope(home: dict[str, Any], away: dict[str, Any]) -> dict[str, Any]:
    """How to read the schedule block of a packet (packet-v7, plan F4), from what is known of each side's calendar.

    ``home`` / ``away`` say whether the side's list was read recently and has no doubt in it (``complete``), why not
    (``reason``), when it was read (``fetched_at``) and how long before the packet (``age_hours``). The top-level words are
    the ones that hold for BOTH sides: "exact" only when both are whole; otherwise the bounds of ``CALENDAR_SCOPE``, which are
    true of an exact figure too (an exact rest is also "at most" itself)."""
    whole = bool(home.get("complete")) and bool(away.get("complete"))
    block = dict(CALENDAR_SCOPE)
    block["complete"] = whole
    block["home"], block["away"] = dict(home), dict(away)
    if whole:
        block.update(scope="provider_calendar", rest_days="exact", matches_last_14d="exact", next_match="listed",
                     note=CALENDAR_WHOLE_NOTE)
    elif home.get("complete") or away.get("complete"):
        block["note"] = CALENDAR_MIXED_NOTE
    return block


# ── what the match is worth ──────────────────────────────────────────────────

@dataclass(frozen=True, slots=True)
class TableRow:
    team_id: int
    rank: int
    points: int
    played: int
    description: str | None


@dataclass(frozen=True, slots=True)
class Stakes:
    team_id: int
    rank: int
    zone: str | None
    gap_up: int | None
    """Points to the last team of the better zone (None: already in the best zone)."""
    gap_down: int | None
    """Points above the first team of the worse zone (None: no worse zone below)."""
    remaining: int | None
    max_gain: int | None
    settled: bool | None
    """Nothing the table gives can change for the team any more (``nothing_left``, IA-347); None when that cannot be known - the
    remaining games are unknown, or they are not a whole calendar of the table (``whole_calendar``)."""
    pressure: str
    """title | europe | relegation | promotion | playoff | mid_table | settled | unknown - an inference: the zone the team is in,
    or the nearest zone boundary within ``NEAR_POINTS`` that it can still reach."""
    zone_above: str | None = None
    """The kind of the nearest better zone (the one ``gap_up`` measures to)."""
    zone_below: str | None = None
    """The kind of the nearest worse zone (the one ``gap_down`` measures to)."""
    places: Places | None = None
    """stakes-v6 (IA-267): the concrete places and the title race; None while ``FBI_CONTEXT_PLACES`` is off."""
    measured: Mapping[str, TableRow] = field(default_factory=dict, compare=False, repr=False)
    """IA-515: the rows of the table this reading was measured on - the side's own (``me``) and those of the clubs its distances are
    measured to: the last club of the zone above (``above``: ``gap_up``), the first of the zone below (``below``: ``gap_down``), the
    first of the table (``leader``: ``Places.leader_gap``) and, for the first, the second (``second``: ``Places.lead``). NEVER in
    ``as_json``: one key more in ``stakes`` would move the hash of every reader of the packet. What they say rides it in a block only
    code reads (``games``)."""

    def as_json(self) -> dict[str, Any]:
        out: dict[str, Any] = {"rank": self.rank, "zone": self.zone, "gap_up": self.gap_up, "gap_down": self.gap_down,
               "zone_above": self.zone_above, "zone_below": self.zone_below, "remaining": self.remaining,
               "max_gain": self.max_gain, "settled": self.settled, "pressure": self.pressure, "rule": STAKES_RULE}
        if self.places is not None:
            out["places"] = self.places.as_json()
        return out

    def games(self, rival: int | None = None) -> dict[str, Any]:
        """IA-515: the side's matches played (``played``) and how many MORE than it each club its distances are measured to has played
        (``GAMES_LINES``: the side's «games in hand» when positive, that club's when negative; None where there is no such club) - and
        which of those clubs is ``rival``, the other side of the match (``rival``: the keys)."""
        me = self.measured.get("me")
        out: dict[str, Any] = {"played": None if me is None else me.played}
        for key in GAMES_LINES:
            row = self.measured.get(key)
            out[key] = None if row is None or me is None else row.played - me.played
        out["rival"] = [key for key in GAMES_LINES if (row := self.measured.get(key)) is not None and row.team_id == rival]
        return out


GAMES_LINES: Final = ("above", "below", "leader", "second")
"""IA-515: the clubs a side's distances are measured to (``Stakes.measured``)."""


@dataclass(frozen=True, slots=True)
class Places:
    """stakes-v6 (IA-267, second audit C-04): what exactly a place of the table gives, and whether the title is within reach.

    ``place`` / ``place_above`` / ``place_below``: the concrete place of the team's own zone and of the zones next to it (``PLACE_CODES``):
    the competition a continental zone leads to (Champions League, Europa League, Conference League, Libertadores, Sudamericana...), read
    from the provider's own words; ``continental`` when the words do not name it and nothing in the table settles it. Never guessed.
    ``leader_gap``: points behind the first (0 for the leader); ``lead``: the leader's points over the second. ``title_race``: a
    first division, the first place within ``TITLE_GAP`` points and still reachable, or held by no more than ``NEAR_POINTS``.
    ``pressure``: v5's, except that a team in the title race reads ``title`` - Bayern 2nd, one point behind Dortmund with 23 rounds
    to play, read «pelea plazas internacionales» on 3 Dec 2026 (stakes-v5 stops at the zone the team is in)."""

    place: str | None
    place_above: str | None
    place_below: str | None
    leader_gap: int | None
    lead: int | None
    title_race: bool
    pressure: str
    pressure_place: str | None
    """The concrete place ``pressure`` is about when it is a continental fight: the own zone's, or the one above when the team is outside."""

    def as_json(self) -> dict[str, Any]:
        return {"rule": PLACES_RULE, "place": self.place, "place_above": self.place_above, "place_below": self.place_below,
                "leader_gap": self.leader_gap, "lead": self.lead, "title_race": self.title_race, "pressure": self.pressure,
                "pressure_place": self.pressure_place}


PLACES_RULE = "stakes-v6"
TITLE_GAP: Final = 3
"""A team that is not first is in the title race when it is one win or less behind the leader (and the points are still to play): six
points read the whole top half of a table at round 11 as title contenders."""
PLACE_CODES = ("title", "ucl", "uel", "uecl", "libertadores", "sudamericana", "concacaf_cl", "leagues_cup", "afc_cl", "caf_cl",
               "continental", "promotion", "playoff", "relegation", "relegation_playoff")
"""The concrete places of stakes-v6. ``continental``: a place abroad whose competition the provider does not name."""
_NAMED: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\bafc\b"), "afc_cl"), (re.compile(r"\bcaf\b"), "caf_cl"), (re.compile(r"\bconcacaf\b"), "concacaf_cl"),
    (re.compile(r"\bleagues cup\b"), "leagues_cup"), (re.compile(r"\bconference\b"), "uecl"), (re.compile(r"\beuropa\b"), "uel"),
    (re.compile(r"\bsudamericana|sulamericana\b"), "sudamericana"), (re.compile(r"\blibertadores\b"), "libertadores"),
    (re.compile(r"\bchampions\b"), "ucl"))
"""Checked in this order: «AFC Champions League» is not the UEFA one, «Conference League» never the Champions League."""
PLACES_SWITCH: Final = "FBI_CONTEXT_PLACES"
PlacesMode = Literal["off", "shadow", "on"]


def places_mode(env: Mapping[str, str] | None = None) -> PlacesMode:
    """``FBI_CONTEXT_PLACES`` (IA-267): ``off`` (default, any other word) - stakes-v5 only; ``shadow`` - the packet also carries stakes-v6
    (``Places``) and nothing a reader sees changes; ``on`` - the reading and Inicio read stakes-v6."""
    word = (os.environ if env is None else env).get(PLACES_SWITCH, "off").strip().lower()
    return "on" if word == "on" else "shadow" if word == "shadow" else "off"


_REGIONAL = re.compile(r"\b(?:gulf|arab club|asean|cosafa|cecafa|uncaf|caribbean (?:club|cup)|central american)\b|\bafc champions league 2\b|\bacl ?2\b"
                       r"|\bafc (?:challenge league|cup)\b|\bconfederation cup\b")
"""IA-289: a regional cup («Gulf Club Champions League», «Arab Club Champions Cup») or the AFC's second competition («AFC Champions League
2») is a place abroad, but not the Champions League it shares words with: ``continental``. IA-605: nor is a confederation's second or third
one - the 3rd of Morocco, Algeria and Tunisia («CAF Confederation Cup (Qualification)») read as a place of the CAF Champions League."""
_OWN_CL: Final[dict[str, str]] = {"AFC": "afc_cl", "CAF": "caf_cl", "CONCACAF": "concacaf_cl"}


def named_place(description: str | None, confederation: str | None = None) -> str | None:
    """The competition a provider's zone names, or None when it names none. IA-289: read in the competition's own ``confederation``
    when it is known - the Champions, Europa and Conference League are UEFA's, so outside UEFA «Champions League» is that
    confederation's own (AFC, CAF, CONCACAF) and anything else ``continental``; a regional cup is ``continental``."""
    d = (description or "").lower()
    code = next((code for rx, code in _NAMED if rx.search(d)), None)
    if code is not None and _REGIONAL.search(d):
        return "continental"
    if code in ("ucl", "uel", "uecl") and confederation is not None and confederation != "UEFA":
        return _OWN_CL.get(confederation, "continental") if code == "ucl" else "continental"
    return code


def place_of(description: str | None, kind: str | None, *, named_in_table: frozenset[str], uefa: bool,
             confederation: str | None = None, direct_up: frozenset[str] = frozenset()) -> str | None:
    """The concrete place of a zone (stakes-v6): its kind made precise. A continental zone the words do not name is ``continental``.
    IA-293: it was the Conference League in a UEFA table that named the other two; on 5 Dec 2026 Ligue 1's 4th («Qualifying») goes to the
    Champions League qualifiers, and that inference made it «Conference League». A place is named only when the provider names it.
    ``named_in_table`` and ``uefa`` are kept for the callers. IA-303: ``direct_up`` - the leagues the table sends teams to straight away
    («Promotion - Eredivisie», no phase): beside them «Promotion - Eredivisie (Promotion)» is the promotion play-off. IA-316: so is any
    «Promotion - X (Promotion)» beside a straight promotion, whatever X names."""
    d = (description or "").lower().strip()
    if _PLAY_OUT.search(d):
        return "relegation_playoff"  # IA-303: «Serie B (Play Out)», the 16th and 17th play it to stay up
    if kind is None or kind in ("other",):
        return None
    if split_group(d):
        return "title" if kind == "title" else None  # IA-297: a half of a split table is no place (see ``split_group``)
    if kind == "relegation":
        return "relegation_playoff" if _knockout(d) or _OWN_RELEGATION.fullmatch(d) else "relegation"
    if kind == "promotion":
        parsed = _promotion_to(d)
        if parsed is not None and parsed[1] == "promotion" and direct_up:
            # IA-303: Eerste Divisie 3rd-8th, Liga Portugal 2's 3rd - beside a straight «Promotion - X». IA-316: also when the play-off is
            # worded with the own league («Promotion - Challenger Pro League (Promotion)», Belgium 2nd-5th beside «Promotion - Jupiler Pro
            # League»): four teams cannot all go up straight where the table sends one
            return "playoff"
        return "playoff" if _knockout(d) else "promotion"  # IA-297: the promotion play-offs are not a promotion place
    if kind in ("title", "playoff"):
        return kind
    if kind == "europe":
        parsed = _promotion_to(d)
        if parsed is not None and not INTERNATIONAL.search(parsed[0]) and (_knockout(parsed[1]) or _GROUP.search(parsed[1])):
            # IA-297: the own league's play-off for a place abroad (Eredivisie 4th-7th), not the place itself. IA-302: so is the own
            # league's group for it («Promotion - Super League (Conference League Group)», Greece 5th-8th: four teams, one place)
            return "playoff"
        named = named_place(d, confederation)
        return named if named is not None else "continental"
    return None


_SPLIT: Final = re.compile(r"\b(?:championship|relegation|promotion|title)\s+(?:group|round)\b|\bplacement\s+(?:group|round|matches)\b")
"""IA-297: the provider's words for the two halves of a table that splits («Promotion - Premiership (Championship Group)», «Premiership
(Relegation Group)», «Bundesliga (Championship Round)»). IA-356: and for the part between them when it splits in three - Ecuador's 7th
to 10th («Promotion - Liga Pro (Placement Group)»), the Czech Liga's («Placement Matches»). IA-605: and for the upper half of a second
division, Israel's («Promotion - Leumit League (Promotion Group)», the 1st to the 8th: two go up)."""
_PLAY_OUT: Final = re.compile(r"\bplay[\s-]?outs?\b")
"""IA-303: Italy's «Play Out» - the relegation play-off between the 16th and the 17th."""
_GROUP: Final = re.compile(r"\bgroup\b")
"""IA-302: a phase that is a group of the own league («(Conference League Group)»)."""
_OWN_RELEGATION: Final = re.compile(r"(?!relegation\b)[^()]+\(\s*relegation\s*\)")
"""IA-297: «Eredivisie (Relegation)», «Liga Portugal (Relegation)», «Bundesliga (Relegation)» - the own league's relegation play-off (the
16th against a second division's team), never the direct relegation that «Relegation - Eerste Divisie» is."""


def split_group(description: str | None) -> bool:
    """IA-297 (C-04 review, 5 Dec 2026): a zone that is one half of a table that splits. Scotland's 2nd to 6th («Championship Group») were
    told a continental place and its 7th to 12th («Relegation Group») relegation: the half says which group a team plays after the split,
    not which places it reaches - only the 12th goes down and the Europe places depend on the cup. Nothing is said rather than something
    false: no place, and the pressure is not inferred from the half (``places``). IA-299: the same in stakes-v5, which the reading reads -
    the readers' chronicles of 5 Dec 2026 told Aberdeen (8th) and Motherwell (7th) «en zona de descenso» and Dundee Utd (6th) «en una
    plaza internacional»; 13 tracked leagues use these words (Austria, Bulgaria, Cyprus, Ecuador, Egypt, Greece, Israel, Romania,
    Scotland, Serbia, Slovakia, South Korea)."""
    return bool(_SPLIT.search((description or "").lower()))


def abroad_group(description: str | None) -> bool:
    """IA-356: the own league's group, or play-off, for a place abroad - Greece's and Bulgaria's 5th to 8th, «Promotion - Super League
    (Conference League Group)», «Promotion - efbet League (Conference League Group)». In a league that splits it is one of its parts: the
    readers' chronicles of 6 and 12-dic-2026 told «Kalamata es octavo, en las plazas internacionales, con un punto de margen sobre la zona
    de descenso» and «Spartak Varna ocupa la séptima posición, en la zona de plazas internacionales» - the four play for one place at most,
    and the 9th's zone is the group that plays for staying up, not the places that go down."""
    parsed = _promotion_to((description or "").lower().strip())
    if parsed is None:
        return False
    target, phase = parsed
    return not INTERNATIONAL.search(target) and bool(INTERNATIONAL.search(phase)) and bool(_GROUP.search(phase) or _knockout(phase))


def split_part(description: str | None, *, splits: bool) -> bool:
    """IA-356: a zone that is one of the parts of a league that splits - a half (``split_group``) or, in a table that splits
    (``splits``), the own league's group for a place abroad (``abroad_group``). A side outside it is at no distance from a zone there."""
    return split_group(description) or (splits and abroad_group(description))


_HALVES: Final = (re.compile(r"(?:promotion\s+)?play[\s-]?offs?"), re.compile(r"relegation play[\s-]?offs?"))
_MIDDLE: Final = re.compile(r"placement (?:matches|group|round)")
"""IA-356: the part between the two halves of a table that splits in three (the Czech Liga's 7th to 10th, «Placement Matches»)."""


def split_table(descriptions: Iterable[str | None]) -> bool:
    """IA-309 (readers' chronicles of 6 Dec 2026): Denmark's Superliga words the two halves it splits into at the end of the regular season
    «Play-offs» (1st-6th) and «Relegation Playoffs» (7th-12th); stakes-v5 read «Aarhus (7th) y Randers (10th), ambos en zona de descenso» and
    «Horsens, octavo, en zona de descenso». A table every team of which is in one of exactly these two halves is a split table: as
    ``split_group``, only the leader keeps its title and the rest is not inferred. Serie A's 6th («Play-offs») is no such table - it has
    other zones and teams without any. IA-316 (C-04 audit, 6 Dec 2026): Denmark's 1. Division words its halves «Promotion Play-offs» and
    «Relegation Playoffs»; v5 read the 1st-6th «promotion» and the 7th-12th «en zona de descenso», v6 «playoff» and «relegation_playoff».

    IA-356 (readers' chronicles of 5 to 12-dic-2026): the Czech Liga splits in THREE after its 30th round - the 1st to 6th play for the
    title («Play-offs»), the 7th to 10th among themselves («Placement Matches»), the 11th to 16th for staying up («Relegation Play-offs»:
    only the 16th goes down straight and the 14th and 15th play off). Read as two zones and a gap, it told «Hradec Králové es 11.º,
    dentro de la zona de descenso», «Pardubice ocupa el 12.º puesto, en zona de descenso» and «Jablonec ... a seis puntos de esa zona».
    A part between the halves (``_MIDDLE``) makes no other table of it: still every team in one of the parts, and both halves there."""
    words = [(d or "").lower().strip() for d in descriptions]
    if len(words) < 8 or not all(words):
        return False
    kinds = set(words)
    top = {k for k in kinds if _HALVES[0].fullmatch(k)}
    low = {k for k in kinds if _HALVES[1].fullmatch(k)}
    middle = kinds - top - low
    return len(top) == 1 and len(low) == 1 and len(middle) <= 1 and all(_MIDDLE.fullmatch(k) for k in middle)


_LOWER_PART: Final = re.compile(r"\b(?:relegr?ation|descenso|placement|qualifying round)\b")
_LOWER_STAGE: Final = re.compile(r"\b(?:europe(?:an)?|europa league|conference league)\b.*\b(?:group|round|play[\s-]?offs?)\b"
                                 r"|\bplay[\s-]?o(?:ff|ut)s?\b")
_FIRST_PART: Final = re.compile(r"\b(?:championship|title|campeonato)\b")
"""IA-352: the words of a table that is a lower part of a league that has split. ``_LOWER_PART``: in the table's name or its stage's
(«Liga Pro: Relegation Group», «Relegration Group» - the provider's own spelling of Finland's -, «Liga Pro: Placement Group»;
and «Qualifying Round», the name five lower parts of past seasons carry - Greece's, Bulgaria's, Belgium's two and Ecuador's, each
counted from 1 while its first side is 7th to 10th of the season's bigger table: read on 12-dic-2026 by the STRUCTURE of the tables).
``_LOWER_STAGE``: in the stage's own name alone, without the competition's, which may itself say «Europa» or «Conference» («Jupiler
Pro League: Europe Play-offs», a «Conference League Group»), unless it is the first part (``_FIRST_PART``: «Championship Play-offs»)."""


def part_ranked_anew(row: Mapping[str, Any], rank: int) -> bool:
    """IA-352: whether the side's table is a lower part of a league that has split and its positions may start again at 1. The
    provider files such parts both ways: Ecuador's «Liga Pro: Relegation Group» keeps the league's own positions (11 to 16) and its
    «Placement Group» too (7 to 10); Finland's «Relegration Group» counts its six sides from 1 (both read from the provider's tables,
    6 and 11-dic-2026) - there the 7th of the league is filed 1st, and «es 1.º en la tabla» would be told of it. ``row`` is the
    side's row of the packet's ``standings``: the table's name (``group``), its stage's (``stage``) and how many sides it has
    (``teams``). In a lower part by its name, a position within the number of its sides may be the part's own count, and is not
    told - the zone and the distances, which are the part's own too, are. (A «Championship Group» is the top of its league: its
    positions are the league's.)"""
    group, stage = str(row.get("group") or "").lower(), str(row.get("stage") or "").lower()
    own = f"{group.rsplit(':', 1)[1] if ':' in group else ''} {stage}"
    if not (_LOWER_PART.search(f"{group} {stage}") or (_LOWER_STAGE.search(own) and not _FIRST_PART.search(own))):
        return False
    teams = row.get("teams")
    return not isinstance(teams, int) or isinstance(teams, bool) or rank <= teams


_RESERVE: Final = re.compile(r"^jong\s+\S|\s(?:b|ii|u19|u21|u23|reserves?)$")
NOT_RESERVES: Final = frozenset({"willem ii"})
"""Club names that only look like a reserve side («Willem II» is a club of its own)."""


def reserve_team(name: str | None) -> bool:
    """IA-312: a club's second team - «Sporting CP B», «Real Sociedad II», «Jong Ajax», «KAA Gent II», «Chelsea U21» - by the words its
    name carries, or by the name when it carries none («FC Liefering», IA-510: ``fbi.competitions.reserves``). Pure."""
    n = " ".join((name or "").lower().split())
    return bool(n) and n not in NOT_RESERVES and (_RESERVE.search(n) is not None or has_own_name(n))


RESERVES_GO_UP: Final[frozenset[tuple[int, int]]] = frozenset({(435, 2026), (436, 2026), (138, 2026), (942, 2026), (943, 2026)})
"""IA-605: the league seasons whose reserve sides take a promotion place as any other side: a third division whose reserve sides are all of
clubs of the first, so that going up still leaves them below their first team. Primera Federación 2026-27 (RFEF, rules of the competition,
art. 11: a reserve side does not go up when its first team is in the Segunda or falling to it; the first teams of its five are in LaLiga)
and Serie C 2026-27 (FIGC, C.U. 222/A: a second team may go up to Serie B and never to its first team's division; the three are of Serie A
clubs). Read on 27-dic-2026; the first teams' divisions, from their matches of the season."""


def cannot_go_up(name: str | None, league_season: tuple[int, int]) -> bool:
    """Whether a side takes no promotion place in that league season: a reserve side (``reserve_team``), except where it may go up
    (``RESERVES_GO_UP``). Pure."""
    return league_season not in RESERVES_GO_UP and reserve_team(name)


def without_promotion(st: Stakes) -> Stakes:
    """IA-312 (third v4 sample for the owner, 6-dic-2026): a reserve side cannot go up to its first team's league - «Benfica B juega por
    el ascenso», «Sporting CP B (1.º) en zona de ascenso», Jong Ajax, Jong AZ and KAA Gent II read «promotion» in the packets of three days.
    The table's words are about the RANK, not the team: for a reserve side the promotion zone, the distance to it and the fight for it are
    not told (``unknown``); relegation and the rest stay as they are. Its play-offs are the promotion's too (a second division's play-offs,
    read ``promotion`` by stakes-v5)."""
    up, above, below = st.zone == "promotion", st.zone_above == "promotion", st.zone_below == "promotion"
    if not (up or above or below or st.pressure == "promotion"):
        return st
    places = st.places
    if places is not None:
        places = replace(places, place=None if up else places.place, place_above=None if above else places.place_above,
                         place_below=None if below else places.place_below,
                         pressure="unknown" if places.pressure == "promotion" else places.pressure,
                         pressure_place=None if places.pressure == "promotion" else places.pressure_place)
    return replace(st, zone=None if up else st.zone, gap_up=None if above else st.gap_up, zone_above=None if above else st.zone_above,
                   gap_down=None if below else st.gap_down, zone_below=None if below else st.zone_below,
                   pressure="unknown" if st.pressure == "promotion" else st.pressure, places=places)


STAKES_RULE = "stakes-v5"
NEAR_POINTS = 6
"""stakes-v2 (13 Oct 2026): a zone boundary presses a team outside the zones when it is within two wins and still
reachable. stakes-v1 pressed on any reachable boundary: at round 10 of 38 every team of a 20-team table read as
fighting relegation - the 8th, level on points with the play-off places, too - and a narrative wrote that both
teams "were in the relegation zone".

stakes-v3 (7 Nov 2026): the kind of a zone also depends on the table's level and on the rank. In a first division
(a table with a relegation zone AND continental places) the provider's "Play-offs" (Serie A, 6th) and "Qualifying"
(Bundesliga, 6th) are international places, never a promotion; "title" is only the first place - the other places of
the "Champions League league stage" are international places - and a league that words the same places as "Promotion
- Champions League (League phase)" (LaLiga) reads the same as one that does not. Before, "Frosinone (6th) is in the
promotion zone" and "Dortmund (2nd) is in the title zone" were written about first-division tables. Other tables
(second divisions, cups, groups) keep the stakes-v2 reading.

stakes-v4 (8 Nov 2026): a zone the provider words "Promotion - <the table's own league> (...)" is the league's own next
phase, not a promotion: the liguilla of the Liga MX ("Promotion - Liga MX (Apertura - Play Offs: Quarter-finals)", the first
eight places) is a "playoff". Before, "Pumas (11th) fights for promotion" was written about a league with no promotion. The
league is the name of the table's group before the colon ("Liga MX: Apertura"); without it the reading is the one of v3.

stakes-v5 (8 Nov 2026): v4 read too much. Read against the 41 league tables PrediGol held that day, the same wording
"Promotion - <own league> (...)" is also the promotion play-offs of a division that sends teams up (Championship, Serie B,
League One, League Two, J3: "Promotion - Championship (Play Offs: Semi-finals)"), the Conference League play-offs of a first
division (Eredivisie) and the group that plays for the title (Greece, Austria, Scotland, Egypt): v4 made all of them a
"playoff" - and dropped them from what Inicio counts as at stake. v5 reads each zone with what its whole table says
(``TableZones``): the competition a "Promotion - X (phase)" names and its phase; whether the table sends teams down,
sends teams up to another league and has places abroad - the competition names as whole words, so "Championship" is not
"Champions" (v3 read League One's "Promotion - Championship" as international places, and the Championship's play-offs too).
Up to another league, or through a promotion phase, is a promotion; the own league's play-offs are a promotion in a table
that sends teams up and a "playoff" in one that sends nobody up (Liga MX, MLS, A-League, NWSL); a phase abroad is
international places; a championship group is the title for its first place and international places for the rest; the
knock-out round of a competition's own league phase (Champions League, Europa League, a cup's groups) is a "playoff"; and
bare play-offs, a post season or a knock-out phase in a table that sends nobody up (Denmark, Colombia, Argentina) are a
"playoff", never a promotion. No league name is needed: the group key is not read. The default reading of ``zone_kind``
(no table) stays the v3 one - ``fbi.intel.scenarios`` still reads with it."""

CONTINENTAL = ("champions", "europa", "conference", "libertadores", "sudamericana", "concacaf", "afc")
"""The names of the continental competitions a first-division table sends teams to."""


def is_top_flight(descriptions: Iterable[str | None]) -> bool:
    """A first-division table: it has a relegation zone and places in a continental competition. A second division sends
    teams up to another league, a cup or a group table sends nobody down, and neither is read as a first division."""
    texts = [d.lower() for d in descriptions if d]
    return (any("relegation" in d or "descenso" in d for d in texts)
            and any(name in d for d in texts for name in CONTINENTAL))


INTERNATIONAL = re.compile(r"\b(?:champions|europa|conference|libertadores|sudamericana|concacaf|afc|leagues cup|"
                           r"club world cup|confederation cup)\b")
"""stakes-v5: the competitions abroad a table can send a team to, as whole words - «Championship» is not «Champions»."""
TITLE_WORDS = re.compile(r"\b(?:champions|libertadores|title|winners?)\b")
KNOCKOUT_WORDS = ("play-off", "playoff", "play off", "post season", "knockout", "round of", "final")
"""A phase played after the table: play-offs, a post season, a knock-out round («1/8-finals», «Round of 32»). IA-316: a final too -
Argentina's Primera Nacional sends each group's winner to the «Super final» for the first promotion (its loser goes on to the play-offs),
read as a straight promotion before."""


def _promotion_to(description: str) -> tuple[str, str] | None:
    """«promotion - liga mx (apertura - play offs: quarter-finals)» -> ("liga mx", "apertura - play offs: quarter-finals"):
    the competition a zone sends its teams to and the phase it names; None for a zone not worded «Promotion - X»."""
    head, sep, rest = description.partition(" - ")
    if not sep or head.strip() != "promotion":
        return None
    target, _, phase = rest.partition("(")
    return target.strip(), phase.strip().rstrip(")").strip()


def _knockout(text: str) -> bool:
    return any(word in text for word in KNOCKOUT_WORDS)


@dataclass(frozen=True, slots=True)
class TableZones:
    """What a whole table says about its zones (stakes-v5): read once, it decides what each of them is."""

    top_flight: bool
    """It sends teams down AND has places abroad (``INTERNATIONAL``, whole words). IA-497: or a title, in the words of a rulebook
    (``fbi.competitions.zone_words``: the champion of a first division; a second division's first place reads as a promotion)."""
    relegation: bool
    """It sends teams down."""
    sends_up: bool
    """It sends teams up to another league: a bare «Promotion…» zone, or «Promotion - X» with no phase or a promotion one."""
    targets: frozenset[str]
    """Every X of its «Promotion - X (…)» zones (lower case)."""
    split: bool = False
    """IA-356: every team of it is in one of the parts a league splits into (``split_table``)."""


_OWN_TITLE: Final = zone_words.WORDS["title"].lower()
"""IA-497: the word a rulebook writes on the champion's place (the provider writes no such word on any table read until 22-dic-2026)."""


def table_zones(descriptions: Iterable[str | None]) -> TableZones:
    """The table-wide facts ``zone_kind`` needs to read one zone of the table (stakes-v5)."""
    given = list(descriptions)
    texts = [d.lower().strip() for d in given if d]
    relegation = any("relegation" in d or "descenso" in d for d in texts)
    abroad = any(INTERNATIONAL.search(d) or d == _OWN_TITLE for d in texts)
    targets: set[str] = set()
    sends_up = False
    for d in texts:
        if "relegation" in d or "descenso" in d:
            continue
        parsed = _promotion_to(d)
        if parsed is None:
            sends_up = sends_up or d.startswith("promotion")
            continue
        target, phase = parsed
        targets.add(target)
        if not INTERNATIONAL.search(target) and (not phase or "promotion" in phase):
            sends_up = True
    return TableZones(relegation and abroad, relegation, sends_up, frozenset(targets), split_table(given))


_BARE_PLAYOFFS: Final = re.compile(r"play[\s-]?offs?")
"""IA-356: play-offs and nothing else - no round, no competition, no promotion."""


_DEFEND_PLAYOFF = re.compile(r"[^()]+\(promotion\s*-\s*play\s*-?\s*offs?\)")
"""IA-289: «League One (Promotion - Play Offs)» WITHOUT the «Promotion - » head is, for the team that has it, the play-off it plays to
keep its place in that league (the 9th of Scotland's League One against League Two's 2nd to 4th): a relegation play-off. With the
head («Promotion - League One (Promotion - Play Offs)») it is the way up, as before."""


def _zone_kind_v5(d: str, rank: int | None, table: TableZones) -> str:
    """stakes-v5: one zone of a table, read with what the whole table says (see ``STAKES_RULE``'s notes)."""
    if "relegation" in d or "descenso" in d:
        return "relegation"
    if _PLAY_OUT.search(d):
        # IA-369: Italy's «Serie B (Play Out)» - the 16th and the 17th play it to stay up; the loser goes down. It read «other», so
        # the 16th was told «es 16.º en la tabla» with no zone, and the 14th, one point above it, only its distance to the play-off
        # places (13-dic-2026). A relegation play-off is a relegation zone, as Ligue 1's «Relegation Playoffs» or Portugal's «Liga
        # Portugal (Relegation)» are; stakes-v6 already words its place (``place_of``: ``relegation_playoff``)
        return "relegation"
    if _DEFEND_PLAYOFF.fullmatch(d) and not d.startswith("promotion") and not INTERNATIONAL.search(d):
        return "relegation"
    first = table.top_flight and rank == 1 and bool(TITLE_WORDS.search(d))
    parsed = _promotion_to(d)
    if parsed is not None:
        target, phase = parsed
        if INTERNATIONAL.search(target):
            if _knockout(phase) and not table.relegation and len(table.targets) == 1:
                return "playoff"  # the knock-out round of the competition's own league phase (Champions League)
            return "title" if first else "europe"
        if INTERNATIONAL.search(phase):
            return "europe"  # «Promotion - Eredivisie (Conference League - Play Offs)», «(Conference League Group)»
        if not phase or "promotion" in phase:
            return "promotion"  # up to another league, straight or through its promotion play-offs
        if table.sends_up:
            return "promotion"  # the own league's play-offs of a division that sends teams up (Championship, Serie B)
        if "championship" in phase:
            return "title" if rank == 1 else "europe"  # the group that plays for the title (Greece, Austria, Scotland)
        return "playoff"  # the own league's next phase in a league that sends nobody up (Liga MX, MLS, A-League)
    if first:
        return "title"
    if "promotion" in d and INTERNATIONAL.search(d):
        return "europe"
    if TITLE_WORDS.search(d):
        return "europe" if table.top_flight and (rank is None or rank != 1) else "title"
    if re.search(r"\b(?:europa|conference|sudamericana)\b", d):
        return "europe"
    if table.top_flight and ("play-off" in d or "playoff" in d or "qualif" in d) and "promotion" not in d:
        return "europe"
    if "promotion" in d:
        return "promotion"  # «Promotion», «Promotion Play-offs»
    if _knockout(d) or "next round" in d:
        if not table.sends_up and table.relegation and not table.split and _BARE_PLAYOFFS.fullmatch(d):
            # IA-356: bare «Play-offs» in a league that sends teams down and does not split - Poland's 4th and 5th, Hungary's 1st to 3rd
            # (read on 12-dic-2026). Neither league has a phase after its rounds (the Ekstraklasa plays 34 and its 4th goes to the
            # Conference League; the NB I plays 33): the readers' chronicles told «Pogoń ... pelea por una plaza de playoff», «Ferencváros
            # ... juega por una plaza de playoff» and the table told by code «pelea por un puesto en la siguiente fase del torneo». What
            # the words are for is not known: nothing is said rather than something false
            return "other"
        return "promotion" if table.sends_up else "playoff"  # Denmark «Play-offs», Colombia «Post season qualification»
    if "qualification" in d:
        # IA-289: a bare qualification is a way up only in a table that sends teams up; in a first division whose words the provider
        # abbreviates («EL Qualification», Poland) it was read as «ascenso» - nothing is said rather than something false
        return "promotion" if table.sends_up else "other"
    return "other"


def zone_kind(description: str | None, rank: int | None = None, *, top_flight: bool = False,
              table: TableZones | None = None) -> str | None:
    """The kind of the zone a provider description names: relegation, title, europe (international places), promotion,
    playoff (a phase of the table's own competition that sends nobody up) or other. With ``table`` (``table_zones``)
    it is the stakes-v5 reading; without it the stakes-v3 one: ``top_flight`` and ``rank`` apply the first-division
    reading and without them it is the one of stakes-v2."""
    if not description:
        return None
    d = description.lower()
    if table is not None:
        return _zone_kind_v5(d.strip(), rank, table)
    if "relegation" in d or "descenso" in d:
        return "relegation"
    continental = any(name in d for name in CONTINENTAL)
    if top_flight and rank is not None and rank == 1 and (
            "champions" in d or "libertadores" in d or "title" in d or "winner" in d):
        return "title"
    if "promotion" in d and continental:
        return "europe"
    if "champions" in d or "libertadores" in d or "title" in d or "winner" in d:
        return "europe" if top_flight and (rank is None or rank != 1) else "title"
    if "europa" in d or "conference" in d or "sudamericana" in d:
        return "europe"
    if top_flight and ("play-off" in d or "playoff" in d or "qualif" in d) and "promotion" not in d:
        return "europe"
    if "promotion" in d or "play-off" in d or "playoff" in d or "qualification" in d or "next round" in d:
        return "promotion"
    return "other"


def places(rows: Sequence[TableRow], me: TableRow, zones: TableZones, *, zone: str | None, zone_above: str | None,
           zone_below: str | None, above: Sequence[TableRow], below: Sequence[TableRow], max_gain: int | None, pressure: str,
           uefa: bool, confederation: str | None = None) -> Places:
    """stakes-v6 on top of v5's reading of the same table (see ``Places``)."""
    conf = confederation if confederation is not None else "UEFA" if uefa else None
    named = frozenset(p for p in (named_place(r.description, conf) for r in rows) if p is not None)
    direct = frozenset(t for t, phase in (_promotion_to((r.description or "").lower().strip()) or ("", "x") for r in rows) if t and not phase)
    place = place_of(me.description, zone, named_in_table=named, uefa=uefa, confederation=conf, direct_up=direct)
    p_above = place_of(above[-1].description, zone_above, named_in_table=named, uefa=uefa, confederation=conf,
                       direct_up=direct) if above else None
    p_below = place_of(below[0].description, zone_below, named_in_table=named, uefa=uefa, confederation=conf,
                       direct_up=direct) if below else None
    first = rows[0] if rows else None
    second = rows[1] if len(rows) > 1 else None
    leader_gap = None if first is None else first.points - me.points
    lead = (me.points - second.points) if me.rank == 1 and second is not None else None
    reach = None if max_gain is None else min(max_gain, NEAR_POINTS)
    race = False
    if zones.top_flight and reach is not None and max_gain and max_gain > 0 and first is not None and pressure != "settled":
        race = (lead is not None and lead <= reach) or (me.rank != 1 and leader_gap is not None and leader_gap <= min(reach, TITLE_GAP))
    new_pressure = "title" if race else pressure
    if split_group(me.description) and zone != "title" and new_pressure in ("europe", "relegation", "promotion", "playoff"):
        new_pressure = "unknown"  # IA-297: the half of a split table says nothing of the places it reaches
    target = None
    if new_pressure == "europe":
        target = place if zone == "europe" else p_above
    return Places(place, p_above, p_below, leader_gap, lead, race, new_pressure, target)


WITHHELD_ZONES: Final[dict[tuple[int, int], frozenset[str]]] = {
    (323, 2026): frozenset({"relegation"}),
    (242, 2026): frozenset({"europe"}),
    (887, 2026): frozenset({"relegation"}),
    (100, 2026): frozenset({"relegation"}),
    (588, 2026): frozenset({"europe"}),
    (699, 2026): frozenset({"promotion"}),
    (322, 2026): frozenset({"relegation"}),
    (387, 2026): frozenset({"europe"}),
    (492, 2026): frozenset({"relegation"}),
    (589, 2026): frozenset({"playoff"}),
    (327, 2026): frozenset({"europe"}),
}
"""IA-358: the zones the provider words in a competition's table that the competition does not have that season, by (the provider's
league id, season) - read in public sources and the day they were read. Nothing of such a zone is told: not the zone, not the distance to
it, not a fight for it. A zone is never added here, only withheld. IA-363: so is a zone whose places that season are not the ones the
provider words when the code cannot mend it - the rules give it MORE places than the words (``ZONE_PLACES`` only takes places away), or
other competitions place by place - and a zone whose places no public source read confirms for that season.

* Indian Super League 2026-27 (323, 2026): the provider words its 13th «Relegation». Diamond Harbour FC did not take up its promoted
  place and is placed at the bottom of the table by default; «there will be no conventional relegation battle during the season»
  (Outlook India, 10-oct-2026; Sunday Guardian, 5-sep-2026; read on 13-dic-2026). The readers' chronicles of 5 to 12-dic-2026 told
  «Inter Kashi es 13.º, en zona de descenso» and «Kerala Blasters recibe a Churchill Brothers..., dos equipos que están en la zona de
  descenso».

IA-363 - the review of the zones of every league with matches in the five days of the measurement of 13-dic-2026 (all read that day):

* J1 League 2026-27 (98, 2027): the provider words the 1st to the 3rd «AFC Champions League (League phase)» and nothing after. For
  2027/28 the J.League sends the top three of the 2026/27 J1 to the league stage, the 4th and the 5th to its preliminary stage and the
  Emperor's Cup winner to the ACL Two (jleague.jp, 20-ago-2026): a distance to «los puestos de Liga de Campeones de la AFC» from below
  would skip two of them.
* HNL of Croatia 2026-27 (210, 2026): the provider words the 2nd «Europa League (Qualification)» and the 3rd and the 4th «Conference
  League (Qualification)» - 2025-26's outcome, when the champion won the cup too and «the Europa League spot was passed to the
  second-placed team, and the second Conference League spot passed to the fourth-placed team» (en.wikipedia «2025-26 Croatian Football
  League»). For 2027/28 Croatia is 20th (en.wikipedia «2027-28 UEFA Champions League»): the runner-up and the 3rd enter the Conference
  League, the Europa League place is the cup winner's (the 2026-27 access lists, en.wikipedia «2026-27 UEFA Conference League» and
  «2026-27 UEFA Europa League»), and who takes it is known after the cup final. The measurement told «HNK Hajduk Split es 2.º, en puestos
  de Europa League» and «NK Osijek es 4.º, en puestos de Conference League» (the page's «en plazas internacionales» of the 4th too).
* LigaPro of Ecuador 2026 (242, 2026): the provider words the 3rd and the 4th of the final hexagonal «Copa Libertadores
  (Qualification)». The fourth Ecuadorian place is the Copa Ecuador winner's (primicias.ec, 17-oct and 5-nov-2026); Independiente del
  Valle won both, and the place went to the cup's runner-up, Universidad Católica, 5th (teleamazonas.com, 11-dic-2026). The measurement
  told «LDU de Quito es 4.º, en puestos de Copa Libertadores, y ya no puede salir de ellos» - the 4th goes to the Sudamericana.
* Thai League 1 2026-27 (296, 2026), UAE Pro League 2026-27 (301, 2026): the provider words the AFC places of 2026/27 (Thailand 2+1+1,
  the UAE 2+1+1: AFC, «Club Competitions 2026/27 Slot Allocation»). For 2027/28 the AFC gave both more places (Thailand 3 ACLE + 1 ACL
  Two, the UAE 3 + 1 + 1: english.aawsat.com, apr-2026; wam.ae, «AFC expands continental club slots for UAE teams»), and no source read
  says which league places (and which cup) take them.
* Saudi Pro League 2026-27 (307, 2026): the provider words the 1st to the 4th, the 5th and the 6th as AFC places and the 7th «Gulf Club
  Champions League». The kingdom's 2026-27 preview sends the 7th AND the 8th there (arabnews.pk, 12-ago-2026): a distance to «las plazas
  internacionales» from below would stop at the 7th.
* UAE Division 1 2026-27 (303, 2026): the provider words the 14th and the 15th «Relegation». The season has 15 sides and the champion and
  the runner-up go up (alkhaleej.ae, 21-ago-2026); no source read says how many go down (two did in 2025-26, none in 2021-22).
* Ukrainian Premier League 2026-27 (333, 2026): the provider words the 13th and the 14th «Persha Liga (Relegation)» and the 15th and the
  16th «Relegation». No source read gives 2026-27's format (the UAF's regulations of july 2026 could not be opened; the news of them tells
  the limit of foreign players).
* Second Division A of Egypt 2026-27 (887, 2026): the provider words the 18th to the 20th «Relegation». The season has 20 sides in one
  group, the top three go up and FOUR go down to the Second Division B (vetogate.com, 25-jul-2026, two pieces). The measurement told
  «El Dakhleya es 16.º en la tabla, con 2 puntos de margen sobre los puestos de descenso directo» of a margin to the 18th.

IA-487 (Plan Maestro, first axis, 4.1) - the review of the 24 leagues whose season goes on and nobody had read, all read on 21-dic-2026:

* Qatar Stars League 2026-27 (305, 2026): the provider words the 1st to the 3rd as AFC and Gulf places of 2027/28. The AFC has not fixed
  Qatar's 2027/28 slots (nst.com.my, 21-abr-2026, «AFC has denied that allocations ... have been finalised»), and the season's article
  gives another order (en.wikipedia «2026-27 Qatar Stars League»: 1st-2nd Elite, 3rd Two, 5th-6th Gulf). Its 11th (play-off) and 12th
  (down) are as worded.
* J3 League 2026-27 (100, 2026): the provider words the 19th «J3 League (Relegation)» and the 20th «Relegation». The J3-JFL exchange
  depends on how many JFL clubs the J.League admits - none (no exchange), one or two (jleague.jp/outline/j3/, the case of two admitted
  clubs and the case of none, when «no exchange between J3 and JFL clubs takes place») - and that is not known yet.
* Danish Superliga 2026-27 (119, 2026): the provider words the 7th to the 12th «Relegation Playoffs». After 22 rounds the league splits
  1st-6th and 7th-12th with the points carried, and the 11th and the 12th go down straight - no relegation play-off (en.wikipedia
  «2026-27 Danish Superliga»: «Points and goals carried over in full», «Relegation to 1st Division» on the 11th and the 12th). Its
  1st-6th «Play-offs» are the championship round: read as the next phase of the league, which it is. Nothing continental is worded.
* Danish 1st Division 2026-27 (120, 2026): the provider words the 1st to the 6th «Promotion Play-offs» and the 7th to the 12th
  «Relegation Playoffs». The top two go up and the bottom two go down (tvfodbold.dk, 17-nov-2026: «Top 2 rykker op i Superligaen»,
  «Bund 2 rykker ned i 2. division»); whether the 3rd and the 10th play a play-off, the sources read disagree.
* Swiss Super League 2026-27 (207, 2026): the provider words the 7th to the 12th «Relegation Play-offs». The 11th plays the Challenge
  League's runner-up and the 12th goes down (en.wikipedia «2026-27 Swiss Super League»: «play against relegation (last place) and the
  relegation play-off (second-to-last place)»; fclugano.com, 28-nov-2025): the 12th would read «playoff de descenso». The 1st-6th
  «Play-offs» are the championship group of the five last rounds: read as the next phase of the league, which it is.

IA-497, on 22-dic-2026: five of the seasons above left the list, their regulations read since. Two confirm the provider's words: the UAE's
Division 1 (UAE FA, annual circular 2026/27, second section, 8.1: the last two go down) and the Ukrainian Premier League (its regulations
of 2026/27, art. 5.10.1: the 13th and the 14th play off, the 15th and the 16th go down). The places of three are told by their rulebooks and
not by the provider's words (``provider_zones``): the Danish Superliga and 1st Division and the Swiss Super League.

IA-499, the same day: six more, all told by their rulebooks. Three say who goes abroad, from the source that fixes it: Croatia (UEFA's list for
2027/28: the 2nd and the 3rd to the Conference League), the J1 League (J.League, 20-ago-2026: the first five to the AFC Champions League Elite)
and the Saudi Pro League (its federation's decision of 29-abr-2026: the first five too). Three say only the title and the relegation, because
how the federation shares the places of 2027/28 is not published: the UAE, Qatar and Thailand.

IA-605, on 27-dic-2026: six of the 43 leagues of the first batch of the prediction markets, read that day against their 2026-27 season.

* M-League of Myanmar (588, 2026): the 1st is worded «AFC Challenge League»; no source read gives Myanmar's places of 2027/28, and in 2026/27
  the 2nd had one too.
* Women's Super League 2 (699, 2026): the 2nd is worded «WSL (Promotion)» and the 3rd nothing. The 2nd and the 3rd play each other, and the
  winner plays the 13th of the WSL (the league's regulations and fixture dates of 2026-27): a distance from below would skip the 3rd.
* Jamaica Premier League (322, 2026): the 13th and the 14th are worded «Relegation», as in 2025-26; no page of 2026-27 says how many go down.
* Jordanian Pro League (387, 2026): the 2nd is worded «AFC Champions League 2 (Qualification)». That place is the cup winner's, and the
  runner-up's only when the champion won the cup too (the federation's regulation of 2026-27).
* Tweede Divisie (492, 2026): the 16th to the 18th are worded as a play-off and a relegation. They are counted among the 16 first teams alone
  (KNVB, «Promotie- en degradatieregeling 2026/'27»): each Jong side that ends down there moves the places up one.
* Taiwan Football Premier League (589, 2026): the 1st and the 2nd are worded «AFC Challenge League Playoff», which reads as the league's own
  play-off. It has none, and the champion alone goes.

IA-607, the same day: Georgia's Erovnuli Liga (327, 2026). The 1st is worded for the Champions League and the 2nd for the Conference League. UEFA
barred the champion, Dinamo Batumi, whose appeal is decided at the end of January 2027: if it stands, the 2nd goes to the Champions League and
the 3rd and the 4th to the Conference League."""


def without_zones(rows: Sequence[TableRow], kinds: frozenset[str]) -> list[TableRow]:
    """IA-358: the table with the words of the zones of ``kinds`` (``WITHHELD_ZONES``) taken out, read with what the whole table says
    (stakes-v5): a side there is in no zone, and no other side is at a distance from it. Pure."""
    if not kinds:
        return list(rows)
    zones = table_zones(r.description for r in rows)
    return [replace(r, description=None) if r.description and zone_kind(r.description, r.rank, table=zones) in kinds else r
            for r in rows]


ZONE_PLACES: Final[dict[tuple[int, int], dict[str, int]]] = {
    (219, 2026): {"relegation": 2},
    (89, 2026): {"promotion": 2},
    (278, 2026): {"europe": 1},
    (368, 2026): {"europe": 1},
    (702, 2026): {"playoff": 16},
}
"""IA-362: how many places a zone has in a competition's season when the provider words more rows for it than the regulations give, by
(the provider's league id, season) - read in public sources and the day they were read. Only the zone's own places keep its words,
counted from the end of the table it is at (relegation from the bottom, promotion from the top); the rows past them read as no zone, so
nothing is told of them: not the zone, not a distance to it from a side above. A place is never added here, only taken away.

* 2. Liga of Austria 2026-27 (219, 2026): the provider words its 14th, 15th and 16th «Relegation». From 2026-27 the four Regionalligen
  send their best licensed side to a play-off of two ties for two places, and so «grundsätzlich zwei sportliche Absteiger» go down
  (de.wikipedia «2. Liga (Österreich)», from the league's BL2 regulations of 1-ene-2026; sportsbusiness.at, «ÖFB reformiert
  Aufstiegssystem zur 2. Liga»; read on 13-dic-2026). In the window of FBI_CONTEXT_PLACES of 13-dic-2026 a readers' chronicle told
  «SKN ST. Polten es 13.º en la tabla, con 3 puntos de margen sobre los puestos de descenso directo»: the margin to the 15th was 7.
* Eerste Divisie 2026-27 (89, 2026), IA-363: the provider words the 1st and the 2nd «Promotion - Eredivisie» and the 3rd to the 8th
  «Promotion - Eredivisie (Promotion)». The top two go up straight («De kampioen en de nummer 2 promoveren rechtstreeks, voor zover ze
  mogen promoveren»); the play-off is the four period winners and the two best-placed sides with no period title and no Jong side, not
  the 3rd to the 8th (voetbalnederland.com and sparenti.nl, read on 13-dic-2026). The measurement of that day told «Emmen es 7.º, en
  puestos de playoff de ascenso». The two straight places keep their words.
* Malaysia Super League and Singapore Premier League 2026-27 (278 and 368, 2026), IA-605: the provider words the 2nd «AFC Champions League 2».
  That place is the cup winner's, and passes to the league only when the champion won the cup too (read on 27-dic-2026): the 1st alone.
* Premier League 2 of England 2026-27 (702, 2026), IA-606: the 17th to the 24th are worded with a play-off, the Professional Development
  League's and not its own (premierleague.com, the competition's page of 2026-27; read on 27-dic-2026): the first 16 alone."""


def with_zone_places(rows: Sequence[TableRow], places: Mapping[str, int]) -> list[TableRow]:
    """IA-362: the words of each zone of ``places`` (``ZONE_PLACES``) kept on its own number of places only, from the end of the table it is
    at - the bottom for relegation, the top for anything else - and taken out of the rows past them. A zone the provider words on as many
    places or fewer reads as it is. Pure; ``rows`` in any order, kept in theirs - the places are counted by rank: the packet reads the
    rows of a table as the database gives them (``STANDINGS_SQL`` has no order), and the measurement of the merged code of 13-dic-2026
    kept the Eerste Divisie's play-off words on its 4th and dropped its two straight places («Emmen es 7.º en la tabla, a 4 puntos de los
    puestos de playoff de ascenso»), as rows in their order would."""
    if not places:
        return list(rows)
    zones = table_zones(r.description for r in rows)
    out = list(rows)
    for kind, n in places.items():
        worded = sorted((i for i, r in enumerate(out) if r.description and zone_kind(r.description, r.rank, table=zones) == kind),
                        key=lambda i: out[i].rank)
        if len(worded) <= n:
            continue
        own = set(worded[len(worded) - n:] if kind == "relegation" else worded[:n])
        out = [replace(r, description=None) if i in worded and i not in own else r for i, r in enumerate(out)]
    return out


ZONE_KINDS: Final = frozenset({"title", "europe", "promotion", "playoff", "relegation"})
"""IA-375: every kind of zone a table's words name (``zone_kind``): what a season nobody reviewed does not tell (``zones_reviewed``)."""

REVIEWED_ZONES: Final[dict[tuple[int, int], str]] = {
    (39, 2026): "Premier League (England)",
    (40, 2026): "Championship (England)",
    (41, 2026): "League One (England)",
    (42, 2026): "League Two (England)",
    (43, 2026): "National League (England)",
    (51, 2026): "National League - South (England)",
    (50, 2026): "National League - North (England)",
    (44, 2026): "FA WSL (England)",
    (140, 2026): "La Liga (Spain)",
    (141, 2026): "Segunda División (Spain)",
    (135, 2026): "Serie A (Italy)",
    (136, 2026): "Serie B (Italy)",
    (139, 2026): "Serie A Women (Italy)",
    (78, 2026): "Bundesliga (Germany)",
    (79, 2026): "2. Bundesliga (Germany)",
    (80, 2026): "3. Liga (Germany)",
    (82, 2026): "Frauen Bundesliga (Germany)",
    (64, 2026): "Feminine Division 1 (France)",
    (61, 2026): "Ligue 1 (France)",
    (62, 2026): "Ligue 2 (France)",
    (94, 2026): "Primeira Liga (Portugal)",
    (95, 2026): "Segunda Liga (Portugal)",
    (88, 2026): "Eredivisie (Netherlands)",
    (89, 2026): "Eerste Divisie (Netherlands)",
    (144, 2026): "Jupiler Pro League (Belgium)",
    (145, 2026): "Challenger Pro League (Belgium)",
    (179, 2026): "Premiership (Scotland)",
    (180, 2026): "Championship (Scotland)",
    (183, 2026): "League One (Scotland)",
    (203, 2026): "Süper Lig (Turkey)",
    (204, 2026): "1. Lig (Turkey)",
    (197, 2026): "Super League 1 (Greece)",
    (210, 2026): "HNL (Croatia)",
    (219, 2026): "2. Liga (Austria)",
    (271, 2026): "NB I (Hungary)",
    (106, 2026): "Ekstraklasa (Poland)",
    (103, 2026): "Eliteserien (Norway)",
    (332, 2026): "Super Liga (Slovakia)",
    (333, 2026): "Premier League (Ukraine)",
    (345, 2026): "Czech Liga (Czech-Republic)",
    (233, 2026): "Premier League (Egypt)",
    (887, 2026): "Second League (Egypt)",
    (307, 2026): "Pro League (Saudi-Arabia)",
    (301, 2026): "Pro League (United-Arab-Emirates)",
    (303, 2026): "Division 1 (United-Arab-Emirates)",
    (296, 2026): "Thai League 1 (Thailand)",
    (98, 2027): "J1 League (Japan)",
    (323, 2026): "Indian Super League (India)",
    (188, 2026): "A-League (Australia)",
    (242, 2026): "Liga Pro (Ecuador)",
    (525, 2026): "UEFA Champions League Women (World)",
    (848, 2026): "UEFA Europa Conference League (World)",
    (12, 2026): "CAF Champions League (World)",
    (2, 2026): "UEFA Champions League (World)",
    (3, 2026): "UEFA Europa League (World)",
    (475, 2027): "Paulista - A1 (Brazil)",
    (318, 2026): "1. Division (Cyprus)",
    (383, 2026): "Ligat Ha'al (Israel)",
    (283, 2026): "Liga I (Romania)",
    (218, 2026): "Bundesliga (Austria)",
    (286, 2026): "Super Liga (Serbia)",
    (172, 2026): "First League (Bulgaria)",
    (235, 2026): "Premier League (Russia)",
    (262, 2026): "Liga MX (Mexico)",
    (263, 2026): "Liga de Expansión MX (Mexico)",
    (99, 2026): "J2 League (Japan)",
    (305, 2026): "Stars League (Qatar)",
    (100, 2026): "J3 League (Japan)",
    (119, 2026): "Superliga (Denmark)",
    (120, 2026): "1. Division (Denmark)",
    (207, 2026): "Super League (Switzerland)",
    (58, 2026): "Non League Premier - Isthmian (England)",
    (59, 2026): "Non League Premier - Northern (England)",
    (931, 2026): "Non League Premier - Southern Central (England)",
    (60, 2026): "Non League Premier - Southern South (England)",
    (324, 2026): "I-League (India)",
    (308, 2026): "Division 1 (Saudi-Arabia)",
    (288, 2026): "Premier Soccer League (South-Africa)",
    (306, 2026): "Second Division (Qatar)",
    (506, 2026): "2. liga (Slovakia)",
    (310, 2026): "Superliga (Albania)",
    (186, 2026): "Ligue 1 (Algeria)",
    (190, 2026): "A-League Women (Australia)",
    (419, 2026): "Premyer Liqa (Azerbaijan)",
    (418, 2026): "Birinci Dasta (Azerbaijan)",
    (417, 2026): "Premier League (Bahrain)",
    (588, 2026): "National League (Myanmar)",
    (146, 2026): "Super League Women (Belgium)",
    (162, 2026): "Primera División (Costa-Rica)",
    (370, 2026): "Primera Division (El-Salvador)",
    (184, 2026): "League Two (Scotland)",
    (373, 2026): "1. SNL (Slovenia)",
    (142, 2026): "Primera División Femenina (Spain)",
    (435, 2026): "Primera División RFEF - Group 1 (Spain)",
    (436, 2026): "Primera División RFEF - Group 2 (Spain)",
    (110, 2026): "Premier League (Wales)",
    (494, 2026): "Super League 2 (Greece)",
    (339, 2026): "Liga Nacional (Guatemala)",
    (234, 2026): "Liga Nacional (Honduras)",
    (274, 2026): "Liga 1 (Indonesia)",
    (699, 2026): "Women's Championship (England)",
    (408, 2026): "Premiership (Northern-Ireland)",
    (382, 2026): "Liga Leumit (Israel)",
    (138, 2026): "Serie C - Girone A (Italy)",
    (942, 2026): "Serie C - Girone B (Italy)",
    (943, 2026): "Serie C - Girone C (Italy)",
    (322, 2026): "Premier League (Jamaica)",
    (387, 2026): "League (Jordan)",
    (278, 2026): "Super League (Malaysia)",
    (200, 2026): "Botola Pro (Morocco)",
    (91, 2026): "Eredivisie Women (Netherlands)",
    (492, 2026): "Tweede Divisie (Netherlands)",
    (368, 2026): "Premier League (Singapore)",
    (208, 2026): "Challenge League (Switzerland)",
    (297, 2026): "Thai League 2 (Thailand)",
    (589, 2026): "Taiwan Football Premier League (Chinese-Taipei)",
    (202, 2026): "Ligue 1 (Tunisia)",
    (340, 2027): "V.League 1 (Vietnam)",
    (702, 2026): "Premier League 2 Division One (England)",
    (703, 2026): "Professional Development League (England)",
    (1254, 2026): "Premier League 2 (Singapore)",
    (75, 2026): "Serie C (Brazil)",
    (104, 2026): "1. Division (Norway), 2026",
    (104, 2027): "1. Division (Norway), 2027",
    (116, 2026): "Premier League (Belarus)",
    (131, 2026): "Primera B Metropolitana (Argentina)",
    (164, 2026): "Úrvalsdeild (Iceland)",
    (170, 2026): "League One (China)",
    (327, 2026): "Erovnuli Liga (Georgia)",
    (329, 2026): "Meistriliiga (Estonia)",
    (362, 2026): "A Lyga (Lithuania)",
    (365, 2026): "Virsliga (Latvia)",
    (367, 2026): "Meistaradeildin (Faroe-Islands)",
    (369, 2026): "Super League (Uzbekistan)",
    (389, 2026): "Premier League (Kazakhstan), 2026",
    (389, 2027): "Premier League (Kazakhstan), 2027",
    (489, 2026): "USL League One (USA)",
    (563, 2026): "Ettan - Norra (Sweden)",
    (564, 2026): "Ettan - Södra (Sweden)",
    (880, 2027): "World Cup - Women - Qualification Europe (World)",
    (1087, 2026): "Ykkösliiga (Finland)",
    (1095, 2026): "USL League One Cup (USA)",
    (1130, 2026): "USL Super League (USA)",
}
"""IA-375: the league seasons whose table zones someone read against that season's rules - by (the provider's league id, season), with
the competition's name. A season not here tells NO zone (``zones_reviewed``): not the zone, not a distance to it, not a fight for it, not
a place - only the side's position, which is the provider's table itself. ``WITHHELD_ZONES`` and ``ZONE_PLACES`` are reviewed seasons too.

Why. The provider words each table's zones, and on 13-dic-2026 the review of every league with matches in the five days ahead (IA-363,
against the rules of 2026-27 and, for the international places, the continental access of 2027-28) found them wrong for that season,
or confirmed by no source, in twelve of the 51 leagues read that day: a relegation place too many (2. Liga of Austria, Second League of
Egypt), a play-off the league does not have (Eerste Divisie), international places of the season before or short of the new ones
(Croatia, Ecuador, Thailand, the UAE, Saudi Arabia, Japan), a relegation the season does not have (Indian Super League) and two seasons no
source settled (UAE Division 1, Ukraine). Several were already told to readers, and with FBI_CONTEXT_PLACES on they are told as exact places. A league that starts a new season, or comes into the days ahead for the first time, carries the
provider's words with nobody having read them: «No actives un contexto deportivo que todavía pueda presentar una clasificación falsa al
lector».

The seasons here and how they were read, all on 13-dic-2026: the 49 leagues of the measurement of that morning (IA-363: Premier League,
LaLiga, Serie A and Bundesliga with their codified rules, IA-072; the rest against the season's rules or the league below's and its usual
format, as ``backend/docs/owner/IA_362_PUESTOS_DE_ZONA_DEL_REGLAMENTO.md`` lists), and the next phase of the Champions League Women, the
Conference League, the A-League, the Indian Super League and the CAF Champions League (IA-368). On 14-dic-2026, the league phase of the
Champions League and the Europa League, which come back on 19 and 21-ene-2027: «The clubs ranked 1 to 8 at the end of league phase qualify
for the round of 16. The clubs ranked 9 to 24 qualify for the knockout phase play-offs» (the regulations of both of 2026/27, article 17,
documents.uefa.com; en.wikipedia «2026-27 UEFA Champions League» and «2026-27 UEFA Europa League league phase»: 25th to 36th are out), the
provider's words of both tables of 13-dic («Play Offs: 1/8-finals» from the 1st to the 8th, «Play Offs: 1/16-finals» from the 9th to the
24th, none after). IA-377, on 14-dic-2026: the Campeonato Paulista Série A1 of 2027, which starts on 10-ene-2027 - «cada equipe disputará
oito partidas contra os adversários definidos em sorteio. Os oito melhores colocados na classificação geral avançarão às quartas de final,
enquanto os dois últimos serão rebaixados ao Paulistão A2 de 2028» (the Federação Paulista de Futebol, «Conheça o regulamento do Paulistão
Sil 2027», 25-nov-2026, futebolpaulista.com.br); the provider's words of its table of 29-nov-2026: «Promotion - Paulista (Play Offs:
Quarter-finals)» from the 1st to the 8th, «Relegation - Paulista A2 (First stage)» on the 15th and the 16th, none between. IA-382, on
14-dic-2026: the National League North of 2026-27, with 24 clubs as the National League South (read on 13-dic): its champion goes up, the
2nd and the 3rd to the play-off semi-finals, the 4th to the 7th to the quarter-finals and the four last down - «Promotion to National
League», «Qualification for the National League North play-off semi-finals» (2nd, 3rd), «… quarter-finals» (4th to 7th), «Relegation to
the Northern Premier League / Southern Football League» (21st to 24th) in en.wikipedia «2026-27 National League» (its table of 9-dic), and
four went down from it in 2025-26 (Curzon Ashton, Alfreton Town, Peterborough Sports, Leamington); the provider's words of its table of
12-dic say the same, place by place. And the Arkema Première Ligue (the French women's first division) of 2026-27, 12 clubs: «Une phase
finale réunissant les quatre premières équipes», «1er au 4e : demi-finale», «11e et 12e : relégation» (fr.wikipedia «Championnat de France
féminin de football 2026-2027»), as the provider's words of 13-dic: «Promotion - Premiere Ligue Women (Play Offs: Semi-finals)» from the
1st to the 4th, «Relegation - Seconde Ligue Women» on the 11th and the 12th. A season is added the day its zones are read against its own
rules, with the source in the commit that adds it; a season is never added because the provider's words look right.

IA-487, on 21-dic-2026 (the Plan Maestro's first axis): the 24 leagues whose season goes on and nobody had read, each against the rules of
its 2026-27 season (``backend/docs/owner/IA_487_ZONAS_DE_24_LIGAS_REVISADAS.md`` gives every source). As worded: the 1. Division of Cyprus
(the CFA's 2026/27 rules, art. 5 and 7: 14 sides, 6 and 8 after 26 rounds, the points kept, the last three of the second group down),
Ligat Ha'Al (6 and 8 after 26 rounds), Liga I (6 and 10 after 30, the points halved), the Austrian Bundesliga (6 and 6 after 22, not
halved from 2026-27), the Serbian SuperLiga (6 and 8 after 26; 11th to 14th down, the play-off for staying up abolished, danas.rs,
16-jul-2026), the efbet League (the BFU's regulations of 24-jun-2026: groups of 4, 4 and 6 after 26 rounds, the 14th down), the Russian
Premier League (15th and 16th down, 13th and 14th to play-offs), Liga MX (the top eight to the quarter-finals, the play-in abolished from
the Apertura 2026, no relegation in 2026-27) and the Liga de Expansión MX (the top eight to the quarter-finals; no promotion: its
«Promotion - Liga de Expansion MX (...)» is its own play-off), and the J2 League (jleague.jp/outline/j2/: two up, 3rd to 6th play-off,
three down). Mended (``WITHHELD_ZONES``): the Qatar Stars League, the J3 League, the Danish Superliga and 1st Division and the Swiss Super
League. Nine tables carry no words at all - the four step-3 leagues of England (champion up, 2nd to 7th play-off, 19th to 22nd down), the
I-League (Mohammedan withdrawn on 1-dic-2026, its matches annulled), the Saudi First Division, South Africa's Premiership, Qatar's second
tier (replaced by the QSL 2 in 2026-27) and the Slovak 2. liga: reviewed with no words, so a word the provider adds later is not told
until it is read (``fbi.ai.reviewed_words``).

IA-605, on 27-dic-2026: 38 of the 43 leagues of the first batch of the prediction markets (``config/expansion.yaml``, batch 10), each against
its 2026-27 season (``backend/docs/owner/IA_605_LAS_FICHAS_DE_LA_PRIMERA_TANDA.md`` gives every source). Six tables carry no words. Left out:
Bangladesh (the provider still gives last season's table), Hong Kong (an empty one) and Indonesia's Championship, the Liga MX Femenil and
the Czech second division (none).

IA-606, the same day: the three of the second batch that have a table. The Premier League 2 (the first 16 of 31 play for the title; the 17th to
the 24th go into the final phase of the Professional Development League), the Professional Development League (the first eight, with them) and
the Singapore Premier League 2 (no words, nothing after the table).

IA-607, the same day: the ones of the third and fourth batches that have a table, as each ended in 2026, and the two of 2027 whose rules are known
(Kazakhstan, 2027; the Norwegian second division, 2027). The Argentine third division of 2027 waits for its rulebook (two play-offs come back)"""


def zone_review_of(league_season: tuple[int, int]) -> bool:
    """IA-375: whether the zones of a league season were read against its rules (``REVIEWED_ZONES``, ``WITHHELD_ZONES``,
    ``ZONE_PLACES``) - or are said by its rulebook itself (IA-497, ``fbi.competitions.zone_words``). Pure."""
    return (league_season in REVIEWED_ZONES or league_season in WITHHELD_ZONES or league_season in ZONE_PLACES
            or zone_words.said_by_the_rulebook(*league_season))


zones_reviewed = zone_review_of
"""IA-375: the rule the packet reads (``fbi.ai.packet``). The tests' leagues are made up: they read every season as reviewed
(``tests/conftest.py``), except the tests of this rule, which put ``zone_review_of`` back."""


def words_of(rows: Iterable[TableRow]) -> tuple[tuple[int, str], ...]:
    """IA-379: a table's words as ``fbi.ai.reviewed_words`` keeps them - each rank that carries a description and that description, sorted."""
    return tuple(sorted((r.rank, r.description) for r in rows if r.description))


def words_as_reviewed_of(league_season: tuple[int, int], group: str, rows: Iterable[TableRow]) -> bool:
    """IA-379 (plan, front 1, 1.3): whether the provider still words this table of a reviewed season as it did when its zones were read
    against its rules (``fbi.ai.reviewed_words.REVIEWED_WORDS``) - the same descriptions on the same ranks of the same table (``group``, as
    the provider files it). False for a table the review did not see. A review read against other words is no review: on 13-dic-2026 at
    23:56 UTC, hours after its review, the provider moved the 4th of the championship group of Ecuador's Liga Pro from the Copa
    Libertadores to the Sudamericana. IA-497: a table whose places its rulebook says is worded by the rulebook
    (``fbi.competitions.standing_order``), so the words to find on it are those; with the provider's own - the tables of the
    regulation switched off - none of its zones is told. Pure."""
    table = list(rows)
    told = zone_words.told_table(*league_season, group, len(table))
    if told is not None:
        return words_of(table) == tuple(sorted(zone_words.words(told, (r.rank for r in table)).items()))
    reviewed = REVIEWED_WORDS.get(league_season, {}).get(group)
    return reviewed is not None and words_of(table) == reviewed


words_reviewed = words_as_reviewed_of
"""IA-379: the rule the packet reads (``fbi.ai.packet``). The tests' leagues are made up: they read every table's words as reviewed
(``tests/conftest.py``), except the tests of this rule, which put ``words_as_reviewed_of`` back."""


def promotion_for_the_eligible(rows: Sequence[TableRow], ineligible: frozenset[int]) -> list[TableRow]:
    """IA-316 (C-04 audit, 6 Dec 2026): a side that cannot go up (a reserve side, ``reserve_team``) does not take a promotion place - the
    place goes to the next side that can. The provider words the table by RANK: with Sporting CP B 1st and Benfica B 4th of Liga Portugal 2,
    its «Promotion - Liga Portugal» of the 1st and 2nd and «(Promotion)» of the 3rd belong to the 2nd and the 3rd (straight up) and to the
    5th (the play-off). The promotion words, best first, are given in order to the sides that can go up, from the top; a side that cannot
    keeps none. Nothing else moves: relegation reads the rank, and a table already worded for its eligible sides (none of its promotion words
    on a reserve side, or words with a gap) reads as it is. Pure; ``rows`` sorted by rank."""
    if not ineligible:
        return list(rows)
    zones = table_zones(r.description for r in rows)
    up = [r for r in rows if r.description and zone_kind(r.description, r.rank, table=zones) == "promotion"]
    if not up or any(r.rank != up[0].rank + i for i, r in enumerate(up)) or not any(r.team_id in ineligible for r in up):
        return list(rows)  # no promotion words on a side that cannot go up, or words with gaps: read as they are
    words = [r.description for r in up]
    ups = {r.rank for r in up}
    out: list[TableRow] = []
    for r in rows:
        if r.rank < up[0].rank:
            out.append(r)
        elif r.team_id in ineligible:
            out.append(replace(r, description=None) if r.rank in ups else r)
        elif words and (r.rank in ups or r.description is None):
            out.append(replace(r, description=words.pop(0)))
        elif words:
            return list(rows)  # a side with another zone before every promotion word found its side: not read this way
        else:
            out.append(r)
    return out


def whole_calendar(rounds: int | None, teams: int | None, rounds_before: int | None, teams_before: int | None) -> bool:
    """IA-347: whether the calendar the provider holds for a stage is the whole of it - it has as many rounds, for its number of sides,
    as the same stage had the season before. Only then are a side's matches left known, and only then can anything be called settled.

    On 11-dic-2026 the provider held 16 of the 30 rounds of the UAE's Division 1 (its sides read three matches from the end in
    December: Dubai City, 15th, «no se juega nada»), 19 of Saudi Arabia's Division 1, 17 of the UAE's Pro League and 22 of the 33 of
    Switzerland's Super League. No count of this season alone tells a calendar half loaded from a whole one - 22 rounds of 12 sides are
    a whole regular season in Austria and two thirds of one in Switzerland; last season's own calendar does. A round is every side
    against one other: a stage of an even number of sides plays each other once in ``teams - 1`` rounds, of an odd number in ``teams``.
    A stage the season before did not have (a new format, a competition first followed this season) is not known to be whole."""
    if not rounds or not teams or not rounds_before or not teams_before or teams < 2 or teams_before < 2:
        return False

    def cycles(r: int, t: int) -> float:
        return r / (t - 1 if t % 2 == 0 else t)

    return cycles(rounds, teams) >= cycles(rounds_before, teams_before) - 1e-9


def nothing_left(rows: Sequence[TableRow], me: TableRow, remaining: int | None, *, whole: bool) -> bool | None:
    """IA-347: True when nothing the table gives can change for the team any more, False when something can, None when it cannot be
    known - the matches left are not known, or the calendar they were counted on is not known to be whole (``whole``:
    ``whole_calendar``). ``rows`` sorted by rank.

    A team's zone is the run of rows around it that share its description - a run with no description (mid-table) is one too:

    * UP: it reaches the zone above when it can still catch the last row of that zone (the nearest row above with another
      description), were that row to lose every match;
    * DOWN: it leaves its zone when as many sides below it as it has rows left in the zone can still reach its points - each with
      the matches IT has left (the calendar's total less what it has played), not the team's own;
    * THE FIRST PLACE, of any table - a league's title, a championship group's (whose table has no relegation zone and whose first
      two share their words: Ecuador's, read on 11-dic-2026), a second division's, a group's: the leader keeps it open while any side
      can reach its points, any other side while it can reach the leader's.

    Until 11-dic-2026 «settled» read only the DESCRIBED zones on each side: for a team in the relegation zone the «zone above» was the
    promotion or continental places, never the line of safety - a side of the Frauen-Bundesliga's relegation zone with 15 matches
    left, «nada en juego»; for a team in the last continental place the «zone below» was the relegation zone, never the 7th one point
    behind; and the leader and the second of a table share their zone's words, so a title fought on the last day had «nothing at
    stake» for both. The chronicle told it: 57 sides of the matches of 4 to 13-dic-2026 read «settled», among them the eight sides in
    the qualifying places of CAF Champions League groups after ONE match of six (``fbi.chronicle.claims`` already kept the class out
    of the single chronicle: 4 of 5 false)."""
    if remaining is None or not whole:
        return None
    total, max_gain = me.played + remaining, 3 * remaining

    def reach(r: TableRow) -> int:
        return r.points + 3 * max(0, total - r.played)

    at = next(i for i, r in enumerate(rows) if r.team_id == me.team_id)
    above = next((r for r in reversed(rows[:at]) if r.description != me.description), None)
    if above is not None and above.points - me.points <= max_gain:
        return False
    end = at
    while end + 1 < len(rows) and rows[end + 1].description == me.description:
        end += 1
    if end + 1 < len(rows) and sum(1 for r in rows[at + 1:] if reach(r) >= me.points) >= end - at + 1:
        return False
    if at == 0:
        return not any(reach(r) >= me.points for r in rows[1:])
    return rows[0].points - me.points > max_gain


def position_final(rows: Sequence[TableRow], me: TableRow, remaining: int) -> bool:
    """IA-352: whether the side's own POSITION can no longer change - it cannot reach the points of the side above it and no side below
    can reach its own (each with the matches it has left). ``rows`` sorted by rank."""
    total, max_gain = me.played + remaining, 3 * remaining
    at = next(i for i, r in enumerate(rows) if r.team_id == me.team_id)
    if at > 0 and rows[at - 1].points - me.points <= max_gain:
        return False
    return not any(r.points + 3 * max(0, total - r.played) >= me.points for r in rows[at + 1:])


def next_phase_secured(table: Sequence[TableRow], team_id: int, total: Mapping[int, int], left: Mapping[int, int]) -> bool | None:
    """IA-376: whether a side in the places of the competition's OWN NEXT PHASE (IA-368's ``playoff``: a league phase's knock-out
    places, a group's, a finals series') can no longer finish outside them - True, False, or None when it cannot be said.

    On 13-dic-2026, one match from the end of the league phase, 18 of the 36 sides of the Conference League and 8 of the 18 of the
    women's Champions League could no longer leave the knock-out places, and the chronicle did not say it: ``nothing_left`` asks
    whether anything at all can change, IA-352 keeps a side whose position in those places can still change from «nothing left», and
    the places come in tiers that share their words (the round of 16 and the knock-out play-offs). What this says is only the zone as
    a whole, the way the web words it.

    PROVED, NOT ESTIMATED. The side's worst case is to lose every match it has left; every other side that can then end with AS MANY
    points or more is counted above it - ties go against the claim, so no tie-breaker is needed - and every match left is counted
    for every side as a win, two sides that meet included, so the count is never lower than any real outcome. The side has secured
    the zone when that count still leaves it inside: ``1 + count`` no further down than the zone's last place.

    Said only of a table that reads as such: one row per rank, points in the order of the ranks, the zone a run of the next phase's
    places from the first place down that leaves somebody out; and only when each side's matches are known - ``total`` (the matches of
    the stage on the calendar, by side) and ``left`` (those not played, by side) agree with the table for EVERY side (``played`` plus
    what is left is its whole calendar). A table a match behind its results, a match missing from the calendar, says nothing. Whether
    the calendar holds the whole stage is the caller's (``whole_calendar``), and so is whether the table counts three points a win."""
    rows = sorted(table, key=lambda r: r.rank)
    me = next((r for r in rows if r.team_id == team_id), None)
    if me is None or len({r.rank for r in rows}) != len(rows) or any(a.points < b.points for a, b in pairwise(rows)):
        return None
    zones = table_zones(r.description for r in rows)
    kinds = [zone_kind(r.description, r.rank, table=zones) for r in rows]
    at = rows.index(me)
    if kinds[at] != "playoff" or any(k != "playoff" for k in kinds[:at]):
        return None  # not in those places, or a zone above them (a title, a promotion) that the side could still go up to
    end = at
    while end + 1 < len(rows) and kinds[end + 1] == "playoff":
        end += 1
    if end + 1 == len(rows):
        return None  # every side of the table goes through: no place to secure
    if any(r.team_id not in total or r.played + left.get(r.team_id, 0) != total[r.team_id] for r in rows):
        return None
    above = sum(1 for r in rows if r.team_id != team_id and r.points + 3 * left.get(r.team_id, 0) >= me.points)
    return above <= end


WIN, DRAW = 3, 1
"""IA-389: the points of a win and of a draw, in a table that counts three points a win (the caller's to know, as for IA-376)."""


def next_phase_with(table: Sequence[TableRow], team_id: int, opponent_id: int, total: Mapping[int, int], left: Mapping[int, int], *,
                    gain: int) -> bool | None:
    """IA-389: whether a side playing its LAST match of the stage would no longer finish outside the places of the competition's own
    next phase (IA-368's ``playoff``) if THIS match ends as ``gain`` says - ``WIN`` or ``DRAW`` -, whatever the other matches give:
    True, False, or None when it cannot be said.

    On 15-dic-2026, the day before the last match day of the league phase of the women's Champions League and of the Conference League,
    the chronicle said who was already through (IA-376) and who stood where, but not who would go through with a win, or with a draw,
    whatever happened elsewhere - the line a reader of a last match day looks for first.

    PROVED, NOT ESTIMATED - the proof of ``next_phase_secured`` with this match's result fixed. The side ends on its points plus
    ``gain``; its opponent gets this match's other points (none after a win of the side, one after a draw) plus three for every other
    match it has left; every other side wins every match it has left, two sides that meet included, so the count is never lower than
    any real outcome; every side that can end with AS MANY points or more is counted above - ties go against the claim, so no
    tie-breaker is needed. The result is enough when that count still leaves the side inside: ``1 + count`` no further down than the
    zone's last place. A False says only that the proof does not hold: never that the side depends on others.

    Said only of the side's last match of the stage (one match left, this one, against ``opponent_id``, who has this one at least),
    of a table that reads as such (one row per rank, points in the order of the ranks) whose next phase's places run from the first
    place down and leave somebody out, and only when ``total`` and ``left`` agree with the table for EVERY side, as for IA-376.
    Whether the calendar holds the whole stage is the caller's (``whole_calendar``), and so is whether the table counts three points a
    win."""
    rows = sorted(table, key=lambda r: r.rank)
    me = next((r for r in rows if r.team_id == team_id), None)
    rival = next((r for r in rows if r.team_id == opponent_id), None)
    if gain not in (WIN, DRAW) or me is None or rival is None or team_id == opponent_id:
        return None
    if len({r.rank for r in rows}) != len(rows) or any(a.points < b.points for a, b in pairwise(rows)):
        return None
    if any(r.team_id not in total or r.played + left.get(r.team_id, 0) != total[r.team_id] for r in rows):
        return None
    if left.get(team_id, 0) != 1 or left.get(opponent_id, 0) < 1:
        return None
    zones = table_zones(r.description for r in rows)
    kinds = [zone_kind(r.description, r.rank, table=zones) for r in rows]
    end = -1
    while end + 1 < len(rows) and kinds[end + 1] == "playoff":
        end += 1
    if end < 0 or end + 1 == len(rows):
        return None  # no places of a next phase from the first place down, or every side goes through: nothing to win
    mine = me.points + gain
    reach = {r.team_id: r.points + 3 * left.get(r.team_id, 0) for r in rows if r.team_id != team_id}
    reach[opponent_id] = rival.points + (DRAW if gain == DRAW else 0) + 3 * (left[opponent_id] - 1)
    above = sum(1 for points in reach.values() if points >= mine)
    return above <= end


def own_group(table: Sequence[TableRow], team_id: int, pairs: Iterable[tuple[int, int]]) -> list[TableRow]:
    """IA-348: the rows of the team's OWN group, in a table that holds several groups under one name; a table whose ranks do not repeat
    is returned as it is. The provider files the two groups of a «Quadrangular» (Colombia's Primera A and B, Venezuela), the two series
    of Uruguay's Torneo Intermedio and the four groups of the Australian Championship under ONE name each: eight or sixteen rows with
    every rank twice or four times (read on 11-dic-2026: seven tables in twenty days). Read as one table, a side's distances were
    measured to sides of the other group. ``pairs``: who plays whom in the table's own stage - a group is the sides joined by its
    matches. When that does not leave one row for each rank of the table (the stage's matches are not all known, or they join the
    groups), there is no table to read: [] - nothing is said rather than something false."""
    if len({r.rank for r in table}) == len(table):
        return list(table)
    members = {r.team_id for r in table}
    linked: dict[int, set[int]] = {t: set() for t in members}
    for a, b in pairs:
        if a in members and b in members and a != b:
            linked[a].add(b)
            linked[b].add(a)
    group, todo = {team_id}, [team_id]
    while todo:
        for other in linked.get(todo.pop(), ()):
            if other not in group:
                group.add(other)
                todo.append(other)
    mine = [r for r in table if r.team_id in group]
    return mine if sorted(r.rank for r in mine) == sorted({r.rank for r in table}) else []


def stakes(table: Sequence[TableRow], team_id: int, remaining: int | None, *, with_places: bool = False,
           uefa: bool = False, confederation: str | None = None, ineligible: frozenset[int] = frozenset(),
           whole: bool = False) -> Stakes | None:
    """The team's position against the zones of its table. A zone is a run of ranks sharing the
    provider's description; the boundary above is the last rank of the nearest better zone, the
    boundary below the first rank of the nearest worse one. ``ineligible``: the sides of the table that cannot go up (IA-316,
    ``promotion_for_the_eligible``). ``whole``: the calendar ``remaining`` was counted on is known to be the whole of the stage
    (``whole_calendar``, IA-347) - without it nothing is ever «settled»."""
    rows = promotion_for_the_eligible(sorted(table, key=lambda r: r.rank), ineligible)
    me = next((r for r in rows if r.team_id == team_id), None)
    if me is None:
        return None
    zones = table_zones(r.description for r in rows)
    zone = zone_kind(me.description, me.rank, table=zones)
    halves = zones.split
    parts = halves or any(split_group(r.description) for r in rows)
    above = [r for r in rows if r.rank < me.rank and r.description and r.description != me.description]
    below = [r for r in rows if r.rank > me.rank and r.description and r.description != me.description]
    if above and split_part(above[-1].description, splits=parts):
        above = []  # IA-356: a distance to a part of a split league is no distance to a zone (see ``split_part``)
    if below and split_part(below[0].description, splits=parts):
        below = []
    gap_up = (above[-1].points - me.points) if above else None
    gap_down = (me.points - below[0].points) if below else None
    max_gain = None if remaining is None else 3 * max(0, remaining)
    # IA-515: the rows this reading is measured on - the side's, the first of the table and, for the first, the second (``places``)
    seen: dict[str, TableRow] = {"me": me}
    if rows[0].team_id != me.team_id:
        seen["leader"] = rows[0]
    elif me.rank == 1 and len(rows) > 1:
        seen["second"] = rows[1]
    if not any(r.description for r in rows):
        # The provider gave no zones for this table: what is at stake is unknown, not settled.
        return Stakes(team_id, me.rank, None, None, None, remaining, max_gain, None, "unknown", measured=seen)
    settled = nothing_left(rows, me, remaining, whole=whole)
    zone_above = zone_kind(above[-1].description, above[-1].rank, table=zones) if above else None
    zone_below = zone_kind(below[0].description, below[0].rank, table=zones) if below else None
    abroad = parts and abroad_group(me.description)
    if split_group(me.description) or halves or abroad:
        # IA-299: a half of a split table says which group the team plays after the split, not the places it reaches; the distances
        # to the other half are no distance to a zone. Only the leader keeps its title; the rest of the table is not inferred.
        # IA-309: the same for a table split in «Play-offs» and «Relegation Playoffs» (Denmark), whose leader reads «playoff»
        # IA-316: a second division's halves («Promotion Play-offs», Denmark's 1. Division) leave even the leader without a zone
        # IA-356: and for the part of a split league that plays for a place abroad (``abroad_group``) - stakes-v6 keeps what IA-302
        # made of it, the play-off for that place, without distances
        title = zone == "title" or (halves and me.rank == 1 and not (rows[0].description or "").lower().startswith("promotion"))
        own = zone
        zone = "title" if title else zone
        out = Stakes(team_id, me.rank, zone if title else None, None, None, remaining, max_gain, None,
                     "title" if title else "unknown", measured=seen)
        extra = places(rows, me, zones, zone=own if abroad and not title else out.zone, zone_above=None, zone_below=None, above=above,
                       below=below, max_gain=max_gain, pressure=out.pressure, uefa=uefa, confederation=confederation) if with_places else None
        return replace(out, places=extra)
    if settled and zone == "playoff" and remaining is not None and not position_final(rows, me, remaining):
        # IA-352: in the places of the competition's own next phase (a liguilla's, the cuadrangulares', a play-off's) a side that can no
        # longer leave them still plays for its position in them - who it meets, the second leg at home, the tie-break on the table
        # (Liga MX), the head of a group (Colombia). That is not «nothing left», and no fight for a place it already has: not told.
        settled, pressure = False, "unknown"
    elif settled:
        pressure = "settled"
    elif zone in ("title", "europe", "relegation", "promotion", "playoff"):
        pressure = zone
    elif max_gain is None:
        pressure = "unknown"
    else:
        near = min(max_gain, NEAR_POINTS)
        options = []  # (gap, the worse zone first on a tie, kind)
        if gap_down is not None and zone_below == "relegation" and gap_down <= near:
            options.append((gap_down, 0, "relegation"))
        if gap_up is not None and above and gap_up <= near:
            options.append((gap_up, 1, zone_above or "mid_table"))
        pressure = min(options)[2] if options else "mid_table"
    extra = places(rows, me, zones, zone=zone, zone_above=zone_above, zone_below=zone_below, above=above, below=below,
                   max_gain=max_gain, pressure=pressure, uefa=uefa, confederation=confederation) if with_places else None
    return Stakes(team_id, me.rank, zone, gap_up, gap_down, remaining, max_gain, settled, pressure, zone_above,
                  zone_below, extra,
                  measured=seen | ({"above": above[-1]} if above else {}) | ({"below": below[0]} if below else {}))


ROW_ZONES: Final = "row-zones-v1"
"""IA-391: the version of ``row_zones``."""


def row_zones(rows: Sequence[TableRow], *, league_season: tuple[int, int], group: str, pairs: Iterable[tuple[int, int]] = (),
              uefa: bool = False, confederation: str | None = None, reserves: frozenset[int] = frozenset(),
              with_places: bool = False) -> dict[int, tuple[str, str | None]] | None:
    """IA-391 (UX/UI, 15-dic-2026, point 4 of its answer to the contracts): THE ZONE OF EACH ROW OF A TABLE, AS THE READING TELLS IT OF
    THAT SIDE. The web marked each row of a table with the provider's words (UX-325: green, blue or red by the description), while the
    reading and the chronicle tell the zone the rules of the season give: the same table could mark «asciende» on a row the chronicle
    calls «en puestos de playoff de ascenso», and a zone of a season nobody reviewed on a row the chronicle tells only the position of.

    Each row is read by ``stakes`` with every correction the packet makes before it (``fbi.ai.packet``, ``_standings``): nothing at all
    of a season whose zones were not read against its rules (IA-375, ``zones_reviewed``) or of a table the provider words otherwise than
    at that review (IA-379, ``words_reviewed``); a side's own group of a table holding several under one name (IA-348, ``own_group``,
    by ``pairs``: who plays whom in the table's stage); the zones the season does not have taken out (IA-358, ``WITHHELD_ZONES``) and
    a zone kept on its own places (IA-362, ``ZONE_PLACES``); a reserve side takes no promotion place and is in no promotion zone
    (IA-312, IA-316, ``reserves``). And nothing of a side with no match and no point yet (IA-352: the reading has no fact of it).

    Returns ``{team_id: (zone, place)}`` for the rows with a zone (``ZONE_KINDS``), and only those: a row in no zone is not there. The
    place (stakes-v6, ``PLACE_CODES``) only ``with_places`` - the reading gives it with FBI_CONTEXT_PLACES on. None when the table's zones
    are not read at all (no rows, a season not reviewed, other words than the review's): then a row with no zone says nothing about its
    place, and whoever shows the table must not read one from the provider's words either way. Pure."""
    if not rows or not zones_reviewed(league_season) or not words_reviewed(league_season, group, rows):
        return None
    links = list(pairs)
    withheld = WITHHELD_ZONES.get(league_season, frozenset())
    kept = ZONE_PLACES.get(league_season, {})
    out: dict[int, tuple[str, str | None]] = {}
    for row in rows:
        if row.played == 0 and not row.points:
            continue  # IA-352 (``fbi.api.services.reading.not_started``): no match and no point - no place in the table yet
        table = with_zone_places(without_zones(own_group(rows, row.team_id, links), withheld), kept)
        if not table:
            continue  # IA-348: the groups under one name could not be told apart - nothing said rather than something false
        members = {r.team_id for r in table}
        st = stakes(table, row.team_id, None, with_places=with_places, uefa=uefa, confederation=confederation,
                    ineligible=reserves & members)
        if st is not None and row.team_id in reserves:
            st = without_promotion(st)
        if st is None or st.zone not in ZONE_KINDS:
            continue
        place = st.places.place if with_places and st.places is not None and st.places.place in PLACE_CODES else None
        out[row.team_id] = (st.zone, place)
    return out


MATCH_POINTS: Final[dict[str, tuple[int, int]]] = {"win": (3, 0), "draw": (1, 1), "loss": (0, 3)}
"""IA-354: what a side and its opponent take from their match, by the side's own result."""


def after_match(table: Sequence[TableRow], team_id: int, opponent_id: int, remaining: int | None, *, with_places: bool = False,
                uefa: bool = False, confederation: str | None = None, ineligible: frozenset[int] = frozenset(),
                reserve: bool = False) -> dict[str, dict[str, Any]]:
    """IA-354: WHAT ONE MATCH ALONE WOULD MAKE OF A SIDE'S PLACE IN ITS TABLE - for each of its results (``MATCH_POINTS``), the table
    with the two sides on their new points and every other side on today's, read by ``stakes`` itself, with every correction it makes
    (the halves of a split table, a reserve side that cannot go up, a play-off that is not the place it leads to). The provider's
    words stay with the PLACES of the table, the points go with the sides. Equal points leave the order open, so each result is read
    at EVERY place the side's points allow, the best first: {result: {"places": [{rank, zone, place}, …], "from_there_down": {…}}}.
    Whoever tells it must find the same in all of them - not only in the first and the last: the words of a table can leave a
    place between two of a zone with none. ``place`` is stakes-v6's (None without ``with_places``); ``reserve``: the side is a
    reserve team (``without_promotion``). {} when either side is not in the table.

    What it is NOT: a forecast of the table after the round. A side that climbs here climbs only if the others stay where they are.
    A side that falls here cannot be higher than its best place whatever the others do - their points can only take more places
    from it - but it can be lower: ``from_there_down`` is what the table's own words make of EVERY place from that best one to the
    last ({"zones": the kinds of zone among them, with None for a place in none; "shifting": the table has sides that cannot go up,
    so its promotion places follow the sides and not the places - ``promotion_for_the_eligible``). A fall is told without a
    condition only when all of them read the same."""
    by_team = {r.team_id: r for r in table}
    if team_id == opponent_id or team_id not in by_team or opponent_id not in by_team:
        return {}
    slots = sorted(r.rank for r in table)
    words = {r.rank: r.description for r in sorted(table, key=lambda r: r.rank)}
    if len(set(slots)) != len(slots):
        return {}  # a table whose ranks repeat is not one table (``own_group``)
    left = None if remaining is None else max(0, remaining - 1)
    kinds = table_zones(words[s] for s in slots)
    kind = {s: zone_kind(words[s], s, table=kinds) for s in slots}
    me = by_team[team_id]
    out: dict[str, dict[str, Any]] = {}
    for result, (mine, theirs) in MATCH_POINTS.items():
        points = {r.team_id: r.points for r in table} | {team_id: me.points + mine, opponent_id: by_team[opponent_id].points + theirs}
        others = sorted((r for r in table if r.team_id != team_id), key=lambda r: (-points[r.team_id], r.rank))
        ahead = sum(1 for r in others if points[r.team_id] > points[team_id])
        level = sum(1 for r in others if points[r.team_id] == points[team_id])
        places: list[dict[str, Any]] = []
        for behind in range(level + 1):  # the side after none, one, … all of the sides level on points with it
            order = [*others[:ahead + behind], me, *others[ahead + behind:]]
            rows = [TableRow(r.team_id, slots[i], points[r.team_id], r.played + (r.team_id in (team_id, opponent_id)), words[slots[i]])
                    for i, r in enumerate(order)]
            st = stakes(rows, team_id, left, with_places=with_places, uefa=uefa, confederation=confederation, ineligible=ineligible)
            if st is not None and reserve:
                st = without_promotion(st)
            if st is None:
                break
            places.append({"rank": st.rank, "zone": st.zone, "place": st.places.place if st.places is not None else None})
        else:
            below = {kind[s] for s in slots if s >= places[0]["rank"]}
            out[result] = {"places": places, "from_there_down": {"zones": sorted(below, key=lambda z: z or ""),
                                                                 "shifting": bool(ineligible) or reserve}}
    return out


# ── form ─────────────────────────────────────────────────────────────────────

@dataclass(frozen=True, slots=True)
class PastMatch:
    kickoff_at: datetime
    home_team_id: int
    away_team_id: int
    goals_home: int
    goals_away: int


def form(team_id: int, matches: Iterable[PastMatch]) -> dict[str, Any]:
    """W/D/L string (oldest first), points per game, goals for/against per game - regulation time."""
    seq: list[str] = []
    gf = ga = 0
    n = 0
    for m in sorted(matches, key=lambda x: x.kickoff_at):
        home = m.home_team_id == team_id
        f, a = (m.goals_home, m.goals_away) if home else (m.goals_away, m.goals_home)
        gf += f
        ga += a
        n += 1
        seq.append("W" if f > a else "D" if f == a else "L")
    if n == 0:
        return {"n": 0}
    points = sum(3 if r == "W" else 1 if r == "D" else 0 for r in seq)
    return {"n": n, "sequence": "".join(seq), "ppg": round(points / n, 2), "gf_pg": round(gf / n, 2),
            "ga_pg": round(ga / n, 2)}


# ── key players ──────────────────────────────────────────────────────────────

@dataclass(frozen=True, slots=True)
class PlayerSeason:
    provider_player_id: int
    name: str | None
    position: str | None
    minutes: int
    appearances: int
    goals: int
    assists: int
    rating: float | None


def importance(players: Sequence[PlayerSeason]) -> dict[int, dict[str, Any]]:
    """How much each player matters to his team this season, from his share of the team's most-used
    player's minutes and his share of the team's goals and assists. ``key`` = a regular starter
    (at least 60 % of the most-used player's minutes, among the team's eleven most-used) or a player
    with at least 20 % of the team's goal contributions. The goalkeeper with the most minutes is
    marked ``first_choice_gk``."""
    if not players:
        return {}
    top_minutes = max(p.minutes for p in players) or 1
    contributions = sum(p.goals + p.assists for p in players) or 1
    by_minutes = sorted(players, key=lambda p: -p.minutes)
    eleven = {p.provider_player_id for p in by_minutes[:11]}
    keepers = [p for p in by_minutes if (p.position or "").lower().startswith("goal")]
    first_gk = keepers[0].provider_player_id if keepers and keepers[0].minutes > 0 else None
    out: dict[int, dict[str, Any]] = {}
    for p in players:
        minutes_share = p.minutes / top_minutes
        ga_share = (p.goals + p.assists) / contributions
        key = (p.provider_player_id in eleven and minutes_share >= 0.6) or ga_share >= 0.2
        out[p.provider_player_id] = {
            "minutes": p.minutes, "minutes_share": round(minutes_share, 3), "goals": p.goals, "assists": p.assists,
            "ga_share": round(ga_share, 3), "rating": p.rating, "position": p.position,
            "key": bool(key), "first_choice_gk": p.provider_player_id == first_gk,
        }
    return out


def absence_weight(info: dict[str, Any] | None, absence_type: str | None) -> float:
    """0-1: how much a reported absence weakens a side - a first-choice goalkeeper or a key player
    out counts most, a doubtful player half. Unknown players count little, never zero."""
    certainty = 0.5 if (absence_type or "").lower().startswith("question") else 1.0
    if info is None:
        return round(0.1 * certainty, 3)
    if info.get("first_choice_gk"):
        base = 0.8
    elif info.get("key"):
        base = 0.4 + 0.4 * min(1.0, float(info.get("ga_share") or 0) / 0.3)
    else:
        base = 0.1 + 0.2 * float(info.get("minutes_share") or 0)
    return round(min(1.0, base) * certainty, 3)


# ── travel ───────────────────────────────────────────────────────────────────

def travel(venue_city: str | None, venue_country: str | None, base_city: str | None,
           base_country: str | None, *, neutral: bool) -> dict[str, Any]:
    if not venue_city and not venue_country:
        return {"known": False}
    out: dict[str, Any] = {"known": bool(base_city or base_country), "neutral_venue": neutral}
    if base_country and venue_country:
        out["international"] = base_country.strip().lower() != venue_country.strip().lower()
    if base_city and venue_city:
        out["same_city"] = base_city.strip().lower() == venue_city.strip().lower()
    return out


# ── market ───────────────────────────────────────────────────────────────────

def movement(opening: float | None, current: float | None) -> float | None:
    if opening is None or current is None:
        return None
    return round(current - opening, 4)


def interval_z(edge: float, p_lo: float | None, p_hi: float | None) -> float | None:
    """The edge in units of the model's own uncertainty (a 90 % interval spans about 3.29 sigma)."""
    if p_lo is None or p_hi is None or p_hi <= p_lo:
        return None
    sigma = (p_hi - p_lo) / 3.29
    return round(edge / sigma, 3) if sigma > 0 else None


def normal_cdf(z: float) -> float:
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))
