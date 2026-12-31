"""Evidence: what is known about a match from outside the numbers, where it comes from, and how far
to trust it.

Every item keeps its source (name, URL when it is a web page, the RAW payload when it came from the
data provider), its dates (published, retrieved, the moment it applies to), the source's TIER and a
STATUS that the server - never a model - decides:

    CONFIRMED      an official source (federation, league, club) with a date; the confirmed line-up; or
                   two independent media outlets saying the same thing
    PROBABLE       one media outlet or journalist; the data provider's injury report
    RUMOR          an aggregator, a social post or an unknown site, alone
    CONTRADICTORY  sources of comparable standing disagree, and nothing newer settles it
    OUTDATED       superseded by something newer of equal or higher standing, no longer reported by the
                   provider, or too old for the match it is about

A model may extract items from a page and propose a reading; it cannot raise a status. Rumours stay
rumours: a review may mention one only as such (``fbi.ai.claims``).

IA-554 (the owner's fifth axis, step 3; his yes of 24 Dec 2026). WHO PLAYS, told by the web, is no longer judged by the list its source is
in but by what the source has got right (``fbi.ai.source_record``: every «he is out» set against the official matchday list of its match):

    CONFIRMED      as above - nothing changes
    RUMOR          only sources whose measured record FAILS (20 or more judged in 30 days, under 80 % held) - whatever their tier - and
                   social posts; a source that fails does not count among the independent outlets that confirm either
    PROBABLE       every other source: one with a good record, or one that has no record yet

and the official matchday list decides when it comes out: the absence of a player who is in it (the eleven or the bench) is OUTDATED, the
absence of one who is not in a whole list is CONFIRMED - for a fact of the web too, by the player the two squads told
(``attributes.squad_player_id``, IA-553). Every other story (a coach, a signing, a statement) keeps the rules above.

WHAT A PICK READS DOES NOT CHANGE. Read in production on 24 Dec 2026, the record moves 2,242 of 5,354 «he is out» from RUMOR to PROBABLE
in 14 days, and the reviews, the decisions and the pick of the day by argument count a PROBABLE absence and not a rumour: what a pick should
read of this is the owner's seventh axis, measured. Until then the status a reader is told is ``status``, and the one the rules before
IA-554 give is kept beside it, at the end of ``status_reason`` (``fbi.ai.news_certainty.before``): the packet hands the reviews that one
(``fbi.ai.packet``) and tells the chronicle the other (its ``news_certainty`` block). Of the official list a pick reads only what it
DISPROVES: a player who is in it is not absent for anybody, and the absence it confirms of a fact of the web is CONFIRMED for a reader
and what it was for a pick.

IA-601 (27 Dec 2026): for what a reader is told, two facts of the web on the player the squads told are on one man however each page writes
him (``classify``'s ``one_man``, ``fbi.ai.one_man``). For a pick they are told apart by the name, as before.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import defaultdict
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Final, Literal
from urllib.parse import urlparse

import psycopg
from psycopg.rows import dict_row, tuple_row
from psycopg.types.json import Jsonb

from fbi.ai import (
    club_sources,
    factor_schema,
    news_reader,
    news_wording,
    outlet_sources,
    web_players,
)
from fbi.ai.contracts.mcp import source_class
from fbi.ai.news_certainty import NOT_LISTED, OF_THE_RIVAL, OFFICIAL_SOURCE, ON_THE_BENCH, marked
from fbi.ai.one_man import men_of
from fbi.analyst.provenance import OFFICIAL_DOMAINS, REPUTABLE_DOMAINS
from fbi.core import sided

Status = Literal["CONFIRMED", "PROBABLE", "RUMOR", "CONTRADICTORY", "OUTDATED"]
Assertion = Literal["out", "doubtful", "available", "starts", "info"]
TIER_RANK: dict[str, int] = {"official": 0, "competition": 1, "club": 2, "provider": 3, "journalist": 4,
                             "media": 5, "aggregator": 6, "social": 7, "unknown": 8}
AVAILABILITY = frozenset({"injury", "suspension", "doubtful", "lineup"})
STALE_AFTER = timedelta(days=10)
"""A report about who plays, published this long before the match, is too old to stand on its own."""
CHECK_MARGIN = timedelta(hours=2)
"""Only for a caller that does not say what the provider's latest report lists (``classify(provider_listed=None)``): a report of the provider
retrieved this long before the latest check of the season's list is taken for one that list no longer names."""
SEEN_EVERY = timedelta(hours=1)
WHOLE_LIST: Final = 18
"""IA-554: the players an official matchday list names (the eleven and the bench) from which it is taken for whole - a player who is not
in it is not in the squad of the match. Measured on 24 Dec 2026: 1,553 of the 1,625 lists of 14 days name 18 or more. A list that gives
the eleven alone confirms nobody's absence."""
CLEAN_RECORD: Final = "a source whose record on who plays has not failed"
FAILED_RECORD: Final = "only sources whose measured record on who plays fails"
WORDED_AS_RUMOUR: Final = "the page itself words it as a rumour"
WORDED_AS_EXPECTED: Final = "the page words it as what it expects, not as a fact"
"""IA-555: why a piece of news is told with less certainty than its sources would give it - how the page itself states it
(``fbi.ai.news_reader.ceiling``). Only ever lower."""

ProviderListing = tuple[int | None, int | None, str | None, str | None]
"""One entry of the provider's injury report as an item of the provider keeps it: (match, provider player id, absence type, reason)."""


def provider_listing(fixture_id: int | None, player_id: int | None, absence_type: Any, reason: Any) -> ProviderListing:
    return (fixture_id, player_id, None if absence_type is None else str(absence_type), None if reason is None else str(reason))

LEAGUES = frozenset({"premierleague.com", "efl.com", "laliga.com", "legaseriea.it", "bundesliga.com", "ligue1.com",
                     "dimayor.com.co", "ligamx.net", "mlssoccer.com", "ligaportugal.pt", "eredivisie.nl", "spfl.co.uk",
                     "superlig.org.tr", "ligaprofesional.ar", "brasileirao.cbf.com.br"})
FEDERATIONS = frozenset({"fifa.com", "uefa.com", "conmebol.com", "concacaf.com", "the-afc.com", "cafonline.com",
                         "thefa.com", "rfef.es", "figc.it", "dfb.de", "fff.fr", "fcf.com.co", "afa.com.ar", "cbf.com.br",
                         "fmf.mx", "ussoccer.com", "fpf.pt", "knvb.nl"})
AGGREGATORS = frozenset({"transfermarkt.com", "transfermarkt.es", "sofascore.com", "flashscore.com", "fotmob.com",
                         "whoscored.com", "besoccer.com", "soccerway.com", "footystats.org", "sportsgambler.com",
                         "rotowire.com", "fbref.com"})
SOCIAL = frozenset({"twitter.com", "x.com", "instagram.com", "facebook.com", "tiktok.com", "youtube.com", "threads.net",
                    "reddit.com", "t.me"})
MEDIA = frozenset({
    # Spanish-speaking (Colombia first: the owner's market), Spain, Mexico, Argentina, Chile, Peru, Ecuador, Uruguay
    "eltiempo.com", "elespectador.com", "semana.com", "futbolred.com", "antena2.com", "golcaracol.com",
    "noticiascaracol.com", "caracol.com.co", "rcnradio.com", "winsports.co", "bluradio.com", "pulzo.com", "as.com",
    "marca.com", "mundodeportivo.com", "sport.es", "relevo.com", "elpais.com", "elmundo.es", "abc.es",
    "estadiodeportivo.com", "eldesmarque.com", "record.com.mx", "mediotiempo.com", "espn.com.mx", "espn.com.co",
    "espn.com.ar", "tycsports.com", "ole.com.ar", "lanacion.com.ar", "clarin.com", "infobae.com", "latercera.com",
    "emol.com", "redgol.cl", "depor.com", "libero.pe", "elcomercio.pe", "eluniverso.com", "elcomercio.com",
    "ovacion.com.uy", "tenfield.com.uy",
    # Portuguese
    "ge.globo.com", "globoesporte.globo.com", "lance.com.br", "uol.com.br", "espn.com.br", "terra.com.br",
    "abola.pt", "record.pt", "ojogo.pt", "maisfutebol.iol.pt",
    # English and the rest of Europe
    "bbc.co.uk", "bbc.com", "skysports.com", "theguardian.com", "telegraph.co.uk", "independent.co.uk",
    "theathletic.com", "nytimes.com", "espn.com", "espn.co.uk", "goal.com", "football.london", "manchestereveningnews.co.uk",
    "liverpoolecho.co.uk", "standard.co.uk", "mirror.co.uk", "dailymail.co.uk", "thesun.co.uk", "talksport.com",
    "90min.com", "reuters.com", "apnews.com", "kicker.de", "sport1.de", "bild.de", "transfermarkt.de",
    "gazzetta.it", "corrieredellosport.it", "tuttosport.com", "football-italia.net", "lequipe.fr", "footmercato.net",
    "rmcsport.bfmtv.com", "voetbalinternational.nl", "nos.nl", "fanatik.com.tr", "fotomac.com.tr",
    "mlssoccer.com", "cbssports.com", "foxsports.com", "si.com", "theathletic.co.uk",
})
JOURNALISTS = frozenset({"fabrizioromano.com"})

SOURCES_V2: dict[str, str] = {
    # PrediGol Intelligence, sources-v2 (13 Oct 2026): what the web search actually returned in its first week, and
    # the press the owner named, classified. Official first; media by country; betting-tips, streaming and
    # fan sites as aggregators (an item from one of them alone stays a RUMOR).
    # competitions and federations
    "allsvenskan.se": "competition", "eliteserien.no": "competition", "superliga.dk": "competition",
    "proleague.be": "competition", "sfl.ch": "competition", "bundesliga.at": "competition",
    "ekstraklasa.org": "competition", "chanceliga.cz": "competition", "slgr.gr": "competition",
    "premierliga.ru": "competition", "upl.ua": "competition", "hnl.hr": "competition", "superliga.rs": "competition",
    "leagueofireland.ie": "competition", "jleague.jp": "competition", "kleague.com": "competition",
    "aleagues.com.au": "competition", "spl.com.sa": "competition", "uslchampionship.com": "competition",
    "ligapro.ec": "competition", "liga1.pe": "competition", "campeonatochileno.cl": "competition",
    "ligafutve.org": "competition", "unafut.com": "competition", "csl-china.com": "competition",
    "tff.org": "official", "auf.org.uy": "official", "apf.org.py": "official", "fbf.com.bo": "official",
    "anfp.cl": "official", "fef.ec": "official", "fpf.org.pe": "official",
    # clubs that came up
    "eintracht.com": "club",
    # media named by the owner and the national press of the covered leagues
    "directvsports.com": "media", "noticiasrcn.com": "media", "canalrcn.com": "media", "espndeportes.com": "media",
    "eltiempo.com.co": "media", "elcolombiano.com": "media", "eluniversal.com.mx": "media",
    "abc.com.py": "media", "ultimahora.com": "media", "opinion.com.bo": "media", "meridiano.net": "media",
    "nacion.com": "media", "lagaceta.com.ar": "media", "elcomercio.es": "media", "lavanguardia.com": "media",
    "elperiodico.com": "media", "eurosport.com": "media", "eurosport.es": "media", "fourfourtwo.com": "media",
    "football365.com": "media", "sportsmole.co.uk": "media", "dailyrecord.co.uk": "media", "sport.fr": "media",
    "ouest-france.fr": "media", "lemonde.fr": "media", "sportbild.de": "media", "welt.de": "media",
    "faz.net": "media", "spiegel.de": "media", "tag24.de": "media", "laola1.at": "media", "blick.ch": "media",
    "ad.nl": "media", "telegraaf.nl": "media", "vi.nl": "media", "hln.be": "media", "nieuwsblad.be": "media",
    "sporza.be": "media", "bold.dk": "media", "tipsbladet.dk": "media", "bt.dk": "media", "ekstrabladet.dk": "media",
    "expressen.se": "media", "aftonbladet.se": "media", "fotbollskanalen.se": "media", "vg.no": "media",
    "dagbladet.no": "media", "nettavisen.no": "media", "sport.pl": "media", "przegladsportowy.onet.pl": "media",
    "isport.blesk.cz": "media", "sport24.gr": "media", "gazzetta.gr": "media", "sporx.com": "media",
    "sport-express.ru": "media", "championat.com": "media", "sportnet.hr": "media", "sapo.pt": "media",
    "diadejogo.pt": "media", "interfootball.co.kr": "media", "nikkansports.com": "media", "sponichi.co.jp": "media",
    "arriyadiyah.com": "media", "filgoal.com": "media", "supersport.com": "media", "foxsports.com.au": "media",
    # aggregators: statistics sites, betting tips, streaming and fan pages
    "squawka.com": "aggregator", "365scores.com": "aggregator", "kooora.com": "aggregator",
    "dongqiudi.com": "aggregator", "zhibo8.cc": "aggregator", "news.zhibo8.com": "aggregator",
    "163.com": "aggregator", "tuttomercatoweb.com": "aggregator", "calciomercato.com": "aggregator",
    "foot01.com": "aggregator", "meczyki.pl": "aggregator", "mozzartsport.com": "aggregator",
    "mediapronos.com": "aggregator", "90fut.com": "aggregator", "thefalse9.com": "aggregator",
    "injuriesandsuspensions.com": "aggregator", "lineupstoday.com": "aggregator", "5maseldescuento.es": "aggregator",
    "betsgo-global.com": "aggregator", "jarayid.com": "aggregator", "oddspedia.com": "aggregator",
    "forebet.com": "aggregator", "predictz.com": "aggregator", "windrawwin.com": "aggregator",
    "soccerpunter.com": "aggregator", "africasoccer.com": "aggregator", "tuttoatalanta.com": "aggregator",
    "leccezionale.it": "aggregator", "bollsvenskan.se": "aggregator", "campo.dk": "aggregator",
    "zhongchao.yoozhibo.tv": "aggregator", "925zhibo-xueqiu.com": "aggregator", "nbazhibo-ifeng.com": "aggregator",
    "baoyuncnc.com": "aggregator", "ahradio.com.cn": "aggregator",
}


SOURCES_V3: dict[str, str] = {
    # News coverage (IA-016, 7 Nov 2026): the official sites of the clubs and leagues of the owner's group 1 (Champions League and the top leagues
    # of Spain, England, Italy, Germany, France and Portugal, ``fbi.intel.day_priority``) and their national press - the club announces the squad,
    # the medical report and the suspension first, and a national outlet alone is PROBABLE, not a RUMOR. Only addresses known to be the club's or
    # the outlet's own; a club already listed keeps its row. Like every seed, a domain already in ``ai.sources`` keeps the tier the owner gave it.
    # leagues
    "dfl.de": "competition", "lfp.fr": "competition",
    # Spain
    "valenciacf.com": "club", "sevillafc.es": "club", "realbetisbalompie.es": "club", "villarrealcf.es": "club",
    "athletic-club.eus": "club", "realsociedad.eus": "club", "rccelta.es": "club", "getafecf.com": "club", "rayovallecano.es": "club",
    "osasuna.es": "club", "rcdmallorca.es": "club", "gironafc.cat": "club", "deportivoalaves.com": "club", "rcdespanyol.com": "club",
    "elchecf.es": "club", "levanteud.com": "club", "realoviedo.es": "club",
    # England
    "avfc.co.uk": "club", "newcastleunited.com": "club", "evertonfc.com": "club", "whufc.com": "club", "nottinghamforest.co.uk": "club",
    "brightonandhovealbion.com": "club", "wolves.co.uk": "club", "cpfc.co.uk": "club", "fulhamfc.com": "club", "brentfordfc.com": "club",
    "afcb.co.uk": "club", "leedsunited.com": "club", "burnleyfootballclub.com": "club", "safc.com": "club",
    # Italy
    "asroma.com": "club", "sslazio.it": "club", "sscnapoli.it": "club", "atalanta.it": "club", "acffiorentina.com": "club",
    "torinofc.it": "club", "bolognafc.it": "club", "udinese.it": "club", "genoacfc.it": "club", "cagliaricalcio.com": "club",
    "hellasverona.it": "club", "sassuolocalcio.it": "club",
    # Germany
    "bayer04.de": "club", "rbleipzig.com": "club", "vfb.de": "club", "borussia.de": "club", "vfl-wolfsburg.de": "club",
    "scfreiburg.com": "club", "tsg-hoffenheim.de": "club", "fc-union-berlin.de": "club", "werder.de": "club", "fcaugsburg.de": "club",
    "mainz05.de": "club", "fcstpauli.com": "club", "hsv.de": "club", "fc.de": "club",
    # France
    "om.fr": "club", "ol.fr": "club", "losc.fr": "club", "asmonaco.com": "club", "ogcnice.com": "club", "staderennais.com": "club",
    "rclens.fr": "club", "fcnantes.com": "club", "rcstrasbourgalsace.fr": "club", "toulousefc.com": "club",
    # Portugal
    "slbenfica.pt": "club", "fcporto.pt": "club", "sporting.pt": "club", "scbraga.pt": "club",
    # national press (Spain - and VAVEL, national -, England, Italy, Germany, France, Portugal) not listed yet
    "vavel.com": "media", "cadenaser.com": "media", "cope.es": "media", "rtve.es": "media", "ondacero.es": "media",
    "elconfidencial.com": "media", "superdeporte.es": "media", "levante-emv.com": "media", "lasprovincias.es": "media",
    "thetimes.co.uk": "media", "thetimes.com": "media",
    "repubblica.it": "media", "corriere.it": "media", "sportmediaset.mediaset.it": "media",
    "sueddeutsche.de": "media", "t-online.de": "media", "ran.de": "media",
    "francefootball.fr": "media", "lefigaro.fr": "media", "leparisien.fr": "media", "20minutes.fr": "media",
    "publico.pt": "media", "rtp.pt": "media", "sicnoticias.pt": "media",
}

def seed_rows() -> list[tuple[str, str]]:
    rows: list[tuple[str, str]] = [("api-football.com", "provider")]
    rows += [(d, "official") for d in sorted(FEDERATIONS)]
    rows += [(d, "competition") for d in sorted(LEAGUES)]
    rows += [(d, "club") for d in sorted(OFFICIAL_DOMAINS - LEAGUES - FEDERATIONS)]
    rows += [(d, "journalist") for d in sorted(JOURNALISTS)]
    rows += [(d, "media") for d in sorted((REPUTABLE_DOMAINS | MEDIA) - LEAGUES - FEDERATIONS - OFFICIAL_DOMAINS)]
    rows += [(d, "aggregator") for d in sorted(AGGREGATORS)]
    rows += [(d, "social") for d in sorted(SOCIAL)]
    seeded = {d for d, _ in rows}
    rows += [(d, t) for d, t in sorted(SOURCES_V2.items()) if d not in seeded]
    seeded = {d for d, _ in rows}
    rows += [(d, t) for d, t in sorted(SOURCES_V3.items()) if d not in seeded]
    return rows


def seed_sources(conn: psycopg.Connection[Any], *, at: datetime) -> int:
    """The starting registry (idempotent); the owner adds or re-tiers domains, a run never does."""
    with conn.cursor(row_factory=tuple_row) as cur:
        n = 0
        for domain, tier in seed_rows():
            cur.execute("INSERT INTO ai.sources (domain, tier, added_by, added_at) VALUES (%s, %s, 'seed', %s) "
                        "ON CONFLICT (domain) DO NOTHING", (domain, tier, at))
            n += max(cur.rowcount, 0)
    return n


def domain_of(url: str | None) -> str | None:
    if not url:
        return None
    host = (urlparse(url).hostname or "").lower()
    return host.removeprefix("www.") or None


def tier_of(conn: psycopg.Connection[Any], domain: str | None) -> str:
    if not domain:
        return "unknown"
    parts = domain.split(".")
    candidates = [".".join(parts[i:]) for i in range(len(parts) - 1)]
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute("SELECT domain, tier FROM ai.sources WHERE domain = ANY(%s)", (candidates,))
        found: dict[str, str] = {str(d): str(t) for d, t in cur.fetchall()}
    for c in candidates:  # the most specific registered domain wins
        if c in found:
            return str(found[c])
    return "unknown"


def outlets_of(conn: psycopg.Connection[Any], hosts: Iterable[str | None]) -> dict[str, str]:
    """For each host, WHO publishes it: the registered domain that vouches for it (the most specific one, the one ``tier_of`` reads its tier
    from), or the host itself when none does. ``marca.com`` and ``amp.marca.com`` are one outlet, and so are two blogs under a registered
    media suffix: what the registry accepts as «a media outlet» is the registered domain, not every address under it."""
    suffixes: dict[str, list[str]] = {}
    for host in {h for h in hosts if h}:
        parts = host.split(".")
        suffixes[host] = [".".join(parts[i:]) for i in range(len(parts) - 1)]
    wanted = sorted({s for ss in suffixes.values() for s in ss})
    registered: set[str] = set()
    if wanted:
        with conn.cursor(row_factory=tuple_row) as cur:
            cur.execute("SELECT domain FROM ai.sources WHERE domain = ANY(%s)", (wanted,))
            registered = {str(d) for (d,) in cur.fetchall()}
    return {host: next((s for s in ss if s in registered), host) for host, ss in suffixes.items()}


def normalize_name(name: str | None) -> str:
    import unicodedata

    if not name:
        return ""
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


@dataclass
class EvidenceIn:
    fixture_id: int | None
    team_id: int | None
    kind: str
    claim: str
    origin: Literal["provider", "web", "owner", "own_calc"]
    source_name: str
    retrieved_at: datetime
    story_key: str
    assertion: Assertion = "info"
    provider_player_id: int | None = None
    source_url: str | None = None
    source_tier: str | None = None
    author: str | None = None
    published_at: datetime | None = None
    event_at: datetime | None = None
    payload_hash: str | None = None
    confidence: float = 0.5
    relevance: float = 0.5
    attributes: dict[str, Any] = field(default_factory=dict)
    claim_type: str | None = None
    subject_type: str | None = None
    subject_id: int | None = None
    fresh_until: datetime | None = None
    """Research v2 (migration 0114): what kind of claim it is and about whom (the words of ``claim-v1``), and until when it can be reused
    without asking again. All four stay ``None`` for what v1 writes, and then the row is exactly the row v1 always wrote."""

    side: str | None = None
    fact_schema: str | None = None
    """``context-fact-v1`` (migration 0180, plan RP-4.1): whom the fact affects and the mark that it was written under the one schema of a context
    fact, complete in its seven attributes (``fbi.ai.factor_schema``). Both stay ``None`` for everything written before, and then the row and its
    hash are exactly what they always were."""

    @property
    def typed(self) -> bool:
        return any(v is not None for v in (self.claim_type, self.subject_type, self.subject_id, self.fresh_until))

    def fact_view(self, *, status: str | None = None) -> factor_schema.FactView:
        return factor_schema.FactView(self.origin, self.kind, status, self.source_name, self.source_url, self.published_at, self.subject_type,
                                      self.subject_id, self.fresh_until, self.claim, self.payload_hash, self.attributes, self.side, self.fact_schema,
                                      self.claim_type, self.fixture_id, self.team_id, self.provider_player_id)

    def content_hash(self) -> str:
        body: dict[str, Any] = {"claim": " ".join(self.claim.split()), "url": self.source_url, "source": self.source_name,
                "assertion": self.assertion, "published_at": None if self.published_at is None
                else self.published_at.isoformat(), "attributes": self.attributes}
        if self.typed:  # the hash of an untyped item is what it always was; a typed claim says more, so it is another piece of content
            body["typed"] = [self.claim_type, self.subject_type, self.subject_id]
        if self.fact_schema is not None:  # the same words under the one schema are another piece of content: whom it affects is part of it
            body["fact"] = [self.fact_schema, self.side]
        return hashlib.sha256(json.dumps(body, sort_keys=True, default=str).encode()).hexdigest()


SAME_SQL = "SELECT id FROM ai.evidence WHERE story_key = %s AND content_hash = %s"
"""The row that already has the identity (story, content hash) of an item: what ``store`` refuses to write twice."""


def store(conn: psycopg.Connection[Any], item: EvidenceIn, *, at: datetime) -> tuple[int, bool]:
    """(id, created). An identical item (same story, same content) is stored once."""
    if item.fact_schema is not None:
        if item.fact_schema != factor_schema.VERSION:
            raise ValueError(f"unknown fact schema {item.fact_schema!r}")
        factor_schema.require(item.fact_view())  # a fact under the one schema is complete or it is not written
    domain = domain_of(item.source_url)
    tier = item.source_tier or ("provider" if item.origin == "own_calc" else tier_of(conn, domain))
    attributes = dict(item.attributes) | {"assertion": item.assertion}
    published = item.published_at if item.published_at is None or item.published_at <= item.retrieved_at else None
    initial: Status = "PROBABLE" if TIER_RANK.get(tier, 8) <= TIER_RANK["media"] else "RUMOR"
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute(
            "INSERT INTO ai.evidence (fixture_id, team_id, provider_player_id, kind, claim, origin, source_name, source_url, "
            "source_domain, source_tier, author, published_at, retrieved_at, event_at, story_key, content_hash, "
            "payload_hash, confidence, relevance, attributes, status, status_reason, status_changed_at, "
            "claim_type, subject_type, subject_id, source_class, fresh_until, side, fact_schema) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) "
            "ON CONFLICT (story_key, content_hash) DO NOTHING RETURNING id",
            (item.fixture_id, item.team_id, item.provider_player_id, item.kind, item.claim[:600], item.origin,
             item.source_name[:200], item.source_url, domain, tier, item.author, published, item.retrieved_at,
             item.event_at, item.story_key, item.content_hash(), item.payload_hash, round(item.confidence, 3),
             round(item.relevance, 3), Jsonb(attributes), initial, "not yet classified", at,
             item.claim_type, item.subject_type, item.subject_id, source_class(tier, domain) if item.typed else None, item.fresh_until,
             item.side, item.fact_schema))
        row = cur.fetchone()
        if row is not None:
            return int(row[0]), True
        cur.execute(SAME_SQL, (item.story_key, item.content_hash()))
        found = cur.fetchone()
        assert found is not None
        # seen again: counted, never stored twice (at most once an hour, so a re-read report is not a write storm)
        cur.execute("UPDATE ai.evidence SET last_seen_at = %s, seen_count = seen_count + 1 WHERE id = %s "
                    "AND (last_seen_at IS NULL OR last_seen_at < %s)", (at, found[0], at - SEEN_EVERY))
    return int(found[0]), False


# ── classification ───────────────────────────────────────────────────────────

@dataclass(frozen=True)
class Row:
    id: int
    fixture_id: int | None
    team_id: int | None
    player_id: int | None
    player_name: str
    kind: str
    origin: str
    tier: str
    domain: str | None
    assertion: str
    published_at: datetime | None
    retrieved_at: datetime
    story_key: str
    status: str
    attributes: dict[str, Any]
    typed: bool = False
    """Research v2 wrote it: it says what kind of claim it is and about whom (``ai.evidence.subject_type`` is not NULL)."""
    outlet: str | None = None
    """Who published it, for the claims of research v2: the registered domain that vouches for the host (``outlets_of``), so that
    ``marca.com`` and ``amp.marca.com`` are one outlet. None for what v1 wrote - and then the host is the outlet, as it always was."""
    publisher: str | None = None
    """IA-595: who publishes the page (``fbi.ai.outlet_sources.publisher_of``): the house of its site - two papers of one group are one voice -, or the
    site without its sections and editions."""
    foreign: bool = False
    """IA-397: a club's official site speaking of ANOTHER team (``fbi.ai.club_sources.foreign_ids``). It has the standing of a media outlet:
    it informs, it does not confirm. A club's site confirms only what it says of its own team («solo lo propio»)."""
    expected: bool = False
    """IA-642: a fact of the web on who plays whose own sentence tells it as what somebody expects («se espera que se pierda el partido», «once probable»:
    ``fbi.ai.news_wording``). Whoever publishes it, it does not confirm it."""
    rival: bool = False
    """IA-646: a fact of the web on who plays that was stored under the team its own sentence is against («Reece James no jugará contra el Ipswich», of Ipswich:
    ``fbi.ai.web_players.of_the_rival``). It is OUTDATED and takes part in nothing."""

    @property
    def flagged(self) -> bool:
        """The page it came from read like an order to a model (``fbi.ai.untrusted``): whatever it says, it says with the standing of a
        source nobody classified. Research v2 marks the claims of such a page (``attributes.instruction_like``); v1 never does."""
        return bool(self.attributes.get("instruction_like"))

    @property
    def news(self) -> bool:
        """IA-555: the reader of the news wrote it (``attributes.news_type``, ``fbi.ai.news_reader``) - what a coach said, a change on the
        bench, a signing; never who plays."""
        return bool(self.attributes.get("news_type"))

    @property
    def effective_tier(self) -> str:
        if self.flagged:
            return "unknown"
        return "media" if self.foreign else self.tier

    @property
    def rank(self) -> int:
        return TIER_RANK.get(self.effective_tier, 8)

    @property
    def when(self) -> datetime:
        return self.published_at or self.retrieved_at

    @property
    def subject(self) -> tuple[Any, ...]:
        """Who the item is about: the same player (by provider id, else by name) of the same team in the
        same match."""
        who = self.player_id if self.player_id is not None else self.player_name or None
        return self.fixture_id, self.team_id, who

    @property
    def person(self) -> tuple[Any, ...]:
        """Who the item is about, whatever match it is tied to: the same player of the same team. Research v2 decides by person: a claim
        that says «he is out» without a match and one that says «he is available» for this match are about the same man."""
        return self.subject[1:]

    @property
    def squad_id(self) -> int | None:
        """IA-554: the provider's id of the player for the official matchday list - the report's own, else the one the two squads of the
        match told for a fact of the web (``attributes.squad_player_id``, IA-553). Not who the item is ABOUT for the rules of
        contradiction (``subject``): there a fact of the web is told from another by the name it wrote - except, since IA-601, for the
        status a reader is told (``classify``'s ``one_man``)."""
        if self.player_id is not None:
            return self.player_id
        told = self.attributes.get("squad_player_id")
        return told if isinstance(told, int) and not isinstance(told, bool) and told > 0 else None


@dataclass(frozen=True)
class Lineup:
    """A confirmed line-up the provider gave for a team, in any match: who started, and when the server knew it."""

    team_id: int
    starters: frozenset[int]
    known_at: datetime


@dataclass(frozen=True)
class Sheet:
    """IA-554: the official matchday list of a team for the match being decided, as the provider gave it - the eleven and the bench."""

    starters: frozenset[int]
    bench: frozenset[int]
    same: Mapping[int, int] = field(default_factory=dict)
    """IA-679: the number this list has of a man the report has under another one of the provider (``fbi.people.two_numbers``)."""

    @property
    def whole(self) -> bool:
        """Does it name enough players to be the whole squad of the match (``WHOLE_LIST``)? Only then is a player it does not name absent."""
        return len(self.starters | self.bench) >= WHOLE_LIST


NEGATIVE = frozenset({"out", "doubtful"})
POSITIVE = frozenset({"available", "starts"})


def _base_status(rows: list[Row], failing: Collection[str] | None = None) -> tuple[Status, str]:
    """The status a group of items about one story can support: from its sources (``_by_sources``) and, for a story of the reader of
    the news (IA-555), never above how the page itself states it - a page that words something as a rumour tells a rumour whoever
    publishes it, and what an outlet only expects is not confirmed. The firmest wording of the story's sources is the one that counts
    (``news_reader.wording``): one outlet that tells it as a fact is enough for it not to be a rumour."""
    status, reason = _by_sources(rows, failing)
    if failing is not None and status == "CONFIRMED" and any(r.expected for r in rows):  # IA-642: who only expects it does not confirm it
        firm = [r for r in rows if not r.expected]
        if not firm or _by_sources(firm, failing)[0] != "CONFIRMED":
            return "PROBABLE", WORDED_AS_EXPECTED
    if rows and all(r.news for r in rows):
        told = news_reader.wording([r.attributes.get("stated_as") for r in rows])
        if told is not None and news_reader.ceiling(told, status) != status:
            lowered = news_reader.ceiling(told, status)
            return ("RUMOR", WORDED_AS_RUMOUR) if lowered == "RUMOR" else ("PROBABLE", WORDED_AS_EXPECTED)
    return status, reason


def _by_sources(rows: list[Row], failing: Collection[str] | None = None) -> tuple[Status, str]:
    """The status a group of items about one story can support, from its sources alone.

    ``failing`` (IA-554): the sources whose measured record on who plays fails (``fbi.ai.source_record.failing``). Given, a story of who
    plays that only the web tells is judged by that record and no longer by the list its source is in: a source that fails is a rumour
    whatever its tier, and it is not one of the independent outlets that confirm; any other source - one with a good record or one that
    has no record yet - makes the story PROBABLE; a social post, and a page that reads like an order to a model, stay what they were.
    ``None``: the rules before it, which every other story keeps (and the claims of research v2, which are decided without it).

    IA-555 (the owner's second yes of 25 Dec 2026): a story of the reader of the news (``Row.news``) is judged by that same record. The
    local paper that carries a coach's press conference is in no list of ours, and by the list half of the news read «Rumor» (339 of
    675 in the LAB of that day); by the record of its source, 3."""
    best = min(rows, key=lambda r: r.rank)
    by_record = failing is not None and all((r.kind in AVAILABILITY or r.news) and r.origin == "web" and not r.typed for r in rows)
    fails = {r.id for r in rows if by_record and failing is not None and (r.outlet or r.domain) in failing}
    dated_official = [r for r in rows if r.rank <= TIER_RANK["club"] and r.published_at is not None]
    # IA-595: who tells it, for a reader, is who publishes it; what was decided before the record of the sources keeps counting addresses
    tellers = {r.id: (r.publisher if failing is not None else None) or r.outlet or r.domain for r in rows}
    media_domains = {tellers[r.id] for r in rows if r.effective_tier in ("media", "journalist") and tellers[r.id] and r.id not in fails}
    if any(r.kind == "lineup" and r.origin == "provider" for r in rows):
        return "CONFIRMED", "the confirmed line-up"
    if dated_official:
        return "CONFIRMED", f"{OFFICIAL_SOURCE} ({dated_official[0].effective_tier}) with a date"
    if len(media_domains) >= 2:
        return "CONFIRMED", f"{len(media_domains)} independent media outlets"
    if best.effective_tier == "provider":
        return "PROBABLE", "the data provider's report"
    if by_record:
        standing = [r for r in rows if r.id not in fails and r.effective_tier != "social" and not r.flagged]
        if standing:
            top = min(standing, key=lambda r: r.rank)
            # the words it always had for a source of a known list, so that a story nothing changed for is not written again
            return "PROBABLE", f"one {top.effective_tier} source" if top.rank <= TIER_RANK["media"] else CLEAN_RECORD
        if fails:
            return "RUMOR", FAILED_RECORD
    if best.rank <= TIER_RANK["media"]:
        return "PROBABLE", f"one {best.effective_tier} source"
    if any(r.flagged for r in rows):
        return "RUMOR", "only sources nobody classified (a page that reads like an order to a model counts as one)"
    return "RUMOR", f"only {best.tier} sources"


def _too_old(r: Row, kickoff: datetime | None) -> bool:
    """A report about who plays, from the web, published more than ``STALE_AFTER`` before the match: it does not stand on its own."""
    return kickoff is not None and r.kind in AVAILABILITY and r.origin == "web" and kickoff - r.when > STALE_AFTER


def classify(rows: list[Row], *, kickoff: datetime | None, at: datetime, lineup_starters: dict[int, set[int]],
             absences_checked_at: datetime | None, across_scopes: bool = False, lineups: Sequence[Lineup] = (),
             provider_listed: Collection[ProviderListing] | None = None, failing: Collection[str] | None = None,
             sheets: Mapping[int, Sheet] | None = None, confirm_web: bool = True, one_man: bool = False) -> dict[int, tuple[Status, str]]:
    """The status of every item, decided together (a newer item can outdate an older one, two items can
    contradict each other). ``lineup_starters``: team id -> provider ids of the confirmed starters.

    ``failing`` and ``sheets`` are IA-554's (``refresh_statuses``); left alone, the rules are the ones there always were. ``failing``: the
    sources whose measured record on who plays fails (``_base_status``). ``sheets``: team id -> the official matchday list of the match
    (the eleven and the bench). With it the list decides for a fact of the web too, by the player the two squads told (``Row.squad_id``):
    a player on the bench is not absent either (OUTDATED), and a player a WHOLE list does not name is absent whoever said so (CONFIRMED).
    A list that is not whole - the eleven alone - confirms what it always confirmed and nothing else: the provider's own report.
    ``confirm_web=False`` leaves out the one thing of the list that makes a fact of the web STRONGER - its absence confirmed: that is how
    the status before is decided (``_decide``), so that what a pick reads loses the absences the list disproved and gains nothing.

    ``one_man`` (IA-601): two facts of the web on the same man are on the same man however each page writes him («Jørgen» and «Jorgen Strand
    Larsen», «Murillo» and «Murillo Santiago Costa dos Santos»; ``men_of``): two outlets that say the same of him are one story, and what is newer
    outdates what is older. One in thirteen men named for a match was written in two ways, and each way was somebody else. Left alone, by the
    name, as it always was: it is how the status a pick reads is decided (``_decide``). The provider's report is still told by its own id.

    ``provider_listed``: what the provider's latest injury report as of ``at`` (the one of ``absences_checked_at``) lists, entry by entry
    (``provider_listing``). An item of that report is outdated when the report no longer lists it - the player was cleared, or is listed
    with another type or reason - and keeps its status while it does, however long ago it was first listed: the history of the report
    (``core.player_availability_obs``) writes only what changes, so the date of an item is when the entry was FIRST seen, not the last
    time it was. Left ``None`` (a caller that does not know the list), an item retrieved more than ``CHECK_MARGIN`` before the latest
    check is taken for one the list no longer names, as before.

    ``across_scopes`` and ``lineups`` are research v2's (``refresh_typed_statuses``); left alone, the rules are the ones v1 always had.
    ``across_scopes``: the same player of the same team is one subject whatever match his items are tied to, because a claim that belongs to
    no match («he is out») and one for this match («he is available») are about the same man. ``lineups``: the confirmed line-ups of the
    teams in any match; a claim that belongs to no match and says a player is out is disproved by a line-up that came after it with him
    in the eleven - and stays disproved, whichever match is being prepared."""
    out: dict[int, tuple[Status, str]] = {r.id: ("OUTDATED", OF_THE_RIVAL) for r in rows if r.rival}
    rows = [r for r in rows if not r.rival]  # IA-646: of the other team, whoever he is
    men = men_of((r.id, r.team_id, r.player_name, r.squad_id) for r in rows if r.origin == "web" and not r.typed and r.kind in AVAILABILITY) if one_man else {}
    stories = {r.id: f"man:{r.team_id}:{men[r.id]}:{r.kind}:{r.assertion}" if r.id in men else r.story_key for r in rows}
    # the claims of a page that read like an order to a model are a story of their own: they neither lift nor are lifted by the honest
    # sources of the same story (``flagged`` is never true for what v1 wrote, so for v1 the groups are the stories, as always)
    by_story: dict[tuple[str, bool], list[Row]] = defaultdict(list)
    for r in rows:
        by_story[(stories[r.id], r.flagged)].append(r)
    for story in by_story.values():
        # a story of research v2 spans weeks: a report that is too old to count is outdated below, and it does not corroborate the others
        live = [r for r in story if not (r.typed and _too_old(r, kickoff))] or story
        status, reason = _base_status(live, failing)
        for r in story:
            out[r.id] = (status, reason)
    # the same subject, different stories: newer and stronger outdates; comparable and opposite contradicts
    by_subject: dict[tuple[Any, ...], list[Row]] = defaultdict(list)
    for r in rows:
        who = r.person if across_scopes else r.subject
        if r.id in men:
            who = (*who[:-1], ("man", men[r.id]))  # never the bare id: that is how the provider's report names him
        if r.kind in AVAILABILITY and who[-1] is not None:
            by_subject[who].append(r)
    for items in by_subject.values():
        items.sort(key=lambda r: (r.when, -r.rank))
        for i, older in enumerate(items):
            for newer in items[i + 1:]:
                if stories[newer.id] == stories[older.id]:
                    continue
                opposite = (older.assertion in NEGATIVE) != (newer.assertion in NEGATIVE) and \
                    (older.assertion in NEGATIVE | POSITIVE) and (newer.assertion in NEGATIVE | POSITIVE)
                if newer.rank <= older.rank and newer.when > older.when:
                    out[older.id] = ("OUTDATED", f"superseded by evidence {newer.id} ({newer.tier}, newer)")
                elif opposite and abs(newer.rank - older.rank) <= 1 and out[older.id][0] != "OUTDATED":
                    out[older.id] = ("CONTRADICTORY", f"contradicted by evidence {newer.id}")
                    out[newer.id] = ("CONTRADICTORY", f"contradicted by evidence {older.id}")
    for r in rows:
        status, _ = out[r.id]
        if status == "OUTDATED":
            continue
        # a confirmed starter is not absent, whatever an earlier report said
        starters = lineup_starters.get(r.team_id or -1, set())
        sheet = None if sheets is None else sheets.get(r.team_id or -1)
        player = r.player_id if sheets is None else r.squad_id  # IA-554: with the list, a fact of the web has its player too
        if sheet is not None and player is not None:
            player = sheet.same.get(player, player)
        # ...and a fact of the web may say he is BACK («cumplió su sanción y vuelve»): the list outdates what says he is out or in doubt,
        # never that (the provider's report says nothing else, so for it the rule is the one it always was)
        gone = sheets is None or r.assertion in NEGATIVE
        if r.kind in ("injury", "suspension", "doubtful") and gone and player is not None and player in starters:
            out[r.id] = ("OUTDATED", "the player is in the confirmed starting line-up")
            continue
        if sheet is not None and r.kind in ("injury", "suspension", "doubtful") and gone and player is not None and player in sheet.bench:
            out[r.id] = ("OUTDATED", ON_THE_BENCH)  # IA-554: nor is a player on the bench
            continue
        if r.typed and r.fixture_id is None and r.assertion in NEGATIVE and r.kind in ("injury", "suspension", "doubtful") \
                and r.player_id is not None and any(x.team_id == r.team_id and r.player_id in x.starters and x.known_at >= r.retrieved_at
                                                    for x in lineups):
            # what a team's claim says about a player was disproved by a later eleven of that team (any match): it does not come back
            # for the next match just because that match has no line-up yet
            out[r.id] = ("OUTDATED", "the player started in a later confirmed line-up of the team")
            continue
        if r.kind in ("injury", "suspension") and player is not None and starters and player not in starters \
                and r.assertion == "out" and not (r.typed and r.rank > TIER_RANK["media"]):
            if sheet is not None and sheet.whole and (confirm_web or r.player_id is not None):
                # IA-554: the whole list is out and he is not in it - the absence is the provider's own fact, whoever reported it
                out[r.id] = ("CONFIRMED", NOT_LISTED)
                continue
            if r.player_id is not None:
                # the absence from the eleven is confirmed by the provider; what a rumour says about WHY is not (research v2: a rumour
                # never reaches CONFIRMED - the claims v1 wrote keep the rule they always had). With the eleven alone, only the
                # provider's own report: a fact of the web waits for a whole list
                out[r.id] = ("CONFIRMED", "absent from the confirmed starting line-up")
                continue
        if r.origin == "provider" and r.kind in ("injury", "suspension", "doubtful") and absences_checked_at is not None:
            if provider_listed is not None:
                dropped = provider_listing(r.fixture_id, r.player_id, r.attributes.get("absence_type"),
                                           r.attributes.get("reason")) not in provider_listed
            else:
                dropped = r.retrieved_at < absences_checked_at - CHECK_MARGIN
            if dropped:
                out[r.id] = ("OUTDATED", "no longer in the provider's latest injury report")
                continue
        if _too_old(r, kickoff):
            out[r.id] = ("OUTDATED", "published more than ten days before the match")
    return out


STORY_SQL = """
SELECT count(*) AS n, count(*) FILTER (WHERE fact_schema IS NOT NULL) AS under_schema FROM ai.evidence WHERE story_key = %(story)s AND subject_type IS NULL
"""


def story_state(conn: psycopg.Connection[Any], story_key: str) -> str:
    """RP-4.1 (``fbi.ai.fact_writer``): how v1's story is written - ``new`` (no row yet), ``schema`` (every row under ``context-fact-v1``) or ``old`` (some row
    from before it). Reads only v1's items (``subject_type IS NULL``); the claims of research v2 are another path."""
    row = conn.execute(STORY_SQL, {"story": story_key}).fetchone()
    n, under = (int(row[0]), int(row[1])) if row else (0, 0)
    return state_of(n, under)


def state_of(rows: int, under_schema: int) -> str:
    """The state of a story from how many rows it has and how many of them are under the schema (pure: the writer's rule, and its preview's)."""
    return "new" if rows == 0 else "schema" if rows == under_schema else "old"


def stored(conn: psycopg.Connection[Any], story_key: str, content_hash: str) -> bool:
    """RP-4.1 (``fbi.ai.fact_writer``): whether this very content is already in its story, by the key ``store`` itself refuses to write twice."""
    return conn.execute(SAME_SQL, (story_key, content_hash)).fetchone() is not None


LOAD_SQL = """
SELECT e.id, e.fixture_id, e.team_id, e.provider_player_id, e.kind, e.origin, e.source_tier, e.source_domain,
       e.published_at, e.retrieved_at, e.story_key, e.status, e.status_reason, e.attributes, e.subject_type, e.claim
  FROM ai.evidence e WHERE e.fixture_id = %(fixture)s AND e.subject_type IS NULL AND e.retrieved_at <= %(at)s
"""
"""What v1 decides: the items of a match that nobody typed - the provider's reports and what the web collector of v1 wrote. The claims of
research v2 (``subject_type`` is not NULL) are decided apart (``TYPED_SQL``): while research v2 runs beside v1, nothing it writes can move a
status of v1."""

TYPED_SQL = """
SELECT e.id, e.fixture_id, e.team_id, e.provider_player_id, e.kind, e.origin, e.source_tier, e.source_domain,
       e.published_at, e.retrieved_at, e.story_key, e.status, e.status_reason, e.attributes, e.subject_type
  FROM ai.evidence e
 WHERE e.subject_type IS NOT NULL AND e.retrieved_at <= %(at)s AND e.retrieved_at > %(since)s
   AND (e.fixture_id = %(fixture)s OR (e.fixture_id IS NULL AND e.team_id = ANY(%(teams)s)))
"""
CONTEXT_SQL = """
SELECT e.id, e.fixture_id, e.team_id, e.provider_player_id, e.kind, e.origin, e.source_tier, e.source_domain,
       e.published_at, e.retrieved_at, e.story_key, e.status, e.status_reason, e.attributes, e.subject_type
  FROM ai.evidence e
 WHERE e.fixture_id = %(fixture)s AND e.subject_type IS NULL AND e.status <> 'OUTDATED' AND e.retrieved_at <= %(at)s
   AND e.kind IN ('injury', 'suspension', 'doubtful', 'lineup')
"""
"""What v1 and the provider say about who plays in the match, read — and only read — when the claims of research v2 are decided: a newer
report of the provider settles an older claim of the web, as it does among the items of v1. Nothing here is ever written."""
TEAM_LINEUPS_SQL = f"""
SELECT CASE l.team_side WHEN 'home' THEN f.home_team_id ELSE f.away_team_id END AS team_id, l.fetched_at,
       COALESCE(array_agg(lp.provider_player_id) FILTER (WHERE lp.is_starter), '{{}}') AS starters
  FROM {sided.as_of(sided.LINEUPS, "at")} l JOIN core.fixtures f ON f.id = l.fixture_id
  LEFT JOIN {sided.as_of(sided.PLAYERS, "at")} lp ON lp.fixture_id = l.fixture_id AND lp.team_side = l.team_side AND lp.source = l.source
 WHERE (f.home_team_id = ANY(%(teams)s) OR f.away_team_id = ANY(%(teams)s)) AND l.fetched_at <= %(at)s AND l.fetched_at > %(since)s
 GROUP BY l.fixture_id, l.team_side, l.source, l.fetched_at, f.home_team_id, f.away_team_id
"""
"""The confirmed line-ups of the teams in ANY of their matches of the last ``TYPED_WINDOW``: a man who started in one of them is not absent
for what a claim said before it, whichever match is being prepared now."""
TYPED_WINDOW = timedelta(days=21)
"""How far back the statuses of what research v2 knows about a team are re-decided: more than ``STALE_AFTER`` and some, so that a report
that has become too old is marked so before it stops being looked at. The packet does not show a typed claim older than ``STALE_AFTER``."""


def rows_of(conn: psycopg.Connection[Any], raw: Sequence[Mapping[str, Any]], *, fixture_id: int | None = None) -> list[Row]:
    """The rows of ``ai.evidence`` (``LOAD_SQL``, ``TYPED_SQL``) as the rules read them (``classify``): each with the outlet that
    vouches for its host when research v2 wrote it, and with whether it is a club's site speaking of another team (IA-397; ``fixture_id``:
    the match being decided). Reads only - what a measure needs to decide the statuses again without writing them."""
    typed_hosts = [r["source_domain"] for r in raw if r.get("subject_type") is not None]
    outlets = outlets_of(conn, typed_hosts) if typed_hosts else {}
    foreign = club_sources.foreign_ids(conn, raw, fixture_id=fixture_id)
    rivals = web_players.of_the_rival(conn, raw)
    return [Row(int(r["id"]), r["fixture_id"], r["team_id"], r["provider_player_id"],
                normalize_name((r["attributes"] or {}).get("player_name")), r["kind"], r["origin"], r["source_tier"],
                r["source_domain"], str((r["attributes"] or {}).get("assertion") or "info"), r["published_at"],
                r["retrieved_at"], r["story_key"], r["status"], r["attributes"] or {},
                typed=r.get("subject_type") is not None,
                outlet=outlets.get(r["source_domain"]) if r.get("subject_type") is not None and r["source_domain"] else None,
                publisher=outlet_sources.publisher_of(r["source_domain"]) if r["origin"] == "web" else None,
                foreign=int(r["id"]) in foreign,
                expected=r["origin"] == "web" and r.get("subject_type") is None and r["kind"] in AVAILABILITY
                and news_wording.expected(r.get("claim"), str((r["attributes"] or {}).get("assertion") or "info")),
                rival=int(r["id"]) in rivals) for r in raw]


def _decide(conn: psycopg.Connection[Any], raw: list[dict[str, Any]], *, at: datetime, kickoff: datetime | None,
            lineup_starters: dict[int, set[int]], absences_checked_at: datetime | None, across_scopes: bool = False,
            lineups: Sequence[Lineup] = (), read_only: Collection[int] = (),
            provider_listed: Collection[ProviderListing] | None = None, fixture_id: int | None = None,
            failing: Collection[str] | None = None, sheets: Mapping[int, Sheet] | None = None) -> dict[str, int]:
    """Decide the status of every row together and write only the statuses that changed (the trigger keeps the history). ``read_only``: rows
    that take part in the decision but are never written (what v1 and the provider say, when the claims of research v2 are decided).
    ``fixture_id``: the match being decided (IA-397: its two teams tell whose a club's site speaks of).

    IA-554 (``failing``, ``sheets``: ``classify``). With the record of the sources the rules are run twice over the same rows: as a
    reader is told, and as they were before - without the record, and with the official list only for what it DISPROVES (a player it
    names is not absent for anybody; an absence of the web it confirms is not made stronger for a pick). An item the two give another
    status keeps the one before at the end of its reason (``fbi.ai.news_certainty.marked``): that is the status a pick still reads
    (``before``). The count returned is of the statuses written."""
    rows = rows_of(conn, raw, fixture_id=fixture_id)
    decided = classify(rows, kickoff=kickoff, at=at, lineup_starters=lineup_starters,
                       absences_checked_at=absences_checked_at, across_scopes=across_scopes, lineups=lineups,
                       provider_listed=provider_listed, failing=failing, sheets=sheets, one_man=failing is not None)
    if failing is not None:
        was = classify(rows, kickoff=kickoff, at=at, lineup_starters=lineup_starters, absences_checked_at=absences_checked_at,
                       across_scopes=across_scopes, lineups=lineups, provider_listed=provider_listed, sheets=sheets, confirm_web=False)
        decided = {eid: (status, reason if was[eid][0] == status else marked(reason, was[eid][0]))
                   for eid, (status, reason) in decided.items()}
    skip = set(read_only)
    counts: dict[str, int] = defaultdict(int)
    current = {int(r["id"]): (r["status"], r["status_reason"]) for r in raw}
    with conn.cursor(row_factory=tuple_row) as cur:
        for eid, (status, reason) in decided.items():
            if eid in skip:
                continue
            counts[status] += 1
            if current[eid] != (status, reason):
                cur.execute("UPDATE ai.evidence SET status = %s, status_reason = %s, status_changed_at = %s "
                            "WHERE id = %s", (status, reason, at, eid))
    return dict(counts)


def refresh_statuses(conn: psycopg.Connection[Any], fixture_id: int, *, at: datetime, kickoff: datetime | None,
                     lineup_starters: dict[int, set[int]], absences_checked_at: datetime | None,
                     provider_listed: Collection[ProviderListing] | None = None, sheets: Mapping[int, Sheet] | None = None,
                     failing: Collection[str] | None = None) -> dict[str, int]:
    """Re-decide every item of a match; write only the statuses that changed (the trigger keeps the
    history). Returns the count per status. ``provider_listed``: what the provider's latest injury report as of ``at``
    lists (``classify``).

    IA-554: ``sheets``, the official matchday list of each side (the eleven and the bench) when the provider has given it; and
    ``failing``, the sources whose measured record on who plays fails as of ``at`` - read here (``fbi.ai.source_record.failing``) when the
    caller does not bring it (the cycle reads it once for all its matches)."""
    if failing is None:
        from fbi.ai import source_record

        failing = source_record.failing(conn, at=at)
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(LOAD_SQL, {"fixture": fixture_id, "at": at})
        raw = [dict(r) for r in cur.fetchall()]
    return _decide(conn, raw, at=at, kickoff=kickoff, lineup_starters=lineup_starters, absences_checked_at=absences_checked_at,
                   provider_listed=provider_listed, fixture_id=fixture_id, failing=failing, sheets=sheets)


def refresh_typed_statuses(conn: psycopg.Connection[Any], fixture_id: int, team_ids: Sequence[int], *, at: datetime, kickoff: datetime | None,
                           lineup_starters: dict[int, set[int]]) -> dict[str, int]:
    """Re-decide what research v2 knows for a match: its claims typed by subject - the ones about the match itself (``fixture_id``) and the
    ones about its teams and their players that belong to no match (``fixture_id`` NULL: what is known of a team whatever match asks) - of the
    last ``TYPED_WINDOW``. The rules are the ones of a match: the same story in two independent outlets is CONFIRMED, a rumour alone stays a
    rumour, opposite claims of comparable sources contradict each other unless a newer, stronger one settles it, a report too old for the match
    is outdated, a player in the confirmed eleven is not absent - read at the kick-off and the line-ups of the match that is being prepared.

    Three things are particular to research v2 (the independent review of 27 Oct 2026):

    * the same player of the same team is ONE subject whatever match his claims are tied to (the model's ``applies_to`` decides what a claim
      is tied to, never whether the rules of contradiction apply to it), and what v1 and the provider say about the match is read beside them,
      so a newer report of the provider settles an older claim of the web as it does among the items of v1 (those rows are read, never written:
      while research v2 runs beside v1, nothing it does moves a status of v1);
    * a claim that belongs to no match and says a player is out is disproved by any confirmed line-up of his team, in any match, that came
      after it with him in the eleven - so it does not come back for the next match;
    * outlets are counted by the registered domain that vouches for them, and a report too old to count does not corroborate a current one.

    The statuses it writes are the claims'. Returns the count per status of those."""
    team_list = list(team_ids)
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(TYPED_SQL, {"fixture": fixture_id, "teams": team_list, "at": at, "since": at - TYPED_WINDOW})
        raw = [dict(r) for r in cur.fetchall()]
        if not raw:
            return {}
        cur.execute(CONTEXT_SQL, {"fixture": fixture_id, "at": at})
        context = [dict(r) for r in cur.fetchall()]
        cur.execute(TEAM_LINEUPS_SQL, {"teams": team_list, "at": at, "since": at - TYPED_WINDOW})
        lineups = [Lineup(int(x["team_id"]), frozenset(int(p) for p in (x["starters"] or []) if p is not None), x["fetched_at"])
                   for x in cur.fetchall() if int(x["team_id"]) in set(team_list)]
    return _decide(conn, raw + context, at=at, kickoff=kickoff, lineup_starters=lineup_starters, absences_checked_at=None, across_scopes=True,
                   lineups=lineups, read_only=[int(r["id"]) for r in context], fixture_id=fixture_id)
