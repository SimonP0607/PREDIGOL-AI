"""The ten answers of a pick and its justification (IA-635; the owner's seventh axis, 10.4). Pure.

    1 what was picked   2 why that market   3 the data behind it   4 the news   5 what goes against it
    6 its probability   7 its risk          8 what would change it   9 when     10 what is not known yet

Everything is kept as data first - each reason with its figures, its matches and where it comes from - and the words are put together from the data: a justification of
four to six sentences, as the owner asked for on 23-dic-2026 (the idea and its first reason, the next ones, what goes against it, the figure and the price, what it
depends on). ``unbacked`` then reads the words and asks of every number whether the data has it: a pick with one that does not is not given.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping, Sequence
from decimal import Decimal
from typing import Any, Final

from fbi.ai import claim_text
from fbi.picks.ideas import catalogue as cat
from fbi.picks.ideas import words
from fbi.picks.ideas.catalogue import LAYERS, SIDES, Idea, Layer, Side, other
from fbi.picks.ideas.choose import GOAL_LINE, Choice, SaidAs
from fbi.picks.ideas.prices import Price
from fbi.picks.ideas.reasons import Note, Signal, notes, told_apart
from fbi.picks.ideas.reasons import light as weightless
from fbi.picks.ideas.reasons import missing as absent
from fbi.picks.ideas.sheet import OF_WHO_PLAYS, NewsLine, Sheet, number, obj
from fbi.picks.ideas.words import Pair, joined, num, odds, pct, sentence
from fbi.statmath import formulas as fx

VERSION: Final = "idea-answers-v2"
"""v2 (IA-649): what the page says against a pick and its reading does not weigh is told too, and a side is called the better one only with something of its own."""
QUESTIONS: Final = ("market", "why_market", "data", "news", "against", "probability", "risk", "changes", "when", "unknown")
MOST_REASONS: Final = 6
MOST_NEWS: Final = 4
MOST_LIGHT: Final = 3
SENTENCES: Final = (4, 6)
"""The justification's length."""
HOUSES_APART: Final = 0.03
"""Three points: how far the houses have to be from the page, or from what they said when they opened, for it to be told."""
TOLD_NEWS: Final = ("CONFIRMED", "PROBABLE")
OF_THE_SIDE: Final = frozenset({"coach", "rotation", "discipline", "statement", "stakes"})
COMES_BADLY: Final = frozenset({"form_bad", "winless"})

_LEAD: Final[dict[str, tuple[Pair, ...]]] = {
    "superior": (("Vemos a {team} superior: {why}.", "We see {team} as the better side: {why}."),
                 ("La lectura del partido favorece a {team}: {why}.", "The reading of the match favours {team}: {why}.")),
    "abierto": (("Esperamos un partido con goles: {why}.", "We expect a match with goals: {why}."),
                ("La lectura apunta a un partido con goles: {why}.", "The reading points to a match with goals: {why}.")),
    "cerrado": (("Esperamos un partido de pocos goles: {why}.", "We expect a low-scoring match: {why}."),
                ("La lectura apunta a un partido de pocos goles: {why}.", "The reading points to a low-scoring match: {why}."))}
_NEXT: Final[tuple[Pair, ...]] = (("Además, {why}.", "Besides, {why}."), ("A eso se suma que {why}.", "On top of that, {why}."))
_THIRD: Final[tuple[Pair, ...]] = (("También cuenta que {why}.", "It also counts that {why}."), ("Y hay más: {why}.", "And there is more: {why}."))


_LEAD_COUNT: Final[tuple[Pair, ...]] = (("Esperamos un {idea}: {why}.", "We expect {idea}: {why}."), ("La lectura apunta a un {idea}: {why}.", "The reading points to {idea}: {why}."))
_LEAD_WHO: Final[tuple[Pair, ...]] = (("Esperamos que {team} saque más córners: {why}.", "We expect {team} to take more corners: {why}."),)


def _better(c: Choice, apart: Sequence[Signal]) -> bool:
    """Whether the side of an idea is called the better one (IA-649). Not when every reason told is what is wrong with its rival, nor when the rival is well ahead of it in
    the table: then it is the match that favours it, and that is what is said. Nor when the side itself comes badly (IA-652): Bournemouth had taken 1 point of 18 and gone
    seven matches without winning, its chronicle said so, and its pick of 30 Dec 2026 began «Vemos a Bournemouth superior». Nor one that is only studied (IA-658): it pays
    more than three, so the same text gives it less than one in three - «Vemos a AC Milan superior… Le damos 28 %»."""
    side = c.idea.side
    return side is None or c.idea.apart or (c.outcome != "estudio" and any(s.side == side for s in c.reading.ordered()[:3]) and not any(s.code == "table_gap" for s in apart)
                                            and not any(s.side == side and s.code in COMES_BADLY for s in c.reading.speaks_against))


def _named(c: Choice, sheet: Sheet, apart: Sequence[Signal]) -> Pair:
    """The idea as its sheet names it: «Braga es superior», or «el partido favorece a Kilmarnock»."""
    return words.idea(c.idea, sheet.home, sheet.away) if _better(c, apart) else words.favoured(sheet.team("away" if c.idea.side == "away" else "home"))


def _lead(c: Choice, sheet: Sheet, seed: int, reason: Signal, apart: Sequence[Signal] = ()) -> Pair:
    """The sentence that leads: the idea with its first reason. A side is named once: «Vemos a Braga superior: lleva 9 partidos sin perder»."""
    i, first = c.idea, words.clause(reason, seed)
    if i.side is not None and reason.params.get("team") == (team := sheet.team(i.side)) and all(x.startswith(f"{team} ") for x in first):
        first = first[0][len(team) + 1:], f"they {first[1][len(team) + 1:]}"
    if i.apart and i.side is None:
        named = words.idea(i, sheet.home, sheet.away)
        es, en = _LEAD_COUNT[seed % len(_LEAD_COUNT)]
        return es.format(idea=named[0], why=first[0]), en.format(idea=named[1], why=first[1])
    options = _LEAD_WHO if i.apart else _LEAD[i.key] if _better(c, apart) else _LEAD[i.key][1:]
    return _both(options, seed, first, team="" if i.side is None else sheet.team(i.side))


def _both(options: Sequence[Pair], seed: int, *with_: Pair, team: str = "") -> Pair:
    es, en = options[seed % len(options)]
    why_es, why_en = with_[0] if with_ else ("", "")
    return es.format(why=why_es, team=team), en.format(why=why_en, team=team)


def _plain(x: Any) -> Any:
    """A value as JSON keeps it."""
    if isinstance(x, Decimal):
        return float(x)
    if isinstance(x, Mapping):
        return {k: _plain(v) for k, v in x.items()}
    return [_plain(v) for v in x] if isinstance(x, list | tuple) else x


def _reason(s: Signal, seed: int) -> dict[str, Any]:
    es, en = words.clause(s, seed)
    return {"layer": s.layer, "code": s.code, "axis": s.axis, "points": s.points, "weight": s.weight, "side": s.side, "ref": s.ref, "confirmed": s.confirmed, "params": _plain(s.params),
            "who": list(s.who), "es": sentence(es), "en": sentence(en)}


def _note(n: Note) -> dict[str, Any]:
    es, en = words.note(n)
    return {"code": n.code, "side": n.side, "ref": n.ref, "params": _plain(n.params), "es": sentence(es), "en": sentence(en)}


def priced(p: Price, sheet: Sheet) -> dict[str, Any]:
    """A selection with the page's figure and its price, as it is kept and served."""
    es, en = words.market(p, sheet.home, sheet.away)
    return {"market": p.market, "key": p.key, "selection": p.selection, "line": float(p.line), "es": es, "en": en, "page": p.page, "pct": p.pct, "origin": p.origin, "base": p.base,
            "houses": p.houses, "houses_pct": p.houses_pct, "houses_in": p.houses_in, "odds": float(p.odds),
            "second": None if p.second is None else float(p.second), "bookmaker": p.bookmaker, "books": p.books, "least": None if p.least is None else float(p.least)}


def of_idea(i: Idea) -> tuple[Side, ...]:
    """The sides an idea is about: its own, or the two when it is about the goals."""
    return SIDES if i.side is None else (i.side, other(i.side))


def touching(sheet: Sheet, i: Idea) -> list[NewsLine]:
    """The news that touch an idea: who plays, and what is said of the sides it is about when it can weigh on the match - a player who likens another to a third is not an
    answer to «¿qué noticias influyen?» -; confirmed or probable, who gives a reason first, then the most relevant, and each player once. None touches a corner, a card or
    a shot by itself: who is missing does not say how many there will be."""
    if i.apart:
        return []
    found = [n for n in sheet.news if n.status in TOLD_NEWS and (n.kind in OF_WHO_PLAYS or (n.news_type in OF_THE_SIDE and n.relevance != "low"))
             and (n.side is None or n.side in of_idea(i)) and (n.es or n.player)]
    order = {"high": 0, "medium": 1, "low": 2}
    weighs = {(side, a.id) for side in SIDES for a in absent(sheet, side) if a.mark is not None and a.id is not None}
    ranked = sorted(found, key=lambda n: ((n.side, n.man) not in weighs, order.get(n.relevance, 3), not n.firm, n.id))
    out: list[NewsLine] = []
    for n in ranked:
        if not any(n.side == x.side and ((n.man is not None and n.man == x.man) or (n.player is not None and n.player == x.player)) for x in out):
            out.append(n)
    return out[:MOST_NEWS]


def _told(n: NewsLine, sheet: Sheet) -> dict[str, Any]:
    """One item of news as it is kept: PrediGol's own sentence, with its level, its outlet and its hour beside it."""
    team = None if n.side not in SIDES else sheet.team("home" if n.side == "home" else "away")
    word = {"out": ("baja", "out"), "doubtful": ("en duda", "doubt"), "available": ("disponible", "available"), "starts": ("titular", "starts")}.get(str(n.assertion))
    head = str(n.player) if team is None else f"{n.player} ({team})"
    es = n.es or (f"{head}: {word[0]}" if word else head)
    en = n.en or (f"{head}: {word[1]}" if word and n.player else es)
    return {"id": n.id, "kind": n.kind, "news_type": n.news_type, "status": n.status, "assertion": n.assertion, "side": n.side, "player": n.player, "outlet": n.outlet,
            "tier": n.tier, "seen_at": n.seen_at.isoformat(), "es": sentence(claim_text.without_teller(es, n.outlet)),
            "en": sentence(claim_text.without_teller(en, n.outlet, english=True))}


def _with_level(n: Mapping[str, Any], i: int) -> str:
    """«Lucas França se pierde el partido (confirmada, CS Marítimo).» What is confirmed of a man in doubt is the doubt, and it is said so (IA-642)."""
    level = words.DOUBT_CONFIRMED[i] if n["status"] == "CONFIRMED" and n["assertion"] == "doubtful" else words.STATUS[str(n["status"])][i]
    return f"{_clean(str(n['es' if i == 0 else 'en']))} ({level}{'' if n['outlet'] is None else ', ' + str(n['outlet'])})."


def of_the_market(p: Price, sheet: Sheet) -> list[Note]:
    """What the houses say against a pick: that it is less likely than the page says, or less likely than they said when they opened."""
    few = [Note("few_houses", "M:books", None, {"books": p.books})] if p.books < cat.MIN_HOUSES else []
    if p.houses is None or p.houses_pct is None:
        return few
    out = [*few, *([Note("houses_lower", "M:consensus", None, {"houses_pct": p.houses_pct})] if (p.over_houses or 0) >= HOUSES_APART and p.houses_in > 1 else [])]
    listed = obj(sheet.content.get("market")).get("selections")
    row = next((x for x in (listed if isinstance(listed, list) else ()) if isinstance(x, Mapping) and x.get("market") == p.market and x.get("selection") == p.selection
                and Decimal(str(x.get("line") or 0)) == p.line), None)
    opened = None if row is None else number(row.get("opening_p_fair"))
    if opened is not None and opened - p.houses >= HOUSES_APART:
        out.append(Note("drift", "P:market.opening", None, {"opened_pct": int(fx.half_up(opened * 100)), "houses_pct": p.houses_pct}))
    return out


def scorers(sheet: Sheet, i: Idea) -> list[dict[str, Any]]:
    """The players an idea leans on: the scorer of the side it is about, or of the two when goals are expected - not one who is already known to be out. A tight match leans
    on nobody's goals."""
    if i.key == "cerrado" or i.apart:
        return []
    sides = SIDES if i.side is None else (i.side,)
    return [{"side": side, "team": sheet.team(side), "id": x.id, "player": x.name, "goals": x.goals, "matches": x.matches}
            for side in sides if (x := sheet.scorer(side)) is not None and not any(a.out and (a.player == x.name or (a.id is not None and a.id == x.id)) for a in absent(sheet, side))]


def unknown(sheet: Sheet, i: Idea) -> list[str]:
    """What is not known yet: the line-ups until they are out, the referee when it is about the cards, and what PrediGol does not have of the match. The packet may have been
    written before the news came: of the news it is said what is missing now, of the two sides, of one or of none."""
    of = {n.side for n in sheet.news}
    quiet = [] if None in of else [s for s in SIDES if s not in of]
    gaps = [{0: "", 1: "news_one"}.get(len(quiet), g) if g == "news" else g for g in sheet.gaps]
    return [*([] if sheet.lineups else ["lineups"]), *(["referee"] if i.axis == "cards" and sheet.referee is None else []), *(g for g in gaps if g in words.UNKNOWN)]


# ── the ten answers ────────────────────────────────────────────────────────────────────────────────────────────────────────────────────

def _other_ways(c: Choice, sheet: Sheet) -> tuple[list[str], list[str]]:
    """The same idea said in its more prudent way and in its riskier one, a line each, with the page's figure and the price: they are inside, never picks of their own."""
    es, en = [], []
    for a in c.alternatives:
        name, prudent = words.market(a.price, sheet.home, sheet.away), a.role == "prudente"
        es.append(f"{'Más prudente' if prudent else 'Más arriesgado'}: «{sentence(name[0])[:-1]}». Le damos {pct(a.price.pct, True)} y paga {odds(a.price.odds, True)}"
                  f"{'.' if prudent else '; pediría más de lo que dicen las razones.'}")
        en.append(f"{'More prudent' if prudent else 'Riskier'}: “{sentence(name[1])[:-1]}”. We give it {pct(a.price.pct, False)} and it pays {odds(a.price.odds, False)}"
                  f"{'.' if prudent else '; it would ask for more than the reasons say.'}")
    return es, en


def _why_market(c: Choice, sheet: Sheet, said: SaidAs, idea: Pair) -> tuple[list[str], list[str]]:
    """Why that market and that line, and the other ways of saying the same idea."""
    first, ways = _why_this(c, sheet, said, idea), _other_ways(c, sheet)
    return [first[0], *ways[0]], [first[1], *ways[1]]


def _why_this(c: Choice, sheet: Sheet, said: SaidAs, idea: Pair) -> Pair:
    price = c.price
    assert price is not None
    es, en = words.market(price, sheet.home, sheet.away)
    idea_es, idea_en = idea
    if c.idea.apart:
        return _why_count(c, sheet, said, (es, en), (idea_es, idea_en))
    first = f"La idea es que {idea_es}, y se dice con «{es}»." if c.idea.side is not None else f"La idea es un {idea_es}, y se dice con «{es}»."
    first_en = f"The idea is that {idea_en}, and it is said with “{en}”." if c.idea.side is not None else f"The idea is {idea_en}, and it is said with “{en}”."
    if said in ("margin", "goals_next"):
        before = words.market(_like(price, "1X2", Decimal(0)) if said == "margin" else _like(price, "OU", GOAL_LINE), sheet.home, sheet.away)
        low = (odds(cat.LOWEST, True), odds(cat.LOWEST, False))
        first += f" «{sentence(before[0])[:-1]}» paga menos de {low[0]}, y las razones alcanzan para la línea siguiente."
        first_en += f" “{sentence(before[1])[:-1]}” pays under {low[1]}, and the reasons reach the next line."
    elif said == "both":
        first += " Las razones hablan de que marcan los dos, no de cuántos goles habrá."
        first_en += " The reasons are about both sides scoring, not about how many goals there will be."
    return first, first_en


def _why_count(c: Choice, sheet: Sheet, said: SaidAs, market: Pair, idea: Pair) -> Pair:
    """Why that line of a count and not another: it is the one that parts the matches of the competition in two."""
    price, count = c.price, c.idea.count
    assert price is not None
    if count is None:
        return f"La idea se dice tal cual: {market[0]}. Es de los córners y no de quién gana.", f"The idea is said as it is: {market[1]}. It is about the corners and not about who wins."
    es, en = f"La idea es un {idea[0]}, y se dice con «{market[0]}».", f"The idea is {idea[1]}, and it is said with “{market[1]}”."
    if said == "count_next":
        return f"{es} La línea anterior paga menos de {odds(cat.LOWEST, True)}.", f"{en} The line before it pays under {odds(cat.LOWEST, False)}."
    central = Decimal(str(sheet.count(count).get("line")))
    return ((f"{es} Es la línea que parte en dos los partidos de esta competencia.", f"{en} It is the line that parts the matches of this competition in two.") if price.line == central else
            (f"{es} La línea que parte en dos los partidos de esta competencia es {num(central, True)}, y esta es la más cercana que tiene cuota.",
             f"{en} The line that parts the matches of this competition in two is {num(central, False)}, and this is the nearest one with a price."))


def _like(p: Price, market: str, line: Decimal) -> Price:
    return Price(market, p.key, p.selection, line, p.state, p.odds, p.bookmaker_id, p.bookmaker, p.books, p.asked_at)


def fails_in_ten(page: float) -> int:
    """About how many times in ten a selection fails at the page's figure, as the page says it: never none, for nothing is certain, and never all ten."""
    return min(9, max(1, int(fx.half_up(round((1 - page) * 10, 6)))))


STRENGTH: Final[Mapping[str, Pair]] = {"alta": ("fuertes", "strong"), "media": ("buenas", "good"), "justa": ("suficientes", "enough")}
"""How much there is behind a pick, in the words its page has beside the figure («Las razones: Buenas», UX-581): one page does not say it in two ways (IA-645)."""


def _risk(c: Choice, dangers: Sequence[Mapping[str, Any]]) -> tuple[list[str], list[str]]:
    """How often one like it fails, how much there is behind it, whether its price pays for it and what can go wrong."""
    price = c.price
    assert price is not None and price.page is not None
    n = fails_in_ten(price.page)
    fails = (f"Un pick así falla unas {n} de cada 10 veces." if n > 1 else "Un pick así falla más o menos 1 de cada 10 veces.", f"A pick like this fails about {n} in 10 times.")
    grade = STRENGTH[c.evidence]
    es = f"Las razones son {grade[0]}: a favor hablan {words.layers(c.reading.layers_for)[0]}"
    en = f"The reasons are {grade[1]}: {words.layers(c.reading.layers_for)[1]} speak for it"
    if c.reading.layers_against:
        es += f"; en contra, {words.layers(c.reading.layers_against)[0]}"
        en += f"; {words.layers(c.reading.layers_against)[1]}, against it"
    over = round((price.over_fair or 0) * 100)
    paid = (("La cuota paga lo justo.", "The price pays what is fair.") if over == 0 else
            (f"La cuota paga {pct(over, True)} más de lo justo.", f"The price pays {pct(over, False)} more than fair.") if over > 0 else
            (f"La cuota paga {pct(-over, True)} menos de lo justo.", f"The price pays {pct(-over, False)} less than fair."))
    return ([fails[0], f"{es}.", paid[0], *(str(d["es"]) for d in dangers)], [fails[1], f"{en}.", paid[1], *(str(d["en"]) for d in dangers)])


def _changes(c: Choice, leans: Sequence[Mapping[str, Any]], sheet: Sheet) -> tuple[list[str], list[str]]:
    price = c.price
    assert price is not None
    es, en = [], []
    if not sheet.lineups:
        for x in leans:
            one = x["matches"] == 1
            es.append(f"Que falte {x['player']} en {x['team']}: lleva {x['goals']} goles en {'su último partido' if one else 'sus últimos ' + str(x['matches']) + ' partidos'}.")
            en.append(f"{x['player']} missing for {x['team']}: {x['goals']} goals in the last {'match' if one else str(x['matches']) + ' matches'}.")
        if not leans:
            es.append("Una alineación con cambios que toquen la idea.")
            en.append("A line-up with changes that touch the idea.")
    if price.least is not None and price.odds < price.least:  # only one that is kept to be studied: it already pays less than fair
        es.append(f"Que la cuota suba a {odds(price.least, True)}: hoy paga menos de lo justo.")
        en.append(f"The price rising to {odds(price.least, False)}: today it pays less than fair.")
    else:
        es.append(f"Que la cuota baje de {odds(price.least, True)}: por debajo ya no paga lo justo.")
        en.append(f"The price falling under {odds(price.least, False)}: below it, it no longer pays what is fair.")
    return es, en


def _quiet(against: Sequence[Mapping[str, Any]], c: Choice, light: Pair | None) -> list[Layer]:
    """The layers that were looked at and say nothing against it: not the news, when they bring absences of its side that are told apart (``_light``)."""
    return [x for x in LAYERS if x in c.reading.looked and not any(a["layer"] == x for a in against) and not (x == "noticias" and light is not None)]


def _light(c: Choice, sheet: Sheet) -> Pair | None:
    """The absences of the side of an idea that give no reason, told with why they do not: the news a reader sees beside the pick name them."""
    if c.idea.side is None or c.idea.apart:
        return None
    out, known = weightless(sheet, c.idea.side)
    if not out:
        return None
    team, one = sheet.team(c.idea.side), len(out) == 1
    names = [a.player for a in out[:MOST_LIGHT]]
    some = ("entre otros, ", "among others, ") if len(out) > MOST_LIGHT else ("", "")
    es = ("que no es titular habitual" if one else "que no son titulares habituales") if known else f"y no sabemos cuánto {'pesa' if one else 'pesan'} en el equipo"
    en = ("who is not a usual starter" if one else "who are not usual starters") if known else f"and we do not know how much {'he weighs' if one else 'they weigh'} in the side"
    return (f"A {team} {'le falta' if one else 'le faltan'}{', ' if some[0] else ' '}{some[0]}{joined(names, True)}, {es}.",
            f"{team} are without{', ' if some[1] else ' '}{some[1]}{joined(names, False)}, {en}.")


def _against(against: Sequence[Mapping[str, Any]], c: Choice, light: Pair | None) -> tuple[list[str], list[str]]:
    """What goes against it, who is out and does not weigh, and the layers that were looked at and have nothing."""
    quiet = _quiet(against, c, light)
    es, en = [*(str(a["es"]) for a in against), *([light[0]] if light else [])], [*(str(a["en"]) for a in against), *([light[1]] if light else [])]
    if quiet:
        names = words.layers(quiet)
        es.append(f"No encontramos nada en contra en {names[0]}.")
        en.append(f"We found nothing against it in {names[1]}.")
    return es, en


def _clean(text: str) -> str:
    """A sentence as a clause again: without its last stop."""
    return text[:-1] if text.endswith(".") else text


def _contrary(against: Sequence[Mapping[str, Any]], sheet: Sheet) -> dict[str, Any]:
    """«En contra: …»: the heaviest of what goes against it and, after it, all that is told and not weighed (IA-649) - in one sentence, for it is one thing to know."""
    told = [*[a for a in against if a["weight"]][:1], *(a for a in against if not a["weight"])]
    es, en = (_listed([_lower(a, lang, sheet) for a in told], spanish=lang == "es") for lang in ("es", "en"))
    return _said("against", (words.linked(f"En contra: {es}."), f"Against it: {en}."), *(str(a["ref"]) for a in told))


def _listed(clauses: Sequence[str], *, spanish: bool) -> str:
    """«a; b; y c»: whole sentences one after another."""
    return clauses[0] if len(clauses) == 1 else f"{'; '.join(clauses[:-1])}; {'y' if spanish else 'and'} {clauses[-1]}"


def justification(c: Choice, sheet: Sheet, against: Sequence[Mapping[str, Any]], dangers: Sequence[Mapping[str, Any]], seed: int, light: Pair | None = None,
                  apart: Sequence[Signal] = ()) -> list[dict[str, Any]]:
    """Four to six sentences, each with what it is and what it rests on: the idea with its first reason, the next one or two, what goes against it, the figure and
    the price, and what it depends on."""
    price = c.price
    assert price is not None and price.pct is not None and price.least is not None
    told = c.reading.told()[:3]
    out = [_said("idea", _lead(c, sheet, seed, told[0], apart), told[0].ref)]
    out += [_said("reason", _both(o, seed, words.clause(s, seed + i)), s.ref) for i, (o, s) in enumerate(zip((_NEXT, _THIRD), told[1:], strict=False), start=1)]
    danger = next((d for d in dangers if d["code"] != "doubt"), None)  # who is in doubt is told in the last sentence
    if against:
        out.append(_contrary(against, sheet))
    elif danger is not None:
        out.append(_said("against", (f"El riesgo: {_lower(danger, 'es', sheet)}.", f"The risk: {_lower(danger, 'en', sheet)}."), str(danger["ref"])))
    else:
        names = words.layers(_quiet(against, c, light))
        out.append(_said("against", (f"En contra no encontramos nada: miramos {names[0]}.", f"We found nothing against it: we looked at {names[1]}.")))
    who = _who(price)
    houses = ("", "") if price.houses_pct is None else (f", lo mismo que {who[0]}", f", the same as {who[1]}") if price.houses_pct == price.pct else \
        (f" y {who[0]}, {pct(price.houses_pct, True)}", f" and {who[1]} {pct(price.houses_pct, False)}")
    out.append(_said("figure", (
        f"Le damos {pct(price.pct, True)}{houses[0]}; la mejor cuota es {odds(price.odds, True)} y lo justo es {odds(price.least, True)}.",
        f"We give it {pct(price.pct, False)}{houses[1]}; the best price is {odds(price.odds, False)} and the fair one {odds(price.least, False)}."), "P:page"))
    return [*out, _said("depends", _STUDIED, "P:page") if c.outcome == "estudio" else _said("depends", _last(sheet, dangers), "P:lineups")]


_STUDIED: Final[Pair] = (f"Paga más de {odds(cat.HIGHEST, True)}: queda en estudio, para medirlo, y no sale como pick.",
                         f"It pays over {odds(cat.HIGHEST, False)}: it is kept to be studied and measured, and is not given as a pick.")


def _who(price: Price) -> Pair:
    """Whose the other figure is: of the houses together, or of the one that prices it."""
    return ("la casa que lo cotiza", "the house that prices it") if price.houses_in == 1 else ("las casas", "the houses")


def _said(role: str, told: Pair, *refs: str) -> dict[str, Any]:
    return {"role": role, "es": told[0], "en": told[1], "refs": list(refs)}


def _lower(of: Mapping[str, Any], lang: str, sheet: Sheet) -> str:
    """A fact's sentence after a colon: its first letter in lower case, unless it begins with a name - «Los Angeles FC», «Las Palmas», a player's."""
    text, params = _clean(str(of[lang])), of.get("params") or {}
    names = [sheet.home, sheet.away, *(str(v) for v in params.values() if isinstance(v, str)), *(str(p["name"]) for p in params.get("players") or ())]
    return text if any(n and text.startswith(n) for n in names) else text[:1].lower() + text[1:]


def _last(sheet: Sheet, dangers: Sequence[Mapping[str, Any]]) -> Pair:
    """What the pick still depends on: the official line-ups and, until they are out, whoever is in doubt - each one the risks name, not the first alone (IA-645)."""
    if sheet.lineups:
        return words.LINEUPS_IN
    doubts = [str(d["params"]["player"]) for d in dangers if d["code"] == "doubt"][:MOST_LIGHT]
    if not doubts:
        return words.LINEUPS_TO_COME
    one = len(doubts) == 1
    return (words.linked(f"Falta la alineación oficial{'' if one else ','} y {joined(doubts, True)} {'está' if one else 'están'} en duda: cuando salga, lo volvemos a mirar."),
            f"The official line-ups are still to come and {joined(doubts, False)} {'is a doubt' if one else 'are doubts'}: when they are out we look at it again.")


def _gaps(missing: Sequence[str]) -> Pair:
    """What is not known yet, in one sentence."""
    gaps = [words.UNKNOWN[g] for g in missing]
    if not gaps:
        return "Nada de lo que miramos falta a esta hora.", "Nothing we look at is missing at this time."
    return sentence(joined([g[0] for g in gaps], True)), sentence(joined([g[1] for g in gaps], False))


def with_the_lineups(kept: Mapping[str, Any]) -> dict[str, Any]:
    """What a pick keeps, told once it has been looked at with the official line-ups: without the players who were in doubt, nor what their coming could change, nor
    the line-ups among what is not known. What is kept does not change: this is only how it is told from then on."""
    doubts = [n for n in kept["notes"] if n["code"] == "doubt"]
    missing = [g for g in kept["unknown"] if g != "lineups"]

    def now_(a: Mapping[str, Any]) -> dict[str, Any]:
        if a["key"] == "risk":
            return {**a, **{lang: [x for x in a[lang] if x not in {n[lang] for n in doubts}] for lang in ("es", "en")}}
        if a["key"] == "changes":  # the price is what can still move it, and it is told last
            return {**a, **{lang: a[lang][-1:] for lang in ("es", "en")}}
        return {**a, "es": [_gaps(missing)[0]], "en": [_gaps(missing)[1]]} if a["key"] == "unknown" else dict(a)

    return {**kept, "notes": [n for n in kept["notes"] if n["code"] != "doubt"], "unknown": missing, "answers": [now_(a) for a in kept["answers"]]}


def content(c: Choice, sheet: Sheet) -> dict[str, Any]:
    """Everything a pick keeps of why it is one: the data, the ten answers and the justification."""
    price = c.price
    assert price is not None and c.said_as is not None
    seed = sheet.fixture_id
    reasons = [_reason(s, seed) for s in c.reading.told()][:MOST_REASONS]
    apart = told_apart(sheet, c.reading)
    against = [_reason(s, seed) for s in (*sorted(c.reading.speaks_against, key=lambda s: -s.weight)[:MOST_REASONS - len(apart)], *apart)]
    dangers = [_note(n) for n in (*notes(sheet, c.idea), *of_the_market(price, sheet))]
    news = [_told(n, sheet) for n in touching(sheet, c.idea)]
    leans = scorers(sheet, c.idea)
    missing = unknown(sheet, c.idea)
    idea_es, idea_en = named = _named(c, sheet, apart)
    chosen = priced(price, sheet)
    if c.idea.count is not None:
        chosen["central"] = sheet.count(c.idea.count).get("line")  # the line that parts the matches of the competition: what the reasons are set against
    others = [{"role": a.role, **priced(a.price, sheet)} for a in c.alternatives]
    light = _light(c, sheet)
    risk, changes, contrary = _risk(c, dangers), _changes(c, leans, sheet), _against(against, c, light)
    who, says = _who(price), ("dice", "says") if price.houses_in == 1 else ("dicen", "say")
    figure = (sentence(f"{pct(price.pct, True)}{'' if price.houses_pct is None else f', y {who[0]} {says[0]} {pct(price.houses_pct, True)}'}"),
              sentence(f"{pct(price.pct, False)}{'' if price.houses_pct is None else f', and {who[1]} {says[1]} {pct(price.houses_pct, False)}'}"))
    answers: list[Pair | tuple[list[str], list[str]]] = [
        ([f"{sentence(chosen['es'])[:-1]}, a {odds(price.odds, True)} en {price.bookmaker}. {'La cotiza una sola casa' if price.books == 1 else f'La dan {price.books} casas'}.",
          f"Cuota mínima: {odds(price.least, True)}."],
         [f"{sentence(chosen['en'])[:-1]}, at {odds(price.odds, False)} with {price.bookmaker}. {'One house alone prices it' if price.books == 1 else f'{price.books} houses price it'}.",
          f"Least price: {odds(price.least, False)}."]),
        _why_market(c, sheet, c.said_as, named),
        ([str(r["es"]) for r in reasons], [str(r["en"]) for r in reasons]),
        ([_with_level(n, 0) for n in news], [_with_level(n, 1) for n in news]) if news else
        ("No hay noticias confirmadas ni probables que toquen esta idea.", "There is no confirmed or probable news that touches this idea."),
        contrary, figure, risk, changes,
        ("El análisis lleva la hora de los datos del partido, de la cifra y de la cuota.", "The analysis carries the time of the match's data, of the figure and of the price."),
        _gaps(missing)]
    text = justification(c, sheet, against, dangers, seed, light, apart)
    return {
        "v": VERSION, "words": words.VERSION, "idea": {"name": c.idea.name, "key": c.idea.key, "family": c.idea.family, "side": c.idea.side, "apart": c.idea.apart, "es": idea_es, "en": idea_en},
        "pick": chosen, "said_as": c.said_as, "alternatives": others, "reasons": reasons, "against": against, "notes": dangers, "news": news, "leans_on": leans,
        "looked": [x for x in LAYERS if x in c.reading.looked], "layers_for": list(c.reading.layers_for), "layers_against": list(c.reading.layers_against),
        "evidence": c.evidence, "strength": c.strength, "unknown": missing,
        "times": {"data_at": sheet.data_at.isoformat(), "figure_at": None if price.page_at is None else price.page_at.isoformat(), "price_at": price.asked_at.isoformat()},
        "answers": [{"n": i, "key": k, "es": [a[0]] if isinstance(a[0], str) else list(a[0]), "en": [a[1]] if isinstance(a[1], str) else list(a[1])}
                    for i, (k, a) in enumerate(zip(QUESTIONS, answers, strict=True), start=1)],
        "text": text}


# ── every number of the words is one of the data ───────────────────────────────────────────────────────────────────────────────────────

_NUMBER: Final = re.compile(r"\d+(?:[.,]\d+)*")
_ALWAYS: Final = frozenset({"100", "90", "1.30", "3.00"})
"""«de cada 100», «los 90 minutos», the least price a single pick may have and the one it is only studied from."""
DATA: Final = ("pick", "alternatives", "reasons", "against", "notes", "news", "leans_on")


def _numbers(x: Any) -> Iterable[str]:
    """Every way a figure of the data can be read, with a point for the decimals and no thousands."""
    if isinstance(x, bool) or x is None:
        return
    if isinstance(x, int | float):
        value = Decimal(str(x))
        if value == value.to_integral_value():
            yield f"{abs(value):.1f}"  # «1,0 goles por partido»
        yield f"{value.normalize():f}"
        yield f"{abs(value):.2f}"
        yield f"{abs(value).normalize():f}"
    elif isinstance(x, str):
        yield from (_canonical(t) for t in _NUMBER.findall(x))
    elif isinstance(x, Mapping):
        for k, v in x.items():
            if k not in ("es", "en", "who"):  # the words are what is checked, never what they are checked against; and a player's id is no figure
                yield from _numbers(v)
    elif isinstance(x, Sequence):
        for v in x:
            yield from _numbers(v)


def _canonical(token: str) -> str:
    """«1.200» and «1,200» are twelve hundred; «1,95» and «1.95» are one and ninety-five hundredths."""
    head, sep, tail = re.sub(r"[.,](?=\d{3}(?:\D|$))", "", token).replace(",", ".").partition(".")
    return f"{head}{sep}{tail}"


def unbacked(kept: Mapping[str, Any]) -> list[str]:
    """The numbers its words tell and its data does not have; none in a pick that may be given."""
    has = set(_ALWAYS)
    for block in DATA:
        has.update(_numbers(kept.get(block)))
    for f in (f for block in ("reasons", "against", "notes") for f in kept.get(block) or ()):  # an average is told with its decimals (IA-702): 4,33 as 4,3
        has.update(words.averages(str(f["code"]), f["params"], False).values())
    for n in kept.get("news") or ():  # a headline is told as it was written, with the figures it has
        for lang in ("es", "en"):
            has.update(_canonical(t) for t in _NUMBER.findall(str(n.get(lang) or "")))
    if (price := kept.get("pick")) and price.get("page"):
        has |= {str(abs(round((price["odds"] * price["page"] - 1) * 100))), str(fails_in_ten(price["page"])), "10"}
    told = [*(s for a in kept["answers"] for lang in ("es", "en") for s in a[lang]), *(s[lang] for s in kept["text"] for lang in ("es", "en"))]
    return sorted({t for s in told for raw in _NUMBER.findall(s) if (t := _canonical(raw)) not in has})
