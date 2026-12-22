"""UX-373 against a real database and over the real application: the sums of ``fbi.api.services.season_players`` are the ones the rule of
BE-125 gives sheet by sheet, and the goals, the assists and the yellow cards the ones of the competition's page (IA-503); ``GET /competitions/{id}/season-players`` orders, filters and pages them; ``GET
/competitions/{id}/player-highlights`` names the best rated of the round everybody played; the friendlies and a closed switch are 404."""

from __future__ import annotations

import random
from collections import defaultdict
from datetime import datetime, timedelta
from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient

from fbi.api.app import create_app
from fbi.api.cache import clear as clear_cache
from fbi.api.deps import get_db
from fbi.api.problem import ApiError
from fbi.api.services import player_highlights as ph
from fbi.api.services import season_players as sp
from fbi.api.services.player_matches import season_firsts
from fbi.knowledge import season_leaders
from fbi.people import player_sheet
from tests.integration.signed_in import SAME_SITE, signed_in

from .conftest import Seed
from .test_stats_documents_db import T0, _league

pytestmark = pytest.mark.integration
AT = T0 + timedelta(days=120)
COLUMNS = (player_sheet.DETAIL_MARK, *(c for _, c in sp.COUNTS))


def _competition(db: psycopg.Connection[Any], cs: int) -> int:
    row = db.execute("SELECT competition_id FROM core.competition_seasons WHERE id = %s", (cs,)).fetchone()
    assert row is not None
    return int(row[0])


def _sheet(db: psycopg.Connection[Any], seed: Seed, fixture: int, player: int, side: str, **given: Any) -> None:
    given = {"minutes": 90, "rating": None, **given}
    names = ", ".join(given)
    db.execute(f"INSERT INTO core.fixture_player_stats (fixture_id, source, provider_player_id, team_side, player_name, payload_hash, fetched_at, {names}) "
               f"VALUES (%s, 'api-football', %s, %s, 'x', %s, now(), {', '.join(['%s'] * len(given))})",
               (fixture, player, side, seed.payload_hash, *given.values()))


def _players(db: psycopg.Connection[Any], first: int, n: int) -> dict[int, int]:
    """``n`` players from the provider's id ``first``: provider's id -> PrediGol's."""
    out = {}
    for i in range(n):
        row = db.execute("INSERT INTO core.players (provider_player_id, name, position, nationality, photo_url) VALUES (%s, %s, %s, %s, %s) RETURNING id",
                         (first + i, f"Jugador {i:02d}", ("G", "Defender", "M", "Attacker")[i % 4], ("Colombia", "Norway")[i % 2],
                          f"https://media.example/{first + i}.png")).fetchone()
        assert row is not None
        out[first + i] = int(row[0])
    return out


def _fixtures(db: psycopg.Connection[Any], cs: int) -> list[tuple[int, datetime, int, int]]:
    return db.execute("SELECT id, kickoff_at, home_team_id, away_team_id FROM core.fixtures WHERE competition_season_id = %s AND status_group = 'finished' "
                      "ORDER BY kickoff_at", (cs,)).fetchall()


def _by_the_rule(db: psycopg.Connection[Any], cs: int) -> dict[int, dict[str, Any]]:
    """Every player's sums made in Python, sheet by sheet, with ``fbi.people.player_sheet``: what BE-127 did, kept here as the reference."""
    rows = db.execute(
        f"SELECT ps.fixture_id, ps.team_side, f.kickoff_at, p.id, ps.minutes, NULLIF(ps.rating, 0)::float, {', '.join('ps.' + c for c in COLUMNS)} "
        "FROM core.fixture_player_stats ps JOIN core.fixtures f ON f.id = ps.fixture_id JOIN core.players p USING (provider_player_id) "
        "WHERE f.competition_season_id = %s AND ps.minutes > 0 AND f.kickoff_at <= %s ORDER BY f.kickoff_at, ps.fixture_id", (cs, AT)).fetchall()
    sheets = [player_sheet.SideSheet(r[0], r[1], r[2], {c: (None if v is None else float(v)) for c, v in zip(COLUMNS, r[6:], strict=True)}) for r in rows]
    detailed, first = player_sheet.detailed_sides(sheets), season_firsts(db, cs)
    out: dict[int, dict[str, Any]] = defaultdict(lambda: {"matches": 0, "minutes": 0, **{m: [0.0, 0, 0] for m in (*(m for m, _ in sp.COUNTS), "rating")}})
    for r, sheet in zip(rows, sheets, strict=True):
        mine, minutes = out[r[3]], int(r[4])
        mine["matches"] += 1
        mine["minutes"] += minutes
        counts = {**sheet.counts, **player_sheet.zeros(sheet, detailed, first)}
        for metric, value in (*((m, counts.get(c)) for m, c in sp.COUNTS), ("rating", r[5])):
            if value is not None:
                mine[metric] = [mine[metric][0] + float(value), mine[metric][1] + 1, mine[metric][2] + minutes]
    return out


def test_the_database_adds_up_what_the_rule_reads_sheet_by_sheet(db: psycopg.Connection[Any], seed: Seed, monkeypatch: pytest.MonkeyPatch) -> None:
    """The sheets alone: a season whose scorers, assists and cards are not counted."""
    clear_cache()
    monkeypatch.setattr(sp, "_now", lambda: AT)
    monkeypatch.setattr(season_leaders, "read", lambda *a: (season_leaders.Season(), None))
    cs, _teams, _ = _league(db, seed)
    ids = _players(db, 988000, 12)
    dice = random.Random(373)
    for k, (fid, _at, _home, _away) in enumerate(_fixtures(db, cs)):
        for side, squad in (("home", range(988000, 988006)), ("away", range(988006, 988012))):
            detail = dice.random() < 0.8  # a sheet in five has no detail: its NULLs are not zeros
            for provider in squad:
                given = {c: dice.choice((None, None, 0, 1, 3)) for c in COLUMNS[1:]}
                if k < 10:
                    given["shots_on"] = given["passes_key"] = None  # these two start late in the season
                given["dribbles_success"] = None  # and this one never comes
                _sheet(db, seed, fid, provider, side, minutes=dice.choice((None, 0, 12, 60, 90)), rating=dice.choice((None, 0, 6.3, 7.8)),
                       passes_total=dice.choice((None, 20)) if detail else None, **given)
    s = sp.load(db, _competition(db, cs), None)
    want = _by_the_rule(db, cs)
    assert {p.id for p in s.players} == set(want) and len(want) == 12 and set(want) <= set(ids.values())
    for p in s.players:
        mine = want[p.id or 0]
        assert (p.matches, p.minutes) == (mine["matches"], mine["minutes"])
        for metric in (*(m for m, _ in sp.COUNTS), "rating"):
            got = p.sums[metric]
            assert [got.total, got.matches, got.minutes] == [pytest.approx(mine[metric][0]), *mine[metric][1:]], (p.name, metric)
    assert all(p.sums["dribbles_success"].matches == 0 and sp.row_of(p).dribbles_success is None for p in s.players), "never recorded: not measured"
    assert any(p.sums["shots_on_target"].matches < p.sums["shots_total"].matches for p in s.players), "before its first match a counter is not measured"


def _season(db: psycopg.Connection[Any], seed: Seed) -> tuple[int, dict[int, int], list[tuple[int, datetime, int, int]]]:
    """Ten matches of five players at home, with what a table orders by, and one away."""
    cs, _teams, _ = _league(db, seed)
    ids = _players(db, 988100, 6)
    played = _fixtures(db, cs)[:10]
    db.execute("UPDATE core.fixtures SET status_group = 'scheduled', status_short = 'NS' WHERE competition_season_id = %s AND NOT id = ANY(%s)",
               (cs, [f[0] for f in played]))
    for k, (fid, _at, _home, _away) in enumerate(played):
        for i in range(5):
            _sheet(db, seed, fid, 988100 + i, "home", minutes=90 if i else 30, passes_total=20, shots_total=i, shots_on=1 if i in (1, 4) else 0,
                   goals=1 if i == 4 and k % 2 else None, rating=9.0 if not i else 6.0 + i / 10)
        _sheet(db, seed, fid, 988105, "away", passes_total=30, shots_total=1, rating=6.0)
    return cs, ids, played


def client(db: psycopg.Connection[Any]) -> TestClient:
    app = signed_in(create_app(), "USER")
    app.dependency_overrides[get_db] = lambda: db
    return TestClient(app, headers=SAME_SITE)


def test_the_table_orders_filters_and_pages(db: psycopg.Connection[Any], seed: Seed, monkeypatch: pytest.MonkeyPatch) -> None:
    clear_cache()
    monkeypatch.setattr(sp, "_now", lambda: AT)
    monkeypatch.setenv("FBI_PROFILES", "1")
    cs, ids, played = _season(db, seed)
    route = f"/api/v1/competitions/{_competition(db, cs)}/season-players"
    api = client(db)

    def names(query: str) -> list[str]:
        answer = api.get(route + query)
        assert answer.status_code == 200, answer.text
        return [r["name"] for r in answer.json()["data"]["rows"]]

    body = api.get(route + "?sort=shots_total&limit=2&offset=1").json()
    assert body["meta"]["total"] == 6 and body["meta"]["count"] == 2 and body["data"]["season"] == 2034
    assert (body["data"]["matches"], body["data"]["played"]) == (10, 10)
    assert [(r["name"], r["shots_total"], r["matches"], r["minutes"]) for r in body["data"]["rows"]] == [("Jugador 03", 30, 10, 900), ("Jugador 02", 20, 10, 900)]
    top = api.get(route + "?sort=goals&limit=1").json()["data"]["rows"][0]
    assert (top["name"], top["goals"], top["shots_total"], top["shots_on_target"], top["shots_on_target_pct"], top["assists"]) == ("Jugador 04", 5, 40, 10, 25.0, None)
    assert top["position"] == "Goalkeeper" and top["nationality"] == "Colombia" and top["photo_url"] == "https://media.example/988104.png"
    assert top["team"]["id"] == played[-1][2] and top["player_id"] == ids[988104], "the team of his latest appearance"
    assert names("?sort=rating")[-1] == "Jugador 00", "nine out of ten in 300 minutes goes after who played 450"
    assert names("?position=Attacker") == ["Jugador 03"] and names("?nationality=Norway&sort=minutes") == ["Jugador 01", "Jugador 03", "Jugador 05"]
    away = played[-1][3]
    assert names(f"?team_id={away}") == ["Jugador 05"] and names(f"?team_id={away}&nationality=Colombia") == []
    data = api.get(route).json()["data"]
    assert data["sort"] == "shots_on_target" and [t["id"] for t in data["teams"]] == sorted({played[-1][2], away}, key=lambda t: next(x["name"] for x in data["teams"] if x["id"] == t))
    assert data["nationalities"] == [{"name": "Colombia", "players": 3}, {"name": "Norway", "players": 3}]
    assert data["rule"].startswith("Una cifra que el proveedor deja vacía") and data["min_minutes"] == 450
    assert api.get(route + "?sort=salary").status_code == 422 and api.get(route + "?limit=51").status_code == 422
    leaders = api.get(route.replace("season-players", "player-leaders") + "?nationality=Norway&limit=3").json()["data"]["lists"]
    shots = next(x for x in leaders if x["metric"] == "shots_total" and x["mode"] == "total")
    assert [(e["rank"], e["player_name"], e["total"]) for e in shots["entries"]] == [(1, "Jugador 03", 30), (2, "Jugador 01", 10), (2, "Jugador 05", 10)]


def test_the_goals_are_the_ones_of_the_competitions_page(db: psycopg.Connection[Any], seed: Seed, monkeypatch: pytest.MonkeyPatch) -> None:
    """The events name every scorer and assister: ten goals of one with five on his sheets, ten of a man without a sheet; and the page of the
    competition says the same."""
    clear_cache()
    monkeypatch.setattr(sp, "_now", lambda: AT)
    monkeypatch.setenv("FBI_PROFILES", "1")
    cs, ids, played = _season(db, seed)
    unseen = _players(db, 988190, 1)[988190]
    for minute, player, name, assist in ((20, 988104, "Jugador 04", 988103), (90, 988190, "Jugador 00", 988104), (55, 988105, "Jugador 05", None)):
        db.execute("UPDATE core.fixture_events SET provider_player_id = %s, player_name = %s, provider_assist_id = %s, assist_name = %s "
                   "WHERE fixture_id = ANY(%s) AND event_type = 'Goal' AND minute = %s",
                   (player, name, assist, None if assist is None else f"Jugador {assist - 988100:02d}", [f[0] for f in played], minute))
    competition = _competition(db, cs)
    s = sp.load(db, competition, None)
    by_id = {p.id: p for p in (*s.players, *s.others)}
    assert (s.matches, s.played, s.unnamed, [p.id for p in s.others]) == (10, 10, 0, [unseen])
    striker = by_id[ids[988104]]
    assert (sp.total_of(striker, "goals"), sp.total_of(striker, "assists"), striker.matches, striker.sums["goals"].total) == (10, 10, 10, 10)
    assert sp.total_of(by_id[ids[988101]], "goals") == 0 and by_id[unseen].matches == 0
    api = client(db)
    answer = api.get(f"/api/v1/competitions/{competition}/player-leaders").json()["data"]
    goals, rate = (next(x["entries"] for x in answer["lists"] if x["metric"] == "goals" and x["mode"] == mode) for mode in ("total", "per90"))
    assert [(e["rank"], e["player_name"], e["value"], e["minutes_with_data"]) for e in goals] == [
        (1, "Jugador 04", 10.0, 900), (1, "Jugador 05", 10.0, 900), (1, "Jugador 00", 10.0, None)]
    assert [(e["player_name"], e["value"], e["total"]) for e in rate] == [("Jugador 04", 1.0, 10), ("Jugador 05", 1.0, 10)]
    page = api.get(f"/api/v1/competitions/{competition}/reference").json()["data"]["leaders"]["data"]
    scorers = next(x["rows"] for x in page if x["kind"] == "topscorers")
    assert {(r["player_id"], r["goals"]) for r in scorers} == {(e["player_id"], int(e["value"])) for e in goals}, "the same men and the same goals"


def test_a_season_with_statistics_of_a_few_matches_is_not_given(db: psycopg.Connection[Any], seed: Seed, monkeypatch: pytest.MonkeyPatch) -> None:
    clear_cache()
    monkeypatch.setattr(sp, "_now", lambda: AT)
    cs, _ids, played = _season(db, seed)
    competition = _competition(db, cs)
    db.execute("DELETE FROM core.fixture_player_stats WHERE fixture_id = ANY(%s)", ([f[0] for f in played[:2]],))
    s = sp.load(db, competition, None)
    assert (s.matches, s.played) == (8, 10), "eight in ten are a season"
    clear_cache()
    db.execute("DELETE FROM core.fixture_player_stats WHERE fixture_id = %s", (played[2][0],))
    with pytest.raises(ApiError):
        sp.load(db, competition, None)
    with pytest.raises(ApiError):
        ph.highlights(db, competition)


def test_the_highlights_are_of_the_round_everybody_played(db: psycopg.Connection[Any], seed: Seed, monkeypatch: pytest.MonkeyPatch) -> None:
    clear_cache()
    monkeypatch.setattr(ph, "_now", lambda: AT)
    monkeypatch.setattr(sp, "told_share", lambda *a, **k: 1.0)  # seven matches of ninety have a sheet here: the round is what is looked at
    cs, _teams, _ = _league(db, seed)
    ids = _players(db, 988200, 8)
    fixtures = _fixtures(db, cs)
    last = fixtures[-1][1]
    # round 9 a week ago (three matches), round 10 in the last two days (three) and one postponed match of round 2 played today
    plan = [(fixtures[-8 + i][0], last - timedelta(days=7), "Regular Season - 9") for i in range(3)]
    plan += [(fixtures[-5 + i][0], last - timedelta(days=2 - i / 4), "Regular Season - 10") for i in range(3)]
    plan += [(fixtures[-1][0], last, "Regular Season - 2")]
    db.execute("UPDATE core.fixtures SET round = 'Regular Season - 1' WHERE competition_season_id = %s", (cs,))
    for k, (fid, at, name) in enumerate(plan):
        db.execute("UPDATE core.fixtures SET kickoff_at = %s, round = %s WHERE id = %s", (at, name, fid))
        _sheet(db, seed, fid, 988200 + k, "home", rating=9.9 if name.endswith(("9", "2")) else 7.0 + k / 10, passes_total=20, shots_total=3, shots_on=2)
    keeper = plan[3][0]
    db.execute("UPDATE core.fixture_results SET goals_away = 0 WHERE fixture_id = %s", (keeper,))
    _sheet(db, seed, keeper, 988207, "home", rating=7.5, saves=6, passes_total=20)
    db.execute("UPDATE core.players SET position = 'Goalkeeper' WHERE provider_player_id = 988207")
    got = ph.highlights(db, _competition(db, cs))
    assert got.round == "Regular Season - 10" and got.matches == 3, "neither last week's round nor the postponed match"
    assert [(e.rank, e.player_id, e.rating) for e in got.entries] == [(1, ids[988205], 7.5), (1, ids[988207], 7.5), (3, ids[988204], 7.4), (4, ids[988203], 7.3)]
    striker, goalkeeper = got.entries[:2]
    assert goalkeeper.clean_sheet and goalkeeper.saves == 6 and (goalkeeper.goals_home, goalkeeper.goals_away) == (2, 0)
    assert (striker.shots_total, striker.shots_on_target, striker.goals, striker.clean_sheet) == (3, 2, None, False)


def test_the_friendlies_have_no_season_to_lead_and_the_switch_closes_the_routes(db: psycopg.Connection[Any], seed: Seed, monkeypatch: pytest.MonkeyPatch) -> None:
    clear_cache()
    monkeypatch.setattr(sp, "_now", lambda: AT)
    cs, _ids, _played = _season(db, seed)
    competition = _competition(db, cs)
    api = client(db)
    paths = [f"/api/v1/competitions/{competition}/{x}" for x in ("season-players", "player-highlights", "player-leaders")]
    monkeypatch.delenv("FBI_PROFILES", raising=False)
    assert [api.get(p).status_code for p in paths] == [404, 404, 404]
    monkeypatch.setenv("FBI_PROFILES", "1")
    assert [api.get(p).status_code for p in paths] == [200, 200, 200]
    with pytest.raises(ApiError):
        sp.load(db, competition, 2033)
    clear_cache()
    db.execute("UPDATE core.competitions SET provider_league_id = 667 WHERE id = %s", (competition,))
    assert [api.get(p).status_code for p in paths] == [404, 404, 404]
