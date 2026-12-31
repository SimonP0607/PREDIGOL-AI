"""THE BASIC CHRONICLE OF A MATCH: written by the code from the story's own facts, no model (``basic-narrative-v1``, IA-343).

WHY. The readers' chronicle (``fbi.narrative.job``) is written by a model and kept only when every sentence passes its checks. A match
whose chronicle is refused, comes back malformed or is never tried has none before kick-off (5 to 16 of every 100 matches played, 6 to
10-dic-2026), and its reader gets the figures alone. The owner's master plan asks that no eligible match be left without a useful
pre-match reading, in three levels: this is the third - what the story's facts say, said plainly, when there is no chronicle of the
other two.

WHAT IT IS. One sentence a fact, in Spanish and in English, from a fixed wording for each code of the story (``fbi.api.services.story``):
who plays and in what competition; for each side its last results and its latest match, its record at the venue it plays at today, a
run, who is out and a player's goals in its latest matches; the head-to-head and the latest meeting, told with its host first. Each
side's place in the table and, in the second leg of a tie, what each result is worth are the checker's own sentences, the same ones
the model's chronicle carries (``job.code_told``: IA-351, IA-339). The same sections and the same shape as the model's chronicle, so
the same contract serves it; its content says ``level: basic``.

WHAT IT IS NOT. No news (wording a claim needs a writer), no cause, no forecast, no adjective: a fact with nothing plain to say is left
out. IA-532 (``BRIEF``): a story in which a side lacks its last results has a brief one, which says so; only one with nothing to
check stays with «información insuficiente».

EVERY SENTENCE PASSES THE SAME CHECKS. What is written here is handed to ``job.validate`` like a model's answer: a sentence the checks
refuse is taken out in both languages, never reworded; if a side is left with no sentence, there is no chronicle. So a wording that
ever says what a fact does not is stopped by the same tests that stop the model, and seen in the tests of this module.

``written`` and ``told`` are pure: the same input gives the same chronicle - no database, no clock, no model, no cost.

THE PASS (``sweep``, called by the readers' job at each run while ``FBI_USER_NARRATIVE_BASIC`` is ``shadow`` or ``on``): every match
that kicks off within three days (``AHEAD``, IA-532; one day until then) and has a packet gets the basic chronicle of the story its packet tells, once for each story, as a row of
``ai.user_narratives`` of its own version (``STORED_AS``: the API reads the readers' version and falls back to this one only with the
switch ``on`` and no chronicle of the story - ``fbi.api.services.reading.narrative_for``). A story that cannot be told leaves a refused
row with the reasons, so it is not built again until the story changes. IA-537 (``AGAIN``): a story whose row says something else than
the code writes of it today - its words or its checks changed with a release - is written again, with no call and no cost.
"""

from __future__ import annotations

import re
import time
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import replace
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any, Final

import psycopg
import structlog
from psycopg.rows import dict_row

from fbi.api.services import absence_words, competition_words
from fbi.api.services import reading as reading_service
from fbi.api.services.story import UNKNOWN_CODE, Fact
from fbi.core import spoken
from fbi.narrative import job

log = structlog.get_logger(__name__)

VERSION: Final = "basic-narrative-v1"
STORED_AS: Final = reading_service.BASIC_NARRATIVE_VERSION
"""The ``version`` of its rows in ``ai.user_narratives`` (the column only takes ``user-narrative-vN``): the level written by the code."""
MODEL: Final = "template"
LEVEL: Final = "basic"
SIDES: Final = ("home", "away")
MAX_OUT: Final = 3
"""The most players a sentence of absences names."""
MISREAD: Final = re.compile("[\u00c2-\u00df][\u0080-\u00bf]|[\u00e0-\u00ef][\u0080-\u00bf]{2}")
"""IA-364: a name stored as its UTF-8 bytes read one by one as Latin-1 - every letter outside ASCII turned into two or three others, the
second (and third) in U+0080-U+00BF, often a control character no page shows. 787 of the 224.127 players of ``core.players`` on
13-dic-2026 («M. TufekoviÄ», «J. GarcÃ­a», «B. Ãsmundsdóttir»: Tufeković, García, Ásmundsdóttir), rewritten so at
each pass of the identity ingestion (``fbi.ingestion.identity``); no team, venue or competition. A name read so is not written: the
player is left out, never his name mended - mending bytes is guessing what the provider meant."""

Pair = tuple[str, str, list[str]]
"""A sentence in Spanish, in English, and the references it stands on."""

ONE_MATCH: Final = frozenset({"final", "semi"})
"""The rounds (``job.ROUND_NAMES``) often settled in one match at a ground that is neither side's. The story marks a neutral ground only
when the catalogue knows it (``neutral`` is true or absent, never false), so in these rounds the lead says the two sides meet and not
who hosts - unless the tie has two legs, which are played at each side's ground."""
TIE_WORDS: Final[dict[str, tuple[str, str]]] = {
    "first_leg": ("la ida", "the first leg of"),
    "second_leg": ("la vuelta", "the second leg of"),
}


def _of(es: str) -> str:
    """«de» before a name with its article: «la final» -> «de la final», «el playoff» -> «del playoff»."""
    return f"del {es[3:]}" if es.startswith("el ") else f"de {es}"


OUTCOME: Final[dict[str, tuple[str, str]]] = {"W": ("una victoria", "win"), "D": ("un empate", "draw"), "L": ("una derrota", "defeat")}
HALF_SEASONS: Final = ("Apertura", "Clausura")
"""IA-351 (the first basic chronicles read, 11-dic-2026): «Envigado recibe a Real Cartagena en la final de Primera B» of the round
«Clausura - Final» - the final OF THE CLAUSURA; the season has another (the Apertura's, and the year's). The half-season is told when the
round's label or the match day's stage carries it and the competition's own name does not («Division Profesional - Clausura»)."""


def _n(count: int, one_es: str, many_es: str, one_en: str, many_en: str) -> tuple[str, str]:
    return (f"{count} {one_es if count == 1 else many_es}", f"{count} {one_en if count == 1 else many_en}")


def _joined(parts: Sequence[str], last: str) -> str:
    return parts[0] if len(parts) == 1 else f"{', '.join(parts[:-1])} {last} {parts[-1]}"


def _record(wins: Any, draws: Any, losses: Any) -> tuple[str, str] | None:
    """«3 victorias, 2 empates y 1 derrota»: only what there is - a count of none is not told."""
    if not (isinstance(wins, int) and isinstance(draws, int) and isinstance(losses, int)):
        return None
    if min(wins, draws, losses) < 0 or wins + draws + losses == 0:
        return None
    parts = [_n(c, *words) for c, words in ((wins, ("victoria", "victorias", "win", "wins")), (draws, ("empate", "empates", "draw", "draws")),
                                           (losses, ("derrota", "derrotas", "defeat", "defeats"))) if c]
    return _joined([p[0] for p in parts], "y"), _joined([p[1] for p in parts], "and")


def _intro(inp: job.NarrativeInput, facts: Sequence[Fact]) -> Pair | None:
    """Who plays, in what competition and round, and how the round is settled when the packet's phase knows it (``inp.tie``, IA-344):
    «X recibe a Y en la ida de las semifinales de C.», «X y Y se enfrentan en la final de C, a partido único.» IA-504: a tie the
    competition's rules name is called so: «X recibe a Y en la ida de la final del playoff de ascenso de C.»"""
    f = next((x for x in facts if x.code == "match_intro"), None)
    if f is None:
        return None
    friendly = next((x for x in facts if x.code == "match_kind" and x.params.get("kind") == "friendly"), None)
    if friendly is not None:  # no competition to name («Friendlies») and, often, no host
        return (f"{spoken.both(inp.home, inp.away)} juegan un amistoso.", f"{inp.home} and {inp.away} play a friendly.",
                [f.ref, friendly.ref])
    told = job.round_told(inp.tie)  # IA-504: what the competition's rules say the tie is, when the provider's label does not
    words = None if told is None else told.words
    provider = str(f.params.get("competition") or inp.competition)
    # IA-549: by the name the page gives it, with its country when the name alone is not one competition, and its article: «la Premier
    # League de Egipto», «la Copa de Escocia» (the provider's «FA Cup»), «el EFL Trophy», «La Liga»
    comp, comp_en = competition_words.said(provider, inp.country)
    label = str(f.params.get("round") or f.params.get("stage") or "").split(" - ")[0].strip().lower()
    half = None if words is not None else next((h for h in HALF_SEASONS if h.lower() == label and h.lower() not in job.fold(provider)), None)
    if half is not None:  # «la final del Clausura de la Primera B», "the final of the Primera B Clausura"
        comp, comp_en = f"el {half} {_of(comp)}", f"the {comp_en} {half}"
    named = job.round_called(f.params.get("round"), inp.tie)  # None too when the label cannot be the round's name
    day, kind = f.params.get("match_day"), inp.tie.get("kind")
    two_legs = kind in TIE_WORDS or any(x.code == "first_leg" for x in facts)
    es, en = f"{inp.home} recibe a {inp.away}", f"{inp.home} hosts {inp.away}"
    both = spoken.both(inp.home, inp.away)
    # IA-548: the lead of the voice opens in one of three ways, by the match - the one its story carries (``job._voiced_fact``)
    es, en = {"visitor": (f"{inp.away} visita a {inp.home}", f"{inp.away} visits {inp.home}"),
              "both": (f"{both} se miden", f"{inp.home} and {inp.away} meet")}.get(str(f.params.get("lead_opening")), (es, en))
    if f.params.get("neutral") is True:
        es, en = f"{both} se enfrentan en campo neutral", f"{inp.home} and {inp.away} meet on neutral ground"
    elif not two_legs and (words is None or words.last or not words.title if told is not None else
                           named is not None and job.round_class(f.params.get("round")) in ONE_MATCH):
        es, en = f"{both} se enfrentan", f"{inp.home} and {inp.away} meet"  # whose ground it is, is not said
    leg_es, leg_en = TIE_WORDS.get(str(kind), ("", ""))
    one_es, one_en = (", a partido único", ", a single-match tie") if kind == "single_match" else ("", "")
    if named is not None:
        round_es, round_en = named
        whose_es, whose_en = (f" {_of(comp)}", f" of {comp_en}") if words is None or words.of else ("", "")
        return (f"{es} en {leg_es + ' ' + _of(round_es) if leg_es else round_es}{whose_es}{one_es}.",
                f"{en} in {leg_en + ' ' if leg_en else ''}{round_en}{whose_en}{one_en}.", [f.ref])
    if isinstance(day, int) and not isinstance(day, bool) and day > 0:
        return f"{es} en la jornada {day} {_of(comp)}.", f"{en} on matchday {day} of {comp_en}.", [f.ref]
    if leg_es:
        return f"{es} en {leg_es} de una eliminatoria {_of(comp)}.", f"{en} in {leg_en} a tie of {comp_en}.", [f.ref]
    return f"{es} en {comp}{one_es}.", f"{en} in {comp_en}{one_en}.", [f.ref]


def _first_leg(inp: job.NarrativeInput, facts: Sequence[Fact]) -> Pair | None:
    """The first leg of a tie, as it stood that day: played at today's away side's ground, its host first."""
    f = next((x for x in facts if x.code == "first_leg"), None)
    if f is None:
        return None
    hg, ag = f.params.get("home_goals"), f.params.get("away_goals")
    if not isinstance(hg, int) or not isinstance(ag, int):
        return None
    if hg == ag:
        return (f"La ida, en el campo de {inp.away}, terminó en empate {hg}-{ag}.",
                f"The first leg, at the ground of {inp.away}, ended in a {hg}-{ag} draw.", [f.ref])
    winner = inp.home if hg > ag else inp.away
    return (f"La ida, en el campo de {inp.away}, la ganó {winner} {max(hg, ag)}-{min(hg, ag)}.",
            f"The first leg, at the ground of {inp.away}, was won {max(hg, ag)}-{min(hg, ag)} by {winner}.", [f.ref])


def _form(team: str, facts: Sequence[Fact]) -> Pair | None:
    f = next((x for x in facts if x.code == "form"), None)
    if f is None or not isinstance(f.params.get("n"), int) or f.params["n"] < 2:
        return None
    record = _record(f.params.get("wins"), f.params.get("draws"), f.params.get("losses"))
    if record is None:
        return None
    n = f.params["n"]
    return f"{team} suma {record[0]} en sus últimos {n} partidos.", f"{team} has {record[1]} in its last {n} matches.", [f.ref]


def _latest(facts: Sequence[Fact]) -> Pair | None:
    f = next((x for x in facts if x.code == "result" and x.params.get("order") == 1), None)
    if f is None:
        return None
    p = f.params
    gf, ga, outcome, venue = p.get("goals_for"), p.get("goals_against"), OUTCOME.get(str(p.get("outcome"))), p.get("venue")
    if not isinstance(gf, int) or not isinstance(ga, int) or outcome is None or not p.get("opponent") or venue not in ("home", "away"):
        return None
    if (gf > ga, gf == ga, gf < ga) != (p["outcome"] == "W", p["outcome"] == "D", p["outcome"] == "L"):
        return None  # a score and an outcome that do not agree (a provider's quirk): not told
    where = ("en casa", "at home") if venue == "home" else ("como visitante", "away")
    late = p.get("after_extra_time") is True
    if p.get("shootout") in ("won", "lost"):  # IA-529: who won the shoot-out, with the match
        won, kicks = p["shootout"] == "won", f"{p.get('shootout_for')}-{p.get('shootout_against')}"
        return (f"Su último partido, {gf}-{ga} {where[0]} ante {p['opponent']}{' tras la prórroga' if late else ''}, lo "
                f"{'ganó' if won else 'perdió'} en los penaltis ({kicks}).",
                f"Its latest match, {gf}-{ga} {where[1]} against {p['opponent']}{' after extra time' if late else ''}, was "
                f"{'won' if won else 'lost'} on penalties ({kicks}).", [f.ref])
    return (f"Su último partido fue {outcome[0]} {gf}-{ga} {where[0]} ante {p['opponent']}{', tras la prórroga' if late else ''}.",
            f"Its latest match was a {gf}-{ga} {outcome[1]} {where[1]} against {p['opponent']}{', after extra time' if late else ''}.", [f.ref])


def _venue(team: str, side: str, facts: Sequence[Fact]) -> Pair | None:
    f = next((x for x in facts if x.code == "venue_record"), None)
    if f is None or not isinstance(f.params.get("n"), int) or f.params["n"] < 2:
        return None
    record = _record(f.params.get("wins"), f.params.get("draws"), f.params.get("losses"))
    if record is None:
        return None
    n = f.params["n"]
    # IA-426: a record at a ground is the side's LAST matches there (its matches at that ground among its last ten), never all of them:
    # «En casa, Ajax tiene 6 victorias en 6 partidos» read as every home match of the season (IA-386 refuses it in a model's chronicle)
    if side == "home":
        return (f"En sus últimos {n} partidos en casa, {team} tiene {record[0]}.", f"In its last {n} home matches, {team} has {record[1]}.",
                [f.ref])
    return (f"En sus últimos {n} partidos como visitante, {team} tiene {record[0]}.",
            f"In its last {n} away matches, {team} has {record[1]}.", [f.ref])


def _run(team: str, facts: Sequence[Fact]) -> Pair | None:
    for code, es, en in (("streak_unbeaten", "sin perder", "unbeaten in"), ("streak_winless", "sin ganar", "without a win in")):
        f = next((x for x in facts if x.code == code), None)
        if f is not None and isinstance(f.params.get("n"), int) and f.params["n"] >= 3:
            n = f.params["n"]
            return f"{team} lleva {n} partidos {es}.", f"{team} is {en} {n} matches.", [f.ref]
    return None


def misread(name: str) -> bool:
    """IA-364: whether a name reads as UTF-8 taken for Latin-1 (``MISREAD``). Pure."""
    return MISREAD.search(name) is not None


def _absent(facts: Sequence[Fact]) -> list[Fact]:
    """The players of a side the provider gives as out (a doubt is a risk, and a risk is the model's to tell), the one whose goals the story tells first,
    then the heaviest, ``MAX_OUT`` at most."""
    absent = [f for f in facts if f.code == "absence" and f.params.get("status") == "out" and f.params.get("player")
              and not misread(str(f.params["player"]))]  # IA-364
    scorer = _scoring(facts)
    absent.sort(key=lambda f: (scorer is None or not _same_player(f, scorer), f.params.get("key") is not True))
    return absent[:MAX_OUT]


def _same_player(a: Fact, b: Fact) -> bool:
    return job.fold(str(a.params.get("player") or "")).strip() == job.fold(str(b.params.get("player") or "")).strip()


def _scoring(facts: Sequence[Fact], least: int = 2) -> Fact | None:
    """The fact of a player's goals in the side's latest matches, when it is worth telling: two goals at least."""
    f = next((x for x in facts if x.code == "top_scorer"), None)
    if f is None or not f.params.get("player") or not isinstance(f.params.get("goals"), int) or f.params["goals"] < least:
        return None
    return None if misread(str(f.params["player"])) or job.scorer_said(f.params) is None else f  # IA-364


def _missed(facts: Sequence[Fact], chosen: Sequence[Fact], least: int = 2) -> Fact | None:
    """IA-589 (UX, 24-dic-2026: «No cuenta con O. McBurnie (por una lesión de pierna)… O. McBurnie ha marcado 7 goles en 8 partidos recientes»): the goals
    of a player who is OUT. They are told where he is told, and never in a sentence of their own, which reads as if he played."""
    scorer = _scoring(facts, least)
    return scorer if scorer is not None and any(_same_player(f, scorer) for f in chosen) else None


def _out(team: str, facts: Sequence[Fact]) -> Pair | None:
    """Who is out, by name."""
    chosen = _absent(facts)
    if not chosen:
        return None
    names, refs = [str(f.params["player"]) for f in chosen], [f.ref for f in chosen]
    names_en = list(names)
    if (scorer := _missed(facts, chosen)) is not None and (said := job.scorer_said(scorer.params)) is not None:
        names[0], names_en[0], refs = f"{names[0]} ({said[0]})", f"{names_en[0]} ({said[1]})", [*refs, scorer.ref]
    return f"{team} no cuenta con {_joined(names, 'ni con')}.", f"{team} is without {_joined(names_en, 'and')}.", refs


def _scorer(facts: Sequence[Fact], *, verbs: tuple[str, str] = ("lleva", "has"), least: int = 2) -> Pair | None:
    """IA-349: a player's goals in the side's latest matches, in the checker's own words (``job.scorer_said``) - never «su máximo
    goleador», which no fact tells. Two goals at least: one goal in ten matches is not worth a sentence. IA-589: not of a player who is out."""
    f = _scoring(facts, least)
    said = None if f is None else job.scorer_said(f.params)
    if f is None or said is None or _missed(facts, _absent(facts), least) is not None:
        return None
    return f"{f.params['player']} {verbs[0]} {said[0]}.", f"{f.params['player']} {verbs[1]} {said[1]}.", [f.ref]


def _h2h(facts: Sequence[Fact]) -> Pair | None:
    f = next((x for x in facts if x.code == "h2h"), None)
    if f is None:
        return None
    p = f.params
    n, hw, d, aw = p.get("n"), p.get("home_wins"), p.get("draws"), p.get("away_wins")
    if not (isinstance(n, int) and isinstance(hw, int) and isinstance(d, int) and isinstance(aw, int)):
        return None
    if n < 2 or hw + d + aw != n or not p.get("home") or not p.get("away"):
        return None
    es = [x for x in (_n(hw, f"victoria de {p['home']}", f"victorias de {p['home']}", "", "")[0] if hw else None,
                      _n(d, "empate", "empates", "", "")[0] if d else None,
                      _n(aw, f"victoria de {p['away']}", f"victorias de {p['away']}", "", "")[0] if aw else None) if x]
    en = [x for x in (_n(hw, "", "", f"win for {p['home']}", f"wins for {p['home']}")[1] if hw else None,
                      _n(d, "", "", "draw", "draws")[1] if d else None,
                      _n(aw, "", "", f"win for {p['away']}", f"wins for {p['away']}")[1] if aw else None) if x]
    return (f"En sus últimos {n} enfrentamientos hubo {_joined(es, 'y')}.", f"Their last {n} meetings brought {_joined(en, 'and')}.",
            [f.ref])


def _meeting(inp: job.NarrativeInput, facts: Sequence[Fact], *, alone: bool = False) -> Pair | None:
    """The latest meeting, with the side that hosted it first: who won it and where, or a draw. ``alone`` (IA-351): no sentence of the
    head-to-head stands before it - «El más reciente» would be the most recent of nothing, so it is «Su último enfrentamiento»."""
    f = next((x for x in facts if x.code == "h2h_meeting" and x.ref.endswith(".1")), None)
    if f is None:
        return None
    p = f.params
    gh, ga, months, was = p.get("goals_home"), p.get("goals_away"), p.get("months_ago"), p.get("home_was")
    if not isinstance(gh, int) or not isinstance(ga, int) or not isinstance(months, int) or months < 0:
        return None
    if (gh > ga, gh == ga, gh < ga) != (p.get("winner") == "home", p.get("winner") == "draw", p.get("winner") == "away"):
        return None
    host = {"home": inp.home, "away": inp.away}.get(str(was))
    when_es, when_en = (f"hace {months} meses", f"{months} months ago") if months != 1 else ("hace 1 mes", "1 month ago")
    at_es, at_en = (f" en el campo de {host}", f" at the ground of {host}") if host else ("", "")
    it_es, it_en = ("Su último enfrentamiento", "Their latest meeting") if alone else ("El más reciente", "The latest")
    late_es, late_en = (" tras la prórroga", " after extra time") if p.get("after_extra_time") is True else ("", "")  # IA-529
    if p.get("shootout") in SIDES:
        by, kicks = {"home": inp.home, "away": inp.away}[p["shootout"]], [p.get("shootout_home"), p.get("shootout_away")]
        a, b = kicks if p["shootout"] == "home" else kicks[::-1]
        score = f"{ga}-{gh}" if was == "away" else f"{gh}-{ga}"  # the goals of its host first (IA-342)
        return (f"{it_es}, {when_es}{at_es}, terminó {score}{late_es} y lo ganó {by} en los penaltis ({a}-{b}).",
                f"{it_en}, {when_en}{at_en}, ended {score}{late_en} and {by} won it on penalties ({a}-{b}).", [f.ref])
    if gh == ga:
        return (f"{it_es}, {when_es}{at_es}, terminó en empate {gh}-{ga}{late_es}.",
                f"{it_en}, {when_en}{at_en}, ended in a {gh}-{ga} draw{late_en}.", [f.ref])
    winner = inp.home if gh > ga else inp.away
    return (f"{it_es}, {when_es}{at_es}, lo ganó {winner} {max(gh, ga)}-{min(gh, ga)}{late_es}.",
            f"{it_en}, {when_en}{at_en}, was won {max(gh, ga)}-{min(gh, ga)} by {winner}{late_en}.", [f.ref])


VOICE: Final = "IA-548"
"""IA-548 (the owner's fourth axis, «redacción más humana, futbolística y atractiva», 23-dic-2026; step 3 of ``job.VOICE``, IA-540): THE
CODE'S OWN CHRONICLE IN THE WORDS FOOTBALL IS TOLD WITH. The basic chronicle told a side as a list, every sentence on its own and most
of them opened with the side's name (Tottenham - Bournemouth, read on 24-dic-2026): «Tottenham suma 2 victorias, 2 empates y 2
derrotas en sus últimos 6 partidos. Su último partido fue una derrota 1-2 como visitante ante Liverpool. En sus últimos 5 partidos en
casa, Tottenham tiene 3 victorias y 2 empates. Tottenham lleva 4 partidos sin ganar. Tottenham no cuenta con Savio, T. Adarabioyo ni
con M. Mudryk.» It is what a reader is shown from three days before kick-off (``AHEAD``) until the model writes its own, in the last
26 hours, and of every match the model does not write.

While ``FBI_NARRATIVE_VOICE`` is on (``reading_service.voice_mode``: the model's chronicle and the code's change together, so a reader
is not shown one match told one way and the next the other) a side's paragraph is told as an analyst opens a match:

* THE LATEST RESULT FIRST, with a verb of football and the run it belongs to: «Tottenham viene de caer 1-2 ante Liverpool como
  visitante y lleva 4 partidos sin ganar.» - «vencer a», «empatar con», «caer ante», and «golear a» only by ``job.ROUT_BY`` goals or
  more, as the voice's own check asks of a model (``job.voice_check``). The run goes with the result only when the two agree (a run
  without a win is not told beside a win); else it ends the count of the last matches.
* THE COUNT OF ITS LAST MATCHES WITH ITS GOALS, in one sentence: «Suma 2 empates y 4 derrotas en sus últimos 6 partidos, con 6 goles
  a favor y 14 en contra.» - the totals the model's voice is sent (``job._voiced_fact``): only when both are whole numbers.
* THE SIDE NAMED ONCE: the sentence that opens the paragraph names it and the others lean on it (``Voiced``: each sentence is written
  both ways, so a paragraph whose first sentence the checks refuse still opens with the side's name).
* WHO IS OUT, WITH THE CAUSE THE PAGE SHOWS (``absence_words.said``, IA-543): «No cuenta con C. Chambers, baja por una tendinitis
  rotuliana.», «…con Savio (por una lesión muscular), T. Adarabioyo (por una lesión de gemelo) ni M. Mudryk (por una lesión de
  gemelo).» Never a cause the provider does not give, never its English.
* A PLAYER'S GOALS as the model tells them, from three (``SCORER_LEAST``): «J. Maddison ha marcado 4 goles en 7 partidos recientes.»
* TWO WAYS OF SAYING A COUNT, by the match and the side, so that the two paragraphs of a chronicle are not the same sentences with
  other figures: «Suma…» or «Su balance en los últimos 6 partidos es de…»; «En sus últimos 5 partidos en casa tiene…» or «En casa,
  sus últimos 5 partidos dejan…».
* THE LEAD opens in one of three ways, by the match (``job._VOICE_OPENINGS``): «X recibe a Y», «Y visita a X», «X y Y se miden».
* What a side creates and allows, which the voice tells in plain words (``job.chances_told``), ends its paragraph here too.

Nothing is told that the story does not give: the same facts, the same references and every check of the readers' chronicle, with the
voice's own. Off, the chronicle is the one of before. Measured read-only with this code on the 177 matches of the next 72 hours
(24-dic-2026): the 177 chronicles stand both ways, no sentence is refused, and each of the 354 paragraphs names its side once."""
SCORER_LEAST: Final = 3
"""The goals from which the voice tells a player's: with the paragraph told in fewer sentences his sentence fits in almost every one,
and «ha marcado 2 goles en 10 partidos recientes» says nothing of a side (read in the dry run of 24-dic-2026)."""
Voiced = tuple[Pair, Pair]
"""A sentence of a side's paragraph in the voice: as it OPENS the paragraph, with the side's name, and as it FOLLOWS another."""
_RESULT_TOLD: Final[dict[str, tuple[str, str, str, str]]] = {
    "W": ("vencer", "a", "win", "over"), "D": ("empatar", "con", "draw", "with"), "L": ("caer", "ante", "defeat", "to")}
"""A result as the voice tells it: the verb and its preposition in Spanish, the noun and its preposition in English."""
_RUNS: Final = (("streak_unbeaten", "sin perder", "unbeaten in", "L"), ("streak_winless", "sin ganar", "without a win in", "W"))
"""A side's run: its fact, its words, and the outcome of a latest match it cannot be told beside."""


def _voiced(team: str, es: str, en: str, refs: list[str]) -> Voiced:
    """A sentence whose subject is the side, both ways: «Tottenham suma…» and «Suma…», "Tottenham has…" and "It has…"."""
    return (f"{team} {es}", f"{team} {en}", refs), (f"{es[0].upper()}{es[1:]}", f"It {en}", refs)


def _run_voice(facts: Sequence[Fact]) -> tuple[str, str, str, str] | None:
    """A side's run of three matches or more: its clause in each language, its reference, and the outcome it does not go with."""
    for code, es, en, never in _RUNS:
        f = next((x for x in facts if x.code == code), None)
        if f is not None and isinstance(f.params.get("n"), int) and f.params["n"] >= 3:
            return f"lleva {f.params['n']} partidos {es}", f"is {en} {f.params['n']} matches", f.ref, never
    return None


def _latest_voice(team: str, facts: Sequence[Fact]) -> tuple[Voiced, bool] | None:
    """The latest result with a verb of football, and whether the side's run is told with it: «X viene de vencer 2-1 a Y en casa
    y lleva 6 partidos sin perder.» A match settled on penalties is told as that (IA-529): «X ganó en los penaltis (4-3) su último
    partido, un 1-1 como visitante ante Y tras la prórroga.»"""
    f = next((x for x in facts if x.code == "result" and x.params.get("order") == 1), None)
    if f is None:
        return None
    p = f.params
    gf, ga, words, venue = p.get("goals_for"), p.get("goals_against"), _RESULT_TOLD.get(str(p.get("outcome"))), p.get("venue")
    if not isinstance(gf, int) or not isinstance(ga, int) or words is None or not p.get("opponent") or venue not in ("home", "away"):
        return None
    if (gf > ga, gf == ga, gf < ga) != (p["outcome"] == "W", p["outcome"] == "D", p["outcome"] == "L"):
        return None  # a score and an outcome that do not agree (a provider's quirk): not told
    where = ("en casa", "at home") if venue == "home" else ("como visitante", "away")
    late = p.get("after_extra_time") is True
    if p.get("shootout") in ("won", "lost"):
        won, kicks = p["shootout"] == "won", f"{p.get('shootout_for')}-{p.get('shootout_against')}"
        return _voiced(team, f"{'ganó' if won else 'perdió'} en los penaltis ({kicks}) su último partido, un {gf}-{ga} {where[0]} ante "
                             f"{p['opponent']}{' tras la prórroga' if late else ''}.",
                       f"{'won' if won else 'lost'} its latest match on penalties ({kicks}), a {gf}-{ga} {where[1]} against "
                       f"{p['opponent']}{' after extra time' if late else ''}.", [f.ref]), False
    verb, prep, noun, to = words
    verb, prep = ("golear", "a") if gf - ga >= job.ROUT_BY else (verb, prep)
    es = f"viene de {verb} {gf}-{ga} {prep} {p['opponent']} {where[0]}{', tras la prórroga' if late else ''}"
    en = f"comes off a {gf}-{ga} {noun} {to} {p['opponent']} {where[1]}{', after extra time' if late else ''}"
    run = _run_voice(facts)
    if run is None or run[3] == p["outcome"]:
        return _voiced(team, f"{es}.", f"{en}.", [f.ref]), False
    comma = "," if late else ""
    return _voiced(team, f"{es}{comma} y {run[0]}.", f"{en}{comma} and {run[1]}.", [f.ref, run[2]]), True


def _goals_voice(f: Fact) -> tuple[str, str]:
    """The goals of a side's last matches as the totals the voice is sent (``job._voiced_fact``), or nothing."""
    scored, conceded = f.params.get("goals_scored"), f.params.get("goals_conceded")
    if isinstance(scored, bool) or isinstance(conceded, bool) or not isinstance(scored, int) or not isinstance(conceded, int):
        return "", ""
    if scored < 1 or conceded < 1:
        return "", ""  # «sin goles a favor» is a sentence of its own, and no check reads it yet: a count of none is not told
    return (f", con {scored} {'gol' if scored == 1 else 'goles'} a favor y {conceded} en contra",
            f", with {scored} {'goal' if scored == 1 else 'goals'} scored and {conceded} conceded")


def _form_voice(team: str, facts: Sequence[Fact], *, run: bool, turn: int = 0) -> Voiced | None:
    """The count of a side's last matches with their goals - and its run, when the latest result did not carry it (``run``). Said in
    one of two ways, by the match and the side (``turn``): «Suma…» or «Su balance en los últimos N partidos es de…»."""
    f = next((x for x in facts if x.code == "form"), None)
    record = None if f is None or not isinstance(f.params.get("n"), int) or f.params["n"] < 2 else _record(
        f.params.get("wins"), f.params.get("draws"), f.params.get("losses"))
    streak = _run_voice(facts) if run else None
    if f is None or record is None:
        return None if streak is None else _voiced(team, f"{streak[0]}.", f"{streak[1]}.", [streak[2]])
    goals = _goals_voice(f)
    es = f"suma {record[0]} en sus últimos {f.params['n']} partidos{goals[0]}"
    en = f"has {record[1]} in its last {f.params['n']} matches{goals[1]}"
    if streak is None and turn % 2:
        n = f.params["n"]
        return ((f"El balance de {team} en sus últimos {n} partidos es de {record[0]}{goals[0]}.",
                 f"The record of {team} in its last {n} matches is {record[1]}{goals[1]}.", [f.ref]),
                (f"Su balance en los últimos {n} partidos es de {record[0]}{goals[0]}.",
                 f"Its record in its last {n} matches is {record[1]}{goals[1]}.", [f.ref]))
    if streak is None:
        return _voiced(team, f"{es}.", f"{en}.", [f.ref])
    comma = "," if goals[0] else ""
    return _voiced(team, f"{es}{comma} y {streak[0]}.", f"{en}{comma} and {streak[1]}.", [f.ref, streak[2]])


def _venue_voice(team: str, side: str, facts: Sequence[Fact], *, turn: int = 0) -> Voiced | None:
    """IA-426: a record at a ground is the side's LAST matches there, never all of them. In the words of ``_venue``, or - by the
    match and the side (``turn``) - «En casa, sus últimos N partidos dejan…»."""
    told = _venue(team, side, facts)
    if told is None:
        return None
    if turn // 2 % 2 == 0:
        return told, (told[0].replace(f", {team} tiene ", " tiene ", 1), told[1].replace(f", {team} has ", " it has ", 1), told[2])
    f = next(x for x in facts if x.code == "venue_record")
    record = _record(f.params.get("wins"), f.params.get("draws"), f.params.get("losses"))
    assert record is not None
    n, where = f.params["n"], ("En casa", "At home") if side == "home" else ("Como visitante", "Away")
    return ((f"{where[0]}, los últimos {n} partidos de {team} dejan {record[0]}.",
             f"{where[1]}, the last {n} matches of {team} have brought {record[1]}.", [f.ref]),
            (f"{where[0]}, sus últimos {n} partidos dejan {record[0]}.", f"{where[1]}, its last {n} matches have brought {record[1]}.", [f.ref]))


def _out_voice(team: str, facts: Sequence[Fact]) -> Voiced | None:
    """Who is out, by name and with the cause the page shows (``absence_words.said``): one player - «…no cuenta con C. Chambers, baja
    por una tendinitis rotuliana.»; several - «…con J. Sanchez (por una lesión de tobillo) ni A. Toth (por una lesión muscular).» A
    reason that names no cause, or that is not read, leaves the name alone. Only players the provider gives as out, the heaviest
    first, ``MAX_OUT`` at most."""
    chosen = _absent(facts)
    if not chosen:
        return None
    causes = [absence_words.said(f.params.get("reason")) for f in chosen]
    names = [str(f.params["player"]) for f in chosen]
    refs = [f.ref for f in chosen]
    scorer = _missed(facts, chosen, SCORER_LEAST)
    said = None if scorer is None else job.scorer_said(scorer.params)
    if scorer is not None and said is not None:  # IA-589: «A Leeds le falta O. McBurnie, que ha marcado 7 goles en 8 partidos recientes, baja por…»
        refs = [*refs, scorer.ref]
        if len(chosen) == 1:
            one_es = f"e falta {names[0]}, que ha marcado {said[0]}{'' if causes[0] is None else f', baja {causes[0][0]}'}."
            one_en = f"without {names[0]}, who has scored {said[1]}{'' if causes[0] is None else f', out {causes[0][1]}'}."
            return (f"A {team} l{one_es}", f"{team} is {one_en}", refs), (f"L{one_es}", f"It is {one_en}", refs)
        goals_es, goals_en = f"{said[0]}; ", f"{said[1]}; "
        es_all = [f"{name} ({goals_es if i == 0 else ''}{cause[0]})" if cause is not None else f"{name} ({said[0]})" if i == 0 else name
                  for i, (name, cause) in enumerate(zip(names, causes, strict=True))]
        en_all = [f"{name} ({goals_en if i == 0 else ''}{cause[1]})" if cause is not None else f"{name} ({said[1]})" if i == 0 else name
                  for i, (name, cause) in enumerate(zip(names, causes, strict=True))]
        return _voiced(team, f"no cuenta con {_joined(es_all, 'ni')}.", f"is without {_joined(en_all, 'and')}.", refs)
    if len(chosen) == 1:
        cause = causes[0]
        return _voiced(team, f"no cuenta con {names[0]}{'' if cause is None else f', baja {cause[0]}'}.",
                       f"is without {names[0]}{'' if cause is None else f', out {cause[1]}'}.", refs)
    es = [name if cause is None else f"{name} ({cause[0]})" for name, cause in zip(names, causes, strict=True)]
    en = [name if cause is None else f"{name} ({cause[1]})" for name, cause in zip(names, causes, strict=True)]
    return _voiced(team, f"no cuenta con {_joined(es, 'ni')}.", f"is without {_joined(en, 'and')}.", refs)


def _scorer_voice(facts: Sequence[Fact]) -> Voiced | None:
    """IA-349: a player's goals in the side's latest matches, as the model's chronicle tells them: «J. Maddison ha marcado 4 goles
    en 7 partidos recientes.» - from ``SCORER_LEAST`` goals."""
    told = _scorer(facts, verbs=("ha marcado", "has scored"), least=SCORER_LEAST)
    return None if told is None else (told, told)


def _side_voice(team: str, side: str, facts: Sequence[Fact], turn: int = 0) -> list[Voiced]:
    """A side's paragraph in the voice (``VOICE``), in the order it is told. ``turn`` picks between two ways of saying its counts, so
    that the two paragraphs of a chronicle are not the same sentences with other figures."""
    latest = _latest_voice(team, facts)
    told = [None if latest is None else latest[0], _form_voice(team, facts, run=latest is None or not latest[1], turn=turn),
            _venue_voice(team, side, facts, turn=turn), _out_voice(team, facts), _scorer_voice(facts)]
    return [x for x in told if x is not None]


def _opened(told: Sequence[Voiced]) -> list[Pair]:
    """A paragraph of the voice as it is read: its first sentence names the side, the others lean on it."""
    return [both[0] if i == 0 else both[1] for i, both in enumerate(told)]


def voiced(inp: job.NarrativeInput) -> dict[str, list[Voiced]]:
    """IA-548: each side's paragraph in the voice, every sentence both ways. ``inp`` is the story as the voice tells it
    (``job.voiced``): the goals of a side's last matches are its totals."""
    team = {"home": inp.home, "away": inp.away}
    return {side: _side_voice(team[side], side, [f for f in inp.facts if f.params.get("side") == side], inp.fixture_id + i)
            for i, side in enumerate(SIDES)}


def written(inp: job.NarrativeInput, *, voice: bool | None = None) -> dict[str, list[Pair]]:
    """Every sentence the facts give, by section and in the order they are told; nothing is checked yet. The table is not written
    here: the checker adds each side's place in it to the lead (``job.table_told``, IA-351). IA-548: in the voice (``VOICE``) while
    its switch is on - ``voice``: None, as the switch says."""
    on = reading_service.voice_mode() == "on" if voice is None else voice
    if on and not inp.voice:
        inp = job.voiced(inp)  # the story as the voice tells it: the goals of a side's last matches as totals, how its lead opens
    by_side = {side: [f for f in inp.facts if f.params.get("side") == side] for side in SIDES}
    team = {"home": inp.home, "away": inp.away}
    out: dict[str, list[Pair]] = {"summary": [], "home": [], "away": [], "h2h": []}
    writers: Sequence[Callable[[str], Pair | None]] = (
        lambda side: _form(team[side], by_side[side]),
        lambda side: _latest(by_side[side]),
        lambda side: _venue(team[side], side, by_side[side]),
        lambda side: _run(team[side], by_side[side]),
        lambda side: _out(team[side], by_side[side]),
        lambda side: _scorer(by_side[side]),
    )
    out["summary"] = [pair for pair in (_intro(inp, inp.facts), _first_leg(inp, inp.facts)) if pair is not None]
    told = voiced(inp) if on else {}
    for side in SIDES:
        out[side] = _opened(told[side]) if on else [pair for write in writers if (pair := write(side)) is not None]
    record = _h2h(inp.facts)
    out["h2h"] = [pair for pair in (record, _meeting(inp, inp.facts, alone=record is None)) if pair is not None]
    return out


BRIEF: Final = "IA-532"
"""IA-532 (the owner's third axis, 23-dic-2026: «Nivel C… qué información falta, qué no puede concluirse con fiabilidad», and «si ni siquiera
existen los datos mínimos, entrega un estado explícito de información insuficiente y registra el motivo»). A match in which a side has fewer
than two results in the competitions PrediGol follows had no chronicle of any level: 16 of the 615 matches of 16 to 23-dic-2026, most of them
club friendlies and the early rounds of continental cups. Now such a story has a BRIEF chronicle when something of it can be checked
(``fbi.api.services.story.BRIEF_PROOF``): what the match is, what is known of each side, and - in the code's own words, at the end of that
side's paragraph - that its last results are not known and what cannot be said for it. A story with nothing to check keeps the state of
«información insuficiente», and its reason is stored (``sweep``)."""
UNKNOWN: Final[dict[bool, tuple[str, str]]] = {
    False: ("PrediGol no tiene resultados recientes de {team} en las competiciones que sigue: no puede decirse cómo llega.",
            "PrediGol has no recent results of {team} in the competitions it follows: how it arrives cannot be told."),
    True: ("Es el único resultado reciente de {team} que tiene PrediGol: no alcanza para decir cómo llega.",
           "It is the only recent result of {team} that PrediGol has: not enough to tell how it arrives."),
}
"""What is said of a side whose last results are missing, by whether one of them is known."""


def unknown(inp: job.NarrativeInput) -> dict[str, dict[str, dict[str, Any]]]:
    """IA-532: {side: {lang: sentence}} for each side whose last results are not known - the code's own sentences (``job.BY_CODE``)."""
    out: dict[str, dict[str, dict[str, Any]]] = {}
    counted = {f.params.get("side") for f in inp.facts if f.code == "form" and isinstance(n := f.params.get("n"), int) and n >= 2}
    for f in inp.facts:  # a side whose form the packet counted is told by it: nothing is said to be missing
        if f.code == UNKNOWN_CODE and f.params.get("side") in SIDES and f.params.get("team") and f.params["side"] not in counted:
            es, en = UNKNOWN[f.params.get("known") == 1]
            out[str(f.params["side"])] = {lang: {"text": text.format(team=f.params["team"]), "refs": [f.ref], "by": job.BY_CODE}
                                          for lang, text in (("es", es), ("en", en))}
    return out


def _with_unknown(content: dict[str, Any], missing: Mapping[str, Mapping[str, Mapping[str, Any]]]) -> None:
    """The sentences of what is not known, at the end of each side's paragraph - a paragraph of its own when nothing else is known of it."""
    for lang in ("es", "en"):
        by_key = {sec["key"]: sec for sec in content[lang]}
        for side, said in missing.items():
            by_key.setdefault(side, {"key": side, "sentences": []})["sentences"].append(dict(said[lang]))
        # in the order of a chronicle's paragraphs - the ones the code adds whole included (IA-535: the markets to watch, before the risks)
        content[lang] = [by_key[k] for k in job.PARAGRAPHS if k in by_key]


def _stop(text: str) -> str:
    """IA-548: one full stop at the end - a name that ends in one («…ante Manisa F.K.») is not followed by another."""
    return text[:-1] if text.endswith("..") and not text.endswith("...") else text


def _answer(pairs: Mapping[str, Sequence[Pair]], sections: Sequence[str]) -> job.NarrativeOut:
    def language(lang: str) -> dict[str, list[dict[str, Any]]]:
        return {s: [{"text": job.tidy(_stop(p[0] if lang == "es" else p[1]), lang), "refs": list(p[2])} for p in pairs.get(s, ())]
                if s in sections else [] for s in job.SECTIONS}
    return job.NarrativeOut.model_validate({"es": language("es"), "en": language("en"), "news": []})


def told(inp: job.NarrativeInput) -> job.Verdict:
    """The basic chronicle of the story, checked as a model's answer is: ``content`` when it stands (with ``level: basic``), None with
    the reasons when it cannot be told. Sections it has nothing for are not part of it (the head-to-head of two sides that never met;
    the risks, which are news); a side with no sentence, or no lead, leaves no chronicle."""
    voice = reading_service.voice_mode() == "on"
    story = job.voiced(inp) if voice else inp  # IA-548: the story as the voice tells it - the goals of a side's last matches, its lead
    pairs = {s: list(v) for s, v in written(story, voice=voice).items()}
    sides = voiced(story) if voice else {}
    missing = unknown(inp)  # IA-532: of a thin story, the sides whose results are not known - their paragraph may be the code's alone
    limits = {s: inp.caps[s] for s in ("summary", "home", "away", "h2h") if s in inp.caps and (pairs.get(s) or s not in ("h2h", *missing))}
    basic = replace(story, caps=limits, asked=None, news=(), translate=False, version=STORED_AS)
    for s in limits:
        pairs[s] = pairs.get(s, [])[:limits[s]]
    sides = {s: told[:limits[s]] for s, told in sides.items() if s in limits}
    refused: list[job.Problem] = []
    for _ in range(4):  # a sentence the checks refuse goes, in both languages; what is left is checked again
        verdict = job.validate(_answer(pairs, tuple(limits)), basic, sections=tuple(limits), extra=job.voice_check if voice else None)
        if verdict.ok:
            assert verdict.content is not None
            verdict.content["level"] = LEVEL
            verdict.content["basic"] = ({"v": VERSION} | ({"brief": True} if any(f.code == UNKNOWN_CODE for f in inp.facts) else {})
                                        | ({"voice": VOICE} if voice else {}))
            _with_unknown(verdict.content, missing)
            return job.Verdict(verdict.content, [], [], refused)
        gone = {(m.group("section"), int(m.group("i"))) for p in verdict.problems if (m := job._INDEXED.match(p.where)) is not None}
        if not gone:
            return job.Verdict(None, verdict.problems, [], refused)
        refused += [p for p in verdict.problems if job._INDEXED.match(p.where) is not None]
        for s in limits:
            pairs[s] = [p for i, p in enumerate(pairs[s]) if (s, i) not in gone]
        for s, both in sides.items():  # IA-548: what is left of a side's paragraph still opens with its name
            sides[s] = [x for i, x in enumerate(both) if (s, i) not in gone]
            pairs[s] = _opened(sides[s])
        if not pairs.get("h2h") and "h2h" in limits:
            limits.pop("h2h")
            basic = replace(basic, caps=limits)
    return job.Verdict(None, verdict.problems, [], refused)



# ── the pass: one basic chronicle for each story of the matches about to be played ─────────────────────────────────────────

DUE_SQL: Final = """
SELECT f.id AS fixture_id, f.kickoff_at > %(near)s AS far,
       (SELECT pk.id FROM ai.match_packets pk WHERE pk.fixture_id = f.id AND pk.as_of <= %(at)s
         ORDER BY pk.as_of DESC, pk.id DESC LIMIT 1) AS packet_id
  FROM core.fixtures f
 WHERE f.kickoff_at > %(at)s AND f.kickoff_at <= %(until)s
   AND EXISTS (SELECT 1 FROM ai.match_packets pk WHERE pk.fixture_id = f.id AND pk.as_of <= %(at)s)
 ORDER BY f.kickoff_at, f.id
"""
"""The matches still to be played that kick off within the job's day and have a packet, the nearest kick-off first."""
SHOWN_SQL: Final = """
SELECT id, created_at, status, content, packet_id, data_at, input_hash FROM ai.user_narratives
 WHERE fixture_id = %s AND version = %s AND reading_hash = %s
 ORDER BY created_at DESC, id DESC LIMIT 1
"""
"""The newest row of this story: the basic chronicle a reader is shown for it (the API's own order, ``reading.NARRATIVE_SQL``), the one
the pass took back, or its refusal."""
AGAIN: Final = "IA-537"
"""IA-537 (23-dic-2026): THE CODE'S CHRONICLE IS WRITTEN AGAIN WHEN THE CODE WRITES SOMETHING ELSE. The pass wrote each story once: a row
of the story was all it looked for, never what the row said. So a wording corrected by a release reached only the stories still to
come - the chronicles already shown kept the old words until their story changed, up to three days later (``AHEAD``). On 23-dic-2026 a
release said of the list of absences that it was «de su proveedor de datos», against the owner's rule of that same day (no text a
reader reads says whose the data are); the next release, seven minutes later, said it right, and one run of the job fell between the
two: half an hour after, 89 matches of the next three days were still shown the first wording - none of them a chronicle of the
model's, which the job judges again at each start of the worker (``job.recheck_shown``, IA-340). Now the pass does for the code's
chronicle what that does for the model's: it writes what the code says of the story today (``told``: pure, no call, no cost) and
compares it with the story's row (``due``). When they differ, the chronicle is stored again as a new row - the table is append-only -
that keeps the moment, the packet and the data of the one it replaces (the story is the same: so are its facts) and says which it was
made from (``job.RECHECKED``); the reader is shown the newest. When today's checks cannot keep the story at all, a row with no text
takes its place (``job.WITHDRAWN``: the reader keeps the facts), and a story refused before that can be told today gets its chronicle.

ONCE FOR EACH STORY IN A WORKER'S LIFE (``_TOLD``). What the code writes of a story changes only when the worker starts - a release,
or a switch, which is read when the process starts - so a worker tells each story of a match once: at its first look after it starts,
or when the story is new. After that a row of the story is all it looks for, as before: no more work at each run, and never more than
one row stored again for a story by one worker."""
_TOLD: Final[dict[int, set[str]]] = {}
"""The worker's own note of the stories of each match it has told and compared with their row. IA-546: each with the moment of the
forecast it was told beside, while the chronicle tells it - a forecast that moves is a story to tell again."""
SECONDS: Final = 120.0
"""What one run may spend on basic chronicles; the rest waits for the next run. IA-589: two minutes - a start of the worker reads every match of three
days again, and with one it took three passes: on 27-dic-2026 the pass of 04:08 UTC left 64 of 94 matches for the next and the one of 04:18 left 30."""
AHEAD: Final = timedelta(hours=72)
"""IA-532 (the owner's third axis: «controla que las crónicas estén listas con anticipación»): the code's chronicle is written three days
before kick-off, not one. The model's comes once Intelligence has analysed the match - half of them eight hours before or less (14 days to
23-dic-2026), 8 % with under three - and until then a reader of tomorrow's matches had the figures alone, though the packet is there four
days before. It costs no call."""
FAR_EVERY: Final = timedelta(hours=2)
"""A match further than the model's own day (``job.AHEAD``) is looked at again every two hours, not at each packet: its market moves all day
and its story seldom does."""
_FAR: Final[dict[int, datetime]] = {}
_DONE: Final[dict[int, tuple[int, str]]] = {}
"""The worker's own note of the packet each match was last looked at with: a match is built once for each packet. IA-546: and for
each forecast, while the chronicle tells it (``job.forecast_moments``)."""


def due(last: Mapping[str, Any] | None, verdict: job.Verdict) -> str | None:
    """IA-537, pure: what the pass does with a story, from its newest row (``SHOWN_SQL``; None: it has none) and what the code writes
    of it today (``told``, or its refusal). «first» - a row of its own moment: the story has none, or none a reader could be shown
    and it can be told today; «again» - a reader is shown a chronicle that says something else than today's: the same story, written
    with today's words and checks; «withdrawn» - a reader is shown a chronicle that today's checks cannot keep; None - nothing to
    change: the row says what the code writes, or the story was refused and still is."""
    content = None if last is None else last.get("content")
    shown = last is not None and last.get("status") == "ok" and isinstance(content, Mapping) and not content.get(job.WITHDRAWN)
    if not shown:
        return "first" if last is None or verdict.ok else None
    if not verdict.ok:
        return "withdrawn"
    assert isinstance(content, Mapping) and verdict.content is not None
    return None if job._text_of(verdict.content) == job._text_of(content) else "again"


def _again(conn: psycopg.Connection[Any], inp: job.NarrativeInput, last: Mapping[str, Any], verdict: job.Verdict, *,
           at: datetime) -> None:
    """IA-537: the story's chronicle stored again, in the place of ``last``: what the code writes today, or - when today's checks
    cannot keep it - a row with no text. It keeps the moment, the packet and the data of the row it replaces."""
    trace = {job.RECHECKED: {"of": int(last["id"]), "at": at.isoformat()}}
    if verdict.ok:
        assert verdict.content is not None
        kept, problems = job.Verdict({**verdict.content, **trace}, [], [], verdict.dropped), verdict.dropped
    else:
        kept, problems = job.Verdict({"es": [], "en": [], "sources": [], job.WITHDRAWN: True, **trace}, [], [], []), verdict.problems
    job._store(conn, inp, at=at, status="ok", verdict=kept, provider=None, model=MODEL, attempts=1, usage=[], cost=Decimal(0),
               error=None, problems=problems, written_from=last)


def sweep(conn: psycopg.Connection[Any], *, at: datetime, memo: dict[int, tuple[int, str]] | None = None,
          clock: Callable[[], float] = time.monotonic, seconds: float = SECONDS) -> Counter[str]:
    """One basic chronicle for each story: each match in a transaction of its own, a match that raises counted and never the end of
    the pass. Nothing is written for a story whose row (accepted or refused) says what the code writes of it today; IA-537: one
    that says something else is written again (``AGAIN``)."""
    counts: Counter[str] = Counter()
    started = clock()
    with conn.transaction(), conn.cursor(row_factory=dict_row) as cur:
        cur.execute(DUE_SQL, {"at": at, "until": at + AHEAD, "near": at + job.AHEAD})
        rows = cur.fetchall()
    moved = job.forecast_moments(conn, [int(r["fixture_id"]) for r in rows], at=at)
    if memo is not None:
        for gone in set(memo) - {int(r["fixture_id"]) for r in rows}:
            del memo[gone]
            _FAR.pop(gone, None)
            _TOLD.pop(gone, None)
    for r in rows:
        fixture_id = int(r["fixture_id"])
        packet = (int(r["packet_id"] or 0), moved.get(fixture_id, ""))
        if memo is not None and memo.get(fixture_id) == packet:
            continue
        if memo is not None and r["far"] and (seen := _FAR.get(fixture_id)) is not None and at - seen < FAR_EVERY:
            continue  # IA-532: a match days away, read not long ago
        if clock() - started > seconds:
            counts["basic_left"] += 1
            continue
        try:
            with conn.transaction():
                inp = job.build_input(conn, fixture_id, at=at, brief=True)
                if not isinstance(inp, str):
                    with conn.cursor(row_factory=dict_row) as cur:
                        cur.execute(SHOWN_SQL, (fixture_id, STORED_AS, inp.story_hash))
                        last = cur.fetchone()
                    story = f"{inp.story_hash}{packet[1]}{'+' if inp.squads else ''}"  # IA-546: the story, and the forecast told beside it; IA-660: and whether the squads are in
                    if last is None or memo is None or story not in _TOLD.get(fixture_id, ()):
                        # IA-532: a story with nothing to check has no chronicle, and its row says why (once for each story)
                        verdict = told(inp) if inp.insufficient is None else job.Verdict(
                            None, [job.Problem("story", "", f"insufficient: {inp.insufficient}")], [], [])
                        state = due(last, verdict)
                        stored = replace(inp, version=STORED_AS, news=(), translate=False)
                        if state == "first":
                            job._store(conn, stored, at=at, status="ok" if verdict.ok else "rejected", verdict=verdict, provider=None,
                                       model=MODEL, attempts=1, usage=[], cost=Decimal(0), error=None,
                                       problems=verdict.problems if not verdict.ok else verdict.dropped)
                            counts["basic" if verdict.ok else "basic_refused" if inp.insufficient is None else "insufficient"] += 1
                        elif state is not None and last is not None:  # IA-537: its row says something else than the code does today
                            _again(conn, stored, last, verdict, at=at)
                            counts[f"basic_{state}"] += 1
                        if memo is not None:
                            _TOLD.setdefault(fixture_id, set()).add(story)
        except Exception as exc:  # one match must never stop the others
            counts["errors"] += 1
            log.error("user_narrative.basic_failed", fixture_id=fixture_id, error=f"{type(exc).__name__}: {exc}"[:300])
            continue
        if memo is not None:
            memo[fixture_id] = packet
            if r["far"]:
                _FAR[fixture_id] = at
    return counts
