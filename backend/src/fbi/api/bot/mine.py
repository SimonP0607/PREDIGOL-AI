"""🎯 Picks y parlays (UX-605): how many there are today and of which matches, why there are none, and how the ones the reader saved are going.

Never what is recommended, its odds nor its probability: that is seen on the page. Of what the reader saved it says the match, never the selection."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any, Final

from psycopg.rows import dict_row

from fbi.api.bot.football import when_is
from fbi.api.bot.turn import DASH, Turn, does, may_see, no_prices, points, who
from fbi.api.contracts.records import MatchRef, UserParlay, UserPick
from fbi.api.services import records
from fbi.api.services import today as page_today
from fbi.core import calendar
from fbi.customer import bot_teams, push
from fbi.customer.bot_say import e
from fbi.messaging import push_texts
from fbi.userdata import records as userdata

SAVED_SHOWN: Final = 3
OPEN_READ: Final = 100
PICKS_SQL: Final = """
SELECT f.kickoff_at, th.name AS home, ta.name AS away, th.is_national AS home_national, ta.is_national AS away_national
  FROM picks.daily_shown d
  JOIN core.fixtures f ON f.id = d.fixture_id
  JOIN core.teams th ON th.id = f.home_team_id
  JOIN core.teams ta ON ta.id = f.away_team_id
 WHERE d.day = %s ORDER BY f.kickoff_at, d.rank
"""
"""The matches of the picks the readers are shown today: which one it is, its price and its probability are not read."""


def _match(turn: Turn, m: Mapping[str, Any]) -> str:
    return f" {DASH} ".join(push_texts.team(str(m[s]), national=bool(m[f"{s}_national"]), locale=turn.locale) for s in ("home", "away"))


@does("p", door="picks")
def picks(turn: Turn, _: str) -> None:
    if who(turn) is None or not may_see(turn) or no_prices(turn):
        return
    with turn.conn.cursor(row_factory=dict_row) as cur:
        found = cur.execute(PICKS_SQL, (calendar.local_day(turn.at),)).fetchall()
    if not found:
        no_picks(turn)
        return
    ahead = [p for p in found if p["kickoff_at"] > turn.at]
    if ahead:
        lines = [turn.bold("picks_1") if len(ahead) == 1 else turn.bold("picks_n", n=len(ahead)), *(f"{turn.clock(p['kickoff_at'])}  {e(_match(turn, p))}" for p in ahead)]
        body = "\n".join(lines)
    else:
        body = turn.said("picks_past_1") if len(found) == 1 else turn.said("picks_past", n=len(found))
    turn.say(body, [turn.key("k_see_picks", page="/picks", main=True)], *_more(turn))


def _more(turn: Turn) -> list[list[Any]]:
    return [[turn.key("k_p_mine", "y"), turn.key("k_p_read", "l.5")], [turn.key("k_p_track", "f:faq:track")], [turn.key("k_p_about", "c:picks"), turn.key("k_p_parlays", "c:parlays")],
            [turn.back]]


def no_picks(turn: Turn) -> None:
    """What «Inicio» says of a day without them: how many matches were looked at, and that none met what is asked."""
    day = page_today.no_pick(turn.conn).data
    receives = bool(turn.reader is not None and push.state(turn.conn, turn.reader.user_id).devices)
    see = [turn.key("k_p_day", "d", main=True)]
    ask = [] if receives or not push.enabled() else [turn.key("k_p_notice", "n.a")]
    if day is not None and day.state == "none" and day.matches == 0:
        turn.say(f"{turn.bold('picks_no_day')}\n{turn.said('picks_no_day_why')}", [turn.key("k_mt_tomorrow", "d1")], *_more(turn))
        return
    if day is not None and day.state == "reviewing":
        turn.say(f"{turn.bold('picks_soon')}\n{turn.said('picks_soon_why')}", see, ask, *_more(turn))
        return
    why = turn.said("picks_0_why") if day is None or day.matches == 0 else turn.said("picks_0_of_1") if day.matches == 1 else turn.said("picks_0_of", n=day.matches)
    turn.say("\n\n".join([f"{turn.bold('picks_0')}\n{why} {turn.said('picks_0_never')}", *([turn.said("picks_0_later")] if receives else [])]),
             see, [turn.key("k_p_how", "f:faq:what_pick")], ask, [turn.key("k_p_mine", "y"), turn.back])


# ── how the reader is doing ─────────────────────────────────────────────────

@does("y", door="picks")
def going(turn: Turn, _: str) -> None:
    """What they saved: what is being played, what comes and how the last seven days ended; and the last parlay that is still open."""
    r = who(turn)
    if r is None or not may_see(turn) or no_prices(turn):
        return
    saved = records.user_picks(turn.conn, user_id=r.user_id, status="open", limit=OPEN_READ, at=turn.at).data
    playing = [p for p in saved if p.match.phase == "live"]
    coming = sorted((p for p in saved if p.match.phase != "live" and p.match.kickoff_at > turn.at), key=lambda p: p.match.kickoff_at)
    lines = []
    if playing:
        lines.append(turn.said("y_playing", n=len(playing), matches=_matches(turn, playing)))
    if coming:
        lines.append(turn.said("y_coming_1" if len(coming) == 1 else "y_coming", n=len(coming), when=when_is(turn, coming[0].match.fixture_id, coming[0].match.kickoff_at)))
    if week := _week(turn, r.user_id):
        lines.append(week)
    blocks = [f"{turn.bold('y_saved')}\n{points(lines)}"] if lines else []
    open_ = records.user_parlays(turn.conn, user_id=r.user_id, limit=1, status="open").data
    if open_:
        blocks.append(_parlay(turn, open_[0]))
    if not blocks:
        turn.say(f"{turn.bold('y_none')}\n{turn.said('y_none_how')}", [turn.key("k_y_how", "f:faq:save_pick")], [turn.key("k_see_picks", page="/picks")], [turn.back])
        return
    turn.say("\n\n".join(blocks), [turn.key("k_see_mine", page="/my-picks", main=True)], [turn.key("k_y_parlay", page="/my-picks#my-parlays")] if open_ else [],
             [turn.key("k_p_settled", "f:faq:void_half"), turn.back])


def _named(turn: Turn, m: MatchRef) -> str:
    """«Junior - Atlético Nacional», each team as the bot calls it."""
    return f" {DASH} ".join(bot_teams.called(found, turn.locale) if (found := bot_teams.team(turn.conn, side.id)) is not None else side.name for side in (m.home, m.away))


def _matches(turn: Turn, found: Sequence[UserPick]) -> str:
    """«Junior - Atlético Nacional, van 1-0», each match once."""
    seen: dict[int, str] = {}
    for p in found:
        m = p.match
        score = "" if m.live_home is None or m.live_away is None else turn.t["y_score"].format(score=f"{m.live_home}{DASH}{m.live_away}")
        seen.setdefault(m.fixture_id, f"{_named(turn, m)}{score}")
    return "; ".join(list(seen.values())[:SAVED_SHOWN])


def _week(turn: Turn, user_id: int) -> str | None:
    """«Esta semana terminaron 4: 3 ganados y 1 perdido.»"""
    g = userdata.history(turn.conn, user_id=user_id, period="7d", tz=str(turn.zone), at=turn.at, include_evaluation=False).get("my_picks")
    if g is None:
        return None
    parts = [turn.t[f"y_{name}{'_1' if n == 1 else ''}"].format(n=n) for name, n in (("won", g.won), ("lost", g.lost), ("back", g.push + g.void)) if n]
    done = g.won + g.lost + g.push + g.void
    return turn.said("y_week_1" if done == 1 else "y_week", n=done, how=turn.joined(parts)) if done else None


def _parlay(turn: Turn, p: UserParlay) -> str:
    """«Tu parlay del viernes. Van 2 de 3 cumplidas. Falta la de Junior-Atlético Nacional.»"""
    kept = [x.status for x in p.legs]
    waits = [x for x in p.legs if x.status == "PENDING"]
    title = turn.bold("y_parlay_named", name=p.name) if p.name else turn.bold("y_parlay", day=turn.day(p.created_at))
    if records.progress_of(p.status, list(kept)) in ("PARTIAL_LOST", "LOST"):
        return f"{title}\n{turn.said('y_parlay_lost')}"
    done = len(kept) - len(waits)
    said = turn.said("y_parlay_none", of=len(kept)) if done == 0 else turn.said("y_parlay_done", n=done, of=len(kept))
    left = turn.said("y_parlay_one", match=_named(turn, waits[0].match)) if len(waits) == 1 else turn.said("y_parlay_next", match=_named(turn, waits[0].match),
                                                                                                         when=when_is(turn, waits[0].match.fixture_id, waits[0].match.kickoff_at)) if waits else ""
    return f"{title}\n{said} {left}".rstrip()
