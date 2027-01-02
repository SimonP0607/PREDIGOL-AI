"""🛠 Algo no funciona (UX-605): whether PrediGol is working right now, what to try and, if it is a mistake in a match, a person with the match and what was written.

Whether it works is not guessed: every quarter of an hour an account walks the pages as a reader does (``fbi.ops.synthetic``), and what is told is how its last walk went."""

from __future__ import annotations

from datetime import timedelta
from typing import Final

from fbi.api.bot import football, person
from fbi.api.bot.turn import Turn, does, ids, press, steps, who
from fbi.customer import support
from fbi.customer.bot_say import e

JOURNEY: Final = "synthetic_journey"
JOURNEY_SQL: Final = "SELECT status, finished_at FROM raw.ingestion_runs WHERE job_type = %s AND finished_at IS NOT NULL ORDER BY started_at DESC LIMIT 1"
FRESH: Final = timedelta(minutes=40)
"""A walk older than this says nothing of now."""


@does("t", door="trouble")
def _trouble(turn: Turn, _: str) -> None:
    turn.say(turn.bold("t_title"), [turn.key("k_t_page", "t.p"), turn.key("k_t_data", "t.d")], [turn.key("k_t_mail", "f:faq:no_mail"), turn.key("k_t_notices", "n.q")],
             [turn.key("k_ac_in", "k:signin:start")], [turn.key("k_t_other", "w.n")], [turn.back])


@does("t.p", door="trouble")
def page(turn: Turn, _: str) -> None:
    """«La página no carga»."""
    row = turn.conn.execute(JOURNEY_SQL, (JOURNEY,)).fetchone()
    status, seen = row if row is not None and turn.at - row[1] < FRESH else (None, turn.at)
    if status is not None and status != "completed":  # it is known already: nobody is asked to tell us
        turn.say(f"{turn.bold('t_down')}\n{turn.said('t_down_how')}", [turn.key("k_t_loaded", "ok"), turn.key("k_t_look", "t.p")], [turn.back])
        return
    minutes = max(1, int((turn.at - seen).total_seconds() // 60))
    title = turn.bold("t_try") if status is None else f"{turn.bold('t_up')}\n{turn.said('t_up_1' if minutes == 1 else 't_up_ago', n=minutes)}"
    turn.say(f"{title}\n{steps(turn, 't_do_1', 't_do_2', 't_do_3')}", [turn.key("k_t_loaded", "ok"), turn.key("k_t_same", "t.s")], [turn.back])


@does("t.s", door="trouble")
def _same(turn: Turn, _: str) -> None:
    """«Sigue igual»: a person, told that the usual was tried."""
    r = who(turn)
    if r is not None and not person.already(turn, r, turn.t["t_told"]):
        person.new_question(turn, r, turn.t["t_told"], category="technical", context={"tried": ["page"]})


# ── a mistake in a match ────────────────────────────────────────────────────

@does("t.d", door="trouble")
def _data(turn: Turn, _: str) -> None:
    if who(turn) is not None:
        turn.say(turn.said("t_data"), ask=turn.t["t_data_hint"])


def wrong(turn: Turn, text: str) -> None:
    """What is wrong, in their words: the match is looked for in them, and it is asked whether it is that one. What they wrote stays in the message, for the button."""
    turn.door = "trouble"
    if who(turn) is None:
        return
    if len(text) > support.MAX_TEXT:
        turn.say(turn.said("too_long"), [turn.back])
        return
    found = football.match_in(turn, text)
    if found is None:
        turn.say(f"{turn.said('t_which')}\n\n«{e(text)}»", ask=turn.t["t_which_hint"])
        return
    turn.say(f"{football.told(turn, found)}\n{turn.said('t_is_it')}\n\n«{e(text)}»", [turn.key("k_t_yes", f"t.y:{found.id}", main=True), turn.key("k_t_another", "t.o")], [turn.back])


@does("t.o")
def _another(turn: Turn, _: str) -> None:
    """«Es otro»: the teams are asked for, and what they had written is kept in the question."""
    text = person.written_in(turn.quoted)
    if not text:
        _data(turn, "")
    else:
        turn.say(f"{turn.said('t_which')}\n\n«{e(text)}»", ask=turn.t["t_which_hint"])


def named(turn: Turn, quoted: str, teams: str) -> None:
    """The answer to «¿De qué partido?»: the match of those teams, and what they had written."""
    text, found = person.written_in(quoted), football.match_in(turn, teams)
    if found is None or not text:  # it is the person's to find out: with the teams as they wrote them
        r = who(turn)
        if r is not None:
            person.new_question(turn, r, f"{text}\n{teams}".strip()[:support.MAX_TEXT], category="wrong_data")
        return
    turn.say(f"{football.told(turn, found)}\n{turn.said('t_is_it')}\n\n«{e(text)}»", [turn.key("k_t_yes", f"t.y:{found.id}", main=True), turn.key("k_t_another", "t.o")], [turn.back])


@does("t.y", door="trouble")
def _send(turn: Turn, rest: str) -> None:
    r, text, match = who(turn), person.written_in(turn.quoted), next(iter(ids(rest)), None)
    if r is None:
        return
    if not text or match is None:
        press(turn, "t.d")
        return
    if not person.already(turn, r, text):
        person.new_question(turn, r, text, category="wrong_data", context={"match_id": match}, thanks="t_thanks")
