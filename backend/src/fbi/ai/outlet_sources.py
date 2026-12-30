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

TWO OF ONE HOUSE ARE ONE VOICE. «Dos medios que cuentan lo mismo» is worth something when they are two: the regional papers of a group carry the same text
under several names (the directory says it of Reach), and with sixteen papers of National World in the list the rule would confirm a story with itself.
``publisher_of`` says who publishes a site - the directory's group, the lot's, or the registered domain -, and who counts outlets counts those
(``fbi.ai.evidence``, the reader's page). It needs no level and no yes of the owner: it can only make a «Confirmado» harder to reach.

AN OUTLET HAS A NAME, and the reader is told it: «según La Nazione» and not «según lanazione.it». ``name_of`` gives it - from the directory, the clubs'
sites, the lots and a short list written by hand -, and ``named`` puts it in a sentence that says the address. Neither needs a yes: nothing stored
changes, no level either, only what a page writes on its way out.

AND A LANGUAGE (IA-633): ``lang_of`` gives the one language the directory says an outlet writes in («idiomas»), for the page that sends a reader
first to an article they can read (``fbi.ai.page_lang``). An outlet with several, or one nobody listed, has none: nothing is guessed. A desk that
writes in another language than its house, on an address of its own inside the house's, is told by hand (``EDITIONS``).

WHAT CHANGES, for what is read from then on (a fact keeps the level it was stored with): the outlet reads as what it is, and the same story told by
two outlets is confirmed - the rule there always was, which could not count a paper nobody had listed. A site whose record on who plays fails
(``source_record``) confirms nothing, whatever its level. No pick, probability or budget reads any of it.

``plan`` reads; ``apply`` writes only what is missing - a domain that has a level keeps it - with ``added_by = 'owner'``, and ``revert`` takes back
exactly that. Only ``scripts/ia_sources_load.py outlets --apply --confirm-owner`` calls them: the owner re-tiers domains, a run never does.
"""

from __future__ import annotations

import json
import re
import unicodedata
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from functools import lru_cache
from typing import Any, Final
from urllib.parse import urlparse

import psycopg
from psycopg.rows import tuple_row

from fbi.ai.club_sources import SEEDED_NAMES, directory_sites, suffixes_of, supplement_sites
from fbi.ai.source_registry import (
    OUTLETS,
    Pinned,
    RegistryError,
    Source,
    bundled_directory,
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
LISTINGS: Final = frozenset({"ahrefstop.com", "bestref.net", "cbinsights.com", "feedspot.com", "organiktrafik.com.tr", "pressbee.net", "pubrio.com",
                             "reletter.com", "semrush.com", "similarweb.com", "statshow.com", "topai.tools", "toplist.vn", "trustpilot.com", "webwiki.de",
                             "wikitia.com", "zoominfo.com"})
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


def lot_names(pin: Pinned) -> dict[str, str]:
    """What the sites of a lot call themselves, also the ones it leaves without a level: a name proves nothing, and a reader is better told it."""
    names = {str(d): outlet_name(str(n)) for d, n in (json.loads(read_pinned(pin)).get("names") or {}).items()}
    return names | {o.domain: o.name for o in lot_outlets(pin)}


def outlets(sources: Iterable[Source], lots: Sequence[Pinned] = OUTLETS) -> tuple[list[Outlet], list[str]]:
    """Every site this module knows, one per domain and sorted: the directory's word first, then the lots' in their order."""
    known, mixed = directory_outlets(sources)
    by_domain = {o.domain: o for o in known}
    for pin in lots:
        for o in lot_outlets(pin):
            by_domain.setdefault(o.domain, o)
    return [by_domain[d] for d in sorted(by_domain)], mixed


# ── who publishes it ──────────────────────────────────────────────────────────────────────────────────────────────────────────────────

HOUSES: Final[tuple[tuple[re.Pattern[str], str], ...]] = tuple((re.compile(p), house) for p, house in (
    (r"\breach\b", "reach"), (r"newsquest", "newsquest"), (r"national world|iconic media|media concierge", "national world"),
    (r"\bdmgt?\b|daily mail and general", "dmg"), (r"\bprisa\b", "prisa"), (r"\bespn\b", "espn"), (r"\brcs\b", "rcs"), (r"madsack", "madsack"),
    (r"grupo vierci", "vierci"), (r"demiroren", "demiroren"), (r"iliffe", "iliffe"), (r"grupo (?:o )?globo", "globo"), (r"mediahuis", "mediahuis")))
"""The houses the directory writes in more than one way, and what they are called here."""
HOUSE_OF: Final[Mapping[str, str]] = {"tuttomercatoweb.com": "tc c", "todomercadoweb.es": "tc c", "leicestermercury.co.uk": "reach"}
"""An outlet PrediGol reads whose house neither the directory nor its lot says: the one its own network page names, or its article in Wikipedia (read on 27
and 28 Dec 2026)."""
_LEGAL: Final = re.compile(r"\b(?:plc|ltd|limited|llc|inc|gmbh|co|kg|ag|a ?s|s ?a ?s?|s ?r ?l ?s?|s ?p ?a|b ?v|n ?v|the)\b")
SECOND_LEVEL: Final = frozenset({"ac", "co", "com", "edu", "gob", "gov", "net", "or", "org"})
"""What stands before a country in an address and is nobody's name (``bbc.co.uk``, ``ole.com.ar``)."""


def house(raw: str | None) -> str | None:
    """Who publishes an outlet, as one key whatever the way it was written («Newsquest (Gannett)» and «Newsquest» are one house). Pure."""
    text = unicodedata.normalize("NFKD", str(raw or "")).encode("ascii", "ignore").decode().lower()
    for pattern, known in HOUSES:
        if pattern.search(text):
            return known
    bare = " ".join(_LEGAL.sub(" ", re.sub(r"[^a-z0-9]+", " ", re.sub(r"\([^)]*\)", " ", text))).split())
    return bare or None


@lru_cache(maxsize=1)
def _houses() -> Mapping[str, str]:
    """Domain -> its house, from the directory and the lots of the code that is running. A file that cannot be read gives nobody a house: every
    domain is then an outlet of its own, as it always was."""
    try:
        out = {s.domain: h for s in bundled_directory().sources if s.domain and (h := house(str(s.record.get("grupo_editorial") or "")))} | dict(HOUSE_OF)
        for pin in OUTLETS:
            out |= {str(r["domain"]): h for r in json.loads(read_pinned(pin))["sites"] if (h := house(r.get("group")))}
    except (OSError, ValueError, KeyError):
        return {}
    return out


def publisher_of(host: str | None) -> str | None:
    """Who publishes a page, for counting how many outlets tell a thing: the house of its site, or else the site itself without the part of its address
    that is only a section or an edition (``es.marca.com``, ``amp.marca.com``). None without a host. Pure but for the two pinned files."""
    name = (host or "").lower().removeprefix("www.").strip(".")
    if not name:
        return None
    known = _houses()
    found = next((known[d] for d in suffixes_of(name) if d in known), None)
    if found is not None:
        return found
    labels = name.split(".")
    keep = 3 if len(labels) >= 3 and labels[-2] in SECOND_LEVEL and len(labels[-1]) == 2 else 2
    return ".".join(labels[-keep:])


# ── what it is called ─────────────────────────────────────────────────────────────────────────────────────────────────────────────────

NAMES: Final[Mapping[str, str]] = {
    "163.com": "NetEase", "2026campeones.com": "2026 Campeones", "365scores.com": "365Scores", "90min.com": "90min",
    "africasoccer.com": "Africa Soccer", "agimeg.it": "Agimeg", "antena2.com": "Antena 2", "arriyadiyah.com": "Arriyadiyah",
    "banburyguardian.co.uk": "Banbury Guardian", "besoccer.com": "BeSoccer", "bucksfreepress.co.uk": "Bucks Free Press",
    "cambridgeindependent.co.uk": "Cambridge Independent", "canalrcn.com": "Canal RCN", "caughtoffside.com": "CaughtOffside",
    "colombia.com": "Colombia.com", "corrieredellacalabria.it": "Corriere della Calabria", "corriereromagna.it": "Corriere Romagna",
    "csl-china.com": "Chinese Super League", "dailystar.co.za": "Daily Star (Sudáfrica)", "diadejogo.pt": "Dia de Jogo", "diarionotia.com": "Notia",
    "diez.bo": "Diez (Bolivia)", "directvsports.com": "DIRECTV Sports", "doncasterfreepress.co.uk": "Doncaster Free Press",
    "elfutbolero.com.co": "El Futbolero Colombia", "elgoldigital.com": "ElGOLdigital", "espn.co.uk": "ESPN", "espndeportes.com": "ESPN Deportes",
    "eurosport.com": "Eurosport", "eurosport.es": "Eurosport", "fabrizioromano.com": "Fabrizio Romano", "facebook.com": "Facebook",
    "flashscore.com": "Flashscore", "foot01.com": "Foot01", "footystats.org": "FootyStats", "fotmob.com": "FotMob", "globo.com": "Globo",
    "globoesporte.globo.com": "ge", "goal.com": "Goal", "golcaracol.com": "Gol Caracol", "harboroughmail.co.uk": "Harborough Mail",
    "ilgiornaledivicenza.it": "Il Giornale di Vicenza", "injuriesandsuspensions.com": "Injuries and Suspensions", "injurywire.com": "Injury Wire",
    "instagram.com": "Instagram", "jarayid.com": "Jarayid", "jornada.com.pe": "Diario Jornada", "leccezionale.it": "Leccezionale",
    "lentedesportiva.com": "Lente Desportiva", "minuto60.com": "Minuto60", "ovacion.com.uy": "Ovación", "quotidiano.net": "Quotidiano Nazionale",
    "rcnradio.com": "RCN Radio", "readingchronicle.co.uk": "Reading Chronicle", "reddit.com": "Reddit", "rotowire.com": "RotoWire",
    "sapo.pt": "SAPO", "sky.it": "Sky", "sloughexpress.co.uk": "Slough Express", "soccerway.com": "Soccerway", "sofascore.com": "Sofascore",
    "southwalesargus.co.uk": "South Wales Argus", "sportbild.de": "Sport Bild", "sportscapemagazine.com": "Sportscape Magazine",
    "squawka.com": "Squawka", "stratford-herald.com": "Stratford Herald", "stroudtimes.com": "Stroud Times", "suffolknews.co.uk": "Suffolk News",
    "t.me": "Telegram", "teamtalk.com": "TEAMtalk", "theathletic.co.uk": "The Athletic", "theathletic.com": "The Athletic",
    "theeurotimes.com": "The Euro Times", "thefalse9.com": "The False 9", "thegoalstorm.com": "TheGoalStorm", "thetimes.co.uk": "The Times",
    "theweek.in": "The Week", "threads.net": "Threads", "tiktok.com": "TikTok", "transfermarkt.de": "Transfermarkt",
    "transfermarkt.es": "Transfermarkt", "tuttoatalanta.com": "TuttoAtalanta", "twitter.com": "X", "vavel.com": "VAVEL",
    "vicenzareport.it": "Vicenza Report", "voetbalinternational.nl": "Voetbal International", "watfordobserver.co.uk": "Watford Observer",
    "whoscored.com": "WhoScored", "wirralglobe.co.uk": "Wirral Globe", "world-today-news.com": "World Today News", "x.com": "X",
    "youtube.com": "YouTube"}
"""Outlets PrediGol reads that neither the directory nor the lots name, or that they name by one of their desks («Goal Brasil»)."""
_FOREIGN: Final = re.compile(r"[^\W\d_a-zA-Z\u00c0-\u024f\u1e00-\u1eff]")
"""A letter of an alphabet that is not ours: an outlet whose name is written in one is told by its address."""


@lru_cache(maxsize=1)
def _names() -> Mapping[str, str]:
    """Domain -> the name a reader knows it by: by hand, the lots, the clubs' own sites, the directory (also the outlets whose address it could not open:
    what it is called does not depend on that). A file that cannot be read names nobody, and every page is told by its address, as it always was."""
    try:
        sources = bundled_directory().sources
        desks: dict[str, list[str]] = {}
        for s in sources:
            if s.domain and not (s.source_type == "oficial" and str(s.record.get("ambito") or "") == "club"):
                desks.setdefault(s.domain, []).append(outlet_name(s.name))
        found = {domain: _shared(names) for domain, names in desks.items()}
        clubs = [*directory_sites(sources, verified_only=False)[0], *supplement_sites()]
        found |= {c.domain: outlet_name(c.names[0]) for c in clubs} | {d: names[0] for d, names in SEEDED_NAMES.items()}
        for pin in OUTLETS:
            found |= lot_names(pin)
    except (OSError, ValueError, KeyError):
        found = {}
    return {d: n for d, n in (found | dict(NAMES)).items() if n and _FOREIGN.search(n) is None}


def name_of(host: str | None) -> str | None:
    """What an outlet is called, by the address of its page («La Nazione» for ``www.lanazione.it``); None when nobody told PrediGol. Pure but for the
    pinned files."""
    name = (host or "").strip().lower().removeprefix("www.").strip(".")
    known = _names()
    return next((known[d] for d in suffixes_of(name) if d in known), None) if name else None


EDITIONS: Final[Mapping[str, str]] = {"espndeportes.espn.com": "es"}
"""A desk on its house's address that writes in another language than the house's one in the directory (IA-633)."""
_LANG: Final = re.compile(r"^[a-z]{2,3}$")


@lru_cache(maxsize=1)
def _langs() -> Mapping[str, str]:
    """Domain -> the one language its outlet writes in, by the directory. A domain whose desks write in more than one has none. A file that cannot be
    read tells nobody's, as ``_names``."""
    told: dict[str, set[str]] = {}
    try:
        for s in bundled_directory().sources:
            if s.domain:
                told.setdefault(s.domain, set()).update(w for w in re.split(r"[,;/\s]+", str(s.record.get("idiomas") or "").lower()) if w)
    except (OSError, ValueError, KeyError):
        return {}
    one = {d: next(iter(words)) for d, words in told.items() if len(words) == 1}
    return {d: w for d, w in one.items() if _LANG.match(w)} | dict(EDITIONS)


def lang_of(host: str | None) -> str | None:
    """The one language an outlet writes in, by the address of its page («es» for ``colombia.as.com``); None when the directory gives it several
    or does not know it. Pure but for the pinned files."""
    name = (host or "").strip().lower().removeprefix("www.").strip(".")
    known = _langs()
    return next((known[d] for d in suffixes_of(name) if d in known), None) if name else None


_ADDRESS: Final = re.compile(r"(?<![\w@/.\-])(?:https?://)?(?P<host>(?:[a-z0-9\-]+\.)+[a-z]{2,})(?![\w/\-@])", re.I)


def named(text: str) -> str:
    """A sentence for a reader with the outlets by their name: «según lanazione.it» is «según La Nazione». An address nobody has named stays as it is,
    without its «www.». Pure but for the pinned files."""
    return _ADDRESS.sub(lambda m: name_of(m["host"]) or re.sub(r"(?i)^www\.", "", m["host"]), text)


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


__all__ = ["FORMAT", "KINDS", "LISTINGS", "NAME_NOTE", "NOTE", "VERSION", "Outlet", "Plan", "apply", "directory_outlets", "house", "lot_outlets", "name_of",
           "named", "outlet_name", "outlets", "plan", "publisher_of", "revert"]
