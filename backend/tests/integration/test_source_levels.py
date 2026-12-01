"""RP-5.7 (IA-242) on a real database, with the real registry of sources (the directory and the exclusion list of the image) and the real
tiers (``ai.sources``): how many web facts arrive with an unknown level, where the registry has their domains, and which sources depend on the
owner's signature. Reading only: the test checks that nothing is written."""

from __future__ import annotations

import json
from collections.abc import Iterator
from dataclasses import replace
from datetime import datetime, timedelta
from typing import Any

import psycopg
import pytest
from scripts import ia_source_levels as script

from fbi.ai import evidence, source_levels, source_policy, source_registry
from fbi.ai.evidence import EvidenceIn

from .conftest import Seed, _dsn
from .test_ai_research_entities import AT, World, build

pytestmark = pytest.mark.integration

H = timedelta(hours=1)
PENDING, AUTHORISED = "verificada_pendiente_derechos", "verificada_autorizada"
KNOWN_PENDING, KNOWN_PENDING_2 = "marca.com", "elespectador.com"      # pending of rights, a tier in ai.sources
UNKNOWN_PENDING = "0221.com.ar"                                        # pending of rights, no tier
UNSIGNED, UNSIGNED_ID = "agenciabrasil.ebc.com.br", "bra-agencia-brasil-esportes"   # authorised by the directory, not signed, no tier
REFERENCE = "espn.com"                                                 # reference-only: no model may read it
RESERVED_PENDING = "cnnportugal.iol.pt"                                # pending of rights and reserved from AI, no tier
BLOCKED, UNCHECKED = "20minutos.es", "11freunde.de"                    # in the directory, not verified, no tier
EXCLUDED, EXCLUDED_KNOWN = "exa.ai", "mediapronos.com"                 # the exclusion list
NOWHERE, NOWHERE_2 = "fan-blog.example.org", "otro-blog.example.net"


@pytest.fixture()
def world(db: psycopg.Connection[Any], seed: Seed) -> Iterator[World]:
    source_policy.reset_cache()
    yield build(db, kickoff_a=AT + timedelta(hours=20))
    source_policy.reset_cache()


class Facts:
    """Web facts written by the real store, each one a story of its own."""

    def __init__(self, world: World) -> None:
        self.world = world
        self.n = 0

    def add(self, domain: str, count: int = 1, *, at: datetime = AT, status: str | None = None, typed: bool = False, origin: str = "web") -> list[int]:
        ids = []
        for _ in range(count):
            self.n += 1
            item = EvidenceIn(fixture_id=self.world.a, team_id=self.world.alfa, kind="news", claim=f"Alfa FC, nota número {self.n} de la semana.",
                              origin=origin, source_name=domain, retrieved_at=at,  # type: ignore[arg-type]
                              source_url=f"https://www.{domain}/nota-{self.n}", story_key=f"web:{self.world.a}:home:team:news:{self.n}")
            if typed:
                item = replace(item, claim_type="OTHER", subject_type="TEAM", subject_id=self.world.alfa)
            ids.append(evidence.store(self.world.db, item, at=at)[0])
        if status is not None:
            self.world.db.execute("UPDATE ai.evidence SET status = %s WHERE id = ANY(%s)", (status, ids))
        return ids


def the_window(world: World, **kw: Any) -> source_levels.Window:
    return source_levels.window(world.db, until=AT + H, days=14, **kw)


def seeded(world: World) -> Facts:
    """Thirty-five web facts of twelve domains, and one of the provider that is not a web fact."""
    f = Facts(world)
    f.add(KNOWN_PENDING, 2, status="CONFIRMED")
    f.add(KNOWN_PENDING, 3, status="PROBABLE")
    f.add(KNOWN_PENDING_2, 1, status="CONFIRMED")
    f.add(KNOWN_PENDING_2, 6, status="PROBABLE")
    f.add(UNKNOWN_PENDING, 4)
    f.add(UNSIGNED, 3)
    f.add(REFERENCE, 2)
    f.add(RESERVED_PENDING, 1)
    f.add(BLOCKED, 2)
    f.add(UNCHECKED, 1)
    f.add(EXCLUDED, 3)
    f.add(EXCLUDED_KNOWN, 1)
    f.add(NOWHERE, 4)
    f.add(NOWHERE_2, 2)
    f.add("api-football.com", 1, origin="provider")
    return f


def test_the_domains_of_the_test_are_what_the_registries_say_they_are(world: World) -> None:
    """If a new directory or a new list of tiers moves one of them, this says which before the counts below stop adding up."""
    db, policy = world.db, source_policy.load(world.db)
    assert policy is not None and policy.origin == "bundled", "no version loaded: the pinned files of the image"
    tiers = {d: evidence.tier_of(db, d) for d in (KNOWN_PENDING, KNOWN_PENDING_2, UNKNOWN_PENDING, UNSIGNED, REFERENCE, RESERVED_PENDING, BLOCKED,
                                                  UNCHECKED, EXCLUDED, EXCLUDED_KNOWN, NOWHERE, NOWHERE_2)}
    assert tiers == {KNOWN_PENDING: "media", KNOWN_PENDING_2: "media", UNKNOWN_PENDING: "unknown", UNSIGNED: "unknown", REFERENCE: "media",
                     RESERVED_PENDING: "unknown", BLOCKED: "unknown", UNCHECKED: "unknown", EXCLUDED: "unknown", EXCLUDED_KNOWN: "aggregator",
                     NOWHERE: "unknown", NOWHERE_2: "unknown"}
    said = {d: (s.state, s.source_id is not None, s.hard_reason is not None, s.excluded, source_levels.place_of(s), source_levels.queued(s))
            for d in tiers for s in [policy.standing(d)]}
    assert said == {
        KNOWN_PENDING: (PENDING, True, False, False, "directorio", True), KNOWN_PENDING_2: (PENDING, True, False, False, "directorio", True),
        UNKNOWN_PENDING: (PENDING, True, False, False, "directorio", True), UNSIGNED: (AUTHORISED, True, False, False, "directorio", True),
        REFERENCE: ("solo_referencia", True, True, False, "directorio", False), RESERVED_PENDING: (PENDING, True, True, False, "directorio", False),
        BLOCKED: ("bloqueada", True, False, False, "directorio", False), UNCHECKED: ("no_comprobada", True, False, False, "directorio", False),
        EXCLUDED: ("excluida", False, False, True, "exclusion", False), EXCLUDED_KNOWN: ("excluida", False, False, True, "exclusion", False),
        NOWHERE: (source_policy.UNKNOWN, False, False, False, "ninguno", False), NOWHERE_2: (source_policy.UNKNOWN, False, False, False, "ninguno", False)}


def test_the_window_set_against_the_real_registry(world: World) -> None:
    seeded(world)
    w = the_window(world)
    v = w.levels
    assert (w.since, w.until, w.registry_origin) == (AT + H - timedelta(days=14), AT + H, "bundled") and "dir-v2" in w.registry
    assert (v.facts, v.unknown, v.meets) == (35, 20, False) and v.unknown_share == 20 / 35, "the provider's report is not a web fact"
    assert v.by_tier == {"aggregator": 1, "media": 14, "unknown": 20}
    assert v.by_place == {"directorio": 11, "exclusion": 3, "ninguno": 6}
    assert v.by_state == {"bloqueada": 2, "no_comprobada": 1, AUTHORISED: 3, PENDING: 5}
    assert v.by_implied_tier == {"media": 11} and v.by_class == {"no_futbol_u_otro": 3}
    assert (v.if_directory.unknown, v.if_verified.unknown) == (9, 12), "the directory's tier for all its sources; for the verified ones only"
    assert v.if_directory.share == 9 / 35 and v.if_verified.share == 12 / 35
    assert v.reserved_facts == 3, "two of the reference-only source and one of the pending one that reserves its text"
    assert v.nowhere == ((NOWHERE, 4), (NOWHERE_2, 2)) and v.no_domain == 0
    assert [(q.domain, q.state, q.step, q.confirmed, q.probable, q.facts, q.unknown, q.implied_tier) for q in v.queue] == [
        (KNOWN_PENDING, PENDING, "revisar_derechos", 2, 3, 5, 0, "media"),
        (KNOWN_PENDING_2, PENDING, "revisar_derechos", 1, 6, 7, 0, "media"),
        (UNKNOWN_PENDING, PENDING, "revisar_derechos", 0, 0, 4, 4, "media"),
        (UNSIGNED, AUTHORISED, "firmar", 0, 0, 3, 3, "media")], "by confirmed facts, then by facts"
    assert [q.source_id for q in v.queue][3] == UNSIGNED_ID and all(q.name and q.name != q.source_id for q in v.queue), "the directory's names"


def test_the_loaded_registry_gives_the_same_and_a_signature_takes_its_source_out_of_the_queue(world: World) -> None:
    seeded(world)
    before = the_window(world)
    source_registry.load_bundled(world.db, at=AT)
    loaded = the_window(world)
    assert loaded.registry_origin == "db" and loaded.levels == before.levels, "the same data, from the tables"
    assert [q.step for q in loaded.levels.queue if q.source_id == UNSIGNED_ID] == ["firmar"]
    source_registry.sign(world.db, source_ids=[UNSIGNED_ID], decision="authorize", version=source_registry.DIRECTORY.version, at=AT, reason="prueba")
    signed = the_window(world).levels
    assert UNSIGNED_ID not in [q.source_id for q in signed.queue] and len(signed.queue) == 3, "signed: the strict policy lets it through"
    assert (signed.unknown, signed.by_state, signed.if_verified) == (before.levels.unknown, before.levels.by_state, before.levels.if_verified), \
        "a signature is not a level: its facts are as unknown as they were"
    with pytest.raises(source_registry.RegistryError, match="verificada_autorizada"):
        source_registry.sign(world.db, source_ids=["marca"], decision="authorize", version=source_registry.DIRECTORY.version, at=AT, reason="prueba")


def test_what_research_v2_wrote_counts_only_while_it_is_visible(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    f = Facts(world)
    f.add(NOWHERE, 2)
    f.add(UNKNOWN_PENDING, 3, typed=True)
    assert (the_window(world).levels.facts, the_window(world).levels.queue) == (2, ()), "in shadow: nobody else reads it"
    monkeypatch.setenv("FBI_AI_RESEARCH_V2", "on")
    assert the_window(world).levels.facts == 2, "on without its gate: still hidden"
    seen = the_window(world, typed=True).levels
    assert (seen.facts, seen.unknown, [(q.domain, q.facts) for q in seen.queue]) == (5, 5, [(UNKNOWN_PENDING, 3)])
    assert the_window(world, typed=False).levels.facts == 2


def test_the_edges_of_the_window(world: World) -> None:
    f = Facts(world)
    until = AT + H
    since = until - timedelta(days=14)
    f.add(NOWHERE, 1, at=since)                                  # the first instant: inside
    f.add(NOWHERE, 1, at=since - timedelta(microseconds=1))      # before it
    f.add(NOWHERE, 1, at=until - timedelta(microseconds=1))      # the last instant inside
    assert the_window(world).levels.facts == 2
    assert source_levels.window(world.db, until=until + timedelta(days=1), days=1).levels.facts == 0, "a day later, a window of one day"
    later = Facts(world)
    later.n = 100
    later.add(NOWHERE_2, 1, at=AT + 2 * H)                       # at the end of a window that ends there: outside
    assert source_levels.window(world.db, until=AT + 2 * H, days=14).levels.nowhere == ((NOWHERE, 1),), "an hour later the first one is out too"
    assert source_levels.window(world.db, until=AT + 2 * H + timedelta(microseconds=1), days=14).levels.nowhere == ((NOWHERE, 1), (NOWHERE_2, 1))


def test_it_reads_in_a_read_only_transaction_and_changes_nothing(world: World) -> None:
    seeded(world)
    db = world.db

    def state() -> tuple[Any, ...]:
        return tuple(db.execute(q).fetchone() for q in (
            "SELECT count(*), max(id), sum(seen_count), count(*) FILTER (WHERE source_tier = 'unknown') FROM ai.evidence",
            "SELECT count(*) FROM ai.sources", "SELECT count(*) FROM ai.source_policy_log", "SELECT count(*) FROM ai.source_signoffs",
            "SELECT count(*) FROM ai.source_registry"))

    before = state()
    db.execute("SET LOCAL transaction_read_only = on")
    r = script.run(db, until=AT + H, days=14, top=1)
    assert state() == before, "no fact, no tier, no record of the policy, no signature and no source was written"
    assert (r["facts"], r["unknown"], r["queue_total"], len(r["queue"]), len(r["unknown_domains_nowhere"])) == (35, 20, 4, 1, 1)
    assert (r["days"], r["top"], r["since"]) == (14, 1, (AT + H - timedelta(days=14)).isoformat())
    assert script.run(db, until=AT + H + timedelta(days=2), days=1, top=30)["facts"] == 0, "the days it was asked for, not the fourteen of the plan"
    assert [len(script.run(db, until=AT + H, days=14, top=n)["queue"]) for n in (2, 30)] == [2, 4]
    text = script.render(r)
    assert "NO SE CUMPLE" in text and "Hechos web: 35 · de nivel desconocido: 20 (57.1 %)" in text
    assert "todas las del directorio: desconocido 9 de 35 (25.7 %) · solo las verificadas: 12 de 35 (34.3 %)" in text
    assert "la puedes firmar ya: 1 · antes hay que leer sus términos: 3" in text and "esperado 0): 3" in text
    assert "nota número" not in json.dumps(r, ensure_ascii=False), "the domain and the state of a fact, never its words"


def test_the_command_end_to_end_on_a_connection_that_cannot_write(world: World, capsys: pytest.CaptureFixture[str]) -> None:
    """On a connection of its own to the same database: it sees what is committed, which is all a report may see."""
    dsn = _dsn(world.db.info.dbname)
    assert script.main(["--until", (AT + H).isoformat(), "--days", "3", "--dsn", dsn]) == script.OK
    said = capsys.readouterr().out
    assert said.startswith("Niveles de fuente de los hechos web · source-levels-v1") and "Indicador (nivel desconocido en el 30 % o menos" in said
    assert script.main(["--json", "--until", (AT + H).isoformat(), "--days", "3", "--top", "5", "--dsn", dsn]) == script.OK
    doc = json.loads(capsys.readouterr().out)
    assert (doc["version"], doc["target"]) == ("source-levels-v1", 0.3) and doc["registry_origin"] in ("bundled", "db")
    assert (doc["days"], doc["top"], doc["since"], doc["until"]) == (3, 5, (AT + H - timedelta(days=3)).isoformat(), (AT + H).isoformat())
    assert script.main(["--json", "--dsn", dsn]) == script.OK
    plain = json.loads(capsys.readouterr().out)
    assert (plain["days"], plain["top"]) == (14, 30), "the plan's fourteen days and thirty lines when nothing is asked"
    with psycopg.connect(dsn, options=script.READ_ONLY) as as_the_command, pytest.raises(psycopg.errors.ReadOnlySqlTransaction):
        as_the_command.execute("UPDATE ai.sources SET tier = tier WHERE false")  # its connection cannot write, whatever it is asked
