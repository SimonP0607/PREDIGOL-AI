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


@dataclass(frozen=True)
class Words:
    title: str
    body: str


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
        return Words(f"Ya hay alineaciones: {match_name(home, away)}", f"Empieza {at}.")
    return Words(f"Line-ups are out: {match_name(home, away)}", f"Kick-off {at}.")


def _minute(elapsed: int | None, extra: int | None) -> str:
    return "" if elapsed is None else f" · {elapsed}{f'+{extra}' if extra else ''}'"


def _score_line(home: str, away: str, goals: tuple[int, int]) -> str:
    return f"{home} {goals[0]}-{goals[1]} {away}"


def goal(home: str, away: str, goals: tuple[int, int], scorer: str, *, theirs: bool, elapsed: int | None, extra: int | None, locale: Locale) -> Words:
    """A goal while the match is played (UX-594): whose, and the score. With «¡…!» only when it is of a team the reader follows."""
    line = f"{_score_line(home, away, goals)}{_minute(elapsed, extra)}"
    if locale == "es":
        return Words(f"¡Gol de {scorer}!" if theirs else f"Gol de {scorer}", line)
    return Words(f"Goal for {scorer}!" if theirs else f"Goal for {scorer}", line)


def goal_taken_back(home: str, away: str, goals: tuple[int, int], *, elapsed: int | None, extra: int | None, locale: Locale) -> Words:
    line = f"{_score_line(home, away, goals)}{_minute(elapsed, extra)}"
    return Words("Gol anulado", f"Sigue {line}") if locale == "es" else Words("Goal disallowed", f"Still {line}")


def match_over(home: str, away: str, goals: tuple[int, int], pens: tuple[int, int] | None, locale: Locale) -> Words:
    """How a match ended; decided on penalties, by whom."""
    if pens is not None and pens[0] != pens[1]:
        won = pens[0] > pens[1]
        winner, other = (home, away) if won else (away, home)
        score, shots = (goals, pens) if won else ((goals[1], goals[0]), (pens[1], pens[0]))
        if locale == "es":
            return Words(f"{winner} gana por penales", f"{score[0]}-{score[1]} con {other}, y {shots[0]}-{shots[1]} en los penales.")
        return Words(f"{winner} win on penalties", f"{score[0]}-{score[1]} with {other}, and {shots[0]}-{shots[1]} on penalties.")
    line = _score_line(home, away, goals)
    if locale == "es":
        return Words(f"Terminó: {line}", "Mira los goles, las estadísticas y la crónica.")
    return Words(f"Full time: {line}", "See the goals, the stats and the report.")


def reminder(minutes: int, home: str, away: str, locale: Locale) -> Words:
    """When first, then which match: a locked phone cuts a title at some thirty letters, and two long names would leave the time out."""
    if locale == "es":
        return Words(f"En {_minutes(minutes, locale)}: {match_name(home, away)}", "Pediste este aviso con la campana.")
    return Words(f"In {_minutes(minutes, locale)}: {match_name(home, away)}", "You asked for this notice with the bell.")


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
