"""📚 Aprender (UX-605): what an odds is and how a pick is read, in five steps of a minute with a question each; the dictionary, what each page is for and what is new.

The steps are the bot's own; the dictionary and the pages are the help's (``fbi.customer.bot_help``), and the news are the page's (``fbi.customer.updates``)."""

from __future__ import annotations

from typing import Final

from fbi.api.bot.turn import Does, Turn, does, football_only, may_see, no_prices, points
from fbi.customer import bot_help as help_
from fbi.customer import updates
from fbi.customer.bot_say import Key, e

STEPS: Final = 5
RIGHT: Final = {1: 2, 2: 1, 3: 2, 4: 2, 5: 1}
"""Which of the two answers of each question is right."""
A_PAGE: Final = 10
NEW_SHOWN: Final = 3


@does("l", door="learn")
def _learn(turn: Turn, _: str) -> None:
    pages, new = turn.key("k_l_pages", "l.p"), turn.key("k_l_new", "l.n")
    if football_only(turn):  # the steps and the dictionary are about odds
        turn.say(turn.said("l_title_football"), [pages, new], [turn.back])
        return
    turn.say(f"{turn.bold('l_title')}\n{turn.said('l_title_how')}", [turn.key("k_l_begin", "l.1", main=True)], [turn.key("k_l_words", "l.d"), pages], [new], [turn.back])


def _step(turn: Turn, n: int) -> None:
    if no_prices(turn):
        return
    turn.say(f"{turn.bold('l_step', n=n, of=STEPS, name=turn.t[f'l{n}_name'])}\n{turn.said(f'l{n}_text')}\n\n{turn.said(f'l{n}_ask')}",
             [turn.key(f"k_l{n}_1", f"l.a:{n},1"), turn.key(f"k_l{n}_2", f"l.a:{n},2")])


def _opens(n: int) -> Does:
    return lambda turn, _: _step(turn, n)


for _n in range(1, STEPS + 1):
    does(f"l.{_n}", door="learn")(_opens(_n))


@does("l.a")
def _answered(turn: Turn, rest: str) -> None:
    """Whether it was that one, why, and the next step."""
    n, _, said = rest.partition(",")
    if not (n.isdecimal() and said in ("1", "2") and 1 <= int(n) <= STEPS):
        _learn(turn, "")
        return
    step, right = int(n), RIGHT[int(n)] == int(said)
    title = turn.bold("l_right") if right else turn.bold("l_wrong", answer=turn.t[f"k_l{step}_{RIGHT[step]}"])
    if step == STEPS:
        see = [turn.key("k_see_picks", page="/picks", main=True)] if may_see(turn, quiet=True) else []
        turn.say(f"{title}\n{turn.said(f'l{step}_why')}\n\n{turn.bold('l_done')}\n{turn.said('l_done_how')}", see, [turn.key("k_l_words", "l.d"), turn.back])
        return
    turn.say(f"{title}\n{turn.said(f'l{step}_why')}", [turn.key("k_l_next", f"l.{step + 1}", main=True, n=step + 1, name=turn.t[f"l{step + 1}_link"])], [turn.key("k_l_stop", "l")])


@does("l.d", door="learn")
def _dictionary(turn: Turn, rest: str) -> None:
    """The words, ten at a time in alphabetical order; any of them, by writing it."""
    words = sorted((a for a in help_.answers(turn.locale) if a.id.startswith("term:")), key=lambda a: help_.fold(a.title))
    pages = -(-len(words) // A_PAGE)
    n = min(int(rest), pages - 1) if rest.isdecimal() and len(rest) < 4 else 0
    keys = [Key(a.title, data=f"f:{a.id}") for a in words[n * A_PAGE:(n + 1) * A_PAGE]]
    turn.say(f"{turn.bold('l_words', n=len(words))}\n{turn.said('l_words_how', page=n + 1, of=pages)}", *[keys[i:i + 2] for i in range(0, len(keys), 2)],
             [*([turn.key("k_l_before", f"l.d:{n - 1}")] if n else []), *([turn.key("k_l_after", f"l.d:{n + 1}")] if n + 1 < pages else [])], [turn.key("k_d_learn", "l"), turn.back])


@does("l.p", door="learn")
def _pages(turn: Turn, _: str) -> None:
    keys = [Key(a.title, data=f"f:{a.id}") for a in help_.answers(turn.locale) if a.id.startswith("how:")]
    turn.say(turn.said("l_pages"), *[keys[i:i + 2] for i in range(0, len(keys), 2)], [turn.key("k_d_learn", "l"), turn.back])


@does("l.n", door="learn")
def _new(turn: Turn, _: str) -> None:
    """The last three things of «Novedades»."""
    found = sorted((u for u in updates.catalog() if u.day <= turn.at.astimezone(turn.zone).date()), key=lambda u: u.id, reverse=True)[:NEW_SHOWN]
    turn.say(f"{turn.bold('l_new')}\n{points([e(u.title(turn.locale)) for u in found])}", [turn.key("k_l_all_new", page="/updates", main=True)], [turn.key("k_d_learn", "l"), turn.back])

