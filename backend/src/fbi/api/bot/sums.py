"""💹 Cuotas y cuentas (UX-605): what a bet pays, what an odds says, a price written another way, a parlay and what the house keeps.

``read`` takes a message and says which sum it asks for, or None when it is not one: every word of it has to be of a sum («20 mil a 1.85», «cuánto paga 1.5 x 1.8 x 2 con
10 mil», «-110»), so that a sentence that happens to hold two figures is never answered with an account. Pure: no database, nothing kept, no match and no advice."""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction
from math import prod
from typing import Final, Literal

from fbi.api.bot.turn import Turn, does, no_prices, points
from fbi.customer.bot_help import fold
from fbi.customer.bot_say import Key

EXAMPLE: Final = Decimal(10_000)
"""What a parlay is worked out with when no amount is given."""
MOST: Final = Decimal(1_000_000_000)
LONGEST: Final = 12
"""The most selections of a parlay, as on the page."""
Kind = Literal["pays", "parlay", "odds", "margin"]


@dataclass(frozen=True, slots=True)
class Sum:
    kind: Kind
    odds: tuple[Decimal, ...]
    """In decimal, as they were written or worked out."""
    stake: Decimal | None = None
    written: str = ""
    """A single odds as it came: «-110», «5/2»."""


_WORDS: Final = """
a al con de del el en es la las lo los me mi para por que se si son seria serian sale salen un una uno y o e the to at of with for if i my it is are how much many what would
cuanto cuanta cuantos paga pagan pagaria pagarian pago gano ganaria ganare ganancia recibo recibiria meto metiera pongo pusiera apuesto apuesta apostar apostara juego jugar cuota cuotas
parlay parlays combinada combinadas combi multiple decimal decimales americana americano americanas fraccion fraccionaria inglesa probabilidad porcentaje equivale equivalen convertir convierte pasar
pasa pesos peso cop plata margen casa queda quedan overround vig juice margin bookmaker pays pay win odds convert american fraction fractional probability implied stake bet hola oye porfa favor
"""
WORDS: Final = frozenset(_WORDS.split())
"""The words a sum may be asked with. Any other, and the message is about something else."""
KEEPS: Final = re.compile(r"\b(margen|overround|vig|juice|margin)\b|\bse quedan?\b|\bqueda la casa\b")
PRICED: Final = re.compile(r"\b(cuotas?|odds|decimal(es)?|americana|fraccion|probabilidad|probability)\b")
TIMES: Final = re.compile(r"(?<=[\d.,])\s*[x*\u00d7]\s*(?=[\d.,])")
AMERICAN: Final = re.compile(r"[+-]\d{3,5}")
FRACTION: Final = re.compile(r"[1-9]\d{0,2}/[1-9]\d{0,2}")
GROUPED: Final = re.compile(r"\d{1,3}(?:[.,]\d{3})+")
DECIMAL: Final = re.compile(r"\d{1,3}[.,]\d{1,3}")
WHOLE: Final = re.compile(r"\d{1,10}")
MULTIPLES: Final = {"mil": 1_000, "k": 1_000, "lucas": 1_000, "luca": 1_000, "millon": 1_000_000, "millones": 1_000_000, "million": 1_000_000, "thousand": 1_000}


def american(price: Decimal) -> int:
    """A decimal odds as the American houses write it: 1.91 is -110, 2.50 is +150."""
    gain = price - 1
    return int((gain * 100 if gain >= 1 else Decimal(-100) / gain).quantize(Decimal(1), ROUND_HALF_UP))


def of_american(said: str) -> Decimal:
    n = int(said)
    return 1 + (Decimal(n) / 100 if n > 0 else Decimal(100) / -n)


def fraction(price: Decimal) -> str:
    """What it pays apart from the stake, as a fraction: 1.91 is 10/11, 2.50 is 3/2."""
    f = Fraction(price - 1).limit_denominator(20)
    return f"{f.numerator}/{f.denominator}"


def _number(text: str) -> Decimal:
    return Decimal(text.replace(",", "."))


@dataclass(slots=True)
class _Figures:
    """What the figures of a message are: the ones that can only be odds, the round ones that may be either, and the amounts."""

    odds: list[Decimal]
    loose: list[Decimal]
    amounts: list[Decimal]
    written: str = ""


def _figures(tokens: Sequence[str]) -> _Figures | None:
    """None when a word is not of a sum."""
    out, before = _Figures([], [], []), ""
    for i, token in enumerate(tokens):
        following = tokens[i + 1] if i + 1 < len(tokens) else ""
        if AMERICAN.fullmatch(token):
            out.odds.append(of_american(token))
            out.written = token
        elif FRACTION.fullmatch(token):
            up, down = token.split("/")
            out.odds.append(1 + Decimal(up) / Decimal(down))
            out.written = token
        elif token in MULTIPLES:  # «20 mil», «1,5 millones», «mil»
            many = _number(before) if DECIMAL.fullmatch(before) or WHOLE.fullmatch(before) else Decimal(1)
            out.amounts.append(many * MULTIPLES[token])
        elif following in MULTIPLES and (DECIMAL.fullmatch(token) or WHOLE.fullmatch(token)):
            pass  # it is read with the word that follows it
        elif before in MULTIPLES and WHOLE.fullmatch(token) and len(token) == 3:  # «2 mil 500»
            out.amounts[-1] += Decimal(token)
        elif GROUPED.fullmatch(token):
            out.amounts.append(Decimal(re.sub(r"[.,]", "", token)))
        elif DECIMAL.fullmatch(token):
            out.odds.append(_number(token))
            out.written = token
        elif WHOLE.fullmatch(token):
            (out.loose if len(token) < 3 else out.amounts).append(Decimal(token))
        elif token not in WORDS:
            return None
        before = token
    return out


def read(text: str) -> Sum | None:
    """The sum a message asks for; None when it is not one."""
    said = re.sub(r"[¿?¡!:;\"«»()$]", " ", fold(text).replace("\u2212", "-").replace("\u2013", "-"))
    crossed = TIMES.search(said) is not None
    tokens = [w for w in (x.strip(".,") for x in re.sub(r"(\d)(mil|k|lucas?)\b", r"\1 \2", TIMES.sub(" ", said)).split()) if w]
    f = _figures(tokens)
    if f is None or not (f.odds or f.loose or f.amounts):
        return None
    if not f.odds and not f.loose and len(f.amounts) == 1 and DECIMAL.fullmatch(tokens[-1]):  # «1.500», on its own, is an odds
        f.odds, f.amounts, f.written = [_number(tokens[-1])], [], tokens[-1]
    if f.loose and not crossed and len(f.odds) == 1 and len(f.loose) == 1 and not f.amounts:  # «50 a 1.85»
        f.amounts, f.loose = f.loose, []
    odds, amounts = [*f.odds, *f.loose], f.amounts
    if not odds or len(amounts) > 1 or any(not 1 < o <= 1_000 for o in odds) or any(not 0 < a <= MOST for a in amounts):
        return None
    if KEEPS.search(said) is not None:
        return Sum("margin", tuple(odds)) if len(odds) in (2, 3) and not amounts else None
    if len(odds) > 1:
        in_order = tuple(_number(t) for t in tokens if DECIMAL.fullmatch(t) or (WHOLE.fullmatch(t) and len(t) < 3)) if not any(c in "+-/" for t in tokens for c in t) else tuple(odds)
        return Sum("parlay", in_order if len(in_order) == len(odds) else tuple(odds), amounts[0] if amounts else None) if f.odds and len(odds) <= LONGEST else None
    if amounts:
        return Sum("pays", tuple(odds), amounts[0])
    return Sum("odds", tuple(odds), written=f.written or tokens[-1]) if f.odds or PRICED.search(said) is not None else None


# ── said ────────────────────────────────────────────────────────────────────

def pesos(turn: Turn, amount: Decimal) -> str:
    """«$ 37.000», its two parts never on two lines."""
    whole = f"{int(amount.quantize(Decimal(1), ROUND_HALF_UP)):,}"
    return f"$\u00a0{whole.replace(',', '.')}" if turn.locale == "es" else f"${whole}"


def price(turn: Turn, odds: Decimal) -> str:
    said = f"{odds.quantize(Decimal('0.01'), ROUND_HALF_UP)}"
    return said.replace(".", ",") if turn.locale == "es" else said


def _short(turn: Turn, share: Decimal) -> str:
    """«5», «5,4»."""
    said = f"{share.quantize(Decimal('0.1'), ROUND_HALF_UP)}".removesuffix(".0")
    return said.replace(".", ",") if turn.locale == "es" else said


def _times(turn: Turn, odds: Decimal, *, less: bool = False) -> str:
    """«54 de cada 100 veces». ``less``: and perhaps fewer, because an odds holds what the house keeps too."""
    n = int((100 / odds).quantize(Decimal(1), ROUND_HALF_UP))
    return turn.t["q_times_0"] if n == 0 else turn.t["q_times_less" if less else "q_times"].format(n=n)


def _signed(n: int) -> str:
    return f"+{n}" if n > 0 else f"\u2212{-n}"


def answer(turn: Turn, s: Sum) -> None:
    """The account, done."""
    turn.door = "odds"
    if no_prices(turn):
        return
    again, menu = turn.key("k_q_again", "q.1"), [turn.back]
    if s.kind == "pays":
        assert s.stake is not None
        total = s.stake * s.odds[0]
        turn.say(f"{turn.bold('q_pays', total=pesos(turn, total))}\n{turn.said('q_pays_how', stake=pesos(turn, s.stake), gain=pesos(turn, total - s.stake))}\n\n"
                 f"{turn.said('q_even', times=_times(turn, s.odds[0]))}", [again, turn.key("k_q_parlay", "q.2")], [turn.key("k_q_what", "l.1")], menu)
    elif s.kind == "parlay":
        all_, stake = Decimal(prod(s.odds)), s.stake or EXAMPLE
        turn.say(f"{turn.bold('q_parlay', odds=price(turn, all_))}\n{turn.said('q_parlay_how', stake=pesos(turn, stake), total=pesos(turn, stake * all_), n=_all_of(turn, len(s.odds)))}\n\n"
                 f"{turn.said('q_parlay_even', times=_times(turn, all_, less=True))}", [again, turn.key("k_q_pays", "q.1")], [turn.key("k_q_why_parlay", "f:faq:parlay")], menu)
    elif s.kind == "margin":
        share = sum((1 / o for o in s.odds), Decimal(0))
        kept = (1 - 1 / share) * 100
        turn.say(f"{turn.bold('q_keeps', kept=_short(turn, kept))}\n{turn.said('q_keeps_how')}" if share > 1 else f"{turn.bold('q_keeps_0')}\n{turn.said('q_keeps_0_how')}",
                 [turn.key("k_q_more", "q.4")], [turn.key("k_q_margin", "f:term:margin")], menu)
    else:
        _converted(turn, s, again)


def _all_of(turn: Turn, n: int) -> str:
    """«las tres»."""
    return turn.t[f"q_all_{n}"] if n <= 6 else turn.t["q_all_n"].format(n=n)


def _converted(turn: Turn, s: Sum, again: Key) -> None:
    """One odds in the other two ways of writing it, and how often it says the thing happens."""
    o, said = s.odds[0], s.written
    form = "fraction" if "/" in said else "american" if said[:1] in "+-" else "decimal"
    often = _times(turn, o, less=True)
    body = [*([turn.said("q_as_american", said=_signed(american(o)))] if form != "american" else []), *([turn.said("q_as_fraction", said=fraction(o))] if form != "fraction" else [])]
    if form == "decimal":
        title = turn.bold("q_says_so", said=price(turn, o), times=often)
    else:
        title = turn.bold("q_is", said=_signed(int(said)) if form == "american" else said, decimal=price(turn, o))
        body.append(turn.said("q_says", times=often))
    turn.say(f"{title}\n{' '.join(body)}", [again, turn.key("k_q_parlay", "q.2")], [turn.key("k_q_what", "l.2")], [turn.back])


# ── the door ────────────────────────────────────────────────────────────────

@does("q", door="odds")
def _odds(turn: Turn, _: str) -> None:
    if no_prices(turn):
        return
    examples = points([turn.said("q_ex_1"), turn.said("q_ex_2"), turn.said("q_ex_3")])
    turn.say(f"{turn.bold('q_title')}\n{turn.said('q_write')}\n{examples}", [turn.key("k_q_keeps", "q.4"), turn.key("k_q_what", "l.1")],
             [turn.key("k_q_mine", "q.5")], [turn.key("k_q_houses", page="/profile/houses"), turn.key("k_q_types", "f:how:markets")], [turn.back])


@does("q.1", door="odds")
def _another(turn: Turn, _: str) -> None:
    if not no_prices(turn):
        turn.say(turn.said("q_ask"), ask=turn.t["q_ask_hint"])


@does("q.2", door="odds")
def _a_parlay(turn: Turn, _: str) -> None:
    if not no_prices(turn):
        turn.say(turn.said("q_ask_parlay"), ask=turn.t["q_ask_parlay_hint"])


@does("q.4", door="odds")
def _house_keeps(turn: Turn, _: str) -> None:
    """The odds of every result of one bet: what is over is the house's."""
    if not no_prices(turn):
        turn.say(turn.said("q_ask_keeps"), ask=turn.t["q_ask_keeps_hint"])


@does("q.5", door="odds")
def _why_mine(turn: Turn, _: str) -> None:
    """«¿Por qué mi casa paga distinto?»"""
    if not no_prices(turn):
        turn.say(f"{turn.bold('q_mine')}\n{turn.said('q_mine_how')}", [turn.key("k_q_compare", page="/odds", main=True)], [turn.key("k_q_houses", page="/profile/houses")], [turn.back])
