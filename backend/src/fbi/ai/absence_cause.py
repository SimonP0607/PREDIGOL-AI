"""Why a player the provider only calls «Inactive» is out, as the press told it (the owner's fifth axis; his review of 26 Dec 2026: «que no se te salte
nada»): ``absence-cause-v1``.

WHY. «Inactive» is the reason the provider gives most: 122 of the 700 absences of the ten days around 26 Dec 2026, one in six, and it says nothing - the
page shows «Inactivo» and the chronicle that he is out, and no more. Of those 122 players, 58 were told out or in doubt for an injury or a ban by a page
PrediGol had already read FOR THAT MATCH, and it was the same player (``squad_player_id``, IA-553): «Harvey Knibbs está de baja por lesión de rodilla».

WHAT. The cause those sentences give, in the provider's own vocabulary («Knee Injury»), so that the page and the chronicle word it as they word every other
(``fbi.api.services.absence_words``), with the page it was read on. Only of facts the server holds as confirmed or probable, of who is out or in doubt.
One outlet, one vote, on the most precise thing it says; the most told precise cause wins, then the better source; two outlets that name two different
parts are «una lesión» and nothing finer, and two that name two different KINDS of cause are nothing at all. A sentence that gives no cause («no estará
disponible») gives none here: nothing is guessed.

WHO TELLS IT. The page of the match, beside the provider's reason and never in its place, with the outlet that told it and its link
(``fbi.api.contracts.center.Absence.cause``). And the chronicle, as the cause of an absence like any other, only when it is ``sure`` - a confirmed fact, or
two outlets that say it -, from a block of the packet that only code reads (``block``; ``fbi.ai.views.CODE_BLOCKS``): no model is given it as a fact, no
figure and no pick reads it. No model is asked and nothing is searched. Pure but for ``SQL``, which is read only."""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Final

import psycopg
from psycopg.rows import dict_row

from fbi.ai.evidence import TIER_RANK
from fbi.ai.gates import typed_visible

VERSION: Final = "absence-cause-v1"
NO_CAUSE: Final = frozenset({"inactive", "unknown", ""})
"""The provider's reasons that say nothing (``absence_words``: the two its sentence leaves out), and none at all."""

INJURY, BAN, ILLNESS, OTHER = "injury", "suspension", "illness", "other"
_SAID: Final[tuple[tuple[str, str, str], ...]] = (
    (r"ligamento\s+cruzado|cruzado\s+anterior|\blca\b|\bacl\b", "ACL Knee Injury", INJURY),
    (r"\baquiles\b", "Achilles Tendon Injury", INJURY),
    (r"\bisquio\w*|\bfemoral\w*", "Hamstring Injury", INJURY),
    (r"\bgemelos?\b|\bpantorrilla\b|\bs[oó]leo\b", "Calf Injury", INJURY),
    (r"\brodilla\w*|\bmenisc\w*|\brotulian\w*|\br[oó]tula\b", "Knee Injury", INJURY),
    (r"\btobillos?\b", "Ankle Injury", INJURY),
    (r"\bingle\b|\bpub\w{2,7}\b", "Groin Injury", INJURY),
    (r"\baductor\w*", "Adductor Injury", INJURY),
    (r"\bmuslo\b|\bcu[aá]driceps\b", "Thigh Injury", INJURY),
    (r"\bcadera\b", "Hip Injury", INJURY),
    (r"\bhombro\b", "Shoulder Injury", INJURY),
    (r"\bclav[ií]cula\b", "Collarbone Injury", INJURY),
    (r"\blumbar\w*", "Lower Back Injury", INJURY),
    (r"\bespalda\b", "Back Injury", INJURY),
    (r"\bmu[nñ]eca\b", "Wrist Injury", INJURY),
    (r"\bmanos?\b", "Hand Injury", INJURY),
    (r"\bcodo\b", "Elbow Injury", INJURY),
    (r"\bcostillas?\b", "Rib Injury", INJURY),
    (r"\bpies?\b(?!\s+de\s+guerra)|\bmetatars\w*", "Foot Injury", INJURY),
    (r"\btibia\b", "Shin Injury", INJURY),
    (r"\bperon[eé]\b", "Fibula Injury", INJURY),
    (r"\bconmoci[oó]n\b", "Concussion", INJURY),
    (r"\bmuscular\w*", "Muscle Injury", INJURY),
    (r"\benferm(?:o|a|edad|edades)\b|\bgripe\b|\bv[ií]rus\b|\bindispuest[oa]\b", "Illness", ILLNESS),
    (r"\bamarillas\b|\bacumulaci[oó]n\s+de\s+tarjetas\b", "Yellow Cards", BAN),
    (r"\btarjeta\s+roja\b|\bexpuls\w+|\broja\s+directa\b", "Red Card", BAN),
    (r"\bsanci[oó]n\w*|\bsuspendid[oa]\b|\bsuspensi[oó]n\b", "Suspended", BAN),
    (r"\b(?:motivos|razones|asuntos)\s+personales\b", "Personal Reasons", OTHER),
    (r"\bcirug[ií]a\b|\boperaci[oó]n\b|\boperad[oa]\b|\bquir[oó]fano\b|\bse\s+opera\b", "Surgery", INJURY),
    (r"\blesi[oó]n\w*|\blesionad[oa]s?\b|\benfermer[ií]a\b|\brehabilitaci[oó]n\b", "Injury", INJURY),
)
"""What a sentence of PrediGol's own Spanish says -> the provider's phrase for it and what kind of cause it is; the first that is found, the precise ones
before the plain ones. A phrase ``absence_words`` does not read is no phrase (a test holds the two together)."""
SAID: Final = tuple((re.compile(rx, re.IGNORECASE), phrase, kind) for rx, phrase, kind in _SAID)
PLAIN: Final = frozenset({"Injury", "Surgery", "Muscle Injury", "Suspended"})
"""Causes with no detail: an outlet that says more is preferred, and one of these agrees with any detail of its kind."""
WITHIN: Final[dict[str, str]] = {"ACL Knee Injury": "Knee Injury", "Adductor Injury": "Groin Injury", "Hamstring Injury": "Thigh Injury",
                                 "Lower Back Injury": "Back Injury"}
"""A cause that says the same as a plainer one, and more: «una lesión de rodilla» and «el ligamento cruzado» are one injury."""
_OF_ANOTHER: Final = re.compile(r"\blesi[oó]n(?:es)?\s+de\s+(?!(?:la|el|los|las|un|una|su|sus|larga|corta|rodilla|tobillo)\b)[A-ZÁÉÍÓÚÑ]")
"""«…jugará por la lesión de Rodri»: the injury told is another man's."""


@dataclass(frozen=True, slots=True)
class Told:
    """A fact of the web about one absent player."""

    evidence_id: int
    claim: str
    source_name: str
    source_url: str | None
    outlet: str
    tier: str
    confirmed: bool


@dataclass(frozen=True, slots=True)
class Cause:
    reason: str
    """In the provider's vocabulary («Knee Injury»)."""
    kind: str
    evidence_id: int
    source_name: str
    source_url: str | None
    sure: bool = False
    """A confirmed fact, or two outlets that say it."""


def read(claim: str) -> tuple[str, str] | None:
    """(phrase, kind) of the cause a sentence gives, or None when it gives none. Pure."""
    if _OF_ANOTHER.search(claim):
        return None
    return next(((phrase, kind) for rx, phrase, kind in SAID if rx.search(claim)), None)


def cause_of(facts: Sequence[Told]) -> Cause | None:
    """The cause the facts of one player agree on (see the module). Pure."""
    said: dict[str, tuple[str, str, Told]] = {}
    for f in sorted(facts, key=lambda f: (not f.confirmed, TIER_RANK.get(f.tier, 8), f.evidence_id)):
        got = read(f.claim)
        if got is None:
            continue
        before = said.get(f.outlet)
        if before is None or (before[0] in PLAIN and got[0] not in PLAIN):
            said[f.outlet] = (got[0], got[1], f)
    if not said:
        return None
    if len({kind for _, kind, _ in said.values()}) > 1:
        return None
    kind = next(iter(said.values()))[1]
    finer = {WITHIN[phrase]: phrase for phrase, _, _ in said.values() if phrase in WITHIN}
    votes: defaultdict[str, list[Told]] = defaultdict(list)
    for phrase, _, f in said.values():
        votes[finer.get(phrase, phrase)].append(f)

    def told_by(phrase: str, facts: Sequence[Told]) -> Cause:
        return Cause(phrase, kind, facts[0].evidence_id, facts[0].source_name, facts[0].source_url, any(f.confirmed for f in facts) or len(facts) >= 2)

    precise = sorted(((p, fs) for p, fs in votes.items() if p not in PLAIN), key=lambda x: len(x[1]), reverse=True)
    if len(precise) > 1 and len(precise[0][1]) == len(precise[1][1]):  # two parts, told as often: hurt, and no more is known
        return told_by("Injury", [f for _, _, f in said.values()]) if kind == INJURY else None
    if precise:
        return told_by(*precise[0])
    return told_by(*max(votes.items(), key=lambda x: (len(x[1]), x[0] != "Injury")))


SQL: Final = """
SELECT e.id, e.claim, e.source_name, e.source_url, e.source_domain, e.source_tier, e.status, (e.attributes->>'squad_player_id')::bigint AS player
  FROM ai.evidence e
 WHERE e.fixture_id = %(fixture)s AND (e.subject_type IS NULL OR %(typed)s) AND e.origin = 'web' AND e.retrieved_at <= %(at)s
   AND e.kind IN ('injury', 'suspension', 'doubtful') AND e.attributes->>'assertion' IN ('out', 'doubtful')
   AND e.status IN ('CONFIRMED', 'PROBABLE') AND e.attributes ? 'squad_player_id'
"""


def needs_one(reason: str | None) -> bool:
    return (reason or "").strip().lower() in NO_CAUSE


def of_match(conn: psycopg.Connection[Any], fixture_id: int, *, at: datetime) -> dict[int, Cause]:
    """The cause of each absent player of a match, by the provider's id of the player, as the pages read for it told it by ``at``."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(SQL, {"fixture": fixture_id, "at": at, "typed": typed_visible(conn)})
        rows: Sequence[Mapping[str, Any]] = cur.fetchall()
    by_player: defaultdict[int, list[Told]] = defaultdict(list)
    for r in rows:
        by_player[int(r["player"])].append(Told(int(r["id"]), str(r["claim"]), str(r["source_name"]), r["source_url"], str(r["source_domain"] or r["source_name"]),
                                                str(r["source_tier"]), r["status"] == "CONFIRMED"))
    return {p: c for p, facts in by_player.items() if (c := cause_of(facts)) is not None}


def block(conn: psycopg.Connection[Any], fixture_id: int, absences: Mapping[str, Any], *, at: datetime) -> dict[str, Any] | None:
    """The packet's ``absence_causes``: the causes that are ``sure`` of the players it lists with a reason that says nothing; None when there is none."""
    listed = {int(p["player_id"]) for side in ("home", "away") for p in (absences.get(side) or {}).get("players") or []
              if p.get("player_id") is not None and needs_one(p.get("reason"))}
    if not listed:
        return None
    found = {str(p): {"reason": c.reason, "evidence": c.evidence_id} for p, c in sorted(of_match(conn, fixture_id, at=at).items()) if p in listed and c.sure}
    return {"v": VERSION, "players": found} if found else None


__all__ = ["NO_CAUSE", "PLAIN", "SAID", "SQL", "VERSION", "WITHIN", "Cause", "Told", "block", "cause_of", "needs_one", "of_match", "read"]
