"""The structured reading of a match for the reader (plan UX, A9; section 26 of the plan): six sections - summary, context,
data, market, risks and PrediGol's conclusion - each a list of facts the platform already states, as a stable code with its
parameters and a reference to where it comes from. The web writes every fact in the reader's language from its own templates
(Spanish and English); nothing here is prose.

No AI is called and nothing new is estimated. The facts are read from the newest match packet PrediGol Intelligence stored
(``ai.match_packets``, read only: the module that writes it and the rules narrative of Intelligence are neither touched nor
imported) and from the forecast as a reader may see it (``fbi.api.services.forecast``: a probability with its label, no odds,
no edge, no pick). A match without a packet gets a shorter reading that says so.

What never leaves this module: the models' own probabilities and edges, the Elo, prices and bookmakers, the text of a news item
or a rumour (only how many there are, by status) and any word that reads as advice. The conclusion is the likely outcome of
each market with its probability, labelled when it is the model's own number (uncalibrated) - never "sure", never "value".

Three sections are derived from these six and added after them by the route, through ``fbi.api.services.reading_value`` (plan de
cierre UX, 2.1): key points, why a published pick has value, and the factors that stand out. They are not added here - this module
is loaded by the readers' AI, which must not reach the user layer the picks board lives in - so they are not part of
``reading_hash`` either, and the narrative never reads them.

``FBI_READING_USERS`` (on since A9; ``=0`` hides it again without a deploy, ``fbi.api.switches``) decides whether readers
see it; the Admin Console's preview does not depend on it.

THE NARRATIVE (plan UX, A11). The same reading written as prose in Spanish and English by PrediGol's AI - in the worker, never
here (``fbi.narrative.job``: this module only reads ``ai.user_narratives``, with no model client and no key). A narrative is
attached only while it was written from THIS reading: the same packet and the same facts (``reading_hash``), so it can never
tell a reader something the facts beside it no longer say; otherwise, or while the owner keeps it off, the reader gets the
facts. ``FBI_USER_NARRATIVE``: off (default) | ``shadow`` (only the Admin Console's preview shows it: the owner reviews a sample
first) | ``on``.
"""

from __future__ import annotations

import hashlib
import html
import json
import os
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any, Final, Literal, get_args

import structlog
from pydantic import ValidationError

from fbi.ai import absence_word, as_ended, news_certainty
from fbi.ai import context as ctx
from fbi.ai.context import PLACE_CODES
from fbi.ai.outlet_sources import named
from fbi.api.contracts.forecast import ForecastMarket
from fbi.api.contracts.reading import (
    MatchReading,
    NarrativeKey,
    NarrativeSection,
    NarrativeSource,
    ReadingFact,
    ReadingNarrative,
    ReadingSection,
)
from fbi.api.envelope import DataStatus, Envelope, ok, unavailable
from fbi.api.problem import ApiError
from fbi.api.repositories import Conn, fetch_all, fetch_one
from fbi.api.services import forecast as forecast_service
from fbi.api.services.told_once import told_once
from fbi.api.switches import ON, user_switch
from fbi.competitions import rivalries, stages
from fbi.competitions.confederation import names_europe_wrongly
from fbi.core import side_names
from fbi.core.clock import now
from fbi.core.env import environment
from fbi.core.said_here import said_here
from fbi.market import in_force
from fbi.statmath import formulas as fx

log = structlog.get_logger(__name__)

VERSION: Final = "reading-v1"
USERS_SWITCH: Final = "FBI_READING_USERS"
"""Every signed-in account sees the structured reading: on since plan UX A9, ``FBI_READING_USERS=0`` hides it again without a
deploy. The Admin Console's preview does not depend on it. The API needs a restart to read it."""

NARRATIVE_VERSION: Final = "user-narrative-v3"
"""The prompt and the checks of the narrative (``fbi.narrative.job``): a narrative of another version is not shown. v2 (UX-025) is
the chronicle - the lead, a paragraph for each side, the head-to-head and the risks - tied to the story of the match
(``fbi.api.services.story``), not to the newest packet."""
NARRATIVE_SWITCH: Final = "FBI_USER_NARRATIVE"
NarrativeMode = Literal["off", "shadow", "on"]
BASIC_NARRATIVE_VERSION: Final = "user-narrative-v0"
"""IA-343: the version the BASIC chronicle is stored under - written by the code from the story's facts, no model
(``fbi.narrative.basic``). A reader is shown it only when the match has no chronicle of ``NARRATIVE_VERSION`` to show and
``BASIC_SWITCH`` is ``on``; its ``level`` says ``basic``."""
BASIC_SWITCH: Final = "FBI_USER_NARRATIVE_BASIC"
MARKETS_SWITCH: Final = "FBI_NARRATIVE_MARKETS"
"""IA-535: whether a chronicle carries the paragraph of the markets to watch (``fbi.narrative.job.markets_told``). Off while the line
is absent. IA-538: the owner approved the paragraph on 23-dic-2026 - with seven of ten, in every match and by the league - and its
line is in ``deploy/vps/switches.conf`` since."""
MARKETS_KEY: Final = "markets"
"""IA-535: the key of that paragraph in a chronicle (``contracts.reading.NarrativeKey``)."""
VOICE_SWITCH: Final = "FBI_NARRATIVE_VOICE"
"""IA-540 (the owner's fourth axis, 23-dic-2026): whether the readers' chronicle is written in the voice - the words football is told
with (``fbi.narrative.job.VOICE``). Off while the line is absent: it has no line in ``deploy/vps/switches.conf`` until the owner has
read its laboratory sample and said yes."""
NEWS_SWITCH: Final = "FBI_NARRATIVE_NEWS"
"""IA-569 (the owner's fifth axis, step 7: «que también influya a la hora de hacer las crónicas»): whether a chronicle tells the news
of the match that PrediGol's reader of the news wrote (IA-555) and the absences a side's bank carries from an earlier match
(IA-561), placed by the code (``fbi.narrative.job.news_placed``, ``carried_told``). Off while the line is absent. The owner read its
sample on 26-dic-2026 and said yes («si claro, súper importante eso»): its line is in ``deploy/vps/switches.conf`` since."""
OUTLOOK_SWITCH: Final = "FBI_NARRATIVE_OUTLOOK"
"""IA-546 (the owner's fourth axis, point 7.2: «Expectativa: qué escenario es razonable considerar, con su incertidumbre»): whether a
chronicle closes with what may be expected (``fbi.narrative.job.outlook_told``) - the forecast the page already shows, said in
words. Off while the line is absent: it has no line in ``deploy/vps/switches.conf`` until the owner has read its sample and said
yes, and the web draws the paragraph."""
OUTLOOK_KEY: Final = "outlook"
"""IA-546: the key of that paragraph in a chronicle (``contracts.reading.NarrativeKey``)."""

SectionKey = Literal["summary", "context", "data", "market", "risks", "conclusion"]
SECTIONS: Final[tuple[SectionKey, ...]] = ("summary", "context", "data", "market", "risks", "conclusion")
SIDES: Final = ("home", "away")
ZONES: Final = frozenset({"title", "europe", "relegation", "promotion", "playoff"})
"""The zones a fact of the table may name. IA-368 (accepted by UX in UX-321, 13-dic-2026): ``playoff`` - the places of the
competition's own next phase (a league phase's knockout places, a finals series, a liguilla, the cuadrangulares), which the web words
«la zona de clasificación a la siguiente fase». The chronicle tells it too since IA-374 (``CHRONICLE_ZONES``)."""
CHRONICLE_ZONES: Final = ZONES
"""The zones the chronicle's sentences of the table and of what the match changes in it tell (``fbi.narrative.job.side_table``,
``fbi.api.services.story.move_facts``): IA-368 left out the next phase until the chronicle had its own words for it; IA-374 gives them
(«zona de clasificación a la siguiente fase», the web's own), so the reading and the chronicle tell the same zones."""
PRESSURES: Final = frozenset({"title", "europe", "relegation", "promotion", "settled", "playoff"})
NOT_FIT: Final = frozenset({"PRODUCT_ONLY", "INSUFFICIENT"})
"""The competition data classes PrediGol does not model: a reading of them is description only."""
CHECKABLE: Final = ("form", "h2h", "stats", "absences", "lineups", "market", "schedule", "standings", "dossier", "phase")
"""The packet's blocks a reader can be told were not checked (``missing``); any other name stays out."""
OUTCOMES: Final = {("1X2", "Home"): "home", ("1X2", "Draw"): "draw", ("1X2", "Away"): "away", ("OU", "Over"): "over",
                   ("OU", "Under"): "under", ("BTTS", "Yes"): "yes", ("BTTS", "No"): "no"}
MOVE_MIN: Final = 0.02
"""A market's move worth telling: two percentage points of implied probability or more since the opening."""
STREAK_MIN: Final = 4
XG_MIN_MATCHES: Final = 3
"""IA-416: the fewest matches WITH EXPECTED GOALS a side's ``xg`` may be told from - C-13's own minimum for a figure of a team
(``fbi.stats.team.MIN_MATCHES``, a test holds them equal). The dossier averages the expected goals of the matches that have them among
the side's last ten, and the fact said its ``n`` were the matches with any statistic: Inter Kashi's 2,18 for and 0,63 against «in 10
matches» was one match of May (the v4 sample of 16-dic-2026; of the 140 sides with the fact in the next 48 hours, 89 told an ``n`` that
was not theirs, 11 from one or two matches; in 14 days of readers' chronicles, 94 sentences told expected goals of one or two matches).
Now ``n`` is the packet's ``stats.<side>.n_xg``, the same ten matches counted, and the fact is told only when those are at least this many
and at least half of the side's matches with statistics: an average of the few old ones that have them is not the side's now."""
NEXT_MATCH_DAYS: Final = 7.0
MAX_PLAYERS: Final = 3

Param = str | int | float | bool | list[str] | None
Params = dict[str, Param]


@dataclass(frozen=True)
class Fact:
    code: str
    params: Params
    ref: str


@dataclass
class Reading:
    sections: dict[SectionKey, list[Fact]] = field(default_factory=lambda: {k: [] for k in SECTIONS})

    def add(self, section: SectionKey, code: str, ref: str, **params: Param) -> None:
        self.sections[section].append(Fact(code, params, ref))


# ── small readers of a JSON block: never trust a shape, never invent a value ─────────────────────────────────────────

def _obj(x: Any) -> Mapping[str, Any]:
    return x if isinstance(x, Mapping) else {}


def _num(x: Any, places: int = 2) -> float | None:
    if isinstance(x, bool) or x is None:
        return None
    try:
        return round(float(x), places)
    except (TypeError, ValueError):
        return None


def _int(x: Any) -> int | None:
    if isinstance(x, bool) or x is None:
        return None
    try:
        return int(x)
    except (TypeError, ValueError):
        return None


DOT: Final = re.compile(r"(?<![lL])\u00b7|\u00b7(?![lL])")
"""A middle dot that is no Catalan double l."""


STRAY: Final = re.compile(r"\\[tnr]")
"""A tab or an end of line that came written out, as two characters."""
STUCK: Final = re.compile(r"\b([^\W\d_])\.(?=[^\W\d_]{2})")
"""An initial stuck to the surname: «A.Malanda», and not the first of «J.P. Guzmán»."""


def spelled(name: Any) -> str:
    """IA-350: a person's name as it is written. The provider sends an apostrophe as «&apos;» - «A. N&apos;Diaye», «G. O&apos;Donkor»,
    «E. Eto&apos;o Pineda»: 392 players of ``core.players`` on 11-dic-2026, 62 of them in the matches of sixty days - and the name went
    as it came into the facts a reader sees and into the chronicle's checks, where «N'Diaye» in a sentence was nobody's name.
    IA-676: and some come with a dot for a space, «Brandon·Singh Khela»; the one of «Marcel·lí», between two l, is a letter's.
    IA-719: 21 end in a tab written out, «Delano McCoy-Splatt\\t», and 40 have the initial stuck to the surname."""
    written = STRAY.sub(" ", DOT.sub(" ", html.unescape(str(name))))
    return " ".join(STUCK.sub(r"\1. ", written).split())


SCORER_GOALS: Final = 2
"""IA-349: a player's goals in his side's latest matches are a fact worth telling from two on. With one, a laboratory of 11-dic-2026
read «Paola Fadda marcó el único gol de su equipo en su partido reciente» (1 goal in 1 match: nothing says it was her side's only one)
and «Lee Joo-hyuk marcó 1 gol en su único partido reciente»."""


def recent_scorer(listed: Any) -> Mapping[str, Any] | None:
    """IA-349: the player a ``top_scorer`` fact tells - of the dossier's list (``fbi.intel.dossier.players_profile``: the six who
    weighed most in the side's last ten matches, by minutes above all), the one with the MOST goals in those matches; level on goals,
    the one the list has first (the one who played most: a goal in his only match is not preferred to a regular's). ``goals``,
    ``minutes`` and ``matches`` are his in those matches and nothing else: not a season's, and a player outside the list may have
    more - the fact names a scorer of the latest matches, never «the top scorer». Nobody with fewer than ``SCORER_GOALS``.

    Until 11-dic-2026 it was the FIRST of the list with a goal - the one with most minutes - and the chronicle was told «the team's top
    scorer»: 938 sentences of seven days of readers' chronicles (498 of 620 matches) called a player «máximo goleador», 301 of them a
    player with fewer goals than another of the same list («Yamal es el máximo goleador del equipo con 6 goles» beside Raphinha's 11;
    Brentford's K. Ajer with 2 beside Igor Thiago's 3) and all of them the goals of ten matches as if they were a season's."""
    scorers = [p for p in listed or [] if isinstance(p, Mapping) and p.get("name") and (_int(p.get("goals")) or 0) >= SCORER_GOALS]
    return max(scorers, key=lambda p: _int(p.get("goals")) or 0, default=None)


def _team(content: Mapping[str, Any], side: str) -> str | None:
    name = _obj(_obj(content.get("fixture")).get(side)).get("name")
    return str(name) if name else None


def _outcome_team(content: Mapping[str, Any], outcome: str) -> str | None:
    return _team(content, outcome) if outcome in SIDES else None


# ── the forecast, as the reader may see it ─────────────────────────────────────────────────────────────────────────

def _likely(m: ForecastMarket) -> tuple[str, float] | None:
    best = next((o for o in m.outcomes if o.likely), None)
    if best is None:
        return None
    outcome = OUTCOMES.get((m.market, best.selection))
    p = _num(best.probability, 6)  # IA-589 (UX): as the forecast's own block gives it - 0.52496 rounded to 0.525 here was «53 %» beside its «52 %»
    return (outcome, p) if outcome is not None and p is not None else None


def _line(m: ForecastMarket) -> str | None:
    return f"{float(m.line):g}" if m.market == "OU" else None


# ── the sections ──────────────────────────────────────────────────────────────────────────────────────────────────

def rivalry(content: Mapping[str, Any]) -> dict[str, str]:
    """IA-531: the derby or the clásico the match is, as the list of the ones that have a name calls it (``fbi.competitions.rivalries``):
    ``rivalry`` (``derby`` or ``classic``) and its name with its article, ``rivalry_es`` («el derbi sevillano») and ``rivalry_en`` ("the
    Seville derby"); empty for any other match, and for a packet of before the list, whose mark only said the two grounds share a city."""
    named = _obj(_obj(_obj(content.get("dossier")).get("context")).get("rivalry"))
    if named.get("kind") not in rivalries.KINDS or not named.get("es") or not named.get("en"):
        return {}
    return {"rivalry": str(named["kind"]), "rivalry_es": str(named["es"]), "rivalry_en": str(named["en"])}


def match_kind(content: Mapping[str, Any]) -> str | None:
    """What sort of match the dossier says it is: a final, the second leg of a tie, a knockout, a friendly, a derby or a clásico (the
    first that applies, in that order); None for an ordinary league match."""
    ctx = _obj(_obj(content.get("dossier")).get("context"))
    return ("final" if ctx.get("final") else "second_leg" if ctx.get("second_leg") else
            "knockout" if ctx.get("knockout") else "friendly" if ctx.get("friendly") else rivalry(content).get("rivalry"))


GENERIC_STAGES: Final = frozenset({"regular season", "league stage", "league phase", "group stage"})
"""IA-294: the provider's generic English names of a round-robin stage, never told as such («jornada Regular Season - 15»)."""


def round_params(label: str | None) -> dict[str, Any]:
    """IA-294 (UX, 5-dic-2026: «jornada Regular Season - 15» in a reader's text): a round of a round-robin is told as its match day -
    ``match_day`` and, when the stage has a name of its own («Apertura», «Clausura»), ``stage``; the provider's label stays in ``round``
    only for a round that is not a match day of a league («Round of 16», «Apertura - Quarter-finals»). A match day of a group stage also
    says ``group_stage: True``. Pure."""
    if not label:
        return {"round": None}
    day = stages.match_day_of(label)
    stage = stages.stage_of(label)
    role = stages.classify(stage, numbered=True).role
    if day is None or role not in ("league", "group"):
        return {"round": label}
    out: dict[str, Any] = {"round": None, "match_day": day,
                           "stage": None if stage.strip().lower() in GENERIC_STAGES else stage}
    if role == "group" and "group" in stage.lower():  # the Champions League's «League Stage» is one table, not groups
        out["group_stage"] = True
    return out


def summary(r: Reading, content: Mapping[str, Any], markets: Sequence[ForecastMarket], forecast_code: str | None) -> None:
    fixture = _obj(content.get("fixture"))
    if fixture.get("competition"):
        r.add("summary", "match_intro", "packet:fixture", competition=str(fixture["competition"]),
              **round_params(str(fixture["round"]) if fixture.get("round") else None),
              neutral=bool(fixture.get("neutral")) or None)
    kind = match_kind(content)
    if kind is not None:
        r.add("summary", "match_kind", "packet:dossier.context", kind=kind, **rivalry(content))
    result = next((m for m in markets if m.market == "1X2"), None)
    likely = _likely(result) if result is not None else None
    if result is not None and likely is not None:
        outcome, p = likely
        r.add("summary", "expected_result", "forecast:1X2", outcome=outcome, team=_outcome_team(content, outcome),
              probability=p, calibrated=result.calibration == "CALIBRATED")
    elif forecast_code is not None:
        r.add("summary", "forecast_missing", "forecast", reason=forecast_code)


def _same_zone(zone: Any, other: Any, place: Any, other_place: Any) -> bool:
    """IA-300: the zone next to the team's is of the SAME kind as its own (a relegation play-off above direct relegation, the Europa
    League below the Champions League) and nothing tells them apart - stakes-v5 alone, or two equal places. Its distance is not a fact a
    reader can be told: the readers' chronicles of 4-5 Dec 2026 said «Dinamo Makhachkala es 13.º, en zona de descenso» and «a cinco
    puntos por encima de la zona de descenso» of the same team. With stakes-v6 on and two different places it stays («a 1 punto por
    encima de la Europa League»)."""
    if zone is None or zone != other:
        return False
    return not (place in PLACE_CODES and other_place in PLACE_CODES and place != other_place)


NAMED_ABROAD: Final = frozenset({"ucl", "uel", "uecl", "libertadores", "sudamericana", "concacaf_cl", "leagues_cup", "afc_cl", "caf_cl"})
"""IA-365: the international places of stakes-v6 whose competition the provider names (``fbi.narrative.job.TABLE_COMPETITIONS``);
``continental`` is one it does not name («Qualifying», «Play-offs»)."""


def _abroad_apart(zone: Any, other: Any, place: Any, other_place: Any) -> bool:
    """IA-365: a distance between two international places of stakes-v6 that the chronicle never tells (``fbi.narrative.job.side_table``,
    ``other_place``), so neither does the reading. Between a place the provider does not name (``continental``) and one it names, either
    way: the unnamed one may lead to the same competition - Ligue 1's 4th («Qualifying») goes to the Champions League qualifiers in
    2027/28, and with the places on, the reading of 13-dic-2026 gave «Lyon está a 1 punto de los puestos de Champions League» of the 4th.
    And to the unnamed places from a side that holds an international place itself, not a play-off for one: «Monaco le saca 1 punto a
    las plazas internacionales» of the 5th, in the Europa League places. Nor, in either mode, from the title zone to an international
    one, below it: the title leads abroad too, and the chronicle tells the leader's lead over the second, never that margin - «Union St.
    Gilloise le saca 4 puntos a los puestos de Champions League» of the leader of Belgium, who goes to its league phase."""
    if zone == "title" and other == "europe":
        return True
    if zone != "europe" or other != "europe":
        return False
    if place == "continental" and other_place in NAMED_ABROAD:
        return True
    return place in PLACE_CODES and place != "playoff" and other_place == "continental"


MAX_GAP: Final = 9
"""IA-370: the farthest distance to a zone the reading gives - the chronicle's own (``fbi.narrative.job.MAX_GAP``; a test keeps them
equal)."""
NEAR_MARGIN: Final = 6
"""IA-370: the widest margin over the relegation zone given of a side in no zone (``fbi.narrative.job.NEAR_MARGIN``)."""
UP_FROM_NO_ZONE: Final = frozenset({"promotion", "europe", "playoff"})
"""IA-370: the zones a side in none is told its distance to - the way up of its table, and the next phase of its own competition
(IA-368)."""


def _untold_distance(*, up: bool, zone: Any, other: Any, gap: int, rank: int | None, leader_gap: int | None) -> bool:
    """IA-370 (UX, 13-dic-2026, with the places on): «Gaziantep FK (17.º) está en puestos de descenso directo» and «Gaziantep FK está a
    21 puntos de los puestos de Conference League» - true, and in the key figures its only «puntos a la zona» was «21 a Conference
    League», as if a side in the relegation places were after an international one. The reading gives the distances the chronicle
    tells (``fbi.narrative.job.side_table``), with the same rules: up to ``MAX_GAP`` points; never across the table (a side in a zone
    only the distance to a zone of its own kind, two places of it; a side in no zone, up to its table's way up or next phase, and down
    only to the relegation zone within ``NEAR_MARGIN``); to the title zone only the leader's distance for certain (the side is 2nd, or
    stakes-v6 gives the same ``leader_gap``); nothing below the title zone. Only facts go: the zone, the position and the fight stay."""
    if gap > MAX_GAP:
        return True
    if up:
        if other == "title":
            return not (rank == 2 or (leader_gap is not None and leader_gap == gap))
        return other not in UP_FROM_NO_ZONE if zone is None else bool(other != zone)
    if zone == "title":
        return True
    if zone is None:
        return not (other == "relegation" and gap <= NEAR_MARGIN)
    return bool(other != zone)


def not_started(content: Mapping[str, Any], side: str) -> bool:
    """IA-352: the side has no match and no point in its table yet - its row of the packet's ``standings`` says so. A phase that starts
    with the points of the one before it (a championship group's) has a table from its first day; a packet that does not say how many
    matches is read as before."""
    row = _obj(_obj(content.get("standings")).get(side))
    return _int(row.get("played")) == 0 and not _int(row.get("points"))


part_ranked_anew = ctx.part_ranked_anew
"""IA-352: whether a side's table is a lower part of a split league whose positions may be the part's own (``fbi.ai.context``)."""


def context(r: Reading, content: Mapping[str, Any]) -> None:
    """What the match is worth to each side, the tie it belongs to, what each result does to the table and the calendar.

    IA-352 (11-dic-2026): a side with no match and no point in its table yet has no fact of it (``not_started``): before the first
    match a table's order comes from no result, and «es 1.º, en plazas internacionales» was a position nobody had won. And in a lower
    part of a split league whose positions may be the part's own, a zone is told without its position (``part_ranked_anew``) and the
    places each result of the match would leave the sides in (``table_after``) are not told: «queda entre el 1.º y el 2.º» would be
    read of the 7th and the 8th of a league.

    IA-365 (13-dic-2026): the distances are the ones the chronicle can tell (``fbi.narrative.job.side_table``). None of a side for which
    nothing can change any more (``pressure: settled``): «Tromso está a 4 puntos de los puestos de Conference League» beside «Tromso ya
    no se juega nada en la tabla», with one round to play and three points to win. And none between two places the chronicle does not
    tell apart (``_abroad_apart``): with the places on, an international place the provider does not name and one it names, or the
    unnamed ones from an international place; in either mode, the title zone and an international one below it.

    IA-370 (13-dic-2026): and with the chronicle's other rules too (``_untold_distance``): up to nine points, never across the table, the
    margin over relegation of a side in no zone up to six, the title only the leader's distance. «Gaziantep FK está a 21 puntos de los
    puestos de Conference League», of a side in the relegation places, is not given.

    IA-390 (UX, 15-dic-2026): a distance carries the side's position too (``rank``, as ``stakes_zone`` does, and None where the position
    is not told, IA-352): the web's «Cifras clave» read the position only from ``stakes_zone``, so a side in no zone - Colchester, 22nd,
    «con 0 puntos de margen sobre el descenso directo» - showed «—»."""
    stakes = _obj(content.get("stakes"))
    v6 = ctx.places_mode() == "on"  # IA-267: with FBI_CONTEXT_PLACES=on the facts carry the concrete places of stakes-v6
    for side in SIDES:
        s = _obj(stakes.get(side))
        team, ref = _team(content, side), f"packet:stakes.{side}"
        rank = _int(s.get("rank"))
        if not_started(content, side):
            continue  # IA-352: a side with no match and no point in its table yet has no place in it to tell
        if rank is not None and part_ranked_anew(_obj(_obj(content.get("standings")).get(side)), rank):
            rank = None  # IA-352: the 5th of a relegation group counted from 1 is not the 5th of its league
        p = _obj(s.get("places")) if v6 else {}
        extra = ({"place": p.get("place")} if p.get("place") in PLACE_CODES else {})
        if s.get("zone") in ZONES:
            r.add("context", "stakes_zone", ref, side=side, team=team, rank=rank, zone=str(s["zone"]), **extra)
        pressure = p.get("pressure") if p.get("pressure") in PRESSURES else s.get("pressure")
        moves = pressure != "settled"  # IA-365: a side for which nothing can change has no distance to tell
        own = s.get("zone") if s.get("zone") in ZONES else None
        told = {"zone": own, "rank": _int(s.get("rank")), "leader_gap": _int(p.get("leader_gap"))}  # IA-370
        if moves and (gap := _int(s.get("gap_up"))) is not None and s.get("zone_above") in ZONES \
                and not _same_zone(s.get("zone"), s.get("zone_above"), p.get("place"), p.get("place_above")) \
                and not _abroad_apart(s.get("zone"), s.get("zone_above"), p.get("place"), p.get("place_above")) \
                and not _untold_distance(up=True, other=s.get("zone_above"), gap=gap, **told):
            above = {"place": p["place_above"]} if p.get("place_above") in PLACE_CODES else {}
            r.add("context", "stakes_gap_up", ref, side=side, team=team, rank=rank, gap=gap, zone=str(s["zone_above"]), **above)
        if moves and (gap := _int(s.get("gap_down"))) is not None and s.get("zone_below") in ZONES \
                and not _same_zone(s.get("zone"), s.get("zone_below"), p.get("place"), p.get("place_below")) \
                and not _abroad_apart(s.get("zone"), s.get("zone_below"), p.get("place"), p.get("place_below")) \
                and not _untold_distance(up=False, other=s.get("zone_below"), gap=gap, **told):
            below = {"place": p["place_below"]} if p.get("place_below") in PLACE_CODES else {}
            r.add("context", "stakes_gap_down", ref, side=side, team=team, rank=rank, gap=gap, zone=str(s["zone_below"]), **below)
        if pressure in PRESSURES:
            more: dict[str, Any] = {}
            if p:
                if p.get("pressure_place") in PLACE_CODES:
                    more["place"] = p["pressure_place"]
                if p.get("title_race") and (lg := _int(p.get("leader_gap"))) is not None:
                    more["leader_gap"] = lg
                    if (lead := _int(p.get("lead"))) is not None:
                        more["lead"] = lead
            r.add("context", "stakes_pressure", ref, side=side, team=team, pressure=str(pressure), **more)
    second = _obj(_obj(_obj(content.get("dossier")).get("context")).get("second_leg"))
    first_home, first_away = _int(second.get("first_leg_score_home_side")), _int(second.get("first_leg_score_away_side"))
    if first_home is not None and first_away is not None:
        r.add("context", "first_leg", "packet:dossier.context.second_leg", home_goals=first_home, away_goals=first_away)
    outlook = _obj(_obj(_obj(content.get("phase")).get("tie")).get("outlook"))
    ahead, level = (_int(outlook.get("home_side_ahead_if_home_margin_at_least")),
                    _int(outlook.get("level_if_home_margin_is")))
    if outlook.get("kind") == "second_leg" and ahead is not None and level is not None:
        r.add("context", "tie_outlook", "packet:phase.tie.outlook", ahead_from=ahead, level_at=level,
              home=_team(content, "home"), away=_team(content, "away"))
    table = _obj(_obj(content.get("scenarios")).get("table"))
    after = _obj(table.get("after"))
    anew = any(part_ranked_anew(_obj(_obj(content.get("standings")).get(side)), rank) for side in SIDES
               if (rank := _int(_obj(stakes.get(side)).get("rank"))) is not None)  # IA-352: places of a part counted from 1
    if after and not table.get("unavailable") and not anew:
        for result in ("home_win", "draw", "away_win"):
            entry = _obj(after.get(result))
            h, a = _obj(entry.get("home")), _obj(entry.get("away"))
            hp, ap = _int(h.get("points")), _int(a.get("points"))
            if hp is None or ap is None:
                continue
            r.add("context", "table_after", "packet:scenarios.table", result=result,
                  home=_team(content, "home"), home_points=hp, home_best=_int(h.get("rank_best")),
                  home_worst=_int(h.get("rank_worst")),
                  away=_team(content, "away"), away_points=ap, away_best=_int(a.get("rank_best")),
                  away_worst=_int(a.get("rank_worst")))
    schedule = _obj(content.get("schedule"))
    complete = bool(_obj(schedule.get("calendar")).get("complete"))
    for side in SIDES:
        s = _obj(schedule.get(side))
        team, ref = _team(content, side), f"packet:schedule.{side}"
        rest = _num(s.get("rest_days"), 1)
        if rest is not None:
            r.add("context", "rest_days", ref, side=side, team=team, days=rest,
                  matches_14d=_int(s.get("matches_last_14d")), at_most=not complete)
        nxt = _obj(s.get("next_match"))
        days = _num(nxt.get("days_after"), 1)
        if days is not None and days <= NEXT_MATCH_DAYS:
            r.add("context", "next_match", f"{ref}.next_match", side=side, team=team, days=days,
                  competition=str(nxt["competition"]) if nxt.get("competition") else None)


Marks = Mapping[str, Mapping[int, Sequence[str]]]
"""IA-282: the Bajas tab's marks of the match's absences, by side and provider player id (``center.absence_marks``)."""
MARK_ORDER: Final = ("keeper", "scorer", "starter")
ABSENCE_MARKS_SWITCH: Final = "FBI_ABSENCE_MARKS"


def absence_marks_mode(env: Mapping[str, str] | None = None) -> Literal["off", "shadow", "on"]:
    """IA-282 (C-13, second part): ``off`` (default, any other word) - the key absences of the reading are the packet's (``key``,
    ``fbi.ai.context.importance``); ``shadow`` - still the packet's, and a reading where the Bajas tab's marks would name other players is
    logged (``reading.absence_marks_shadow``); ``on`` - the key absences are the players the tab marks (keeper, scorer, starter), each with
    its marks. ``on`` changes the reading's facts, and so its hash: the readers' chronicle of a match with absences is written again once."""
    word = (os.environ if env is None else env).get(ABSENCE_MARKS_SWITCH, "off").strip().lower()
    return "on" if word == "on" else "shadow" if word == "shadow" else "off"


def _marked(listed: Sequence[Mapping[str, Any]], marks: Mapping[int, Sequence[str]]) -> list[tuple[str, list[str]]]:
    """The listed absences the tab marks, keeper first, then scorer, then starter; the packet's order otherwise. The fact carries each
    player's first mark (``marks``, aligned with ``players``)."""
    found = []
    for i, p in enumerate(listed):
        pid = _int(p.get("player_id"))
        m = [x for x in MARK_ORDER if pid is not None and x in (marks.get(pid) or ())]
        if m and p.get("name"):
            found.append((min(MARK_ORDER.index(x) for x in m), i, spelled(p["name"]), m))
    return [(name, m) for _, _, name, m in sorted(found)]


def data(r: Reading, content: Mapping[str, Any], marks: Marks | None = None) -> None:
    teams = _obj(_obj(content.get("dossier")).get("teams"))
    for side in SIDES:
        team = _team(content, side)
        f = as_ended.form_of(content, side)  # IA-529: as they ended, extra time and all, like the record and the runs below
        n = _int(f.get("n"))
        if n and f.get("sequence"):
            r.add("data", "form", f"packet:form.{side}", side=side, team=team, sequence=str(f["sequence"])[-6:], n=n,
                  ppg=_num(f.get("ppg")), goals_for=_num(f.get("gf_pg")), goals_against=_num(f.get("ga_pg")))
        d = _obj(teams.get(side))
        venue = as_ended.venue_of(content, side)
        vn = _int(venue.get("n"))
        if vn:
            r.add("data", "venue_record", f"packet:dossier.teams.{side}", side=side, team=team, n=vn,
                  wins=_int(venue.get("wins")) or 0, draws=_int(venue.get("draws")) or 0,
                  losses=_int(venue.get("losses")) or 0)
        everything = _obj(d.get("all"))
        xg_for, xg_against = _num(everything.get("xg_for")), _num(everything.get("xg_against"))
        counted = _obj(_obj(content.get("stats")).get(side))  # IA-416: the matches the averages are of, among those with statistics
        with_xg, with_stats = _int(counted.get("n_xg")), _int(counted.get("n"))
        if xg_for is not None and xg_against is not None and with_xg is not None and with_stats is not None \
                and with_xg >= XG_MIN_MATCHES and 2 * with_xg >= with_stats:
            r.add("data", "xg", f"packet:dossier.teams.{side}", side=side, team=team, xg_for=xg_for,
                  xg_against=xg_against, n=with_xg)
        streaks = as_ended.streaks_of(content, side)
        if (unbeaten := _int(streaks.get("unbeaten")) or 0) >= STREAK_MIN:
            r.add("data", "streak_unbeaten", f"packet:dossier.teams.{side}", side=side, team=team, n=unbeaten)
        elif (winless := _int(streaks.get("winless")) or 0) >= STREAK_MIN:
            r.add("data", "streak_winless", f"packet:dossier.teams.{side}", side=side, team=team, n=winless)
    h2h = _obj(content.get("h2h"))
    record = _obj(h2h.get("record"))
    meetings = _int(record.get("n"))
    if meetings:
        r.add("data", "h2h", "packet:h2h", n=meetings, n_effective=_num(h2h.get("n_effective"), 1),
              home=_team(content, "home"), home_wins=_int(record.get("home_side_wins")) or 0,
              draws=_int(record.get("draws")) or 0, away=_team(content, "away"),
              away_wins=_int(record.get("away_side_wins")) or 0)
    players = _obj(_obj(content.get("dossier")).get("players"))
    absences = _obj(content.get("absences"))
    for side in SIDES:
        team = _team(content, side)
        top = recent_scorer(players.get(side))
        if top is not None:
            r.add("data", "top_scorer", f"packet:dossier.players.{side}", side=side, team=team, player=spelled(top["name"]),
                  goals=_int(top.get("goals")) or 0, minutes=_int(top.get("minutes")), matches=_int(top.get("apps")))
        listed = [p for p in _obj(absences.get(side)).get("players") or [] if isinstance(p, Mapping) and not absence_word.not_told(p.get("type"), p.get("reason"))]
        if marks is not None:
            marked = _marked(listed, marks.get(side) or {})
            if marked:
                r.add("data", "key_absences", f"packet:absences.{side}", side=side, team=team, count=len(marked),
                      players=[n for n, _ in marked][:MAX_PLAYERS], marks=[m[0] for _, m in marked][:MAX_PLAYERS])
            continue
        key = [spelled(p["name"]) for p in listed if p.get("key") and p.get("name")]
        if key:
            r.add("data", "key_absences", f"packet:absences.{side}", side=side, team=team, count=len(key),
                  players=key[:MAX_PLAYERS])


def market(r: Reading, content: Mapping[str, Any]) -> None:
    block = _obj(content.get("market"))
    selections = [s for s in block.get("selections") or [] if isinstance(s, Mapping)]
    if not block.get("observed") or not selections:
        r.add("market", "market_unpriced", "packet:market")
        return
    result = [(s, OUTCOMES.get(("1X2", str(s.get("selection"))))) for s in selections if s.get("market") == "1X2"]
    priced = [(s, o, p) for s, o in result if o is not None and (p := _num(s.get("p_fair"), 3)) is not None]
    if priced:
        s, outcome, p = max(priced, key=lambda x: x[2])
        r.add("market", "market_favourite", "packet:market.1X2", outcome=outcome, team=_outcome_team(content, outcome),
              probability=p, bookmakers=_int(s.get("n_bookmakers")))
        moves = [(o, opening, p) for s, o, p in priced
                 if (opening := _num(s.get("opening_p_fair"), 3)) is not None and abs(p - opening) >= MOVE_MIN]
        if moves:
            outcome, opening, now = max(moves, key=lambda x: abs(x[2] - x[1]))
            r.add("market", "market_moved", "packet:market.1X2", outcome=outcome, team=_outcome_team(content, outcome),
                  opening=opening, now=now)
    totals = [(s, o, p) for s in selections
              if s.get("market") == "OU" and _num(s.get("line"), 2) == 2.5
              and (o := OUTCOMES.get(("OU", str(s.get("selection"))))) is not None
              and (p := _num(s.get("p_fair"), 3)) is not None]
    if totals:
        _, outcome, p = max(totals, key=lambda x: x[2])
        r.add("market", "market_total", "packet:market.OU", outcome=outcome, line="2.5", probability=p)


HOUSES_SAY: Final[tuple[tuple[str, Decimal, tuple[str, ...]], ...]] = (("1X2", Decimal(0), ("Home", "Draw", "Away")), ("OU", Decimal("2.5"), ("Over", "Under")))
"""What the section of the market tells of the houses: who wins and the 2.5 goals."""
OF_NOW: Final = "prices:"
"""Where a sentence of the houses comes from when it is of the prices in force and not of the packet."""
Said = Mapping[tuple[str, str, Decimal], tuple[float, int]]
"""By (market, selection, line): what the houses give it together, without their margin, and how many they are."""


def _as_mercados(p: float) -> float:
    """To three decimals, and always the whole percentage Mercados writes of it: 73.496 is 73 % there, and rounded to 0.735 first it would be 74 %."""
    whole = fx.pct_int(p)
    return near if fx.pct_int(near := round(p, 3)) == whole else whole / 100


def with_the_houses_of_now(block: Mapping[str, Any], said: Said) -> tuple[dict[str, Any], frozenset[str]] | None:
    """The market of a packet with what the houses say NOW in the place of what they said at its last capture, and of which markets: each whole, or as it was. What it opened at is
    kept. None: they say nothing of either now. Pure."""
    kept = [s for s in block.get("selections") or [] if isinstance(s, Mapping)]
    fresh: set[str] = set()
    for name, line, outcomes in HOUSES_SAY:
        told = {o: said[name, o, line] for o in outcomes if (name, o, line) in said}
        if len(told) < len(outcomes):
            continue
        before = {str(s.get("selection")): s for s in kept if s.get("market") == name and (name == "1X2" or _num(s.get("line"), 2) == float(line))}
        kept = [s for s in kept if not any(s is b for b in before.values())]
        kept += [{"market": name, "selection": o, "line": float(line), **before.get(o, {}), "p_fair": _as_mercados(p), "n_bookmakers": n} for o, (p, n) in told.items()]
        fresh.add(name)
    return ({**block, "observed": True, "selections": kept}, frozenset(fresh)) if fresh else None


def risks(r: Reading, content: Mapping[str, Any], missing: Sequence[str], markets: Sequence[ForecastMarket], *,
          packet: bool, pre_match: bool) -> None:
    if not packet:
        r.add("risks", "no_context_yet", "packet")
    else:
        if pre_match and not _obj(content.get("lineups")).get("confirmed"):
            r.add("risks", "lineups_unconfirmed", "packet:lineups")
        flags = [str(f) for f in _obj(content.get("schedule")).get("flags") or []]
        for side in SIDES:
            if f"{side}_short_rest" in flags:
                r.add("risks", "short_rest", "packet:schedule.flags", side=side, team=_team(content, side))
            if f"{side}_rest_disadvantage" in flags:
                r.add("risks", "rest_disadvantage", "packet:schedule.flags", side=side, team=_team(content, side))
        evidence = [e for e in content.get("evidence") or [] if isinstance(e, Mapping)]
        told = [e.get("told") or e.get("status") for e in evidence]  # IA-554: as sure as a reader is told each one is
        contradictory = sum(1 for s in told if s == "CONTRADICTORY")
        rumours = sum(1 for s in told if s == "RUMOR")
        if contradictory:
            r.add("risks", "contradictory_news", "packet:evidence", count=contradictory)
        if rumours:
            r.add("risks", "rumours", "packet:evidence", count=rumours)
        if not evidence:
            r.add("risks", "no_external_info", "packet:evidence")
        h2h = _obj(content.get("h2h"))
        meetings = _int(_obj(h2h.get("record")).get("n")) or _int(h2h.get("n")) or 0
        if meetings and h2h.get("relevance") in ("nula", "baja"):
            r.add("risks", "h2h_weak", "packet:h2h", n=meetings, n_effective=_num(h2h.get("n_effective"), 1))
        quality = _obj(_obj(content.get("quality")).get("competition_score")).get("class")
        if quality in NOT_FIT:
            r.add("risks", "data_not_fit", "packet:quality")
        unchecked: list[str] = [b for b in CHECKABLE if b in set(missing)]
        if unchecked:
            r.add("risks", "not_checked", "packet:missing", blocks=unchecked)
    uncalibrated: list[str] = [m.market for m in markets if m.calibration == "UNCALIBRATED"]
    if uncalibrated:
        r.add("risks", "uncalibrated", "forecast", markets=uncalibrated)
    if not r.sections["risks"]:
        # never empty (plan, section 26): when nothing stands out, say what the reading could not see
        r.add("risks", "none_found", "packet")


def conclusion(r: Reading, content: Mapping[str, Any], markets: Sequence[ForecastMarket], forecast_code: str | None) -> None:
    quality = _obj(_obj(content.get("quality")).get("competition_score")).get("class")
    if quality in NOT_FIT or forecast_code == "data_not_fit":
        r.add("conclusion", "description_only", "packet:quality")
    for m in markets:
        likely = _likely(m)
        if likely is None:
            continue
        outcome, p = likely
        r.add("conclusion", "likely", f"forecast:{m.market}", market=m.market, outcome=outcome,
              team=_outcome_team(content, outcome), line=_line(m), probability=p,
              calibrated=m.calibration == "CALIBRATED")
    if not markets and forecast_code not in (None, "data_not_fit", "hidden"):  # hidden by the owner: not "there is none"
        r.add("conclusion", "no_forecast", "forecast", reason=forecast_code)


def build(content: Mapping[str, Any], missing: Sequence[str], markets: Sequence[ForecastMarket], *,
          forecast_code: str | None, packet: bool, pre_match: bool, marks: Marks | None = None) -> Reading:
    """The reading of one match from its packet's ``content`` (empty when there is no packet) and the forecast a reader may
    see. Pure: every fact is a value the inputs already hold."""
    r = Reading()
    summary(r, content, markets, forecast_code)
    if packet:
        context(r, content)
        data(r, content, marks)
        market(r, content)
    risks(r, content, missing, markets, packet=packet, pre_match=pre_match)
    conclusion(r, content, markets, forecast_code)
    return r


HEADLINE_KINDS: Final = frozenset({"final", "second_leg", "knockout", "derby", "classic", "friendly"})
"""The kinds of match the web has a line for in a list. IA-531 left the clásico out until it had one: UX-412 wrote it, with the match's name."""


def headline(content: Mapping[str, Any]) -> Fact | None:
    """One line of the reading for a list of matches (Home, plan section 24): what the match is about - a final, a second leg,
    a knockout, what a side is fighting for - or nothing when the packet says none of it."""
    r = Reading()
    summary(r, content, [], None)
    kind = next((f for f in r.sections["summary"] if f.code == "match_kind"), None)
    if kind is not None and kind.params["kind"] in HEADLINE_KINDS:
        return kind
    context(r, content)
    return next((f for f in r.sections["context"] if f.code == "stakes_pressure" and f.params.get("pressure") != "settled"),
                None)


GLANCE_CONTEXT: Final = ("stakes_pressure", "first_leg", "tie_outlook", "stakes_zone", "stakes_gap_up", "stakes_gap_down",
                         "rest_days", "next_match")
"""What Home's «Contexto» tells of a match (plan section 24, block 5: what is at stake - the table or the tie -, the rest and
the next match), in this order. The table after each result (three long lines) stays in the match's own reading."""


@dataclass(frozen=True)
class Glance:
    """A match in a list (Home): its one line and the facts of its context."""

    headline: Fact | None
    context: list[Fact]
    kind: str | None = None
    """``match_kind``: a final, a second leg, a knockout, a friendly, a derby, a clásico (None: an ordinary match)."""


def glance(content: Mapping[str, Any]) -> Glance:
    r = Reading()
    context(r, content)
    facts = sorted((f for f in r.sections["context"] if f.code in GLANCE_CONTEXT), key=lambda f: GLANCE_CONTEXT.index(f.code))
    return Glance(headline(content), facts, match_kind(content))


# ── reading it from the database ──────────────────────────────────────────────────────────────────────────────────

FIXTURE_SQL = """
SELECT f.id, f.kickoff_at, f.status_group, f.home_team_id, f.away_team_id, th.name AS home_name, ta.name AS away_name,
       c.name AS competition, c.provider_league_id AS league_id, c.type AS competition_type, c.competition_type AS competition_kind, cs.season,
       lc.injuries AS covers_injuries, th.is_national AS home_is_national
  FROM core.fixtures f
  JOIN core.teams th ON th.id = f.home_team_id
  JOIN core.teams ta ON ta.id = f.away_team_id
  JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
  JOIN core.competitions c ON c.id = cs.competition_id
  LEFT JOIN raw.league_coverage lc ON lc.provider = 'api_football' AND lc.provider_league_id = c.provider_league_id
                                  AND lc.season = cs.season
 WHERE f.id = %(f)s
"""

PACKET_BLOCKS: Final = ("fixture", "phase", "stakes", "standings", "scenarios", "table_moves", "table_secured", "table_enough", "table_games",
                        "table_record", "table_form", "market_form", "count_form", "match_stakes", "form", "as_ended", "schedule", "calendar_notes", "h2h",
                        "absences", "absence_causes", "lineups", "market", "quality")
"""The blocks of the packet a reading is built from. IA-352: ``standings`` too - each side's row of its table (``not_started`` reads
its matches played and its points). IA-354: ``table_moves``, which no fact of the reading comes from - the chronicle's story reads it
(``fbi.api.services.story.move_facts``), and the API tells the story's identity. IA-376: ``table_secured`` the same way
(``fbi.api.services.story.secured_facts``), IA-389 ``table_enough`` (``fbi.api.services.story.enough_facts``), IA-515 ``table_games``
(``fbi.api.services.story.games_facts``), IA-517 ``match_stakes`` (``fbi.api.services.story.stakes_facts``), IA-520
``calendar_notes`` (``fbi.api.services.story.calendar_facts``) and IA-521 ``table_record`` (``fbi.api.services.story.record_facts``).
IA-529: ``as_ended``, the form, the record at a ground and the runs as the matches ended (``data``). IA-534: ``table_form``
(``fbi.api.services.story.form_facts``). IA-538: ``market_form`` (``fbi.api.services.story.market_facts``). IA-590: ``count_form`` (``fbi.api.services.story.count_facts``).
IA-587: ``absence_causes`` (``fbi.api.services.story.absence_facts``)."""
PACKET_SQL = (
    "SELECT p.id AS packet_id, p.as_of, p.missing, "
    + ", ".join(f"p.content->'{b}' AS {b}" for b in PACKET_BLOCKS)
    + """,
       jsonb_build_object('teams', p.content->'dossier'->'teams', 'players', p.content->'dossier'->'players',
                          'context', p.content->'dossier'->'context',
                          'tactics', jsonb_build_object(
                              'home', jsonb_build_object('formations', p.content->'dossier'->'tactics'->'home'->'formations'),
                              'away', jsonb_build_object('formations', p.content->'dossier'->'tactics'->'away'->'formations'))) AS dossier,
       jsonb_build_object('home', jsonb_build_object('n', p.content->'stats'->'home'->'n', 'n_xg', p.content->'stats'->'home'->'n_xg'),
                          'away', jsonb_build_object('n', p.content->'stats'->'away'->'n', 'n_xg', p.content->'stats'->'away'->'n_xg'))
         AS stats,
       CASE WHEN jsonb_typeof(p.content->'evidence') = 'array'
            THEN (SELECT coalesce(jsonb_agg(jsonb_build_object('status', e->'status', 'id', e->'id', 'kind', e->'kind',
                                                               'told', """ + news_certainty.TOLD_SQL.format(packet="p", item="e") + """,
                                                               'side', e->'side', 'origin', e->'origin',
                                                               'claim_md5', md5(e->>'claim'))), '[]'::jsonb)
                    FROM jsonb_array_elements(p.content->'evidence') e)
            ELSE '[]'::jsonb END AS evidence
  FROM ai.match_packets p
 WHERE p.fixture_id = %(f)s AND p.as_of <= %(at)s
 ORDER BY p.as_of DESC, p.id DESC LIMIT 1
""")
"""The newest packet of the match, only the blocks a reading uses: of the outside evidence, its status, its id, its kind, its
side, its origin and the md5 of its claim (what tells one item from another) and nothing else - no claim, no source, no link
reaches this process. IA-554: and ``told``, the status a reader is told of the item (``fbi.ai.news_certainty``: by the measured
record of its source and the official matchday list) - what the reading counts its rumours by. ``status`` stays the one the packet's
``evidence`` carries, and it is the one the STORY's identity holds (``fbi.api.services.story.news_keys``): a chronicle is shown while
its story is the story of now, and neither the day the record came, nor a source that starts to fail, nor the official list confirming an
absence an hour before kick-off may take a chronicle from a reader - only a new piece of news, or one the list disproved, does. IA-416: of ``stats``, only how many of each side's last ten matches have statistics (``n``) and expected goals
(``n_xg``). IA-521: of the dossier's ``tactics``, only each side's formations - no fact of the reading comes from them; the
chronicle's story reads them (``fbi.api.services.story.formation_facts``)."""


MOVED: Final = timedelta(hours=24)
"""IA-520: a packet built for a kick-off further than this from the one its match has now is the packet of another date."""


def built_for_another_date(packet_fixture: Any, kickoff: datetime) -> bool:
    """IA-520: WHETHER A PACKET WAS BUILT FOR ANOTHER DATE OF ITS MATCH. A packet is built for a kick-off: its table, each side's rest,
    its last results and its next match are those of that day. When the match is moved, the packet stays until the match is near
    enough to be built again - on 23-dic-2026 three matches of the UAE's Pro League moved from the end of October to 29-dic still had
    the packet of October as their newest, and their reading told October's table and «3,9 días de descanso» for a match two months
    later. Such a packet is not read (``reading_basis``, ``glances``): the match has no reading until it has a packet of its date, as
    any match too far ahead to have one. By the kick-off the packet's own ``fixture`` block says; a packet that does not say it is
    read as before. An hour's move - a television slot - is the same day's match."""
    said = _obj(packet_fixture).get("kickoff_at")
    if not isinstance(said, str):
        return False
    try:
        then = datetime.fromisoformat(said)
    except ValueError:
        return False
    return then.tzinfo is not None and kickoff.tzinfo is not None and abs(then - kickoff) > MOVED


def users_may_see() -> bool:
    return user_switch(USERS_SWITCH, default=True)


GLANCES_SQL = """
SELECT w.id AS fixture_id, f.kickoff_at, p.fixture, p.stakes, p.phase, p.schedule, p.dossier
  FROM unnest(%(ids)s::bigint[]) AS w(id)
  JOIN core.fixtures f ON f.id = w.id
  CROSS JOIN LATERAL (
    SELECT p.content->'fixture' AS fixture, p.content->'stakes' AS stakes, p.content->'phase' AS phase,
           p.content->'schedule' AS schedule, jsonb_build_object('context', p.content->'dossier'->'context') AS dossier
      FROM ai.match_packets p
     WHERE p.fixture_id = w.id AND p.as_of <= %(at)s
     ORDER BY p.as_of DESC, p.id DESC
     LIMIT 1) p
"""
"""The newest packet of each match, one per match through its index (``fixture_id, as_of DESC, id DESC``): packets are kept
as they are rebuilt - about 50 per match in production on 26 Oct 2026, 29,713 (299 MB) for the 600 matches of Home's window -
and a DISTINCT ON over all of them took longer than the API's 10 s (UX A13's baseline). IA-520: with the match's kick-off as it stands
now, to leave out a packet built for another date (``built_for_another_date``)."""
GLANCE_BLOCKS: Final = ("fixture", "stakes", "phase", "schedule", "dossier")


def glances(conn: Conn, fixture_ids: list[int], *, at: datetime | None = None) -> dict[int, Glance]:
    """For a list of matches (Home): which have a reading with context (a key per match with a packet), its one line
    (``headline``; None when the packet says nothing that stands out) and its context. Empty while readers do not see the
    reading."""
    if not fixture_ids or not users_may_see():
        return {}
    return {int(r["fixture_id"]): glance({k: r[k] for k in GLANCE_BLOCKS if r.get(k) is not None})
            for r in fetch_all(conn, GLANCES_SQL, {"ids": fixture_ids, "at": at or now()})
            if not built_for_another_date(r.get("fixture"), r["kickoff_at"])}  # IA-520


LEG_SQL = """
SELECT w.i - 1 AS leg, w.id AS fixture_id, p.fixture, p.stakes, p.absences, p.as_ended, p.dossier
  FROM unnest(%(ids)s::bigint[], %(ats)s::timestamptz[]) WITH ORDINALITY AS w(id, at, i)
  JOIN core.fixtures f ON f.id = w.id
  CROSS JOIN LATERAL (
    SELECT p.content->'fixture' AS fixture, p.content->'stakes' AS stakes, p.content->'absences' AS absences,
           p.content->'as_ended' AS as_ended, jsonb_build_object('teams', p.content->'dossier'->'teams') AS dossier
      FROM ai.match_packets p
     WHERE p.fixture_id = w.id AND p.as_of <= LEAST(w.at, f.kickoff_at)
     ORDER BY p.as_of DESC, p.id DESC
     LIMIT 1) p
"""
"""The newest packet of each leg known before the leg was chosen and before its match's kick-off (a parlay's leg is explained
with what was known when it entered the parlay, never with a packet built later - IA-250), only the blocks a leg's line uses:
one per leg through the packets' index."""

LEG_CODES: Final = ("streak_unbeaten", "key_absences", "streak_winless", "stakes_pressure")
"""The facts a leg may be explained with, in this order: a run without defeat of the side the leg is on, the key players the
other side is missing, a run without a win of the other side, and what the side the leg is on is playing for."""
LEG_STAKES: Final = frozenset({"title", "europe", "relegation", "promotion"})


def selected_side(market_key: str, selection: str) -> str | None:
    """The side of the match a selection backs: the home or the away win, or the double chance that holds it with the draw
    («1X», «X2»). None for every other selection - a draw, a total, both teams to score, «12» -: no side is backed, and
    nothing is said about one."""
    if market_key == "1X2":
        return {"Home": "home", "Away": "away"}.get(selection)
    if market_key == "DC":
        return {"1X": "home", "X2": "away"}.get(selection)
    return None


def leg_reason(content: Mapping[str, Any], market_key: str, selection: str, marks: Marks | None = None) -> Fact | None:
    """One fact of the match's reading that stands behind a parlay leg, or None: the reading is not asked to say more than it
    knows. For a selection that backs a side - see ``selected_side`` -, the first of: a run of four or more matches without
    defeat of that side; a key player out for the other side; a run without a win of the other side; what the side plays
    for (title, Europe, relegation or promotion). The facts are the reading's own, with its own rules and templates."""
    side = selected_side(market_key, selection)
    if side is None:
        return None
    other = "away" if side == "home" else "home"
    r = Reading()
    data(r, content, marks)
    context(r, content)
    found = [f for section in ("data", "context") for f in r.sections[section]]
    wanted = (("streak_unbeaten", side), ("key_absences", other), ("streak_winless", other), ("stakes_pressure", side))
    for code, who in wanted:
        for f in found:
            if f.code != code or f.params.get("side") != who:
                continue
            if code == "stakes_pressure" and f.params.get("pressure") not in LEG_STAKES:
                continue
            return _capped(f, content)
    return None


STREAK_CODES: Final = frozenset({"streak_unbeaten", "streak_winless"})


def _capped(fact: Fact, content: Mapping[str, Any]) -> Fact:
    """A run that fills the whole window the dossier looks at (ten of ten matches) is «at least» that long, not exactly: the
    dossier cannot see further back. The fact then carries ``at_least`` so the line can say so (IA-250); every other fact, and a
    run shorter than the window, is returned as it is."""
    if fact.code not in STREAK_CODES:
        return fact
    team = _obj(_obj(_obj(content.get("dossier")).get("teams")).get(str(fact.params.get("side"))))
    window, n = _int(team.get("n")), _int(fact.params.get("n"))
    if window and n is not None and n >= window:
        return Fact(fact.code, {**fact.params, "at_least": True}, fact.ref)
    return fact


def leg_reasons(conn: Conn, legs: Sequence[tuple[Any, ...]], *, at: datetime | None = None) -> dict[int, Fact]:
    """The line of why of each parlay leg (fixture id, market, selection and, optionally, the moment the leg was chosen), keyed by
    its position in ``legs``: only the legs for which the match's reading has a fact. Each leg is explained with the newest packet
    known before it was chosen (``at`` or now when the moment is not given) and before the kick-off. Empty while readers do not see
    the reading."""
    if not legs or not users_may_see():
        return {}
    default = at or now()
    ids = [int(leg[0]) for leg in legs]
    ats = [leg[3] if len(leg) > 3 and leg[3] is not None else default for leg in legs]
    packets = {int(r["leg"]): {k: r[k] for k in ("fixture", "stakes", "absences", "as_ended", "dossier") if r.get(k) is not None}
               for r in fetch_all(conn, LEG_SQL, {"ids": ids, "ats": ats})}
    marks: dict[int, Marks] = {}
    if absence_marks_mode() == "on":
        from fbi.api.services import center

        marks = {f: center.absence_marks(conn, f) for f in sorted(set(ids))}
    out: dict[int, Fact] = {}
    for i, leg in enumerate(legs):
        content = packets.get(i)
        fact = None if content is None else leg_reason(content, str(leg[1]), str(leg[2]), marks.get(int(leg[0])))
        if fact is not None:
            out[i] = fact
    return out


def _forecast(conn: Conn, fixture_id: int, at: datetime | None) -> tuple[list[ForecastMarket], str | None, datetime | None]:
    """The forecast as a reader may see it (never the preview): its markets, or why there are none, and when it was said."""
    env = forecast_service.match_forecast(conn, fixture_id, preview=False, at=at, counts=False)
    if env.status is not DataStatus.OK or env.data is None:
        return [], "hidden", None
    section = env.data.forecast
    if section.status is not DataStatus.OK:
        return [], section.code or "no_forecast_yet", None
    return list(section.data), None, max((m.known_at for m in section.data), default=None)


def _sections(r: Reading) -> list[ReadingSection]:
    return [ReadingSection(key=k, facts=[ReadingFact(code=f.code, params=f.params, ref=f.ref) for f in r.sections[k]])
            for k in SECTIONS if r.sections[k]]


@dataclass(frozen=True)
class Basis:
    """A match's reading at a moment and what it was built from: the packet (its id, its moment, the blocks read) and the
    forecast a reader may see. The narrative is written from it (``fbi.ai.user_narrative``) and shown against it."""

    fixture: Mapping[str, Any]
    packet_id: int | None
    data_at: datetime | None
    forecast_at: datetime | None
    content: dict[str, Any]
    missing: list[str]
    sections: list[ReadingSection]

    @property
    def hash(self) -> str:
        return reading_hash(self.sections)


def reading_hash(sections: Sequence[ReadingSection]) -> str:
    """The identity of a reading's facts: the same codes, parameters and references in the same order give the same hash. A
    narrative carries the hash of the facts it was written from."""
    body = {"v": VERSION, "sections": [s.model_dump(mode="json") for s in sections]}
    return hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                                     default=str).encode()).hexdigest()


def _absence_marks(conn: Conn, fixture_id: int, content: Mapping[str, Any]) -> Marks | None:
    """IA-282: the tab's marks with ``FBI_ABSENCE_MARKS=on``; in ``shadow`` the reading keeps the packet's key absences and a difference
    is only logged. None (the packet's rule) otherwise, and for a match without absences in its packet."""
    word = absence_marks_mode()
    if word == "off" or not any(_obj(_obj(content.get("absences")).get(s)).get("players") for s in SIDES):
        return None
    from fbi.api.services import center

    marks = center.absence_marks(conn, fixture_id)
    if word == "on":
        return marks
    before, after = Reading(), Reading()
    data(before, content)
    data(after, content, marks)
    old = {(f.params.get("side"), str(f.params.get("players"))) for f in before.sections["data"] if f.code == "key_absences"}
    new = {(f.params.get("side"), str(f.params.get("players"))) for f in after.sections["data"] if f.code == "key_absences"}
    if old != new:
        log.info("reading.absence_marks_shadow", fixture_id=fixture_id, packet=len(old), tab=len(new))
    return None


def reading_basis(conn: Conn, fixture_id: int, *, at: datetime | None = None,
                  fixture: Mapping[str, Any] | None = None) -> Basis:
    """The reading of a match as a reader gets it at ``at`` (now by default), whatever the switches say; 404 for an unknown
    match. ``fixture``: its row of ``FIXTURE_SQL`` when the caller has read it already. IA-520: from the newest packet built for
    the match's date as it stands (``built_for_another_date``)."""
    fixture = fixture if fixture is not None else fetch_one(conn, FIXTURE_SQL, {"f": fixture_id})
    if fixture is None:
        raise ApiError(404, "not_found", "no such fixture")
    moment = min(at or now(), fixture["kickoff_at"])  # IA-261: never a packet built after kick-off
    row = fetch_one(conn, PACKET_SQL, {"f": fixture_id, "at": moment})
    if row is not None and built_for_another_date(row.get("fixture"), fixture["kickoff_at"]):
        row = None  # IA-520: the packet of another date of the match is not this match's: no reading until it has its own
    content: dict[str, Any] = {}
    missing: list[str] = []
    if row is not None:
        content = {b: row[b] for b in (*PACKET_BLOCKS, "dossier", "stats", "evidence") if row.get(b) is not None}
        missing = [str(m) for m in row.get("missing") or []]
        # IA-533: what the packet says it lacks and whether the provider gives absences in this competition (its own flag of the season;
        # None: not known), for the story (``story.gap_facts``)
        content["missing"] = sorted(missing)
        content["coverage"] = {"injuries": fixture.get("covers_injuries")}
    # the names a reader knows, even without a packet
    fx = dict(_obj(content.get("fixture")))
    fx.setdefault("competition", fixture["competition"])
    fx.setdefault("home", {"name": fixture["home_name"]})
    fx.setdefault("away", {"name": fixture["away_name"]})
    content["fixture"] = fx
    markets, code, forecast_at = _forecast(conn, fixture_id, at)
    marks = _absence_marks(conn, fixture_id, content) if row is not None else None
    reading = build(content, missing, markets, forecast_code=code, packet=row is not None,
                    pre_match=fixture["status_group"] == "scheduled", marks=marks)
    return Basis(fixture=fixture, packet_id=None if row is None else int(row["packet_id"]),
                 data_at=None if row is None else row["as_of"], forecast_at=forecast_at, content=content, missing=missing,
                 sections=_sections(reading))


def narrative_mode() -> NarrativeMode:
    """``FBI_USER_NARRATIVE``: ``on`` (or 1, true, yes) - readers see the narrative; ``shadow`` - the job writes it and only the
    Admin Console's preview shows it; anything else, the line absent included - off."""
    raw = (environment().get(NARRATIVE_SWITCH) or "").strip().lower()
    if raw == "shadow":
        return "shadow"
    return "on" if raw in ON else "off"


def _known_paragraph(section: Any) -> bool:
    """IA-535: a paragraph of a stored chronicle this version of the contract has a key for. One it has not - a chronicle written by
    a newer version, read after going back to this one - is left out, and the rest of the chronicle is shown: before, an unknown key
    hid the whole chronicle."""
    return not isinstance(section, Mapping) or section.get("key") in get_args(NarrativeKey)


def basic_mode() -> NarrativeMode:
    """``FBI_USER_NARRATIVE_BASIC`` (IA-343): ``shadow`` - the readers' job also writes the basic chronicle of each match and only the
    Admin Console's preview shows it; ``on`` - a reader whose match has no chronicle is shown its basic one; anything else, the line
    absent included - off: nothing is written. It only counts while ``FBI_USER_NARRATIVE`` lets the job run."""
    raw = (environment().get(BASIC_SWITCH) or "").strip().lower()
    if raw == "shadow":
        return "shadow"
    return "on" if raw in ON else "off"


def markets_mode() -> Literal["off", "on"]:
    """``FBI_NARRATIVE_MARKETS`` (IA-535): ``on`` - the chronicles written from then on, and the ones a reader is shown once they are
    judged again, carry the paragraph of the markets to watch; anything else, the line absent included - off: nothing of it is written."""
    return "on" if (environment().get(MARKETS_SWITCH) or "").strip().lower() in ON else "off"


def outlook_mode() -> Literal["off", "on"]:
    """``FBI_NARRATIVE_OUTLOOK`` (IA-546): ``on`` - the chronicles written from then on, and the ones a reader is shown once they are
    judged again, close with what may be expected; anything else, the line absent included - off: nothing of it is written."""
    return "on" if (environment().get(OUTLOOK_SWITCH) or "").strip().lower() in ON else "off"


def news_mode() -> Literal["off", "on"]:
    """``FBI_NARRATIVE_NEWS`` (IA-569): ``on`` - the chronicles written from then on, and the ones a reader is shown once they are
    judged again, tell the news of the match and the absences carried from an earlier one, placed by the code; anything else, the
    line absent included - off: nothing of it is read or written."""
    return "on" if (environment().get(NEWS_SWITCH) or "").strip().lower() in ON else "off"


def voice_mode() -> Literal["off", "on"]:
    """``FBI_NARRATIVE_VOICE`` (IA-540): ``on`` - the chronicles written from then on are written in the voice; anything else, the
    line absent included - off: they are written as before."""
    return "on" if (environment().get(VOICE_SWITCH) or "").strip().lower() in ON else "off"


NARRATIVE_SQL = """
SELECT id, created_at, data_at, version, content FROM ai.user_narratives
 WHERE fixture_id = %(f)s AND status = 'ok' AND version = %(version)s AND reading_hash = %(hash)s
 ORDER BY created_at DESC, id DESC LIMIT 1
"""
"""The newest chronicle written from THIS story: ``reading_hash`` holds the hash of the story it was written from
(``fbi.api.services.story``), whatever packet it was written from - the data of a match are rebuilt every few minutes and the
story is not."""
KEPT_SQL = """
SELECT id, created_at, data_at, version, content, reading_hash FROM ai.user_narratives
 WHERE fixture_id = %(f)s AND status = 'ok' AND version = %(version)s AND created_at <= %(kickoff)s AND data_at <= %(kickoff)s
 ORDER BY created_at DESC, id DESC LIMIT 1
"""
"""IA-261: once the match has started, the newest chronicle written BEFORE kick-off from data of before kick-off, even when the
last pre-match data told a slightly different story. PrediGol's pre-match analysis must never vanish when the whistle goes: it is
kept as it was written, labelled as such (``kept_from_before_kickoff``), and nothing that happened after kick-off is ever in it. IA-589
(UX, 24-dic-2026): it is the FIRST one looked for once the match has started - 28 matches of ten days were shown another one, written while
they were played."""

PREVIOUS_SQL = """
WITH newest AS (
    SELECT DISTINCT ON (version, reading_hash) id, created_at, data_at, version, reading_hash, status, content
      FROM ai.user_narratives WHERE fixture_id = %(f)s AND version = ANY(%(versions)s)
     ORDER BY version, reading_hash, created_at DESC, id DESC)
SELECT id, created_at, data_at, version, content FROM newest n
 WHERE n.status = 'ok' AND NOT (n.content ? 'withdrawn')
   AND NOT EXISTS (SELECT 1 FROM newest x WHERE x.reading_hash = %(hash)s AND x.version = %(basic)s)
 ORDER BY n.created_at DESC, (n.version = %(full)s) DESC, n.id DESC LIMIT 1
"""
"""IA-589 (UX, 24-dic-2026: «casi una hora sin crónica»): while the match has a story nothing has been written for yet, the chronicle of the
story before it. The job reads the packets every ten minutes and a start of the worker takes it two or three passes to read them all: on
27-dic-2026 at 05:17 UTC 9 of the 38 matches of the day had none, one of them 47 minutes from its kick-off. Not once the code has answered
the new story - it refused it, or took its chronicle back: nothing else is coming - and never a chronicle the checks took back."""


def started(fixture: Mapping[str, Any], at: datetime | None = None) -> bool:
    """Has the match left the «before kick-off» phase (in play, over, or past its kick-off time)?"""
    return fixture.get("status_group") != "scheduled" or (at or now()) >= fixture["kickoff_at"]


def story_hash(conn: Conn, basis: Basis) -> str | None:
    """The identity of the story the newest packet tells now, or None while there is no packet or the match has no story to tell
    (a side without its last results). Lazy: the story module reads this one."""
    from fbi.api.services import story

    if basis.packet_id is None or basis.data_at is None:
        return None
    told = story.story_of(conn, content=basis.content, home_id=int(basis.fixture["home_team_id"]),
                          away_id=int(basis.fixture["away_team_id"]), kickoff=basis.fixture["kickoff_at"],
                          data_at=basis.data_at)
    return told.hash if told.caps or told.brief else None  # IA-532: a thin story with a brief chronicle has an identity too


def _sides(row: Mapping[str, Any]) -> side_names.Marks:
    """The marks («W», «U21») the two sides of a match carry (IA-613)."""
    return side_names.marks(str(row.get("home_name") or ""), str(row.get("away_name") or ""), national=bool(row.get("home_is_national")))


def _as_told(section: Any, *, spanish: bool, sides: side_names.Marks | None = None) -> Any:
    """A paragraph of a stored chronicle as a reader is told it: the outlets by their name and not by their address (IA-595), a women's or an age-group side
    by the name of its page (``side_names``, IA-613), and in Spanish the words of football of Colombia (``said_here``, IA-588), whoever wrote it and
    whenever; what is stored, and what the checks read, stays as it was written."""
    if not isinstance(section, Mapping):
        return section

    def told(text: str) -> str:
        text = side_names.told(named(text), sides or side_names.Marks(), spanish=spanish)
        return said_here(text) if spanish else text

    return {**section, "sentences": [{**s, "text": told(str(s["text"]))} if isinstance(s, Mapping) and s.get("text") else s
                                     for s in section.get("sentences") or []]}


def _outlets(raw: Any) -> list[NarrativeSource]:
    """The outlets a stored chronicle tells, each by its name and once (IA-595): two addresses of one outlet are one line of «Fuentes»."""
    found = [NarrativeSource.model_validate(x) for x in raw or []]
    return [NarrativeSource(name=n) for n in dict.fromkeys(named(s.name) for s in found)]


def narrative_for(conn: Conn, basis: Basis, *, preview: bool) -> ReadingNarrative | None:
    """The validated chronicle of this very story, when the reader may see it: readers only with the switch ``on``, the Admin
    Console's preview whenever one exists. A stored narrative that does not read as the contract says is not shown (logged). It
    is shown while the story it was written from is the story the data tell now; when a new absence, a new result or a new piece of
    news has changed it, the one before is shown, and says so (``refreshing``), for the minutes the new one takes (IA-589)."""
    if basis.packet_id is None or not (preview or narrative_mode() == "on"):
        return None
    told = story_hash(conn, basis)
    row, kept, refreshing = None, False, False
    basic = preview or basic_mode() == "on"  # IA-343: the chronicle the code writes, when there is none of the model's to show
    versions = (NARRATIVE_VERSION, BASIC_NARRATIVE_VERSION) if basic else (NARRATIVE_VERSION,)
    begun = started(basis.fixture)
    for before, version in [*((True, v) for v in versions if begun), *((False, v) for v in versions if told is not None)]:
        if before:
            row = fetch_one(conn, KEPT_SQL, {"f": int(basis.fixture["id"]), "version": version,
                                             "kickoff": basis.fixture["kickoff_at"]})
            kept = row is not None and row["reading_hash"] != told
        else:
            row = fetch_one(conn, NARRATIVE_SQL, {"f": int(basis.fixture["id"]), "version": version, "hash": told})
        if row is not None and not (isinstance(row["content"], Mapping) and row["content"].get("withdrawn")):
            break
        row, kept = None, False  # nothing of this version, or a chronicle the checks took back (IA-340): the next one
    if row is None and told is not None and basic and not begun:
        row = fetch_one(conn, PREVIOUS_SQL, {"f": int(basis.fixture["id"]), "versions": [NARRATIVE_VERSION, BASIC_NARRATIVE_VERSION],
                                             "full": NARRATIVE_VERSION, "basic": BASIC_NARRATIVE_VERSION, "hash": told})
        refreshing = row is not None
    if row is None:
        return None
    content = row["content"] if isinstance(row["content"], Mapping) else {}
    try:
        nobody = [str(x) for x in (basis.fixture.get("home_name"), basis.fixture.get("away_name"), basis.fixture.get("competition")) if x]
        nobody += [str(x["name"]) for x in content.get("sources") or [] if isinstance(x, Mapping) and x.get("name")]
        es, en = told_once(content.get("es") or [], content.get("en") or [], nobody)  # IA-589: an absence is told once
        sides = _sides(basis.fixture)
        shown = ReadingNarrative(
            version=str(row["version"]), written_at=row["created_at"], data_at=row["data_at"],
            es=[NarrativeSection.model_validate(_as_told(x, spanish=True, sides=sides)) for x in es if _known_paragraph(x)],
            en=[NarrativeSection.model_validate(_as_told(x, spanish=False, sides=sides)) for x in en if _known_paragraph(x)],
            sources=_outlets(content.get("sources")), kept_from_before_kickoff=kept,
            refreshing=refreshing,
            level="basic" if row["version"] == BASIC_NARRATIVE_VERSION else "full")
    except ValidationError as exc:
        log.error("reading.narrative_unreadable", narrative_id=row["id"], errors=len(exc.errors()))
        return None
    if not shown.es and not shown.en:
        return None  # IA-340: a chronicle the checks took back (``fbi.narrative.job.recheck``): the reader keeps the facts
    fx = _obj(basis.content.get("fixture"))
    text = " ".join(s.text for lang in (shown.es, shown.en) for sec in lang for s in sec.sentences)
    wrong = names_europe_wrongly(text, str(fx.get("competition_country") or "") or None,
                                 names=(str(fx.get("competition") or ""), str(basis.fixture["competition"] or "")))
    if wrong is not None:
        # IA-262: a chronicle written before the guard that calls a South American (or other non-European) competition's places
        # «European» is not shown; the reader keeps the facts.
        log.warning("reading.narrative_wrong_continent", narrative_id=row["id"], word=wrong)
        return None
    return shown


BEFORE_MANY_SQL: Final = """
SELECT DISTINCT ON (n.fixture_id) n.fixture_id, n.content, c.name AS competition, c.country, h.name AS home_name, a.name AS away_name,
       h.is_national AS home_is_national
  FROM ai.user_narratives n
  JOIN core.fixtures f ON f.id = n.fixture_id
  JOIN core.teams h ON h.id = f.home_team_id
  JOIN core.teams a ON a.id = f.away_team_id
  JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
  JOIN core.competitions c ON c.id = cs.competition_id
 WHERE n.fixture_id = ANY(%(ids)s) AND n.status = 'ok' AND n.version = %(version)s
   AND n.created_at <= f.kickoff_at AND n.data_at <= f.kickoff_at
 ORDER BY n.fixture_id, n.created_at DESC, n.id DESC
"""
"""IA-280 (C-05): for several matches at once, the chronicle IA-261 keeps after kick-off (``KEPT_SQL``'s rule)."""


def _first_summary(content: Any, sides: side_names.Marks | None = None) -> tuple[str, str] | None:
    def first(lang: str) -> str | None:
        for raw in (content or {}).get(lang) or []:
            if isinstance(raw, Mapping) and raw.get("key") == "summary" and raw.get("sentences"):
                head = raw["sentences"][0]
                return str(head.get("text")) if isinstance(head, Mapping) and head.get("text") else None
        return None

    es, en = first("es"), first("en")
    of = sides or side_names.Marks()
    return (said_here(side_names.told(named(es), of)), side_names.told(named(en), of, spanish=False)) if es and en else None


def first_summary_before_kickoff(conn: Conn, fixture_ids: Sequence[int]) -> dict[int, tuple[str, str]]:
    """IA-280 (C-05): the first sentence (es, en) of the summary of the readers' chronicle written before each match's kick-off, for
    Inicio's «Partidos relevantes». A chronicle the continent guard (IA-262) would not show is skipped, as in ``match_reading``."""
    if not fixture_ids:
        return {}
    out: dict[int, tuple[str, str]] = {}
    for r in fetch_all(conn, BEFORE_MANY_SQL, {"ids": list(fixture_ids), "version": NARRATIVE_VERSION}):
        first = _first_summary(r["content"] if isinstance(r["content"], Mapping) else {}, _sides(r))
        if first is None:
            continue
        if names_europe_wrongly(" ".join(first), str(r["country"] or "") or None, names=(str(r["competition"] or ""),)) is not None:
            continue
        out[int(r["fixture_id"])] = first
    return out


NarrativeState = Literal["written", "pending", "insufficient"]


def narrative_state(conn: Conn, basis: Basis, narrative: ReadingNarrative | None, *, preview: bool) -> NarrativeState | None:
    """IA-366: whether the match's chronicle can be shown (``MatchReading.narrative_state``). ``written`` with ``narrative``;
    ``insufficient`` when the match has no story to tell - a side lacks its last results and nothing else of it can be checked
    (``story.Story.insufficient``; IA-532: with something to check it gets the code's brief chronicle), so neither the model's
    chronicle nor the code's (IA-343) is written; ``pending`` for any other match with a packet. None while the readers'
    chronicle is off, and for a match with no packet yet: PrediGol has not gathered its context, which says nothing of its data.
    The story is read again only for a match with no chronicle to show."""
    if not (preview or narrative_mode() == "on"):
        return None
    if narrative is not None:
        return "written"
    if basis.packet_id is None or basis.data_at is None:
        return None
    from fbi.api.services import story

    told = story.story_of(conn, content=basis.content, home_id=int(basis.fixture["home_team_id"]),
                          away_id=int(basis.fixture["away_team_id"]), kickoff=basis.fixture["kickoff_at"], data_at=basis.data_at)
    return "insufficient" if told.insufficient is not None else "pending"  # IA-532: a thin story may have its brief chronicle to come


def sections_now(conn: Conn, basis: Basis, *, at: datetime | None = None) -> list[ReadingSection]:
    """The sections of the analysis as its page shows them (IA-714): what the houses say is of the prices in force, as in the Mercados of the same match and in its pick, and not of the
    packet, whose prices are those of the last capture (some 24, 12, 6 and 3 hours before the match, and none after). On 1 January 2027 9 of the 110 sentences of this kind of the 60
    matches of the next 30 hours were two points or more from what Mercados said at that same moment, and one said 49 % where it said 55 %.

    Only what is shown: the facts the chronicle is written from and the hash of the reading stay with the packet. Before the match alone, and never with prices asked after ``at``."""
    moment = at or now()
    if basis.packet_id is None or basis.fixture["status_group"] != "scheduled" or moment >= basis.fixture["kickoff_at"]:
        return basis.sections
    found = in_force.book(conn, int(basis.fixture["id"]))
    if found is None or found.in_force.checked_at is None or found.in_force.checked_at > moment:
        return basis.sections
    quotes = [q for q in in_force.unify(found.quotes) if q.period == "FT" and q.subject == "match"]
    said = {(name, selection, line): (p, n) for name, _, _ in HOUSES_SAY
            for (selection, line), (p, n, _) in in_force.implied([q for q in quotes if q.market_key == name]).items()}
    told = with_the_houses_of_now(_obj(basis.content.get("market")), said)
    if told is None:
        return basis.sections
    block, fresh = told
    r = Reading()
    market(r, {**basis.content, "market": block})
    for i, f in enumerate(r.sections["market"]):
        if (name := f.ref.rpartition(".")[2]) in fresh:
            r.sections["market"][i] = Fact(f.code, f.params, f"{OF_NOW}{name}")
    shown = {s.key: s for s in (*basis.sections, *_sections(r))}
    return [shown[k] for k in SECTIONS if k in shown]


def match_reading(conn: Conn, fixture_id: int, *, preview: bool, at: datetime | None = None
                  ) -> Envelope[MatchReading | None]:
    fixture = fetch_one(conn, FIXTURE_SQL, {"f": fixture_id})
    if fixture is None:
        raise ApiError(404, "not_found", "no such fixture")
    if not preview and not users_may_see():
        return unavailable(None, "The structured reading is not shown to users yet.")
    from fbi.api.services import combinations  # it reads the story, which reads this module

    basis = reading_basis(conn, fixture_id, at=at, fixture=fixture)
    narrative = narrative_for(conn, basis, preview=preview)
    body = MatchReading(fixture_id=int(basis.fixture["id"]), version=VERSION, complete=basis.packet_id is not None,
                        data_at=basis.data_at, forecast_at=basis.forecast_at, sections=sections_now(conn, basis, at=at),
                        narrative=narrative, narrative_state=narrative_state(conn, basis, narrative, preview=preview),
                        combinations=combinations.match_combinations(conn, fixture_id, basis.content))
    newest = max((t for t in (basis.data_at, basis.forecast_at) if t is not None), default=None)
    return ok(body, data_as_of=newest)
