"""The chronicle by paragraphs, ``user-narrative-v4`` (IA-268, plan of the second audit, C-07). Born in SHADOW beside v3.

WHY. The second audit read the chronicle readers see (``user-narrative-v3``): a lead, a paragraph per side, the head-to-head and the
risks, three or four sentences each - short, and organised by team rather than by what a reader asks first: what is at stake, how they
come, who is missing, what the press says, what could go wrong. Bayern-Paderborn (3 Dec 2026) said «Bayern pelea plazas internacionales»
of the second in the table one point from the leader, and nothing the press had published.

WHAT IT IS. The same facts, the same news, the same checks, the same budget and the same model as v3 (``fbi.narrative.job``: every
sentence carries its references and is checked number by number, language by language; a refused chronicle keeps its passing sentences,
IA-264) - with a FIXED PLAN OF PARAGRAPHS instead of one per side:

* ``context`` - what the match is, each side's next match and the referee; at its end the code writes each side's place in the table,
  what this match would change in it and what each result of a second leg is worth (IA-351, IA-354, IA-339: ``job.code_told``) - the
  model is sent none of it since IA-355 (it was the source of the false places of the samples);
* ``form`` - how they arrive: results with score and opponent, runs, goals, top scorer, record at the venue;
* ``availability`` - who is out or in doubt, with the provider's reason, and the news about it;
* ``press`` - what the press published about the match (previews, a coach's press conference), ALWAYS attributed («según Marca»), in
  paraphrase: no literal quote until the owner's decision DM-08 on quoting;
* ``h2h`` - the last meetings;
* ``risks`` - what could go wrong, rumours and contradictions called what they are;
* ``closing`` - one or two sentences of what to watch, resting on facts already told: no news, no descriptive factor.

A match with no press to tell gets the BASIC edition (no ``press`` paragraph); with press, the ADVANCED one (``content.edition``). Every
paragraph has a ceiling from the facts it has; a paragraph without facts is not written.

ADDED CHECKS (never one taken away from v3): no quotation marks at all (paraphrase, DM-08); a ``press`` sentence cites a news item and
attributes it; news about the press never outside ``press`` or ``risks``; the ``closing`` cites no news and no descriptive factor.

SWITCH. ``FBI_USER_NARRATIVE_VERSION``: anything but ``shadow`` (default ``v3``) - nothing; ``shadow`` - after v3's own pass, the job
writes v4 for at most ``MAX_PER_RUN`` matches (``ai.user_narratives``, ``version = user-narrative-v4``). Readers keep reading v3
(``fbi.api.services.reading.NARRATIVE_VERSION``); turning v4 on for them is a separate activation, after the owner's sample.
"""

from __future__ import annotations

import os
import re
from collections.abc import Mapping
from dataclasses import replace
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any, Final, Literal

import httpx
import psycopg
import structlog
from psycopg.rows import dict_row, tuple_row
from pydantic import BaseModel, ConfigDict, ValidationError

from fbi.ai import user_budget
from fbi.ai.brief import descriptive_factor
from fbi.ai.config import AiSettings
from fbi.ai.providers.base import LlmProvider
from fbi.ai.usage import UsageLedger
from fbi.api.services import reading as reading_service
from fbi.api.services.story import CODE_ONLY, Fact
from fbi.narrative import job
from fbi.narrative.job import NarrativeInput, NewsItem, RunReport, SentenceOut

log = structlog.get_logger(__name__)

VERSION: Final = job.V4_VERSION
"""``user-narrative-v4``: one of the versions whose table the code writes (``job.TABLE_VERSIONS``, IA-355)."""
SWITCH: Final = "FBI_USER_NARRATIVE_VERSION"
SECTIONS: Final = ("context", "form", "availability", "press", "h2h", "risks", "closing")
MAX_PER_RUN: Final = 4
"""v4 calls in one run of the job, after v3's: about US$ 0.01 a run at most (v3 costs about US$ 0.003 a call)."""

CONTEXT_CODES: Final = frozenset({"match_intro", "match_kind", "first_leg", "tie_outlook", "stakes_zone", "stakes_gap_up",
                                  "stakes_gap_down", "stakes_pressure", "next_match", "referee"}) | CODE_ONLY
BY_CODE: Final = job.NOT_SENT | job.TABLE_CODES
"""IA-355: the facts of ``context`` the model is not sent - the table, what this match would change in it, the worth of a second leg. The
code writes them at the end of the paragraph (``job.code_told``), so they ask the model for no sentence."""
FORM_CODES: Final = frozenset({"form", "venue_record", "xg", "streak_unbeaten", "streak_winless", "top_scorer", "result"})
AVAILABILITY_CODES: Final = frozenset({"absence", "key_absences", "lineup"})
H2H_CODES: Final = frozenset({"h2h", "h2h_meeting"})
AVAILABILITY_NEWS: Final = frozenset({"injury", "suspension", "doubtful", "lineup"})
"""News kinds about whether a player will play: told in ``availability``; any other kind (a coach, a preview) is press."""
TOLD: Final = ("CONFIRMED", "PROBABLE")

Mode = Literal["off", "shadow"]


def mode(env: Mapping[str, str] | None = None) -> Mode:
    return "shadow" if (os.environ if env is None else env).get(SWITCH, "v3").strip().lower() == "shadow" else "off"


# ── what the model returns ────────────────────────────────────────────────────────────────────────────────────────────

class LanguageOutV4(BaseModel):
    model_config = ConfigDict(extra="forbid")
    context: list[SentenceOut]
    form: list[SentenceOut]
    availability: list[SentenceOut]
    press: list[SentenceOut]
    h2h: list[SentenceOut]
    risks: list[SentenceOut]
    closing: list[SentenceOut]


class NarrativeOutV4(BaseModel):
    model_config = ConfigDict(extra="forbid")
    es: LanguageOutV4
    en: LanguageOutV4
    news: list[job.NewsOut] = []


MAY_GO: Final = frozenset({"availability", "press", "h2h", "risks"})
"""IA-432: the paragraphs a stored v4 can be kept without when every sentence of theirs falls - many stories have none of them
(``plan``). The context (unless the code writes in it), the form and the closing cannot go: that chronicle is written again."""


def stored_out(content: Mapping[str, Any]) -> NarrativeOutV4 | None:
    """IA-432: a stored v4 read back as the answer it was - the sentences its model wrote, the code's own left out (``job.BY_CODE``):
    what ``job.rechecked`` judges again when its table alone changed (``job.carry``, IA-353) or its checks changed (IA-340)."""
    try:
        langs: dict[str, LanguageOutV4] = {}
        for lang in ("es", "en"):
            by_key = {str(sec.get("key")): sec.get("sentences") or [] for sec in content.get(lang) or [] if isinstance(sec, Mapping)}
            langs[lang] = LanguageOutV4(**{key: [SentenceOut(text=str(x["text"]), refs=[str(r) for r in x["refs"]])
                                                 for x in by_key.get(key, []) if x.get("by") != job.BY_CODE] for key in SECTIONS})
        return NarrativeOutV4(es=langs["es"], en=langs["en"])
    except (KeyError, TypeError, ValidationError):
        return None


def _language_schema() -> dict[str, Any]:
    return {"type": "object", "additionalProperties": False, "required": list(SECTIONS),
            "properties": {k: {"type": "array", "items": job._sentence_schema()} for k in SECTIONS}}


SCHEMA: Final[dict[str, Any]] = {
    "type": "object", "additionalProperties": False, "required": ["es", "en"],
    "properties": {"es": _language_schema(), "en": _language_schema()},
}


# ── the paragraph plan ────────────────────────────────────────────────────────────────────────────────────────────────

def section_of(code: str) -> str:
    if code in CONTEXT_CODES:
        return "context"
    if code in AVAILABILITY_CODES:
        return "availability"
    if code in H2H_CODES:
        return "h2h"
    return "form"


ABOUT_PLAYING: Final = re.compile(
    r"\b(?:convoca\w*|convocad\w*|lista|plantilla|disponib\w*|disponiv\w*|bajas?|lesion\w*|lesao|descartad\w*|once|titular\w*|"
    r"alineacion\w*|escalac\w*|onze|squad|available|availability|injur\w*|ruled out|line-?ups?|starting|kader|verletz\w*|aufstellung|"
    r"startelf|convocat\w*|infortun\w*|formazion\w*|titolar\w*)\b")
"""IA-313 (third v4 sample, 6-dic-2026): words of a claim that says who will or will not play, read on the folded claim. The extractor files
some of these as ``news`` («salvo Amaury García, Cruz Azul tendría toda su plantilla disponible», «Manu González y Morante se quedan
fuera de la lista»): they are availability, not press."""


def reads_as_availability(n: NewsItem) -> bool:
    """IA-313: a news item about whether players will play, whatever kind the extractor gave it."""
    return n.kind in AVAILABILITY_NEWS or (n.kind in ("news", "other") and ABOUT_PLAYING.search(job.fold(n.claim)) is not None)


def is_press(n: NewsItem) -> bool:
    """A news item the press paragraph tells: told (CONFIRMED or PROBABLE) and not about who plays. IA-313: before, a ``news`` item about
    the squad was press, the model rightly told it in availability, the check took it out and the press paragraph was left empty - 4 of
    the 8 refusals of the third v4 sample (LAB, 50 matches)."""
    return n.status in TOLD and not reads_as_availability(n)


FORM_HEADROOM: Final = 1
"""IA-285: the form paragraph is ASKED for one sentence less than it is allowed: on real calls (5-dic-2026) the model went one over its
limit in about one answer in four, and a paragraph one sentence long is not a less truthful one. Every other limit is told as checked."""
RESULTS_PER_SIDE: Final = 3
"""IA-285: the latest results of each side the form paragraph is given. With ten (five a side) the model wrote eight to ten sentences
against a limit of six and the chronicle was refused (real calls, 5-dic-2026); the form fact keeps the record of the last matches."""
_RESULT_REF: Final = re.compile(r"^P:results\.(?:home|away)\.(\d+)$")


def _older_result(f: Fact) -> bool:
    m = _RESULT_REF.match(f.ref)
    return f.code == "result" and m is not None and int(m.group(1)) > RESULTS_PER_SIDE


ONE_MEETING: Final = "IA-453"
"""IA-453 (the 13th v4 LAB sample, 17-dic-2026, 11:50 UTC): of 24 matches, the two whose head-to-head is ONE meeting (Bengaluru - East
Bengal II, AFC Hornchurch - Harrogate Town) were refused in both arms, attempt after attempt, for «En sus últimos 1 enfrentamientos…» /
"In their last 1 meetings…" - the words v4 gives the count (``V4_WORDS``: «en sus últimos [n] enfrentamientos») filled with n = 1, even
with the same words saying to tell one meeting as that match, and even after IA-448 refused it with that reason. The count of one meeting
says nothing its meeting does not (who won, the draw): with the meeting among the facts, v4's model is sent the meeting alone - in a
paragraph of one sentence (the second was a count again, or «Ese resultado es el único que se conoce… y solo describe ese partido»)."""


def _one_meeting_count(f: Fact, facts: tuple[Fact, ...]) -> bool:
    """IA-453 (``ONE_MEETING``): the head-to-head's count of a single meeting, when that meeting is itself a fact."""
    return f.code == "h2h" and f.params.get("n") == 1 and any(g.code == "h2h_meeting" for g in facts)


def plan(facts: tuple[Fact, ...], news: tuple[NewsItem, ...], v3_caps: Mapping[str, int]) -> tuple[tuple[Fact, ...], dict[str, int], str]:
    """The facts placed in v4's paragraphs, the most sentences each paragraph may have, and the edition. IA-355: ``context`` asks the
    model for what the match is, the first leg's score and what comes next (``next_match``, ``referee``) - never for the table, what
    the match would change in it or the worth of a second leg, which the code writes (``BY_CODE``). IA-453: a head-to-head of one meeting
    is that meeting (``ONE_MEETING``). Pure."""
    placed = tuple(replace(f, section=section_of(f.code)) for f in facts if not _older_result(f) and not _one_meeting_count(f, facts))
    codes = [f.code for f in placed]
    told = [c for c in codes if c not in BY_CODE]
    caps: dict[str, int] = {}
    if any(c in CONTEXT_CODES for c in told):
        ahead = 1 if any(c in ("next_match", "referee") for c in told) else 0
        caps["context"] = 1 + (1 if "first_leg" in told else 0) + ahead
    extras = sum(1 for c in codes if c in ("venue_record", "xg", "streak_unbeaten", "streak_winless", "top_scorer"))
    caps["form"] = min(8, 4 + min(4, extras))  # IA-285: ~20 form facts (ten results, runs, goals, scorer, venue) did not fit in 6
    absences = sum(1 for c in codes if c == "absence")
    availability_news = sum(1 for n in news if reads_as_availability(n) and n.status in TOLD)
    if absences or availability_news:
        caps["availability"] = min(4, 1 + min(3, absences + availability_news))
    press = sum(1 for n in news if is_press(n))
    if press:
        caps["press"] = min(3, press)
    if "h2h_meeting" in codes:
        caps["h2h"] = 2 if codes.count("h2h_meeting") > 1 or "h2h" in codes else 1  # IA-453: one meeting, one sentence
    if "risks" in v3_caps:
        caps["risks"] = 3
    caps["closing"] = 2
    ordered: dict[str, int] = {s: caps[s] for s in SECTIONS if s in caps}
    return placed, ordered, ("advanced" if press else "basic")


REFEREE_SAMPLE: Final = 10
"""Matches with statistics a referee's cards per match needs to be a fact (the sample is told with it)."""
EXTRA_GLOSSARY: Final[dict[str, str]] = {
    "next_match": "the team's next match after this one: [days_after] days later, in [competition], at home when [home] is true",
    "lineup": "the CONFIRMED starting line-up of the team: formation [formation], coach [coach] - tell it as confirmed, never as probable",
    "referee": "the referee of the match [referee], with [matches] matches in the provider's record; when [cards_per_match] is given, "
               "he shows that many cards per match over [with_stats] matches with statistics - always say the sample with it",
}
"""IA-268, second part (C-07, C-12): the facts v4 adds to the story - the next match of each side and the referee."""


def _obj(x: Any) -> Mapping[str, Any]:
    return x if isinstance(x, Mapping) else {}


def extra_facts(content: Mapping[str, Any]) -> list[Fact]:
    """The next match of each side (``schedule.<side>.next_match``) and the referee (``dossier.referee``) from the packet, as facts of the
    ``context`` paragraph. Only what the packet holds: no opponent the calendar does not name, no rate without its sample. Pure."""
    out: list[Fact] = []
    fixture = _obj(content.get("fixture"))
    schedule = _obj(content.get("schedule"))
    for side in ("home", "away"):
        nxt = _obj(_obj(schedule.get(side)).get("next_match"))
        days, comp = nxt.get("days_after"), nxt.get("competition")
        if isinstance(days, (int, float)) and not isinstance(days, bool) and days > 0 and comp:
            team = _obj(fixture.get(side)).get("name")
            out.append(Fact(f"P:schedule.{side}.next", "context", "next_match", {
                "side": side, "team": str(team) if team else None, "competition": str(comp)[:60], "days_after": round(float(days)),
                "home": bool(nxt.get("home"))}))
    ref = _obj(_obj(content.get("dossier")).get("referee"))
    name = ref.get("name") or fixture.get("referee")
    if name:
        params: dict[str, Any] = {"referee": str(name)[:60]}
        if isinstance(ref.get("matches"), int):
            params["matches"] = ref["matches"]
        with_stats, cards = ref.get("with_stats"), ref.get("cards_per_match")
        if isinstance(with_stats, int) and with_stats >= REFEREE_SAMPLE and isinstance(cards, (int, float)) and not isinstance(cards, bool):
            params["with_stats"], params["cards_per_match"] = with_stats, round(float(cards), 1)
        out.append(Fact("P:referee", "context", "referee", params))
    lineups = _obj(content.get("lineups"))
    if lineups.get("confirmed") is True:  # IA-268 (C-09): the confirmed eleven, a new fact - so a new input once it is known
        for side in ("home", "away"):
            block = _obj(lineups.get(side))
            if block.get("formation") or block.get("coach"):
                team = _obj(fixture.get(side)).get("name")
                out.append(Fact(f"P:lineups.{side}", "availability", "lineup", {
                    "side": side, "team": str(team) if team else None, "formation": str(block.get("formation") or "")[:10] or None,
                    "coach": str(block.get("coach") or "")[:60] or None}))
    return out


def build_input(conn: psycopg.Connection[Any], fixture_id: int, *, at: datetime) -> NarrativeInput | str:
    """v3's input re-planned in paragraphs, with the facts v4 adds (``extra_facts``), or why there is none (v3's own codes)."""
    base = job.build_input(conn, fixture_id, at=at)
    if isinstance(base, str):
        return base
    basis = reading_service.reading_basis(conn, fixture_id, at=at)
    added = tuple(extra_facts(basis.content)) if basis.content else ()
    # IA-355: the whole story, each side's position and what the match would change in the table included - the code writes them
    # (``job.code_told``) and the model is sent none of them (``NarrativeInput.not_sent``: v4 is one of ``job.TABLE_VERSIONS``)
    facts, caps, edition = plan(base.facts + added, base.news, base.caps)
    asked = {k: (v - FORM_HEADROOM if k == "form" and v > 4 else v) for k, v in caps.items()}
    return replace(base, facts=facts, caps=caps, version=VERSION, translate=False, edition=edition, asked=asked)


# ── the instruction ───────────────────────────────────────────────────────────────────────────────────────────────────

PLAN_TEXT: Final = (
    "PARAGRAPHS, in this order, only the keys of limits; any other is an empty list. Each is ONE flowing paragraph of as many "
    "sentences as its facts support and NEVER more than its limit - one sentence over the limit and the whole chronicle is refused; "
    "with more facts than sentences, keep the most telling and leave the rest out (two facts may share one sentence). Never pad.\n"
    "- context: what the match is (the competition, the round, the name of a derby or a clásico, the second leg of a tie), the first leg's "
    "score, and what comes "
    "next when the facts give it (each side's next match, the referee). Nothing of the table: PrediGol adds each side's place in it "
    "at the end of this paragraph.\n"
    "- form: how both sides arrive: their latest results with the score and the opponent, their runs, their goals, a player's goals in "
    "the latest matches, "
    "the record at this venue. Tell the home side first, then the away side, in about half of the limit each. EVERY sentence of form "
    "names the team it is about, or opens with «su» / «their» right after a sentence that names it (never «Lleva siete partidos sin "
    "ganar» on its own). Each side's results go from the latest "
    "backwards («su último resultado fue…; antes…; y antes…»), never «después» for an older one.\n"
    "- availability: who is out or in doubt on each side, with the cause as the provider gives it, and what the news say about who will "
    "or will not play - absences, the squad list, the line-up, whatever their kind - only news items whose status is CONFIRMED or "
    "PROBABLE (a PROBABLE one attributed).\n"
    "- press: what the press published about the match - a preview, a coach's press conference, a statement - from the news items "
    "that do not say who will or will not play AND whose status is CONFIRMED or PROBABLE. EVERY sentence cites its news item and names who says it («según Marca», «el "
    "técnico dijo en rueda de prensa, según Kicker», «according to Marca»). PARAPHRASE ONLY: never a literal quote, never quotation "
    "marks.\n"
    "- h2h: the last meetings between the two with their score, and what they show.\n"
    "- risks: what could go wrong as the facts show it: absences and doubts, a side without a win, news that are only probable, a "
    "rumour or a contradiction. Never invent a risk. A RUMOR or a CONTRADICTORY news item goes HERE and nowhere else, called what it "
    "is (rumor sin confirmar / unconfirmed rumour; informaciones contradictorias / conflicting reports).\n"
    "- closing: one or two sentences on what to watch in the match, resting ONLY on facts already told above (cite them): never a "
    "news item, never the head-to-head as a cause, never a prediction. A closing sentence cites ONLY codes of facts, never a news "
    "ref (E:...): what the news say was told in availability, press or risks.\n"
    "Every sentence tells football, never the data themselves («no aparece en el registro», «según los datos que se muestran») "
    "nor the text itself («según se ha descrito arriba»): a fact you do not have is left out. Each fact is told ONCE: never a second "
    "sentence that says again what an earlier one said (the same result, the same absence, the same meeting). In es, decimals "
    "take a comma (2,17 goles), never a point.\n\n"
)
"""IA-298 (LAB, 5-dic-2026, 50 real matches with IA-292's retry: 84 % kept, 0 invalid): of the 8 refused, the press and availability
paragraphs told RUMOR and CONTRADICTORY items, which only risks may tell, and the closing cited news. The rules that v3 already gives for
news are now said in the paragraph where they bite: press and availability tell only CONFIRMED and PROBABLE items, risks takes the rest,
and the closing cites only codes of facts."""
_START, _END = "SECTIONS, in this order", "STYLE."
OUTPUT_TEXT: Final = (
    "THE ANSWER'S SHAPE. Exactly two keys: es and en, nothing else at the top. es and en each have EXACTLY these seven keys and no "
    "other: " + ", ".join(SECTIONS) + " - an empty list for every key that is not in limits. Never another key inside es or en: no news, "
    "no placeholder, no key of another plan (summary, home, away, data). The news items of the input are only cited by their refs "
    "(E:...) inside the sentences.")
"""IA-283/IA-285: the common output guard refused most v4 answers for an extra key. Real calls of 5-dic-2026 (key names only, guard in
shadow for the diagnosis) showed which: a ``news`` list put inside es and en (the prompt asked for an empty news list beside them) and an
invented ``form_placeholder``. IA-285 takes news out of v4's answer altogether and names the forbidden keys."""


LAST_ONES: Final = "IA-418"
"""IA-418 (the two v4 samples of the LAB of 16-dic-2026, 48 matches, 65 attempts refused): the three refusals that came back most were
the model's own reading of what the code gives it - 12 attempts in 10 matches told a side's record at a ground as all its matches there
(«sus seis partidos como visitante»: IA-386; the record is of its LAST matches there), 11 in 9 told how many times the two have met
(«se han enfrentado ocho veces»: IA-381; the head-to-head is their last meetings PrediGol has) and 4 in 3 made the head-to-head a cause
(«así que…»: it is a DESCRIPTIVE factor). Each refused attempt costs a call, and one left in a paragraph that cannot do without it costs
the chronicle (2 of the 4 refused). The v4's words for those facts now say it as the checks read it - «en sus últimos [n]…» - and that the
record of a ground never goes in one sentence with a figure of every match (the second sample's ~10 sentences that read as the ground's
goals). Only v4 (the LAB): the readers' v3 keeps its words, so no readers' chronicle is written again for this. IA-453: «never "the last
1"» is gone - the model copied it (``ONE_MEETING``). IA-463: so are the words IA-453 gave a single meeting («el único enfrentamiento entre
ambos»), which the model told of a head-to-head of five (``job.ONLY_MEETING``); without them it wrote «sus últimos 1» again (two of the
13th sample's matches). Meeting 1 is now «su último enfrentamiento» / "their latest meeting": the latest, whatever the count."""
V4_WORDS: Final[tuple[tuple[str, str], ...]] = (
    ("- h2h: the head-to-head in 90 minutes: [n] meetings, [home_wins] wins of [home], [draws] draws, [away_wins] wins of [away]",
     "- h2h: their LAST [n] meetings in 90 minutes - PrediGol has only these, never every meeting they ever played: [home_wins] wins of "
     "[home], [draws] draws, [away_wins] wins of [away]. Say «en sus últimos [n] enfrentamientos» / «in their last [n] meetings»; never «se "
     "han enfrentado [n] veces» / «have met [n] times»"),
    ("- venue_record: the team's record [where]: the HOME side's record AT HOME, the AWAY side's record AWAY (como visitante) - never the "
     "other: [wins], [draws] and [losses] in [n] matches",
     "- venue_record: the team's record [where]: the HOME side's record AT HOME, the AWAY side's record AWAY (como visitante) - never the "
     "other: [wins], [draws] and [losses] in its LAST [n] matches there, never all of them. Say «en sus últimos [n] partidos en casa» / «in "
     "its last [n] home matches»; never «sus [n] partidos en casa» / «all [n] of its home matches». Never in one sentence with a figure of "
     "every match (form's goals, xg): the reader would take it for one of that ground"),
    ("one of the last meetings between the two, 1 being the latest, ",  # IA-453, IA-463
     "one of their last meetings, 1 being the latest - meeting 1 is «su último enfrentamiento» / «their latest meeting» - "),
    ("- h2h: the last meetings between the two with their score, and what they show.\n",
     "- h2h: the last meetings between the two with their score, latest first, and what they show - never as a cause of today's match («así "
     "que», «por eso», «so», «therefore»): the head-to-head only describes.\n"),
)
"""IA-418: v3's words for these facts and v4's (``LAST_ONES``)."""


def _system() -> str:
    s = job.SYSTEM  # IA-355: the readers' chronicle's rules, in which the code writes the table (until then, SYSTEM_TABLE_BY_MODEL)
    a, b = s.index(_START), s.index(_END)
    s = s[:a] + PLAN_TEXT + s[b:]
    t = s.index("TRANSLATE.")
    u = s.index("THE CODES OF THE FACTS")
    s = s[:t] + s[u:]
    s = s.replace(" translate: news items to put into English.", "")  # IA-285: v4 translates nothing and answers no news list
    s = s.rstrip("\n") + "\n" + "\n".join(f"- {code}: {meaning}" for code, meaning in EXTRA_GLOSSARY.items())
    for was, now in V4_WORDS:  # IA-418
        assert s.count(was) == 1, was[:60]
        s = s.replace(was, now)
    s += "\n\n" + OUTPUT_TEXT
    s = s.replace("Quote someone only if the claim itself quotes him; never invent a statement, a quote or a curiosity.",
                  "Never quote anyone literally and never use quotation marks: tell what was said in your own words, attributed; never "
                  "invent a statement or a curiosity.")
    return s


SYSTEM: Final = _system()


# ── the added checks ──────────────────────────────────────────────────────────────────────────────────────────────────

QUOTES: Final = re.compile("[\"\u201c\u201d\u201e\u00ab\u00bb\u2018]")
"""Any double quotation mark or guillemet, and an opening single one - a literal quote waits for DM-08. The apostrophe (O'Higgins,
United's, don't) is not one."""
PRESS_SAYS: Final[dict[str, re.Pattern[str]]] = {
    "es": job._words([r"\bsegun\b", r"\binforma\w*", r"\bpublic\w*", r"\brecog\w*", r"\breport\w*", r"\bdijo\b", r"\bdeclar\w*",
                      r"\bexplic\w*", r"\bafirm\w*", r"\bsenal\w*", r"\badelant\w*", r"\bprensa\b", r"\bmedios?\b"]),
    "en": job._words([r"\baccording to\b", r"\breport\w*", r"\bsaid\b", r"\bsays\b", r"\btold\b", r"\bwrote\b", r"\bpublish\w*",
                      r"\bexplain\w*", r"\bstated?\b", r"\bpress\b", r"\bmedia\b"]),
}


META: Final[dict[str, re.Pattern[str]]] = {
    "es": re.compile(r"\b(?:registro|datos?)(?: de \w+)? (?:que se muestran?|disponibles?|que tenemos)\b"
                     r"|\bno (?:aparecen?|figuran?|constan?) en (?:el|los|la|las) (?:registro|datos|tabla|informacion)\b"
                     r"|\b(?:como|segun) (?:ya )?(?:se ha |hemos )?(?:descrito|dicho|visto|indicado|senalado|mencionado|comentado|explicado)"
                     r" (?:mas )?(?:arriba|antes|anteriormente)\b"
                     r"|\b(?:expuest|descrit|mencionad|indicad|senalad|detallad|comentad|explicad|citad)[oa]s? (?:mas )?arriba\b|\bpredigol\b"),
    "en": re.compile(r"\b(?:record|data) (?:shown|available|we have)\b|\b(?:is|are) not (?:in|shown in|listed in) the (?:record|data)\b"
                     r"|\bas (?:already )?(?:described|noted|mentioned|said|seen|shown|explained) (?:above|earlier|before)\b"
                     r"|\b(?:set out|described|noted|mentioned|shown|detailed|explained|cited) above\b|\bpredigol\b"),
}
"""IA-301 (owner's sample, 6-dic-2026): «sus resultados como visitante no aparecen en el registro de sede que se muestra» - a sentence
about PrediGol's data, not about the match. IA-306 (second sample): «…son los puntos a seguir, según se ha descrito arriba» - a sentence
about the text. Read on the folded text. IA-423 (the sample of 16-dic-2026, 17:00 UTC): «…el de Leiston como visitante, ambos expuestos
arriba» and «Ese es el único enfrentamiento de la serie reciente que dispone PrediGol, y solo describe el antecedente directo…» - the
second from the words IA-418 gives the head-to-head («PrediGol has only these»): a sentence never names PrediGol."""
OUT_SCORER: Final = "IA-472"
"""IA-472 (the v4 LAB sample of 17-dic-2026, 16:00 UTC, and 14 days of v4 in shadow): «Los 2 goles de Marc Gual en 7 partidos recientes son
la referencia ofensiva del Kairat Almaty», in the closing of a chronicle whose availability paragraph says, from two outlets, that Marc Gual
will not play; and «El ataque de Falkirk, liderado por J. Murrell con 8 goles, se enfrenta a un Dundee…» of a Murrell a probable news item
gives as absent. The closing may not cite news, so it can never say why: a closing that leans on a top scorer (``top_scorer``) whom the
provider lists out, or whom a told news item about who plays says will not play (``NOT_PLAYING``, in the languages of the news), is refused,
unless it tells the absence itself, near his name («sin Marc Gual…», "without their top scorer"). A news item that also says he is fit or
back (``PLAYING``) does not count: «Zabiri entrenó con normalidad… se espera que esté disponible». 14 days of v4: 1 closing refused
(Falkirk), and the LAB's."""
NOT_PLAYING: Final = re.compile(
    r"\b(?:ontbreekt|ontbreken|mist|afwezig|geblesseerd|geschorst|niet (?:inzetbaar|beschikbaar|fit)|ausente|ausencia|bajas?|"
    r"no (?:jugara|podra jugar|estara(?: disponible)?|esta disponible|entra en la convocatoria|figura|viaja|viajo)|se (?:pierde|perdera)|"
    r"descartad[oa]s?|lesionad[oa]|sancionad[oa]|suspendid[oa]|fuera de (?:la convocatoria|la lista|combate)|ruled out|out|miss(?:es)?|"
    r"will miss|unavailable|absent|injured|suspended|sidelined|won'?t play|will not play|fehlt|fallt aus|gesperrt|verletzt|assente|"
    r"indisponibile|squalificat[oa]|infortunat[oa]|forfait|blesse|suspendu|desfalque|nece igrati|otpao)\b")
"""IA-472: the words of a news claim that say a player will not play (folded: «estará» is «estara»)."""
PLAYING: Final = re.compile(
    r"\b(?:disponible|entreno con normalidad|recuperad[oa]|vuelve|regresa|titular|convocad[oa]|available|fit|returns?|back in|"
    r"beschikbaar|terug\w*|wieder dabei|disponibile|recuperato|titolare)\b")
"""IA-472: the words that say he will play after all; read with the words of ``NOT_PLAYING`` taken out («no estará disponible»)."""
TELLS_ABSENCE: Final[dict[str, re.Pattern[str]]] = {
    "es": re.compile(r"\b(?:sin|baja|ausencia|ausente|no jugara|no estara|se pierde|pierde a)\b"),
    "en": re.compile(r"\b(?:without|absence|absent|missing|misses|will miss|ruled out)\b"),
}
"""IA-472: the closing tells the absence itself when one of these words is within 40 characters of the scorer's name or of «goleador»."""
SCORER_WORD: Final = r"goleador|artillero|delantero|scorer|striker|forward"


def _out_scorer(inp: NarrativeInput, refs: list[str]) -> tuple[str, str, str] | None:
    """IA-472: a top scorer the closing cites whom the provider lists out or a told news item about who plays says will not play: (his name,
    who says so, his surname as matched); None when there is none."""
    for f in inp.facts:
        if f.code != "top_scorer" or f.ref not in refs or (name := _surname(f.params.get("player"))) is None:
            continue
        said = re.compile(rf"\b{re.escape(name)}\b")
        for a in inp.facts:
            if a.code == "absence" and a.params.get("status") == "out" and _surname(a.params.get("player")) == name:
                return str(f.params.get("player")), "the provider lists him out", name
        for n in inp.news:
            claim = job.fold(n.claim)
            if n.status in TOLD and reads_as_availability(n) and said.search(claim) is not None and NOT_PLAYING.search(claim) is not None \
                    and PLAYING.search(NOT_PLAYING.sub(" ", claim)) is None:
                return str(f.params.get("player")), f"a {n.status} news item ({n.ref}) says he will not play", name
    return None


def _tells_absence(whole: str, surname: str, lang: str) -> bool:
    """IA-472: whether the closing (folded, with its names) tells the scorer's absence itself, near his name or near «goleador»."""
    for m in re.finditer(rf"\b(?:{re.escape(surname)}|{SCORER_WORD})\b", whole):
        if TELLS_ABSENCE[lang].search(whole[max(0, m.start() - 40):m.end() + 40]) is not None:
            return True
    return False


RUMOUR: Final[dict[str, re.Pattern[str]]] = {"es": re.compile(r"\brumor"), "en": re.compile(r"\brumou?r")}
"""IA-306 (second sample): «Varias bajas… son solo rumor sin confirmar…, entre ellas Stark, Topp y Hojlund», of a Hojlund the provider
lists OUT: a player the provider gives as out is never told as a rumour."""


def _surname(player: object) -> str | None:
    words = re.findall(r"[a-z]+", job.fold(str(player or "")))
    return words[-1] if words and len(words[-1]) >= 3 else None
DECIMAL_POINT: Final = job.DECIMAL_POINT
"""IA-301, moved to ``job.tidy`` by IA-306 so the readers' v3 gets it too."""


def normalize(out: NarrativeOutV4) -> NarrativeOutV4:
    """IA-301: the Spanish sentences with a decimal comma. IA-306: both languages through ``job.tidy`` (years, «tampoco», the comma)."""
    def fix(sentences: list[SentenceOut], lang: str) -> list[SentenceOut]:
        return [x.model_copy(update={"text": job.tidy(x.text, lang)}) for x in sentences]

    return out.model_copy(update={lang: getattr(out, lang).model_copy(
        update={k: fix(getattr(getattr(out, lang), k), lang) for k in SECTIONS}) for lang in ("es", "en")})


def extra_check(s: SentenceOut, lang: str, section: str, inp: NarrativeInput) -> str | None:
    """What v4 adds to v3's checks of one sentence (``job.check_sentence`` already passed)."""
    text = job._clean(s.text)
    bare = job._strip_names(text, inp.names)
    if QUOTES.search(text) is not None:
        return "a quotation mark: paraphrase, never quote (DM-08)"
    refs = [r.strip() for r in s.refs]
    news = {n.ref: n for n in inp.news}
    cited = [news[r] for r in refs if r in news]
    folded = job.fold(bare)
    if section == "press":
        if not cited:
            return "a press sentence cites no news item"
        if PRESS_SAYS[lang].search(folded) is None and not any(n.source and job.fold(n.source) in job.fold(text) for n in cited):
            return "a press sentence that does not say who says it"
    elif any(is_press(n) for n in cited) and section != "risks":
        return f"press ({next(n.ref for n in cited if is_press(n))}) outside the press paragraph"
    if section == "closing":
        if cited:
            return "the closing rests on news"
        factor = descriptive_factor(refs, inp.validated)
        if factor is not None:
            return f"the closing rests on {factor}, a DESCRIPTIVE factor"
        if (out := _out_scorer(inp, refs)) is not None and not _tells_absence(job.fold(text), out[2], lang):
            return f"the closing leans on {out[0]}, and {out[1]}"  # IA-472
    if META[lang].search(job.fold(text)) is not None:
        return "a sentence about the data, not about the match"
    if RUMOUR[lang].search(job.fold(text)) is not None:
        whole = job.fold(text)
        for f in inp.facts:
            if f.code == "absence" and f.params.get("status") == "out" and (name := _surname(f.params.get("player"))) is not None \
                    and re.search(rf"\b{re.escape(name)}\b", whole) is not None:
                return f"tells as a rumour a player the provider lists out ({name})"
    return None


SPEC: Final = job.Spec(VERSION, SYSTEM, SCHEMA, NarrativeOutV4, SECTIONS, extra_check, "submit_chronicle", trim_over=True,
                       normalize=normalize,
                       retry_invalid=True, stored=stored_out, may_go=MAY_GO)


# ── the shadow pass ───────────────────────────────────────────────────────────────────────────────────────────────────

DUE_SQL: Final = """
SELECT n.fixture_id
  FROM ai.user_narratives n JOIN core.fixtures f ON f.id = n.fixture_id
 WHERE n.version = %(v3)s AND n.status = 'ok' AND n.created_at > %(since)s AND f.kickoff_at > %(at)s
   AND NOT EXISTS (SELECT 1 FROM ai.user_narratives w
                    WHERE w.fixture_id = n.fixture_id AND w.version = %(v4)s
                      AND w.created_at > CASE WHEN f.kickoff_at <= %(at)s + %(near)s THEN %(at)s - %(near_recheck)s ELSE %(recent)s END
                      AND w.status IN ('ok', 'rejected', 'invalid_output'))
 GROUP BY n.fixture_id, f.kickoff_at
 ORDER BY max(n.created_at) DESC, f.kickoff_at
 LIMIT %(limit)s
"""
"""The matches v3 wrote a chronicle for in the last day, before their kick-off, without a v4 of the last two hours: v4 is written for
what readers are shown, newest first, so the owner compares the two on the same matches. IA-268 (C-09): in the last ``NEAR`` before the
kick-off a v4 older than ``NEAR_RECHECK`` is looked at again, so confirmed line-ups (a new fact, a new input) are told before the match;
an input already answered is still never paid for again (``job.ANSWERED_SQL``)."""
NEAR: Final = timedelta(hours=3)
NEAR_RECHECK: Final = timedelta(minutes=20)

TRIED_TODAY_SQL: Final = ("SELECT count(*) FROM ai.user_narratives WHERE fixture_id = %s AND created_at >= %s AND version = %s"
                          " AND model IS DISTINCT FROM 'recheck'")
"""The day's calls for a match - IA-432: a chronicle carried to a new table (``job.carry``) is no call, as in v3's own count."""


def run_shadow(conn: psycopg.Connection[Any], settings: AiSettings, *, at: datetime, cap: Decimal, today: datetime, report: RunReport,
               ledger: UsageLedger | None = None, transport: httpx.BaseTransport | None = None,
               provider: tuple[LlmProvider, str] | None = None, mode_word: Mode | None = None) -> None:
    """v4 for the matches v3 just told, at most ``MAX_PER_RUN`` calls; counted in ``report`` as ``v4_<outcome>``. Never raises."""
    if (mode() if mode_word is None else mode_word) != "shadow":
        return
    try:
        with conn.transaction(), conn.cursor(row_factory=dict_row) as cur:
            cur.execute(DUE_SQL, {"v3": job.VERSION, "v4": VERSION, "since": at - job.AHEAD, "at": at, "recent": at - job.RECHECK_AFTER,
                                  "near": NEAR, "near_recheck": NEAR_RECHECK, "limit": job.CANDIDATES})
            due = [int(r["fixture_id"]) for r in cur.fetchall()]
    except psycopg.Error as exc:
        log.error("user_narrative_v4.due_failed", error=type(exc).__name__)
        report.counts["v4_errors"] += 1
        return
    written = 0
    for fixture_id in due:
        if written >= MAX_PER_RUN:
            report.counts["v4_left_for_next_run"] += 1
            continue
        try:
            with conn.transaction():
                outcome = _one(conn, settings, fixture_id, at=at, cap=cap, today=today, ledger=ledger, transport=transport,
                               provider=provider)
        except Exception as exc:  # one match must never stop the others, nor v3's report
            report.counts["v4_errors"] += 1
            log.error("user_narrative_v4.match_failed", fixture_id=fixture_id, error=f"{type(exc).__name__}: {exc}"[:300])
            continue
        if isinstance(outcome, str):
            report.counts[f"v4_{outcome}"] += 1
            if outcome == "user_over_budget":
                return
            continue
        report.counts[f"v4_{outcome.status}"] += 1
        report.cost_usd += outcome.cost
        if outcome.status in job.WRITTEN:
            written += 1
        elif outcome.status in ("over_budget", "not_configured"):
            return
        log.info("user_narrative_v4.match", fixture_id=fixture_id, status=outcome.status, cost_usd=str(outcome.cost),
                 problems=len(outcome.problems))


def _one(conn: psycopg.Connection[Any], settings: AiSettings, fixture_id: int, *, at: datetime, cap: Decimal, today: datetime,
         ledger: UsageLedger | None, transport: httpx.BaseTransport | None,
         provider: tuple[LlmProvider, str] | None) -> job.Outcome | str:
    inp = build_input(conn, fixture_id, at=at)
    if isinstance(inp, str):
        return inp
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute(job.ANSWERED_SQL, {"fixture": fixture_id, "input": inp.hash})
        answered = cur.fetchone()
        cur.execute(TRIED_TODAY_SQL, (fixture_id, today, VERSION))
        tried = int((cur.fetchone() or (0,))[0])
    if answered is not None and answered[0] in ("ok", "rejected", "invalid_output"):
        return "already_answered"
    if job._carried(conn, inp, at=at, spec=SPEC) is not None:
        return "carried"  # IA-432 (IA-353 for the v4): only the table changed since a v4 of this match - no call, nothing paid
    if tried >= job.MAX_PER_DAY:
        return "day_cap"
    if user_budget.user_budget(conn, at=at, monthly=cap).state == "EXHAUSTED":
        return "user_over_budget"
    return job.narrate(conn, settings, inp, at=at, ledger=ledger, transport=transport, provider=provider, spec=SPEC)


__all__ = ["MAX_PER_RUN", "SECTIONS", "SPEC", "SWITCH", "SYSTEM", "VERSION", "build_input", "extra_check", "mode", "plan", "run_shadow"]
