"""IA-554 on a real database (the owner's fifth axis, step 3; his yes of 24 Dec 2026): the certainty of a piece of news about who plays
by the measured record of its source and by the official matchday list - what a reader is told, what a pick still reads, and where the
record comes from. No network, no model. The world: Delantero Uno and Portero Uno play for Alfa FC (home), Extremo Dos for Beta FC (away).
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import datetime, timedelta
from typing import Any

import psycopg
import pytest
from psycopg.rows import dict_row

from fbi.ai import collectors, evidence, news_certainty, source_record
from fbi.ai.evidence import CLEAN_RECORD, FAILED_RECORD, EvidenceIn, store
from fbi.ai.news_certainty import NOT_LISTED, ON_THE_BENCH, before, before_sql, marked
from fbi.ai.packet import PacketBuilder, store_packet
from fbi.ai.views import CODE_BLOCKS, model_view, review_hash, review_view
from fbi.api.services import pick_why, reading, story
from fbi.chronicle import inputs as chronicle_inputs
from fbi.intel import decision
from fbi.narrative import job
from fbi.picks import daily

from .conftest import Seed
from .test_ai_research_entities import AT, STRIKER, WINGER, World, build

pytestmark = pytest.mark.integration
H = timedelta(hours=1)
KEEPER = 91002
BLOG, OUTLET, LIVE, SECOND = "fan-blog.example.org", "elespectador.com", "live.example.net", "marca.com"
URL = {BLOG: "https://fan-blog.example.org/alfa", OUTLET: "https://www.elespectador.com/futbol/alfa", LIVE: "https://live.example.net/directo",
       SECOND: "https://www.marca.com/beta"}


@pytest.fixture()
def world(db: psycopg.Connection[Any], seed: Seed) -> Iterator[World]:
    yield build(db, kickoff_a=AT + 20 * H)


@pytest.fixture()
def played(db: psycopg.Connection[Any], seed: Seed) -> Iterator[World]:
    """The same world with its first match played two days ago."""
    yield build(db, kickoff_a=AT - 48 * H)


def fact(w: World, source: str, player: str, squad: int | None, *, side: str = "home", kind: str = "injury", assertion: str = "out",
         at: datetime | None = None, page: str = "") -> int:
    """A fact of the web as v1's collector stores it since IA-553: the player by the name it wrote and, when the squads told him, his id."""
    at = at or AT - 3 * H
    item = EvidenceIn(
        fixture_id=w.a, team_id=w.alfa if side == "home" else w.beta, kind=kind, claim=f"{player} no jugará el partido por lesión.", origin="web",
        source_name=source, retrieved_at=at, source_url=URL[source] + page,
        story_key=f"web:{w.a}:{side}:{player.lower()}:{kind}:{assertion}", assertion=assertion,  # type: ignore[arg-type]
        attributes={"player_name": player} | ({} if squad is None else {"squad_player_id": squad}))
    return store(w.db, item, at=at)[0]


def four(w: World) -> dict[str, int]:
    """One fact each of a site nobody listed, a listed outlet, a site whose record fails and a listed outlet whose record fails."""
    return {BLOG: fact(w, BLOG, "Delantero Uno", STRIKER), OUTLET: fact(w, OUTLET, "Portero Uno", KEEPER),
            LIVE: fact(w, LIVE, "Extremo Dos", WINGER, side="away"), SECOND: fact(w, SECOND, "Extremo Dos", WINGER, side="away", kind="suspension")}


FAILING = frozenset({LIVE, SECOND})


def decided(w: World, *, at: datetime = AT, **more: Any) -> dict[int, tuple[str, str]]:
    evidence.refresh_statuses(w.db, w.a, at=at, kickoff=w.kickoff_a, lineup_starters=more.pop("starters", {}), absences_checked_at=None, **more)
    return {int(r[0]): (str(r[1]), str(r[2])) for r in w.db.execute("SELECT id, status, status_reason FROM ai.evidence WHERE fixture_id = %s",
                                                                     (w.a,)).fetchall()}


# ── what a reader is told, and what is kept beside it ────────────────────────────────────────────────────────────────

def test_the_status_is_the_one_by_the_record_and_the_one_before_is_kept_beside_it(world: World) -> None:
    ids = four(world)
    got = decided(world, failing=FAILING)
    assert got[ids[BLOG]] == ("PROBABLE", marked(CLEAN_RECORD, "RUMOR")), "nobody listed it and it has not failed: a reader is told PROBABLE"
    assert got[ids[OUTLET]] == ("PROBABLE", "one media source"), "nothing changed for it: not a word of its reason"
    assert got[ids[LIVE]] == ("RUMOR", FAILED_RECORD), "a rumour before and a rumour now"
    assert got[ids[SECOND]] == ("RUMOR", marked(FAILED_RECORD, "PROBABLE")), "a listed outlet that fails"
    in_sql = dict(world.db.execute(f"SELECT e.id, {before_sql('e')} FROM ai.evidence e WHERE e.fixture_id = %s", (world.a,)).fetchall())
    assert in_sql == {ids[BLOG]: "RUMOR", ids[OUTLET]: "PROBABLE", ids[LIVE]: "RUMOR", ids[SECOND]: "PROBABLE"}
    assert in_sql == {i: before(*got[i]) for i in got}, "the same answer in SQL and in code"
    history = world.db.execute("SELECT id, jsonb_array_length(status_history) FROM ai.evidence WHERE fixture_id = %s", (world.a,)).fetchall()
    assert decided(world, failing=FAILING) == got
    assert world.db.execute("SELECT id, jsonb_array_length(status_history) FROM ai.evidence WHERE fixture_id = %s",
                            (world.a,)).fetchall() == history, "decided again with nothing new: nothing is written"


def test_without_a_caller_that_brings_it_the_record_is_read_from_the_facts(world: World) -> None:
    """``refresh_statuses`` alone: no fact has been judged yet, so nobody fails."""
    ids = four(world)
    got = decided(world)
    assert got[ids[BLOG]][0] == got[ids[LIVE]][0] == got[ids[SECOND]][0] == "PROBABLE"


def test_the_packet_hands_the_reviews_the_status_before_and_tells_the_chronicle_the_certainty(world: World) -> None:
    ids = four(world)
    decided(world, failing=FAILING)
    packet = PacketBuilder(world.db).build(world.a, at=AT)
    assert packet is not None
    assert {e["id"]: e["status"] for e in packet.content["evidence"]} == {ids[BLOG]: "RUMOR", ids[OUTLET]: "PROBABLE", ids[LIVE]: "RUMOR",
                                                                         ids[SECOND]: "PROBABLE"}, "what the brief and the reviews always read"
    assert packet.content[news_certainty.BLOCK] == {str(ids[BLOG]): "PROBABLE", str(ids[SECOND]): "RUMOR"}, "only where it is another one"
    # no model is given the block, and it moves no review
    assert news_certainty.BLOCK in CODE_BLOCKS
    assert news_certainty.BLOCK not in model_view(packet.content) and news_certainty.BLOCK not in review_view(packet.content)
    plain = dict(packet.content)
    del plain[news_certainty.BLOCK]
    view = review_view(packet.content)
    assert view == review_view(plain) and review_hash(packet, view) == review_hash(packet, review_view(plain))
    # the words of the chronicle, the rumours the reading counts and the plan of the single chronicle are by the certainty
    packet_id = store_packet(world.db, packet, built_at=AT)
    told = {ids[BLOG]: "PROBABLE", ids[OUTLET]: "PROBABLE", ids[LIVE]: "RUMOR", ids[SECOND]: "RUMOR"}
    news, _ = job.news_of(world.db, packet_id)
    assert {n.id: n.status for n in news} == told
    with world.db.cursor(row_factory=dict_row) as cur:
        row = cur.execute(reading.PACKET_SQL, {"f": world.a, "at": AT}).fetchone()
        assert row is not None and {int(e["id"]): e["told"] for e in row["evidence"]} == told
        assert {int(r["id"]): r["status"] for r in cur.execute(chronicle_inputs.PACKET_NEWS_SQL, {"packet": packet_id}).fetchall()} == told
    # ...and the identity of the story is not: it is the one of a packet built before IA-554, so no chronicle a reader is shown stops
    # being its story's the day the record comes
    keys = story.news_keys(row["evidence"])
    assert keys == story.news_keys(packet.content["evidence"]), "the API's projection and the worker's packet tell the same story"
    assert {k.id: k.status for k in keys} == {ids[BLOG]: "RUMOR", ids[OUTLET]: "PROBABLE", ids[LIVE]: "RUMOR", ids[SECOND]: "PROBABLE"}


def test_a_packet_without_the_block_tells_what_it_always_told(world: World) -> None:
    """A packet built before IA-554, and one where the record changed nothing."""
    ids = {OUTLET: fact(world, OUTLET, "Portero Uno", KEEPER)}
    decided(world, failing=frozenset())
    packet = PacketBuilder(world.db).build(world.a, at=AT)
    assert packet is not None and news_certainty.BLOCK not in packet.content
    news, _ = job.news_of(world.db, store_packet(world.db, packet, built_at=AT))
    assert [(n.id, n.status) for n in news] == [(ids[OUTLET], "PROBABLE")]


def test_who_writes_the_chronicle_is_given_no_rumour_of_anything_but_an_absence_ia596(world: World) -> None:
    """IA-596: «La información que sitúa a Leiston en el puesto 16… es un rumor sin confirmar» (26-dic-2026). The packet still carries it."""
    ids = four(world)
    signing = fact(world, BLOG, "Un lateral", None, kind="news", page="/fichaje")
    bench = fact(world, BLOG, "El técnico", None, kind="coach", page="/banquillo")
    listed = fact(world, OUTLET, "Un central", None, kind="news", page="/fichaje")
    got = decided(world, failing=FAILING)
    assert [got[i][0] for i in (signing, bench, listed)] == ["RUMOR", "RUMOR", "PROBABLE"]
    packet = PacketBuilder(world.db).build(world.a, at=AT)
    assert packet is not None and {signing, bench, listed} <= {e["id"] for e in packet.content["evidence"]}
    news, _ = job.news_of(world.db, store_packet(world.db, packet, built_at=AT))
    assert {n.id: n.status for n in news} == {ids[BLOG]: "PROBABLE", ids[OUTLET]: "PROBABLE", ids[LIVE]: "RUMOR", ids[SECOND]: "RUMOR", listed: "PROBABLE"}


# ── what is on the way to a pick reads the status before ─────────────────────────────────────────────────────────────

def test_the_pick_of_the_day_counts_by_the_status_before_and_its_card_shows_the_certainty(world: World) -> None:
    ids = four(world)
    decided(world, failing=FAILING)
    items = pick_why.news_of(world.db, [world.a], at=AT, limit=None)[world.a]
    assert {int(r["id"]): (r["status"], r["status_before"]) for r in items} == {
        ids[BLOG]: ("PROBABLE", "RUMOR"), ids[OUTLET]: ("PROBABLE", "PROBABLE"), ids[LIVE]: ("RUMOR", "RUMOR"), ids[SECOND]: ("RUMOR", "PROBABLE")}
    read = {n["evidence_id"]: n["level"] for n in pick_why.linked("1X2", "Home", items)}
    assert read == {ids[BLOG]: "rumor", ids[OUTLET]: "probable", ids[LIVE]: "rumor", ids[SECOND]: "probable"}, "what the decision counts"
    shown = {n["evidence_id"]: n["level"] for n in pick_why.linked("1X2", "Home", items, card=True)}
    assert shown and all(level == {ids[BLOG]: "probable", ids[OUTLET]: "probable", ids[LIVE]: "rumor", ids[SECOND]: "rumor"}[i]
                         for i, level in shown.items()), "what a reader is told"


def test_the_context_of_a_decision_and_the_count_frozen_with_a_pick_are_by_the_status_before(world: World) -> None:
    four(world)
    decided(world, failing=FAILING)
    assert daily.evidence_counts(world.db, [world.a], at=AT) == {world.a: {"PROBABLE": 2, "RUMOR": 2}}
    with world.db.cursor(row_factory=dict_row) as cur:
        cur.execute(decision.EVIDENCE_SQL, {"fixtures": [world.a], "at": AT, "typed": False, "home": [], "away": []} | _team_words())
        got = {(r["status"], r["source_tier"]): int(r["n"]) for r in cur.fetchall()}
    assert got == {("RUMOR", "unknown"): 2, ("PROBABLE", "media"): 2}, "the listed outlet that fails still counts, the unlisted site still does not"


def _team_words() -> dict[str, Any]:
    from fbi.ai.team_claims import words

    return words(False)


# ── the official matchday list ───────────────────────────────────────────────────────────────────────────────────────

def lineup(w: World, seed: Seed, side: str, starters: list[int], bench: list[int], *, at: datetime) -> None:
    w.db.execute("INSERT INTO core.fixture_lineups (fixture_id, team_side, source, formation, payload_hash, fetched_at) "
                 "VALUES (%s, %s, 'api-football', '4-3-3', %s, %s)", (w.a, side, seed.payload_hash, at))
    for player, starts in [*((p, True) for p in starters), *((p, False) for p in bench)]:
        w.db.execute("INSERT INTO core.fixture_lineup_players (fixture_id, team_side, source, provider_player_id, is_starter) "
                     "VALUES (%s, %s, 'api-football', %s, %s)", (w.a, side, player, starts))


def test_the_official_list_outdates_the_absence_of_a_player_it_names_and_confirms_the_one_it_does_not(world: World, seed: Seed) -> None:
    """Portero Uno starts, Delantero Uno is on the bench, Extremo Dos is not in Beta FC's whole list."""
    ids = four(world)
    back = fact(world, OUTLET, "Delantero Uno", STRIKER, kind="suspension", assertion="available")
    lineup(world, seed, "home", [KEEPER, *range(800, 810)], [STRIKER, *range(810, 816)], at=AT - H)
    lineup(world, seed, "away", list(range(900, 911)), list(range(911, 918)), at=AT - H)
    collectors.collect_provider(world.db, world.a, at=AT, failing=FAILING)
    got = {int(r[0]): (str(r[1]), str(r[2])) for r in world.db.execute(
        "SELECT id, status, status_reason FROM ai.evidence WHERE fixture_id = %s AND origin = 'web'", (world.a,)).fetchall()}
    assert got[ids[OUTLET]] == ("OUTDATED", "the player is in the confirmed starting line-up")
    assert got[ids[BLOG]] == ("OUTDATED", ON_THE_BENCH), "on the bench: he is not out"
    assert got[ids[LIVE]] == ("CONFIRMED", marked(NOT_LISTED, "RUMOR")), "the list is the fact, whoever said it: a reader is told CONFIRMED"
    assert got[ids[SECOND]] == ("CONFIRMED", marked(NOT_LISTED, "PROBABLE"))
    assert got[back] == ("PROBABLE", "one media source"), "news that he is back is not outdated by his name in the list"
    # a pick reads of the list only what it disproves: the two absences it named are gone for everybody, and the two it confirms are,
    # for the reviews, what they were
    packet = PacketBuilder(world.db).build(world.a, at=AT)
    assert packet is not None
    assert {e["id"]: e["status"] for e in packet.content["evidence"] if e["origin"] == "web"} == {
        ids[LIVE]: "RUMOR", ids[SECOND]: "PROBABLE", back: "PROBABLE"}, "an absence the list disproved is in no packet"
    assert packet.content[news_certainty.BLOCK] == {str(ids[LIVE]): "CONFIRMED", str(ids[SECOND]): "CONFIRMED"}


def test_the_eleven_alone_confirms_no_fact_of_the_web(world: World, seed: Seed) -> None:
    ids = four(world)
    lineup(world, seed, "home", [KEEPER, *range(800, 810)], [], at=AT - H)
    lineup(world, seed, "away", list(range(900, 911)), [], at=AT - H)
    collectors.collect_provider(world.db, world.a, at=AT, failing=frozenset())
    got = dict(world.db.execute("SELECT id, status FROM ai.evidence WHERE fixture_id = %s AND origin = 'web'", (world.a,)).fetchall())
    assert got[ids[OUTLET]] == "OUTDATED" and got[ids[BLOG]] == got[ids[LIVE]] == got[ids[SECOND]] == "PROBABLE", \
        "without a bench, a player who is not in the eleven may be on it"


# ── the record ───────────────────────────────────────────────────────────────────────────────────────────────────────

def whole_lists(w: World, seed: Seed) -> None:
    """Both official lists, whole: Delantero Uno started for Alfa FC, Extremo Dos sat on Beta FC's bench; Portero Uno was not named."""
    lineup(w, seed, "home", [STRIKER, *range(800, 810)], list(range(810, 817)), at=w.kickoff_a - H)
    lineup(w, seed, "away", list(range(900, 911)), [WINGER, *range(911, 917)], at=w.kickoff_a - H)


def test_the_record_is_what_the_facts_said_against_the_official_list(played: World, seed: Seed) -> None:
    whole_lists(played, seed)
    before_ko = played.kickoff_a - 5 * H
    fact(played, BLOG, "Delantero Uno", STRIKER, at=before_ko)                                     # he started: it did not hold
    fact(played, BLOG, "Portero Uno", KEEPER, at=before_ko)                                        # not named: it held
    fact(played, LIVE, "Extremo Dos", WINGER, side="away", at=before_ko)                           # on the bench: it did not hold
    fact(played, LIVE, "Extremo Dos", WINGER, side="away", at=before_ko + H, page="?p=2")          # the same source again: counted once
    fact(played, OUTLET, "Portero Uno", None, at=before_ko)                                        # no player told: not judged
    fact(played, OUTLET, "Portero Uno", KEEPER, kind="doubtful", assertion="doubtful", at=before_ko)  # a doubt is not «he is out»
    fact(played, SECOND, "Portero Uno", KEEPER, at=played.kickoff_a + H)                            # read after the kick-off: not news of it
    none = source_record.Seed()
    assert source_record.record(played.db, at=AT, known=none) == {BLOG: (2, 1), LIVE: (1, 0)}
    assert source_record.record(played.db, at=played.kickoff_a + 2 * H, known=none) == {}, "a match counts three hours after its kick-off"
    assert source_record.record(played.db, at=played.kickoff_a + source_record.WINDOW + 4 * H, known=none) == {}, "and for thirty days"
    assert source_record.failing(played.db, at=AT, known=none) == frozenset(), "one judged is no record"
    # with what the seed holds of the days before, the source reaches twenty judged - and fails
    seeded = source_record.parse_seed(source_record.seed_document(
        [(played.kickoff_a - 72 * H, LIVE, i < 5) for i in range(19)], cut=played.kickoff_a - 24 * H))
    assert source_record.record(played.db, at=AT, known=seeded)[LIVE] == (20, 5)
    assert source_record.failing(played.db, at=AT, known=seeded) == frozenset({LIVE})
    # a seed that already covers the match: the facts of that match are not counted twice
    late = source_record.parse_seed(source_record.seed_document([(played.kickoff_a, LIVE, False)], cut=played.kickoff_a + H))
    assert source_record.record(played.db, at=AT, known=late) == {LIVE: (1, 0)}
    played.db.execute("DELETE FROM core.fixture_lineup_players WHERE fixture_id = %s AND team_side = 'away' AND provider_player_id = 916", (played.a,))
    assert source_record.record(played.db, at=AT, known=none) == {}, "a list that is not whole judges nobody: seventeen names"


def test_the_seed_judges_by_the_names_the_facts_stored_before_they_carried_their_player(played: World, seed: Seed) -> None:
    whole_lists(played, seed)
    before_ko = played.kickoff_a - 5 * H
    fact(played, BLOG, "Delantero Uno", None, at=before_ko)                                # by his name: he started
    fact(played, OUTLET, "Extremo Dos", None, at=before_ko)                                # written under Alfa FC, a player of Beta FC: on its bench
    fact(played, LIVE, "Portero Uno", KEEPER, at=before_ko)                                # it carries its player: not named, it held
    fact(played, SECOND, "Nadie Conocido", None, at=before_ko)                             # nobody of the two squads
    judged, left = source_record.judged_by_names(played.db, since=AT - source_record.WINDOW, cut=AT - source_record.SETTLED)
    assert sorted(judged) == sorted([(played.kickoff_a, BLOG, False), (played.kickoff_a, OUTLET, False), (played.kickoff_a, LIVE, True)])
    assert left == {"player not told": 1}
    document = source_record.seed_document(judged, cut=AT - source_record.SETTLED)
    assert source_record.seeded(source_record.parse_seed(document), at=AT) == {BLOG: (1, 0), OUTLET: (1, 0), LIVE: (1, 1)}
