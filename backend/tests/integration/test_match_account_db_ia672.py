"""IA-672 on a real database: the account of a match is made an hour after it and again the next day, leaves the trace of what changed, is never written over, and says of before only what
the seal kept. A match that cannot be read does not stop the others, and only the owner is shown one."""

from __future__ import annotations

import dataclasses
from collections.abc import Mapping
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from fbi.api.app import create_app
from fbi.api.contracts.intelligence.match_account import LikeIt, MatchAccount
from fbi.api.contracts.transparency import CalibrationBin, ForecastCalibration
from fbi.api.deps import get_db
from fbi.api.security import optional_principal
from fbi.api.services import market_probs, match_account, transparency
from fbi.api.services.aftermath import account, seal
from fbi.chronicle import account_job, seal_job
from tests.integration.conftest import Seed
from tests.integration.helpers import scalar
from tests.integration.knowledge_world import FETCHED, KICKOFF, SETTLED, World
from tests.integration.signed_in import SAME_SITE, principal
from tests.integration.test_match_forecast import AT, KO, world  # noqa: F401  (the fixture)
from tests.integration.test_pick_ideas_db_ia635 import Match, match  # noqa: F401
from tests.unit.account_matches import content, reading

pytestmark = pytest.mark.integration

MINUTES = timedelta(minutes=1)
HOME_MEN = [501, 502, 503, 505, *range(511, 518)]
AWAY_MEN = [601, 602, 603, 604, 605, 606, *range(611, 616)]


def said() -> dict[str, Any]:
    """The seal of the golden match: the away side at 61 % in a match the home side won 2-1, a man of theirs expected at 86 % who is nowhere, and one said to be out."""
    given = content(reading=[], picks=[])
    given["absences"] = [{**given["absences"][1], "id": 620, "name": "Gael Roca"}]
    given["line_ups"]["home"]["expected"]["eleven"] = [[m, 9000] for m in HOME_MEN]
    given["line_ups"]["away"]["expected"]["eleven"] = [[m, 9000] for m in AWAY_MEN[:10]] + [[619, 8600]]
    return given


def sealed(db: psycopg.Connection[Any], fid: int, kickoff: datetime = KICKOFF, what: Mapping[str, Any] | None = None) -> int:
    kept = said() if what is None else what
    return int(scalar(db.execute(
        "INSERT INTO intel.match_seals (fixture_id, kickoff_at, first_sealed_at, sealed_at, version, complete, content, digest, code_version) VALUES (%s, %s, %s, %s, %s, true, %s, %s, 'prueba') "
        "RETURNING id", (fid, kickoff, kickoff - 45 * MINUTES, kickoff - 6 * MINUTES, seal.VERSION, Jsonb(kept), seal.digest(kept)))))


def packet(db: psycopg.Connection[Any], fid: int, kickoff: datetime = KICKOFF) -> None:
    db.execute("INSERT INTO ai.match_packets (fixture_id, packet_version, as_of, built_at, packet_hash, content, missing) VALUES (%s, 'packet-v8', %s, %s, %s, '{}', '{}')",
               (fid, kickoff - timedelta(hours=2), kickoff - timedelta(hours=2), f"{fid:064x}"))


@pytest.fixture()
def golden(db: psycopg.Connection[Any], seed: Seed) -> tuple[World, int]:
    w = World(db, seed)
    fid = w.golden()
    for side, men in (("home", HOME_MEN), ("away", AWAY_MEN)):
        for man in men:
            db.execute("INSERT INTO core.fixture_lineup_players (fixture_id, team_side, source, provider_player_id, is_starter) VALUES (%s, %s, 'api-football', %s, true) ON CONFLICT DO NOTHING",
                       (fid, side, man))
    for side, man in (("home", 504), ("home", 506), ("away", 616)):
        db.execute("INSERT INTO core.fixture_lineup_players (fixture_id, team_side, source, provider_player_id, is_starter) VALUES (%s, %s, 'api-football', %s, false)", (fid, side, man))
    db.execute("INSERT INTO core.players (provider_player_id, name) VALUES (501, 'Un goleador'), (619, 'Hugo Ausente')")
    packet(db, fid)
    sealed(db, fid)
    return w, fid


def a_pass(db: psycopg.Connection[Any], at: datetime) -> account_job.Report:
    return account_job.run_pass(db, code_version="prueba", clock=lambda: at, commit=False)


def kept(db: psycopg.Connection[Any], fid: int) -> list[dict[str, Any]]:
    with db.cursor(row_factory=dict_row) as cur:
        cur.execute("SELECT * FROM intel.match_accounts WHERE fixture_id = %s ORDER BY id", (fid,))
        return cur.fetchall()


def read_again(w: World, fid: int, at: datetime, **shots: int) -> None:
    w.db.execute("UPDATE core.fixture_events SET fetched_at = %s WHERE fixture_id = %s", (at, fid))
    w.db.execute("UPDATE core.fixture_team_stats SET fetched_at = %s WHERE fixture_id = %s", (at, fid))
    for side, n in shots.items():
        w.db.execute("UPDATE core.fixture_team_stats SET shots = %s WHERE fixture_id = %s AND team_side = %s", (n, fid, side))


def test_an_idea_about_shots_is_asked_with_the_line_its_packet_had(db: psycopg.Connection[Any], golden: tuple[World, int]) -> None:
    """IA-716. The reading keeps the line of the competition only where a fact names it; the packet it was read off has it always."""
    _, fid = golden
    form = {"count_form": {"v": "x", "counts": {"corners": {"line": 9.5}, "cards": {"line": 4.5}, "shots": {"line": 30.5}}}}
    packet_id = scalar(db.execute("INSERT INTO ai.match_packets (fixture_id, packet_version, as_of, built_at, packet_hash, content, missing) VALUES (%s, 'packet-v8', %s, %s, %s, %s, '{}') RETURNING id",
                                  (fid, KICKOFF - timedelta(hours=1), KICKOFF - timedelta(hours=1), "a" * 64, Jsonb(form))))
    def read(packet: int, minutes: int) -> int:
        return int(scalar(db.execute(
            "INSERT INTO intel.pick_readings (fixture_id, version, known_at, kickoff_at, packet_id, data_at, outcome, ideas, digest, code_version) "
            "VALUES (%s, 'ideas-v2', %s, %s, %s, %s, 'sin_pick', %s, %s, 'prueba') RETURNING id",
            (fid, KICKOFF - minutes * MINUTES, KICKOFF, packet, KICKOFF - timedelta(hours=2), Jsonb(reading()["ideas"]), f"{minutes:064x}"))))

    def held(rid: int) -> dict[str, Any]:
        told = account_job.look(db, fid, content={**said(), "reading": [{"id": rid}]}).content["reading"]
        return {i["idea"]: i["held"] for i in told if i["side"] is None}

    with_it, gone = held(read(packet_id, 20)), held(read(987654321, 21))
    assert with_it["muchos_tiros"] is False and with_it["pocos_tiros"] is True and isinstance(with_it["muchas_tarjetas"], bool)
    assert gone["muchos_tiros"] is None and gone["abierto"] is with_it["abierto"] is True, "a packet that is no longer kept leaves it unanswered, and the rest as it was"


def test_an_hour_after_the_match_and_again_the_next_day(db: psycopg.Connection[Any], golden: tuple[World, int]) -> None:
    w, fid = golden
    assert a_pass(db, FETCHED + 19 * MINUTES).due == 0, "the picks are not settled yet"
    first = a_pass(db, FETCHED + 20 * MINUTES)
    assert (first.due, first.made, first.unexpected, first.failed, first.without_seal) == (1, {"provisional": 1}, 1, 0, 0)
    assert a_pass(db, FETCHED + 25 * MINUTES).due == 0 and a_pass(db, KICKOFF + timedelta(hours=20)).due == 0
    next_day = KICKOFF + timedelta(hours=26)
    read_again(w, fid, next_day, home=15)
    assert a_pass(db, next_day + 19 * MINUTES).due == 0
    assert a_pass(db, next_day + 21 * MINUTES).made == {"firme": 1}
    one, two = kept(db, fid)
    assert (one["stage"], two["stage"], one["seal_id"], one["unexpected"], float(one["least_p"])) == ("provisional", "firme", two["seal_id"], True, 0.17)
    assert one["changes"] == [] and two["changes"] == [{"what": "stats.shots.home", "was": 14, "now": 15}]
    assert (one["made_at"], one["data_at"]) == (FETCHED + 20 * MINUTES, FETCHED)
    assert a_pass(db, next_day + timedelta(hours=3)).due == 0


LISTS = KICKOFF - 50 * MINUTES
"""When the official line-ups of the golden match came in."""


def about(db: psycopg.Connection[Any], fid: int, man: int, assertion: str) -> int:
    """A piece of news about a man of the away side, already answered by the official line-up: what it says now is not what it said then."""
    return int(scalar(db.execute(
        "INSERT INTO ai.evidence (fixture_id, team_id, kind, claim, origin, source_name, source_url, source_domain, source_tier, retrieved_at, story_key, content_hash, attributes, confidence, "
        "relevance, status, status_reason, status_changed_at) SELECT f.id, f.away_team_id, 'injury', 'Un hecho de prueba', 'web', 'Un medio', 'https://medio.example/a', 'medio.example', 'media', "
        "%(at)s, %(key)s, %(key)s, %(what)s, 0.7, 0.7, 'OUTDATED', 'answered by the official line-up', %(at)s FROM core.fixtures f WHERE f.id = %(f)s RETURNING id",
        {"f": fid, "at": KICKOFF - timedelta(hours=9), "key": f"{man:064x}", "what": Jsonb({"assertion": assertion, "player_name": f"Hombre {man}", "squad_player_id": man})})))


def chronicle(db: psycopg.Connection[Any], fid: int, packet_id: int, at: datetime, *refs: str, story: str = "a", version: str = "user-narrative-v3", **more: Any) -> None:
    body: dict[str, Any] = {lang: [{"key": "home", "sentences": [{"text": "…", "refs": list(refs)}]}] for lang in ("es", "en")} | {"sources": []} | more
    db.execute("INSERT INTO ai.user_narratives (fixture_id, created_at, version, packet_id, data_at, reading_hash, input_hash, status, content, rejected, attempts, usage_ids, cost_usd) "
               "VALUES (%s, %s, %s, %s, %s, %s, %s, 'ok', %s, '[]', 1, '{}', 0)", (fid, at, version, packet_id, at, story * 64, story * 64, Jsonb(body)))


def test_who_the_chronicle_had_out_is_what_it_said_before_the_line_ups(db: psycopg.Connection[Any], golden: tuple[World, int]) -> None:
    """IA-718. Once the line-ups are in the page reads who is missing off them, and a man the chronicle had out who turns up in one is nowhere: it can only be right."""
    _, fid = golden
    early = KICKOFF - timedelta(hours=5)
    sure, outlet = about(db, fid, 611, "out"), about(db, fid, 620, "out")
    listed = {"home": {"players": [{"player_id": 504, "name": "Uno que entró", "type": "Missing Fixture"}]}, "away": {"players": []}}
    had = scalar(db.execute("INSERT INTO ai.match_packets (fixture_id, packet_version, as_of, built_at, packet_hash, content, missing) VALUES (%s, 'packet-v8', %s, %s, %s, %s, '{}') RETURNING id",
                            (fid, early, early, "b" * 64, Jsonb({"absences": listed, "evidence": [{"id": sure, "status": "RUMOR"}, {"id": outlet, "status": "PROBABLE"}],
                                                                 "news_certainty": {str(sure): "CONFIRMED"}}))))

    def told() -> list[tuple[Any, ...]]:
        made = account_job.look(db, fid, content=said()).content["chronicle"]
        return [(t["id"], t["level"], t["firm"], t["fate"], t["held"]) for t in made["told"]]

    assert told() == [], "nothing was written before the line-ups"
    chronicle(db, fid, had, KICKOFF - timedelta(hours=8), "P:absences.home.1", story="0")
    chronicle(db, fid, had, early, "P:absences.home.1", version="user-narrative-v0")
    chronicle(db, fid, had, early, "P:absences.home.1", f"E:{sure}", f"E:{outlet}")
    chronicle(db, fid, had, early, rechecked={"of": 1, "at": (LISTS + 10 * MINUTES).isoformat()})
    chronicle(db, fid, had, LISTS + 12 * MINUTES, f"E:{outlet}", story="c")
    there = [(611, "out", True, "titular", False), (620, "out", False, "no_convocado", True), (504, "out", True, "entro", False)]
    assert told() == there, "the last one of before the line-ups; the same without the sentences they answered is of after them"
    made = account_job.look(db, fid, content=said()).content["chronicle"]
    assert made["men"] == [0, 2], "the word of an outlet is not its own"
    chronicle(db, fid, had, early, withdrawn=True, rechecked={"of": 3, "at": (early + timedelta(hours=1)).isoformat()})
    assert told() == [(504, "out", True, "entro", False)], "the checks took it back, and the page had the one of the code"


def test_what_the_provider_corrects_afterwards_makes_a_third_and_the_first_two_stay(db: psycopg.Connection[Any], golden: tuple[World, int]) -> None:
    w, fid = golden
    late = KICKOFF + timedelta(hours=28)
    assert a_pass(db, late).made == {"firme": 1}, "nobody had looked at it before: the deadline of the firm one has passed, and there is no provisional one any more"
    read_again(w, fid, late + timedelta(hours=1))
    again = a_pass(db, late + timedelta(hours=2))
    assert (again.due, again.made, again.same) == (1, {}, 1), "it was read again and says the same"
    assert a_pass(db, late + timedelta(hours=2, minutes=5)).due == 0, "and nobody asks again until it is read once more"
    db.execute("UPDATE core.fixture_results SET goals_home = 1, ft_goals_home = 1 WHERE fixture_id = %s", (fid,))
    w.revision(fid, late + timedelta(hours=30))
    assert a_pass(db, late + timedelta(hours=31)).made == {"corregida": 1}
    firm, third = kept(db, fid)
    changed = {c["what"]: (c["was"], c["now"]) for c in third["changes"]}
    assert third["stage"] == "corregida" and changed["result.home"] == (2, 1) and changed["expected.OU"] == (True, False)
    assert (firm["unexpected"], third["unexpected"]) == (True, False), "a draw had been given 22"
    assert a_pass(db, KICKOFF + timedelta(days=8)).due == 0


def test_a_man_with_one_number_in_the_list_and_another_in_his_figures_is_one(db: psycopg.Connection[Any], golden: tuple[World, int]) -> None:
    """IA-676: he was seen in the eleven under the number of his figures, and began under the one of the list; and the provider gives his figures under both."""
    w, fid = golden
    db.execute("DELETE FROM core.fixture_lineup_players WHERE fixture_id = %s AND provider_player_id = 505", (fid,))
    db.execute("DELETE FROM core.fixture_player_stats WHERE fixture_id = %s AND provider_player_id = 505", (fid,))
    db.execute("INSERT INTO core.fixture_lineup_players (fixture_id, team_side, source, provider_player_id, player_name, is_starter) VALUES (%s, 'home', 'api-football', 905, 'C. Taylor', true)", (fid,))
    w.men(fid, "home", [(man, {"player_name": name, "minutes": 90, "is_substitute": False}) for man, name in ((505, "Carl Taylor"), (905, "C. Taylor"))])
    a_pass(db, FETCHED + 20 * MINUTES)
    told = kept(db, fid)[0]["content"]
    home = told["played"]["home"]
    assert (home["eleven"]["right"], home["eleven"]["missed"], home["eleven"]["instead"], home["unannounced"]) == (11, [], [], [])
    assert [m["id"] for m in told["happened"]["men"]["home"] if m["name"] and "Taylor" in m["name"]] == [905]


def test_every_figure_of_before_is_the_one_of_the_seal(db: psycopg.Connection[Any], golden: tuple[World, int]) -> None:
    _, fid = golden
    a_pass(db, FETCHED + 20 * MINUTES)
    told = kept(db, fid)[0]["content"]
    assert {e["market"]: e["p"] for e in told["expected"]} == {name: e["p"] for name, e in said()["expects"].items()}
    assert told["seal"] == seal.VERSION and told["surprise"]["favourite"] == {"side": "away", "p": 0.61, "houses": 0.55}
    away = told["played"]["away"]
    assert (away["eleven"]["right"], [m["name"] for m in away["unannounced"]]) == (10, ["Hugo Ausente"]), "his name is on no list of the match: it is the one of his card"
    assert told["played"]["absences"][0]["fate"] == "no_convocado" and told["played"]["absences"][0]["held"] is True
    assert [e["kind"] for e in told["happened"]["events"]] == ["goal", "second_yellow", "penalty_goal", "sub", "goal", "var_goal_cancelled"]
    assert {q["key"]: q["answer"] for q in told["surprise"]["questions"]} | {} == {
        "expulsiones": "si", "bajas": "si", "gol_temprano": "si", "domino": "no", "pocas_ocasiones": "no", "senales": "no_se_sabe", "cifra_inflada": "si", "variable": "no_se_sabe"}


def test_a_match_that_cannot_be_read_does_not_stop_the_others(db: psycopg.Connection[Any], golden: tuple[World, int], monkeypatch: pytest.MonkeyPatch) -> None:
    w, fid = golden
    other = w.golden(KICKOFF + 5 * MINUTES)
    packet(db, other, KICKOFF + 5 * MINUTES)
    look = account_job.look

    def broken(conn: psycopg.Connection[Any], fixture_id: int, **kw: Any) -> account_job.Taken:
        if fixture_id == fid:
            conn.execute("SELECT 1 / 0")
        return look(conn, fixture_id, **kw)

    monkeypatch.setattr(account_job, "look", broken)
    at = FETCHED + 40 * MINUTES
    done = a_pass(db, at)
    assert (done.due, done.failed, done.made, done.without_seal) == (2, 1, {"provisional": 1}, 1) and "DivisionByZero" in done.errors[0]
    assert kept(db, fid) == [] and "DivisionByZero" in str(scalar(db.execute("SELECT error FROM intel.match_account_looks WHERE fixture_id = %s", (fid,))))
    assert a_pass(db, at + 5 * MINUTES).due == 0, "it is not asked for at every pass"
    monkeypatch.setattr(account_job, "look", look)
    assert a_pass(db, at + 61 * MINUTES).made == {"provisional": 1}
    assert scalar(db.execute("SELECT error FROM intel.match_account_looks WHERE fixture_id = %s", (fid,))) is None
    bare = kept(db, other)[0]
    assert bare["seal_id"] is None and bare["unexpected"] is None and bare["least_p"] is None and bare["content"]["surprise"] is None


def test_the_accounts_begin_with_the_seals(db: psycopg.Connection[Any], seed: Seed) -> None:
    w = World(db, seed)
    before, after = w.golden(), w.golden(KICKOFF + timedelta(hours=1))
    for fid, kickoff in ((before, KICKOFF), (after, KICKOFF + timedelta(hours=1))):
        packet(db, fid, kickoff)
    at = KICKOFF + timedelta(hours=5)
    assert a_pass(db, at).due == 0, "there is no seal at all"
    sealed(db, after, KICKOFF + timedelta(hours=1))
    assert [r["id"] for r, _ in account_job.due(db, at)] == [after]


@pytest.mark.parametrize("change", ["UPDATE intel.match_accounts SET unexpected = false, least_p = 0.5", "DELETE FROM intel.match_accounts"])
def test_an_account_is_never_written_over(db: psycopg.Connection[Any], golden: tuple[World, int], change: str) -> None:
    a_pass(db, FETCHED + 20 * MINUTES)
    with pytest.raises(psycopg.Error, match="append-only"), db.transaction():
        db.execute(change)


def test_there_is_one_firm_account_of_a_match(db: psycopg.Connection[Any], golden: tuple[World, int]) -> None:
    _, fid = golden
    taken = account_job.look(db, fid, seal_id=int(scalar(db.execute("SELECT id FROM intel.match_seals"))))
    assert account_job.keep(db, fid, KICKOFF, account.FIRM, taken, at=SETTLED + timedelta(days=1), code_version="prueba")
    assert account_job.keep(db, fid, KICKOFF, account.FIRM, taken, at=SETTLED + timedelta(days=2), code_version="prueba") is None and len(kept(db, fid)) == 1


# ── what the owner is shown ────────────────────────────────────────────────────

def ask(db: psycopg.Connection[Any], fid: int, role: str = "SUPER_ADMIN") -> Any:
    app = create_app()
    app.dependency_overrides[optional_principal] = lambda: principal(role)

    def connection() -> Any:
        with db.cursor(row_factory=dict_row):
            yield db

    app.dependency_overrides[get_db] = connection
    return TestClient(app, headers=SAME_SITE).get(f"/api/v1/admin/intelligence/matches/{fid}/account")


def test_the_owner_sees_the_newest_account_and_nobody_else_does(db: psycopg.Connection[Any], golden: tuple[World, int]) -> None:
    w, fid = golden
    assert ask(db, fid).status_code == 404, "the match is over and an hour has not passed"
    a_pass(db, FETCHED + 20 * MINUTES)
    answer = MatchAccount.model_validate(ask(db, fid).json()["data"])
    assert answer.stage == "provisional" and answer.firm_at == KICKOFF + timedelta(hours=28) and answer.happened.result.score.home == 2
    scorer = answer.happened.events.items[0].player
    assert scorer.id == scalar(db.execute("SELECT id FROM core.players WHERE provider_player_id = 501")) and scorer.name == "Man 501"
    read_again(w, fid, KICKOFF + timedelta(hours=26), home=15)
    a_pass(db, KICKOFF + timedelta(hours=27))
    newest = MatchAccount.model_validate(ask(db, fid).json()["data"])
    assert newest.stage == "firme" and newest.firm_at is None and [(c.what, c.was, c.now) for c in newest.changes.items] == [("stats.shots.home", 14, 15)]
    assert ask(db, fid, "USER").status_code == 403


def test_how_often_it_happens_is_the_number_the_page_puts_beside_the_forecast(db: psycopg.Connection[Any], golden: tuple[World, int], monkeypatch: pytest.MonkeyPatch) -> None:
    """IA-693: both off «Cómo le va a PrediGol». The away side at 61 %: with fifty and sixty beside each other in the record, 58 of a hundred; without a record, what was measured once."""
    _, fid = golden
    a_pass(db, FETCHED + 20 * MINUTES)

    def who_wins() -> tuple[int, int]:
        like = next(e for e in ask(db, fid).json()["data"]["expected"]["items"] if e["market"] == "1X2")["like_it"]
        return like["pct"], like["matches"]

    assert who_wins() == (60, 892), "no match has been counted in this database"
    bins = [CalibrationBin(low=Decimal(low), high=Decimal(high), predicted=Decimal(said), observed=Decimal(came), n=n)
            for low, high, said, came, n in (("0.5", "0.6", "0.550", "0.520", 900), ("0.6", "0.7", "0.650", "0.620", 700))]
    common = dataclasses.replace(transparency.common(db, at=KICKOFF), forecasts=[ForecastCalibration(
        market="1X2", line=Decimal(0), state="CALIBRATED", matches=1600, calibrated=1600, selection=None, bins=bins, omitted=0)])
    monkeypatch.setattr(transparency, "common_now", lambda _conn: common)
    assert who_wins() == (58, 700)
    assert match_account.private_match(db, fid).data.expected.items[0].like_it == LikeIt(matches=892, pct=60), "who goes through many does without, or asks for it once"


def test_from_the_seal_of_a_match_with_picks_to_its_account(match: Match, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    """The whole road: the reading gives two picks, the page is sealed, the match ends, the picks are settled and the account tells it."""
    db, fid = match.db, match.fid
    monkeypatch.setattr(market_probs, "book_in_force", match.houses.book)
    match.run(AT)
    taken = seal_job.look(db, fid, at=KO - 6 * MINUTES, code_version="prueba")
    assert taken.complete, taken.errors
    assert seal_job.keep(db, fid, KO, taken, at=KO - 6 * MINUTES, code_version="prueba")
    match.ends(0, 2)
    match.settle(KO + timedelta(hours=3))
    assert a_pass(db, KO + timedelta(hours=4)).made == {"provisional": 1}
    answer = MatchAccount.model_validate(ask(db, fid).json()["data"])
    assert {p.label.es: (p.odds, p.pct, p.result) for p in answer.picks.items} == {"gana Manchester United": (2.05, 50, "loss"), "más de 2,5 goles": (1.66, 62, "loss")}
    held = {(i.key, i.side): i.held for i in answer.reading.items if i.gave_a_pick}
    assert held == {("superior", "home"): False, ("abierto", None): False}
    assert {e.market: (e.pct, e.happened) for e in answer.expected.items if e.market in ("1X2", "OU")} == {"1X2": (50, False), "OU": (62, False)}
    assert answer.lines.model_dump()["told"] == 2 and answer.lines.model_dump()["happened"] == 0
