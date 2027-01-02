"""The long reports the owner opens with a button (UX-603), in his words. What is counted, and how, is their modules' - the searches of a day (``fbi.ai.exa_cuts``), the
units in shadow (``fbi.ops.owner_stakes``), the competitions to be read again (``fbi.ai.competition_watch``) -; here it is only said, without the names the system gives
to its parts. The owner, 30 Dec 2026: «ver también cómo se mejora eso para que se entienda más». Pure: each takes what its module read."""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Sequence
from datetime import date
from decimal import Decimal
from typing import Final

from fbi.ai.exa_cuts import CutNotice, DayReport, Line
from fbi.competitions.card import WatchItem
from fbi.core.country_names import team_names
from fbi.notify import words
from fbi.ops.owner_stakes import MIN_LINES, Totals
from fbi.ops.owner_stakes import Line as Stake

LISTED: Final = 12
"""The most matches written one by one."""
NOT_SEARCHED: Final = "Sin buscar"
NOT_AGAIN: Final = "Sin mirar otra vez antes de empezar"


def _matches(title: str, of: Sequence[Line], room: int = LISTED) -> list[str]:
    if not of:
        return []
    said = [f"• {m.home} {words.DASH} {m.away}, {m.competition}, {words.clock(m.kickoff_at)}" for m in of[:room]]
    return ["\n".join([title, *said, *([f"• Y {len(of) - room} más"] if len(of) > room else [])])]


def searches(r: DayReport) -> str:
    """The press of a day's matches: how many were looked for, how many were looked at again before their kick-off and what money left out."""
    day = "Ayer" if r.of_yesterday else f"El {words.day(r.day)}"
    if not r.with_market:
        return f"{day} no hubo partidos con cuotas."
    lines = [f"{day}, PrediGol buscó noticias de {r.searched} de los {words.n(r.with_market, 'partido', 'partidos')} con cuotas."]
    if r.refreshed or r.no_refresh:
        left = f" y {len(r.no_refresh)} no, porque se acababa el dinero del día" if r.no_refresh else ""
        lines.append(f"{'Uno se volvió' if r.refreshed == 1 else f'{r.refreshed} se volvieron'} a mirar antes de empezar{left}.")
    if r.cut:
        lines.append(f"{'Uno se quedó' if len(r.cut) == 1 else f'{len(r.cut)} se quedaron'} sin buscar, porque se acabó el dinero.")
    if r.no_pass or r.other:
        rest = r.no_pass + r.other
        lines.append(f"{'Otro no se buscó' if rest == 1 else f'Otros {rest} no se buscaron'}: no hacía falta o se aplazaron.")
    cost = f"Costó {words.dollars(r.spent_usd) if r.spent_usd >= 10 else f'US$ {words.number(r.spent_usd)}'}."
    if r.cut and r.extra_usd:
        cost += f" Con US$ {words.number(r.extra_usd)} más habrían entrado todos."
    lines.append(cost)
    if r.general is not None and r.general.made:
        lines.append(f"Además miró las noticias generales {words.n(r.general.made, 'vez', 'veces')}.")
    return "\n\n".join(["\n".join(lines), *_matches(NOT_SEARCHED, r.cut), *_matches(NOT_AGAIN, r.no_refresh, max(4, LISTED - len(r.cut)))])


def cut(n: CutNotice) -> tuple[str, str]:
    """The day the searches ran out of money, in two lines: the matches are behind its button (``cut_matches``)."""
    waits = words.n(len(n.waiting), "partido se analiza", "partidos se analizan")
    today = n.reason == "day_cap"
    return (f"Se acabó el cupo de búsquedas {'de hoy' if today else 'del mes'}",
            f"{waits} sin noticias nuevas. {'Mañana vuelve solo.' if today else 'Vuelve solo el mes que viene.'}")


def cut_matches(n: CutNotice) -> str:
    if not n.waiting:
        return "No queda ningún partido de hoy sin buscar."
    return "\n\n".join([f"Hoy se gastaron US$ {words.number(n.spent_today_usd)} de los US$ {words.number(n.cap_usd)} del día.",
                        *_matches("Se analizan sin noticias nuevas", n.waiting, 25)])


ALWAYS_ONE: Final = "Siempre una unidad"
BY_TRUST: Final = "Según lo claro que lo ve"


def _both(lines: Sequence[Stake]) -> tuple[int, Decimal, Decimal]:
    t = Totals.of(lines)
    return t.lines, t.profit_fixed, t.profit_variable


def stakes(lines: Sequence[Stake], first: date, last: date) -> str:
    """What it would have given to put more on what is seen clearer, beside always putting one unit. Nobody but the owner sees it and no money moves."""
    def block(title: str, of: Sequence[Stake]) -> list[str]:
        ended, fixed, varied = _both(of)
        return [] if not ended else ["\n".join([title, f"• {words.n(ended, 'terminado', 'terminados')}", f"• {ALWAYS_ONE}: {words.units(fixed)}", f"• {BY_TRUST}: {words.units(varied)}"])]

    blocks = [*block(words.week_words(first, last), [x for x in lines if first <= x.day <= last]), *block("Picks, desde el principio", [x for x in lines if x.kind == "pick"]),
              *block("Parlays, desde el principio", [x for x in lines if x.kind == "parlay"])]
    ended = _both(lines)[0]
    foot = [] if not ended or ended >= MIN_LINES else [f"Todavía son pocos: hacen falta {MIN_LINES} terminados para sacar una conclusión."]
    return "\n\n".join(["Una prueba que solo ves tú: poner más en lo que PrediGol ve más claro y menos en lo demás, al lado de poner siempre una unidad. No se mueve dinero.",
                        *(blocks or ["Todavía no ha terminado ninguno."]), *foot])


def _named(w: WatchItem) -> str:
    """«Primera A (Colombia)», with the country in Spanish."""
    country = next((x.text for x in team_names(w.country) if x.language == "es"), w.country) if w.country and w.country != "World" else None
    return w.name if country is None else f"{w.name} ({country})"


def to_review(items: Sequence[WatchItem]) -> dict[str, int]:
    """The competitions with something of their rules or their table to be read again, and how many things each: the ones that play soon first."""
    own = [w for w in items if w.finding != "review_planned"]  # that one is a date of the plan, and no competition
    soon, things = {_named(w) for w in own if w.next_days > 0}, Counter(_named(w) for w in own)
    return {c: things[c] for c in sorted(things, key=lambda c: (c not in soon, -things[c], c))}


PLANNED: Final = "Reglamentos por leer"
A_DATE: Final = re.compile(r"(\d\d)-(\d\d)-(\d{4})")
"""A day as the watch of the competitions writes it."""


def planned(items: Sequence[WatchItem]) -> list[str]:
    """The readings whose day has come, and by when each is needed: he asked on 21 Dec 2026 to be told of each one from its day."""
    def by_when(detail: str) -> str:
        return A_DATE.sub(lambda m: words.day(date(int(m[3]), int(m[2]), int(m[1]))), detail.partition(":")[0])

    return [f"{w.name}, {by_when(w.detail)}" for w in items if w.finding == "review_planned"]


def competitions(items: Sequence[WatchItem]) -> str:
    dated, found = planned(items), to_review(items)
    if not dated and not found:
        return "Ninguna competición por revisar."
    said = [f"• {c}{'' if many == 1 else f': {many} cosas'}" for c, many in list(found.items())[:LISTED]]
    return "\n\n".join([*(["\n".join([PLANNED, *(f"• {x}" for x in dated)])] if dated else []), *([
        f"{words.n(len(found), 'competición tiene', 'competiciones tienen')} algo de su reglamento o de su tabla por revisar, las que juegan antes primero.",
        "\n".join([*said, *([f"• Y {len(found) - LISTED} más"] if len(found) > LISTED else [])])] if found else []), f"Es trabajo de Intelligence. {words.NOTHING_TO_DO}"])
