"""What each site is, for the sites the list of levels does not have (IA-595, ``outlet-sources-v1``).

WHY. A reader is told who says a thing and how much it is worth: a newspaper by its name, a site nobody has looked at as «sin contrastar». The level of
a domain is its row of ``ai.sources``, and on 27-dic-2026 61.1 % of the facts of ten days (8,163 of 13,371, from 1,038 domains) came from domains it
does not have - the county papers of the English leagues, the club dailies of Italy, tipsters and score sites, all told alike. Two things already knew
who many of them are, and nobody read them for it:

* THE DIRECTORY of sources (``source_registry``): 2,001 sources, whose address and publisher it checked one by one (``url_verificada``). Their
  level is the one its record implies (``derived_tier``). It is the second step of IA-242.
* WHAT WAS READ SITE BY SITE: the lots of ``source_registry.OUTLETS``, one file each, with what every site is and the pages that say it.

THE RULE. A level that can hold a fact up needs proof; one that cannot does not:

* ``media`` - an outlet with a newsroom or a publisher somebody can name - takes TWO proofs, and one of them a page that is not the site's own nor a
  listing that takes whatever it is given (``LISTINGS``). A site that says of itself that it is a newspaper, and nobody else does, stays unknown.
* ``aggregator`` - fans, tipsters and betting, scores and data, sites that repost - takes one: it confirms nothing (``fbi.ai.evidence``), exactly
  like an unknown site; what changes is that somebody has looked. A site of a bookmaker or of a betting network is never press, newsroom or not.
* a club, a league and a federation are official and go by their own lots (``club_sources``) or by the directory, never by these.

WHAT CHANGES, for what is read from then on (a fact keeps the level it was stored with): the outlet reads as what it is, and the same story told by
two outlets is confirmed - the rule there always was, which could not count a paper nobody had listed. A site whose record on who plays fails
(``source_record``) confirms nothing, whatever its level. No pick, probability or budget reads any of it.

``plan`` reads; ``apply`` writes only what is missing - a domain that has a level keeps it - with ``added_by = 'owner'``, and ``revert`` takes back
exactly that. Only ``scripts/ia_sources_load.py outlets --apply --confirm-owner`` calls them: the owner re-tiers domains, a run never does.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Final
from urllib.parse import urlparse

import psycopg
from psycopg.rows import tuple_row

from fbi.ai.club_sources import suffixes_of
from fbi.ai.source_registry import (
    OUTLETS,
    Pinned,
    RegistryError,
    Source,
    derived_tier,
    normalize_domain,
    read_pinned,
)

VERSION: Final = "outlet-sources-v1"
FORMAT: Final = "predigol-outlets/1"
NOTE: Final = "IA-595: qué es el sitio, según el directorio de fuentes o con sus pruebas; con el sí del dueño"
"""What ``apply`` writes in ``ai.sources.notes``: how ``revert`` finds its rows."""
NAME_NOTE: Final = "IA-595: nombre del medio, según el directorio de fuentes"
KINDS: Final[Mapping[str, str]] = {"prensa": "media", "aficion": "aggregator", "pronosticos": "aggregator", "datos": "aggregator", "agregador": "aggregator"}
"""What a site is -> the level it has. Only the press holds a fact up."""
LISTINGS: Final = frozenset({"feedspot.com", "organiktrafik.com.tr", "pressbee.net", "pubrio.com", "reletter.com", "semrush.com", "similarweb.com",
                             "statshow.com", "topai.tools", "toplist.vn", "trustpilot.com", "wikitia.com", "zoominfo.com"})
"""Pages that list any site - by a machine, or for whoever asks - and so say nothing of whether it is a newspaper."""


@dataclass(frozen=True, slots=True)
class Outlet:
    """A site and what it is."""

    domain: str
    tier: str
    name: str
    country: str | None = None
    origin: str = "directorio"


def host_of(url: str | None) -> str:
    return (urlparse(url or "").hostname or "").lower().removeprefix("www.")


def _outside(domain: str, url: str) -> bool:
    """Whether a page speaks of the site from outside it: neither its own nor a listing's. Pure."""
    host = host_of(url)
    family = set(suffixes_of(host))
    return bool(host) and domain not in family and host not in suffixes_of(domain) and not family & LISTINGS


_TAIL: Final = re.compile(r"\s+[-\u2013\u2014/]\s.*$|\s*\([^)]*\)")


def outlet_name(raw: str | None) -> str:
    """The name of an outlet as a reader is told it: without the section of the site or the other alphabets the directory writes beside it («LaPresse /
    Calcio» is «LaPresse», «Al-Raya (الراية)» is «Al-Raya»). Pure."""
    text = " ".join(str(raw or "").split())
    return _TAIL.sub("", text).strip() or text


def _shared(names: Sequence[str]) -> str:
    """The name of a domain the directory lists once per desk: what the names have in common («BBC Sport Scotland» and «BBC Sport Wales» are «BBC Sport»),
    or the first of them. Pure."""
    common: list[str] = []
    for words in zip(*(n.split() for n in names), strict=False):
        if len(set(words)) > 1:
            break
        common.append(words[0])
    return " ".join(common) or names[0]


def directory_outlets(sources: Iterable[Source]) -> tuple[list[Outlet], list[str]]:
    """What the directory knows, one per domain and sorted, and the domains left out because it gives them more than one level. Only the sources whose
    address it checked; the clubs have their own way in (``club_sources.directory_sites``). A page of statistics is not a provider's report here: it
    counts as the score sites always did."""
    by_domain: dict[str, list[Source]] = {}
    for s in sources:
        checked = str(s.record.get("url_verificada")).lower() == "true"
        if s.domain and checked and not (s.source_type == "oficial" and str(s.record.get("ambito") or "") == "club"):
            by_domain.setdefault(s.domain, []).append(s)
    out: list[Outlet] = []
    mixed: list[str] = []
    for domain, found in sorted(by_domain.items()):
        tiers = {"aggregator" if s.source_type == "datos" else derived_tier(s) for s in found}
        if len(tiers) > 1:
            mixed.append(domain)
            continue
        name = _shared([outlet_name(s.name) for s in found])
        countries = {str(s.record.get("pais_codigo") or "") for s in found}
        out.append(Outlet(domain, tiers.pop(), name, countries.pop() or None if len(countries) == 1 else None))
    return out, mixed


def lot_outlets(pin: Pinned, *, data: bytes | None = None) -> list[Outlet]:
    """The sites of one lot: only the bytes that were pinned, and each with the proofs its level takes (module docstring, THE RULE). A lot with one that
    lacks them is refused whole."""
    body = json.loads(read_pinned(pin, data=data))
    rows = body.get("sites") or []
    if body.get("format") != FORMAT or body.get("count") != len(rows):
        raise RegistryError(f"{pin.file}: not a lot of outlets, or its count is not its rows")
    out: list[Outlet] = []
    for r in rows:
        domain, kind, name = str(r.get("domain") or ""), str(r.get("kind") or ""), str(r.get("name") or "").strip()
        proofs = [str(p["url"]) for p in r.get("proofs") or [] if p.get("url") and p.get("says")]
        if normalize_domain(domain) != domain or not name or KINDS.get(kind) != r.get("tier") or not proofs:
            raise RegistryError(f"{pin.file}: {domain or '(no domain)'} needs a domain, a name, what it is with its level, and a proof")
        if kind == "prensa" and not (len(set(proofs)) >= 2 and any(_outside(domain, p) for p in proofs)):
            raise RegistryError(f"{pin.file}: {domain} is press with two proofs, one of them not its own nor a listing")
        out.append(Outlet(domain, KINDS[kind], outlet_name(name), str(r.get("country") or "") or None, pin.version))
    if len({o.domain for o in out}) != len(out):
        raise RegistryError(f"{pin.file}: a domain comes twice")
    return out


def outlets(sources: Iterable[Source], lots: Sequence[Pinned] = OUTLETS) -> tuple[list[Outlet], list[str]]:
    """Every site this module knows, one per domain and sorted: the directory's word first, then the lots' in their order."""
    known, mixed = directory_outlets(sources)
    by_domain = {o.domain: o for o in known}
    for pin in lots:
        for o in lot_outlets(pin):
            by_domain.setdefault(o.domain, o)
    return [by_domain[d] for d in sorted(by_domain)], mixed


# ── into ai.sources (written only by the command) ───────────────────────────────────────────────────────────────────────────────────────

@dataclass
class Plan:
    insert: list[Outlet] = field(default_factory=list)
    """Sites ``ai.sources`` does not have: they go in with their level."""
    name: list[Outlet] = field(default_factory=list)
    """Outlets it has with that same level and no name: they get theirs."""
    other_tier: list[tuple[str, str, str]] = field(default_factory=list)
    """(domain, the level it has, the one said here). Reported, never changed."""
    mixed: list[str] = field(default_factory=list)
    already: int = 0

    def counts(self) -> dict[str, int]:
        return {"insert": len(self.insert), "name": len(self.name), "other_tier": len(self.other_tier), "mixed": len(self.mixed), "already": self.already}


SOURCES_SQL: Final = "SELECT domain, tier, name FROM ai.sources"


def plan(conn: psycopg.Connection[Any], known: Sequence[Outlet], *, mixed: Sequence[str] = ()) -> Plan:
    """What ``apply`` would do, against what ``ai.sources`` has now. Reads only."""
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute(SOURCES_SQL)
        current = {str(d): (str(t), str(n or "")) for d, t, n in cur.fetchall()}
    out = Plan(mixed=list(mixed))
    for o in known:
        have = current.get(o.domain)
        if have is None:
            out.insert.append(o)
        elif have[0] != o.tier:
            out.other_tier.append((o.domain, have[0], o.tier))
        elif not have[1]:
            out.name.append(o)
        else:
            out.already += 1
    return out


def apply(conn: psycopg.Connection[Any], p: Plan, *, at: datetime) -> dict[str, int]:
    """Write the plan in the caller's transaction. Never re-tiers a domain."""
    inserted = named = 0
    with conn.cursor() as cur:
        for o in p.insert:
            cur.execute("INSERT INTO ai.sources (domain, tier, name, country, notes, added_by, added_at) VALUES (%s, %s, %s, %s, %s, 'owner', %s) "
                        "ON CONFLICT (domain) DO NOTHING", (o.domain, o.tier, o.name, o.country, NOTE, at))
            inserted += max(cur.rowcount, 0)
        for o in p.name:
            cur.execute("UPDATE ai.sources SET name = %s, notes = %s WHERE domain = %s AND tier = %s AND COALESCE(name, '') = '' AND notes IS NULL",
                        (o.name, NAME_NOTE, o.domain, o.tier))
            named += max(cur.rowcount, 0)
    return {"inserted": inserted, "named": named}


def revert(conn: psycopg.Connection[Any]) -> dict[str, int]:
    """Undo exactly what ``apply`` wrote. The facts already stored keep the level they were stored with."""
    with conn.cursor() as cur:
        cur.execute("DELETE FROM ai.sources WHERE notes = %s AND added_by = 'owner'", (NOTE,))
        deleted = max(cur.rowcount, 0)
        cur.execute("UPDATE ai.sources SET name = NULL, notes = NULL WHERE notes = %s", (NAME_NOTE,))
        unnamed = max(cur.rowcount, 0)
    return {"deleted": deleted, "unnamed": unnamed}


__all__ = ["FORMAT", "KINDS", "LISTINGS", "NAME_NOTE", "NOTE", "VERSION", "Outlet", "Plan", "apply", "directory_outlets", "lot_outlets", "outlet_name",
           "outlets", "plan", "revert"]
