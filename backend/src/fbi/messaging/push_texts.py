"""The words of a notice on a device, in the reader's language (plan UX, B7; section 34; UX-517): a title and one line, built from what the
reader saved or follows and the match's public facts - never a stake, a price, an amount or a promise. The title says what happened, whole:
it is what a locked screen shows; the line adds what the title left out. ES and EN with the same keys (a test holds the parity)."""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Final, Literal
from zoneinfo import ZoneInfo

from fbi.core.country_names import club_side, team_names
from fbi.messaging.clock import Locale, TimeFormat, hour
from fbi.messaging.match_events import Goal, SentOff, Side
from fbi.messaging.templates import MONTHS


@dataclass(frozen=True)
class Words:
    title: str
    body: str
    line: str | None = None
    """What «Avisos» writes of it under its match, whose name and score are already there."""


def locale_of(language: str | None) -> Locale:
    return "en" if (language or "").lower().startswith("en") else "es"


RESULT_WORD: Final[dict[str, dict[Locale, str]]] = {
    "WIN": {"es": "Ganado", "en": "Won"},
    "HALF_WIN": {"es": "Medio ganado", "en": "Half won"},
    "LOSS": {"es": "Perdido", "en": "Lost"},
    "HALF_LOSS": {"es": "Medio perdido", "en": "Half lost"},
    "PUSH": {"es": "Devuelto", "en": "Refunded"},
    "VOID": {"es": "Anulado", "en": "Void"},
}
"""As Mis picks says it (``records.status`` of the web; a test compares them)."""
RESULT_MORE: Final[dict[str, dict[Locale, str]]] = {
    "HALF_WIN": {"es": "La otra mitad se devuelve.", "en": "The other half is refunded."},
    "HALF_LOSS": {"es": "La otra mitad se devuelve.", "en": "The other half is refunded."},
    "PUSH": {"es": "No suma ni resta.", "en": "It neither adds nor takes away."},
    "VOID": {"es": "No suma ni resta.", "en": "It neither adds nor takes away."},
}
"""What the result means when its word alone does not say it."""
PARLAY_WORD: Final[dict[str, dict[Locale, str]]] = {
    "WON": {"es": "Ganado", "en": "Won"},
    "LOST": {"es": "Perdido", "en": "Lost"},
    "VOID": {"es": "Anulado", "en": "Void"},
    "PARTIAL_VOID": {"es": "Ganado", "en": "Won"},
}
Outcome = Literal["WIN", "HALF_WIN", "LOSS", "HALF_LOSS", "PUSH", "VOID"]
_OUTCOMES: Final[dict[str, Outcome]] = {
    "Ganado": "WIN", "Won": "WIN", "Medio ganado": "HALF_WIN", "Half won": "HALF_WIN", "Perdido": "LOSS", "Lost": "LOSS",
    "Medio perdido": "HALF_LOSS", "Half lost": "HALF_LOSS", "Devuelto": "PUSH", "Refunded": "PUSH", "Anulado": "VOID", "Void": "VOID",
    # the words of the notices written before UX-498 and UX-517: a notice stays thirty days in «Avisos»
    "Pushed": "PUSH", "Con patas anuladas": "WIN", "With void legs": "WIN", "Ganado con parciales o anuladas": "WIN",
    "Won with partial or void legs": "WIN",
}


def outcome_of(title: str) -> Outcome | None:
    """How what a «result» notice tells ended, read back from the word its title starts with, in either language: the notice keeps no code."""
    return _OUTCOMES.get(re.split(r" · |: ", title, maxsplit=1)[0])


HITS: Final = ("WIN", "HALF_WIN")
BACK: Final = ("VOID", "PUSH")
MISSES: Final = ("LOSS",)


@dataclass(frozen=True)
class Score:
    """The score a pick is decided with, the one of the 90 minutes; ``extra``: the match went on after them."""

    home: int
    away: int
    extra: bool = False


def team(name: str, *, national: bool, locale: Locale) -> str:
    """A national side by its country's name in Spanish, as the page writes it («Corea del Sur», UX-498); a club by its own, but for the mark of
    its women's and age-group sides («Arsenal Femenino», UX-550)."""
    if not national:
        return club_side(name, locale) or name
    if locale != "es":
        return name
    return next((n.text for n in team_names(name) if n.language == "es"), name)


def match_name(home: str, away: str) -> str:
    return f"{home}\u2013{away}"  # an en dash, as the page writes a match


def at_words(at: datetime, zone: str | None, time_format: TimeFormat, locale: Locale) -> str:
    """«a las 18:30», with the reader's clock (UX-498): «a las 6:30 pm», «a la 1:00 pm»."""
    local = at.astimezone(ZoneInfo(zone or "America/Bogota"))
    said = hour(local, time_format)
    if locale == "en":
        return f"at {said}"
    one = local.hour == 1 or (local.hour == 13 and time_format == "12h")
    return f"a {'la' if one else 'las'} {said}"


def _minutes(minutes: int, locale: Locale) -> str:
    if minutes == 60:
        return "1 hora" if locale == "es" else "1 hour"
    return f"{minutes} minutos" if locale == "es" else f"{minutes} minutes"


def pick_result(status: str, selection: str, home: str, away: str, score: Score | None, locale: Locale) -> Words:
    """«Ganado · Más de 2,5 goles» over «Nacional 3-1 Junior.»: which of the reader's selections it was, and how the match ended."""
    word = RESULT_WORD.get(status, {"es": "Terminado", "en": "Settled"})[locale]
    said = match_name(home, away)
    if score is not None:
        said = f"{home} {score.home}\u2013{score.away} {away}"
        if score.extra:
            said += " a los 90 minutos" if locale == "es" else " after 90 minutes"
    more = RESULT_MORE.get(status)
    return Words(f"{word} · {selection}", f"{said}." if more is None else f"{said}. {more[locale]}")


def _legs(status: str, legs: Sequence[str], locale: Locale) -> str:
    """What the selections of a parlay did, in a sentence, as Mis picks says it («Acertó 2 de 3», «Falló 1 de 3» while others were still to
    play), and why a parlay won without all of them (``fbi.picks.product_settlement``: some came back, or a quarter line paid a half)."""
    es = locale == "es"
    total = len(legs)
    hit, back, missed = (sum(s in group for s in legs) for group in (HITS, BACK, MISSES))
    if status == "VOID" or total == 0:
        return RESULT_MORE["VOID"][locale]
    if status == "LOST" and missed and hit + back + missed < total:
        return f"Falló {missed} de {total} selecciones." if es else f"{missed} of {total} selections lost."
    if status != "PARTIAL_VOID":
        return f"Acertó {hit} de {total} selecciones." if es else f"{hit} of {total} selections won."
    if hit == total:
        return (f"Acertó {hit} de {total} selecciones, alguna a medias." if es else
                f"{hit} of {total} selections won, some of them by half.")
    if hit + back == total:
        if back == 1:
            return (f"Acertó {hit} de {total} selecciones; la otra se devolvió." if es else
                    f"{hit} of {total} selections won; the other was refunded.")
        return (f"Acertó {hit} de {total} selecciones; las otras {back} se devolvieron." if es else
                f"{hit} of {total} selections won; the other {back} were refunded.")
    return (f"Acertó {hit} de {total} selecciones; alguna quedó a medias." if es else
            f"{hit} of {total} selections won; some of them only by half.")


def parlay_result(status: str, name: str | None, legs: Sequence[str], locale: Locale) -> Words:
    word = PARLAY_WORD.get(status, {"es": "Terminado", "en": "Settled"})[locale]
    label = (name or "").strip()[:60]
    if locale == "es":
        return Words(f"{word} · Tu parlay{f' «{label}»' if label else ''}", _legs(status, legs, locale))
    return Words(f"{word} · Your parlay{f' “{label}”' if label else ''}", _legs(status, legs, locale))


def lineups(home: str, away: str, kickoff: datetime, zone: str | None, locale: Locale, time_format: TimeFormat = "24h") -> Words:
    at = at_words(kickoff, zone, time_format, locale)
    if locale == "es":
        return Words(f"Ya hay alineaciones: {match_name(home, away)}", f"Empieza {at}.", "Alineaciones confirmadas")
    return Words(f"Line-ups are out: {match_name(home, away)}", f"Kick-off {at}.", "Line-ups confirmed")


DASH: Final = "\u2013"
WEEKDAYS: Final[dict[Locale, tuple[str, ...]]] = {
    "es": ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"),
    "en": ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"),
}


def _joined(parts: Sequence[str], locale: Locale) -> str:
    """«a», «a y b», «a, b y c»."""
    if len(parts) < 2:
        return "".join(parts)
    return f"{', '.join(parts[:-1])} {'y' if locale == 'es' else 'and'} {parts[-1]}"


def _score_line(home: str, away: str, goals: tuple[int, int]) -> str:
    return f"{home} {goals[0]}{DASH}{goals[1]} {away}"


def _how(g: Goal, locale: Locale) -> str:
    return {"": "", "penalty": " (penalti)" if locale == "es" else " (pen.)", "own": " (autogol)" if locale == "es" else " (o.g.)"}[g.how]


NAMED: Final = 4
"""How many goals a line names: a locked phone shows some four lines."""


def _before(goals: Sequence[Goal], locale: Locale) -> str:
    """«Antes: C. Moreno 34' y A. Castro 57'.»: the ones that were there, the last ones when they are many."""
    if not goals or any(g.name is None for g in goals):
        return ""
    said = [f"{g.name} {g.at}{_how(g, locale)}" for g in goals[-NAMED:]]
    return f" {'Antes' if locale == 'es' else 'Before'}: {_joined(said, locale)}."


def _by_side(goals: Sequence[Goal], locale: Locale) -> str:
    """«C. Moreno 34' y 78' (penalti); A. Castro 57'.»: the home side's scorers, then the other's, each with all of theirs."""
    sides = []
    for side in ("home", "away"):
        whose: dict[str, list[str]] = {}
        for g in goals:
            if g.side == side:
                whose.setdefault(str(g.name), []).append(f"{g.at}{_how(g, locale)}")
        if whose:
            sides.append(_joined([f"{who} {_joined(when, locale)}" for who, when in whose.items()], locale))
    return f"{'; '.join(sides)}."


def _how_it_stands(score: tuple[int, int], goals: Sequence[Goal] | None, locale: Locale) -> str:
    if score == (0, 0):
        return "Sin goles." if locale == "es" else "No goals."
    if not goals or any(g.name is None for g in goals):
        return "Toca para ver los goles y las estadísticas." if locale == "es" else "Tap to see the goals and the stats."
    return _by_side(goals, locale)


def started(home: str, away: str, *, told: bool, locale: Locale) -> Words:
    """``told``: the reader is told its goals too."""
    if locale == "es":
        return Words(f"Empezó {match_name(home, away)}", "Te avisamos de cada gol." if told else "Toca para seguirlo en vivo.", "Empezó el partido")
    return Words(f"{match_name(home, away)} has started", "We will tell you each goal." if told else "Tap to follow it live.", "Kick-off")


def goal(home: str, away: str, goals: tuple[int, int], side: Side, *, theirs: bool, at: str | None, scorers: Sequence[Goal] | None, saved: bool = False, locale: Locale) -> Words:
    """A goal while the match is played (UX-594): whose, the score, who scored it and the ones before. With «¡…!» only when it is of a team the
    reader follows; ``saved``, of a match in which they have something. ``scorers``: every goal of the match, when who scored them is known."""
    es, team_ = locale == "es", home if side == "home" else away
    score = f"{goals[0]}{DASH}{goals[1]}"
    last = next((g for g in reversed(scorers or ()) if g.side == side), None)
    who = f"{last.name}{_how(last, locale)}, {last.at}." if last is not None and last.name is not None else f"{'Minuto' if es else 'Minute'} {at.rstrip(chr(39))}." if at else ""
    before = _before([g for g in scorers or () if g is not last], locale)
    more = ("" if not saved else " Tienes un pick en este partido." if es else " You have a pick in this match.")
    body = f"{who}{before}{more}".strip() or ("Toca para ver el partido." if es else "Tap to see the match.")
    title = (f"¡Gol de {team_}! {score}" if theirs else f"Gol de {team_}: {score}") if es else (f"Goal for {team_}! {score}" if theirs else f"Goal for {team_}: {score}")
    line = f"{'Gol de' if es else 'Goal for'} {team_}" + (f", {last.name}{_how(last, locale)}" if last is not None and last.name is not None else "")
    return Words(title, body, line)


def goal_taken_back(home: str, away: str, goals: tuple[int, int], side: Side, *, at: str | None, locale: Locale) -> Words:
    team_, score = home if side == "home" else away, f"{goals[0]}{DASH}{goals[1]}"
    if locale == "es":
        return Words(f"Gol anulado: sigue {score}", f"Era de {team_}{f', {at}' if at else ''}.", f"Gol anulado de {team_}")
    return Words(f"Goal disallowed: still {score}", f"It was {team_}'s{f', {at}' if at else ''}.", f"Goal disallowed, {team_}")


def red_card(home: str, away: str, goals: tuple[int, int] | None, card: SentOff, locale: Locale) -> Words:
    team_, es = home if card.side == "home" else away, locale == "es"
    stands = "" if goals is None else f" {'Van' if es else 'It is'} {goals[0]}{DASH}{goals[1]}."
    who = (f"Roja a {card.name}, de {team_}" if card.name else f"Roja para {team_}") if es else (f"Red card for {card.name}, {team_}" if card.name else f"Red card for {team_}")
    return Words(who, f"{card.at}.{stands}", who)


def half_time(home: str, away: str, goals: tuple[int, int], scorers: Sequence[Goal] | None, locale: Locale) -> Words:
    word = "Descanso" if locale == "es" else "Half-time"
    return Words(f"{word}: {_score_line(home, away, goals)}", _how_it_stands(goals, scorers, locale), f"{word}, {goals[0]}{DASH}{goals[1]}")


def match_over(home: str, away: str, goals: tuple[int, int], pens: tuple[int, int] | None, scorers: Sequence[Goal] | None, locale: Locale) -> Words:
    """How a match ended and who scored; decided on penalties, by whom."""
    es = locale == "es"
    if pens is not None and pens[0] != pens[1]:
        won = pens[0] > pens[1]
        winner, other = (home, away) if won else (away, home)
        score, shots = (goals, pens) if won else ((goals[1], goals[0]), (pens[1], pens[0]))
        line = f"{'Terminó' if es else 'Full time:'} {goals[0]}{DASH}{goals[1]}, {pens[0]}{DASH}{pens[1]} {'en penaltis' if es else 'on penalties'}"
        if es:
            return Words(f"{winner} gana en penaltis", f"{score[0]}{DASH}{score[1]} con {other}, y {shots[0]}{DASH}{shots[1]} en los penaltis.", line)
        return Words(f"{winner} win on penalties", f"{score[0]}{DASH}{score[1]} with {other}, and {shots[0]}{DASH}{shots[1]} on penalties.", line)
    return Words(f"{'Terminó' if es else 'Full time'}: {_score_line(home, away, goals)}", _how_it_stands(goals, scorers, locale),
                 f"{'Terminó' if es else 'Full time:'} {goals[0]}{DASH}{goals[1]}")


def _a_day(at: datetime, now: datetime, zone: str | None, locale: Locale, *, article: bool) -> str:
    """«hoy», «mañana», «el domingo 17», and with its month when it is far: «el domingo 14 de febrero»."""
    tz = ZoneInfo(zone or "America/Bogota")
    day, today = at.astimezone(tz).date(), now.astimezone(tz).date()
    es, away = locale == "es", (day - today).days
    if article and away in (0, 1):
        return ("hoy", "mañana")[away] if es else ("today", "tomorrow")[away]
    name, month = WEEKDAYS[locale][day.weekday()], MONTHS[locale][day.month - 1]
    far = abs(away) > 20
    if es:
        return f"{'el ' if article else ''}{name} {day.day}{f' de {month}' if far else ''}"
    return f"{'on ' if article else ''}{name} {day.day}{f' {month}' if far else ''}"


def hour_changed(home: str, away: str, now_at: datetime, before: datetime | None, at: datetime, zone: str | None, locale: Locale, time_format: TimeFormat = "24h") -> Words:
    """A match that is played at another moment. ``before`` None: nobody had said its hour until now."""
    es, when = locale == "es", f"{_a_day(now_at, at, zone, locale, article=True)} {at_words(now_at, zone, time_format, locale)}"
    if before is None:
        if es:
            return Words(f"{match_name(home, away)} ya tiene hora", f"Es {when}.", f"Ya tiene hora: {when}")
        return Words(f"{match_name(home, away)} has its time", f"It is {when}.", f"It has its time: {when}")
    was = f"{_a_day(before, at, zone, locale, article=False)}, {hour(before.astimezone(ZoneInfo(zone or 'America/Bogota')), time_format)}"
    if es:
        return Words(f"{match_name(home, away)} cambió de hora", f"Ahora es {when}. Antes: {was}.", f"Cambió de hora: {when}")
    return Words(f"{match_name(home, away)} has a new time", f"It is now {when}. Before: {was}.", f"New time: {when}")


def put_off(home: str, away: str, locale: Locale) -> Words:
    if locale == "es":
        return Words(f"Aplazado: {match_name(home, away)}", "Todavía no hay nueva fecha.", "Aplazado, sin nueva fecha")
    return Words(f"Postponed: {match_name(home, away)}", "There is no new date yet.", "Postponed, with no new date")


def story(home: str, away: str, kickoff: datetime, at: datetime, zone: str | None, locale: Locale, time_format: TimeFormat = "24h") -> Words:
    """The chronicle of a match, written before it is played: what each side plays for, how they arrive and who is missing."""
    when = f"{_a_day(kickoff, at, zone, locale, article=True)} {at_words(kickoff, zone, time_format, locale)}"
    if locale == "es":
        return Words(f"Ya está la crónica de {match_name(home, away)}", f"Qué se juegan, cómo llegan y quién falta. Es {when}.", "La crónica está lista")
    return Words(f"The report on {match_name(home, away)} is ready", f"What is at stake, how they arrive and who is missing. It is {when}.", "The report is ready")


ENDED: Final[tuple[tuple[Outcome, dict[Locale, tuple[str, str]]], ...]] = (
    ("WIN", {"es": ("ganado", "ganados"), "en": ("won", "won")}), ("HALF_WIN", {"es": ("medio ganado", "medio ganados"), "en": ("half won", "half won")}),
    ("LOSS", {"es": ("perdido", "perdidos"), "en": ("lost", "lost")}), ("HALF_LOSS", {"es": ("medio perdido", "medio perdidos"), "en": ("half lost", "half lost")}),
    ("PUSH", {"es": ("devuelto", "devueltos"), "en": ("refunded", "refunded")}), ("VOID", {"es": ("anulado", "anulados"), "en": ("void", "void")}))


def several_ended(picks: int, parlays: int, outcomes: Sequence[Outcome], locale: Locale) -> Words:
    """What ended at the same time, in one notice: «Terminaron 3 de tus picks», «2 ganados y 1 perdido.»."""
    es = locale == "es"
    ways = [f"{n} {words[locale][n != 1]}" for outcome, words in ENDED if (n := sum(o == outcome for o in outcomes))]
    if es:
        what = f"{picks} de tus picks" if not parlays else f"{parlays} de tus parlays" if not picks else \
            f"{picks} {'pick' if picks == 1 else 'picks'} y {parlays} {'parlay' if parlays == 1 else 'parlays'} tuyos"
        return Words(f"Terminaron {what}", f"{_joined(ways, locale)}.")
    what = f"{picks} of your picks" if not parlays else f"{parlays} of your parlays" if not picks else \
        f"{picks} {'pick' if picks == 1 else 'picks'} and {parlays} {'parlay' if parlays == 1 else 'parlays'} of yours"
    return Words(f"{what} are over", f"{_joined(ways, locale)}.".capitalize())


def challenge(tries: int, locale: Locale) -> Words:
    if locale == "es":
        return Words("El reto de hoy ya está", f"¿Quién es? Tienes {_number(tries, locale)} intentos.")
    return Words("Today's challenge is ready", f"Who is it? You have {_number(tries, locale)} tries.")


def _number(n: int, locale: Locale) -> str:
    said = {"es": ("cero", "un", "dos", "tres", "cuatro", "cinco", "seis", "siete", "ocho", "nueve", "diez"),
            "en": ("no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten")}[locale]
    return said[n] if 0 <= n < len(said) else str(n)


def paid(until: datetime | None, zone: str | None, locale: Locale) -> Words:
    """A payment that was looked at and is good: until when the membership goes."""
    es = locale == "es"
    day = None if until is None else until.astimezone(ZoneInfo(zone or "America/Bogota")).date()
    if es:
        return Words("Confirmamos tu pago", "Ya tienes acceso." if day is None else f"Tu membresía va hasta el {day.day} de {MONTHS['es'][day.month - 1]}.")
    return Words("We confirmed your payment", "You have access." if day is None else f"Your membership goes until {day.day} {MONTHS['en'][day.month - 1]}.")


def answered(ticket: int, topic: str, locale: Locale) -> Words:
    """A person answered a question asked on the page. ``topic``: what it is about, as the e-mail says it («tu acceso a la cuenta»). Never what it
    says: a locked phone shows it to anybody."""
    if locale == "es":
        return Words("Te respondimos", f"Pregunta {ticket}, sobre {topic}.")
    return Words("We answered you", f"Question {ticket}, about {topic}.")


def reminder(minutes: int, home: str, away: str, locale: Locale) -> Words:
    """When first, then which match: a locked phone cuts a title at some thirty letters, and two long names would leave the time out."""
    if locale == "es":
        return Words(f"En {_minutes(minutes, locale)}: {match_name(home, away)}", "Pediste este aviso con la campana.", f"Te avisamos {_minutes(minutes, locale)} antes")
    return Words(f"In {_minutes(minutes, locale)}: {match_name(home, away)}", "You asked for this notice with the bell.", f"We told you {_minutes(minutes, locale)} before")


def digest(teams: Sequence[str], first_home: str, first_away: str, others: int, kickoff: datetime, zone: str | None, locale: Locale,
           time_format: TimeFormat = "24h") -> Words:
    """The day of what the reader follows: ``teams``, the ones of theirs that play today, in the order they play; without any, their leagues'."""
    at = at_words(kickoff, zone, time_format, locale)
    match = match_name(first_home, first_away)
    if locale == "es":
        title = ("Hoy hay partidos de tus ligas" if not teams else f"Hoy juega {teams[0]}" if len(teams) == 1 else
                 f"Hoy juegan {teams[0]} y {teams[1]}" if len(teams) == 2 else f"Hoy juegan {len(teams)} de tus equipos")
        more = "" if others == 0 else (" Y 1 partido más de lo que sigues." if others == 1 else
                                       f" Y {others} partidos más de lo que sigues.")
        return Words(title, f"{match}, {at}.{more}")
    title = ("Your leagues play today" if not teams else f"{teams[0]} play today" if len(teams) == 1 else
             f"{teams[0]} and {teams[1]} play today" if len(teams) == 2 else f"{len(teams)} of your teams play today")
    more = "" if others == 0 else (" And 1 more match you follow." if others == 1 else f" And {others} more matches you follow.")
    return Words(title, f"{match}, {at}.{more}")


def picks_today(count: int, first_home: str, first_away: str, kickoff: datetime, zone: str | None, locale: Locale,
                time_format: TimeFormat = "24h") -> Words:
    """How many picks there are today and which match is the first (UX-521): never a selection, a price nor a reason to hurry."""
    match, at = match_name(first_home, first_away), at_words(kickoff, zone, time_format, locale)
    if locale == "es":
        return Words("Hoy hay un pick", f"{match}, {at}.") if count == 1 else Words(f"Hoy hay {count} picks", f"El primero: {match}, {at}.")
    return Words("1 pick today", f"{match}, {at}.") if count == 1 else Words(f"{count} picks today", f"The first: {match}, {at}.")


def pool_missing(count: int, first_home: str, first_away: str, kickoff: datetime, zone: str | None, locale: Locale, time_format: TimeFormat = "24h", *,
                 today: bool) -> Words:
    """The scores a reader has still to say in «La polla» (UX-563), and until when the first one is taken."""
    match, at = match_name(first_home, first_away), at_words(kickoff, zone, time_format, locale)
    if locale == "es":
        day = "hoy" if today else "mañana"
        if count == 1:
            return Words("Te falta 1 marcador", f"{match} cierra {day} {at}.")
        return Words(f"Te faltan {count} marcadores", f"El primero cierra {day} {at}: {match}.")
    day = "today" if today else "tomorrow"
    if count == 1:
        return Words("You have 1 score left to give", f"{match} closes {day} {at}.")
    return Words(f"You have {count} scores left to give", f"The first closes {day} {at}: {match}.")


def _ordinal(n: int) -> str:
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def pool_round(of: Sequence[tuple[str, int, int]], *, numbered: bool, locale: Locale) -> Words:
    """Where a reader stands in their groups of «La polla» once a round was played (UX-594). ``of``: the name, their place and the players of each group;
    ``numbered``: «la fecha», not a round of a cup."""
    name, place, players = of[0]
    if locale == "es":
        over = "Terminó la fecha" if numbered else "Terminó la ronda"
        if len(of) == 1:
            return Words(f"{over}: vas {place}.º de {players}", f"En «{name}».")
        return Words(f"{over} en tus {len(of)} pollas", "Vas " + _joined([f"{p}.º de {n} en «{g}»" for g, p, n in of[:3]], locale) + ".")
    if len(of) == 1:
        return Words(f"Round over: you are {_ordinal(place)} of {players}", f"In “{name}”.")
    return Words(f"Round over in your {len(of)} pools", "You are " + _joined([f"{_ordinal(p)} of {n} in “{g}”" for g, p, n in of[:3]], locale) + ".")


def pool_ended(name: str, place: int, players: int, locale: Locale) -> Words:
    """Where a reader ended in a group of «La polla», once its last match was played."""
    if locale == "es":
        return Words(f"Terminó «{name}»", f"Quedaste {place}.º de {players}." + (" ¡Ganaste!" if place == 1 else ""))
    return Words(f"“{name}” is over", f"You finished {_ordinal(place)} of {players}." + (" You won!" if place == 1 else ""))


def membership_ends(*, trial: bool, today: bool, locale: Locale) -> Words:
    if locale == "es":
        what, when = "Tu prueba" if trial else "Tu membresía", "hoy" if today else "mañana"
        return Words(f"{what} termina {when}", "En tu perfil ves cómo seguir." if trial else "En tu perfil ves cómo renovarla.")
    what, when = "Your trial" if trial else "Your membership", "today" if today else "tomorrow"
    return Words(f"{what} ends {when}", "Your profile shows how to go on." if trial else "Your profile shows how to renew it.")


def new_sign_in(device: str, locale: Locale) -> Words:
    if locale == "es":
        return Words(f"Entraron a tu cuenta desde {device}", "Si no fuiste tú, cambia tu contraseña.")
    return Words(f"Your account was opened from {device}", "If it was not you, change your password.")


def email_change_asked(locale: Locale) -> Words:
    """The owner was asked to change the e-mail of the account (UX-544): never which one is the new."""
    if locale == "es":
        return Words("Pidieron cambiar el correo de tu cuenta", "Si no fuiste tú, anúlalo con el correo que te enviamos o escríbenos hoy mismo.")
    return Words("Someone asked to change your account's e-mail", "If it was not you, cancel it from the e-mail we sent you or write to us today.")


def test_notice(locale: Locale) -> Words:
    if locale == "es":
        return Words("Así se verán tus avisos", "Este dispositivo ya recibe los avisos de PrediGol.")
    return Words("This is how your notices will look", "This device now gets PrediGol's notices.")
