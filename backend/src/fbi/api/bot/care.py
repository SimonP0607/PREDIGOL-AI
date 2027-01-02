"""🧡 Cuidarme (UX-605): slowing down, being kept out by a house and whom to talk to. Here there are no picks, no odds and no way back to playing.

The pause itself is chosen in the profile: the bot explains it and opens the screen. Who writes that they may hurt themselves gets the lines to call first, and no menu."""

from __future__ import annotations

from typing import Final

from fbi.api.bot.turn import Turn, does, paused_until, points
from fbi.customer import bot_help as help_
from fbi.customer.bot_say import e

PAUSE: Final = "/profile#wellbeing"
READ: Final = "/legal/responsible-gaming"


@does("cu", door="care")
def _care(turn: Turn, _: str) -> None:
    turn.say(f"{turn.bold('cu_title')}\n{turn.said('cu_what')}", [turn.key("k_cu_pause", "cu.p"), turn.key("k_cu_football", "f:faq:football_only")], [turn.key("k_cu_hurts", "cu.d")],
             [turn.key("k_cu_out", "cu.x")], [turn.key("k_cu_talk", "cu.t")], [turn.back])


@does("cu.p", door="care")
def _pause(turn: Turn, _: str) -> None:
    until = paused_until(turn)
    if until is not None:
        turn.say(f"{turn.bold('cu_paused', date=turn.date(until))}\n{turn.said('cu_paused_how')}", [turn.key("k_cu_longer", page=PAUSE)], [turn.key("k_cu_talk", "cu.t"), turn.back])
        return
    turn.say(f"{turn.bold('cu_pause')}\n{turn.said('cu_pause_how')}", [turn.key("k_cu_days", page=PAUSE, main=True)], [turn.key("k_cu_talk", "cu.t"), turn.back])


@does("cu.d", door="care")
def hurts(turn: Turn, _: str) -> None:
    """Whom the game is hurting: that it can be stopped, who answers at any hour and what can be done today."""
    turn.say(f"{turn.bold('cu_thanks')}\n{turn.said('cu_not_alone')}\n\n{turn.bold('cu_today')}\n{points([turn.said('cu_do_pause'), turn.said('cu_do_out')])}",
             [turn.key("k_cu_pause", page=PAUSE, main=True)], [turn.key("k_cu_read", page=READ)], [turn.key("k_person", "w")])


@does("cu.x", door="care")
def _kept_out(turn: Turn, _: str) -> None:
    turn.say(f"{turn.bold('cu_out')}\n{turn.said('cu_out_how')}", [turn.key("k_cu_read", page=READ, main=True)], [turn.key("k_cu_pause", "cu.p"), turn.back])


@does("cu.t", door="care")
def _whom(turn: Turn, _: str) -> None:
    turn.say(f"{turn.bold('cu_whom')}\n{turn.said('cu_whom_how')}", [turn.key("k_cu_read", page=READ, main=True)], [turn.key("k_person", "w"), turn.back])


def crisis(turn: Turn) -> None:
    """Where to call right now. No menu: whoever reads it needs one thing."""
    turn.door = "care"
    turn.say(e(help_.crisis(turn.locale)), [turn.key("k_responsible", page=READ)], [turn.key("k_person", "w")])
