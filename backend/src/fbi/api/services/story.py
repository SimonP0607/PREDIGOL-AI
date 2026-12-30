"""THE STORY OF A MATCH (plan de cierre UX, UX-025, «la crónica»): the facts a match's chronicle is written from, and the
identity that says whether a chronicle written earlier still tells what the data say.

A chronicle is short, flowing prose - the lead, one paragraph for each side, the head-to-head and what could go wrong - told with
the facts PrediGol holds: who is out and why, the last results with their score, the run a side is on, the table, the meetings
between the two, the verified news. The words are written by the readers' AI in the worker (``fbi.narrative.job``); this module
holds what is shared with the API and is pure but for one read of the past results:

* ``story_facts``  the facts, from the packet PrediGol Intelligence stored (read only), the results settled by its moment and the
                   news keys. A fact is a code with its parameters and a reference - the model may tell nothing else.
* ``Story.caps``   how much each paragraph may say, from the facts it has (a side with a named absence, a streak and a news
                   item may take five sentences; one with only its results, two): the length follows the information, never
                   the competition's name, and nothing is invented to fill the space.
* ``Story.hash``   the identity of what the chronicle says. The data of a match are rebuilt every ten or twenty minutes (the
                   market and the forecast move all day), so a chronicle tied to the newest packet would vanish the moment it was
                   written; it is tied to THIS hash instead - the facts above, which only change when something about the story
                   does (a result, an absence, a piece of news). The market, the prices, the forecast and the line-ups are not
                   in it: the reader sees them beside the chronicle, from their own templates, never from the AI.

What never gets here: the models' probabilities, an edge, a price, a pick, the Elo, a reader. The chronicle does not know of a pick
(its «por qué hay valor» is the reading's own section, written from templates).
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime
from typing import Any, Final

from fbi.ai import absence_cause, absence_word, count_form, market_form, match_stakes, table_form
from fbi.ai import context as ctx
from fbi.api.repositories import Conn, fetch_all
from fbi.api.services import absence_words, market_patterns
from fbi.api.services import reading as reading_service
from fbi.competitions import stages
from fbi.core.match_state import extra_time_sql

STORY_VERSION: Final = "story-v1"
SIDES: Final = ("home", "away")
SECTIONS: Final = ("summary", "home", "away", "h2h", "risks")
"""What a chronicle has, in this order: the lead, one paragraph for each side, the head-to-head and the risks."""

READING_CODES: Final = frozenset({
    "match_intro", "match_kind", "first_leg", "tie_outlook", "stakes_zone", "stakes_gap_up", "stakes_gap_down",
    "stakes_pressure", "form", "venue_record", "xg", "streak_unbeaten", "streak_winless", "top_scorer", "key_absences", "h2h"})
"""The facts of the structured reading a chronicle may tell: the ones that only change when something happens to the story. Not the
market, the forecast, the rest in days (it drifts with the clock), the line-ups or the table after each result."""

RESULTS_PER_SIDE: Final = 5
ABSENCES_PER_SIDE: Final = 4
MEETINGS: Final = 3
MIN_RESULTS: Final = 2
"""A chronicle needs the last results of both sides: with fewer than two each, the match has no story to tell and the reader
keeps the structured reading."""
NEWS_STATUSES: Final = ("CONFIRMED", "PROBABLE", "CONTRADICTORY", "RUMOR")
TOLD_AS_NEWS: Final = ("CONFIRMED", "PROBABLE")
"""The news that make a paragraph richer: a rumour or a contradiction is told among the risks only."""
LEAD_CAP: Final = 2
RISKS_CAP: Final = 3
H2H_CAP: Final = 2
SIDE_BASE: Final = 2
SIDE_MAX: Final = 5

RESULTS_SQL: Final = f"""
SELECT f.id, f.kickoff_at, f.home_team_id, th.name AS home_name, ta.name AS away_name, r.reg_goals_home, r.reg_goals_away,
       r.goals_home, r.goals_away, r.pen_home, r.pen_away, f.status_short, {extra_time_sql("f", "r")} AS extra_time, c.name AS competition
  FROM core.fixtures f
  JOIN core.fixture_results r ON r.fixture_id = f.id
  JOIN core.teams th ON th.id = f.home_team_id
  JOIN core.teams ta ON ta.id = f.away_team_id
  JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
  JOIN core.competitions c ON c.id = cs.competition_id
 WHERE (f.home_team_id = %(team)s OR f.away_team_id = %(team)s) AND f.kickoff_at < %(kickoff)s
   AND f.kickoff_at >= %(kickoff)s - interval '400 days'
   AND r.settled_at <= %(at)s AND r.reg_goals_home IS NOT NULL AND r.reg_goals_away IS NOT NULL
 ORDER BY f.kickoff_at DESC
 LIMIT %(limit)s
"""
"""A side's last results settled by the packet's moment (the packet's own cut: ``fbi.ai.packet.PAST_SQL``), with the opponent and the
competition, as they ENDED (IA-529): the goals of extra time count, and a match that went to a penalty shoot-out says who won it. Until
then a tie decided in extra time or on penalties was told by its score after 90 minutes: «un empate 1-1» of a match won 2-1."""


@dataclass(frozen=True)
class Fact:
    """One thing the chronicle may tell: a code, its parameters and where it comes from (``P:<block>``)."""

    ref: str
    section: str
    code: str
    params: Mapping[str, Any]


@dataclass(frozen=True)
class Result:
    side: str
    team: str
    opponent: str
    venue: str
    goals_for: int
    goals_against: int
    competition: str
    extra_time: bool = False
    """It is known to have gone to extra time (``fbi.core.match_state.extra_time_sql``); the goals are those it ended with."""
    shootout: tuple[int, int] | None = None
    """The penalties each side scored in the shoot-out, the side's own first."""


@dataclass(frozen=True)
class NewsKey:
    """What identifies a news item without its words: the API never sees a claim, only this."""

    id: int
    status: str
    kind: str
    side: str | None
    claim_md5: str


@dataclass(frozen=True)
class Story:
    facts: tuple[Fact, ...]
    caps: Mapping[str, int]
    """The sections to write and the most sentences each may have, from the facts it has. Empty: no story to tell."""
    richness: Mapping[str, int]
    news: tuple[NewsKey, ...]
    thin: bool
    """The match lacks the last results of a side: no model writes it."""
    brief: Mapping[str, int] = field(default_factory=dict)
    """IA-532: the paragraphs of the BRIEF chronicle of a thin story - the code's own, the third level - when something of the match can
    be checked (``BRIEF_PROOF``): what it is, what is known of each side and what is not. Empty: not a thin story, or one with nothing to
    check - the explicit state of «información insuficiente» (``insufficient``)."""

    @property
    def insufficient(self) -> str | None:
        """IA-532: why a thin story has no chronicle of any level, as a code for the record; None when it has one to write."""
        if not self.thin or self.brief:
            return None
        return "no_match_intro" if not any(f.code == "match_intro" for f in self.facts) else "nothing_to_check"

    @property
    def hash(self) -> str:
        body = {"v": STORY_VERSION,
                "facts": [[f.ref, f.section, f.code, dict(f.params)] for f in self.facts],
                "news": sorted([n.id, n.status, n.claim_md5] for n in self.news),
                "caps": dict(self.caps)}
        return hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False, default=str,
                                         separators=(",", ":")).encode()).hexdigest()

    @property
    def unranked(self) -> str:
        """IA-352: the identity of this story without the facts only the code tells (``CODE_ONLY``: each side's position, and since
        IA-354 what the match would change in the table, since IA-372 that it is the last match of the stage) - what its ``hash`` was
        before they were facts of it, and what it is while no side has one. A chronicle written from that story tells this one too,
        all but what only the code writes: the worker makes it this story's own (``fbi.narrative.job.carry``)."""
        return replace(self, facts=tuple(f for f in self.facts if f.code not in CODE_ONLY)).hash


# ── small readers of a JSON block: never trust a shape, never invent a value ─────────────────────────────────────────

def _obj(x: Any) -> Mapping[str, Any]:
    return x if isinstance(x, Mapping) else {}


def _int(x: Any) -> int | None:
    if isinstance(x, bool) or x is None:
        return None
    try:
        return int(x)
    except (TypeError, ValueError):
        return None


def claim_md5(claim: str) -> str:
    return hashlib.md5(claim.encode(), usedforsecurity=False).hexdigest()


def news_keys(evidence: Any) -> tuple[NewsKey, ...]:
    """The web news of a packet's evidence the chronicle can tell (by status), as keys. ``evidence`` items carry either the
    claim (the worker reads the whole packet) or its md5 (the API's projection)."""
    out = []
    for e in evidence if isinstance(evidence, list) else []:
        if not isinstance(e, Mapping) or e.get("origin") != "web" or e.get("status") not in NEWS_STATUSES:
            continue
        ident = _int(e.get("id"))
        digest = e.get("claim_md5") or (claim_md5(str(e["claim"])) if e.get("claim") else None)
        if ident is None or not digest:
            continue
        out.append(NewsKey(ident, str(e["status"]), str(e.get("kind") or "other"),
                           e.get("side") if e.get("side") in SIDES else None, str(digest)))
    return tuple(sorted(out, key=lambda k: k.id))


# ── the facts ─────────────────────────────────────────────────────────────────────────────────────────────────────────

def _ref(ref: str) -> str:
    kind, _, path = ref.partition(":")
    if kind == "forecast":
        return "P:forecast" + (f".{path}" if path else "")
    return "P:" + (path or "packet")


def _section_of(code: str, params: Mapping[str, Any]) -> str:
    if code == "h2h":
        return "h2h"
    side = params.get("side")
    return str(side) if side in SIDES else "summary"


def reading_facts(content: Mapping[str, Any]) -> list[Fact]:
    """The facts of the structured reading the chronicle may tell, in the reading's own order, with the counts the model cannot
    compute (a form's wins, draws and losses) and without the weights of the head-to-head."""
    built = reading_service.build(content, [], [], forecast_code=None, packet=True, pre_match=True)
    out: list[Fact] = []
    for section in reading_service.SECTIONS:
        if section not in ("summary", "context", "data"):
            continue
        for f in built.sections[section]:
            if f.code not in READING_CODES:
                continue
            params: dict[str, Any] = {k: v for k, v in f.params.items() if k != "n_effective"}
            if f.code == "form" and isinstance(params.get("sequence"), str):
                seq = str(params["sequence"])
                params |= {"wins": seq.count("W"), "draws": seq.count("D"), "losses": seq.count("L")}
            out.append(Fact(_ref(f.ref), _section_of(f.code, params), f.code, params))
    return out


INJURY_REASONS: Final = ("injur", "knock", "strain", "sprain", "fracture", "ligament", "tendon", "wound", "bruise", "broken", "concussion")
"""The words of an injury in a reason ``absence_words`` does not read (a part of the body it has no name for: «Broken Kneecap»)."""


def _reason_kind(reason: str) -> str:
    """What the provider's reason is. IA-543: as ``absence_words`` reads it - the page's own reading of the same text -, so «Wound»,
    «Jumpers Knee», «Muscle Bruise», «Broken Leg» and «Concussion» are the injuries they are: 110 of the 941 named absences of
    thirteen days of packets (24-dic-2026) were read as ``other``, and a chronicle that called one what it is lost the sentence. A
    reason it does not read falls to the words below, as before."""
    if (read := absence_words.kind(reason)) is not None:
        return read
    low = reason.lower()
    if any(w in low for w in INJURY_REASONS):
        return "injury"
    if any(w in low for w in ("card", "suspend", "ban")):
        return "suspension"
    if any(w in low for w in ("ill", "health", "virus", "flu", "covid")):
        return "illness"
    if "fitness" in low or "rest" in low:
        return "fitness"
    return "other"


def absence_facts(content: Mapping[str, Any]) -> list[Fact]:
    """Each side's named absences (the heaviest first): the player, whether he is out or in doubt and the provider's reason, short
    and stripped of anything but letters - the provider's words are data, never instructions. IA-587: of a reason that says nothing («Inactive»), the
    cause the press told of him, in the same vocabulary, when the packet carries one (``absence_causes``: confirmed, or told by two outlets).
    IA-647: whether he is out or in doubt is what is known of him, not only what the provider's list says; a ban in doubt is not told
    (``fbi.ai.absence_word``)."""
    block = _obj(content.get("absences"))
    causes = _obj(_obj(content.get("absence_causes")).get("players"))
    fixture = _obj(content.get("fixture"))
    out: list[Fact] = []
    for side in SIDES:
        team = _obj(fixture.get(side)).get("name")
        listed = [p for p in _obj(block.get(side)).get("players") or [] if isinstance(p, Mapping) and p.get("name")]
        for i, p in [(i, p) for i, p in enumerate(listed, start=1) if not absence_word.not_told(p.get("type"), p.get("reason"))][:ABSENCES_PER_SIDE]:
            given = p.get("reason")
            if absence_cause.needs_one(None if given is None else str(given)):
                given = _obj(causes.get(str(p.get("player_id")))).get("reason") or given
            reason = re.sub(r"[^A-Za-z .'/-]", "", str(given or "")).strip()[:40]  # IA-543: «Hip/Thigh Injury» keeps its bar
            doubtful = str(p.get("type") or "").startswith("Quest")
            out.append(Fact(f"P:absences.{side}.{i}", side, "absence", {
                "side": side, "team": str(team) if team else None, "player": reading_service.spelled(p["name"]),
                "status": "doubtful" if doubtful else "out", "reason": reason or None,
                "kind": _reason_kind(reason) if reason else "other", "key": bool(p.get("key"))}))
    return out


def meeting_facts(content: Mapping[str, Any]) -> list[Fact]:
    """The last meetings between the two with their score, newest first, from the head-to-head block of the packet."""
    h2h = _obj(content.get("h2h"))
    fixture = _obj(content.get("fixture"))
    home, away = _obj(fixture.get("home")).get("name"), _obj(fixture.get("away")).get("name")
    out: list[Fact] = []
    for i, m in enumerate([x for x in h2h.get("meetings") or [] if isinstance(x, Mapping)][:MEETINGS], start=1):
        gh, ga, days = _int(m.get("goals_home_side")), _int(m.get("goals_away_side")), _int(m.get("days_ago"))
        if m.get("after_extra_time"):  # IA-527: as it ended. «Empataron 1-1 tras la prórroga» of one won 2-1 in it is false
            gh, ga = _int(m.get("final_home_side", gh)), _int(m.get("final_away_side", ga))
        if gh is None or ga is None or days is None or not home or not away:
            continue
        ph, pa = _int(m.get("shootout_home_side")), _int(m.get("shootout_away_side"))
        shootout = {} if ph is None or pa is None or ph == pa else {  # IA-529: who won it, never one more goal of the match
            "shootout": "home" if ph > pa else "away", "shootout_home": ph, "shootout_away": pa}
        out.append(Fact(f"P:h2h.meeting.{i}", "h2h", "h2h_meeting", {
            "home": str(home), "away": str(away), "goals_home": gh, "goals_away": ga,
            "winner": "home" if gh > ga else "away" if ga > gh else "draw",
            "home_was": m.get("home_side_was") if m.get("home_side_was") in SIDES else None,
            "months_ago": round(days / 30.4), "competition": str(m["competition"]) if m.get("competition") else None,
            "after_extra_time": bool(m.get("after_extra_time")) or None, **shootout}))
    return out


def recent_results(conn: Conn, *, home_id: int, away_id: int, kickoff: datetime, at: datetime) -> list[Result]:
    """Each side's last results settled by ``at``, newest first, as they ended."""
    out: list[Result] = []
    for side, team in (("home", home_id), ("away", away_id)):
        for r in fetch_all(conn, RESULTS_SQL, {"team": team, "kickoff": kickoff, "at": at, "limit": RESULTS_PER_SIDE}):
            at_home = int(r["home_team_id"]) == team
            ended = r["goals_home"] is not None and r["goals_away"] is not None
            gf, ga = (int(r["goals_home"]), int(r["goals_away"])) if ended else (int(r["reg_goals_home"]), int(r["reg_goals_away"]))
            pf, pa = _int(r["pen_home"]), _int(r["pen_away"])
            shootout = (pf, pa) if r["status_short"] == "PEN" and pf is not None and pa is not None and pf != pa else None
            if not at_home:
                gf, ga, shootout = ga, gf, shootout[::-1] if shootout is not None else None
            out.append(Result(side, str(r["home_name"] if at_home else r["away_name"]),
                              str(r["away_name"] if at_home else r["home_name"]), "home" if at_home else "away", gf, ga,
                              str(r["competition"]), bool(r["extra_time"]), shootout))
    return out


def result_facts(results: Sequence[Result]) -> list[Fact]:
    """The last results, newest first. IA-529: a match that 90 minutes did not settle also says so - ``after_extra_time``, and ``shootout``
    (``won`` or ``lost``) with its penalties; the shoot-out is no goal of the match, whose ``outcome`` is its score's. Only such a match
    carries those keys: the story of every other one is the one it was (``Story.hash``)."""
    out: list[Fact] = []
    seen = {"home": 0, "away": 0}
    for r in results:
        seen[r.side] += 1
        params: dict[str, Any] = {
            "side": r.side, "team": r.team, "opponent": r.opponent, "venue": r.venue, "goals_for": r.goals_for,
            "goals_against": r.goals_against, "outcome": "W" if r.goals_for > r.goals_against else
            "D" if r.goals_for == r.goals_against else "L", "competition": r.competition, "order": seen[r.side]}
        if r.extra_time:
            params["after_extra_time"] = True
        if r.shootout is not None:
            scored, conceded = r.shootout
            params |= {"shootout": "won" if scored > conceded else "lost", "shootout_for": scored, "shootout_against": conceded}
        out.append(Fact(f"P:results.{r.side}.{seen[r.side]}", r.side, "result", params))
    return out


# ── how much there is to say ──────────────────────────────────────────────────────────────────────────────────────────

def _richness(side: str, facts: Sequence[Fact], news: Sequence[NewsKey]) -> int:
    """How many different things are known of a side beyond its results: a named absence (two at most), a streak, what it plays
    for, its top scorer, its record at the venue, its expected goals, a verified piece of news (two at most)."""
    mine = [f for f in facts if f.section == side]
    codes = {f.code for f in mine}
    stakes = any(f.code in ("stakes_zone", "stakes_gap_up", "stakes_gap_down")
                 or (f.code == "stakes_pressure" and f.params.get("pressure") != "settled") for f in mine)
    venue = any(f.code == "venue_record" and (_int(f.params.get("n")) or 0) >= 3 for f in mine)
    told = sum(1 for n in news if n.side == side and n.status in TOLD_AS_NEWS)
    points = (min(2, sum(1 for f in mine if f.code == "absence")) + min(2, told) + (1 if codes & {"streak_unbeaten",
              "streak_winless"} else 0) + (1 if stakes else 0) + (1 if "top_scorer" in codes else 0) + (1 if venue else 0)
              + (1 if "xg" in codes else 0))
    return points


def risky(facts: Sequence[Fact], statuses: Iterable[str]) -> bool:
    """Whether the facts give something to say about what could go wrong: an absence, a side without a win in a while, or news
    that is a rumour, a contradiction or only probable (``statuses``: the ones of the news)."""
    return (any(f.code in ("absence", "streak_winless") for f in facts)
            or any(s in ("RUMOR", "CONTRADICTORY", "PROBABLE") for s in statuses))


RANK_CODE: Final = "table_rank"
_NOT_A_GROUP: Final = re.compile(r"conferenc|\bzon[ae]\b|division|división", re.IGNORECASE)
"""IA-518: a part of a phase that is not told as «its group»: a conference, a zone, a division."""


def _in_group(label: Any) -> bool:
    """IA-518: whether the table of the engine's block is one GROUP of its phase (``match_stakes.group``: its label)."""
    return isinstance(label, str) and bool(label.strip()) and not _NOT_A_GROUP.search(label)


def rank_facts(content: Mapping[str, Any]) -> list[Fact]:
    """IA-352: EACH SIDE'S POSITION IN ITS TABLE - a fact of the story, not of the structured reading: the sentence the code writes
    of a side's table starts with it (``fbi.narrative.job.side_table``); no model is sent it. The reading gives a position only to a
    side in a zone (``stakes_zone``), so most of a table had none, and a table whose zones the provider words in no way (South
    Africa's, the English non-league's) had no fact at all. From the packet's ``stakes``: the table of the match's own stage as
    ``fbi.ai.context.stakes`` read it - a knock-out round, a table that is not read (several groups under one name that cannot be told
    apart) have none. Never of a side with no match and no point in it yet (``reading.not_started``), nor in a lower part of a split
    league whose positions may be the part's own (``reading.part_ranked_anew``)."""
    stakes, fixture, standings = _obj(content.get("stakes")), _obj(content.get("fixture")), _obj(content.get("standings"))
    out: list[Fact] = []
    for side in SIDES:
        rank, team = _int(_obj(stakes.get(side)).get("rank")), _obj(fixture.get(side)).get("name")
        if rank is None or rank < 1 or not team or reading_service.not_started(content, side):
            continue
        if reading_service.part_ranked_anew(_obj(standings.get(side)), rank):
            continue
        out.append(Fact(f"P:stakes.{side}.rank", side, RANK_CODE, {"side": side, "team": str(team), "rank": rank}))
    # IA-518: a side with no table of the provider's at all - the competitions whose table PrediGol computes (IA-514) - has its place
    # in the table the scenarios engine ranks with the same regulation (``match_stakes``), once it has played a match of it and unless
    # it shares the place
    proved = _obj(content.get("match_stakes"))
    in_group = _in_group(proved.get("group"))
    for side in SIDES:
        mine, team = _obj(proved.get(side)), _obj(fixture.get(side)).get("name")
        place, played = _int(mine.get("place")), _int(mine.get("played"))
        if _obj(standings.get(side)) or _obj(stakes.get(side)) or place is None or place < 1 or not played or not team:
            continue
        if mine.get("place_shared") is not False:
            continue  # level with another club after every criterion: the place is of the two, and the web numbers them one after the other
        out.append(Fact(f"P:match_stakes.{side}.place", side, RANK_CODE,
                        {"side": side, "team": str(team), "rank": place, "group": in_group}))
    return sorted(out, key=lambda f: SIDES.index(f.section))


MOVE_CODE: Final = "table_move"
LAST_CODE: Final = "stage_last_match"
SECURED_CODE: Final = "next_phase_secured"
ENOUGH_CODE: Final = "next_phase_enough"
RIVALS_CODE: Final = "table_rivals"
GAMES_CODE: Final = "table_games"
PLAYED_CODE: Final = "table_played"
LEFT_CODE: Final = "stage_matches_left"
STAKE_CODE: Final = "match_stake"
CALENDAR_NEXT_CODE: Final = "calendar_next"
CALENDAR_REST_CODE: Final = "calendar_rest"
CALENDAR_BUSY_CODE: Final = "calendar_busy"
CALENDAR_RUN_CODE: Final = "calendar_run"
CALENDAR_ROTATION_CODE: Final = "calendar_rotation"
CALENDAR_TRIP_CODE: Final = "calendar_trip"
CALENDAR_CAME_CODE: Final = "calendar_came"
CALENDAR_CODES: Final = (CALENDAR_REST_CODE, CALENDAR_TRIP_CODE, CALENDAR_CAME_CODE, CALENDAR_BUSY_CODE, CALENDAR_ROTATION_CODE,
                         CALENDAR_RUN_CODE, CALENDAR_NEXT_CODE)
"""IA-520: the facts of the calendar the code tells (``calendar_facts``), in the order they are told: the rest each side comes with, how
far from its own ground it plays and how far it played its previous match (IA-524), its matches of the week, what its line-ups say of
a short rest (IA-521), its run at home or away, its next match."""
FORMATION_CODE: Final = "tactics_formation"
"""IA-521: a side's last match sheet has another formation than the one it uses most (``formation_facts``)."""
RECORD_CODE: Final = "table_record"
"""IA-521: what a side has done against the clubs of the third of the table its rival is in (``record_facts``)."""
FACED_CODE: Final = "rivals_faced"
"""IA-534: where the rivals of a side's last matches of the stage are in the table today, and what it took from them (``form_facts``)."""
STANDOUT_CODE: Final = "stat_standout"
"""IA-534: the figure in which a side is alone at an end of its table (``form_facts``)."""
MARKET_CODE: Final = "market_seen"
"""IA-535, IA-538: in how many of each side's last matches a market went one way, and what is usual in the match's competition
(``market_facts``)."""
MARKET_SHORT_CODE: Final = "market_short"
"""IA-538: the sides PrediGol has too few recent matches of to count a market (``market_facts``)."""
COUNT_CODE: Final = "market_count"
"""IA-590: two sides whose last matches point the same way in the corners, the cards, the shots or the goals of the first half (``count_facts``)."""
COUNTS_APART_CODE: Final = "market_counts_apart"
"""IA-590: ... and the counts that were looked at when they do in none of them."""
MAX_COUNTS: Final = 2
"""IA-590: the most of those counts a chronicle tells with their figures - the clearest in which the two sides agree, or the first two that were
looked at when they agree in none: the paragraph tells the goals and both sides scoring of every match already."""
UNKNOWN_CODE: Final = "results_unknown"
"""IA-532: a side of a thin story whose last results PrediGol does not have (``known``: the ones it has, fewer than ``MIN_RESULTS``). Only of a
thin story, which no model is sent: the brief chronicle says it in the code's words (``fbi.narrative.basic``)."""
BRIEF_PROOF: Final = frozenset({"result", "first_leg", "h2h_meeting", RANK_CODE, STAKE_CODE, "stakes_zone", "stakes_pressure"})
"""IA-532: what makes a thin story worth a brief chronicle - a fact a reader can check about the match or about a side: a result, the first
leg, a meeting of the two, a place in a table, what the match decides. With none of them there is only the fixture list to repeat."""
GAPS_CODE: Final = "not_known"
"""IA-533: what PrediGol does not have of the match (``gaps``, in the order of ``GAPS``) - one fact, in the risks, that only the code tells."""
GAPS: Final = ("news", "absences", "h2h", "table", "stats")
"""IA-533: ``news`` - no news item of the match a reader may be told; ``absences`` - no absence report from the provider (the packet has none, says
the provider's was never read for the season - ``absences.checked`` - or the provider says it gives none in the competition - ``coverage``); ``h2h`` - no
meeting of the two sides in PrediGol's data; ``table`` - a match day with no table of its stage; ``stats`` - no statistics of the sides' matches."""
CODE_ONLY: Final = frozenset({RANK_CODE, MOVE_CODE, LAST_CODE, SECURED_CODE, ENOUGH_CODE, RIVALS_CODE, GAMES_CODE, PLAYED_CODE, LEFT_CODE,
                              STAKE_CODE, *CALENDAR_CODES, FORMATION_CODE, RECORD_CODE, UNKNOWN_CODE, GAPS_CODE, FACED_CODE,
                              STANDOUT_CODE, MARKET_CODE, MARKET_SHORT_CODE, COUNT_CODE, COUNTS_APART_CODE})
"""The facts of the story that only the code tells: no model is sent them, and a chronicle whose model tells the table itself
(``fbi.chronicle``) is written from the story without them. The paragraph chronicle (``fbi.narrative.v4``) keeps them since IA-355:
its code writes them, as the readers' does."""
_UNTOLD: Final = "?"
_WORTH: Final[dict[str | None, int]] = {"title": 3, "europe": 2, "promotion": 2, "playoff": 2, None: 1, "relegation": 0}
"""IA-354: which of two places of a table is the better one - the top, a zone that leads up, abroad or to the competition's next phase
(IA-374), no zone, the relegation zone."""


def _told_zone(zone: Any, rank: Any) -> str | None:
    """IA-354: a zone as the chronicle tells it - one of the reading's own (``reading.CHRONICLE_ZONES``: since IA-374 the places of the
    competition's own next phase too), None for a place in no zone, and ``_UNTOLD`` for what is not told as a zone: a row the table's
    reading does not know, and a «title» zone that is not the first place (a table with no relegation words reads «title» wherever it
    reads «Champions»: only the 1st leads)."""
    if zone is None:
        return None
    if zone not in reading_service.CHRONICLE_ZONES or (zone == "title" and _int(rank) != 1):
        return _UNTOLD
    return str(zone)


def _falls_for_sure(now: str | None, after: str | None, below: Mapping[str, Any]) -> bool:
    """IA-354: whether a side that falls with a defeat falls WHATEVER THE OTHERS DO. With every other side on today's points it is
    out of today's zone at the best place its points allow; the others' points can only put it lower, so the fall is sure when every
    place from that one to the last of the table (``from_there_down``, the table's own words) reads the same:

      into the relegation zone   all of them are the relegation zone;
      off the top                always: a side has more points than it, and keeps them;
      out of a zone that leads up or abroad   none of them is that zone - and, for a promotion zone, the table has no side that
                                 cannot go up: there the places follow the sides (``fbi.ai.context.promotion_for_the_eligible``).

    Anything else is not told."""
    zones = below.get("zones")
    if not isinstance(zones, list) or not zones:
        return False
    if after == "relegation":
        return set(zones) == {"relegation"}
    if now == "title":
        return True
    if after is None and now in ("promotion", "europe", "playoff"):  # IA-374: out of the next phase's places
        return now not in zones and not (now == "promotion" and bool(below.get("shifting")))
    return False


def move_facts(content: Mapping[str, Any]) -> list[Fact]:
    """IA-354: WHAT THIS MATCH ALONE WOULD CHANGE IN THE TABLE FOR EACH SIDE - facts of the story for a sentence the code writes
    (``fbi.narrative.job.moves_told``); no model is sent them. From the packet's ``table_moves`` (``fbi.ai.context.after_match``:
    the table after each result, read by the stakes themselves, the side at every place its points allow) and its ``stakes`` (the
    place of now). A move is a result after which EVERY ONE of those readings puts the side in the same zone, and that zone is not
    today's. Two kinds, never mixed up:

      ``up``    a win (``on: win``), or a win and a draw alike (``win_draw``), take the side to a better zone - true only WITH
                EVERY OTHER SIDE ON TODAY'S POINTS: the sentence says so.
      ``down``  a defeat takes it to a worse one WHATEVER THE OTHERS DO (``_falls_for_sure``): their points can only take more
                places from it, and every place it could then hold reads the same. A fall that only holds with the others on
                today's points is no fact.

    With ``FBI_CONTEXT_PLACES`` on, the exact place of today's zone (``place_now``) and, of a climb alone, of the new one when every
    reading agrees on it (``place``): a side that falls may fall further than that place. Nothing of a side with no match and no
    point in its table, of a lower part of a split league counted from 1, nor of a zone that is not told as one (``_told_zone``).
    At most one fact of each kind a side; each with the reference of the result it is told on (``P:table_moves.<side>.win``,
    ``….loss``)."""
    moves, stakes, fixture = _obj(content.get("table_moves")), _obj(content.get("stakes")), _obj(content.get("fixture"))
    standings = _obj(content.get("standings"))
    v6 = ctx.places_mode() == "on"
    out: list[Fact] = []
    for side in SIDES:
        s, m, team = _obj(stakes.get(side)), _obj(moves.get(side)), _obj(fixture.get(side)).get("name")
        rank = _int(s.get("rank"))
        if not m or not team or rank is None or rank < 1 or reading_service.not_started(content, side) \
                or reading_service.part_ranked_anew(_obj(standings.get(side)), rank):
            continue
        now = _told_zone(s.get("zone"), rank)
        if now == _UNTOLD:
            continue
        place_now = _obj(s.get("places")).get("place") if v6 else None
        after: dict[str, tuple[str | None, Any]] = {}
        for result in ("win", "draw", "loss"):
            listed = _obj(m.get(result)).get("places")
            places = [_obj(x) for x in listed] if isinstance(listed, list) else []
            if not places or not all(places):
                continue
            zones = {_told_zone(x.get("zone"), x.get("rank")) for x in places}
            if len(zones) != 1 or _UNTOLD in zones:
                continue  # the places its points allow are not all the same zone, or not one the chronicle tells
            exact = {x.get("place") for x in places}
            place = next(iter(exact)) if v6 and len(exact) == 1 else None
            after[result] = (next(iter(zones)), place if place in ctx.PLACE_CODES else None)

        def fact(kind: str, on: str, to: tuple[str | None, Any], side: str = side, team: Any = team, now: str | None = now,
                 place_now: Any = place_now) -> Fact:
            params: dict[str, Any] = {"side": side, "team": str(team), "kind": kind, "on": on, "zone_now": now, "zone": to[0]}
            if place_now in ctx.PLACE_CODES and now is not None:
                params["place_now"] = place_now
            if to[1] is not None:
                params["place"] = to[1]
            return Fact(f"P:table_moves.{side}.{'loss' if kind == 'down' else 'win'}", side, MOVE_CODE, params)

        won, drew, lost = after.get("win"), after.get("draw"), after.get("loss")
        if won is not None and _WORTH[won[0]] > _WORTH[now]:
            out.append(fact("up", "win_draw" if drew == won else "win", won))
        if lost is not None and _WORTH[lost[0]] < _WORTH[now] and _falls_for_sure(
                now, lost[0], _obj(_obj(m.get("loss")).get("from_there_down"))):
            out.append(fact("down", "loss", (lost[0], None)))
    return out


RIVAL_GAP: Final = 3
"""IA-484: the points of one win - two sides further apart do not change places with the result of their match."""
RIVAL_ZONES: Final = frozenset({"promotion", "europe", "playoff", "relegation"})
RIVAL_MIN_PLAYED: Final = 10
"""IA-519: two sides are called direct rivals only once both have played this many matches in their table. Before that a table says
little: after two match days half of a league is within three points of every line. Ten matches, not a share of the calendar: the
packet does not always know how many matches a phase has, and a group of six match days never gets there - of a group the scenarios
engine tells what each side needs (IA-517, IA-518), which says more."""
RIVAL_PLACES: Final = frozenset({"promotion", "relegation"})
"""IA-519: the zones whose two kinds of place are told one against the other - the automatic promotion places against the play-off
ones, the relegation play-off against the automatic relegation places (``fbi.narrative.job.TABLE_ZONES``)."""


def rival_facts(content: Mapping[str, Any]) -> list[Fact]:
    """IA-484 (Plan Maestro 5.2, «rival directo»): THE TWO SIDES OF THE MATCH ARE ON EITHER SIDE OF A LINE OF THEIR TABLE, A WIN APART
    AT MOST - a fact of the story for a sentence the code writes (``fbi.narrative.job.rivals_told``); no model is sent it. From the
    packet's ``standings`` (each side's points) and ``stakes`` (its zone, as the chronicle tells it: ``_told_zone``), and only where the
    arithmetic of the match is offered (``table_moves``: the own stage, both sides in one table whose ranks follow its points, three
    points a win):

      one side is in a zone that leads up, abroad or to the next phase and the other is in no zone - or one is in the relegation
      zone and the other in none - and the side with more points has at most ``RIVAL_GAP`` more.

    Nothing of two sides in the same zone or in two different ones, of the leader and the second (the table's own sentence tells the
    lead), of a side with no match and no point in its table, of a lower part of a split league counted from 1, nor of a zone that is
    not told as one. What is told is the table as it stands - who is inside, who is outside and by how many points - never what the
    match «decides». One fact, on the side that is IN the zone, with the reference of its points (``P:standings.<side>.points``)."""
    standings, stakes, fixture = _obj(content.get("standings")), _obj(content.get("stakes")), _obj(content.get("fixture"))
    if not _obj(content.get("table_moves")):
        return []
    read: dict[str, tuple[str, int, int, str | None]] = {}
    for side in SIDES:
        row, s, team = _obj(standings.get(side)), _obj(stakes.get(side)), _obj(fixture.get(side)).get("name")
        rank, points = _int(s.get("rank")), _int(row.get("points"))
        if not team or rank is None or rank < 1 or points is None or reading_service.not_started(content, side) \
                or reading_service.part_ranked_anew(row, rank):
            return []
        zone = _told_zone(s.get("zone"), rank)
        if zone == _UNTOLD:
            return []
        read[side] = (str(team), rank, points, zone)
    if _obj(standings.get("home")).get("group") != _obj(standings.get("away")).get("group"):
        return []
    inside = [side for side in SIDES if read[side][3] is not None]
    if len(inside) != 1:
        return _direct_rivals(content, read)  # IA-519: both in one zone, or both outside it and next to one line
    if read[inside[0]][3] not in RIVAL_ZONES:
        return []
    mine = inside[0]
    other = "away" if mine == "home" else "home"
    (team, rank, points, zone), (rival, rival_rank, rival_points, _) = read[mine], read[other]
    gap = rival_points - points if zone == "relegation" else points - rival_points
    # the side in the relegation zone is the one behind; the side in a zone that leads up is the one ahead - and by a win at most
    if gap < 0 or gap > RIVAL_GAP or (rank < rival_rank) == (zone == "relegation") or rank == rival_rank:
        return []
    return [Fact(f"P:standings.{mine}.points", mine, RIVALS_CODE,
                 {"side": mine, "team": team, "rival": rival, "zone": str(zone), "gap": gap})]


def _zone_decided(content: Mapping[str, Any], side: str, zone: str) -> bool:
    """IA-519: whether the line of ``zone`` is already decided for a side - the table can give it nothing more (the packet's
    ``stakes.<side>.settled``), or the scenarios engine has proved every objective of that zone reached or lost for it (the packet's
    ``match_stakes``: none of them is open). A side with no proof is not decided."""
    if _obj(_obj(content.get("stakes")).get(side)).get("settled") is True:
        return True
    mine = _obj(_obj(content.get("match_stakes")).get(side))
    of_zone = [a for key, a in match_stakes.worded(mine)
               if ("relegation" if key.startswith("relegation") else _ZONE_OF.get(key)) == zone] if mine else []
    return bool(of_zone) and all(a.get("now") != "abierto" for a in of_zone)


def _direct_rivals(content: Mapping[str, Any], read: Mapping[str, tuple[str, int, int, str | None]]) -> list[Fact]:
    """IA-519 (the owner's second axis: «si se enfrenta a un rival directo», «rivalidades directas de tabla»): THE TWO SIDES OF THE MATCH
    SHARE A LINE OF THEIR TABLE WITHOUT BEING ON EITHER SIDE OF IT - what ``rival_facts`` (IA-484) left untold. With its conditions (the
    arithmetic of the match offered, one table, a win apart at most, the ranks following the points) and, by ``kind``:

      ``places``  both are in the promotion zone or both in the relegation zone, in two different kinds of place (stakes-v6: the
                  automatic places and the play-off ones) - the table as it stands, each side in its place, like IA-484's;
      ``zone``    both are in one zone, in the same kind of place or with none told - the table as it stands: the zone and the points
                  between them;
      ``direct``  both are outside every zone and within ``RIVAL_GAP`` points of the same line - the relegation zone below them
                  (``where``: ``below``) or the same zone above them (``above``). With both lines that near, the nearer one (by the two
                  distances together); none when they are as near.

    ``direct`` is the only one that gives the two sides a NAME («rivales directos por la permanencia»): each side's own sentence has
    already told its distance, and what is left to tell is that the club it meets is after the same thing. So it has two conditions
    more: both sides have played ``RIVAL_MIN_PLAYED`` matches, and the line is not decided for either (``_zone_decided``). Two sides
    inside a zone are not given it: the packet does not say how far each is from leaving the zone, and two clubs ten points clear of
    the line are after nothing together. Never of the leader's place (the table's own sentence tells the lead and what the match would
    change in it). One fact, on the side ahead - more points, or the better rank when level - with the reference of its points
    (``P:standings.<side>.points``)."""
    stakes, standings = _obj(content.get("stakes")), _obj(content.get("standings"))
    (_, h_rank, h_points, h_zone), (_, a_rank, a_points, a_zone) = read["home"], read["away"]
    gap = abs(h_points - a_points)
    if gap > RIVAL_GAP or h_rank == a_rank or (h_points != a_points and (h_points > a_points) != (h_rank < a_rank)):
        return []
    ahead = "home" if h_rank < a_rank else "away"
    behind = "away" if ahead == "home" else "home"
    params: dict[str, Any] = {"side": ahead, "team": read[ahead][0], "rival": read[behind][0], "gap": gap}
    if h_zone is not None and h_zone == a_zone:
        if h_zone not in RIVAL_ZONES:
            return []
        place, rival_place = (_obj(_obj(stakes.get(s)).get("places")).get("place") for s in (ahead, behind))
        if h_zone in RIVAL_PLACES and isinstance(place, str) and isinstance(rival_place, str) and place != rival_place:
            params |= {"zone": h_zone, "kind": "places", "place": place, "rival_place": rival_place}
        else:
            params |= {"zone": h_zone, "kind": "zone"}
        return [Fact(f"P:standings.{ahead}.points", ahead, RIVALS_CODE, params)]
    if h_zone is not None or a_zone is not None:
        return []
    lines: list[tuple[int, str, str]] = []  # (the two distances together, where, the zone)
    for where, key, distance in (("below", "zone_below", "gap_down"), ("above", "zone_above", "gap_up")):
        kinds = {_told_zone(_obj(stakes.get(s)).get(key), None) for s in SIDES}
        far = [_int(_obj(stakes.get(s)).get(distance)) for s in SIDES]
        kind = next(iter(kinds)) if len(kinds) == 1 else None
        if kind in RIVAL_ZONES and (kind == "relegation") == (where == "below") and all(d is not None and 0 <= d <= RIVAL_GAP for d in far):
            lines.append((sum(d for d in far if d is not None), where, str(kind)))
    lines.sort()
    if not lines or (len(lines) > 1 and lines[0][0] == lines[1][0]):
        return []
    _, where, zone = lines[0]
    if any((_int(_obj(standings.get(s)).get("played")) or 0) < RIVAL_MIN_PLAYED or _zone_decided(content, s, zone) for s in SIDES):
        return []
    return [Fact(f"P:standings.{ahead}.points", ahead, RIVALS_CODE, {**params, "zone": zone, "kind": "direct", "where": where})]


LAST_STAGES: Final[dict[str, tuple[str, str]]] = {
    "league stage": ("la fase de liga", "the league phase"), "league phase": ("la fase de liga", "the league phase"),
    "group stage": ("la fase de grupos", "the group stage"), "regular season": ("la fase regular", "the regular season"),
    "apertura": ("el Apertura", "the Apertura"), "clausura": ("el Clausura", "the Clausura")}
"""IA-372: the stages whose last match is told, by the provider's name of the stage, with their words (Spanish, English). A stage
with another name - «Championship Round», «1st Phase» - is not told: its words would be a guess."""
_GROUP: Final = re.compile(r"^group [a-z0-9]{1,2}$")


def stage_words(label: Any) -> tuple[str, str] | None:
    """IA-372: the words of the stage of a round of a league or of groups («League Stage - 6» -> «la fase de liga»; «Group B - 6» ->
    «la fase de grupos»), or None. Pure."""
    if not isinstance(label, str) or stages.match_day_of(label) is None:
        return None
    stage = stages.stage_of(label)
    if stages.classify(stage, numbered=True).role not in ("league", "group"):
        return None
    name = stage.strip().lower()
    return LAST_STAGES.get(name) or (LAST_STAGES["group stage"] if _GROUP.match(name) else None)


def last_facts(content: Mapping[str, Any]) -> list[Fact]:
    """IA-372 (PM-05-08, «la importancia del partido»): THIS IS BOTH SIDES' LAST MATCH OF THE STAGE - a fact of the story for a sentence
    the code writes (``fbi.narrative.job.last_told``); no model is sent it. From the packet's ``stakes``: each side has one match left
    in the stage, this one (``remaining``: the side's matches of the stage from this one on, postponed ones included), and the calendar
    it was counted on is known to be the whole stage (``settled`` known: ``fbi.ai.context.nothing_left`` says nothing of a calendar
    not known to be whole, IA-347 - the provider held 16 of the 30 rounds of the UAE's Division 1 on 11-dic-2026). Both sides or none:
    the sentence is of the match. The stage is named only when its words are known (``stage_words``). One fact a side, with the
    reference of its matches left (``P:stakes.<side>.remaining``)."""
    stakes, fixture = _obj(content.get("stakes")), _obj(content.get("fixture"))
    words = stage_words(fixture.get("round"))
    out: list[Fact] = []
    for side in SIDES:
        s, team = _obj(stakes.get(side)), _obj(fixture.get(side)).get("name")
        if words is None or _int(s.get("remaining")) != 1 or s.get("settled") is None or not team or \
                reading_service.not_started(content, side):
            return _last_by_the_engine(content)
        out.append(Fact(f"P:stakes.{side}.remaining", side, LAST_CODE,
                        {"side": side, "team": str(team), "remaining": 1, "stage_es": words[0], "stage_en": words[1]}))
    return out


THEIR_GROUP: Final = ("su grupo", "their group")
THIS_PHASE: Final = ("esta fase del torneo", "this phase of the competition")


def _last_by_the_engine(content: Mapping[str, Any]) -> list[Fact]:
    """IA-518: THE LAST MATCH OF BOTH SIDES IN THEIR TABLE, BY THE SCENARIOS ENGINE - where the provider's table does not say it: a
    competition it gives no table of (the ones PrediGol computes, IA-514), a stage whose name has no words here (Colombia's
    «Quadrangular»). From the packet's ``match_stakes``: each side has one match left in the table of the match's own phase, this one,
    counted on a calendar that is whole - the regulation says how many matches each club plays, a person read the organiser's schedule,
    or the packet's own check knows the stage whole (the rule of ``stakes_facts``). Told with the words of the stage when its label
    has them (``stage_words``); else of «su grupo» when the table is one group of its phase, and of «esta fase del torneo» otherwise.
    The provider's «Group Stage» of a phase that is ONE table by its rules (the QSL Cup's first stage, 19 clubs) is not «la fase de
    grupos»: «esta fase del torneo». Both sides or none; one fact a side (``P:match_stakes.<side>.left``)."""
    block, fixture, games = _obj(content.get("match_stakes")), _obj(content.get("fixture")), _obj(content.get("table_games"))
    stakes = _obj(content.get("stakes"))
    in_group = _in_group(block.get("group"))
    words = stage_words(fixture.get("round"))
    if words is None or (words == LAST_STAGES["group stage"] and not in_group):
        words = THEIR_GROUP if in_group else THIS_PHASE
    out: list[Fact] = []
    for side in SIDES:
        mine, team = _obj(block.get(side)), _obj(fixture.get(side)).get("name")
        whole = block.get("calendar") in ("fixed", "schedule") or _int(_obj(games.get(side)).get("matches")) is not None
        counted = _int(_obj(stakes.get(side)).get("remaining"))  # the provider's table counts otherwise: nothing is said
        if _int(mine.get("left")) != 1 or not _int(mine.get("played")) or not team or not whole or counted not in (None, 1):
            return []
        out.append(Fact(f"P:match_stakes.{side}.left", side, LAST_CODE,
                        {"side": side, "team": str(team), "remaining": 1, "stage_es": words[0], "stage_en": words[1]}))
    return out


MAX_GAMES: Final = 8
"""IA-515: the most matches of difference that are told. More than that is no game in hand: it is a table that does not read as one
(two phases under one name, a club that joined late), and nothing is said of it. Read on production on 23-dic-2026 (the 730 sides of
the 365 matches of eight days with a table): 518 differences of one match, 91 of two, 39 of three, 7 of four, 9 of five and one of
seven - the English non-league in winter, where a club had played 17 matches and another 24."""
ZONE_LINES: Final = frozenset({"above", "below"})
"""IA-515: the clubs that mark the line of a zone (``fbi.ai.context.GAMES_LINES`` without the leader and the second, whom a sentence names)."""
LEFT_MAX: Final = 5
"""IA-515: «le quedan N partidos» is told from the last ``LEFT_MAX`` matches of a side in its stage - and never before the second half
of them (``left_facts``): three matches left of a group of six are the run-in, five are not."""


def games_facts(content: Mapping[str, Any]) -> list[Fact]:
    """IA-515 (the owner's second axis, 5.1; error 4 of its review of 22-dic-2026): THE MATCHES A SIDE HAS PLAYED AGAINST THOSE OF THE
    CLUBS ITS DISTANCES ARE MEASURED TO - a fact of the story for what the code writes next to a distance (``fbi.narrative.job.side_table``:
    «a 3 puntos de los puestos de ascenso directo con un partido menos»); no model is sent it. From the packet's ``table_games``
    (``fbi.ai.context.Stakes.games``: the very rows the stakes took each distance from): how many matches MORE than the side the last
    club of the zone above, the first of the zone below, the leader and (for the leader) the second have played. Only the differences
    that are not zero and not above ``MAX_GAMES``; a side with none has no fact. ``rival``: which of those clubs is the other side of
    the match. Its matches are told once: when the club that marks a ZONE's line (``above``, ``below``) is the other side and the
    sentence of the two sides tells their matches (``played_facts``), that difference is left to it - «Getafe ha jugado un partido
    menos que Levante» names who; and a difference with the leader or the second, whom the side's own sentence names («del líder»), is
    told there and not again (``fbi.narrative.job.played_told``). Never of a side with no match and no point in its table, nor in a
    lower part of a split league counted from 1 (as ``rank_facts``). One fact a side, with the reference of its block
    (``P:table_games.<side>``)."""
    block, stakes, fixture, standings = (_obj(content.get(k)) for k in ("table_games", "stakes", "fixture", "standings"))
    of_the_two = bool(played_facts(content))
    out: list[Fact] = []
    for side in SIDES:
        g, team, rank = _obj(block.get(side)), _obj(fixture.get(side)).get("name"), _int(_obj(stakes.get(side)).get("rank"))
        if not g or not team or rank is None or rank < 1 or reading_service.not_started(content, side) \
                or reading_service.part_ranked_anew(_obj(standings.get(side)), rank):
            continue
        listed = g.get("rival")
        rival = [k for k in ctx.GAMES_LINES if isinstance(listed, list) and k in listed]
        more = {k: n for k in ctx.GAMES_LINES if (n := _int(g.get(k))) is not None and 0 < abs(n) <= MAX_GAMES
                and not (of_the_two and k in ZONE_LINES and k in rival)}
        if more:
            out.append(Fact(f"P:table_games.{side}", side, GAMES_CODE,
                            {"side": side, "team": str(team), **more, "rival": [k for k in rival if k in more]}))
    return out


def played_facts(content: Mapping[str, Any]) -> list[Fact]:
    """IA-515: THE TWO SIDES OF THE MATCH HAVE NOT PLAYED THE SAME MATCHES, AND IT CHANGES HOW THEIR POINTS READ - a fact of the story for a
    sentence the code writes (``fbi.narrative.job.played_told``); no model is sent it. On 22-dic-2026 the two sides of 136 of 455 league
    chronicles had played a different number of matches (30 of them two or more apart) and none said so. From the packet's ``standings``
    (each side's points and matches played) and only where the arithmetic of the match is offered (``table_moves``: the own stage, both
    sides in one table whose ranks follow its points, three points a win), as ``rival_facts``:

      the side with FEWER matches has no more points than the other, and at most three fewer for each match of difference - with its
      matches in hand it could draw level with the other side or pass it.

    A side ahead on points that has also played fewer matches is not told: the table already reads as it is. Nothing above ``MAX_GAMES``
    matches of difference. One fact, on the side with fewer matches, with the reference of its matches played
    (``P:standings.<side>.played``): how many fewer (``games``) and how many points behind (``gap``, 0 when level)."""
    standings, stakes, fixture = _obj(content.get("standings")), _obj(content.get("stakes")), _obj(content.get("fixture"))
    if not _obj(content.get("table_moves")):
        return []
    read: dict[str, tuple[str, int, int]] = {}
    for side in SIDES:
        row, team, rank = _obj(standings.get(side)), _obj(fixture.get(side)).get("name"), _int(_obj(stakes.get(side)).get("rank"))
        played, points = _int(row.get("played")), _int(row.get("points"))
        if not team or rank is None or rank < 1 or played is None or points is None or reading_service.not_started(content, side) \
                or reading_service.part_ranked_anew(row, rank):
            return []
        read[side] = (str(team), played, points)
    if _obj(standings.get("home")).get("group") != _obj(standings.get("away")).get("group") or read["home"][1] == read["away"][1]:
        return []
    fewer, other = ("home", "away") if read["home"][1] < read["away"][1] else ("away", "home")
    (team, played, points), (rival, rival_played, rival_points) = read[fewer], read[other]
    games, gap = rival_played - played, rival_points - points
    if games > MAX_GAMES or not 0 <= gap <= 3 * games:
        return []
    return [Fact(f"P:standings.{fewer}.played", fewer, PLAYED_CODE,
                 {"side": fewer, "team": team, "rival": rival, "games": games, "gap": gap})]


def left_facts(content: Mapping[str, Any]) -> list[Fact]:
    """IA-515: THE MATCHES EACH SIDE HAS LEFT IN ITS STAGE, IN ITS LAST STRETCH - facts of the story for a sentence the code writes
    (``fbi.narrative.job.left_told``); no model is sent them. As ``last_facts`` (IA-372), which keeps the case of one match left for both:
    each side's matches of the stage from this one on (the packet's ``stakes.<side>.remaining``, postponed ones included), counted on a
    calendar known to be the whole stage (``settled`` known), of a stage whose words are known (``stage_words``). Told only in the run-in:
    both sides have at most ``LEFT_MAX`` matches left, and at most half of their matches of the stage (the packet's ``table_games``:
    ``matches``). Both sides or none; nothing when both have one left (that is ``last_facts``'). One fact a side, with the reference of
    its matches left (``P:stakes.<side>.remaining``)."""
    stakes, fixture, games = _obj(content.get("stakes")), _obj(content.get("fixture")), _obj(content.get("table_games"))
    words = stage_words(fixture.get("round"))
    if words is None:
        return []
    out: list[Fact] = []
    for side in SIDES:
        s, team = _obj(stakes.get(side)), _obj(fixture.get(side)).get("name")
        left, matches = _int(s.get("remaining")), _int(_obj(games.get(side)).get("matches"))
        if left is None or left < 1 or matches is None or left > min(LEFT_MAX, matches // 2) or s.get("settled") is None \
                or not team or reading_service.not_started(content, side):
            return []
        out.append(Fact(f"P:stakes.{side}.remaining", side, LEFT_CODE,
                        {"side": side, "team": str(team), "remaining": left, "stage_es": words[0], "stage_en": words[1]}))
    return [] if all(f.params["remaining"] == 1 for f in out) else out


def secured_facts(content: Mapping[str, Any]) -> list[Fact]:
    """IA-376: A SIDE THAT CAN NO LONGER FINISH OUTSIDE THE PLACES OF THE COMPETITION'S OWN NEXT PHASE - a fact of the story for a
    sentence the code writes (``fbi.narrative.job.secured_told``); no model is sent it. From the packet's ``table_secured``
    (``fbi.ai.context.next_phase_secured``: proved with every match left counted and ties against the claim). Only of a side the
    stakes read in those places (``stakes.zone`` = ``playoff``) and for which they do not already say that nothing can change for it
    (``pressure`` = ``settled``: the table's sentence then says «ya no puede salir de ella» itself). One fact a side, with the reference
    of its block (``P:table_secured.<side>``)."""
    block, stakes, fixture = _obj(content.get("table_secured")), _obj(content.get("stakes")), _obj(content.get("fixture"))
    out: list[Fact] = []
    for side in SIDES:
        s, team = _obj(stakes.get(side)), _obj(fixture.get(side)).get("name")
        if block.get(side) is not True or not team or s.get("zone") != "playoff" or s.get("pressure") == "settled":
            continue
        if reading_service.not_started(content, side):
            continue
        out.append(Fact(f"P:table_secured.{side}", side, SECURED_CODE, {"side": side, "team": str(team)}))
    return out


ENOUGH: Final = ("draw", "win")
"""IA-389: the results of a side's last match the packet's ``table_enough`` can name - the least one that puts it through."""


def enough_facts(content: Mapping[str, Any]) -> list[Fact]:
    """IA-389: WHAT ITS LAST MATCH OF THE STAGE MUST GIVE A SIDE TO GO THROUGH, WHATEVER THE OTHERS DO - a fact of the story for a
    sentence the code writes (``fbi.narrative.job.enough_told``); no model is sent it. From the packet's ``table_enough``
    (``fbi.ai.context.next_phase_with``: proved with every match left counted and ties against the claim): ``draw`` or ``win``, the least
    result that is enough. Only of a side that has this match left in the stage and no other (``stakes.remaining`` = 1) and that the
    stakes do not already read as settled (``pressure`` = ``settled``: nothing is left for it to win) - nor of a side already told to be
    through (``table_secured``, IA-376). One fact a side, with the reference of its block (``P:table_enough.<side>``)."""
    block, stakes, fixture = _obj(content.get("table_enough")), _obj(content.get("stakes")), _obj(content.get("fixture"))
    through = _obj(content.get("table_secured"))
    out: list[Fact] = []
    for side in SIDES:
        s, team, result = _obj(stakes.get(side)), _obj(fixture.get(side)).get("name"), block.get(side)
        if result not in ENOUGH or not team or not s or _int(s.get("remaining")) != 1 or s.get("pressure") == "settled":
            continue
        if through.get(side) is True or reading_service.not_started(content, side):
            continue
        out.append(Fact(f"P:table_enough.{side}", side, ENOUGH_CODE, {"side": side, "team": str(team), "result": str(result)}))
    return out


NEXT_WITHIN: Final = 4.0
"""IA-520: a side's next match is told when it is in another competition and at most this many days after this one - the plan's
threshold for a short turnaround (``fbi.ai.calendar_facts.CLOSE_NEXT``)."""
REST_TOLD_BELOW: Final = 4.5
"""IA-520: the rest of the two sides is told when the side with less has fewer days than this - four days or fewer, as a chronicle
says them. The packet flags every three days of difference (``fbi.ai.context.rest_flags``), and seven days against ten is no
difference a reader needs: of the 26 matches flagged in the week read on 23-dic-2026, 11 were of two sides with five days of rest
or more (9 of them with a week)."""
BUSY_WEEK: Final = 2
"""IA-520: with this many matches played in the 7 days before it, a match is at least the side's third in a week."""
BUSY_FORTNIGHT: Final = 4
"""IA-520: with this many in the 14 days before it, at least its fifth in two weeks."""
RUN_MIN: Final = 3
"""IA-520: a run of matches at home, or away, is told from the third in a row."""
NTH_MAX: Final = 7
"""IA-520: the longest count the sentences of the calendar have a word for («séptimo»); beyond it nothing is said - it is a calendar
that does not read as one."""
ROTATION_REST: Final = 4.0
"""IA-521: what a side's line-ups say of a short rest is told when it comes to the match this many days or fewer after its previous
one - the rest those line-ups are counted by (``fbi.ai.minutes_facts.SHORT_REST``)."""
TRIP_KM: Final = 1000
"""IA-524: how far from its own ground a side has to play, in a straight line, for it to be told. Of the 3,204 matches of clubs of thirty
days read on production on 23-dic-2026 the distance was known in 1,914, and 201 were this far for a side: the cups of a continent, the
leagues of the widest countries and the islands of Portugal and Spain."""
CAME_WITHIN: Final = 4.0
"""IA-524: a side's previous match, far from its own ground, is told when it was this many days before or fewer (``ROTATION_REST``)."""
ROTATION_PAIRS: Final = 5
"""IA-521: the times a side must have played after a short rest, and after a longer one, in six months, for what its line-ups did
to be told to a reader - the plan's private fact takes three (``fbi.ai.minutes_facts.MIN_PAIRS``); a reader is told of five or more
(the owner's rule: no pattern from a small sample), and the sentence says how many."""
ROTATION_DROP: Final = 1.5
"""IA-521: how many starters fewer a side must have repeated after a short rest, on average, for it to be told
(``fbi.ai.minutes_facts.DROP``)."""
FORMATION_MIN: Final = 6
"""IA-521: the match sheets with a formation, of a side's last ten matches, that a usual formation needs."""
FORMATION_SHARE: Final = 0.7
"""IA-521: the share of those sheets the usual formation must have for another one in the last match to be a change."""


def _whole_days(x: Any) -> int | None:
    """Days as a chronicle says them: the nearest whole number of a span counted from kick-off to kick-off (4,7 -> 5; 2,9 -> 3)."""
    return int(float(x) + 0.5) if isinstance(x, (int, float)) and not isinstance(x, bool) and x >= 0 else None


def _far(km: Any) -> int | None:
    """IA-524: a distance worth telling (``TRIP_KM``), to the nearest hundred: the grounds are known to the kilometre at best."""
    if not isinstance(km, (int, float)) or isinstance(km, bool) or km < TRIP_KM:
        return None
    return int(km / 100 + 0.5) * 100


def calendar_facts(content: Mapping[str, Any]) -> list[Fact]:
    """IA-520 (the owner's second axis, 5.2: «descanso entre partidos», «secuencias de encuentros como local o visitante», «congestión
    del calendario», «próximos compromisos de copa o torneos internacionales»): WHAT EACH SIDE'S CALENDAR SAYS OF THIS MATCH - facts of
    the story for sentences the code writes (``fbi.narrative.job.calendar_told``); no model is sent them. The reading had the rest and
    the next match as its own facts and the story left them out (``READING_CODES``): on 22-dic-2026 a side had three days of rest or
    fewer, and the other at least three more, in 41 matches of a week, and 2 chronicles said so. From the packet's ``schedule`` (each
    side's calendar in EVERY competition the provider lists for it) and ``calendar_notes`` (``fbi.ai.packet.CALENDAR_NOTES``), and only
    of a calendar that is WHOLE (read recently, nothing unconfirmed: a match missing from it would make every one of these false):

      ``calendar_rest``  the rest of the two sides, when the packet flags it - a side with less than three days, or with three days
                         fewer than the other (``fbi.ai.context.rest_flags``: the flags the reading's risks tell) - and the side with
                         less has fewer than ``REST_TOLD_BELOW`` days. Both calendars whole. One fact, on the side with less rest;
      ``calendar_busy``  the side has played ``BUSY_WEEK`` matches in the 7 days before this one (it is its third in a week), or else
                         ``BUSY_FORTNIGHT`` in the 14 days before (its fifth in two weeks);
      ``calendar_rotation``  (IA-521) the side comes to the match ``ROTATION_REST`` days or fewer after its previous one, and in the
                         last six months it played ``ROTATION_PAIRS`` times or more after such a rest and as many after a longer one,
                         repeating on average ``ROTATION_DROP`` starters fewer after the short one: the days, the times, the two
                         means. What its own line-ups did, never what it will do;
      ``calendar_run``   this is at least the side's ``RUN_MIN``-th match in a row as the home side, or as the away side, of the
                         fixture list - a run that ends on a match on the other side, never one as long as the calendar read;
      ``calendar_next``  a side's next match is in ANOTHER competition and at most ``NEXT_WITHIN`` days after this one: the days, the
                         competition, whether it is at home, the opponent;
      ``calendar_trip``  (IA-524: «viajes … cuando existan datos») the side plays ``TRIP_KM`` or more from its own ground, in a straight
                         line: the distance to the nearest hundred and whether the ground is neutral. It needs no whole calendar;
      ``calendar_came``  (IA-524) it played its previous match that far from its own ground, ``CAME_WITHIN`` days before or fewer: the
                         distance, the days, the competition.

    Facts, never a reading: days and matches, not «llega cansado» nor «rotará». Days are whole (``_whole_days``), from kick-off to
    kick-off. In the order of ``CALENDAR_CODES``, the home side first; how many are told is the chronicle's (``job.CALENDAR_CAP``).
    References: the figure each comes from (``P:schedule.<side>.rest_days``, ``P:schedule.<side>.matches_last_7d``,
    ``P:calendar_notes.<side>.run``, ``P:calendar_notes.<side>.next``, ``P:calendar_notes.<side>.trip``, ``P:calendar_notes.<side>.came``)."""
    schedule, notes, fixture = _obj(content.get("schedule")), _obj(content.get("calendar_notes")), _obj(content.get("fixture"))
    scope = _obj(schedule.get("calendar"))
    whole = {side: bool(_obj(scope.get(side)).get("complete")) for side in SIDES}
    names = {side: _obj(fixture.get(side)).get("name") for side in SIDES}
    if not all(isinstance(n, str) and n.strip() for n in names.values()):
        return []
    found: dict[str, list[Fact]] = {code: [] for code in CALENDAR_CODES}
    for side in SIDES:
        mine, note, team = _obj(schedule.get(side)), _obj(notes.get(side)), str(names[side])
        noted = whole[side] and note.get("whole") is True
        ahead = _obj(note.get("next"))
        days, competition = _whole_days(ahead.get("days")), ahead.get("competition")
        if noted and ahead.get("other") is True and days is not None and days >= 1 and float(ahead["days"]) <= NEXT_WITHIN \
                and isinstance(competition, str) and competition.strip() and isinstance(ahead.get("home"), bool):
            opponent, label = ahead.get("opponent"), ahead.get("round")
            found[CALENDAR_NEXT_CODE].append(Fact(f"P:calendar_notes.{side}.next", side, CALENDAR_NEXT_CODE, {
                "side": side, "team": team, "days": days, "competition": competition.strip(), "home": ahead["home"],
                "opponent": opponent.strip() if isinstance(opponent, str) and opponent.strip() else None,
                # IA-521: what its competition's rules call the round of that match (``job._next_round``)
                "round": label.strip() if isinstance(label, str) and label.strip() else None,
                "league": _int(ahead.get("league")), "season": _int(ahead.get("season")), "type": ahead.get("type")}))
        if whole[side]:
            week, fortnight = _int(mine.get("matches_last_7d")), _int(mine.get("matches_last_14d"))
            busy = (week + 1, 7, "matches_last_7d") if week is not None and week >= BUSY_WEEK else \
                (fortnight + 1, 14, "matches_last_14d") if fortnight is not None and fortnight >= BUSY_FORTNIGHT else None
            if busy is not None and busy[0] <= NTH_MAX:
                found[CALENDAR_BUSY_CODE].append(Fact(f"P:schedule.{side}.{busy[2]}", side, CALENDAR_BUSY_CODE,
                                                      {"side": side, "team": team, "nth": busy[0], "days": busy[1]}))
        trip, back = _obj(note.get("trip")), _obj(note.get("came"))
        km, since_then = _far(trip.get("km")), _whole_days(back.get("days"))
        if km is not None and isinstance(trip.get("neutral"), bool):
            found[CALENDAR_TRIP_CODE].append(Fact(f"P:calendar_notes.{side}.trip", side, CALENDAR_TRIP_CODE,
                                                  {"side": side, "team": team, "km": km, "neutral": trip["neutral"]}))
        if noted and (far := _far(back.get("km"))) is not None and since_then is not None and since_then >= 1 \
                and float(back["days"]) <= CAME_WITHIN and isinstance(back.get("competition"), str) and back["competition"].strip():
            found[CALENDAR_CAME_CODE].append(Fact(f"P:calendar_notes.{side}.came", side, CALENDAR_CAME_CODE, {
                "side": side, "team": team, "km": far, "days": since_then, "competition": back["competition"].strip()}))
        turn = _obj(note.get("rotation"))
        few, many, kept_few, kept_many = (_int(turn.get(k)) for k in ("short", "longer", "kept_short", "kept_longer"))
        came = mine.get("rest_days")
        since = float(came) if isinstance(came, (int, float)) and not isinstance(came, bool) else None
        told_days = _whole_days(since)
        if noted and since is not None and told_days is not None and told_days >= 1 and since <= ROTATION_REST \
                and few is not None and many is not None and kept_few is not None and kept_many is not None \
                and min(few, many) >= ROTATION_PAIRS and 0 <= kept_few <= 11 * few and 0 <= kept_many <= 11 * many \
                and kept_many / many - kept_few / few >= ROTATION_DROP:
            found[CALENDAR_ROTATION_CODE].append(Fact(f"P:calendar_notes.{side}.rotation", side, CALENDAR_ROTATION_CODE, {
                "side": side, "team": team, "days": told_days, "short": few, "longer": many,
                "repeated_short": round(kept_few / few, 1), "repeated_longer": round(kept_many / many, 1)}))
        run = _obj(note.get("run"))
        before = _int(run.get("before"))
        if noted and run.get("bounded") is True and run.get("home") is (side == "home") and before is not None \
                and RUN_MIN <= before + 1 <= NTH_MAX:
            found[CALENDAR_RUN_CODE].append(Fact(f"P:calendar_notes.{side}.run", side, CALENDAR_RUN_CODE,
                                                 {"side": side, "team": team, "nth": before + 1, "home": side == "home"}))
    flags = schedule.get("flags")
    rests = {side: _obj(schedule.get(side)).get("rest_days") for side in SIDES}
    exact = {side: float(r) for side, r in rests.items() if isinstance(r, (int, float)) and not isinstance(r, bool) and r >= 0}
    if all(whole.values()) and scope.get("complete") is True and isinstance(flags, list) and len(exact) == len(SIDES) \
            and any(f"{side}_{flag}" in flags for side in SIDES for flag in ("short_rest", "rest_disadvantage")):
        short = "home" if exact["home"] <= exact["away"] else "away"
        other = "away" if short == "home" else "home"
        if exact[short] < REST_TOLD_BELOW:
            found[CALENDAR_REST_CODE].append(Fact(f"P:schedule.{short}.rest_days", short, CALENDAR_REST_CODE, {
                "side": short, "team": str(names[short]), "rival": str(names[other]), "days": _whole_days(exact[short]),
                "rival_days": _whole_days(exact[other])}))
    return [f for code in CALENDAR_CODES for f in found[code]]


def formation_facts(content: Mapping[str, Any]) -> list[Fact]:
    """IA-521 (the owner's second axis, 5.2: «cambios de entrenador o planteamiento»): A SIDE'S LAST MATCH SHEET HAS ANOTHER FORMATION THAN
    THE ONE IT USES MOST - a fact of the story for a sentence the code writes (``fbi.narrative.job.side_told``); no model is sent
    it. From the packet's ``dossier.tactics`` (``fbi.intel.tactics``: the formations of the side's last ten matches, as the provider's
    match sheets give them; a sheet with no formation is counted as none): the side has ``FORMATION_MIN`` sheets with a formation,
    one formation fills ``FORMATION_SHARE`` of them or more, and the newest sheet has another. What the sheets say, never why: no
    «cambió de sistema», no coach. One fact a side, with the reference of its formations (``P:dossier.tactics.<side>.formations``)."""
    tactics, fixture = _obj(_obj(content.get("dossier")).get("tactics")), _obj(content.get("fixture"))
    out: list[Fact] = []
    for side in SIDES:
        forms, team = _obj(_obj(tactics.get(side)).get("formations")), _obj(fixture.get(side)).get("name")
        n, main, count, last = _int(forms.get("n")), forms.get("main"), _int(forms.get("main_count")), forms.get("last")
        if not isinstance(team, str) or not team.strip() or n is None or count is None or n < FORMATION_MIN \
                or not isinstance(main, str) or not isinstance(last, str) or not main.strip() or not last.strip() or main == last \
                or not 0 < count < n or count < FORMATION_SHARE * n:
            continue
        out.append(Fact(f"P:dossier.tactics.{side}.formations", side, FORMATION_CODE,
                        {"side": side, "team": team, "last": last.strip(), "main": main.strip(), "main_count": count, "n": n}))
    return out


RECORD_MIN: Final = 5
"""IA-521: the matches a side must have played against the clubs of a third of the table for what it did in them to be told - the
sentence says how many (the owner's rule: no pattern from a small sample)."""
RECORD_THIRDS: Final = ("top", "middle", "bottom")


def record_facts(content: Mapping[str, Any]) -> list[Fact]:
    """IA-521 (the owner's second axis, 5.2: «nivel y rendimiento del rival», «rendimiento frente a equipos de características
    similares»): WHAT A SIDE HAS DONE AGAINST THE CLUBS THAT ARE TODAY WHERE ITS RIVAL IS IN THE TABLE - a fact of the story for a
    sentence the code writes (``fbi.narrative.job.side_told``); no model is sent it. From the packet's ``table_record``
    (``fbi.ai.packet.TABLE_RECORD``: the third of the table the rival is in, and the side's matches of this stage against the clubs of
    that third, only when its stored results are win for win the matches its row of the table counts): told from ``RECORD_MIN``
    matches. Matches and how they ended, never a reading: no «se le dan bien», no «sufre ante». One fact a side, with the reference of
    its block (``P:table_record.<side>``); the points are three a win and one a draw, which the packet has checked the table counts."""
    block, fixture = _obj(content.get("table_record")), _obj(content.get("fixture"))
    names = {side: _obj(fixture.get(side)).get("name") for side in SIDES}
    if not all(isinstance(n, str) and n.strip() for n in names.values()):
        return []
    out: list[Fact] = []
    for side in SIDES:
        mine = _obj(block.get(side))
        first, last, teams, played, wins, draws, losses = (_int(mine.get(k)) for k in ("first", "last", "teams", "played", "wins",
                                                                                         "draws", "losses"))
        if mine.get("third") not in RECORD_THIRDS or first is None or last is None or teams is None or played is None \
                or wins is None or draws is None or losses is None or min(wins, draws, losses) < 0 \
                or played != wins + draws + losses or played < RECORD_MIN or not 1 <= first <= last <= teams:
            continue
        out.append(Fact(f"P:table_record.{side}", side, RECORD_CODE, {
            "side": side, "team": str(names[side]), "rival": str(names["away" if side == "home" else "home"]),
            "third": mine["third"], "first": first, "last": last, "own": mine.get("own") is True, "played": played, "wins": wins,
            "draws": draws, "losses": losses, "points": 3 * wins + draws}))
    return out


STANDOUT_ENDS: Final = ("most", "least")
STANDOUT_GOALS: Final = ("goals_for", "goals_against")
STANDOUT_STATS: Final = ("corners", "sot_for", "sot_against")


def _figure(x: Any) -> float | None:
    """A figure a match of the packet: a number that is not negative, never a flag."""
    return float(x) if isinstance(x, int | float) and not isinstance(x, bool) and x >= 0 else None


def form_facts(content: Mapping[str, Any]) -> list[Fact]:
    """IA-534 (the owner's third axis, level A of the chronicle: «rivales enfrentados y dificultad de esos partidos», «estadísticas que
    realmente merecen atención»): two facts of each side for sentences the code writes in its paragraph (``fbi.narrative.job.side_told``);
    no model is sent them. From the packet's ``table_form`` (``fbi.ai.table_form``):

    ``FACED_CODE`` - the places its rivals of the last matches of the stage hold in the table today, and the points it took from them
    (three a win and one a draw, which the packet has checked the table counts). The places, never a reading of them: no «calendario
    fácil», no «rivales de entidad».

    ``STANDOUT_CODE`` - the one figure in which the side is alone at an end of its table, with the matches it comes from. Only a
    figure that is what it says: beyond the side next to it, of as many matches as the packet asks for (``table_form.STANDOUT_MIN``),
    and for the goals a total that is the figure a match.

    A block that is not what the packet writes tells nothing."""
    block, fixture = _obj(content.get("table_form")), _obj(content.get("fixture"))
    names = {side: _obj(fixture.get(side)).get("name") for side in SIDES}
    if not all(isinstance(n, str) and n.strip() for n in names.values()):
        return []
    out: list[Fact] = []
    for side in SIDES:
        mine = _obj(block.get(side))
        faced = _obj(mine.get("faced"))
        n, teams, wins, draws, losses = (_int(faced.get(k)) for k in ("n", "teams", "wins", "draws", "losses"))
        ranks = faced.get("ranks")
        if n is not None and teams is not None and wins is not None and draws is not None and losses is not None \
                and n == table_form.FACED_N and min(wins, draws, losses) >= 0 and wins + draws + losses == n \
                and isinstance(ranks, list) and len(ranks) == n and all(isinstance(r, int) and not isinstance(r, bool) for r in ranks) \
                and ranks == sorted(ranks) and ranks[0] >= 1 and ranks[-1] <= teams and teams >= table_form.TEAMS_MIN:
            out.append(Fact(f"P:table_form.{side}.faced", side, FACED_CODE, {
                "side": side, "team": str(names[side]), "n": n, "ranks": list(ranks), "teams": teams, "wins": wins, "draws": draws,
                "losses": losses, "points": 3 * wins + draws}))
        best = _obj(mine.get("standout"))
        metric, end = best.get("metric"), best.get("end")
        value, other = _figure(best.get("value")), _figure(best.get("next"))
        total, of, among = (_int(best.get(k)) for k in ("total", "n", "teams"))
        if metric not in (*STANDOUT_GOALS, *STANDOUT_STATS) or end not in STANDOUT_ENDS or value is None or other is None \
                or total is None or of is None or among is None or total < 0 or of < table_form.STANDOUT_MIN \
                or among < table_form.TEAMS_MIN or not (value > other if end == "most" else value < other) \
                or abs(total / of - value) > 0.006:
            continue
        out.append(Fact(f"P:table_form.{side}.standout", side, STANDOUT_CODE, {
            "side": side, "team": str(names[side]), "metric": metric, "end": end, "value": value, "total": total, "n": of,
            "next": other, "teams": among}))
    return out


def market_facts(content: Mapping[str, Any]) -> list[Fact]:
    """IA-535, IA-538 (the owner's third axis, level A of the chronicle: «mercados que podrían ser interesantes»; level B: «mercados
    con cobertura»): EACH SIDE'S LAST MATCHES IN A MARKET'S OWN TERMS, AND WHAT IS USUAL IN THE MATCH'S COMPETITION - facts for a
    paragraph the code writes (``fbi.narrative.job.markets_told``); no model is sent them. From the dossier's count of each side's last
    ten matches of any competition (``all``) and the packet's ``market_form`` (``fbi.ai.market_form``).

    IA-538 (the owner, 23-dic-2026: «debe salir en todos los partidos», «más específicamente a la liga»): one fact for each market
    (``market_patterns.MARKETS``) of EVERY match whose two sides have ``market_patterns.SOME`` matches or more - ``home`` and ``away``,
    the matches with more than 2.5 goals or with both sides scoring among each side's last ``home_n`` and ``away_n``; ``usual``, of a
    hundred matches of the competition in the last year how many went that way, and ``level``, the band that puts the competition in,
    when it has enough of them (``market_form.level``). ``way`` only when both sides have their ten and are at the same end
    (``market_patterns.way_of``: seven of ten or more, or three or fewer): one side alone says nothing of a match between two. A side
    with fewer than ``SOME`` matches leaves one fact that says so and no count.

    IA-539 (the owner's fourth axis, 23-dic-2026, on his examples of how an analyst argues a market: the figures of THAT market, of
    these two sides): next to each count, what is behind it in the same matches (``_market_behind``) - the goals each side scored and
    conceded in them, or in how many it scored and in how many it conceded.

    What is usual is kept as a reader is told it - so many of a hundred - and never as the competition's count of matches: that
    moves with every match played in it, and a story that changed with each (in the friendlies, several times an hour) would leave
    its reader without the chronicle until the job's next run, for a figure that reads the same.

    Nothing from a packet built before the block was: what is usual in the competition is half of what there is to tell, and the
    paragraph waits for the next packet. A count of matches played. Never a probability, a price nor a pick: the paragraph tells it
    next to what is usual and what such matches went on to be, and says it is no forecast."""
    form = _obj(content.get("market_form"))
    if form.get("v") != market_form.VERSION:
        return []
    teams, fixture = _obj(_obj(content.get("dossier")).get("teams")), _obj(content.get("fixture"))
    names = {side: _obj(fixture.get(side)).get("name") for side in SIDES}
    if not all(isinstance(n, str) and n.strip() for n in names.values()):
        return []
    blocks = {side: _obj(_obj(teams.get(side)).get("all")) for side in SIDES}
    have = {side: _int(blocks[side].get("n")) or 0 for side in SIDES}
    short = [side for side in SIDES if not market_patterns.SOME <= have[side] <= market_patterns.N]
    if short:
        return [Fact("P:markets.short", "markets", MARKET_SHORT_CODE, {
            "sides": short, "teams": [str(names[side]) for side in short], "have": [have[side] for side in short]})]
    league = _obj(form.get("league"))
    out: list[Fact] = []
    for market in market_patterns.MARKETS:
        key = market_patterns.COUNT_OF[market]
        home, away = (_int(blocks[side].get(key)) for side in SIDES)
        if home is None or away is None or not 0 <= home <= have["home"] or not 0 <= away <= have["away"]:
            continue
        params: dict[str, Any] = {"market": market, "home": home, "away": away, "home_n": have["home"], "away_n": have["away"],
                                  "home_team": str(names["home"]), "away_team": str(names["away"])}
        if have["home"] == have["away"] == market_patterns.N and (way := market_patterns.way_of(home, away)) is not None:
            params["way"] = way
        usual, among = _int(league.get(key)), _int(league.get("n"))
        if usual is not None and among is not None and (level := market_form.level(usual, among)) is not None:
            params |= {"usual": market_patterns.of_100(usual, among), "level": level}
        params |= _market_behind(market, blocks, have)
        out.append(Fact(f"P:markets.{market}", "markets", MARKET_CODE, params))
    return out


def count_facts(content: Mapping[str, Any]) -> list[Fact]:
    """IA-590 (the owner's review of 26-dic-2026: the paragraph of the markets to watch told the goals alone): THE CORNERS, THE CARDS, THE SHOTS AND THE
    GOALS OF THE FIRST HALF, from the packet's ``count_form`` (``fbi.ai.count_form``) - facts only the code tells (``fbi.narrative.counts``).

    One fact for each count in which the two sides point the same way (``count_form.way``: seven of their last ten or more, or three or fewer, and
    fifteen of a hundred from what is usual in their competition), the clearest ``MAX_COUNTS`` in the order of ``count_form.COUNTS``: the line, in how
    many of each side's ten the count went over it, what they add up to, and what is usual where the match is played. With none that points anywhere,
    one fact of all: which were looked at and what each side's ten add up to in the first ``MAX_COUNTS`` of them - «debe salir en todos los partidos»
    (the owner, 23-dic-2026). Nothing of a competition whose matches come without them, nor of a side with fewer than ten.

    As ``market_facts``, what is usual is kept as a reader is told it and never as a count of matches. A count of matches played: no probability."""
    form = _obj(content.get("count_form"))
    if form.get("v") != count_form.VERSION:
        return []
    fixture, counts = _obj(content.get("fixture")), _obj(form.get("counts"))
    names = {side: _obj(fixture.get(side)).get("name") for side in SIDES}
    if not all(isinstance(n, str) and n.strip() for n in names.values()):
        return []
    looked: list[tuple[str, Mapping[str, Mapping[str, Any]]]] = []
    found: list[tuple[int, Fact]] = []
    for key in count_form.COUNTS:
        count = _obj(counts.get(key))
        each = {side: _obj(count.get(side)) for side in SIDES}
        league, line = _obj(count.get("league")), count.get("line")
        if any(_int(x.get("n")) != count_form.N for x in each.values()) or not isinstance(line, float):
            continue
        looked.append((key, each))
        pointed = count_form.way(count)
        usual, among = _int(league.get("over")), _int(league.get("n"))
        if pointed is None or usual is None or not among:
            continue
        params: dict[str, Any] = {"count": key, "way": pointed[0], "line": line, "usual": market_patterns.of_100(usual, among),
                                  "last": all(x.get("last") is True for x in each.values())}
        for side in SIDES:
            params |= {side: _int(each[side].get("over")), f"{side}_n": count_form.N, f"{side}_total": _int(each[side].get("total")),
                       f"{side}_team": str(names[side])}
        found.append((pointed[1], Fact(f"P:markets.{key}", "markets", COUNT_CODE, params)))
    if found:
        clearest = {f.ref for _, f in sorted(found, key=lambda x: -x[0])[:MAX_COUNTS]}
        return [f for _, f in found if f.ref in clearest]
    if not looked:
        return []
    first = looked[:MAX_COUNTS]
    return [Fact("P:markets.counts", "markets", COUNTS_APART_CODE, {
        "counts": [key for key, _ in looked], "n": count_form.N, **{f"{side}_team": str(names[side]) for side in SIDES},
        "totals": {key: [_int(each[side].get("total")) for side in SIDES] for key, each in first},
        "last": all(each[side].get("last") is True for _, each in first for side in SIDES)})]


def total_of(mean: Any, n: int) -> int | None:
    """A total of ``n`` matches from the mean the dossier keeps of them (two decimals): the whole number that mean is of, or None when
    it is of none - a figure is told as counted, never rounded into one."""
    if isinstance(mean, bool) or not isinstance(mean, (int, float)) or n <= 0 or mean < 0:
        return None
    total = round(mean * n)
    return total if abs(mean * n - total) <= 0.005 * n + 1e-9 else None


def _market_behind(market: str, blocks: Mapping[str, Mapping[str, Any]], have: Mapping[str, int]) -> dict[str, int]:
    """IA-539: what is behind a market's count in the same matches of each side - the goals it scored and conceded in them (``goals``),
    or in how many of them it scored and in how many it conceded (``btts``): what an analyst puts next to the count («suma 21 tantos a
    favor y 9 en contra en ese tramo»). All of both sides, or nothing: a sentence of two sides is not written with one."""
    out: dict[str, int] = {}
    for side in SIDES:
        n, block = have[side], blocks[side]
        if market == "goals":
            pair = (("for", total_of(block.get("goals_for"), n)), ("against", total_of(block.get("goals_against"), n)))
        else:
            blank, clean = _int(block.get("failed_to_score")), _int(block.get("clean_sheets"))
            pair = (("scored", None if blank is None or not 0 <= blank <= n else n - blank),
                    ("conceded", None if clean is None or not 0 <= clean <= n else n - clean))
        for name, value in pair:
            if value is None:
                return {}
            out[f"{side}_{name}"] = value
    return out


STAGE_WORDS: Final = frozenset({"next", "direct", "playoff"})
"""IA-517: the words of the engine's claims that are of the places of a competition's own next phase - what IA-376 and IA-389 tell from
the provider's table."""


def _named(names: Mapping[str, Any], claim: Mapping[str, Any]) -> list[str] | None:
    """IA-518: the sides of the other match a claim is about (``match``: home, away), by name - or None when one of them has none."""
    other = [names.get(str(t)) for t in claim.get("match", [])]
    return [str(n) for n in other] if len(other) == 2 and all(isinstance(n, str) and n.strip() for n in other) else None


def calendar_whole(content: Mapping[str, Any], side: str) -> bool:
    """IA-517: whether what the engine proved of a side may be told: A CALENDAR THAT MAY NOT BE WHOLE PROVES NOTHING. Of a table whose
    regulation does not say how many matches each club plays and whose calendar nobody read whole (``match_stakes.calendar`` other than
    ``fixed`` or ``schedule``), only when the packet's own check says the side's stage is whole (IA-347: ``table_games.<side>.matches``
    is known only then)."""
    if _obj(content.get("match_stakes")).get("calendar") in ("fixed", "schedule"):
        return True
    return _int(_obj(_obj(content.get("table_games")).get(side)).get("matches")) is not None


def stakes_facts(content: Mapping[str, Any]) -> list[Fact]:
    """IA-517: WHAT THE MATCH DECIDES FOR EACH SIDE, PROVED - facts of the story for sentences the code writes
    (``fbi.narrative.job.stakes_told``); no model is sent them. From the packet's ``match_stakes`` (``fbi.ai.match_stakes``: the scenarios
    engine's certificates, taken only from a reading made from the season as it stands): what a side has already reached or lost, what
    a result of this match reaches or loses whatever the others do, the points that are enough, whether its place is in its own
    hands and - IA-518 - the one other match that decides with its last one, by its sides' names (``match_stakes.claims``, three a
    side at most). One fact a claim, with the reference of its side's block and its line of the table
    (``P:match_stakes.<side>.<claim>.<places>``).

    Only where the calendar is whole (``calendar_whole``)."""
    block, fixture = _obj(content.get("match_stakes")), _obj(content.get("fixture"))
    pending = _int(block.get("pending"))
    out: list[Fact] = []
    for side in SIDES:
        mine, team = _obj(block.get(side)), _obj(fixture.get(side)).get("name")
        if not mine or not team or pending is None or not calendar_whole(content, side):
            continue
        names = _obj(block.get("names"))
        told = match_stakes.claims(mine, pending)
        if any(c["type"] == "combo" and _named(names, c) is None for c in told):
            told = match_stakes.claims(mine, pending, with_other=False)  # the other match cannot be named: what was told without it
        for claim in told:
            if claim["type"] == "combo":
                claim = {**claim, "other": _named(names, claim)}
            out.append(Fact(f"P:match_stakes.{side}.{claim['type']}.{claim['within']}", side, STAKE_CODE,
                            {"side": side, "team": str(team), **claim}))
    return out


_ZONE_OF: Final[dict[str, str]] = {"champion": "title", "promotion": "promotion", "promotion_direct": "promotion", "next": "playoff",
                                   "direct": "playoff", "playoff": "playoff"}
"""IA-517: the zone of the stakes (``move_facts``) each objective of the engine's claims is told of; staying up is the zone a side leaves."""


def _proved_too(move: Fact, claim: Fact) -> bool:
    """IA-517: whether what the match alone would move in the table (``move_facts``) is what the engine has PROVED of the same side and
    the same line of the table: «with the others on today's points it would move into the next phase's places with a win» says less than
    «with a win it goes through, whatever the others do», and is not told beside it."""
    if move.section != claim.section:
        return False
    words, down = str(claim.params.get("words")), str(claim.params.get("words")).startswith("relegation")
    if move.params.get("kind") == "up" and claim.params.get("type") == "enough":
        return move.params.get("zone_now") == "relegation" if down else move.params.get("zone") == _ZONE_OF.get(words)
    if move.params.get("kind") == "down" and claim.params.get("type") == "fail":
        return move.params.get("zone") == "relegation" if down else move.params.get("zone_now") == _ZONE_OF.get(words)
    return False


def gap_facts(content: Mapping[str, Any], news: Sequence[NewsKey], facts: Sequence[Fact]) -> list[Fact]:
    """IA-533 (the owner's third axis: «qué información falta»): what PrediGol does not have of the match, from what its packet says it lacks
    (``missing``, which the reading puts in the content it hands over) and from the story itself. Nothing for a content that does not say
    what its packet lacks: a gap is told only where it is known to be one."""
    if not isinstance(content.get("missing"), list):
        return []
    missing = {str(m) for m in content["missing"]}
    h2h = _obj(content.get("h2h"))
    met = _int(_obj(h2h.get("record")).get("n")) or _int(h2h.get("n")) or 0
    day = any(f.code == "match_intro" and f.params.get("match_day") for f in facts)
    found = {"news": not any(n.status in NEWS_STATUSES for n in news),
             "absences": ("absences" in missing or _obj(content.get("absences")).get("checked") is False
                          or _obj(content.get("coverage")).get("injuries") is False)
                         and not any(f.code in ("absence", "key_absences") for f in facts),
             "h2h": not met and not any(f.code == "h2h_meeting" for f in facts),
             "table": day and "standings" in missing and not any(f.code == RANK_CODE for f in facts),
             "stats": "stats" in missing}
    gaps = [g for g in GAPS if found[g]]
    return [Fact("P:missing", "risks", GAPS_CODE, {"gaps": gaps})] if gaps else []


def story_facts(content: Mapping[str, Any], results: Sequence[Result], news: Sequence[NewsKey]) -> Story:
    """The story of a match from its packet's blocks, the results settled by its moment and its news keys. Pure."""
    proved = stakes_facts(content)
    # IA-517: a side the engine tells of the next phase's places is not told of them again from the provider's table (IA-376, IA-389),
    # nor what the match alone would move in the table when the engine has proved more of the same line
    told = {f.section for f in proved if f.params.get("words") in STAGE_WORDS}
    moves = [m for m in move_facts(content) if not any(_proved_too(m, c) for c in proved)]
    facts = [*reading_facts(content), *rank_facts(content), *games_facts(content), *moves, *rival_facts(content),
             *played_facts(content), *last_facts(content), *left_facts(content),
             *(f for f in (*secured_facts(content), *enough_facts(content)) if f.section not in told), *proved,
             *calendar_facts(content), *formation_facts(content), *record_facts(content), *form_facts(content),
             *market_facts(content), *count_facts(content), *result_facts(results),
             *absence_facts(content),
             *meeting_facts(content)]
    facts += gap_facts(content, news, facts)  # IA-533
    have = {s: sum(1 for r in results if r.side == s) for s in SIDES}
    thin = any(have[s] < MIN_RESULTS for s in SIDES)
    brief: dict[str, int] = {}
    if thin:  # IA-532: what is not known is a fact of the story too, and what little is known may be told
        teams = _obj(content.get("fixture"))
        facts += [Fact(f"P:results.{s}", s, UNKNOWN_CODE, {"side": s, "team": str(_obj(teams.get(s)).get("name") or ""), "known": have[s]})
                  for s in SIDES if have[s] < MIN_RESULTS]
        if any(f.code == "match_intro" for f in facts) and any(f.code in BRIEF_PROOF for f in facts):
            brief = {"summary": LEAD_CAP, **dict.fromkeys(SIDES, SIDE_BASE + 1)}
            if any(f.code == "h2h_meeting" for f in facts):
                brief["h2h"] = H2H_CAP
    richness = {s: _richness(s, facts, news) for s in SIDES}
    caps: dict[str, int] = {}
    if not thin:
        caps["summary"] = LEAD_CAP
        for s in SIDES:
            caps[s] = SIDE_BASE + min(SIDE_MAX - SIDE_BASE, richness[s])
        if any(f.code == "h2h_meeting" for f in facts):
            caps["h2h"] = H2H_CAP
        if risky(facts, (n.status for n in news)):
            caps["risks"] = RISKS_CAP
    order = {s: i for i, s in enumerate(SECTIONS)}
    ordered = {s: caps[s] for s in sorted(caps, key=lambda k: order[k])}
    return Story(tuple(facts), ordered, richness, tuple(news), thin, brief)


# ── the API's side: the identity of the story as it stands now ────────────────────────────────────────────────────────

def story_of(conn: Conn, *, content: Mapping[str, Any], home_id: int, away_id: int, kickoff: datetime,
             data_at: datetime) -> Story:
    """The story of a match as its newest packet (``content``, the blocks the reading reads) and the results settled by that
    packet's moment tell it - the same function the worker writes from, so the hash a chronicle was stored with is the hash it is
    compared against."""
    results = recent_results(conn, home_id=home_id, away_id=away_id, kickoff=kickoff, at=data_at)
    return story_facts(content, results, news_keys(content.get("evidence")))
