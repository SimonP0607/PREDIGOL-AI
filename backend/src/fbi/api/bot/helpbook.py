"""What the bot answers with the page's own help (``fbi.customer.bot_help``): its questions, its dictionary and what each page is for, word for word."""

from __future__ import annotations

from collections.abc import Sequence

from fbi.api.bot import person
from fbi.api.bot.turn import Door, Turn, does
from fbi.customer import bot_help as help_
from fbi.customer.bot_say import Key, b, e

DOOR_OF_ANSWER: dict[str, Door] = {
    **dict.fromkeys(("cant_sign_in", "create_account", "change_password", "change_email", "alias", "two_steps", "devices", "language_zone", "install", "my_data",
                     "delete_account", "legal_texts"), "account"),
    **dict.fromkeys(("price", "how_pay", "paid", "renew", "cancel", "membership_ends", "trial", "telegram"), "membership"),
    **dict.fromkeys(("when_lineups", "tv", "follow_team", "which_leagues"), "football"),
    **dict.fromkeys(("no_pick", "forecast_pick", "no_forecast", "who_forecasts", "guarantee", "track", "what_pick", "when_picks", "save_pick", "own_selection", "parlay",
                     "when_settled", "void_half", "units", "excel"), "picks"),
    **dict.fromkeys(("which_houses", "my_houses"), "odds"), **dict.fromkeys(("pool", "challenge"), "games"),
    **dict.fromkeys(("emails", "push", "goals", "push_iphone"), "notices"), **dict.fromkeys(("should_bet", "get_help", "football_only"), "care"),
    "no_mail": "trouble", "report_context": "person", "what_is": "learn"}
"""The door each question of the help is counted in; the dictionary's and the pages' are «learn»."""


def door_of(answer_id: str) -> Door:
    kind, _, name = answer_id.partition(":")
    return DOOR_OF_ANSWER.get(name, "learn") if kind == "faq" else "learn"


@does("h")
def _topics(turn: Turn, _: str) -> None:
    keys = [Key(topic.label, data=f"c:{topic.id}") for topic in help_.topics(turn.locale)]
    turn.say(turn.said("help"), *[keys[i:i + 2] for i in range(0, len(keys), 2)], [turn.key("k_person", "w")], [turn.back])


@does("c")
def _topic(turn: Turn, topic_id: str) -> None:
    topic = next((x for x in help_.topics(turn.locale) if x.id == topic_id), None)
    if topic is None:
        _topics(turn, "")
        return
    found = [a for a in (help_.answer(turn.locale, i) for i in topic.answers) if a is not None]
    turn.say(e(topic.intro), *[[Key(a.title, data=f"f:{a.id}")] for a in found], [turn.key("k_topics", "h")])


@does("f")
def _shown(turn: Turn, answer_id: str) -> None:
    show(turn, answer_id)


def show(turn: Turn, answer_id: str, others: Sequence[help_.Answer] = ()) -> None:
    """An answer of the help. ``others``: the next ones that were found, behind «No es eso»."""
    a = help_.answer(turn.locale, answer_id)
    if a is None:
        _topics(turn, "")
        return
    turn.door = door_of(a.id)
    rest = ",".join(o.id for o in others)
    turn.say(f"{b(a.title)}\n{e(a.text.replace('{reach}', turn.t['reach']))}", [Key(a.open or turn.t["k_page"], page=a.page)],
             [turn.key("k_served", "ok"), turn.key("k_not", f"no:{rest}"[:64])])


def blocked(turn: Turn) -> str:
    """What is said to who asks what to bet on: the same as on the page."""
    return e(help_.blocked(turn.locale))


@does("no")
def _others(turn: Turn, rest: str) -> None:
    """«No es eso»: the other answers that were found, if there were, and a person."""
    found = [a for a in (help_.answer(turn.locale, i) for i in rest.split(",")) if a is not None]
    if found:
        turn.say(turn.said("others"), *[[Key(a.title, data=f"f:{a.id}")] for a in found], [turn.key("k_person", "w")])
    else:
        nothing(turn)


@does("ok")
def _served(turn: Turn, _: str) -> None:
    turn.say(turn.said("served"), [turn.back])


def nothing(turn: Turn, text: str | None = None) -> None:
    """Nothing in the help: three questions of it, and a person, who gets what they wrote without writing it again."""
    turn.door = "unknown"
    keys = [[Key(a.title, data=f"f:{a.id}")] for a in help_.suggested(turn.locale)]
    if text is None or not person.can_send(turn, text):
        turn.say(f"{turn.said('nothing')} {turn.said('suggest')}", *keys, [turn.key("k_person", "w")], [turn.back])
        return
    owner = person.owner_name(turn.conn)
    turn.say(f"{turn.said('nothing_of', text=text)}\n\n{turn.said('suggest_or_send', owner=owner)}", *keys, [turn.key("k_send_to", "w1", owner=owner)], [turn.back])


@does("k")
def _step(turn: Turn, rest: str) -> None:
    flow, _, name = rest.partition(":")
    step = help_.step(turn.locale, flow, name or "start")
    if step is None:
        _topics(turn, "")
        return
    turn.door = {"signin": "account", "pay": "membership", "nopicks": "picks"}.get(flow, turn.door)  # type: ignore[assignment]

    def leads(to: str) -> str:
        if to == "person":
            return "w"
        return f"k:{flow}:{to.removeprefix('step:')}" if to.startswith("step:") else f"c:{to.removeprefix('topic:')}" if to.startswith("topic:") else f"f:{to}"

    turn.say(e(step.ask), *[[Key(label, data=leads(to))] for label, to in step.options], [turn.back])
