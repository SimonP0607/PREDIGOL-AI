"""IA-356: THE PARTS OF A LEAGUE THAT SPLITS ARE NO PLACES, AND BARE «PLAY-OFFS» ARE NO PHASE OF A LEAGUE THAT HAS NONE.

The readers' chronicles of 5 to 12-dic-2026 (stakes-v5, the facts the model writes from) told «Hradec Králové es 11.º en la tabla, dentro de
la zona de descenso» (the Czech Liga's 11th to 16th play a group for staying up: only the 16th goes down straight), «Kalamata es octavo, en
las plazas internacionales, con un punto de margen sobre la zona de descenso» (Greece's 5th to 8th play a group for one place at most, and
its 9th to 14th one for staying up), «Spartak Varna ocupa la séptima posición, en la zona de plazas internacionales» (Bulgaria, the same
words), «Pogoń Szczecin ... pelea por una plaza de playoff» and «Ferencvarosi TC ... juega por una plaza de playoff» (the Ekstraklasa plays
34 rounds and the NB I 33, nothing after them). The tables below are the provider's own, read on 12-dic-2026: (rank, points, played, words).
"""

from __future__ import annotations

from fbi.ai import context as ctx

Row = tuple[int, int, int, str | None]

CZECH: list[Row] = [
    (1, 43, 17, "Play-offs"), (2, 34, 17, "Play-offs"), (3, 33, 18, "Play-offs"), (4, 28, 17, "Play-offs"), (5, 27, 17, "Play-offs"),
    (6, 27, 17, "Play-offs"), (7, 27, 17, "Placement Matches"), (8, 26, 17, "Placement Matches"), (9, 26, 18, "Placement Matches"),
    (10, 25, 17, "Placement Matches"), (11, 21, 18, "Relegation Play-offs"), (12, 19, 18, "Relegation Play-offs"),
    (13, 17, 18, "Relegation Play-offs"), (14, 16, 18, "Relegation Play-offs"), (15, 13, 17, "Relegation Play-offs"),
    (16, 3, 17, "Relegation Play-offs")]
GREECE: list[Row] = [
    (1, 36, 13, "Promotion - Super League (Championship Group)"), (2, 29, 12, "Promotion - Super League (Championship Group)"),
    (3, 26, 11, "Promotion - Super League (Championship Group)"), (4, 25, 13, "Promotion - Super League (Championship Group)"),
    (5, 25, 14, "Promotion - Super League (Conference League Group)"), (6, 23, 13, "Promotion - Super League (Conference League Group)"),
    (7, 19, 14, "Promotion - Super League (Conference League Group)"), (8, 18, 13, "Promotion - Super League (Conference League Group)"),
    (9, 15, 14, "Super League (Relegation Group)"), (10, 13, 14, "Super League (Relegation Group)"), (11, 8, 13, "Super League (Relegation Group)"),
    (12, 7, 12, "Super League (Relegation Group)"), (13, 7, 13, "Super League (Relegation Group)"), (14, 1, 13, "Super League (Relegation Group)")]
BULGARIA: list[Row] = [
    (1, 39, 16, "Promotion - efbet League (Championship Group)"), (2, 38, 16, "Promotion - efbet League (Championship Group)"),
    (3, 36, 16, "Promotion - efbet League (Championship Group)"), (4, 30, 17, "Promotion - efbet League (Championship Group)"),
    (5, 27, 17, "Promotion - efbet League (Conference League Group)"), (6, 25, 17, "Promotion - efbet League (Conference League Group)"),
    (7, 17, 17, "Promotion - efbet League (Conference League Group)"), (8, 17, 17, "Promotion - efbet League (Conference League Group)"),
    (9, 17, 17, "efbet League (Relegation Group)"), (10, 16, 17, "efbet League (Relegation Group)"), (11, 15, 16, "efbet League (Relegation Group)"),
    (12, 14, 16, "efbet League (Relegation Group)"), (13, 13, 17, "efbet League (Relegation Group)"), (14, 12, 16, "efbet League (Relegation Group)")]
POLAND: list[Row] = [
    (1, 38, 18, "Qualifying"), (2, 36, 16, "Qualifying"), (3, 32, 18, "EL Qualification"), (4, 29, 17, "Play-offs"), (5, 28, 17, "Play-offs"),
    (6, 28, 17, None), (7, 27, 16, None), (8, 26, 17, None), (9, 25, 17, None), (10, 21, 18, None), (11, 21, 17, None), (12, 21, 18, None),
    (13, 21, 17, None), (14, 20, 18, None), (15, 18, 17, None), (16, 15, 18, "Relegation"), (17, 14, 18, "Relegation"), (18, 14, 18, "Relegation")]
HUNGARY: list[Row] = [
    (1, 32, 16, "Play-offs"), (2, 31, 17, "Play-offs"), (3, 29, 16, "Play-offs"), (4, 26, 17, None), (5, 25, 16, None), (6, 24, 17, None),
    (7, 24, 17, None), (8, 17, 16, None), (9, 16, 17, None), (10, 16, 16, None), (11, 15, 16, "Relegation"), (12, 15, 17, "Relegation")]
ECUADOR: list[Row] = [  # the regular season, over
    *[(r, p, 30, "Promotion - Liga Pro (Championship Group)") for r, p in ((1, 74), (2, 51), (3, 51), (4, 50), (5, 46), (6, 44))],
    *[(r, p, 30, "Promotion - Liga Pro (Placement Group)") for r, p in ((7, 41), (8, 39), (9, 39), (10, 39))],
    *[(r, p, 30, "Liga Pro (Relegation Group)") for r, p in ((11, 38), (12, 36), (13, 33), (14, 32), (15, 28), (16, 21))]]
DENMARK: list[Row] = [(r, 40 - 2 * r, 22, "Play-offs" if r <= 6 else "Relegation Playoffs") for r in range(1, 13)]


def table(rows: list[Row]) -> list[ctx.TableRow]:
    return [ctx.TableRow(team_id=rank, rank=rank, points=points, played=played, description=words) for rank, points, played, words in rows]


def read(rank: int, rows: list[Row], *, remaining: int = 12, uefa: bool = True) -> ctx.Stakes:
    st = ctx.stakes(table(rows), rank, remaining, with_places=True, uefa=uefa)
    assert st is not None and st.places is not None
    return st


def zones_of(rows: list[Row]) -> ctx.TableZones:
    return ctx.table_zones(words for *_, words in rows)


def test_the_czech_liga_that_splits_in_three_is_read_as_a_split_table() -> None:
    assert ctx.split_table(words for *_, words in CZECH) and zones_of(CZECH).split
    for rank in (11, 12, 13, 14, 15, 16):
        st = read(rank, CZECH)
        assert st.zone is None and st.pressure == "unknown", f"{rank}.º: «dentro de la zona de descenso» was told of the 11th"
        assert st.gap_up is None and st.gap_down is None and st.zone_above is None and st.zone_below is None
        assert st.places is not None and st.places.place is None, "nor «puestos de playoff de permanencia» of the 11th to 13th"
    jablonec = read(7, CZECH)
    assert jablonec.zone is None and jablonec.gap_down is None, "no «seis puntos de margen sobre la zona de descenso» (the 11th's group)"
    assert jablonec.pressure == "unknown"
    leader = read(1, CZECH)
    assert leader.zone == "title" and leader.pressure == "title", "the leader keeps its title, as in Denmark's split"


def test_a_table_that_splits_in_three_must_still_be_whole_and_have_one_middle_part() -> None:
    words = [w for *_, w in CZECH]
    assert not ctx.split_table(words[:8] + [None] * 8), "teams without a zone: no split"
    assert not ctx.split_table(words[:6] + ["Placement Matches"] * 2 + ["Placement Group"] * 2 + words[10:]), "two middle parts"
    assert not ctx.split_table(words[:6] + ["Conference League"] * 4 + words[10:]), "a place, not a part between the halves"
    assert not ctx.split_table(["Play-offs"] * 6 + ["Placement Matches"] * 10), "no lower half"
    assert ctx.split_table(w for *_, w in DENMARK), "two halves, as before (IA-309)"


def test_greece_and_bulgarias_group_for_a_place_abroad_is_a_part_of_their_split() -> None:
    for rows, ranks in ((GREECE, (5, 6, 7, 8)), (BULGARIA, (5, 6, 7, 8))):
        for rank in ranks:
            st = read(rank, rows)
            assert st.zone is None and st.pressure != "europe", f"{rank}.º: «en las plazas internacionales» was told of the 5th to 8th"
            assert st.gap_down is None and st.zone_below is None, "the 9th's zone is the group for staying up, not the places that go down"
            assert st.gap_up is None and st.zone_above is None
            assert st.places is not None and st.places.place == "playoff", "stakes-v6 keeps the play-off for the place (IA-302)"
            assert st.places.place_below is None and st.places.place_above is None
    assert ctx.abroad_group("Promotion - Super League (Conference League Group)")
    assert ctx.abroad_group("Promotion - Eredivisie (Conference League - Play Offs)")
    assert not ctx.abroad_group("Promotion - Conference League (Qualification)"), "the competition abroad itself is a place"
    assert not ctx.abroad_group("Promotion - Super League (Championship Group)")
    assert not ctx.split_part("Promotion - Eredivisie (Conference League - Play Offs)", splits=False), "the Eredivisie does not split"


def test_the_eredivisies_play_offs_for_a_place_abroad_read_as_before_where_the_league_does_not_split() -> None:
    rows: list[Row] = [(1, 40, 15, "Promotion - Champions League (League phase)"), (2, 38, 15, "Promotion - Champions League (Qualification)"),
                       (3, 36, 15, "Promotion - Europa League (Qualification)"),
                       *[(r, 40 - 2 * r, 15, "Promotion - Eredivisie (Conference League - Play Offs)") for r in range(4, 8)],
                       *[(r, 40 - 2 * r, 15, None) for r in range(8, 16)], (16, 8, 15, "Eredivisie (Relegation)"),
                       (17, 6, 15, "Relegation - Eerste Divisie"), (18, 4, 15, "Relegation - Eerste Divisie")]
    sixth = read(6, rows)
    assert sixth.zone == "europe" and sixth.places is not None and sixth.places.place == "playoff"
    eighth = read(8, rows)
    assert eighth.zone_above == "europe" and eighth.gap_up == 2


def test_the_middle_and_lower_parts_of_ecuadors_regular_season_are_parts() -> None:
    for rank in (7, 8, 10, 11, 16):
        st = read(rank, ECUADOR, remaining=0)
        assert st.zone is None and st.gap_up is None and st.gap_down is None, f"{rank}.º"
    assert ctx.split_group("Promotion - Liga Pro (Placement Group)") and ctx.split_group("Placement Matches")


def test_bare_play_offs_in_a_league_that_sends_teams_down_and_does_not_split_say_nothing() -> None:
    poland, hungary = zones_of(POLAND), zones_of(HUNGARY)
    assert ctx.zone_kind("Play-offs", 4, table=poland) == "other" and ctx.zone_kind("Play-offs", 1, table=hungary) == "other"
    for rows, rank in ((POLAND, 4), (POLAND, 5), (POLAND, 6), (POLAND, 7), (POLAND, 9), (HUNGARY, 1), (HUNGARY, 3), (HUNGARY, 5)):
        st = read(rank, rows, uefa=True)
        assert st.pressure != "playoff" and st.zone != "playoff", f"{rank}.º: «pelea por una plaza de playoff» was told"
        assert st.places is not None and st.places.place != "playoff" and st.places.pressure != "playoff"
    assert read(16, POLAND).zone == "relegation" and read(13, POLAND).zone_below == "relegation", "the relegation zone is told as before"
    assert read(13, POLAND).gap_down == 6


def test_bare_play_offs_still_are_a_phase_where_they_are_one() -> None:
    denmark = zones_of(DENMARK)
    assert ctx.zone_kind("Play-offs", 1, table=denmark) == "playoff", "Denmark splits: its halves are read as halves (IA-309)"
    cup = ctx.table_zones(["Play Offs"] * 16 + [None] * 8)
    assert ctx.zone_kind("Play Offs", 9, table=cup) == "playoff", "a table that sends nobody down: its own knock-out round"
    second = ctx.table_zones(["Promotion"] * 2 + ["Play-offs"] * 4 + [None] * 10 + ["Relegation"] * 2)
    assert ctx.zone_kind("Play-offs", 3, table=second) == "promotion", "a table that sends teams up: its promotion play-offs"
    serie_a = ctx.table_zones(["Champions League league stage"] * 4 + ["Europa League league stage", "Play-offs"] + [None] * 11
                              + ["Relegation"] * 3)
    assert ctx.zone_kind("Play-offs", 6, table=serie_a) == "europe", "a first division's 6th: a place abroad, as before"
    assert ctx.zone_kind("Play Offs: Quarter-finals", 1, table=ctx.table_zones(["Play Offs: Quarter-finals"] * 2 + [None, "Relegation"])) \
        == "playoff", "a round named is a phase"


def test_a_side_next_to_a_part_of_a_split_league_is_at_no_distance_from_a_zone_there() -> None:
    rows: list[Row] = [*[(r, 40 - 2 * r, 20, "Promotion - Premiership (Championship Group)") for r in range(1, 7)],
                       (7, 25, 20, None), (8, 24, 20, None),
                       *[(r, 40 - 2 * r, 20, "Premiership (Relegation Group)") for r in range(9, 15)]]
    seventh = read(7, rows)
    assert seventh.gap_down is None and seventh.zone_below is None and seventh.pressure != "relegation", (
        "no «X puntos de margen sobre la zona de descenso»: the 9th's zone is a group, not the places that go down")
    assert seventh.gap_up is None and seventh.zone_above is None
    assert seventh.places is not None and seventh.places.place_below is None
