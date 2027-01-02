"""🎮 Juegos (UX-605): how the reader is doing in their pools and what they lack, the challenge of the day and who is right more often, they or PrediGol. Nothing is played here."""

from __future__ import annotations

from collections.abc import Sequence

from fbi.api.bot.football import when_is
from fbi.api.bot.turn import Turn, does, may_see, points, who
from fbi.api.services import pools as page_pools
from fbi.api.services import votes as page_votes
from fbi.customer import challenge, pools
from fbi.customer.bot_say import Key
from fbi.statmath.player_path import TRIES

POOLS_SHOWN = 3


@does("j", door="games")
def _games(turn: Turn, _: str) -> None:
    turn.say(f"{turn.bold('j_title')}\n{turn.said('j_what')}", [turn.key("k_j_pool", "j.p"), turn.key("k_j_challenge", "j.r")], [turn.key("k_j_votes", "j.v")],
             [turn.key("k_j_rules", "f:faq:pool")], [turn.back])


def _place(turn: Turn, n: int) -> str:
    return f"{n}.º" if turn.locale == "es" else f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


@does("j.p", door="games")
def pool(turn: Turn, _: str) -> None:
    """Their place in each pool and the scores they have not put, with when the first one closes."""
    r = who(turn)
    if r is None or not may_see(turn):
        return
    mine = [g for g in pools.mine(turn.conn, r.user_id) if g.pool.state == "open"][:POOLS_SHOWN]
    rules = turn.key("k_j_rules", "f:faq:pool")
    if not mine:
        turn.say(f"{turn.bold('j_none')}\n{turn.said('j_none_how')}", [turn.key("k_j_open", page="/polla", main=True)], [rules, turn.back])
        return
    lacking = pools.missing(turn.conn, r.user_id, at=turn.at)
    blocks: list[str] = []
    for g in mine:
        t = page_pools.table(turn.conn, r.user_id, g.pool.id).data
        me = next((x for x in [*t.rows, *([t.me] if t.me else [])] if x.me), None)
        if me is None or not t.rounds:
            blocks.append(f"{turn.bold('j_pool_new', pool=g.pool.name)}\n{turn.said('j_pool_new_how')}")
            continue
        first = max(x.points for x in t.rows)
        title = turn.bold("j_pool", pool=g.pool.name, place=_place(turn, me.place), of=t.players)
        blocks.append(f"{title}\n{turn.said('j_points_first', points=turn.points(me.points)) if me.points >= first else turn.said('j_points', points=turn.points(me.points), first=first)}")
    gone = {x.fixture_id: x for x in lacking if any(g.pool.id == x.pool_id for g in mine)}
    if gone:
        soon = min(gone.values(), key=lambda x: x.kickoff_at)
        blocks.append(turn.said("j_lacks_1" if len(gone) == 1 else "j_lacks", n=len(gone), when=when_is(turn, soon.fixture_id, soon.kickoff_at)))
    one = mine[0].pool.id if len(mine) == 1 else None
    main = turn.key("k_j_scores" if gone else "k_j_open", page=f"/polla/{one}" if one else "/polla", main=True)
    turn.say("\n\n".join(blocks), [main], [rules], [turn.key("k_j_today", "j.r"), turn.back])


@does("j.r", door="games")
def riddle(turn: Turn, _: str) -> None:
    """The challenge: whether today's is played, and how many days in a row. Never who it is."""
    r = who(turn)
    if r is None or not may_see(turn):
        return
    day = challenge.day_of(turn.at)
    hidden, play, record = challenge.of_day(turn.conn, day), challenge.play_of(turn.conn, r.user_id, day), challenge.record_of(turn.conn, r.user_id, day)
    see: Sequence[Key] = [turn.key("k_j_play", page="/reto", main=True)]
    if hidden is None:
        turn.say(turn.said("j_no_riddle"), [turn.key("k_j_pool", "j.p"), turn.back])
        return
    if play.finished:
        said = turn.bold("j_solved_1" if len(play.tried) == 1 else "j_solved", n=len(play.tried)) if play.solved else turn.bold("j_failed")
        see = [turn.key("k_j_see", page="/reto")]
    elif play.tried:
        said = turn.bold("j_trying_1" if TRIES - len(play.tried) == 1 else "j_trying", n=TRIES - len(play.tried))
    else:
        said = f"{turn.bold('j_riddle')}\n{turn.said('j_riddle_how', n=TRIES)}"
    more = [*([turn.said("j_streak", n=record.streak)] if record.streak > 1 else []), *([turn.said("j_record", n=record.solved, of=record.played)] if record.played > 1 else [])]
    turn.say("\n".join([said, *more]), see, [turn.key("k_j_pool", "j.p"), turn.back])


@does("j.v", door="games")
def duel(turn: Turn, _: str) -> None:
    """The reader against PrediGol, in the matches where both said who would win."""
    r = who(turn)
    if r is None or not may_see(turn):
        return
    d = page_votes.duel(turn.conn, r.user_id)
    see = [turn.key("k_j_vote", page="/matches", main=True)]
    if d.compared < d.needed:
        said = f"{turn.bold('j_votes')}\n{turn.said('j_votes_how')}" if d.votes == 0 else f"{turn.bold('j_votes_1' if d.votes == 1 else 'j_votes_n', n=d.votes)}\n{turn.said('j_votes_soon', needed=d.needed, n=d.compared)}"
    else:
        lines = points([turn.said("j_yours", n=d.reader), turn.said("j_ours", n=d.predigol)])
        name = "j_ahead" if d.reader > d.predigol else "j_behind" if d.reader < d.predigol else "j_even"
        said = f"{turn.bold(name)}\n{lines}\n\n{turn.said('j_compared', n=d.compared)}"
    turn.say(said, see, [turn.key("k_d_games", "j"), turn.back])
