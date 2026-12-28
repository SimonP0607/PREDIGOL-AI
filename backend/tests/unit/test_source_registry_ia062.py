"""IA-062 (plan piece AD-C01): the registry of sources as versioned data - the directory v2 and the exclusion list, pinned files of
``config/sources`` read by ``fbi.ai.source_registry``. No database: the files, their pins and what they say."""

from __future__ import annotations

import json
from collections import Counter

import pytest

from fbi.ai import club_sources, outlet_sources
from fbi.ai import source_registry as registry
from fbi.ai.evidence import seed_rows


@pytest.fixture(scope="module")
def directory() -> registry.Directory:
    return registry.bundled_directory()


@pytest.fixture(scope="module")
def rules() -> tuple[registry.DomainRule, ...]:
    return registry.bundled_exclusion()


def test_the_directory_has_the_2001_sources_with_the_counts_of_the_report(directory: registry.Directory) -> None:
    counts = directory.counts()
    assert counts["sources"] == 2001
    assert counts["states"] == {"verificada_autorizada": 3, "verificada_pendiente_derechos": 1289, "solo_referencia": 71,
                                "no_comprobada": 153, "bloqueada": 485}, "the counts per state of the directory v2 (section 2.1)"
    assert counts["families"] == {"A": 276, "B": 498, "C": 230, "D": 326, "E": 671}, "section 2.2"
    assert len({s.source_id for s in directory.sources}) == 2001, "one id per source"
    assert sum(1 for s in directory.sources if s.record.get("origen") == "directorio v1") == 659, "the 659 sources of v1 keep their ids"
    assert {s.source_id for s in directory.sources if s.state == "verificada_autorizada"} == {
        "bra-agencia-brasil-esportes", "co-elnuevodia", "es-apunt-esports"}


def test_every_record_keeps_its_52_fields_and_the_file_says_where_it_came_from(directory: registry.Directory) -> None:
    raw = json.loads(registry.DIRECTORY.path.read_bytes())
    assert len(raw["fields"]) == 52 and all(len(r) == 52 for r in raw["rows"])
    assert len(directory.origin_sha256) == 64
    assert [r[0] for r in raw["rows"]] == sorted(r[0] for r in raw["rows"]), "sorted by id, one per line: a new version diffs by source"


def test_the_ai_reservations_of_the_directory_are_all_read(directory: registry.Directory) -> None:
    access = Counter(s.ai_extraction for s in directory.sources)
    assert access["reserva_ia_robots"] == 51 and access["reserva_ia_terminos"] == 20, "71 reservations (51 robots, 20 terms)"
    reserved = {s.source_id for s in directory.sources if s.ai_reserved or s.state == "solo_referencia"}
    assert len(reserved) == 77, "the 71 of «solo referencia» and the six pending sources whose robots reserve them"
    assert all(s.authority for s in directory.sources), "every source says what it may confirm"


def test_a_file_that_is_not_the_pinned_one_is_refused() -> None:
    data = registry.DIRECTORY.path.read_bytes()
    tampered = data.replace(b'"verificada_pendiente_derechos"', b'"verificada_autorizada"', 1)
    with pytest.raises(registry.RegistryError, match="pinned"):
        registry.read_pinned(registry.DIRECTORY, data=tampered)
    assert registry.read_pinned(registry.DIRECTORY, data=data) == data


def test_a_record_outside_the_vocabulary_is_refused(directory: registry.Directory) -> None:
    good = dict(directory.sources[0].record)
    for key, value in (("estado_verificacion", "autorizada_por_exa"), ("familia", "F"), ("dominio", "not a domain"),
                       ("autoridad_por_afirmacion", "lesiones:confirma mucho"), ("fecha_ultima_revision", "ayer")):
        with pytest.raises(registry.RegistryError):
            registry.source_of(good | {key: value})


def test_the_authority_per_claim_is_parsed_and_never_guessed() -> None:
    parsed = registry.parse_authority("lesiones:informa; declaraciones:informa (cita); convocatorias:confirma (solo del propio club); "
                                      "rumores:solo_rumor; analisis:sin_autoridad")
    assert parsed["declaraciones"] == {"level": "informa", "note": "cita"}
    assert parsed["convocatorias"] == {"level": "confirma", "note": "solo del propio club"}
    assert parsed["rumores"] == {"level": "solo_rumor"} and parsed["analisis"] == {"level": "sin_autoridad"}
    for bad in ("lesiones", "lesiones:quiza", ":informa"):
        with pytest.raises(registry.RegistryError):
            registry.parse_authority(bad)


def test_the_exclusion_list_blocks_the_four_safe_classes_and_queues_the_doubtful(rules: tuple[registry.DomainRule, ...]) -> None:
    counts = registry.exclusion_counts(rules)
    assert counts["domains"] == 681, "692 rows, 681 domains: the 559 of the first list, the 46 of IA-401, the 43 appended by IA-411, the 27 by IA-602 and the 6 by IA-630"
    assert counts["actions"] == {"block": 248, "review": 156, "none": 277}, "IA-602: 29 more blocked, two of them doubtful before; IA-630: six more"
    by = {r.domain: r for r in rules}
    assert by["exa.ai"].action == "block" and by["mediapronos.com"].action == "block"
    assert by["mediapronos.com"].results == 106 + 7, "a domain listed twice adds its counts"
    assert by["sportsmole.co.uk"].action == "none", "a real outlet is only classified"
    assert {r.domain_class for r in rules if r.action == "block"} == set(registry.BLOCKED_CLASSES)


IA401 = ("wmrtips.com", "footybets.io", "pronosticdufoot.com", "bet365.com", "bet365.de", "sportybet.news", "1xbet.kz", "1xbet.tv",
         "apuestasganadas.com", "apuestasbono.com", "casadeapuestasperu.pe", "casasdeapuestas.com", "pronosticos.co", "t1x2.net",
         "newsedge.bet", "topfootballtipster.com", "predictvantage.com", "oufbet.fr", "pariuri1x2.ro", "footballbetbuilder.co.uk",
         "freebets.com", "bettingnews.baroneracing.com", "oddschecker.com", "afropredict.com", "bettorboss.com", "justyourbet.com",
         "olimpbet.kz", "eflbets.com", "bagabet.com", "betsuites.com", "kickscore.bet", "mrfixitstips.co.uk", "mybets.today",
         "nofluffpicks.com", "oracle7prediction.com", "supapicks.com", "superbet.ro", "thetopbookies.com", "tipstercompetition.com",
         "tipstergrid.com", "pronosticosfutbol.ai", "xbets.ro", "kingbet.net", "euwintips.com", "betflag.it", "bwin.it")
"""The 46 domains of betting sites and tipsters the owner excluded on 16-dec-2026 (IA-401)."""


def test_ia401_the_betting_sites_are_blocked_with_their_subdomains_and_the_first_list_is_kept_byte_for_byte(
        rules: tuple[registry.DomainRule, ...]) -> None:
    from fbi.ai.source_policy import suffixes

    by = {r.domain: r for r in rules}
    assert all(by[d].action == "block" and by[d].domain_class == "apuestas_o_pronosticos" for d in IA401)
    first = registry.parse_exclusion(registry.read_pinned(registry.EXCLUSION_V1))
    second = {r.domain for r in registry.parse_exclusion(registry.read_pinned(registry.EXCLUSION_V2))}
    assert {r.domain for r in first} | set(IA401) == second and not {r.domain for r in first} & set(IA401), "the first list, and the 46"
    assert registry.EXCLUSION_V2.path.read_bytes().startswith(registry.EXCLUSION_V1.path.read_bytes()), "appended, nothing of v1 changed"

    def blocked(host: str) -> bool:
        return any(by[s].action == "block" for s in suffixes(host) if s in by)

    for host in ("news.bet365.com", "news.bet365.de", "tribuna.1xbet.kz", "arena.olimpbet.kz", "sportnews.betflag.it"):
        assert blocked(host), f"{host}: a domain blocks its subdomains"
    for host in ("realbetisbalompie.es", "jp.realbetisbalompie.es", "mundobetis.com", "beteve.cat", "der-betze-brennt.de"):
        assert not blocked(host), f"{host}: «bet» in the name is not a betting site (Real Betis, Betevé, a Kaiserslautern fan site)"


IA411 = ("tramscore.com", "blog.statsbench.com", "theyscored.com", "kickjolly.com", "scorelineoracle.com", "sportwetten.bild.de",
         "geekinco.com", "dailysports.net", "wetttipps-heute.com", "buli-tipphilfe.de", "apostaganha.com", "okaygoal.com", "aposta10.com",
         "ketquatructuyen.net", "footballpark.com", "leaguelane.com", "soccersite.com", "paris-sportifs.lefigaro.fr", "kickoffhour.com",
         "sportstats.ru", "livethethao.com", "apostaslegais.pt", "wette.de", "vseprosport.by", "cricketnews.com", "feedinco.com",
         "footballfanager.com", "snai.it", "7bong.es", "kladionica.biz", "betcity.nl", "bravoscores.com", "lines.com", "sport-pulse.com",
         "foresportia.com", "assopoker.com", "pariurix.com", "mozzartsport.co.ke", "scommesse.io", "scommessepro.it", "metaratings.by",
         "lotterytom.com", "winabettips.com", "sportytrader.es", "sportytrader.nl", "tiporacle.com", "wettfreunde.net", "apostaganhabr.com",
         "hrk.hr", "xg.football")
"""The 50 domains of the third list (IA-411): tipsters found by the address of the page as well as by the name of the site, the news
sites of three bookmakers and the betting sections of two newspapers (as subdomains only)."""
IA411_REVIEWED = ("tramscore.com", "geekinco.com", "dailysports.net", "footballpark.com", "leaguelane.com", "soccersite.com",
                  "kickoffhour.com")
"""Of the 50, the seven the first list had queued as doubtful (``dudoso``): reviewed, now blocked."""


def test_ia411_the_third_list_blocks_its_fifty_and_leaves_the_newspapers_and_the_rest_as_they_were(directory: registry.Directory) -> None:
    from fbi.ai.source_policy import SourcePolicy

    rules = registry.parse_exclusion(registry.read_pinned(registry.EXCLUSION_V3))
    by = {r.domain: r for r in rules}
    assert len(IA411) == len(set(IA411)) == 50
    assert all(by[d].action == "block" and by[d].domain_class == "apuestas_o_pronosticos" for d in IA411)
    second = registry.parse_exclusion(registry.read_pinned(registry.EXCLUSION_V2))
    before = {r.domain: r for r in second}
    reviewed = {d for d in IA411 if d in before}
    assert reviewed == set(IA411_REVIEWED) and all(before[d].domain_class == "dudoso" for d in reviewed), "seven were doubtful"
    assert set(before) | set(IA411) == set(by), "the second list, and the 43 appended"
    for d, r in before.items():
        if d not in reviewed:
            assert by[d] == r, f"{d}: every other rule of the second list is the same"
        else:
            assert (by[d].results, by[d].evidences, by[d].useful, by[d].country) == (r.results, r.evidences, r.useful, r.country)
    old_lines = registry.EXCLUSION_V2.path.read_text(encoding="utf-8").splitlines()
    new_lines = registry.EXCLUSION_V3.path.read_text(encoding="utf-8").splitlines()
    changed = [o.split(";")[0] for o, n in zip(old_lines, new_lines, strict=False) if o != n]
    assert sorted(changed) == sorted(IA411_REVIEWED) and len(new_lines) == len(old_lines) + 43, "only the seven rows change; 43 appended"
    assert all(";" not in by[d].reason and "IA-411" in by[d].reason for d in IA411), "the whole reason in one field"

    def state(rules_now: tuple[registry.DomainRule, ...], host: str) -> str:
        policy = SourcePolicy(directory.sources, rules_now, directory_version="d", exclusion_version="e", origin="bundled")
        return policy.standing(host).state

    for host in ("sportwetten.bild.de", "paris-sportifs.lefigaro.fr", "sportnews.snai.it", "club.betcity.nl", "blog.statsbench.com",
                 "www.scorelineoracle.com", "tramscore.com"):
        assert state(second, host) != "excluida" and state(rules, host) == "excluida", f"{host}: free in v2, excluded in v3"
    for host in ("bild.de", "www.bild.de", "lefigaro.fr", "www.lefigaro.fr", "statsbench.com", "beteve.cat", "realbetisbalompie.es",
                 "sportsmole.co.uk", "as.com", "marca.com"):
        assert state(rules, host) == state(second, host), f"{host}: the third list does not touch it"


IA602 = ("btfnews.com", "bottadiculo.it", "squadmind.ai", "kickoffscore.com", "winonbetonline.com", "matchmoney.com.gr", "betbugs.ai", "sportytrader.com",
         "optimagoal.com", "goalvio.com", "tipskick.com", "legalsport.pl", "ovismart.com", "wedtips-vandaag.nl", "pouletips.nl", "footytactix.com",
         "calcioiq.com", "sportsadda.asia", "footlab.ai", "birbaskafutbol.com", "mrsupertips.com", "freeoddstips.com", "bossfooty.com", "thatsagoal.com",
         "bets.com.au", "totipsports.com", "predictgoal.fr", "bfr01.com")
"""The 28 tipsters of the fourth list (IA-602; the owner's yes of 27 Dec 2026), found when every site was read one by one (IA-595)."""
WRITTEN_BY_AN_AI = "isportant.com"


def test_ia602_the_fourth_list_blocks_what_the_owner_said_and_changes_nothing_else(directory: registry.Directory) -> None:
    from fbi.ai.source_policy import SourcePolicy

    rules = registry.parse_exclusion(registry.read_pinned(registry.EXCLUSION_V4))
    by = {r.domain: r for r in rules}
    before = {r.domain: r for r in registry.parse_exclusion(registry.read_pinned(registry.EXCLUSION_V3))}
    assert len(IA602) == len(set(IA602)) == 28 and all((by[d].action, by[d].domain_class) == ("block", "apuestas_o_pronosticos") for d in IA602)
    assert (by[WRITTEN_BY_AN_AI].action, by[WRITTEN_BY_AN_AI].domain_class) == ("block", "contenido_generado_o_baja_calidad")
    named = {*IA602, WRITTEN_BY_AN_AI}
    assert named & set(before) == {"btfnews.com", "bottadiculo.it"} and all(before[d].domain_class == "dudoso" for d in named & set(before))
    assert set(by) == set(before) | named and all(by[d] == r for d, r in before.items() if d not in named), "every other rule is the same"
    assert all((by[d].results, by[d].evidences, by[d].useful) == (before[d].results, before[d].evidences, before[d].useful) for d in named & set(before))
    old, new = (p.path.read_text(encoding="utf-8").splitlines() for p in (registry.EXCLUSION_V3, registry.EXCLUSION_V4))
    assert [o.split(";")[0] for o, n in zip(old, new, strict=False) if o != n] == ["btfnews.com", "bottadiculo.it"] and len(new) == len(old) + 27
    assert all("IA-602" in by[d].reason and "con la palabra del dueño" in by[d].reason for d in named)

    now = SourcePolicy(directory.sources, rules, directory_version="d", exclusion_version="e", origin="bundled")
    then = SourcePolicy(directory.sources, tuple(before.values()), directory_version="d", exclusion_version="e", origin="bundled")
    for host in ("www.btfnews.com", "bottadiculo.it", "tipskick.com", "www.sportytrader.com", "isportant.com"):
        assert then.standing(host).state != "excluida" and now.standing(host).state == "excluida", host
    for host in ("telecomasia.net", "agones.gr", "sportsmole.co.uk", "marca.com", "squawka.com"):
        assert now.standing(host).state == then.standing(host).state, f"{host}: the fourth list does not touch it"


IA630 = ("accuratestakes.com", "bettingtips4you.com", "esurebet.com", "goal.mu", "predictable.com.ng", "tipmantips.com")


def test_ia630_the_fifth_list_appends_six_tipsters_and_changes_nothing_else(
        rules: tuple[registry.DomainRule, ...], directory: registry.Directory) -> None:
    from fbi.ai.source_policy import SourcePolicy

    before = registry.parse_exclusion(registry.read_pinned(registry.EXCLUSION_V4))
    by = {r.domain: r for r in rules}
    assert set(by) == {r.domain for r in before} | set(IA630) and not {r.domain for r in before} & set(IA630)
    assert registry.EXCLUSION.path.read_bytes().startswith(registry.EXCLUSION_V4.path.read_bytes()), "appended, nothing of the fourth changed"
    assert all((by[d].action, by[d].domain_class) == ("block", "apuestas_o_pronosticos") and "IA-630" in by[d].reason for d in IA630)
    now = SourcePolicy(directory.sources, rules, directory_version="d", exclusion_version="e", origin="bundled")
    assert all(now.standing(f"www.{d}").state == "excluida" for d in IA630)
    listed = {o.domain for pin in registry.OUTLETS for o in outlet_sources.lot_outlets(pin)} | {s.domain for s in club_sources.supplement_sites()}
    assert not listed & set(IA630), "a site is not told what it is and blocked at once"


def test_a_domain_with_two_classes_is_refused() -> None:
    raw = (b"dominio;clase;pais_probable;resultados;evidencias;utiles;motivo\n"
           b"x.example.com;dudoso;;1;0;0;a\nx.example.com;medio_real;;1;0;0;b\n")
    with pytest.raises(registry.RegistryError, match="two classes"):
        registry.parse_exclusion(raw)


SIGNED_TIER_CHANGES = {
    # (domain, tiers-v1, what the directory implies): the list of changes the owner signs before ai.sources reads the registry (AD-C01)
    ("calciomercato.com", "aggregator", "media"), ("dongqiudi.com", "aggregator", "media"), ("kooora.com", "aggregator", "media"),
    ("meczyki.pl", "aggregator", "media"), ("tuttomercatoweb.com", "aggregator", "media"), ("fbref.com", "aggregator", "provider"),
    ("transfermarkt.com", "aggregator", "provider"), ("whoscored.com", "aggregator", "provider"),
    ("dimayor.com.co", "competition", "club"),  # the league's domain also carries the fichas of three clubs: the strictest record decides
}


def test_the_tier_the_directory_implies_matches_tiers_v1_but_for_a_listed_set(directory: registry.Directory) -> None:
    """Contract: on the 402 domains of ai.sources, the tier derived from the directory is tiers-v1's, but for the listed changes.
    (Nothing reads the derived tier yet: ai.sources is unchanged.)"""
    from fbi.ai.source_policy import SourcePolicy

    tiers = dict(seed_rows())
    assert len(tiers) == 402
    strictest = SourcePolicy(directory.sources, (), directory_version="t", exclusion_version="t", origin="test").by_domain
    derived = {d: registry.derived_tier(strictest[d]) for d in tiers if d in strictest}
    assert len(derived) == 295
    changes = {(d, tiers[d], t) for d, t in derived.items() if t != tiers[d]}
    assert changes == SIGNED_TIER_CHANGES
