"""IA-267 (second audit, C-04): stakes-v6 - the concrete places of a table and the title race. Pure, on the Bundesliga table PrediGol held on
4 Dec 2026 (production, read only) and on a CONMEBOL table."""

from __future__ import annotations

from typing import Any

from fbi.ai import context as ctx

UCL, UEL = "Champions League league stage", "Europa League league stage"
BUNDESLIGA = [  # rank, team id, points, description - the provider's words of 4 Dec 2026
    (1, 1, 24, UCL), (2, 2, 23, UCL), (3, 3, 23, UCL), (4, 4, 22, UCL), (5, 5, 22, UEL), (6, 6, 19, "Qualifying"), (7, 7, 16, None),
    (8, 8, 15, None), (9, 9, 14, None), (10, 10, 14, None), (11, 11, 13, None), (12, 12, 12, None), (13, 13, 11, None),
    (14, 14, 10, None), (15, 15, 8, None), (16, 16, 7, "Bundesliga (Relegation)"), (17, 17, 6, "Relegation - 2. Bundesliga"),
    (18, 18, 4, "Relegation - 2. Bundesliga")]
BAYERN, DORTMUND, BREMEN, PADERBORN = 2, 1, 6, 11


def table(rows: list[tuple[int, int, int, str | None]]) -> list[ctx.TableRow]:
    return [ctx.TableRow(team, rank, pts, 11, desc) for rank, team, pts, desc in rows]


def v6(team: int, rows: list[tuple[int, int, int, str | None]] = BUNDESLIGA, *, uefa: bool = True, remaining: int = 23) -> ctx.Stakes:
    st = ctx.stakes(table(rows), team, remaining, with_places=True, uefa=uefa)
    assert st is not None and st.places is not None
    return st


def test_bayern_second_one_point_behind_the_leader_fights_for_the_title_not_for_international_places() -> None:
    st = v6(BAYERN)
    assert st.pressure == "europe", "stakes-v5 is kept as it was"
    p = st.places
    assert p is not None and p.place == "ucl" and p.title_race and p.pressure == "title" and p.leader_gap == 1
    assert p.place_below == "uel" and st.gap_down == 1, "one point above the 5th, which is already the Europa League"


def test_the_leader_with_a_short_lead_is_in_the_title_race() -> None:
    p = v6(DORTMUND).places
    assert p is not None and p.title_race and p.lead == 1 and p.leader_gap == 0 and p.pressure == "title"


def test_an_unnamed_continental_place_is_continental_never_guessed_ia293() -> None:
    """IA-293: «Qualifying» was read as the Conference League in a UEFA table naming the other two; Ligue 1's 4th («Qualifying», 5 Dec
    2026) goes to the Champions League qualifiers. A place is named only when the provider names it."""
    st = v6(BREMEN)
    assert st.zone == "europe" and st.places is not None and st.places.place == "continental"
    assert st.places.pressure_place == "continental"
    outside = v6(BREMEN, uefa=False)
    assert outside.places is not None and outside.places.place == "continental"


def test_a_mid_table_team_reads_the_concrete_places_around_it() -> None:
    st = v6(PADERBORN)
    p = st.places
    assert p is not None and not p.title_race and p.place_above == "continental" and p.pressure == st.pressure


def test_late_in_the_season_a_distant_leader_is_no_title_race() -> None:
    p = v6(5, remaining=0).places
    assert p is not None and not p.title_race


def test_conmebol_places_are_named_from_the_providers_words() -> None:
    rows = [(1, 1, 60, "Copa Libertadores"), (2, 2, 58, "Copa Libertadores"), (3, 3, 50, "Copa Libertadores Qualification"),
            (4, 4, 49, "Copa Sudamericana"), (5, 5, 40, None), (6, 6, 20, "Relegation - Serie B")]
    assert v6(3, rows, uefa=False).places.place == "libertadores"  # type: ignore[union-attr]
    assert v6(4, rows, uefa=False).places.place == "sudamericana"  # type: ignore[union-attr]
    assert v6(6, rows, uefa=False).places.place == "relegation"  # type: ignore[union-attr]
    assert v6(2, rows, uefa=False).places.title_race  # type: ignore[union-attr]


def test_names_are_read_in_order_and_off_leaves_the_packet_as_it_was() -> None:
    assert ctx.named_place("AFC Champions League Elite") == "afc_cl" and ctx.named_place("UEFA Conference League Play-offs") == "uecl"
    assert ctx.named_place("Promotion - Championship") is None
    st = ctx.stakes(table(BUNDESLIGA), BAYERN, 23)
    assert st is not None and st.places is None and "places" not in st.as_json()
    assert ctx.places_mode({}) == "off" and ctx.places_mode({"FBI_CONTEXT_PLACES": "shadow"}) == "shadow"
    assert ctx.places_mode({"FBI_CONTEXT_PLACES": "ON"}) == "on" and ctx.places_mode({"FBI_CONTEXT_PLACES": "yes"}) == "off"
    assert v6(BAYERN).as_json()["places"]["rule"] == "stakes-v6"


def test_five_points_off_the_top_at_round_eleven_is_not_a_title_race() -> None:
    p = v6(BREMEN).places
    assert p is not None and not p.title_race and p.leader_gap == 5
    leverkusen = v6(5).places
    assert leverkusen is not None and leverkusen.title_race and leverkusen.place == "uel", "two points off the top is"


def _content(places: dict[str, Any] | None) -> dict[str, Any]:
    home: dict[str, Any] = {"rank": 2, "zone": "europe", "gap_down": 1, "zone_below": "europe", "pressure": "europe"}
    if places is not None:
        home["places"] = places
    return {"fixture": {"home": {"name": "Bayern München"}, "away": {"name": "SC Paderborn 07"}}, "stakes": {"home": home, "away": {}}}


PLACES: dict[str, Any] = {"rule": "stakes-v6", "place": "ucl", "place_above": None, "place_below": "uel", "leader_gap": 1, "lead": None, "title_race": True,
          "pressure": "title", "pressure_place": None}


def _facts(monkeypatch: Any, word: str, places: dict[str, Any] | None) -> dict[str, dict[str, Any]]:
    from fbi.api.services import reading

    monkeypatch.setenv("FBI_CONTEXT_PLACES", word)
    r = reading.Reading()
    reading.context(r, _content(places))
    return {f.code: f.params for f in r.sections["context"]}


def test_the_reading_reads_v6_only_when_on(monkeypatch: Any) -> None:
    on = _facts(monkeypatch, "on", PLACES)
    assert on["stakes_pressure"]["pressure"] == "title" and on["stakes_pressure"]["leader_gap"] == 1
    assert on["stakes_zone"]["place"] == "ucl" and on["stakes_gap_down"]["place"] == "uel"
    for word in ("off", "shadow"):
        same = _facts(monkeypatch, word, PLACES)
        assert same["stakes_pressure"] == {"side": "home", "team": "Bayern München", "pressure": "europe"}, word
        assert "place" not in same["stakes_zone"]


SAUDI = [  # the provider's words of 5 Dec 2026 (Saudi Professional League)
    (1, 1, 30, "Promotion - AFC Champions League (League phase)"), (2, 2, 28, "Promotion - AFC Champions League (League phase)"),
    (3, 3, 27, "Promotion - AFC Champions League (League phase)"), (4, 4, 25, "Promotion - AFC Champions League (League phase)"),
    (5, 5, 24, "Promotion - AFC Champions League (Qualification)"), (6, 6, 22, "Promotion - AFC Champions League 2"),
    (7, 7, 21, "Promotion - Gulf Club Champions League"), (8, 8, 20, None), (9, 9, 18, None), (10, 10, 17, None), (11, 11, 15, None),
    (12, 12, 14, None), (13, 13, 13, None), (14, 14, 12, None), (15, 15, 10, None), (16, 16, 8, "Relegation - Division 1"),
    (17, 17, 6, "Relegation - Division 1"), (18, 18, 4, "Relegation - Division 1")]


def test_outside_uefa_a_champions_league_is_the_confederations_own_and_a_regional_cup_is_only_continental_ia289() -> None:
    """IA-289 (C-04 audit, 5 Dec 2026): «Gulf Club Champions League» was read as the UEFA Champions League (``ucl``) for the 7th of the
    Saudi and Qatari leagues, and «AFC Champions League 2» as the AFC Champions League."""
    def at(team: int) -> ctx.Places:
        st = ctx.stakes(table(SAUDI), team, 20, with_places=True, uefa=False, confederation="AFC")
        assert st is not None and st.places is not None
        return st.places

    assert at(2).place == "afc_cl" and at(5).place == "afc_cl"
    assert at(6).place == "continental", "the AFC's second competition is not its Champions League"
    assert at(7).place == "continental" and at(8).place_above == "continental", "a regional cup, never «ucl»"
    assert ctx.named_place("Promotion - Champions League (League phase)", "CAF") == "caf_cl"
    assert ctx.named_place("Promotion - Europa League (League phase)", "AFC") == "continental"
    assert ctx.named_place("Promotion - Champions League (League phase)", "UEFA") == "ucl"
    assert ctx.named_place("Promotion - Champions League (League phase)") == "ucl", "an unknown confederation keeps the words"


CHAMP, RELEG = "Promotion - Premiership (Championship Group)", "Premiership (Relegation Group)"
SCOTLAND: list[tuple[int, int, int, str | None]] = [(r, r, 40 - 3 * r, CHAMP if r <= 6 else RELEG) for r in range(1, 13)]  # the provider's words of 5 Dec 2026
EREDIVISIE: list[tuple[int, int, int, str | None]] = [  # rank, team, points, description - 5 Dec 2026
    (1, 1, 35, "Promotion - Champions League (League phase)"), (2, 2, 30, "Promotion - Champions League (Qualification)"),
    (3, 3, 28, "Promotion - Europa League (Qualification)"), *[(r, r, 30 - r, "Promotion - Eredivisie (Conference League - Play Offs)")
                                                              for r in range(4, 8)],
    *[(r, r, 30 - r, None) for r in range(8, 16)], (16, 16, 12, "Eredivisie (Relegation)"),
    (17, 17, 10, "Relegation - Eerste Divisie"), (18, 18, 8, "Relegation - Eerste Divisie")]
CHAMPIONSHIP: list[tuple[int, int, int, str | None]] = [(1, 1, 40, "Promotion - Premier League"), (2, 2, 38, "Promotion - Premier League"),
                *[(r, r, 40 - r, "Promotion - Championship (Play Offs: Semi-finals)") for r in (3, 4)],
                *[(r, r, 40 - r, "Promotion - Championship (Play Offs: Quarter-finals)") for r in range(5, 9)],
                *[(r, r, 40 - r, None) for r in range(9, 22)], *[(r, r, 40 - r, "Relegation - League One") for r in (22, 23, 24)]]


def test_a_half_of_a_split_table_is_no_place_and_play_offs_are_not_the_place_they_lead_to_ia297() -> None:
    """IA-297 (C-04 review of the deployed stakes-v6, 5 Dec 2026): Scotland's 2nd-6th («Championship Group») were told a continental place
    and its 7th-12th («Relegation Group») relegation; the Eredivisie's and Portugal's 16th («Eredivisie (Relegation)») relegation instead of
    its play-off; the Championship's 3rd-8th a promotion place instead of the play-offs; the Eredivisie's 4th-7th the Conference League
    instead of the play-off for it."""
    leader, second, ninth = (v6(t, SCOTLAND, remaining=20) for t in (1, 2, 9))
    assert leader.places is not None and leader.places.place == "title", "the top of the championship group still leads the table"
    assert second.places is not None and second.places.place is None and second.places.pressure == "unknown"
    assert ninth.places is not None and ninth.places.place is None and ninth.places.pressure == "unknown"
    assert ninth.places.place_above is None and second.places.pressure_place is None
    assert ninth.zone is None and ninth.pressure == "unknown" and ninth.gap_down is None and ninth.gap_up is None, (
        "IA-299: stakes-v5, which the reading reads, no longer tells the 9th «en zona de descenso»")
    assert second.zone is None and second.pressure == "unknown" and second.zone_below is None
    assert leader.zone == "title" and leader.pressure == "title" and leader.gap_down is None, "no «20 points above the relegation zone»"
    ered = {t: v6(t, EREDIVISIE, remaining=20).places for t in (5, 16, 17)}
    assert ered[5] is not None and ered[5].place == "playoff"
    assert ered[16] is not None and ered[16].place == "relegation_playoff"
    assert ered[17] is not None and ered[17].place == "relegation", "«Relegation - Eerste Divisie» goes straight down"
    champ = {t: v6(t, CHAMPIONSHIP, uefa=False, remaining=20).places for t in (1, 4, 7)}
    assert champ[1] is not None and champ[1].place == "promotion"
    assert champ[4] is not None and champ[4].place == "playoff" and champ[7] is not None and champ[7].place == "playoff"
    assert ctx.split_group("Bundesliga (Championship Round)") and not ctx.split_group("Champions League (Qualifying Round)")
    assert not ctx.split_group("Promotion - Eredivisie (Conference League Group)")


def test_a_distance_to_a_zone_of_the_same_kind_is_not_told_unless_the_places_tell_them_apart_ia300(monkeypatch: Any) -> None:
    """IA-300: a team in a relegation play-off zone, five points above direct relegation, was told «en zona de descenso» and «a cinco
    puntos por encima de la zona de descenso» in one chronicle (readers, 4-5 Dec 2026). The distance to a zone of the same kind is told
    only when stakes-v6 names two different places."""
    off = _facts(monkeypatch, "off", PLACES)
    assert "stakes_gap_down" not in off and off["stakes_zone"]["zone"] == "europe", "Champions League above Europa League: v5 cannot tell"
    on = _facts(monkeypatch, "on", PLACES)
    assert on["stakes_gap_down"]["place"] == "uel" and on["stakes_gap_down"]["gap"] == 1, "v6 tells them apart"
    same = dict(PLACES, place="relegation", place_below="relegation")
    assert "stakes_gap_down" not in _facts(monkeypatch, "on", same), "two equal places are no difference"

    from fbi.api.services import reading

    monkeypatch.setenv("FBI_CONTEXT_PLACES", "off")
    r = reading.Reading()
    content = _content(None)
    content["stakes"]["home"] = {"rank": 13, "zone": "relegation", "gap_down": 5, "zone_below": "relegation", "gap_up": 2,
                                 "zone_above": None, "pressure": "relegation"}
    content["stakes"]["away"] = {"rank": 8, "zone": None, "gap_down": 4, "zone_below": "relegation", "pressure": "mid_table"}
    reading.context(r, content)
    facts = [(f.code, f.params.get("side")) for f in r.sections["context"]]
    assert ("stakes_gap_down", "home") not in facts and ("stakes_zone", "home") in facts
    assert ("stakes_gap_down", "away") in facts, "a team outside any zone keeps its distance to the relegation zone"


def test_each_sides_position_is_a_fact_of_the_story_and_a_side_that_has_not_played_has_no_table_ia352(monkeypatch: Any) -> None:
    """IA-352: only ``stakes_zone`` told a side's position, so most of a table - every side in no zone - had none among its facts, and
    a table whose zones the provider words in no way had no fact at all: the sentence the code writes of a side's table (IA-351) could
    tell its distances and not where it stands. The position is a fact of the STORY (``story.rank_facts``): the structured reading's
    facts are what they were - a new code or a new parameter there is the web's to show. And before a side's first match of its
    table, its row comes from no result: nothing of the table is told of it."""
    from fbi.api.services import reading, story
    from fbi.narrative import job

    def facts(content: dict[str, Any], word: str = "off") -> list[tuple[str, str, dict[str, Any]]]:
        monkeypatch.setenv("FBI_CONTEXT_PLACES", word)
        r = reading.Reading()
        reading.context(r, content)
        return [(f.code, str(f.params.get("side")), dict(f.params)) for f in r.sections["context"] if f.code.startswith("stakes_")]

    def ranks(content: dict[str, Any]) -> dict[str, Any]:
        told = story.rank_facts(content)
        assert all(f.code == story.RANK_CODE and f.section == f.params["side"] and f.ref == f"P:stakes.{f.section}.rank" for f in told)
        return {f.section: f.params["rank"] for f in told}

    content = _content(None)
    content["stakes"]["home"] = {"rank": 2, "zone": "europe", "gap_up": 3, "zone_above": "title", "gap_down": 20,
                                 "zone_below": "relegation", "pressure": "europe"}
    content["stakes"]["away"] = {"rank": 9, "zone": None, "gap_up": 6, "zone_above": "europe", "gap_down": 4, "zone_below": "relegation",
                                 "pressure": "relegation"}
    told = facts(content)
    assert [(code, side) for code, side, _ in told] == [  # IA-370: not the 2nd's margin over relegation, 20 points across the table
        ("stakes_zone", "home"), ("stakes_gap_up", "home"), ("stakes_pressure", "home"),
        ("stakes_gap_up", "away"), ("stakes_gap_down", "away"), ("stakes_pressure", "away")]
    assert told[3][2] == {"side": "away", "team": "SC Paderborn 07", "rank": 9, "gap": 6, "zone": "europe"}, (
        "the reading's facts are what they were, with the side's position on a distance since IA-390")
    assert all("rank" not in params for code, _, params in told if code == "stakes_pressure")
    assert all(params["rank"] == {"home": 2, "away": 9}[side] for code, side, params in told if code.startswith("stakes_gap"))
    assert ranks(content) == {"home": 2, "away": 9}
    assert story.rank_facts(content)[1].params == {"side": "away", "team": "SC Paderborn 07", "rank": 9}
    away = [story.Fact("P:stakes.away", "away", code, params) for code, side, params in told if side == "away"]
    assert job.side_table("SC Paderborn 07", [*away, *[f for f in story.rank_facts(content) if f.section == "away"]]) == (
        "SC Paderborn 07 es 9.º en la tabla, a 6 puntos de las plazas internacionales y con 4 puntos de margen sobre la zona de descenso.",
        "SC Paderborn 07 is 9th in the table, 6 points off the international places and 4 points clear of the relegation zone.",
        ["P:stakes.away.rank", "P:stakes.away"])
    # a table whose zones the provider words in no way (South Africa's league, 11-dic-2026): the position alone
    bare = _content(None)
    bare["stakes"] = {"home": {"rank": 3, "zone": None, "gap_up": None, "gap_down": None, "pressure": "unknown"},
                      "away": {"rank": 11, "zone": None, "gap_up": None, "gap_down": None, "pressure": "unknown"}}
    assert facts(bare) == [] and ranks(bare) == {"home": 3, "away": 11}
    assert job.side_table("Bayern München", story.rank_facts(bare)[:1]) == (
        "Bayern München es 3.º en la tabla.", "Bayern München is 3rd in the table.", ["P:stakes.home.rank"])
    # a packet without the position, or with one that is none, has no such fact; nor has a match with no table of its own
    for none in (None, 0, "x"):
        content["stakes"]["away"]["rank"] = none
        assert ranks(content) == {"home": 2}, none
    content["stakes"]["away"]["rank"] = 9
    assert ranks({**content, "stakes": {"home": None, "away": None}}) == {} and ranks({**content, "stakes": None}) == {}
    # the table before a side's first match of it: the 2nd of a table nobody has played in
    content["standings"] = {"home": {"rank": 2, "points": 0, "played": 0}, "away": {"rank": 9, "points": 12, "played": 8}}
    assert {side for _, side, _ in facts(content)} == {"away"}, "«es 2.º, en plazas internacionales» before the first match is not told"
    assert ranks(content) == {"away": 9}
    content["standings"]["home"]["played"] = 1
    assert {side for _, side, _ in facts(content)} == {"home", "away"} and ranks(content) == {"home": 2, "away": 9}
    content["standings"]["home"] = {"rank": 2, "points": 21, "played": 0}
    assert {side for _, side, _ in facts(content)} == {"home", "away"}, "a phase that starts with the points of the one before it has a table"
    assert ranks(content) == {"home": 2, "away": 9}
    content["standings"]["home"]["played"] = None
    assert {side for _, side, _ in facts(content)} == {"home", "away"}, "a packet that does not say how many: as before"
    # with the places of stakes-v6, the same: the position is the zone's own fact and the story's, and since IA-390 a parameter of
    # the side's distances too, never of its pressure
    content["stakes"]["home"]["places"] = dict(PLACES, place_above="title")
    on = facts(content, "on")
    assert {code: params.get("rank") for code, side, params in on if side == "home"} == {  # IA-370: no margin across the table
        "stakes_zone": 2, "stakes_gap_up": 2, "stakes_pressure": None}
    assert ranks(content) == {"home": 2, "away": 9}


def test_a_lower_part_of_a_split_league_is_told_no_position_that_may_be_the_parts_own_ia352(monkeypatch: Any) -> None:
    """IA-352: the provider files the parts of a league that has split both ways (its tables of 6 and 11-dic-2026). Ecuador's «Liga Pro:
    Relegation Group» keeps the league's positions (11 to 16) and its «Placement Group» too (7 to 10): they are told. Finland's
    «Relegration Group» counts its six sides from 1: «es 1.º en la tabla» would be told of the 7th of the league, and the reading's
    own zone fact said «5.º» of the 11th. A position within the number of the part's own sides is not told - by the story, nor by the
    reading's zone, which keeps its zone and its distances. The first part of a split league is its top; a competition's own name
    («Europa League», «Conference») is not a part's."""
    from fbi.api.services import reading, story
    from fbi.narrative import job

    def row(group: str, stage: str, teams: int | None) -> dict[str, Any]:
        return {"group": group, "stage": stage, "teams": teams, "played": 30, "points": 40}

    ecuador = row("Liga Pro: Relegation Group", "Relegation Group", 6)
    assert not reading.part_ranked_anew(ecuador, 11) and not reading.part_ranked_anew(ecuador, 16)
    assert reading.part_ranked_anew(ecuador, 1) and reading.part_ranked_anew(ecuador, 6)
    assert not reading.part_ranked_anew(row("Liga Pro: Placement Group", "Placement Group", 4), 7)
    finland = row("Relegration Group", "Relegation Group", 6)
    assert all(reading.part_ranked_anew(finland, k) for k in range(1, 7))
    assert reading.part_ranked_anew(row("Relegration Group", "", 6), 4), "the table's own name is enough, as the provider spells it"
    assert reading.part_ranked_anew(row("Jupiler Pro League: Europe Play-offs", "Europe Play-offs", 6), 2)
    assert reading.part_ranked_anew(row("Super League: Conference League Group", "Conference League Group", 4), 1)
    assert reading.part_ranked_anew(row("Superliga: Relegation Round", "Relegation Round", None), 9), "how many sides is not known: not told"
    assert reading.part_ranked_anew(row("Championship: Relegation Round", "Relegation Round", 5), 3), "a league that is called Championship"
    for part in (row("Super League , Qualifying Round", "Qualifying Round", 4), row("Serie A 2025, Qualifying Round", "Qualifying Round", 6),
                 row("Qualifying Round", "", 6)):  # lower parts of past seasons counted from 1 (read by the tables' structure, 12-dic-2026)
        assert reading.part_ranked_anew(part, 1), part
    for top in (row("Liga Pro: Championship Group", "Championship Group", 6), row("Bundesliga: Championship Round", "Championship Round", 6),
                row("Jupiler Pro League: Championship Play-offs", "Championship Play-offs", 6)):
        assert not reading.part_ranked_anew(top, 1), top
    for whole in (row("UEFA Europa League", "League Stage", 36), row("Conference League: League phase", "League Stage", 36),
                  row("UEFA Europa Conference League", "League Stage", 36), row("Conference", "Regular Season", 24),
                  row("Eastern Conference", "Regular Season", 15), row("MLS: Western Conference", "Regular Season", 15),
                  row("Premier Soccer League", "Regular Season", 16), row("Eerste Divisie: Regular season", "Regular Season", 20),
                  row("USL Championship #2", "Regular Season", 12), row("Primera Division: Clausura - Quadrangular", "Clausura", 4),
                  row("Group 1", "Regular Season", 18), {}):
        assert not reading.part_ranked_anew(whole, 5), whole
    # the story has no position there, and the reading's zone keeps its own to itself; the sentence tells nothing of that side
    content = _content(None)
    content["stakes"] = {
        "home": {"rank": 5, "zone": "relegation", "gap_up": None, "gap_down": 3, "zone_below": "relegation", "pressure": "relegation"},
        "away": {"rank": 2, "zone": None, "gap_up": None, "gap_down": 4, "zone_below": "relegation", "pressure": "relegation"}}
    content["standings"] = {"home": finland, "away": finland}
    assert story.rank_facts(content) == []
    monkeypatch.setenv("FBI_CONTEXT_PLACES", "off")
    r = reading.Reading()
    reading.context(r, content)
    told = {(f.code, f.params["side"]): dict(f.params) for f in r.sections["context"] if f.code.startswith("stakes_")}
    assert told[("stakes_zone", "home")] == {"side": "home", "team": "Bayern München", "rank": None, "zone": "relegation"}
    assert told[("stakes_gap_down", "away")]["gap"] == 4 and ("stakes_pressure", "away") in told, "the part's own zone and distances stand"
    zone = [story.Fact("P:stakes.home", "home", code, params) for (code, side), params in told.items() if side == "home"]
    assert job.side_table("Bayern München", zone) is None, "a zone with no position: nothing of that side's table"
    away = [story.Fact("P:stakes.away", "away", code, params) for (code, side), params in told.items() if side == "away"]
    assert job.side_table("SC Paderborn 07", away) == (
        "SC Paderborn 07 tiene 4 puntos de margen sobre la zona de descenso.",
        "SC Paderborn 07 is 4 points clear of the relegation zone.", ["P:stakes.away"])
    # … nor are the places each result would leave the two sides in: they are the part's own count too
    assert reading.part_ranked_anew is ctx.part_ranked_anew, "one rule, the packet's own reading of a table"
    side = {"points": 20, "rank_best": 1, "rank_worst": 2}
    content["scenarios"] = {"table": {"after": {result: {"home": side, "away": side} for result in ("home_win", "draw", "away_win")}}}
    r = reading.Reading()
    reading.context(r, content)
    assert not [f for f in r.sections["context"] if f.code == "table_after"], "«queda entre el 1.º y el 2.º» of the 7th and 8th of a league"
    # Ecuador's own positions are told, by both
    content["stakes"]["home"]["rank"], content["stakes"]["away"]["rank"] = 15, 12
    content["standings"] = {"home": ecuador, "away": ecuador}
    assert [(f.section, f.params["rank"]) for f in story.rank_facts(content)] == [("home", 15), ("away", 12)]
    r = reading.Reading()
    reading.context(r, content)
    assert next(f.params["rank"] for f in r.sections["context"] if f.code == "stakes_zone") == 15
    assert len([f for f in r.sections["context"] if f.code == "table_after"]) == 3, "a table that is whole, or keeps the league's positions"


GREECE: list[tuple[int, int, int, str | None]] = [  # the provider's words of 6 Dec 2026 (Super League 1)
    (1, 1, 40, "Promotion - Super League (Championship Group)"),
    *[(r, r, 40 - 2 * r, "Promotion - Super League (Championship Group)") for r in (2, 3, 4)],
    *[(r, r, 40 - 2 * r, "Promotion - Super League (Conference League Group)") for r in (5, 6, 7, 8)],
    *[(r, r, 40 - 2 * r, "Super League (Relegation Group)") for r in range(9, 15)]]


def test_the_own_leagues_group_for_a_place_abroad_is_a_play_off_not_the_place_ia302() -> None:
    """IA-302 (C-04 review after IA-297, 6 Dec 2026): Greece's 5th to 8th play a group of their own league for one Conference League
    place; v6 told the four of them «uecl». A competition abroad's own group stage («Promotion - Europa League (Group Stage)») keeps its
    place."""
    fifth = v6(5, GREECE, remaining=10).places
    assert fifth is not None and fifth.place == "playoff"
    assert ctx.place_of("Promotion - Europa League (Group Stage)", "europe", named_in_table=frozenset(), uefa=True) == "uel"
    assert ctx.place_of("Promotion - Copa Libertadores (Group Stage)", "europe", named_in_table=frozenset(), uefa=False,
                        confederation="CONMEBOL") == "libertadores"


EERSTE: list[tuple[int, int, int, str | None]] = [  # the provider's words of 6 Dec 2026 (Eerste Divisie, regular season)
    (1, 1, 40, "Promotion - Eredivisie"), (2, 2, 38, "Promotion - Eredivisie"),
    *[(r, r, 40 - 2 * r, "Promotion - Eredivisie (Promotion)") for r in range(3, 9)], *[(r, r, 40 - 2 * r, None) for r in range(9, 21)]]
SERIE_B: list[tuple[int, int, int, str | None]] = [  # Serie B, 6 Dec 2026
    (1, 1, 40, "Promotion - Serie A"), (2, 2, 38, "Promotion - Serie A"), *[(r, r, 40 - 2 * r, None) for r in range(3, 16)],
    (16, 16, 8, "Serie B (Play Out)"), (17, 17, 7, "Serie B (Play Out)"), *[(r, r, 26 - r, "Relegation") for r in (18, 19, 20)]]


def test_a_promotion_play_off_beside_a_straight_promotion_and_italys_play_out_ia303() -> None:
    """IA-303 (C-04 audit of 25 leagues, 6 Dec 2026): the Eerste Divisie's 3rd-8th («Promotion - Eredivisie (Promotion)», beside the
    straight «Promotion - Eredivisie» of the 1st and 2nd) play the promotion play-off and were told «promotion»; Serie B's 16th and 17th
    («Serie B (Play Out)») play the play-out and had no place."""
    third, first = v6(3, EERSTE, uefa=False, remaining=20).places, v6(1, EERSTE, uefa=False, remaining=20).places
    assert third is not None and third.place == "playoff" and first is not None and first.place == "promotion"
    sixteenth = v6(16, SERIE_B, uefa=False, remaining=20).places
    assert sixteenth is not None and sixteenth.place == "relegation_playoff"
    assert ctx.place_of("Promotion - Liga Portugal (Promotion)", "promotion", named_in_table=frozenset(), uefa=True) == "promotion", (
        "without a straight promotion beside it, «(Promotion)» is not read as a play-off")


DENMARK: list[tuple[int, int, int, str | None]] = [(r, r, 40 - 2 * r, "Play-offs" if r <= 6 else "Relegation Playoffs")
                                                   for r in range(1, 13)]  # the provider's words of 6 Dec 2026


def test_a_table_split_in_play_offs_and_relegation_playoffs_is_a_split_table_ia309() -> None:
    """IA-309 (readers' chronicles of 6 Dec 2026): «Aarhus (7th) y Randers (10th), ambos en zona de descenso», «Horsens, octavo, en zona de
    descenso» - Denmark's two halves read as a relegation zone. Only the leader keeps its title; the rest is not inferred."""
    leader, sixth, seventh, last = (v6(t, DENMARK, uefa=True, remaining=5) for t in (1, 6, 7, 12))
    assert leader.zone == "title" and leader.pressure == "title" and leader.places is not None and leader.places.place == "title"
    for st in (sixth, seventh, last):
        assert st.zone is None and st.pressure == "unknown" and st.gap_up is None and st.gap_down is None
        assert st.places is not None and st.places.place is None and st.places.pressure == "unknown"
    assert ctx.split_table(d for *_, d in DENMARK)
    assert not ctx.split_table(d for *_, d in EREDIVISIE), "teams without a zone: no split"
    serie_a = [(r, r, 40 - r, "Play-offs" if r == 6 else "Relegation" if r >= 18 else None) for r in range(1, 21)]
    assert not ctx.split_table(d for *_, d in serie_a), "Serie A's 6th «Play-offs» is a place, not a half"
    assert v6(6, serie_a).zone is not None, "not a split: Serie A's 6th keeps its zone"


LIGA2: list[tuple[int, int, int, str | None]] = [(1, 1, 30, "Promotion - Liga Portugal"), (2, 2, 28, "Promotion - Liga Portugal"),
                                                 (3, 3, 26, "Promotion - Liga Portugal (Promotion)"),
                                                 *[(r, r, 26 - r, None) for r in range(4, 16)], (16, 16, 8, "Liga Portugal 2 (Relegation)"),
                                                 (17, 17, 6, "Relegation - Liga 3"), (18, 18, 4, "Relegation - Liga 3")]


def test_a_reserve_side_is_never_told_a_promotion_ia312() -> None:
    """IA-312 (third v4 sample, 6-dic-2026): «Benfica B juega por el ascenso», «Sporting CP B (1.º) en zona de ascenso» - a reserve side
    cannot go up to its first team's league. The promotion zone, the distance to it and the fight for it are not told; relegation is."""
    assert [ctx.reserve_team(n) for n in ("Sporting CP B", "Celta de Vigo II", "Jong Ajax", "Jong PSV U21", "KAA Gent II", "Chelsea U21",
                                          "Willem II", "Benfica", "Club Brugge", None)] == [True] * 6 + [False] * 4
    first = ctx.without_promotion(v6(1, LIGA2, uefa=True, remaining=20))
    assert first.zone is None and first.pressure == "unknown" and first.zone_below is None and first.gap_down is None
    assert first.places is not None and first.places.place is None and first.places.pressure == "unknown"
    fourth = ctx.without_promotion(v6(4, LIGA2, uefa=True, remaining=20))
    assert fourth.zone_above is None and fourth.gap_up is None and fourth.pressure == "unknown"
    assert fourth.places is not None and fourth.places.place_above is None
    sixteenth = ctx.without_promotion(v6(16, LIGA2, uefa=True, remaining=20))
    assert sixteenth.zone == "relegation" and sixteenth.pressure == "relegation" and sixteenth.gap_down == 2, "relegation reads as any other"
    assert sixteenth.gap_up is None and sixteenth.zone_above is None, "no «18 points from the promotion zone» for a reserve side"
    assert sixteenth.places is not None and sixteenth.places.place == "relegation_playoff"


DENMARK_1D: list[tuple[int, int, int, str | None]] = [(r, r, 40 - 2 * r, "Promotion Play-offs" if r <= 6 else "Relegation Playoffs")
                                                      for r in range(1, 13)]  # Denmark's 1. Division, the provider's words of 6 Dec 2026
BELGIUM_2: list[tuple[int, int, int, str | None]] = [
    (1, 1, 30, "Promotion - Jupiler Pro League"), *[(r, r, 30 - r, "Promotion - Challenger Pro League (Promotion)") for r in range(2, 6)],
    *[(r, r, 30 - r, None) for r in range(6, 14)], (14, 14, 5, "Relegation"), (15, 15, 4, "Relegation")]


def test_the_places_the_audit_of_25_leagues_found_wrong_ia316() -> None:
    """IA-316 (C-04 audit with main's code, 6 Dec 2026). Denmark's 1. Division is split in «Promotion Play-offs» and «Relegation
    Playoffs»: v5 read the 7th-12th «en zona de descenso» and v6 «relegation_playoff», and nobody keeps a zone, not even the leader of a
    second division. Belgium's 2nd-5th («Promotion - Challenger Pro League (Promotion)» beside one straight promotion) were «promotion»:
    four teams cannot all go up straight - it is the play-off."""
    assert ctx.split_table(d for *_, d in DENMARK_1D)
    for t in (1, 6, 7, 12):
        st = v6(t, DENMARK_1D, uefa=True, remaining=5)
        assert st.zone is None and st.pressure == "unknown" and st.gap_up is None and st.gap_down is None, (t, st)
        assert st.places is not None and st.places.place is None
    assert v6(1, DENMARK, uefa=True, remaining=5).zone == "title", "the Superliga's leader keeps its title (IA-309)"
    first, second, fifth = (v6(t, BELGIUM_2, uefa=True, remaining=20).places for t in (1, 2, 5))
    assert first is not None and first.place == "promotion"
    assert second is not None and second.place == "playoff" and fifth is not None and fifth.place == "playoff"
    assert ctx.place_of("Promotion - Liga Portugal (Promotion)", "promotion", named_in_table=frozenset(), uefa=True) == "promotion", (
        "without a straight promotion beside it, «(Promotion)» is still not read as a play-off")
    nacional = [(1, 1, 40, "Promotion - Primera Nacional (Super final)"),
                *[(r, r, 40 - r, "Promotion - Primera Nacional (Promotion - Play Offs)") for r in range(2, 9)],
                *[(r, r, 30 - r, None) for r in range(9, 17)], (17, 17, 5, "Relegation"), (18, 18, 4, "Relegation")]
    winner = v6(1, nacional, uefa=False, remaining=6)
    assert winner.zone == "promotion" and winner.places is not None and winner.places.place == "playoff", (
        "Argentina's Primera Nacional: the group winner plays the «Super final», not a straight promotion")


def test_a_reserve_sides_promotion_place_goes_to_the_next_side_that_can_go_up_ia316() -> None:
    """IA-316: Liga Portugal 2 of 6 Dec 2026 - Sporting CP B 1st and Benfica B 4th cannot go up, so the 2nd and the 3rd go up straight and
    the 5th plays the play-off. A table already worded for its eligible sides (a gap where the reserve side is) reads as it is; relegation
    reads the rank."""
    reserves = frozenset({1, 4})
    rows = ctx.promotion_for_the_eligible(table(LIGA2), reserves)
    words = {r.rank: r.description for r in rows}
    assert words[1] is None and words[4] is None
    assert words[2] == words[3] == "Promotion - Liga Portugal" and words[5] == "Promotion - Liga Portugal (Promotion)"
    assert words[16] == "Liga Portugal 2 (Relegation)", "relegation reads the rank"

    def place(team: int) -> str | None:
        st = ctx.stakes(table(LIGA2), team, 20, with_places=True, uefa=True, ineligible=reserves)
        assert st is not None and st.places is not None
        return st.places.place

    assert [place(t) for t in (2, 3, 5, 6)] == ["promotion", "promotion", "playoff", None]
    assert place(3) != v6(3, LIGA2, uefa=True, remaining=20).places.place, "without the reserve sides it was the play-off"  # type: ignore[union-attr]
    worded = [(1, 1, 30, None), (2, 2, 28, "Promotion - Liga Portugal"), (3, 3, 26, "Promotion - Liga Portugal"),
              (4, 4, 25, "Promotion - Liga Portugal (Promotion)"), *[(r, r, 25 - r, None) for r in range(5, 19)]]
    assert ctx.promotion_for_the_eligible(table(worded), frozenset({1})) == table(worded), "already worded for the eligible sides"
    assert ctx.promotion_for_the_eligible(table(LIGA2), frozenset({9})) == table(LIGA2), "a reserve side far from the places moves nothing"

