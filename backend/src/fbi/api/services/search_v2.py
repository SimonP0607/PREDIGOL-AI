"""The search v2, C-10 (AD-I02, IA-081): the groups of the UX contract from the index of AD-I01 (``core.search_entries``).

One builder makes the private answer; the public one is its projection (``to_public``), so the two never disagree. While
the index has never been refreshed, every group says ``no_entregado`` (``AD-I01``) instead of failing: the route can be
deployed before the first ``scripts.search_index refresh``. ``GET /api/v1/search`` (the list of today) does not use this
module.
"""

from __future__ import annotations

import re
import time
import unicodedata
from collections.abc import Mapping
from datetime import datetime, timedelta
from functools import lru_cache
from typing import Any, Final

from fbi.api.cache import shared
from fbi.api.contracts.intelligence.base import Freshness, Missing
from fbi.api.contracts.intelligence.projection import to_public
from fbi.api.contracts.intelligence.search import (
    KIND_GROUP,
    MatchPass,
    SearchFixtureHit,
    SearchHitV2Private,
    SearchIndexState,
    SearchSuggestion,
    SearchV2,
    SearchV2Private,
)
from fbi.api.repositories import Conn, Row
from fbi.api.repositories import search_v2 as repo
from fbi.competitions import sheet as competition_sheet
from fbi.core import own_country
from fbi.core.clock import now

PER_GROUP: Final = 8
STALE_AFTER: Final = timedelta(days=7)
"""An index older than this is served with ``freshness.stale`` (``indice_antiguo``). It is refreshed every day by the database's
maintenance (``scripts.db_maintenance``, IA-502); until 22-dec-2026 only by hand, and it was four weeks old."""

PASSES: Final[dict[int, MatchPass]] = {0: "prefijo", 1: "palabras", 2: "trigramas"}
TEAM_KINDS: Final = ("team", "national_team")


def clean_query(raw: str) -> str:
    """Spaces collapsed and trimmed, at most 60 characters (the router already asks for 2 to 60)."""
    return re.sub(r"\s+", " ", raw).strip()[:60]


@lru_cache(maxsize=1)
def sheet_names() -> tuple[repo.SheetName, ...]:
    """IA-512: every name of the followed competitions, from their sheets (``config/competitions/sheets.yaml``, IA-487): the official one and
    the others each is known by. «Carabao Cup», «Copa de Bélgica» and «Scottish Cup» find what the provider calls «League Cup», «Cup», «FA Cup»."""
    entries = competition_sheet.loaded().by_id.values()
    return tuple((e.league_id, name, name == e.official) for e in entries for name in (e.official, *e.aka))


def _not_built(piece: str) -> dict[str, Any]:
    return {"items": [], "missing_reason": "no_entregado", "expected_piece": piece}


def _listing(items: list[Any]) -> dict[str, Any]:
    return {"items": items} if items else {"items": [], "missing_reason": "sin_resultados"}


def _hit(row: Row, name_now: str | None = None) -> SearchHitV2Private:
    return SearchHitV2Private(kind=row["kind"], id=int(row["entity_id"]), label=name_now or row["label"], sublabel=row["sublabel"] or "",
                              matched=row["matched_name"], alias_type=row["alias_type"], match=PASSES[int(row["pass"])],
                              score=round(min(1.0, max(0.0, float(row["score"]))), 4),
                              popularity=float(row["popularity"]), rank=round(float(row["rank"]), 4))


def _club(name: str) -> str:
    """A club's name without case, accents or punctuation: «St. Blazey» and «St Blazey» are one."""
    return "".join(c for c in unicodedata.normalize("NFKD", name).casefold() if c.isalnum())


def one_per_club(rows: list[Row], names: Mapping[tuple[str, int], str]) -> list[Row]:
    """The rows with each club once (IA-506). The provider files some clubs under two ids - East Bengal, with its league in one and its Asian
    matches in the other -, and the box listed two hits a reader could not tell apart: the same name and the same country. The one with more
    matches in the competitions followed stays, in the place of the best placed. On 22-dec-2026 three pairs had the same name and country in the
    whole index, and the three were one club each. A club with no country known is left as it is."""
    place: dict[tuple[str, str], int] = {}
    out: list[Row] = []
    for row in rows:
        club = (_club(names.get((row["kind"], int(row["entity_id"])), row["label"])), row["sublabel"] or "")
        if row["kind"] != "team" or not all(club):
            out.append(row)
        elif club not in place:
            place[club] = len(out)
            out.append(row)
        elif float(row["popularity"]) > float(out[place[club]]["popularity"]):
            out[place[club]] = row
    return out


def _fixture(row: Row) -> SearchFixtureHit:
    return SearchFixtureHit(id=int(row["id"]), label=f"{row['home']} v {row['away']}", sublabel=row["competition"] or "",
                            kickoff_at=row["kickoff_at"], home_team_id=int(row["home_team_id"]),
                            away_team_id=int(row["away_team_id"]))


def _freshness(at: datetime, built: bool, indexed_at: datetime | None) -> Freshness:
    if not built:
        return Freshness(generated_at=at, stale=True, stale_reason="indice_sin_construir")
    if indexed_at is not None and at - indexed_at > STALE_AFTER:
        return Freshness(generated_at=at, stale=True, stale_reason="indice_antiguo")
    return Freshness(generated_at=at, stale=False)


def build(conn: Conn, q: str, per_group: int = PER_GROUP, country: str | None = None) -> SearchV2Private:
    """The private answer of C-10 for one query. ``country`` (IA-638): the reader's, by its code or its name; the teams of that country go first
    (``fbi.core.own_country``), and one nobody knows changes nothing."""
    started = time.perf_counter()
    at = now()
    query = clean_query(q)
    state = repo.index_state(conn)
    built = bool(state and state["populated"])
    indexed_at: datetime | None = state["indexed_at"] if built and state else None
    groups: dict[str, Any]
    key: str | None = None
    if not built:
        groups = {g: _not_built("AD-I01") for g in (*KIND_GROUP.values(), "fixtures")}
        suggestions = _not_built("AD-I01")
    else:
        key = repo.search_key(conn, query)
        rows = repo.entities(conn, key, per_group, sheet=sheet_names(), own=own_country.keys(country)) if key else []
        names = repo.names_now(conn, rows)
        by_group: dict[str, list[SearchHitV2Private]] = {g: [] for g in KIND_GROUP.values()}
        for row in one_per_club(rows, names):
            by_group[KIND_GROUP[row["kind"]]].append(_hit(row, names.get((row["kind"], int(row["entity_id"])))))
        team_ids = [int(r["entity_id"]) for kind in TEAM_KINDS for r in rows if r["kind"] == kind][:PER_GROUP]  # of a club told once, both
        fixtures = [_fixture(r) for r in repo.fixtures(conn, team_ids, per_group)]
        groups = {g: _listing(hits) for g, hits in by_group.items()} | {"fixtures": _listing(fixtures)}
        close = [] if rows or not key else repo.suggestions(conn, key)
        suggestions = _listing([SearchSuggestion(text=r["matched_name"]) for r in close])
    groups["news"] = _not_built("AD-G01")
    index = SearchIndexState(
        built=built, indexed_at=indexed_at if indexed_at is not None else Missing(missing_reason="sin_datos"),
        rows_estimate=max(-1, int(state["rows_estimate"])) if state else -1, trigram_threshold=repo.TRIGRAM_THRESHOLD,
        popularity_weight=repo.POPULARITY_WEIGHT, elapsed_ms=int((time.perf_counter() - started) * 1000))
    return SearchV2Private.model_validate({
        "freshness": _freshness(at, built, indexed_at), "query": query, "normalized": key or "", "country": own_country.code(country), "per_group": per_group,
        "groups": groups, "did_you_mean": suggestions, "index": index})


@shared(60)
def _answer(conn: Conn, q: str, per_group: int, country: str | None) -> SearchV2Private:
    return build(conn, q, per_group, country)


def private_answer(conn: Conn, q: str, per_group: int = PER_GROUP, country: str | None = None) -> SearchV2Private:
    return _answer(conn, q, per_group, own_country.code(country))  # one answer for «CO», «Colombia» and «colombia», and for every country nobody knows


def public_answer(conn: Conn, q: str, per_group: int = PER_GROUP, country: str | None = None) -> SearchV2:
    return to_public(private_answer(conn, q, per_group, country), SearchV2)
