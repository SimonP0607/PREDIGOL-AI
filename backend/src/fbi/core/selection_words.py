"""A market and a selection in the reader's words for what is read OUTSIDE the page: the file of their picks and parlays (UX-499), which said
«OU · Over · 2.50» where Mis picks says «Más de 2,5 goles», and the notice of how a pick ended (UX-517).

The words are the page's (web/src/product/shared/markets.ts, with ``markets.json`` and ``match.catalog`` of its two catalogues): a test
compares them one by one. A code nobody has named yet goes as it is, as on the page.
"""

from __future__ import annotations

import re
from decimal import Decimal
from typing import Final, Literal

Language = Literal["es", "en"]
Words = dict[str, tuple[str, str]]

MARKETS: Final[Words] = {
    "1X2": ("Resultado final (1X2)", "Full-time result (1X2)"), "OU": ("Más/Menos goles", "Over/Under goals"),
    "BTTS": ("Ambos marcan", "Both teams to score"), "AH": ("Hándicap asiático", "Asian handicap"),
    "DC": ("Doble oportunidad", "Double chance"),
}
SELECTIONS: Final[Words] = {
    "1X2.Home": ("Gana {home}", "{home} to win"), "1X2.Draw": ("Empate", "Draw"), "1X2.Away": ("Gana {away}", "{away} to win"),
    "OU.Over": ("Más de {line} goles", "Over {line} goals"), "OU.Under": ("Menos de {line} goles", "Under {line} goals"),
    "OU.OverOne": ("Más de 1 gol", "Over 1 goal"), "OU.UnderOne": ("Menos de 1 gol", "Under 1 goal"),
    "BTTS.Yes": ("Ambos marcan: Sí", "Both teams score: Yes"), "BTTS.No": ("Ambos marcan: No", "Both teams score: No"),
    "AH.Home": ("{home} {line}", "{home} {line}"), "AH.Away": ("{away} {line}", "{away} {line}"),
    "DC.1X": ("{home} o empate", "{home} or draw"), "DC.12": ("{home} o {away}", "{home} or {away}"),
    "DC.X2": ("Empate o {away}", "Draw or {away}"),
}
CATALOGUE: Final[Words] = {
    "result_1x2": ("Resultado final (1X2)", "Match result (1X2)"),
    "result_1x2_half": ("Resultado (1X2)", "Result (1X2)"),
    "result_asian_handicap": ("Hándicap asiático", "Asian handicap"),
    "result_double_chance": ("Doble oportunidad", "Double chance"), "result_draw_no_bet": ("Empate no válido", "Draw no bet"),
    "result_european_handicap": ("Hándicap europeo", "European handicap"),
    "goals_over_under": ("Más/menos goles", "Goals over/under"), "goals_btts": ("Ambos marcan", "Both teams to score"),
    "goals_odd_even": ("Goles: par o impar", "Goals: odd or even"), "goals_exact_score": ("Marcador exacto", "Correct score"),
    "goals_result_btts": ("Quién gana y ambos marcan", "Who wins and both teams to score"),
    "goals_result_total": ("Quién gana y cuántos goles", "Who wins and how many goals"),
    "goals_total_btts": ("Cuántos goles y ambos marcan", "How many goals and both teams to score"),
    "goals_win_to_nil": ("Gana sin recibir goles", "Win without conceding"), "goals_clean_sheet": ("Portería a cero", "Clean sheet"),
    "goals_winning_margin": ("Por cuántos goles gana", "Winning by how many goals"), "goals_exact_total": ("Número exacto de goles", "Exact number of goals"),
    "goals_total_bands": ("Goles por tramos", "Goals in bands"),
    "halves_win_both": ("Gana los dos tiempos", "Win both halves"), "halves_win_either": ("Gana al menos un tiempo", "Win either half"),
    "halves_score_both": ("Gol en los dos tiempos", "A goal in both halves"),
    "halves_btts_both": ("Ambos marcan en los dos tiempos", "Both teams to score in both halves"),
    "half_time_full_time": ("Descanso/final", "Half time/full time"),
    "highest_scoring_half": ("Tiempo con más goles", "Highest scoring half"),
    "corners_over_under": ("Más/menos córners", "Corners over/under"), "corners_1x2": ("Más córners (1X2)", "Most corners (1X2)"),
    "corners_double_chance": ("Más córners: doble oportunidad", "Most corners: double chance"),
    "corners_asian_handicap": ("Córners: hándicap asiático", "Corners: Asian handicap"),
    "corners_european_handicap": ("Córners: hándicap europeo", "Corners: European handicap"),
    "corners_three_way": ("Córners: más, menos o exactos", "Corners: over, under or exact"),
    "corners_odd_even": ("Córners: par o impar", "Corners: odd or even"),
    "cards_over_under": ("Más/menos tarjetas", "Cards over/under"),
    "cards_asian_handicap": ("Tarjetas: hándicap asiático", "Cards: Asian handicap"),
    "cards_european_handicap": ("Tarjetas: hándicap europeo", "Cards: European handicap"),
    "yellow_cards_over_under": ("Más/menos amarillas", "Yellow cards over/under"),
    "yellow_cards_double_chance": ("Más amarillas: doble oportunidad", "Most yellow cards: double chance"),
    "yellow_cards_1x2": ("Más amarillas (1X2)", "Most yellow cards (1X2)"), "red_cards_over_under": ("Más/menos rojas", "Red cards over/under"),
    "shots_over_under": ("Más/menos tiros", "Shots over/under"),
    "shots_on_target_over_under": ("Más/menos tiros a puerta", "Shots on target over/under"),
    "shots_1x2": ("Más tiros (1X2)", "Most shots (1X2)"), "shots_on_target_1x2": ("Más tiros a puerta (1X2)", "Most shots on target (1X2)"),
    "fouls_over_under": ("Más/menos faltas", "Fouls over/under"), "fouls_1x2": ("Más faltas (1X2)", "Most fouls (1X2)"),
    "other": ("Otro mercado", "Other market"),
}
PERIODS: Final[Words] = {"1H": ("1.er tiempo", "1st half"), "2H": ("2.º tiempo", "2nd half")}
ANSWERS: Final[Words] = {
    "one_x_two.Home": ("{home}", "{home}"), "one_x_two.Draw": ("Empate", "Draw"), "one_x_two.Away": ("{away}", "{away}"),
    "draw_no_bet.Home": ("{home}", "{home}"), "draw_no_bet.Away": ("{away}", "{away}"),
    "double_chance.1X": ("{home} o empate", "{home} or draw"), "double_chance.12": ("{home} o {away}", "{home} or {away}"),
    "double_chance.X2": ("Empate o {away}", "Draw or {away}"),
    "both_teams_score.Yes": ("Sí", "Yes"), "both_teams_score.No": ("No", "No"),
    "odd_even.Odd": ("Impar", "Odd"), "odd_even.Even": ("Par", "Even"),
    "over_under.Over": ("Más de {line}", "Over {line}"), "over_under.Under": ("Menos de {line}", "Under {line}"),
    "asian_handicap.Home": ("{home} {line}", "{home} {line}"), "asian_handicap.Away": ("{away} {line}", "{away} {line}"),
    "european_handicap.Home": ("{home}", "{home}"), "european_handicap.Draw": ("Empate", "Draw"),
    "european_handicap.Away": ("{away}", "{away}"),
    "highest_scoring_half.1st Half": ("1.er tiempo", "1st half"), "highest_scoring_half.2nd Half": ("2.º tiempo", "2nd half"),
    "highest_scoring_half.Draw": ("Igual en las dos", "Both the same"), "highest_scoring_half.X": ("Igual en las dos", "Both the same"),
    "three_way_total.Over": ("Más de {line}", "Over {line}"), "three_way_total.Exactly": ("Exactamente {line}", "Exactly {line}"),
    "three_way_total.Under": ("Menos de {line}", "Under {line}"),
    **{f"{kind}.{side}": (f"{{{side.lower()}}}", f"{{{side.lower()}}}")
       for kind in ("win_to_nil", "win_both_halves", "win_either_half") for side in ("Home", "Away")},
    **{f"{kind}.{said}": ("Sí" if said == "Yes" else "No", said)
       for kind in ("clean_sheet", "score_in_both_halves", "btts_in_both_halves") for said in ("Yes", "No")},
}
"""The answers of a market of the catalogue by their kind, which its code ends with (``KINDS``)."""
KINDS: Final = (("over_under", "over_under"), ("1x2", "one_x_two"), ("double_chance", "double_chance"),
                ("european_handicap", "european_handicap"), ("handicap", "asian_handicap"),
                ("draw_no_bet", "draw_no_bet"), ("btts", "both_teams_score"), ("odd_even", "odd_even"),
                ("highest_scoring_half", "highest_scoring_half"), ("three_way", "three_way_total"), ("win_to_nil", "win_to_nil"),
                ("clean_sheet", "clean_sheet"), ("win_both", "win_both_halves"), ("win_either", "win_either_half"),
                ("score_both", "score_in_both_halves"), ("btts_both", "btts_in_both_halves"))
EVENTS: Final[Words] = {
    "resultAnd.both": ("{result} y ambos marcan", "{result} and both score"),
    "resultAnd.notBoth": ("{result} y no marcan ambos", "{result} and not both score"),
    "resultAnd.over": ("{result} y más de", "{result} and over"), "resultAnd.under": ("{result} y menos de", "{result} and under"),
    "totalAnd.both.over": ("Ambos marcan y más de", "Both score and over"), "totalAnd.both.under": ("Ambos marcan y menos de", "Both score and under"),
    "totalAnd.notBoth.over": ("No marcan ambos y más de", "Not both score and over"),
    "totalAnd.notBoth.under": ("No marcan ambos y menos de", "Not both score and under"),
    "goals_one": ("{count} gol", "{count} goal"), "goals_other": ("{count} goles", "{count} goals"),
    "goalsOrMore": ("{n} goles o más", "{n} goals or more"), "goalsEither": ("{from} o {to} goles", "{from} or {to} goals"),
    "goalsBand": ("De {from} a {to} goles", "{from} to {to} goals"), "noGoal": ("Sin goles (0-0)", "No goals (0-0)"),
    "scoreDraw": ("Empate con goles", "Draw with goals"), "winsBy": ("{team} por {n}", "{team} by {n}"),
    "winsByOrMore": ("{team} por {n} o más", "{team} by {n} or more"),
}
"""The selections that ask two things at once, a number of goals, a stretch of them or by how many a side wins (IA-577): the page's
``scoreSelections.ts``."""
ALSO: Final = {"Yes": "both", "No": "notBoth", "Over": "over", "Under": "under"}
COUNT: Final = re.compile(r"^(\d{1,2})(\+?)$")
BAND: Final = re.compile(r"^(\d{1,2})-(\d{1,2})$")
MARGIN: Final = re.compile(r"^([12]) by (\d)(\+?)$")
DRAW: Final = ("Empate", "Draw")
SIDES: Final[Words] = {"home": ("Local", "Home"), "away": ("Visitante", "Away")}
CATALOGUE_KEY: Final = re.compile(r"^([a-z0-9_]{3,48})\.(FT|1H|2H)\.(match|home|away)$")
SCORE: Final = re.compile(r"^\d{1,2}:\d{1,2}$")
"""An exact score as the price tables write it («2:1»); the page writes «2-1»."""


MINUS: Final = "\u2212"
"""The true minus of the page's figures, never a hyphen."""


def _in(words: tuple[str, str], lang: Language) -> str:
    return words[0] if lang == "es" else words[1]


def line_text(line: Decimal | None, *, signed: bool, lang: Language) -> str:
    """«2,5», «+0,75», as the page writes a line: at most two decimals, a true minus, the comma in Spanish."""
    if line is None:
        return ""
    size = f"{abs(line):.2f}".rstrip("0").rstrip(".")
    sign = MINUS if line < 0 else "+" if signed and line > 0 else ""
    return sign + (size.replace(".", ",") if lang == "es" else size)


def market(key: str, lang: Language) -> str:
    """«Más/Menos goles», «Más/menos córners · Local · 1.er tiempo»."""
    if key in MARKETS:
        return _in(MARKETS[key], lang)
    found = CATALOGUE_KEY.match(key)
    if found is None:
        return key
    code, period, subject = found.groups()
    of_half = CATALOGUE.get(f"{code}_half") if period != "FT" else None  # «Resultado (1X2) · 1.er tiempo», never «Resultado final» of a half
    parts = [_in(of_half or CATALOGUE.get(code, CATALOGUE["other"]), lang)]
    if subject != "match":
        parts.append(_in(SIDES[subject], lang))
    if period != "FT":
        parts.append(_in(PERIODS[period], lang))
    return " · ".join(parts)


def _european(chosen: str, line: Decimal, *, home: str, away: str, lang: Language) -> str:
    """«Valencia -1», «Empate (Valencia -1)», «Betis +1»: its number is the home side's on the three selections, so the visitors read it the
    other way round and the draw says whose it is (``europeanLabel`` of the page)."""
    if chosen == "Away":
        return f"{away} {line_text(-line, signed=True, lang=lang)}"
    given = f"{home} {line_text(line, signed=True, lang=lang)}"
    return given if chosen == "Home" else f"{_in(DRAW, lang)} ({given})"


def _goals(chosen: str, lang: Language) -> str | None:
    if (band := BAND.match(chosen)) is not None:
        a, b = int(band[1]), int(band[2])
        return _in(EVENTS["goalsEither" if b == a + 1 else "goalsBand"], lang).format(**{"from": a, "to": b})
    count = COUNT.match(chosen)
    if count is None:
        return None
    n = int(count[1])
    return _in(EVENTS["goalsOrMore"], lang).format(n=n) if count[2] else _in(EVENTS["goals_one" if n == 1 else "goals_other"], lang).format(count=n)


def _event(code: str, chosen: str, *, home: str, away: str, lang: Language) -> str | None:
    """«Junior y ambos marcan», «3 goles», «Cali por 2 o más»; None for another market, or a selection it does not know."""
    sides = {"Home": home, "Away": away, "Draw": _in(DRAW, lang)}
    if code in ("goals_exact_total", "goals_total_bands"):
        return _goals(chosen, lang)
    if code == "goals_winning_margin":
        if chosen in ("No goal", "Score Draw"):
            return _in(EVENTS["noGoal" if chosen == "No goal" else "scoreDraw"], lang)
        by = MARGIN.match(chosen)
        return None if by is None else _in(EVENTS["winsByOrMore" if by[3] else "winsBy"], lang).format(team=home if by[1] == "1" else away, n=by[2])
    first, _, second = chosen.partition("/")
    if code in ("goals_result_btts", "goals_result_total") and first in sides and second in ALSO:
        return _in(EVENTS[f"resultAnd.{ALSO[second]}"], lang).format(result=sides[first])
    if code == "goals_total_btts" and first in ("Over", "Under") and second in ("Yes", "No"):
        return _in(EVENTS[f"totalAnd.{ALSO[second]}.{ALSO[first]}"], lang)
    return None


def selection(key: str, chosen: str, line: Decimal | None, *, home: str, away: str, lang: Language) -> str:
    """«Gana Real Madrid», «Más de 2,5 goles», «Barcelona +0,5», «Más de 9,5», «Junior / Empate», «2-1»."""
    if (found := CATALOGUE_KEY.match(key)) is not None:
        code = found.group(1)
        if code == "half_time_full_time":
            sides = {"Home": home, "Away": away, "Draw": _in(DRAW, lang)}
            halves = [sides.get(half.strip()) for half in chosen.split("/")]
            if len(halves) == 2 and all(halves):
                return " / ".join(h for h in halves if h)
        if code == "goals_exact_score" and SCORE.match(chosen):
            return chosen.replace(":", "-")
        if code.endswith("european_handicap") and line and chosen in ("Home", "Draw", "Away"):
            return _european(chosen, line, home=home, away=away, lang=lang)
        at = line_text(line, signed="handicap" in code, lang=lang) if line else ""
        if (event := _event(code, chosen, home=home, away=away, lang=lang)) is not None:
            return f"{event} {at}".strip()
        kind = next((k for end, k in KINDS if code.endswith(end)), "")
        said = ANSWERS.get(f"{kind}.{chosen}")
        return (f"{chosen} {at}" if said is None else _in(said, lang).format(home=home, away=away, line=at)).strip()
    at = line_text(line, signed=key == "AH", lang=lang) if key in ("AH", "OU") else ""
    one = "One" if key == "OU" and line == 1 else ""
    words = SELECTIONS.get(f"{key}.{chosen}{one}")
    return f"{chosen} {at}".strip() if words is None else _in(words, lang).format(home=home, away=away, line=at)


def whole(key: str, chosen: str, line: Decimal | None, *, home: str, away: str, lang: Language) -> str:
    """The selection on its own, away from its market: «Más de 2,5 goles» says it already; «Más de 9,5» needs «Más/menos córners» before it."""
    said = selection(key, chosen, line, home=home, away=away, lang=lang)
    return f"{market(key, lang)} · {said}" if CATALOGUE_KEY.match(key) else said
