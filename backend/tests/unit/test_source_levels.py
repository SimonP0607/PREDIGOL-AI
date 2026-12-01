"""RP-5.7 (IA-242): the level of the sources of the web facts and the queue for the owner's signature (``source-levels-v1``), pure part. The
readings on the real schema, with the real registry of sources, are in ``tests/integration/test_source_levels.py``."""

from __future__ import annotations

import inspect
import json
import re
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from scripts import ia_source_levels as script

from fbi.ai import evidence, source_levels, source_policy, source_registry, source_select
from fbi.ai.source_levels import DomainFacts
from fbi.ai.source_policy import Standing

T0 = datetime(2026, 11, 30, 12, 0, tzinfo=UTC)
BACKEND = Path(__file__).resolve().parents[2]
PENDING, AUTHORISED = "verificada_pendiente_derechos", "verificada_autorizada"


def source(domain: str, state: str, sid: str | None = None, **more: Any) -> Standing:
    return Standing(domain, domain, state, source_id=sid or f"id-{domain}", **more)


def info(sid: str, name: str, tier: str) -> source_select.SourceInfo:
    return source_select.SourceInfo(
        source_id=sid, domain=sid.removeprefix("id-"), name=name, source_type="medio", scope="nacional", state=PENDING, country_code="CO",
        languages=("es",), clubs=(), region="", competitions="", reliability="media", rss_url=None, sitemaps=(), url="", group="", tier=tier,
        authority={}, ai_reserved=False)


REGISTRY: dict[str, Standing] = {
    "marca.com": source("marca.com", PENDING, "es-marca"),
    "elfrente.com.co": source("elfrente.com.co", PENDING, "co-elfrente"),
    "blog.elfrente.com.co": Standing("blog.elfrente.com.co", "elfrente.com.co", PENDING, source_id="co-elfrente"),
    "clubx.com": source("clubx.com", AUTHORISED, "club-x"),
    "firmada.com": source("firmada.com", AUTHORISED, "club-firmado", signed=True),
    "nocomprobada.com": source("nocomprobada.com", "no_comprobada", "nc-1"),
    "reservada.com": source("reservada.com", PENDING, "res-1", ai_reserved=True),
    "referencia.com": source("referencia.com", "solo_referencia", "ref-1"),
    "apuestas.com": Standing("apuestas.com", "apuestas.com", "excluida", rule_class="apuestas_o_pronosticos", rule_action="block"),
}
SOURCES = {s.source_id: s for s in (
    info("es-marca", "Marca", "media"), info("co-elfrente", "El Frente", "media"), info("club-x", "Club X", "club"),
    info("club-firmado", "Club Firmado", "club"), info("nc-1", "Sin comprobar", "media"), info("res-1", "Reservada", "media"),
    info("ref-1", "Referencia", "media"))}
ROWS = [
    DomainFacts("marca.com", "media", 10, 4, 3),
    DomainFacts("elfrente.com.co", "unknown", 6, 0, 0),
    DomainFacts("blog.elfrente.com.co", "unknown", 2, 0, 0),
    DomainFacts("clubx.com", "unknown", 3, 0, 0),
    DomainFacts("nocomprobada.com", "unknown", 5, 0, 0),
    DomainFacts("apuestas.com", "unknown", 7, 0, 0),
    DomainFacts("raro.example", "unknown", 4, 0, 0),
    DomainFacts("otro.example", "unknown", 1, 0, 0),
    DomainFacts("reservada.com", "media", 2, 0, 2),
    DomainFacts("referencia.com", "unknown", 1, 0, 0),
    DomainFacts("firmada.com", "club", 9, 9, 0),
    DomainFacts(None, "unknown", 1, 0, 0),
]


def standing_of(domain: str | None) -> Standing:
    return REGISTRY.get(domain or "", Standing(domain, None, source_policy.UNKNOWN))


def tally(rows: list[DomainFacts] | None = None, **kw: Any) -> source_levels.Levels:
    return source_levels.tally(ROWS if rows is None else rows, standing_of, SOURCES, **kw)


# ── the words of the measure are the ones the code that decides uses ───────────────────────────────────────────────

def test_the_words_are_the_registrys_the_policys_and_the_stores() -> None:
    assert set(source_registry.STATES) >= source_levels.VERIFIED and source_policy.AUTHORISED in source_levels.VERIFIED
    assert (source_levels.TARGET, source_levels.WINDOW_DAYS, source_levels.VERSION) == (0.30, 14, "source-levels-v1")
    assert f'return "{source_levels.UNKNOWN}"' in inspect.getsource(evidence.tier_of), "the tier of a domain ai.sources does not have"
    sign = inspect.getsource(source_registry.sign)
    assert 'found[i] != "verificada_autorizada"' in sign, "only a source the directory found authorised can be signed: the queue's two steps"
    policy = inspect.getsource(source_policy.SourcePolicy.standing)
    assert "rule_class=rule.domain_class" in policy and "source.source_id" in policy, "what place_of reads of a standing"


def test_where_the_registry_has_a_domain() -> None:
    assert source_levels.place_of(REGISTRY["marca.com"]) == "directorio"
    assert source_levels.place_of(REGISTRY["apuestas.com"]) == "exclusion"
    assert source_levels.place_of(standing_of("raro.example")) == "ninguno" == source_levels.place_of(standing_of(None))
    both = Standing("x.com", "x.com", PENDING, source_id="x", rule_class="dudoso", rule_action="review")
    assert source_levels.place_of(both) == "directorio", "a source of the directory with a rule that does not block is a source"
    listed = Standing("y.com", "y.com", source_policy.UNKNOWN, rule_class="dudoso", rule_action="review")
    assert not listed.excluded and source_levels.place_of(listed) == "exclusion", "a domain the list only classifies is still a domain it has"
    assert source_levels.PLACES == ("directorio", "exclusion", "ninguno")


@pytest.mark.parametrize(("standing", "expected"), [
    (source("a.com", PENDING), True), (source("a.com", AUTHORISED), True), (source("a.com", AUTHORISED, signed=True), False),
    (source("a.com", PENDING, ai_reserved=True), False), (source("a.com", AUTHORISED, ai_reserved=True), False),
    (source("a.com", "solo_referencia"), False), (source("a.com", "no_comprobada"), False), (source("a.com", "bloqueada"), False),
    (source("a.com", PENDING, rule_class="apuestas_o_pronosticos", rule_action="block"), False),
    (Standing("a.com", None, source_policy.UNKNOWN), False),
])
def test_who_is_in_the_queue(standing: Standing, expected: bool) -> None:
    """The sources a signature decides: the strict policy would not let a model read them, and a signature (after the reading of its terms,
    for a pending one) could."""
    assert source_levels.queued(standing) is expected
    if expected:
        assert not source_policy.can_extract(standing).allowed, "the strict policy stops it today"


# ── the count ───────────────────────────────────────────────────────────────────────────

def test_the_indicator_and_why_each_unknown_fact_is_unknown() -> None:
    v = tally()
    assert (v.facts, v.unknown, v.unknown_share, v.meets) == (51, 30, 30 / 51, False)
    assert v.by_tier == {"club": 9, "media": 12, "unknown": 30}
    assert v.by_place == {"directorio": 17, "exclusion": 7, "ninguno": 6} and sum(v.by_place.values()) == v.unknown
    assert v.by_state == {"no_comprobada": 5, "solo_referencia": 1, AUTHORISED: 3, PENDING: 8}
    assert v.by_implied_tier == {"club": 3, "media": 14} and v.by_class == {"apuestas_o_pronosticos": 7}
    assert v.nowhere == (("raro.example", 4), ("otro.example", 1)) and v.no_domain == 1, "a fact without a domain is counted, never listed"
    assert v.reserved_facts == 3, "the source that reserves its text and the reference-only one"


def test_the_two_readings_are_arithmetic_over_what_is_stored_and_never_added() -> None:
    v = tally()
    assert (v.if_directory.unknown, v.if_directory.share) == (13, 13 / 51), "every source of the directory with its implied tier"
    assert (v.if_verified.unknown, v.if_verified.share) == (19, 19 / 51), "only the verified ones: pending of rights or authorised"
    assert v.if_verified.unknown >= v.if_directory.unknown and v.unknown >= v.if_verified.unknown
    nothing = tally([])
    assert (nothing.unknown_share, nothing.meets, nothing.if_directory.share, nothing.if_verified.share) == (None, None, None, None)


def test_a_source_whose_record_cannot_be_read_gets_no_implied_tier() -> None:
    v = source_levels.tally([DomainFacts("elfrente.com.co", "unknown", 6, 0, 0)], standing_of, {})
    assert v.by_implied_tier == {"sin_ficha": 6} and (v.if_directory.unknown, v.if_verified.unknown) == (6, 6), "it stays unknown in both"
    assert [(q.source_id, q.name, q.implied_tier) for q in v.queue] == [("co-elfrente", "co-elfrente", None)]


def test_the_queue_is_by_source_by_confirmed_facts_then_by_facts() -> None:
    v = tally()
    assert [(q.source_id, q.name, q.domain, q.state, q.step, q.confirmed, q.probable, q.facts, q.unknown, q.implied_tier) for q in v.queue] == [
        ("es-marca", "Marca", "marca.com", PENDING, "revisar_derechos", 4, 3, 10, 0, "media"),
        ("co-elfrente", "El Frente", "elfrente.com.co", PENDING, "revisar_derechos", 0, 0, 8, 8, "media"),
        ("club-x", "Club X", "clubx.com", AUTHORISED, "firmar", 0, 0, 3, 3, "club")], "two hosts of one source are one source"
    ties = source_levels.tally([DomainFacts("b.com", "media", 5, 2, 0), DomainFacts("a.com", "media", 5, 2, 0), DomainFacts("c.com", "media", 9, 2, 0),
                                DomainFacts("d.com", "media", 1, 3, 0)], lambda d: source(str(d), PENDING), {})
    assert [q.source_id for q in ties.queue] == ["id-d.com", "id-c.com", "id-a.com", "id-b.com"]


def test_the_target_is_thirty_per_cent_or_less() -> None:
    def share(unknown: int, known: int) -> bool | None:
        return tally([DomainFacts("raro.example", "unknown", unknown, 0, 0), DomainFacts("firmada.com", "club", known, 0, 0)]).meets
    assert (share(3, 7), share(30, 70), share(31, 69), share(0, 5), share(5, 0)) == (True, True, False, True, False)


def test_the_list_of_domains_nobody_has_is_cut_and_the_count_is_not() -> None:
    v = tally(top=1)
    assert v.nowhere == (("raro.example", 4),) and v.by_place["ninguno"] == 6
    assert len(tally().queue) == len(v.queue) == 3, "the queue is whole: the command cuts what it writes out"


# ── the report ──────────────────────────────────────────────────────────────────────────

def window(levels: source_levels.Levels) -> source_levels.Window:
    return source_levels.Window(T0 - timedelta(days=14), T0, "dir-v2+excl-v1", "db", levels)


def test_the_report_says_the_indicator_first_and_each_reading_as_what_it_is() -> None:
    r = script.report(window(tally()))
    assert (r["meets"], r["facts"], r["unknown"], r["target"]) == (False, 51, 30, 0.30)
    assert r["if_directory_tier"] == {"all_sources": {"unknown": 13, "share": 13 / 51}, "verified_sources": {"unknown": 19, "share": 19 / 51}}
    assert (r["queue_total"], r["queue_by_step"]) == (3, {"firmar": 1, "revisar_derechos": 2})
    assert r["facts_of_sources_no_model_may_read"] == 3 and r["unknown_domains_nowhere"][0] == {"domain": "raro.example", "facts": 4}
    text = script.render(r)
    lines = text.splitlines()
    assert "NO SE CUMPLE" in lines[1] and "30 % o menos" in lines[1]
    assert "Hechos web: 51 · de nivel desconocido: 30 (58.8 %)" in text and "Por nivel: unknown 30, media 12, club 9" in text
    assert f"del directorio, por estado de la fuente: {PENDING} 8, no_comprobada 5, {AUTHORISED} 3, solo_referencia 1" in text
    assert "del directorio, por el nivel que el directorio implica: media 14, club 3" in text
    assert "de la lista de exclusión, por clase: apuestas_o_pronosticos 7" in text
    assert "en el directorio 17 · en la lista de exclusión 7 · en ningún registro 6" in text
    assert "una cuenta sobre lo guardado, no una medición; las dos lecturas no se suman" in text
    assert "todas las del directorio: desconocido 13 de 51 (25.5 %) · solo las verificadas: 19 de 51 (37.3 %)" in text
    assert "Cola para tu firma (D4): 3 fuentes" in text and "la puedes firmar ya: 1 · antes hay que leer sus términos: 2" in text
    assert "1. es-marca · Marca · marca.com · antes hay que leer sus términos · confirmados 4 · probables 3 · hechos 10" in text
    assert "3. club-x · Club X · clubx.com · la puedes firmar ya" in text
    assert "esperado 0): 3" in text and "Hechos web sin dominio (no esperado): 1" in text
    assert "raro.example 4, otro.example 1" in text
    assert json.loads(json.dumps(r)) == r, "plain data"


def test_the_report_cuts_the_queue_it_writes_and_says_how_many_there_are() -> None:
    r = script.report(window(tally()), top=1)
    assert r["queue_total"] == 3 and [q["source_id"] for q in r["queue"]] == ["es-marca"]
    assert "Las 1 primeras" in script.render(r) and "2. co-elfrente" not in script.render(r)


def test_an_empty_window_is_no_data_never_met() -> None:
    r = script.report(window(tally([])))
    assert r["meets"] is None and "SIN DATO: ningún hecho web en la ventana" in script.render(r) and "SE CUMPLE" not in script.render(r)
    assert len(script.render(r).splitlines()) == 2, "with nothing to measure it says so and no more"
    met = script.render(script.report(window(tally([DomainFacts("firmada.com", "club", 9, 9, 0)]))))
    assert "): SE CUMPLE" in met and "Cola para tu firma (D4): 0 fuentes" in met and "Las " not in met


def test_the_command_refuses_what_it_cannot_read_before_it_connects(capsys: pytest.CaptureFixture[str]) -> None:
    nowhere = "postgresql://nobody@127.0.0.1:1/none?connect_timeout=2"
    assert script.main(["--until", "2026-12-01T00:00:00", "--dsn", nowhere]) == script.CANNOT and "offset" in capsys.readouterr().err
    assert script.main(["--days", "0", "--dsn", nowhere]) == script.CANNOT and "at least one day" in capsys.readouterr().err
    assert script.main(["--top", "0", "--dsn", nowhere]) == script.CANNOT and "--top" in capsys.readouterr().err
    assert script.main(["--dsn", nowhere]) == script.CANNOT and "cannot run" in capsys.readouterr().err
    conn: Any = None
    with pytest.raises(ValueError, match="offset"):
        source_levels.window(conn, until=T0.replace(tzinfo=None))
    with pytest.raises(ValueError, match="at least one day"):
        source_levels.window(conn, until=T0, days=0)


# ── it reads, and nothing that decides reads it ──────────────────────────────────────────────────────────────

def test_it_only_reads_assigns_nothing_and_only_its_command_imports_it() -> None:
    module = (BACKEND / "src" / "fbi" / "ai" / "source_levels.py").read_text()
    code = module.split('"""', 2)[2]
    assert not re.search(r"\b(INSERT|UPDATE|DELETE|TRUNCATE|ALTER|CREATE)\b", code), "every statement is a SELECT"
    assert "(e.subject_type IS NULL OR %(typed)s)" in source_levels.FACTS_SQL and "typed_visible(conn)" in code
    assert not re.search(r"\b(claim|attributes|source_url)\b", source_levels.FACTS_SQL), "the domain and the state of a fact, never its words"
    assert "sign(" not in code and "load_bundled" not in code and code.count("FROM ai.") == 1, "it signs nothing, loads nothing; one statement"
    command = (BACKEND / "scripts" / "ia_source_levels.py").read_text()
    assert "default_transaction_read_only=on" in command
    importers = sorted(str(p.relative_to(BACKEND)) for p in [*(BACKEND / "src").rglob("*.py"), *(BACKEND / "scripts").glob("*.py"), *(BACKEND / "apps").rglob("*.py")]
                       if re.search(r"\bsource_levels\b", p.read_text()) and p.name != "source_levels.py")
    assert importers == ["scripts/ia_source_levels.py"]
