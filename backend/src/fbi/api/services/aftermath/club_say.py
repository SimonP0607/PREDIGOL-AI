"""The memory of a club in words, in the two languages (IA-673): each line of its sheet (``fbi.stats.club_sheet``) with what was counted and what is usual in its league. Pure.

Two rules of the owner hold here (31-dic-2026). A short run is not called a tendency: it is told as it was counted, «10 de 24 partidos», and the word is said only of the two kinds of
line that were proved to go on. And no sentence says why (``say.causal`` passes every one of them).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime
from typing import Any, Final

from fbi.api.services.aftermath.say import Pair
from fbi.core.calendar import local_day
from fbi.picks.ideas.words import average, num
from fbi.statmath import formulas as fx

BLOCKS: Final[Mapping[str, Pair]] = {
    "rivales": ("Rivales, según su puesto en la tabla", "Rivals, by their place in the table"), "casa_fuera": ("En casa y fuera", "Home and away"),
    "mercados": ("Cuántas veces pasó en sus partidos", "How often it happened in their matches"), "condiciones": ("Según cómo va el partido", "By how the match goes"),
    "tecnico": ("El técnico", "The coach"), "ataque_defensa": ("Ocasiones a favor y en contra", "Chances for and against"),
    "ausencias": ("Con cada titular habitual y sin él", "With each regular and without him"), "lo_esperado": ("Lo que la página esperaba", "What the page expected")}
THIRDS: Final[Mapping[str, Pair]] = {"alto": ("Contra el tercio alto", "Against the top third"), "medio": ("Contra el tercio medio", "Against the middle third"),
                                     "bajo": ("Contra el tercio bajo", "Against the bottom third")}
WHERE: Final[Mapping[str, Pair]] = {"casa": ("En casa", "At home"), "fuera": ("Fuera", "Away")}
MARKETS: Final[Mapping[str, Pair]] = {
    "over_1_5": ("Más de 1,5 goles", "Over 1.5 goals"), "over_2_5": ("Más de 2,5 goles", "Over 2.5 goals"), "over_3_5": ("Más de 3,5 goles", "Over 3.5 goals"),
    "both_score": ("Marcan los dos", "Both score"), "first_half_goal": ("Gol antes del descanso", "A goal before half-time"), "corners_high": ("Más de {n} córners", "More than {n} corners"),
    "cards_high": ("Más de {n} tarjetas", "More than {n} cards")}
CONDITIONS: Final[Mapping[str, Pair]] = {
    "scores_first": ("Cuando marca primero", "When they score first"), "concedes_first": ("Cuando recibe primero", "When they concede first"),
    "man_down": ("Con un hombre menos", "With a man sent off"), "short_rest": ("Con tres días de descanso o menos", "On three days' rest or fewer")}
CHANCES: Final[Mapping[str, Pair]] = {"chances": ("Ocasiones que crea", "Chances they make"), "allowed": ("Ocasiones que concede", "Chances they allow")}
TAGS: Final[Mapping[str, Pair]] = {"tendencia": ("Tendencia", "Tendency"), "indicio": ("Indicio", "Hint"), "normal": ("Lo normal", "As usual"), "sin_muestra": ("Sin muestra", "Too few matches")}
RESTART: Final[Mapping[str, Pair]] = {
    "tecnico": ("La temporada anterior no cuenta: cambió de técnico.", "Last season does not count: they changed their coach."),
    "jugadores": ("La temporada anterior no cuenta: más de la mitad de las titularidades son de jugadores nuevos.", "Last season does not count: more than half the starts are of new players.")}
TWO_SEASONS: Final[Pair] = ("Cuenta esta temporada y la anterior.", "It counts this season and the one before.")
HERE_TOO: Final[Pair] = ("Aquí cuenta también la temporada anterior.", "Here last season counts too.")
"""The same of a sheet that has just said last season does not count: with a coach and before him are told over the two."""
FIVES: Final[Pair] = ("Primero, todos sus partidos; después, de cinco en cinco.", "First, all their matches; then, five by five.")
NO_TABLE: Final[Pair] = ("En esta competición no hay una tabla de todos contra todos.", "In this competition not everybody plays everybody: there is no table.")
NO_LINE_UPS: Final[Pair] = ("No hay alineaciones suficientes para saber quién es titular habitual.", "There are not enough line-ups to tell who the regulars are.")
FULL_MONTHS: Final = (("enero", "January"), ("febrero", "February"), ("marzo", "March"), ("abril", "April"), ("mayo", "May"), ("junio", "June"), ("julio", "July"), ("agosto", "August"),
                      ("septiembre", "September"), ("octubre", "October"), ("noviembre", "November"), ("diciembre", "December"))
MONTHS: Final = (("ene", "Jan"), ("feb", "Feb"), ("mar", "Mar"), ("abr", "Apr"), ("may", "May"), ("jun", "Jun"), ("jul", "Jul"), ("ago", "Aug"), ("sep", "Sep"), ("oct", "Oct"), ("nov", "Nov"),
                 ("dic", "Dec"))


def day(days: float) -> Pair:
    """The day of a kick-off (days since 1970) in the owner's own calendar."""
    d = local_day(datetime.fromtimestamp(days * 86400, UTC))
    es, en = MONTHS[d.month - 1]
    return f"{d.day} {es} {d.year}", f"{d.day} {en} {d.year}"


def _hundred(p: float) -> int:
    """How many of every hundred, the half up as the page rounds it."""
    return int(fx.half_up(100 * p))


def _points(x: float, spanish: bool) -> str:
    """Points a match with the two decimals of the table they are read in, but for a whole number: «1,50», «3» (``num``: «1,5» beside the «1,33» of its league read as another measure)."""
    n = average(x, spanish, 2)
    n = n[:-3] if n.endswith("00") else n
    return f"{n} {'punto' if spanish else 'point'}{'' if n == '1' else 's'} {'por partido' if spanish else 'a match'}"


def _how(won: int, drawn: int, lost: int) -> Pair:
    """«ganó 6, empató 4 y perdió 2», «no ganó, empató 2 y perdió 3», «ganó 3 y no perdió», «ganó los 5»."""
    n = won + drawn + lost
    for k, es, en in ((won, "ganó", "won"), (drawn, "empató", "drew"), (lost, "perdió", "lost")):
        if k == n:
            return (f"{es} el único que jugó", f"{en} the only one") if n == 1 else (f"{es} los {n}", f"{en} all {n}")
    last = (f"perdió {lost}", f"lost {lost}") if lost else ("no perdió", "lost none")
    first = (f"ganó {won}", f"won {won}") if won else ("no ganó", "won none")
    middle = (f", empató {drawn}", f", drew {drawn}") if drawn else ("", "")
    return f"{first[0]}{middle[0]} y {last[0]}", f"{first[1]}{middle[1]} and {last[1]}"


def record(r: Mapping[str, Any]) -> Pair:
    """«Ganó 6, empató 4 y perdió 2: 1,83 puntos por partido.» The points are the ones of what is told beside them: whoever works them out finds the same (IA-717)."""
    won, drawn, lost = (int(r[k]) for k in ("won", "drawn", "lost"))
    if not r["n"]:
        return "Ningún partido todavía.", "No match yet."
    es, en = _how(won, drawn, lost)
    points = (3 * won + drawn) / (won + drawn + lost)
    return f"{es[:1].upper()}{es[1:]}: {_points(points, True)}.", f"{en[:1].upper()}{en[1:]}: {_points(points, False)}."


def worth(made: float | None, allowed: float | None) -> Pair | None:
    """What the chances of a side were worth a match, and the ones it allowed."""
    if made is None or allowed is None:
        return None
    return (f"Crea ocasiones para {average(made, True, 2)} goles por partido y concede para {average(allowed, True, 2)}.",
            f"They make chances worth {average(made, False, 2)} goals a match and allow {average(allowed, False, 2)}.")


def _among(league: bool) -> Pair:
    """Whose matches the usual is of: the ones of its league, or of a competition that is none (a cup, a continental one)."""
    return ("en su liga", "in their league") if league else ("en esta competición", "in this competition")


def _there(league: bool) -> Pair:
    es, en = _among(league)
    return es[:1].upper() + es[1:], en[:1].upper() + en[1:]


def usual_points(x: float | None, league: bool = True) -> Pair | None:
    es, en = _there(league)
    return None if x is None else (f"{es}, {_points(x, True)}.", f"{en}, {_points(x, False)}.")


def of_100(x: float | None, league: bool = True) -> Pair | None:
    es, en = _there(league)
    return None if x is None else (f"{es}, {_hundred(x)} de cada 100.", f"{en}, {_hundred(x)} in every 100.")


def _in(k: int, n: int) -> Pair:
    """«en 7 de 11 partidos», «en los 14 partidos», «en ninguno de 5 partidos»."""
    if k == n:
        return f"en los {n} partidos", f"in all {n} matches"
    return (f"en ninguno de {n} partidos", f"in none of {n} matches") if k == 0 else (f"en {k} de {n} partidos", f"in {k} of {n} matches")


def times(k: int, n: int) -> Pair:
    if n == 1:
        return ("En el único partido medido.", "In the only match measured.") if k else ("No pasó en el único partido medido.", "Not in the only match measured.")
    es, en = _in(k, n)
    return f"{es[:1].upper()}{es[1:]}.", f"{en[:1].upper()}{en[1:]}."


def market(key: str, over: float | None) -> Pair:
    es, en = MARKETS[key]
    return es.format(n=num(over or 0, True)), en.format(n=num(over or 0, False))


def stretch(r: Mapping[str, Any]) -> tuple[Pair, Pair]:
    """Five matches of a side: from when to when, and what it did."""
    a, b = day(r["since"]), day(r["until"])
    told, made = record(r), worth(r["chances"], r["allowed"])
    return a if a == b else (f"{a[0]} a {b[0]}", f"{a[1]} to {b[1]}"), (told if made is None else (f"{told[0]} {made[0]}", f"{told[1]} {made[1]}"))


def chances(value: float, usual: float | None, made: bool, league: bool = True) -> tuple[Pair, Pair | None]:
    es = f"{'Crea' if made else 'Concede'} ocasiones para {average(value, True, 2)} goles por partido."
    en = f"They {'make' if made else 'allow'} chances worth {average(value, False, 2)} goals a match."
    where = _there(league)
    return (es, en), None if usual is None else (f"{where[0]}, para {average(usual, True, 2)}.", f"{where[1]}, {average(usual, False, 2)}.")


def proven(remains: float, low: float, high: float) -> Pair:
    """What was proved of a kind of line: how much of what stands out stays in the next ten matches."""
    return (f"Suele mantenerse: en los diez partidos siguientes queda el {_hundred(remains)} % de esa diferencia (entre el {_hundred(low)} y el {_hundred(high)} %).",
            f"It tends to last: {_hundred(remains)}% of that difference is still there in the next ten matches (between {_hundred(low)} and {_hundred(high)}%).")


def hardly_missed(k: int) -> Pair | None:
    """The regulars there is nothing to tell of yet, by how many they are."""
    if not k:
        return None
    return ("Otro titular habitual ha faltado muy pocas veces para contarlo.", "Another regular has missed too few matches to tell.") if k == 1 else (
        f"Otros {k} titulares habituales han faltado muy pocas veces para contarlo.", f"Another {k} regulars have missed too few matches to tell.")


def expected(e: Mapping[str, Any]) -> list[tuple[Pair, Pair, int]]:
    """What the page saw likelier and how often it happened; and how it went when they were the favourites."""
    where = _in(int(e["happened"]), int(e["n"]))
    out: list[tuple[Pair, Pair, int]] = [(("Lo más probable, según la página", "The likeliest, by the page"), (
        f"Se dio {where[0]}." if e["n"] > 1 else f"{'Se' if e['happened'] else 'No se'} dio en el único partido medido.",
        f"It happened {where[1]}." if e["n"] > 1 else f"It {'happened' if e['happened'] else 'did not happen'} in the only match measured."), int(e["n"]))]
    f = e["favourite"]
    if f["n"]:
        es, en = _how(int(f["won"]), int(f["drawn"]), int(f["lost"]))
        out.append((("Cuando era favorito", "When they were the favourites"), (
            f"{es[:1].upper()}{es[1:]}. La página le daba un {_hundred(f['p'])} %{'' if f['n'] == 1 else ' en promedio'}.",
            f"{en[:1].upper()}{en[1:]}. The page gave them {_hundred(f['p'])}%{'' if f['n'] == 1 else ' on average'}."), int(f["n"])))
    return out


def surprises(rows: Sequence[Mapping[str, Any]], names: Mapping[int, str], given: Callable[[Mapping[str, Any]], Pair]) -> list[tuple[Pair, Pair]]:
    """The matches nobody expected, one by one: the day, the rival, the score and what the page had given it. ``given``: what it was given to, as the account says it (``say.given_to``)."""
    out = []
    for r in rows:
        rival = names.get(int(r["rival"]), "")
        when, (a, b) = day(r["day"]), r["score"]
        what = given(r)
        place = ("en casa", "at home") if r["home"] else ("fuera", "away")
        out.append(((f"{when[0]}, {rival}", f"{when[1]}, {rival}"), (
            f"Terminó {a}-{b} {place[0]}. La página le daba un {_hundred(r['p'])} % {what[0]}.", f"It ended {a}-{b} {place[1]}. The page gave {what[1]} {_hundred(r['p'])}%.")))
    return out


# ── what goes to the chronicle of the next match ──────────────────────────────────────────────────

_MORE: Final[Mapping[tuple[str, bool], Pair]] = {
    ("chances", True): ("Crea más ocasiones de lo normal en su liga", "They make more chances than is usual in their league"),
    ("chances", False): ("Crea menos ocasiones de lo normal en su liga", "They make fewer chances than is usual in their league"),
    ("allowed", True): ("Concede más ocasiones de lo normal en su liga", "They allow more chances than is usual in their league"),
    ("allowed", False): ("Concede menos ocasiones de lo normal en su liga", "They allow fewer chances than is usual in their league")}
_WAS: Final[Mapping[str, Pair]] = {
    "over_1_5": ("hubo más de 1,5 goles", "there were over 1.5 goals"), "over_2_5": ("hubo más de 2,5 goles", "there were over 2.5 goals"),
    "over_3_5": ("hubo más de 3,5 goles", "there were over 3.5 goals"), "both_score": ("marcaron los dos", "both sides scored"),
    "first_half_goal": ("hubo gol antes del descanso", "there was a goal before half-time"), "corners_high": ("hubo más de {n} córners", "there were more than {n} corners"),
    "cards_high": ("hubo más de {n} tarjetas", "there were more than {n} cards")}
_AMONG: Final[Mapping[str, Pair]] = {"alto": ("del tercio alto", "top third"), "medio": ("del tercio medio", "middle third"), "bajo": ("del tercio bajo", "bottom third")}


def tendency(name: str, value: float, usual: float) -> Pair:
    """The one thing the chronicle may call by its name: what a club makes or allows, that was proved to go on."""
    es, en = _MORE[(name, value > usual)]
    return (f"{es}: dan para {average(value, True, 2)} goles por partido, contra {average(usual, True, 2)}.",
            f"{en}: worth {average(value, False, 2)} goals a match, against {average(usual, False, 2)}.")


def counted(key: str, over: float | None, k: int, n: int, usual: float, league: bool = True) -> Pair:
    """A line that stands apart and is not a tendency, as it was counted: «En 7 de sus 24 partidos hubo más de 3,5 goles; en su liga, 34 de cada 100»."""
    (es, en), there = _WAS[key], _among(league)
    where_es, where_en = ("En ninguno de", "In none of") if k == 0 else ("En", "In all") if k == n else (f"En {k} de", f"In {k} of")
    return (f"{where_es} sus {n} partidos {es.format(n=num(over or 0, True))}; {there[0]}, en {_hundred(usual)} de cada 100.",
            f"{where_en} their {n} matches {en.format(n=num(over or 0, False))}; {there[1]}, in {_hundred(usual)} of every 100.")


def against(third: str, r: Mapping[str, Any]) -> Pair:
    """Its record against the ones that stand where today's rival does."""
    es, en = _AMONG[third]
    how = _how(int(r["won"]), int(r["drawn"]), int(r["lost"]))
    return f"Contra los equipos {es} de la tabla, donde está su rival, {how[0]}.", f"Against the sides of the {en} of the table, where their rivals are, they {how[1]}."


def last_match(*, own: int, theirs: int, rival: str, at_home: bool, of: Pair | None, extra: bool, shootout: tuple[int, int] | None, favourite: bool | None, p: float | None, shots: float | None,
               on_target: float | None, ball: float | None) -> Pair:
    """What the last match of a side leaves, as facts and nothing else: how it ended, whom the page had seen as the favourite and what it did. ``of``: the competition, when it is not the one of the match this is told before; ``extra``: it was won in extra time;
    ``shootout``: its penalties and theirs. ``favourite``: None, nobody was; ``p`` None: the page had said nothing of it."""
    where = ("en casa", "at home") if at_home else ("fuera", "away")
    if own > theirs:
        es, en = f"Viene de ganarle {own}-{theirs} a {rival}, {where[0]}", f"They come from a {own}-{theirs} win {where[1]} against {rival}"
    elif own < theirs:
        es, en = f"Viene de perder {own}-{theirs} con {rival}, {where[0]}", f"They come from a {own}-{theirs} defeat {where[1]} against {rival}"
    else:
        es, en = f"Viene de empatar {own}-{theirs} con {rival}, {where[0]}", f"They come from a {own}-{theirs} draw {where[1]} with {rival}"
    if shootout is not None and shootout[0] != shootout[1]:
        mine, his = shootout
        es, en = f"{es}, y {'ganó' if mine > his else 'perdió'} {mine}-{his} en los penaltis", f"{en}, and {'won' if mine > his else 'lost'} {mine}-{his} on penalties"
    elif extra:
        es, en = f"{es}, en el tiempo extra", f"{en}, in extra time"
    es, en = (f"{es}.", f"{en}.") if of is None else (f"{es} ({of[0]}).", f"{en} ({of[1]}).")
    if favourite is not None and p is not None:
        es += f" Era favorito, con {_hundred(p)} %." if favourite else f" El favorito era su rival, con {_hundred(p)} %."
        en += f" They were the favourites, at {_hundred(p)}%." if favourite else f" Their rivals were the favourites, at {_hundred(p)}%."
    elif p is not None:
        es, en = f"{es} La página no veía un favorito claro.", f"{en} The page saw no clear favourite."
    did: list[Pair] = []
    if shots is not None and on_target is not None:
        n, on = int(shots), int(on_target)
        did.append((f"tiró {'una vez' if n == 1 else f'{n} veces'}, {on or 'ninguna'} al arco", f"had {'one shot' if n == 1 else f'{n} shots'}, {on or 'none'} on target"))
    if ball is not None:
        did.append((f"tuvo la pelota el {_hundred(ball / 100)} % del tiempo", f"had the ball {_hundred(ball / 100)}% of the time"))
    if did:
        told = ", y ".join(d[0] for d in did)
        es += f" {told[:1].upper()}{told[1:]}."
        en += f" They {', and '.join(d[1] for d in did)}."
    return es, en


YEAR_TOLD: Final = 180
"""Days from which the day of a meeting goes with its year, when it is not the one of the match it is told before: on 2 January, «el 12 de enero» is read as the week after next."""


def met(*, home: str, away: str, goals: tuple[int, int], on: datetime, before: datetime, neutral: bool, of: Pair | None, extra: bool, shootout: tuple[int, int] | None) -> Pair:
    """The last time the two of a match met (IA-705): «Se enfrentaron el 12 de noviembre, en casa de Costa Verde, y ganó Puerto Azul 2-1.» ``before``: the match it is told before;
    ``of``: the competition, when it is not the one of that match."""
    d, then = local_day(on), local_day(before)
    month_es, month_en = FULL_MONTHS[d.month - 1]
    es, en = f"Se enfrentaron el {d.day} de {month_es}", f"They met on {d.day} {month_en}"
    if d.year != then.year and (then - d).days > YEAR_TOLD:
        es, en = f"{es} de {d.year}", f"{en} {d.year}"
    if not neutral:
        es, en = f"{es}, en casa de {home},", f"{en}, at the ground of {home},"
    one, other = goals
    if one == other:
        es, en = f"{es} y empataron {one}-{other}", f"{en} and drew {one}-{other}"
    elif one > other and not neutral:
        es, en = f"{es} que ganó {one}-{other}", f"{en} who won {one}-{other}"
    else:
        won, score = (home, f"{one}-{other}") if one > other else (away, f"{other}-{one}")
        es, en = f"{es} y ganó {won} {score}", f"{en} and {won} won {score}"
    if extra:
        es, en = f"{es} en el tiempo extra", f"{en} in extra time"
    if shootout is not None and shootout[0] != shootout[1]:
        mine, his = shootout
        through, kicks = (home, f"{mine}-{his}") if mine > his else (away, f"{his}-{mine}")
        es, en = f"{es}; en los penaltis ganó {through} {kicks}", f"{en}; {through} won {kicks} on penalties"
    return (f"{es}.", f"{en}.") if of is None else (f"{es} ({of[0]}).", f"{en} ({of[1]}).")


def seen_before(favourite: str | None, p: float) -> Pair:
    """Whom the page had seen as the favourite of a match, or that it saw none."""
    if favourite is None:
        return "La página no veía un favorito claro.", "The page saw no clear favourite."
    return f"La página veía favorito a {favourite}, con {_hundred(p)} %.", f"The page saw {favourite} as the favourites, at {_hundred(p)}%."


__all__ = ["BLOCKS", "CHANCES", "CONDITIONS", "FIVES", "HERE_TOO", "MARKETS", "NO_LINE_UPS", "NO_TABLE", "RESTART", "TAGS", "THIRDS", "TWO_SEASONS", "WHERE", "against", "chances", "counted", "day", "expected",
           "hardly_missed", "last_match", "market", "met", "of_100", "proven", "record", "seen_before",
           "stretch", "surprises", "tendency", "times", "usual_points", "worth"]
