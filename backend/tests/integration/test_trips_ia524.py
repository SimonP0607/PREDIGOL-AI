"""IA-524 on a built world: the packet's ``calendar_notes`` carries how far from its own ground each side plays, and how far it played its
previous match - from the stadiums' coordinates as loaded, the grounds the matches' payloads name and each club's home matches -, the
story keeps it as facts only the code tells, and no model is given it. The transaction is rolled back afterwards."""

from __future__ import annotations

import itertools
import json
from typing import Any

import psycopg
import pytest

from fbi.ai import views
from fbi.ai.packet import PacketBuilder
from fbi.api.services import story
from fbi.ingestion import catalogue_refresh
from fbi.ingestion.ledger import RunCounters
from fbi.narrative import job as un
from fbi.venues import store, trips
from tests.integration.calendar_helpers import (
    AT,
    FRESH,
    World,
    own_followed,
    read,
    world,
)
from tests.integration.conftest import Seed
from tests.integration.helpers import scalar
from tests.unit.test_user_narrative import inp

pytestmark = pytest.mark.integration

_ids = itertools.count(77_000)
PLACES = {"home": ("Estadio Metropolitano", "Madrid", 40.436, -3.600), "away": ("Ortalyq Stadion", "Almaty", 43.238, 76.924),
          "other": ("Estadio de Gran Canaria", "Las Palmas", 28.100, -15.457)}


def grounds(db: psycopg.Connection[Any], w: World) -> dict[str, int]:
    """Each club's own ground, with its coordinates."""
    load = scalar(db.execute("INSERT INTO core.venue_geo_loads (source, snapshot_name, snapshot_sha256, fetched_at, query_version, rules_version, "
                             "licenses, loaded_by) VALUES ('wikidata', 'wd_test.json', %s, now(), 'venue-wd-v2', 'venue-geo-v2', '{}', 'test') "
                             "RETURNING id", (f"{next(_ids):064d}",)))
    out: dict[str, int] = {}
    for side, provider in (("home", w.home), ("away", w.away), ("other", w.other)):
        name, city, lat, lon = PLACES[side]
        out[side] = vid = int(scalar(db.execute("INSERT INTO core.venues (provider_venue_id, name, city) VALUES (%s, %s, %s) RETURNING id",
                                                (next(_ids), name, city))))
        db.execute("UPDATE core.teams SET venue_id = %s WHERE provider_team_id = %s", (vid, provider))
        db.execute("INSERT INTO core.venue_geo (load_id, venue_id, qid, latitude, longitude, elevation_check, method, confidence, rules_version, "
                   "evidence) VALUES (%s, %s, %s, %s, %s, 'no_dem', 'home_venue_name', 0.95, 'venue-geo-v2', %s)",
                   (load, vid, f"Q{next(_ids)}", lat, lon, json.dumps({"wikidata_names": [name], "wikidata_places": [city], "called": []})))
    return out


def built(db: psycopg.Connection[Any], w: World) -> dict[str, Any]:
    out = PacketBuilder(db).build(w.fixture_id, at=AT)
    assert out is not None
    return dict(out.content)


def listed(db: psycopg.Connection[Any], seed: Seed, w: World) -> None:
    read(db, seed, w.home, [own_followed(w, "home", 8.0)], FRESH)
    read(db, seed, w.away, [own_followed(w, "away", 3.0)], FRESH)


def test_the_packet_carries_the_trips_and_the_code_tells_them(db: psycopg.Connection[Any], seed: Seed) -> None:
    w = world(db, home_last=8.0, away_last=3.0)
    listed(db, seed, w)
    assert "trip" not in built(db, w)["calendar_notes"]["away"], "no stadium has coordinates"
    at = grounds(db, w)
    content = built(db, w)
    notes = content["calendar_notes"]
    # the match names no ground: a league's, at the home side's home; the away side's last one was at Other FC's
    assert notes["away"]["trip"] == {"km": 6407, "home": at["away"], "ground": at["home"], "neutral": False}
    assert notes["away"]["came"] == {"km": 8093, "home": at["away"], "ground": at["other"], "neutral": False, "days": 3.0,
                                     "competition": "Calendar League"}
    assert "trip" not in notes["home"] and "came" not in notes["home"], "the home side is at home, and its last match was eight days ago"
    assert "calendar_notes" not in views.model_view(content) and "km" not in json.dumps(views.model_view(content)["travel"]), "no model is given it"
    facts = [f for f in story.calendar_facts(content) if f.code in (story.CALENDAR_TRIP_CODE, story.CALENDAR_CAME_CODE)]
    told = un.side_told(inp(home="Home FC", away="Away FC", facts=tuple(facts)))
    assert [x["text"] for x in told["away"]["es"]] == [
        "Away FC juega a unos 6.400 km de su estadio, en línea recta.",
        "Away FC jugó 3 días antes a unos 8.100 km de su estadio, en línea recta (Calendar League)."]
    assert told["home"] == {"es": [], "en": []}


def test_a_neutral_ground_a_national_side_and_a_ground_the_payload_contradicts(db: psycopg.Connection[Any], seed: Seed) -> None:
    w = world(db, home_last=8.0, away_last=3.0)
    listed(db, seed, w)
    at = grounds(db, w)
    known = trips.grounds(db)
    assert {i: (known[i].names, known[i].cities) for i in at.values()} == {
        at[s]: ((PLACES[s][0],), (PLACES[s][1],)) for s in ("home", "away", "other")}
    # the id of the match is of another stadium than the one its payload names: the home side's own is the one named
    db.execute("UPDATE core.fixtures SET venue_id = %s, venue_name = 'Metropolitano', venue_city = 'Madrid' WHERE id = %s", (at["other"], w.fixture_id))
    got = trips.load(db, w.fixture_id, AT, known)
    assert set(got) == {"away"} and got["away"].ground == at["home"]
    # its payload names the stadium of the id, and nobody says it is neutral: the home side is not at home, and nothing is told
    db.execute("UPDATE core.fixtures SET venue_name = 'Estadio de Gran Canaria', venue_city = NULL WHERE id = %s", (w.fixture_id,))
    assert trips.load(db, w.fixture_id, AT, known) == {}
    db.execute("INSERT INTO core.fixture_venue_class (fixture_id, rule_version, neutral, basis, evidence, classified_at) "
               "VALUES (%s, 'neutral-v1', true, 'decider_ground', '{}', now())", (w.fixture_id,))
    got = trips.load(db, w.fixture_id, AT, known)
    assert {s: (round(t.km, -2), t.neutral) for s, t in got.items()} == {"home": (1700, True), "away": (8100, True)}
    # a cup's match that names no place has no ground yet
    db.execute("UPDATE core.fixtures SET venue_id = NULL, venue_name = NULL WHERE id = %s", (w.fixture_id,))
    db.execute("DELETE FROM core.fixture_venue_class WHERE fixture_id = %s", (w.fixture_id,))
    assert set(trips.load(db, w.fixture_id, AT, known)) == {"away"}
    db.execute("UPDATE core.competitions SET competition_type = 'domestic_cup' WHERE provider_league_id = %s", (w.league,))
    assert trips.load(db, w.fixture_id, AT, known) == {}
    db.execute("UPDATE core.competitions SET competition_type = 'domestic_league' WHERE provider_league_id = %s", (w.league,))
    db.execute("UPDATE core.teams SET is_national = true WHERE provider_team_id = %s", (w.away,))
    assert trips.load(db, w.fixture_id, AT, known) == {}, "a national side has no ground to leave from"


def test_the_nightly_catalogue_links_the_matches_that_name_a_stadium_and_carry_no_id(db: psycopg.Connection[Any], seed: Seed,
                                                                                    monkeypatch: pytest.MonkeyPatch) -> None:
    w = world(db, home_last=8.0, away_last=3.0)
    at = grounds(db, w)
    db.execute("UPDATE core.fixtures SET venue_name = 'Estadio Metropolitano', venue_city = 'Madrid' WHERE id = %s", (w.fixture_id,))
    monkeypatch.setattr(db, "commit", lambda: None)  # the test's transaction is rolled back
    counters = RunCounters()
    assert catalogue_refresh.link_grounds(db, counters, at=AT) == "1 matches linked to their stadium" and counters.rows_updated == 1
    assert scalar(db.execute("SELECT venue_id FROM core.fixture_venue_resolved WHERE fixture_id = %s", (w.fixture_id,))) == at["home"]
    assert catalogue_refresh.link_grounds(db, counters, at=AT) == "" and counters.rows_updated == 1, "the next night writes nothing"

    def broken(*_: Any, **__: Any) -> None:
        raise RuntimeError("no such view")

    monkeypatch.setattr(store, "link", broken)
    assert catalogue_refresh.link_grounds(db, counters, at=AT) == "stadiums failed: RuntimeError", "it never costs the day's catalogue"
