"""A club's official site is an official source about its OWN team (IA-397, ``club-sources-v1``).

THE OWNER'S DECISION (15-dic-2026): «Comunicado oficial de un club: cuenta como fuente oficial, siempre va ser oficial.»

WHY. Measured on 15-dic-2026 (production, 60 days of web evidence):

* 487 items came from the official site of a club that the directory v2 lists and has verified (``tipo: oficial``, ``ambito: club``,
  ``url_verificada``), and 377 of them stayed as rumours («only unknown sources»): the ladder reads the tier of a domain from ``ai.sources``
  (``tiers-v1``), which knew 90 club sites, while the directory has 408. In the fifth sample of the v4 chronicle, a statement on
  atromitosfc.gr about Atromitos' own injured player was told as «rumor sin confirmar».
* The other way round, 33 of the 887 items of the 90 known club sites that name a team were about ANOTHER team - Newcastle's site about
  Manchester United, Tottenham's about Arsenal and Hull, Milan's about Parma - and stood as CONFIRMED, which the directory itself denies
  («lesiones: confirma (solo del propio club)»).

Two pieces, and nothing else changes:

* ``plan`` / ``apply`` - the verified club sites of the directory in force go into ``ai.sources`` as ``club`` (``added_by = 'owner'``,
  with the club's name), and the club sites that were seeded get their club's name. A domain that is already there with another tier is
  reported and never re-tiered; a domain the directory gives to more than one club (the pages of a league) is left out. Only
  ``scripts/ia_sources_load.py clubs --apply --confirm-owner`` writes, and ``--revert`` undoes exactly what it wrote. The tier of an item is
  the one its domain had when it was stored (``fbi.ai.evidence.store``): what was stored before keeps it.
* ``foreign_ids`` - which items of a club's site are about another team. They count as a media outlet's: they inform, they do not confirm
  (``fbi.ai.evidence.Row.foreign``). The club's own team is the item's team when one of the team's names IS the club's name and none of the
  opponent's is, or when the club's name fits the team and not its opponent (a derby: Manchester City's site about Manchester United is
  about the other team). An item about no team (a kick-off time) and a club site without a name keep the standing they had.

A club's site, dated, about its own team, is CONFIRMED alone («an official source (club) with a date»); undated, it is PROBABLE - a page
without a date may be an old statement - and never a rumour.

THE CLUBS THE DIRECTORY DOES NOT HAVE (IA-570; the owner, 26-dic-2026: «Si añadir todas estas fuentes y entre mas mejor»). On Boxing Day 85
of every 100 pieces of news came from sites of no known level: it is the English pyramid's day, the club's own site is where the news is,
and the directory has none of League One, League Two or the National League. ``supplement_sites`` reads the lots of sites found one by one
(``source_registry.CLUB_SITES``), each with two proofs that it is the club's; ``plan_supplement`` / ``apply(note=...)`` /
``revert_supplement`` write them and take them back apart from the directory's. A lot may also hold the official site of a league (``tier``:
``competition``; IA-630): the leagues below the National League publish the previews and the scorers of their own matches.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Final

import psycopg
from psycopg.rows import tuple_row

from fbi.ai.source_registry import (
    CLUB_SITES,
    Pinned,
    RegistryError,
    Source,
    normalize_domain,
    read_pinned,
)
from fbi.people.identity.names import CLUB_WORDS, alias_key, names_compatible, tokens

VERSION: Final = "club-sources-v1"
NOTE: Final = "IA-397: sitio oficial del club (directorio v2); decisión del dueño del 15-dic-2026"
"""What ``apply`` writes in ``ai.sources.notes``: how ``--revert`` finds its rows."""
SUPPLEMENT_NOTE: Final = "IA-570: sitio oficial del club, con dos pruebas; decisión del dueño del 26-dic-2026"
"""...and what it writes beside a site of the lots: how ``revert_supplement`` finds its rows, whatever the lot."""
PROOFS: Final = frozenset({"reference", "wikidata", "page_read", "redirect"})
SEP: Final = ";"

SEEDED_NAMES: Final[Mapping[str, tuple[str, ...]]] = {
    "afcb.co.uk": ("AFC Bournemouth", "Bournemouth"),
    "americadecali.co": ("América de Cali",),
    "athletic-club.eus": ("Athletic Club", "Athletic Bilbao"),
    "borussia.de": ("Borussia Mönchengladbach",),
    "cagliaricalcio.com": ("Cagliari Calcio", "Cagliari"),
    "cpfc.co.uk": ("Crystal Palace",),
    "eintracht.com": ("Eintracht Frankfurt",),
    "fcnantes.com": ("FC Nantes", "Nantes"),
    "fcstpauli.com": ("FC St. Pauli", "St. Pauli"),
    "fulhamfc.com": ("Fulham FC", "Fulham"),
    "gironafc.cat": ("Girona FC", "Girona"),
    "hellasverona.it": ("Hellas Verona", "Verona"),
    "hsv.de": ("Hamburger SV",),
    "nottinghamforest.co.uk": ("Nottingham Forest",),
    "ol.fr": ("Olympique Lyonnais", "Lyon"),
    "rbleipzig.com": ("RB Leipzig",),
    "rcdmallorca.es": ("RCD Mallorca", "Mallorca"),
    "realoviedo.es": ("Real Oviedo", "Oviedo"),
    "safc.com": ("Sunderland",),
    "scbraga.pt": ("SC Braga", "Braga"),
    "sevillafc.es": ("Sevilla FC", "Sevilla"),
    "staderennais.com": ("Stade Rennais", "Rennes"),
    "torinofc.it": ("Torino FC", "Torino"),
    "tsg-hoffenheim.de": ("TSG Hoffenheim", "1899 Hoffenheim"),
    "vfl-wolfsburg.de": ("VfL Wolfsburg", "Wolfsburg"),
    "werder.de": ("Werder Bremen",),
}
"""The club sites seeded in ``ai.sources`` (``fbi.ai.evidence.seed_rows``) that the directory v2 does not list: their club, written here."""


@dataclass(frozen=True, slots=True)
class ClubSite:
    domain: str
    names: tuple[str, ...]
    country: str | None = None
    source_id: str | None = None
    tier: str = "club"
    """What it is the official site of: a club or, in the lots, a league (``competition``)."""

    @property
    def name(self) -> str:
        return SEP.join(self.names)


def _verified(source: Source) -> bool:
    return source.record.get("url_verificada") is True or str(source.record.get("url_verificada")).lower() == "true"


def directory_sites(sources: Iterable[Source], *, verified_only: bool = True) -> tuple[list[ClubSite], list[str]]:
    """The official sites of the clubs of a directory, one per domain (sorted), and the domains left out because the directory gives them to
    more than one club - a league's pages about each of its clubs are the league's, not a club's. ``verified_only``: only the sites whose
    address the directory checked (``url_verificada``) - the ones that may come IN; to NAME a site ``ai.sources`` already has as a club,
    any of them says which club it is."""
    by_domain: dict[str, list[Source]] = {}
    for s in sources:
        if s.source_type == "oficial" and str(s.record.get("ambito") or "") == "club" and s.domain and (_verified(s) or not verified_only):
            by_domain.setdefault(s.domain, []).append(s)
    sites: list[ClubSite] = []
    shared: list[str] = []
    for domain, found in sorted(by_domain.items()):
        if len(found) > 1:
            shared.append(domain)
            continue
        s = found[0]
        raw = str(s.record.get("clubes_cubiertos") or s.name or "")
        names = tuple(dict.fromkeys(n.strip() for n in raw.split(SEP) if n.strip()))
        if names:
            sites.append(ClubSite(domain, names, str(s.record.get("pais_codigo") or "") or None, s.source_id))
    return sites, shared


def lot_sites(pin: Pinned, *, data: bytes | None = None) -> list[ClubSite]:
    """The sites of one lot: only the bytes that were pinned, and every site a domain, a club and two proofs. A lot with one that lacks
    them is refused whole (``RegistryError``): nobody else reads it before it is written."""
    body = json.loads(read_pinned(pin, data=data))
    rows = body.get("sites") or []
    if body.get("format") != "predigol-club-sites/1" or body.get("count") != len(rows):
        raise RegistryError(f"{pin.file}: not a lot of club sites, or its count is not its rows")
    out: list[ClubSite] = []
    for r in rows:
        domain, names = str(r.get("domain") or ""), tuple(str(n).strip() for n in r.get("clubs") or [] if str(n).strip())
        proofs = [p for p in r.get("proofs") or [] if p.get("kind") in PROOFS and (p.get("url") or p.get("says"))]
        tier = str(r.get("tier") or "club")
        if normalize_domain(domain) != domain or not names or any(SEP in n for n in names) or len(proofs) < 2 or tier not in ("club", "competition"):
            raise RegistryError(f"{pin.file}: {domain or '(no domain)'} needs a domain, its club and two proofs")
        out.append(ClubSite(domain, names, str(r.get("country") or "") or None, pin.version, tier))
    if len({s.domain for s in out}) != len(out):
        raise RegistryError(f"{pin.file}: a domain comes twice")
    return out


def supplement_sites(lots: Sequence[Pinned] = CLUB_SITES) -> list[ClubSite]:
    """The sites of every lot, one per domain (the first lot that has it), sorted."""
    by_domain: dict[str, ClubSite] = {}
    for pin in lots:
        for site in lot_sites(pin):
            by_domain.setdefault(site.domain, site)
    return [by_domain[d] for d in sorted(by_domain)]


def split_names(raw: str | None) -> tuple[str, ...]:
    return tuple(n.strip() for n in str(raw or "").split(SEP) if n.strip())


# ── the owner's list into ai.sources (written only by the command) ──────────────────────────────────────────────────────────────

@dataclass
class Plan:
    insert: list[ClubSite] = field(default_factory=list)
    """Club sites ``ai.sources`` does not have: they go in as ``club``."""
    name: list[ClubSite] = field(default_factory=list)
    """Club sites ``ai.sources`` has as ``club`` without a name: they get their club's."""
    other_tier: list[tuple[str, str]] = field(default_factory=list)
    """(domain, tier): a club site ``ai.sources`` already has with another tier. Reported, never changed."""
    shared: list[str] = field(default_factory=list)
    unnamed: list[str] = field(default_factory=list)
    """Club sites of ``ai.sources`` whose club nobody says: they keep the standing they had (``foreign_ids`` does not judge them)."""
    named: int = 0
    """Club sites that already had a name: nothing to do."""

    def counts(self) -> dict[str, int]:
        return {"insert": len(self.insert), "name": len(self.name), "other_tier": len(self.other_tier), "shared": len(self.shared),
                "unnamed": len(self.unnamed), "already_named": self.named}


SOURCES_SQL: Final = "SELECT domain, tier, name FROM ai.sources"


def plan(conn: psycopg.Connection[Any], sites: Sequence[ClubSite], *, shared: Sequence[str] = (), known: Sequence[ClubSite] = ()) -> Plan:
    """What ``apply`` would do, against what ``ai.sources`` has now. Reads only. ``sites``: the verified club sites that may come in;
    ``known``: every club site of the directory, to name the club rows ``ai.sources`` already has (``SEEDED_NAMES`` for the ones the
    directory does not list)."""
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute(SOURCES_SQL)
        current = {str(d): (str(t), str(n or "")) for d, t, n in cur.fetchall()}
    out = Plan(shared=list(shared))
    listed = {s.domain for s in sites}
    for site in sites:
        have = current.get(site.domain)
        if have is None:
            out.insert.append(site)
        elif have[0] != site.tier:
            out.other_tier.append((site.domain, have[0]))
        elif not have[1]:
            out.name.append(site)
        else:
            out.named += 1
    by_domain = {s.domain: s for s in known}
    for domain, (tier, name) in sorted(current.items()):
        if tier != "club" or domain in listed:
            continue
        if name:
            out.named += 1
            continue
        found = by_domain.get(domain) or (ClubSite(domain, SEEDED_NAMES[domain]) if domain in SEEDED_NAMES else None)
        if found is None:
            out.unnamed.append(domain)
        else:
            out.name.append(found)
    return out


def plan_supplement(conn: psycopg.Connection[Any], sites: Sequence[ClubSite]) -> Plan:
    """What ``apply`` would do with the lots, and with nothing else: a club site the lots do not have is not theirs to name."""
    p = plan(conn, sites)
    listed = {s.domain for s in sites}
    return Plan(insert=p.insert, name=[s for s in p.name if s.domain in listed], other_tier=p.other_tier,
                named=len(sites) - len(p.insert) - len(p.other_tier) - sum(s.domain in listed for s in p.name))


def apply(conn: psycopg.Connection[Any], p: Plan, *, at: datetime, note: str = NOTE) -> dict[str, int]:
    """Write the plan in the caller's transaction: insert the new club sites, name the seeded ones. Never re-tiers a domain."""
    inserted = named = 0
    with conn.cursor() as cur:
        for site in p.insert:
            cur.execute("INSERT INTO ai.sources (domain, tier, name, country, notes, added_by, added_at) "
                        "VALUES (%s, %s, %s, %s, %s, 'owner', %s) ON CONFLICT (domain) DO NOTHING",
                        (site.domain, site.tier, site.name, site.country, note, at))
            inserted += max(cur.rowcount, 0)
        for site in p.name:
            cur.execute("UPDATE ai.sources SET name = %s, notes = %s WHERE domain = %s AND tier = %s AND COALESCE(name, '') = '' "
                        "AND notes IS NULL", (site.name, note, site.domain, site.tier))
            named += max(cur.rowcount, 0)
    return {"inserted": inserted, "named": named}


def revert(conn: psycopg.Connection[Any], *, note: str = NOTE) -> dict[str, int]:
    """Undo exactly what ``apply`` wrote: the rows it inserted go, the names it gave are taken back. The items already stored keep the tier
    they were stored with."""
    with conn.cursor() as cur:
        cur.execute("DELETE FROM ai.sources WHERE notes = %s AND added_by = 'owner'", (note,))
        deleted = max(cur.rowcount, 0)
        cur.execute("UPDATE ai.sources SET name = NULL, notes = NULL WHERE notes = %s AND added_by = 'seed'", (note,))
        unnamed = max(cur.rowcount, 0)
    return {"deleted": deleted, "unnamed": unnamed}


def revert_supplement(conn: psycopg.Connection[Any]) -> dict[str, int]:
    """Take back the sites of the lots, and leave the directory's."""
    return revert(conn, note=SUPPLEMENT_NOTE)


# ── whose team: what the ladder reads ─────────────────────────────────────────────────────────────────────────────────────────────

_PAREN: Final = re.compile(r"\(([^)]*)\)")


def variants(names: Iterable[str]) -> tuple[str, ...]:
    """A club's names and what each says in parentheses as a name of its own: ``Budapest Honvéd FC (Kispest-Honvéd)`` is also
    ``Budapest Honvéd FC`` and ``Kispest-Honvéd``."""
    out: list[str] = []
    for n in names:
        if not n:
            continue
        out.append(n)
        bare = " ".join(_PAREN.sub(" ", n).split())
        if bare and bare != n:
            out.append(bare)
        out.extend(inner.strip() for inner in _PAREN.findall(n) if inner.strip())
    return tuple(dict.fromkeys(out))


def _words(names: Iterable[str]) -> set[str]:
    return {t for n in names if n for t in tokens(n) if t not in CLUB_WORDS and len(t) >= 3}


def owns(club: Sequence[str], team: Sequence[str], other: Sequence[str] | None) -> bool:
    """Whether a club's site speaks of its own team. ``club``: the club's names; ``team``: the names of the team the item is about;
    ``other``: its opponent's, or None when the item belongs to no match.

    Its own when one of the team's names IS one of the club's and none of the opponent's is. Otherwise the club's name must share more of
    its words with the team than with the opponent (``Budapest Honvéd`` and ``Ferencváros Budapest``: two words against one), and a tie is
    not its own (``Manchester City``'s site about ``Manchester United``). Without an opponent to tell them apart, only the very name counts:
    ``Real Madrid`` shares a word with ``Atlético Madrid``."""
    names = variants(club)
    exact = {alias_key(n) for n in names}
    if not exact or not team:
        return False
    team_exact = any(alias_key(n) in exact for n in team if n)
    other_exact = other is not None and any(alias_key(n) in exact for n in other if n)
    if team_exact and not other_exact:
        return True
    if other is None or other_exact:
        return False
    words = _words(names)
    mine, theirs = len(words & _words(team)), len(words & _words(other))
    if mine or theirs:
        return mine > theirs
    return names_compatible(names, team, person=False) and not names_compatible(names, other, person=False)  # an acronym (QPR)


def suffixes_of(host: str) -> list[str]:
    """The domain and its parents, the most specific first (``fbi.ai.evidence.tier_of`` reads them in that order)."""
    parts = host.split(".")
    return [".".join(parts[i:]) for i in range(len(parts) - 1)]


CLUB_NAMES_SQL: Final = "SELECT domain, name FROM ai.sources WHERE tier = 'club' AND domain = ANY(%s) AND COALESCE(name, '') <> ''"
FIXTURE_TEAMS_SQL: Final = "SELECT id, home_team_id, away_team_id FROM core.fixtures WHERE id = ANY(%s)"
TEAM_NAMES_SQL: Final = "SELECT id, name, short_name FROM core.teams WHERE id = ANY(%s)"
ALIASES_SQL: Final = ("SELECT entity_id, alias FROM core.entity_aliases_live WHERE entity_type = 'team' AND entity_id = ANY(%s)",
                      "SELECT team_id, alias FROM core.team_aliases WHERE team_id = ANY(%s)")
"""The names of a team (AD-H02's live aliases, else the old table), read as ``fbi.ai.source_select.team_aliases`` reads them."""


def team_names(conn: psycopg.Connection[Any], team_ids: Sequence[int]) -> dict[int, tuple[str, ...]]:
    """Every name of each team: its name, its short name and its aliases."""
    ids = sorted(set(team_ids))
    if not ids:
        return {}
    out: dict[int, list[str]] = {}
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute(TEAM_NAMES_SQL, (ids,))
        for tid, name, short in cur.fetchall():
            out.setdefault(int(tid), []).extend(str(n) for n in (name, short) if n)
    for sql in ALIASES_SQL:
        found: dict[int, list[str]] = {}
        try:
            with conn.transaction(), conn.cursor(row_factory=tuple_row) as cur:
                cur.execute(sql, (ids,))
                for tid, alias in cur.fetchall():
                    found.setdefault(int(tid), []).append(str(alias))
        except psycopg.Error:
            continue
        if found:
            for tid, aliases in found.items():
                out.setdefault(tid, []).extend(aliases)
            break
    return {tid: tuple(dict.fromkeys(names)) for tid, names in out.items()}


def foreign_ids(conn: psycopg.Connection[Any], raw: Sequence[Mapping[str, Any]], *, fixture_id: int | None = None) -> set[int]:
    """The ids of the items of a club's site that are about another team (``owns`` is false). Only items stored with the tier ``club``, about
    a team, from a club site ``ai.sources`` names are judged; the rest keep their standing. ``fixture_id``: the match being decided, whose
    teams tell a derby apart for an item that belongs to no match."""
    candidates = [r for r in raw if r.get("source_tier") == "club" and r.get("team_id") is not None and r.get("source_domain")]
    if not candidates:
        return set()
    hosts = {str(r["source_domain"]) for r in candidates}
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute(CLUB_NAMES_SQL, (sorted({s for h in hosts for s in suffixes_of(h)}),))
        named = {str(d): split_names(n) for d, n in cur.fetchall()}
    club_of = {h: next((named[s] for s in suffixes_of(h) if s in named), ()) for h in hosts}
    candidates = [r for r in candidates if club_of[str(r["source_domain"])]]
    if not candidates:
        return set()
    fixtures = {int(r["fixture_id"]) for r in candidates if r.get("fixture_id") is not None}
    if fixture_id is not None:
        fixtures.add(int(fixture_id))
    pairs: dict[int, tuple[int, int]] = {}
    if fixtures:
        with conn.cursor(row_factory=tuple_row) as cur:
            cur.execute(FIXTURE_TEAMS_SQL, (sorted(fixtures),))
            pairs = {int(f): (int(h), int(a)) for f, h, a in cur.fetchall()}
    teams = {int(r["team_id"]) for r in candidates} | {t for pair in pairs.values() for t in pair}
    names = team_names(conn, sorted(teams))
    out: set[int] = set()
    for r in candidates:
        team = int(r["team_id"])
        fixture = r.get("fixture_id") if r.get("fixture_id") is not None else fixture_id
        pair = pairs.get(int(fixture)) if fixture is not None else None
        other: tuple[str, ...] | None = None
        if pair is not None and team in pair:
            other = names.get(pair[1] if team == pair[0] else pair[0], ())
        if not owns(club_of[str(r["source_domain"])], names.get(team, ()), other):
            out.add(int(r["id"]))
    return out


__all__ = ["CLUB_NAMES_SQL", "NOTE", "SEEDED_NAMES", "SUPPLEMENT_NOTE", "VERSION", "ClubSite", "Plan", "apply", "directory_sites",
           "foreign_ids", "lot_sites", "owns", "plan", "plan_supplement", "revert", "revert_supplement", "split_names", "suffixes_of",
           "supplement_sites", "team_names", "variants"]
