"""IA-524 (the owner, 23-dic-2026: «¿Cargo las coordenadas de los estadios desde Wikidata?» - «Si»; his second axis, 5.2: «viajes y congestión
del calendario cuando existan datos»): how far from its own ground a side plays. A stadium is what the payload says and never the id
alone; a club's home is where it played at home; and what is not known for sure is not told. Pure: no database, no model."""

from __future__ import annotations

from typing import Any

import pytest

from fbi.ai import views
from fbi.api.services import reading, story
from fbi.narrative import job as un
from fbi.venues import trips as tr

from .test_user_narrative import inp


def ground(gid: int, name: str, city: str, lat: float, lon: float, *more: str) -> tr.Ground:
    return tr.Ground(gid, lat, lon, (name, *more), (city,))


MAKSIMIR = ground(1, "Stadion Maksimir", "Zagreb", 45.819, 16.018)
KHALIFA = ground(2, "Khalifa International Stadium", "Al Rayyan", 25.264, 51.448)
POLJUD = ground(3, "Stadion Poljud", "Split", 43.519, 16.432)
LUZ = tr.Ground(4, 38.752, -9.184, ("Estádio da Luz",), ("Lisboa", "Lisbon"))
ZHYTOMYR = ground(5, "Tsentralnyi Stadion", "Zhytomyr", 50.246, 28.658)
KHARKIV = ground(6, "Stadion Metalist", "Kharkiv", 49.981, 36.262)
ALMATY = ground(7, "Almaty Ortalyq Stadion", "Almaty", 43.238, 76.924)


def homes(n: int, name: str | None, city: str | None, at: tr.Ground | None = None) -> list[tr.Home]:
    return [tr.Home(name, city, at)] * n


def test_an_id_the_payload_contradicts_is_not_believed_and_the_clubs_own_ground_is() -> None:
    """Dinamo Zagreb on 23-dic-2026: the id of its last home matches is of a stadium in Qatar, and their payload names the Maksimir."""
    wrong = tr.Home("Stadion Maksimir", "Zagreb", KHALIFA)
    assert wrong.at() is None and wrong.at(MAKSIMIR) is MAKSIMIR
    assert tr.Home("Khalifa International Stadium", None, KHALIFA).at() is KHALIFA, "where the payload names it, it is that one"
    base = tr.base_of([*homes(7, "Stadion Maksimir", "Zagreb", KHALIFA), *homes(5, "Stadion Maksimir", "Zagreb", MAKSIMIR)], MAKSIMIR)
    assert base is not None and base.ground is MAKSIMIR
    away = tr.Base(POLJUD)
    got = tr.trips(wrong, base, away, neutral=False)
    assert set(got) == {"away"} and 240 < got["away"].km < 270 and got["away"].ground == MAKSIMIR.id


def test_a_club_that_has_been_moved_plays_at_home_where_it_has_moved_to() -> None:
    moved = tr.base_of([*homes(11, "Tsentralnyi Stadion", "Zhytomyr", ZHYTOMYR), *homes(4, "Stadion Metalist", "Kharkiv", KHARKIV)], KHARKIV)
    assert moved is not None and moved.ground is ZHYTOMYR
    # with too few home matches the ground the provider gives the club, unless they say otherwise
    assert (tr.base_of([], KHARKIV) or tr.Base(ALMATY)).ground is KHARKIV and tr.base_of([], None) is None
    assert tr.base_of(homes(2, "Tsentralnyi Stadion", "Zhytomyr"), KHARKIV) is None, "two matches at a place that is not its own ground"
    # half its home matches at places nobody knows: no home is known
    assert tr.base_of([*homes(4, "Stadion Metalist", "Kharkiv", KHARKIV), *homes(5, "Another Ground", "Lviv")], KHARKIV) is None
    assert tr.base_of([*homes(4, "Stadion Metalist", "Kharkiv", KHARKIV), *homes(9, None, None)], KHARKIV) is not None, "a match that says nothing"


def test_the_ground_of_a_match_that_names_none_is_the_home_sides_only_in_a_league() -> None:
    benfica = tr.base_of(homes(9, "Estádio da Luz", "Lisbon", LUZ), LUZ)
    kairat = tr.Base(ALMATY)
    assert benfica is not None and benfica.knows(None, "Lisbon") and benfica.knows("Estadio da Luz", None) and not benfica.knows(None, "Porto")
    unnamed, city = tr.Home(None, None), tr.Home(None, "Lisbon")
    assert tr.trips(unnamed, benfica, kairat, neutral=False) == {}, "a cup's single match, a friendly: its ground is not known until it is named"
    league = tr.trips(unnamed, benfica, kairat, neutral=False, assumed=True)
    assert round(league["away"].km, -2) == 6900 and league["away"].neutral is False
    assert tr.trips(city, benfica, kairat, neutral=False) == league, "a city its own home matches were said to be in"
    assert tr.trips(tr.Home(None, "Faro"), benfica, kairat, neutral=False, assumed=True) == {}, "another city: not its home"
    # played away from the home side's home and not known as neutral: the data contradict each other
    assert tr.trips(tr.Home("Stadion Poljud", "Split", POLJUD), benfica, kairat, neutral=False) == {}
    assert tr.trips(unnamed, None, kairat, neutral=False, assumed=True) == {} and tr.trips(unnamed, benfica, None, neutral=False, assumed=True) == {}


def test_at_a_neutral_ground_each_side_has_its_own_trip() -> None:
    at = tr.Home("Khalifa International Stadium", "Al Rayyan", KHALIFA)
    got = tr.trips(at, tr.Base(LUZ), tr.Base(ALMATY), neutral=True)
    assert {s: (round(t.km, -2), t.neutral) for s, t in got.items()} == {"home": (5800, True), "away": (3100, True)}
    assert set(tr.trips(at, tr.Base(LUZ), None, neutral=True)) == {"home"}
    assert tr.trips(tr.Home(None, None), tr.Base(LUZ), tr.Base(ALMATY), neutral=True, assumed=True) == {}, "a neutral ground nobody named"
    assert got["home"].as_dict() == {"km": round(got["home"].km), "home": LUZ.id, "ground": KHALIFA.id, "neutral": True}


def test_a_ground_goes_by_the_names_that_agree_with_its_item() -> None:
    row = {"venue_id": 368, "name": "Johan Cruijff ArenA", "city": "Amsterdam", "latitude": 51.4417, "longitude": 5.4675,
           "wd_names": ["Philips Stadion"], "wd_places": ["Eindhoven"], "called": [["Philips Stadion", "Eindhoven"]]}
    psv = tr.ground_of(row)
    assert psv.named("Philips Stadion", None) and psv.named(None, "Eindhoven")
    assert not psv.named("Johan Cruijff ArenA", "Amsterdam"), "our table's name of it is another stadium's"
    named = tr.ground_of({**row, "name": "Philips Stadium", "city": "Eindhoven, NB", "called": None})
    assert "Philips Stadium" in named.names and "Eindhoven, NB" in named.cities


# ── what is told of it ──────────────────────────────────────────────────────────────────────────────

NAMES = {"home": "Benfica", "away": "Kairat Almaty"}


def content(home: dict[str, Any] | None = None, away: dict[str, Any] | None = None, *, whole: bool = True) -> dict[str, Any]:
    sides = {"home": home or {}, "away": away or {}}
    return {"fixture": {s: {"name": NAMES[s]} for s in NAMES},
            "schedule": {**{s: {"rest_days": 4.0, "matches_last_7d": 1, "matches_last_14d": 2} for s in NAMES}, "flags": [],
                         "calendar": {"complete": whole, **{s: {"complete": whole} for s in NAMES}}},
            "calendar_notes": {"version": "calendar-notes-v3", **{s: {"whole": whole, "run": {}, "next": None, **sides[s]} for s in NAMES}}}


def told(body: dict[str, Any], lang: str = "es") -> dict[str, list[str]]:
    given = inp(home=NAMES["home"], away=NAMES["away"], facts=tuple(story.calendar_facts(body)))
    return {side: [x["text"] for x in rows[lang]] for side, rows in un.side_told(given).items()}


def test_a_trip_is_told_from_a_thousand_kilometres_on_and_in_its_sides_paragraph() -> None:
    body = content(away={"trip": {"km": 6712, "home": 7, "ground": 4, "neutral": False}})
    fact, = story.calendar_facts(body)
    assert (fact.code, fact.ref, fact.section, fact.params) == (
        "calendar_trip", "P:calendar_notes.away.trip", "away", {"side": "away", "team": "Kairat Almaty", "km": 6700, "neutral": False})
    assert told(body) == {"home": [], "away": ["Kairat Almaty juega a unos 6.700 km de su estadio, en línea recta."]}
    assert told(body, "en")["away"] == ["Kairat Almaty play about 6,700 km from their own ground, in a straight line."]
    for km, tells in ((999, None), (1000, 1000), (1049, 1000), (1050, 1100), (2950.4, 3000), (True, None), ("1500", None)):
        found = story.calendar_facts(content(away={"trip": {"km": km, "neutral": False}}))
        assert [f.params["km"] for f in found] == ([] if tells is None else [tells]), km
    neutral = content({"trip": {"km": 11870, "neutral": True}}, {"trip": {"km": 6199, "neutral": True}})
    assert told(neutral) == {"home": ["Benfica juega en campo neutral, a unos 11.900 km de su estadio en línea recta."],
                             "away": ["Kairat Almaty juega en campo neutral, a unos 6.200 km de su estadio en línea recta."]}
    assert told(content(away={"trip": {"km": 6712, "neutral": False}}, whole=False))["away"], "it needs no whole calendar"


def test_the_match_before_is_told_when_it_was_far_away_and_a_few_days_ago() -> None:
    came = {"km": 4192, "home": 4, "ground": 7, "neutral": False, "days": 3.1, "competition": "UEFA Europa Conference League"}
    assert told(content({"came": came}))["home"] == [
        "Benfica jugó 3 días antes a unos 4.200 km de su estadio, en línea recta (UEFA Europa Conference League)."]
    assert told(content({"came": came}), "en")["home"] == [
        "Benfica played 3 days earlier about 4,200 km from their own ground, in a straight line (UEFA Europa Conference League)."]
    for change in ({"days": 4.2}, {"days": 0.3}, {"days": None}, {"km": 900}, {"competition": " "}):
        assert told(content({"came": {**came, **change}}))["home"] == [], change
    assert told(content({"came": came}, whole=False))["home"] == [], "a match may be missing from its calendar: it may not be the last one"


def test_no_model_is_sent_a_distance_and_no_sentence_says_what_it_does_to_a_side() -> None:
    assert {story.CALENDAR_TRIP_CODE, story.CALENDAR_CAME_CODE} <= story.CODE_ONLY and "calendar_notes" in views.CODE_BLOCKS
    assert "calendar_notes" in reading.PACKET_BLOCKS
    body = content({"trip": {"km": 5200, "neutral": True}, "came": {"km": 4192, "neutral": False, "days": 3.0, "competition": "X Cup"}},
                   {"trip": {"km": 1200, "neutral": True}})
    for lang in ("es", "en"):
        for rows in told(body, lang).values():
            for text in rows:
                assert not un.FORBIDDEN[lang].search(un.fold(text)), text
                assert not any(w in text.lower() for w in ("largo", "cansad", "tired", "long trip", "viaj", "travel")), text


@pytest.mark.parametrize("apart", [True, False])
def test_with_more_to_tell_the_trip_goes_after_the_next_match_and_the_line_ups(apart: bool) -> None:
    more = {"trip": {"km": 5200, "neutral": False}, "came": {"km": 4192, "neutral": False, "days": 3.0, "competition": "X Cup"},
            "run": {"home": False, "before": 3, "bounded": True},
            "next": {"days": 3.0, "competition": "Y Cup", "home": True, "opponent": "Z", "other": True, "round": None, "league": None, "season": None,
                     "type": "domestic_cup"}}
    given = inp(home=NAMES["home"], away=NAMES["away"], facts=tuple(story.calendar_facts(content(away=more))))
    rows = un.side_told(given)["away"]["es"] if apart else un.calendar_told(given)["es"]
    assert [x["refs"][0].rsplit(".", 1)[-1] for x in rows] == ["trip", "came", "next"], "three at most: the run is left out"
