"""What «La polla» (UX-563) does with nobody asking: PrediGol's own group, PrediGol's score of each match, and the end of each round and of each group.

* PrediGol's own group (``OFFICIAL``) is made as soon as the first matches of a tournament are known, once for each: its first reader finds it there.
* PrediGol plays the score it sees as the likeliest. It is read off its last forecast before the match - the figures the page of the match states,
  as the one distribution over the score that says them (``reader_lines.whole_match``) -, and written once the match starts. With no forecast that says
  a score it has none, like anybody who did not say one.
* A group ends with its last match: its round's, or its competition's (``over``). Where each one ended is written then, and the messenger tells them.
  A calendar comes a stretch at a time, so that nothing else is known does not say that nothing else is to come: it is better told late than wrong.
* A round ends with its last match (UX-594): where each one who played it stands then is written too, and the messenger tells them. One put off to
  another week is not waited for.

The keeper of the API's answers runs it every few minutes (``fbi.api.warm``); several processes may do it at once, and whoever writes first counts.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime, timedelta
from typing import Final

import numpy as np

from fbi.api.cache import shared
from fbi.api.repositories import Conn, Row, fetch_all
from fbi.api.services import forecast, pools
from fbi.api.services.reader_lines import whole_match
from fbi.competitions.stages import classify, match_day_of, stage_of
from fbi.core.clock import now
from fbi.customer import pools as store
from fbi.market import reader_lines as rl
from fbi.market.reader_lines import line_of
from fbi.statmath.score_game import MOST_GOALS, Score

KEPT_SECONDS: Final = 450.0
"""Of what is due, as the keeper of the API's answers keeps them: it looks every five minutes."""
OFFICIAL: Final = ((239, "La polla de PrediGol"),)
"""The competitions PrediGol opens a group of, by their number in the data: the Liga BetPlay (the owner, 27-dic-2026)."""
ENOUGH: Final = 30
"""The matches a tournament has ahead for a group of PrediGol's to be worth opening while it is being played."""
A_ROUND: Final = 8
"""And before its first match, the ones of a round: its calendar comes a round at a time, and nobody is late to it."""
NEVER_TOLD: Final = timedelta(days=3)
"""A match still to start this long after its time is not waited for."""
AFTER_FINAL: Final = timedelta(hours=20)
"""A final is waited for a little longer: its other match may not be known yet."""
NOTHING_ELSE: Final = timedelta(days=14)
"""A league without a final is over when nothing else is to be played for this long. The last day the data gives a season is no help: it is the one of
the last match known so far, and moves on with each stretch of the calendar."""
NO_FINAL_YET: Final = timedelta(days=75)
"""A cup that has not had its final, for this long: its next round may be drawn weeks after the last one."""
ROUND_NEWS: Final = timedelta(hours=30)
"""How long after its last match started the end of a round is still news."""

AHEAD_SQL: Final = """
SELECT s.id AS season_id, f.round, count(*) FILTER (WHERE f.status_group = 'scheduled' AND f.kickoff_at > %(at)s) AS ahead,
       count(*) FILTER (WHERE f.status_group IN ('live', 'finished')) AS played
  FROM core.fixtures f
  JOIN core.competition_seasons s ON s.id = f.competition_season_id AND s.season >= %(since)s
  JOIN core.competitions c ON c.id = s.competition_id AND c.is_tracked AND c.provider_league_id = %(league)s
 GROUP BY s.id, f.round
"""
HELD_SQL: Final = "SELECT competition_season_id, tournament FROM customer.pools WHERE official"
MATCHES_SQL: Final = f"""
SELECT f.id, f.round, f.kickoff_at, f.status_group, f.status_short, c.competition_type, r.reg_goals_home IS NOT NULL AS counted
  FROM customer.pools p JOIN core.fixtures f ON {store.IN_POOL} JOIN core.competition_seasons s ON s.id = f.competition_season_id
  JOIN core.competitions c ON c.id = s.competition_id LEFT JOIN core.fixture_results r ON r.fixture_id = f.id
 WHERE p.id = %(pool)s ORDER BY f.kickoff_at, f.id
"""


def likeliest(conn: Conn, fixture_id: int, *, at: datetime) -> tuple[Score, datetime] | None:
    """The score PrediGol's forecast of a match sees as the likeliest, as it was known at ``at``, and since when it said it."""
    if not forecast.users_may_see():
        return None
    said = {(str(r["market_key"]), str(r["selection"]), line_of(r["line"])): (float(r["p"]), r["known_at"])
            for r in forecast.stated_rows(conn, fixture_id, at=at) if r["calibration"] == forecast.CALIBRATED}
    whole = whole_match(said, home_by=rl.load().home_by)
    if whole is None:
        return None
    p = whole.goals.score.p
    home, away = (int(x) for x in np.unravel_index(int(p.argmax()), p.shape))
    return Score(min(home, MOST_GOALS), min(away, MOST_GOALS)), whole.at


def call_of(conn: Conn, fixture_id: int, kickoff: datetime) -> Score | None:
    """PrediGol's score of a match that started: the one written, or the one it had then, written now."""
    held = store.calls(conn, [fixture_id]).get(fixture_id)
    if held is not None:
        return held.score
    found = likeliest(conn, fixture_id, at=kickoff)
    store.write_call(fixture_id, None if found is None else found[0], known_at=None if found is None else found[1], at=now())
    return None if found is None else found[0]


def _open_official(conn: Conn, at: datetime) -> int:
    held = {(int(r["competition_season_id"]), r["tournament"]) for r in fetch_all(conn, HELD_SQL)}
    made = 0
    for league, name in OFFICIAL:
        known: dict[tuple[int, str | None], tuple[int, int]] = {}
        for r in fetch_all(conn, AHEAD_SQL, {"league": league, "at": at, "since": at.year - 1}):
            key = (int(r["season_id"]), pools.tournament_of(r["round"]))
            ahead, played = known.get(key, (0, 0))
            known[key] = (ahead + int(r["ahead"]), played + int(r["played"]))
        for (season, tournament), (ahead, played) in known.items():
            if ahead >= (ENOUGH if played else A_ROUND) and (season, tournament) not in held:
                made += store.open_official(name, season, tournament, at=at)
    return made


def over(rows: Sequence[Row], *, at: datetime, alone: bool, cup: bool = False) -> bool:
    """Whether the last match of a group was played. ``alone``: it follows one round. A match put off is waited for ``NEVER_TOLD``; a competition ends
    with its final (``AFTER_FINAL``), or when nothing else comes: ``NOTHING_ELSE`` in a league, ``NO_FINAL_YET`` in a cup. Pure."""
    if not rows or any(m["status_group"] == "live" for m in rows):
        return False
    if any(m["status_group"] in ("scheduled", "postponed") and m["kickoff_at"] > at - NEVER_TOLD for m in rows):
        return False
    if alone:
        return True
    last = rows[-1]
    final = classify(stage_of(last["round"]), numbered=match_day_of(last["round"]) is not None).role == "final"
    return bool(at - last["kickoff_at"] > (AFTER_FINAL if final else NO_FINAL_YET if cup else NOTHING_ELSE))


def round_over(rows: Sequence[Row], *, at: datetime) -> str | None:
    """The round of a group that has just been played whole, while it is news (``ROUND_NEWS``): none of its matches in play nor about to be played, and the
    score of each one that ended known. One put off beyond ``NEVER_TOLD`` is not waited for. Pure."""
    rounds: dict[str, list[Row]] = {}
    for m in rows:
        if m["round"]:
            rounds.setdefault(m["round"], []).append(m)
    ended: list[tuple[datetime, str]] = []
    for label, of in rounds.items():
        played = [m["kickoff_at"] for m in of if m["status_group"] == "finished"]
        waits = any(m["status_group"] == "live" or (m["status_group"] in ("scheduled", "postponed") and abs(m["kickoff_at"] - at) < NEVER_TOLD)
                    or (m["status_short"] in pools.PLAYED and not m["counted"]) for m in of)
        if played and not waits:
            ended.append((max(played), label))
    last = max(ended, default=None)
    return last[1] if last is not None and at - last[0] < ROUND_NEWS else None


def _end(conn: Conn, at: datetime) -> tuple[int, int]:
    """The groups whose last match was played, and the ones with a round that has just ended."""
    ended = rounds = 0
    for p in store.going(conn):
        rows = fetch_all(conn, MATCHES_SQL, {"pool": p.id})
        if over(rows, at=at, alone=p.round is not None, cup=bool(rows) and rows[0]["competition_type"] != "domestic_league"):
            s = pools.standing(conn, p.id, p.predigol)
            store.end(p.id, s.place if s.rounds else {}, at=at)
            ended += 1
        elif p.round is None and (label := round_over(rows, at=at)) is not None and label != p.last_round:
            played = {who for who, of in store.tallies(conn, p.id).items() if label in of}
            store.round_over(p.id, label, {who: place for who, place in pools.standing(conn, p.id, p.predigol).place.items() if who in played}, at=at)
            rounds += 1
    return ended, rounds


@shared(KEPT_SECONDS)
def ready(conn: Conn) -> dict[str, int]:
    """Everything that is due: how many groups of PrediGol's were opened, scores of its own written, groups ended and rounds ended."""
    at = now()
    opened = _open_official(conn, at)
    waiting = store.without_call(conn)
    for fixture_id, kickoff in waiting:
        call_of(conn, fixture_id, kickoff)
    ended, rounds = _end(conn, at)
    return {"opened": opened, "calls": len(waiting), "ended": ended, "rounds": rounds}


__all__ = ["A_ROUND", "ENOUGH", "KEPT_SECONDS", "OFFICIAL", "ROUND_NEWS", "call_of", "likeliest", "over", "ready", "round_over"]
