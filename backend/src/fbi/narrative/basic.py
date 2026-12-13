"""THE BASIC CHRONICLE OF A MATCH: written by the code from the story's own facts, no model (``basic-narrative-v1``, IA-343).

WHY. The readers' chronicle (``fbi.narrative.job``) is written by a model and kept only when every sentence passes its checks. A match
whose chronicle is refused, comes back malformed or is never tried has none before kick-off (5 to 16 of every 100 matches played, 6 to
10-dic-2026), and its reader gets the figures alone. The owner's master plan asks that no eligible match be left without a useful
pre-match reading, in three levels: this is the third - what the story's facts say, said plainly, when there is no chronicle of the
other two.

WHAT IT IS. One sentence a fact, in Spanish and in English, from a fixed wording for each code of the story (``fbi.api.services.story``):
who plays and in what competition; for each side what it plays for in the table, its last results and its latest match, its record at
the venue it plays at today, a run, who is out and a player's goals in its latest matches; the head-to-head and the latest meeting, told with its host first. In the
second leg of a tie the checker itself adds what each result is worth (``job.tie_told``). The same sections and the same shape as the
model's chronicle, so the same contract serves it; its content says ``level: basic``.

WHAT IT IS NOT. No news (wording a claim needs a writer), no cause, no forecast, no adjective: a fact with nothing plain to say is left
out, and a story with too few facts has no basic chronicle either - that match stays with «información insuficiente».

EVERY SENTENCE PASSES THE SAME CHECKS. What is written here is handed to ``job.validate`` like a model's answer: a sentence the checks
refuse is taken out in both languages, never reworded; if a side is left with no sentence, there is no chronicle. So a wording that
ever says what a fact does not is stopped by the same tests that stop the model, and seen in the tests of this module.

``written`` and ``told`` are pure: the same input gives the same chronicle - no database, no clock, no model, no cost.

THE PASS (``sweep``, called by the readers' job at each run while ``FBI_USER_NARRATIVE_BASIC`` is ``shadow`` or ``on``): every match
that kicks off within a day and has a packet gets the basic chronicle of the story its packet tells, once for each story, as a row of
``ai.user_narratives`` of its own version (``STORED_AS``: the API reads the readers' version and falls back to this one only with the
switch ``on`` and no chronicle of the story - ``fbi.api.services.reading.narrative_for``). A story that cannot be told leaves a refused
row with the reasons, so it is not built again until the story changes.
"""

from __future__ import annotations

import time
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import replace
from datetime import datetime
from decimal import Decimal
from typing import Any, Final

import psycopg
import structlog
from psycopg.rows import dict_row

from fbi.api.services import reading as reading_service
from fbi.api.services.story import Fact
from fbi.narrative import job

log = structlog.get_logger(__name__)

VERSION: Final = "basic-narrative-v1"
STORED_AS: Final = reading_service.BASIC_NARRATIVE_VERSION
"""The ``version`` of its rows in ``ai.user_narratives`` (the column only takes ``user-narrative-vN``): the level written by the code."""
MODEL: Final = "template"
LEVEL: Final = "basic"
MAX_GAP: Final = 9
"""A distance to a zone is told up to this many points: further away, the side is not playing for it."""
SIDES: Final = ("home", "away")
MAX_OUT: Final = 3
"""The most players a sentence of absences names."""

Pair = tuple[str, str, list[str]]
"""A sentence in Spanish, in English, and the references it stands on."""

ZONE_IN: Final[dict[str, tuple[str, str]]] = {
    "europe": ("en plazas internacionales", "in the international places"),
    "relegation": ("en zona de descenso", "in the relegation zone"),
    "promotion": ("en zona de ascenso", "in the promotion zone"),
}
ZONE_ABOVE: Final[dict[str, tuple[str, str]]] = {
    "title": ("de la zona de título", "off the title zone"),
    "europe": ("de las plazas internacionales", "off the international places"),
    "promotion": ("de la zona de ascenso", "off the promotion zone"),
}
PLAYS_FOR: Final[dict[str, tuple[str, str]]] = {
    "title": ("juega por el título", "plays for the title"),
    "europe": ("juega por una plaza internacional", "plays for an international place"),
    "relegation": ("juega para evitar el descenso", "plays to avoid relegation"),
    "promotion": ("juega por el ascenso", "plays for promotion"),
    "playoff": ("juega por una plaza de playoff", "plays for a play-off place"),
}
ONE_MATCH: Final = frozenset({"final", "semi"})
"""The rounds (``job.ROUND_NAMES``) often settled in one match at a ground that is neither side's. The story marks a neutral ground only
when the catalogue knows it (``neutral`` is true or absent, never false), so in these rounds the lead says the two sides meet and not
who hosts - unless the tie has two legs, which are played at each side's ground."""
TIE_WORDS: Final[dict[str, tuple[str, str]]] = {
    "first_leg": ("la ida de", "the first leg of"),
    "second_leg": ("la vuelta de", "the second leg of"),
}
OUTCOME: Final[dict[str, tuple[str, str]]] = {"W": ("una victoria", "win"), "D": ("un empate", "draw"), "L": ("una derrota", "defeat")}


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
    «X recibe a Y en la ida de las semifinales de C.», «X y Y se enfrentan en la final de C, a partido único.»"""
    f = next((x for x in facts if x.code == "match_intro"), None)
    if f is None:
        return None
    friendly = next((x for x in facts if x.code == "match_kind" and x.params.get("kind") == "friendly"), None)
    if friendly is not None:  # no competition to name («Friendlies») and, often, no host
        return f"{inp.home} y {inp.away} juegan un amistoso.", f"{inp.home} and {inp.away} play a friendly.", [f.ref, friendly.ref]
    comp = str(f.params.get("competition") or inp.competition)
    named = job.round_named(f.params.get("round"), inp.tie.get("round_size"))  # None too when the label cannot be the round's name
    day, kind = f.params.get("match_day"), inp.tie.get("kind")
    two_legs = kind in TIE_WORDS or any(x.code == "first_leg" for x in facts)
    es, en = f"{inp.home} recibe a {inp.away}", f"{inp.home} hosts {inp.away}"
    if f.params.get("neutral") is True:
        es, en = f"{inp.home} y {inp.away} se enfrentan en campo neutral", f"{inp.home} and {inp.away} meet on neutral ground"
    elif named is not None and named[0] in ONE_MATCH and not two_legs:
        es, en = f"{inp.home} y {inp.away} se enfrentan", f"{inp.home} and {inp.away} meet"  # whose ground it is, is not said
    leg_es, leg_en = TIE_WORDS.get(str(kind), ("", ""))
    one_es, one_en = (", a partido único", ", a single-match tie") if kind == "single_match" else ("", "")
    if named is not None:
        return (f"{es} en {leg_es + ' ' if leg_es else ''}{named[1]} de {comp}{one_es}.",
                f"{en} in {leg_en + ' ' if leg_en else ''}{named[2]} of {comp}{one_en}.", [f.ref])
    if isinstance(day, int) and not isinstance(day, bool) and day > 0:
        return f"{es} en la jornada {day} de {comp}.", f"{en} on matchday {day} of {comp}.", [f.ref]
    if leg_es:
        return f"{es} en {leg_es} una eliminatoria de {comp}.", f"{en} in {leg_en} a tie of {comp}.", [f.ref]
    return f"{es} en {comp}{one_es}.", f"{en} in {comp}{one_en}.", [f.ref]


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


def _stakes(team: str, facts: Sequence[Fact]) -> Pair | None:
    """What the side plays for in the table, in one sentence: its position and zone, the points to the zone above and over the zone
    below, what it plays for. Only the zones of the story (a concrete place is the model's to tell, with its own checks)."""
    es: list[str] = []
    en: list[str] = []
    refs: list[str] = []

    def add(f: Fact, a: str, b: str) -> None:
        es.append(a)
        en.append(b)
        if f.ref not in refs:
            refs.append(f.ref)

    inside = {str(f.params.get("zone")) for f in facts if f.code == "stakes_zone"}
    for f in facts:
        p = f.params
        if "place" in p:
            return None  # stakes-v6 names a concrete place: not worded here
        gap = p.get("gap")
        if (f.code == "stakes_gap_up" and "relegation" in inside) or (f.code == "stakes_gap_down" and inside - {"relegation"}):
            continue  # a side in the relegation zone is not told its distance to the top, nor one at the top its margin over the bottom
        if f.code == "stakes_zone" and isinstance(p.get("rank"), int) and p["rank"] > 0:
            zone = ZONE_IN.get(str(p.get("zone")))
            if p.get("zone") == "title" and p["rank"] == 1:
                add(f, "es líder de la tabla", "leads the table")
            elif zone is not None:
                add(f, f"es {p['rank']}.º, {zone[0]}", f"is {_ordinal(p['rank'])}, {zone[1]}")
        elif f.code == "stakes_gap_up" and isinstance(gap, int) and 0 < gap <= MAX_GAP and str(p.get("zone")) in ZONE_ABOVE:
            above = ZONE_ABOVE[str(p["zone"])]
            add(f, f"está a {_n(gap, 'punto', 'puntos', 'point', 'points')[0]} {above[0]}",
                f"is {_n(gap, 'punto', 'puntos', 'point', 'points')[1]} {above[1]}")
        elif f.code == "stakes_gap_down" and isinstance(gap, int) and 0 < gap <= MAX_GAP and p.get("zone") == "relegation":
            add(f, f"tiene {_n(gap, 'punto', 'puntos', 'point', 'points')[0]} de margen sobre la zona de descenso",
                f"is {_n(gap, 'punto', 'puntos', 'point', 'points')[1]} above the relegation zone")
        elif f.code == "stakes_pressure" and str(p.get("pressure")) in PLAYS_FOR:
            plays = PLAYS_FOR[str(p["pressure"])]
            add(f, plays[0], plays[1])
    if not es:
        return None
    if len(es) > 1 and "," in es[0]:  # «es 16.º, en zona de descenso, y juega para evitar el descenso»
        rest_es, rest_en = _joined(es[1:], "y"), _joined(en[1:], "and")
        link_es, link_en = ("y ", "and ") if len(es) == 2 else ("", "")
        return f"{team} {es[0]}, {link_es}{rest_es}.", f"{team} {en[0]}, {link_en}{rest_en}.", refs
    return f"{team} {_joined(es, 'y')}.", f"{team} {_joined(en, 'and')}.", refs


def _ordinal(n: int) -> str:
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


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
        return None  # a score and an outcome that do not agree (extra time, a provider's quirk): not told
    where = ("en casa", "at home") if venue == "home" else ("como visitante", "away")
    return (f"Su último partido fue {outcome[0]} {gf}-{ga} {where[0]} ante {p['opponent']}.",
            f"Its latest match was a {gf}-{ga} {outcome[1]} {where[1]} against {p['opponent']}.", [f.ref])


def _venue(team: str, side: str, facts: Sequence[Fact]) -> Pair | None:
    f = next((x for x in facts if x.code == "venue_record"), None)
    if f is None or not isinstance(f.params.get("n"), int) or f.params["n"] < 2:
        return None
    record = _record(f.params.get("wins"), f.params.get("draws"), f.params.get("losses"))
    if record is None:
        return None
    n = f.params["n"]
    if side == "home":
        return f"En casa, {team} tiene {record[0]} en {n} partidos.", f"At home, {team} has {record[1]} in {n} matches.", [f.ref]
    return f"Como visitante, {team} tiene {record[0]} en {n} partidos.", f"Away, {team} has {record[1]} in {n} matches.", [f.ref]


def _run(team: str, facts: Sequence[Fact]) -> Pair | None:
    for code, es, en in (("streak_unbeaten", "sin perder", "unbeaten in"), ("streak_winless", "sin ganar", "without a win in")):
        f = next((x for x in facts if x.code == code), None)
        if f is not None and isinstance(f.params.get("n"), int) and f.params["n"] >= 3:
            n = f.params["n"]
            return f"{team} lleva {n} partidos {es}.", f"{team} is {en} {n} matches.", [f.ref]
    return None


def _out(team: str, facts: Sequence[Fact]) -> Pair | None:
    """Who is out, by name: only players the provider gives as out (a doubt is a risk, and a risk is the model's to tell)."""
    absent = [f for f in facts if f.code == "absence" and f.params.get("status") == "out" and f.params.get("player")]
    absent.sort(key=lambda f: f.params.get("key") is not True)
    chosen = absent[:MAX_OUT]
    if not chosen:
        return None
    names = [str(f.params["player"]) for f in chosen]
    return f"{team} no cuenta con {_joined(names, 'ni con')}.", f"{team} is without {_joined(names, 'and')}.", [f.ref for f in chosen]


def _scorer(facts: Sequence[Fact]) -> Pair | None:
    """IA-349: a player's goals in the side's latest matches, in the checker's own words (``job.scorer_said``) - never «su máximo
    goleador», which no fact tells. Two goals at least: one goal in ten matches is not worth a sentence."""
    f = next((x for x in facts if x.code == "top_scorer"), None)
    if f is None or not f.params.get("player") or not isinstance(f.params.get("goals"), int) or f.params["goals"] < 2:
        return None
    said = job.scorer_said(f.params)
    if said is None:
        return None
    return f"{f.params['player']} lleva {said[0]}.", f"{f.params['player']} has {said[1]}.", [f.ref]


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


def _meeting(inp: job.NarrativeInput, facts: Sequence[Fact]) -> Pair | None:
    """The latest meeting, with the side that hosted it first: who won it and where, or a draw."""
    f = next((x for x in facts if x.code == "h2h_meeting" and x.ref.endswith(".1")), None)
    if f is None or f.params.get("after_extra_time"):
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
    if gh == ga:
        return (f"El más reciente, {when_es}{at_es}, terminó en empate {gh}-{ga}.",
                f"The latest, {when_en}{at_en}, ended in a {gh}-{ga} draw.", [f.ref])
    winner = inp.home if gh > ga else inp.away
    return (f"El más reciente, {when_es}{at_es}, lo ganó {winner} {max(gh, ga)}-{min(gh, ga)}.",
            f"The latest, {when_en}{at_en}, was won {max(gh, ga)}-{min(gh, ga)} by {winner}.", [f.ref])


def written(inp: job.NarrativeInput) -> dict[str, list[Pair]]:
    """Every sentence the facts give, by section and in the order they are told; nothing is checked yet."""
    by_side = {side: [f for f in inp.facts if f.params.get("side") == side] for side in SIDES}
    team = {"home": inp.home, "away": inp.away}
    out: dict[str, list[Pair]] = {"summary": [], "home": [], "away": [], "h2h": []}
    writers: Sequence[Callable[[str], Pair | None]] = (
        lambda side: _stakes(team[side], [f for f in by_side[side] if f.code.startswith("stakes_")]),
        lambda side: _form(team[side], by_side[side]),
        lambda side: _latest(by_side[side]),
        lambda side: _venue(team[side], side, by_side[side]),
        lambda side: _run(team[side], by_side[side]),
        lambda side: _out(team[side], by_side[side]),
        lambda side: _scorer(by_side[side]),
    )
    out["summary"] = [pair for pair in (_intro(inp, inp.facts), _first_leg(inp, inp.facts)) if pair is not None]
    for side in SIDES:
        out[side] = [pair for write in writers if (pair := write(side)) is not None]
    out["h2h"] = [pair for pair in (_h2h(inp.facts), _meeting(inp, inp.facts)) if pair is not None]
    return out


def _answer(pairs: Mapping[str, Sequence[Pair]], sections: Sequence[str]) -> job.NarrativeOut:
    def language(lang: str) -> dict[str, list[dict[str, Any]]]:
        return {s: [{"text": job.tidy(p[0] if lang == "es" else p[1], lang), "refs": list(p[2])} for p in pairs.get(s, ())]
                if s in sections else [] for s in job.SECTIONS}
    return job.NarrativeOut.model_validate({"es": language("es"), "en": language("en"), "news": []})


def told(inp: job.NarrativeInput) -> job.Verdict:
    """The basic chronicle of the story, checked as a model's answer is: ``content`` when it stands (with ``level: basic``), None with
    the reasons when it cannot be told. Sections it has nothing for are not part of it (the head-to-head of two sides that never met;
    the risks, which are news); a side with no sentence, or no lead, leaves no chronicle."""
    pairs = {s: list(v) for s, v in written(inp).items()}
    limits = {s: inp.caps[s] for s in ("summary", "home", "away", "h2h") if s in inp.caps and (pairs.get(s) or s != "h2h")}
    basic = replace(inp, caps=limits, asked=None, news=(), translate=False, version=STORED_AS)
    for s in limits:
        pairs[s] = pairs.get(s, [])[:limits[s]]
    refused: list[job.Problem] = []
    for _ in range(4):  # a sentence the checks refuse goes, in both languages; what is left is checked again
        verdict = job.validate(_answer(pairs, tuple(limits)), basic, sections=tuple(limits))
        if verdict.ok:
            assert verdict.content is not None
            verdict.content["level"] = LEVEL
            verdict.content["basic"] = {"v": VERSION}
            return job.Verdict(verdict.content, [], [], refused)
        gone = {(m.group("section"), int(m.group("i"))) for p in verdict.problems if (m := job._INDEXED.match(p.where)) is not None}
        if not gone:
            return job.Verdict(None, verdict.problems, [], refused)
        refused += [p for p in verdict.problems if job._INDEXED.match(p.where) is not None]
        for s in limits:
            pairs[s] = [p for i, p in enumerate(pairs[s]) if (s, i) not in gone]
        if not pairs.get("h2h") and "h2h" in limits:
            limits.pop("h2h")
            basic = replace(basic, caps=limits)
    return job.Verdict(None, verdict.problems, [], refused)



# ── the pass: one basic chronicle for each story of the matches about to be played ─────────────────────────────────────────

DUE_SQL: Final = """
SELECT f.id AS fixture_id,
       (SELECT pk.id FROM ai.match_packets pk WHERE pk.fixture_id = f.id AND pk.as_of <= %(at)s
         ORDER BY pk.as_of DESC, pk.id DESC LIMIT 1) AS packet_id
  FROM core.fixtures f
 WHERE f.kickoff_at > %(at)s AND f.kickoff_at <= %(until)s
   AND EXISTS (SELECT 1 FROM ai.match_packets pk WHERE pk.fixture_id = f.id AND pk.as_of <= %(at)s)
 ORDER BY f.kickoff_at, f.id
"""
"""The matches still to be played that kick off within the job's day and have a packet, the nearest kick-off first."""
WRITTEN_SQL: Final = "SELECT 1 FROM ai.user_narratives WHERE fixture_id = %s AND version = %s AND reading_hash = %s LIMIT 1"
SECONDS: Final = 60.0
"""What one run may spend on basic chronicles; the rest waits for the next run."""
_DONE: Final[dict[int, int]] = {}
"""The worker's own note of the packet each match was last looked at with: a match is built once for each packet."""


def sweep(conn: psycopg.Connection[Any], *, at: datetime, memo: dict[int, int] | None = None,
          clock: Callable[[], float] = time.monotonic, seconds: float = SECONDS) -> Counter[str]:
    """One basic chronicle for each story: each match in a transaction of its own, a match that raises counted and never the end of
    the pass. Nothing is written for a story that already has its row (accepted or refused)."""
    counts: Counter[str] = Counter()
    started = clock()
    with conn.transaction(), conn.cursor(row_factory=dict_row) as cur:
        cur.execute(DUE_SQL, {"at": at, "until": at + job.AHEAD})
        rows = cur.fetchall()
    if memo is not None:
        for gone in set(memo) - {int(r["fixture_id"]) for r in rows}:
            del memo[gone]
    for r in rows:
        fixture_id, packet = int(r["fixture_id"]), int(r["packet_id"] or 0)
        if memo is not None and memo.get(fixture_id) == packet:
            continue
        if clock() - started > seconds:
            counts["basic_left"] += 1
            continue
        try:
            with conn.transaction():
                inp = job.build_input(conn, fixture_id, at=at)
                if not isinstance(inp, str):
                    with conn.cursor() as cur:
                        cur.execute(WRITTEN_SQL, (fixture_id, STORED_AS, inp.story_hash))
                        if cur.fetchone() is None:
                            verdict = told(inp)
                            job._store(conn, replace(inp, version=STORED_AS, news=(), translate=False), at=at,
                                       status="ok" if verdict.ok else "rejected", verdict=verdict, provider=None, model=MODEL,
                                       attempts=1, usage=[], cost=Decimal(0), error=None,
                                       problems=verdict.problems if not verdict.ok else verdict.dropped)
                            counts["basic" if verdict.ok else "basic_refused"] += 1
        except Exception as exc:  # one match must never stop the others
            counts["errors"] += 1
            log.error("user_narrative.basic_failed", fixture_id=fixture_id, error=f"{type(exc).__name__}: {exc}"[:300])
            continue
        if memo is not None:
            memo[fixture_id] = packet
    return counts
