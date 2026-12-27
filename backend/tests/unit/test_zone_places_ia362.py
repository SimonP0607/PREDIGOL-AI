"""IA-362: A ZONE THE PROVIDER WORDS ON MORE PLACES THAN THE REGULATIONS GIVE KEEPS ONLY ITS OWN PLACES.

The provider words the 14th, 15th and 16th of the 2. Liga of Austria 2026-27 «Relegation». From 2026-27 the league sends two sides down
(the four Regionalligen play two ties for two places). In the window of FBI_CONTEXT_PLACES of 13-dic-2026 a readers' chronicle told
«SKN ST. Polten es 13.º en la tabla, con 3 puntos de margen sobre los puestos de descenso directo»: the margin to the 15th was 7. The
table below is the provider's own, read on 13-dic-2026 (its snapshot of 12-dic 18:10 CET): (rank, points, played, words).
"""

from __future__ import annotations

from fbi.ai import context as ctx

LIGA2: list[tuple[int, int, int, str | None]] = [
    (1, 40, 16, "Promotion - Bundesliga"), (2, 38, 16, None), (3, 27, 16, None), (4, 25, 16, None), (5, 24, 16, None), (6, 24, 16, None),
    (7, 24, 16, None), (8, 23, 16, None), (9, 22, 16, None), (10, 21, 16, None), (11, 19, 16, None), (12, 19, 16, None),
    (13, 18, 15, None), (14, 15, 16, "Relegation"), (15, 11, 16, "Relegation"), (16, 8, 15, "Relegation")]


def table() -> list[ctx.TableRow]:
    return [ctx.TableRow(team_id=rank, rank=rank, points=points, played=played, description=words) for rank, points, played, words in LIGA2]


def read(rank: int, rows: list[ctx.TableRow]) -> ctx.Stakes:
    st = ctx.stakes(rows, rank, 14, with_places=True, uefa=True, confederation="UEFA")
    assert st is not None and st.places is not None
    return st


def test_the_austrian_second_league_sends_two_down_this_season() -> None:
    places = ctx.ZONE_PLACES[(219, 2026)]
    assert places == {"relegation": 2} and (219, 2025) not in ctx.ZONE_PLACES, "only the season the sources speak of"
    before, after = table(), ctx.with_zone_places(table(), places)
    assert [r.description for r in after][13:] == [None, "Relegation", "Relegation"], "the two last keep their words, the 14th none"
    assert [r.description for r in after][:13] == [r.description for r in before][:13], "nothing else moves"
    assert read(13, before).gap_down == 3, "what the provider's words said: 3 points over the 14th"
    st = read(13, after)
    assert st.zone_below == "relegation" and st.gap_down == 7, "the margin is to the 15th: 18 - 11"
    fourteenth = read(14, after)
    assert fourteenth.zone is None and fourteenth.places is not None and fourteenth.places.place is None, "the 14th is in no zone"
    assert fourteenth.zone_below == "relegation" and fourteenth.gap_down == 4
    assert read(15, after).zone == "relegation" and read(16, after).zone == "relegation"
    assert read(1, after).zone == read(1, before).zone, "the promotion words stay"


def test_a_zone_worded_on_as_many_places_or_fewer_reads_as_it_is() -> None:
    assert ctx.with_zone_places(table(), {}) == table()
    assert ctx.with_zone_places(table(), {"relegation": 3}) == table(), "as many places as the provider words: nothing changes"
    assert ctx.with_zone_places(table(), {"relegation": 4}) == table(), "a place is never added"
    assert ctx.with_zone_places(table(), {"promotion": 1}) == table()
    up = [ctx.TableRow(team_id=r, rank=r, points=30 - r, played=10, description="Promotion - Bundesliga" if r <= 3 else None)
          for r in range(1, 9)]
    assert [r.description for r in ctx.with_zone_places(up, {"promotion": 2})][:3] == ["Promotion - Bundesliga"] * 2 + [None], (
        "promotion counts from the top")


# IA-363: the review of the zones of every league with matches in the five days of the measurement of 13-dic-2026. The tables are the
# provider's own of that day: (rank, points, played, words).
EERSTE: list[tuple[int, int, int, str | None]] = [
    (1, 48, 19, "Promotion - Eredivisie"), (2, 37, 19, "Promotion - Eredivisie"), (3, 34, 19, "Promotion - Eredivisie (Promotion)"),
    (4, 32, 19, "Promotion - Eredivisie (Promotion)"), (5, 31, 19, "Promotion - Eredivisie (Promotion)"),
    (6, 29, 19, "Promotion - Eredivisie (Promotion)"), (7, 28, 18, "Promotion - Eredivisie (Promotion)"),
    (8, 27, 19, "Promotion - Eredivisie (Promotion)"), (9, 27, 19, None), (10, 26, 19, None), (11, 26, 19, None), (12, 25, 18, None),
    (13, 23, 19, None), (14, 23, 19, None), (15, 23, 19, None), (16, 21, 19, None), (17, 20, 18, None), (18, 18, 18, None),
    (19, 18, 19, None), (20, 17, 19, None)]
"""Jong Ajax 8th, Jong AZ 13th, Jong PSV 14th, Jong Utrecht 20th: sides that cannot go up."""
HNL: list[tuple[int, int, int, str | None]] = [
    (1, 37, 16, "Promotion - Champions League (Qualification)"), (2, 35, 15, "Promotion - Europa League (Qualification)"),
    (3, 23, 16, "Promotion - Conference League (Qualification)"), (4, 23, 16, "Promotion - Conference League (Qualification)"),
    (5, 22, 16, None), (6, 22, 16, None), (7, 19, 16, None), (8, 19, 16, None), (9, 15, 16, None), (10, 11, 17, "Relegation - Prva NL")]
J1: list[tuple[int, int, int, str | None]] = [
    (1, 41, 18, "Promotion - AFC Champions League (League phase)"), (2, 37, 18, "Promotion - AFC Champions League (League phase)"),
    (3, 37, 17, "Promotion - AFC Champions League (League phase)"), (4, 33, 18, None), (5, 32, 18, None), (6, 31, 19, None),
    (7, 28, 18, None), (8, 25, 17, None), (9, 25, 18, None), (10, 24, 18, None), (11, 22, 17, None), (12, 22, 18, None),
    (13, 22, 19, None), (14, 19, 18, None), (15, 19, 18, None), (16, 19, 18, None), (17, 19, 19, None),
    (18, 18, 19, "Relegation - J2 League"), (19, 15, 19, "Relegation - J2 League"), (20, 8, 18, "Relegation - J2 League")]
EGYPT2: list[tuple[int, int, int, str | None]] = [
    (1, 33, 16, "Promotion - Premier League"), (2, 30, 16, "Promotion - Premier League"), (3, 30, 16, "Promotion - Premier League"),
    (4, 29, 16, None), (5, 28, 15, None), (6, 26, 16, None), (7, 25, 15, None), (8, 24, 16, None), (9, 24, 15, None),
    (10, 24, 16, None), (11, 21, 16, None), (12, 19, 16, None), (13, 18, 16, None), (14, 17, 16, None), (15, 16, 16, None),
    (16, 16, 16, None), (17, 15, 16, None), (18, 14, 15, "Relegation"), (19, 8, 16, "Relegation"), (20, 8, 16, "Relegation")]


def rows_of(rows: list[tuple[int, int, int, str | None]]) -> list[ctx.TableRow]:
    return [ctx.TableRow(team_id=rank, rank=rank, points=points, played=played, description=words) for rank, points, played, words in rows]


def test_the_eerste_divisie_keeps_its_two_straight_places_and_no_play_off_places_ia363() -> None:
    places = ctx.ZONE_PLACES[(89, 2026)]
    assert places == {"promotion": 2}
    jong = frozenset({8, 13, 14, 20})
    before, after = rows_of(EERSTE), ctx.with_zone_places(rows_of(EERSTE), places)
    assert [r.description for r in after][:9] == ["Promotion - Eredivisie"] * 2 + [None] * 7, "the 3rd to the 8th: no play-off place"
    seventh_before = ctx.stakes(before, 7, 19, with_places=True, uefa=True, confederation="UEFA", ineligible=jong)
    assert seventh_before is not None and seventh_before.places is not None and seventh_before.places.place == "playoff", (
        "what the provider's words said: Emmen, 7th, «en puestos de playoff de ascenso»")
    seventh = ctx.stakes(after, 7, 19, with_places=True, uefa=True, confederation="UEFA", ineligible=jong)
    assert seventh is not None and seventh.zone is None and seventh.zone_above == "promotion" and seventh.gap_up == 9, (
        "in no zone, 9 points off the straight places (37 - 28)")
    assert seventh.places is not None and seventh.places.place_above == "promotion"
    second = ctx.stakes(after, 2, 19, with_places=True, uefa=True, confederation="UEFA", ineligible=jong)
    assert second is not None and second.zone == "promotion" and second.places is not None and second.places.place == "promotion"
    reserve_second = ctx.stakes(after, 3, 19, with_places=True, uefa=True, confederation="UEFA", ineligible=jong | {2})
    assert reserve_second is not None and reserve_second.zone == "promotion", "a reserve side 2nd: its straight place goes to the 3rd"


def test_zones_whose_places_are_not_the_providers_are_not_told_ia363() -> None:
    assert ctx.WITHHELD_ZONES[(323, 2026)] == frozenset({"relegation"}), "IA-358 stays"
    europe = {(242, 2026)}  # IA-499: Croatia, Japan, the Saudi league, the UAE, Qatar and Thailand are told by their rulebooks
    relegation = {(887, 2026), (100, 2026)}  # IA-487: the J3. IA-497: the regulations of the UAE's Division 1 and of Ukraine confirmed theirs
    new = {(588, 2026), (699, 2026), (322, 2026), (387, 2026), (492, 2026), (589, 2026),  # IA-605: of the first batch of the prediction markets
           (327, 2026)}  # IA-607: Georgia, while the appeal of its champion is open
    assert {k for k, v in ctx.WITHHELD_ZONES.items() if v == frozenset({"europe"})} - new == europe
    assert {k for k, v in ctx.WITHHELD_ZONES.items() if v == frozenset({"relegation"})} - new == relegation | {(323, 2026)}
    assert all(season in (2026, 2027) for _, season in ctx.WITHHELD_ZONES), "only the seasons the sources speak of"
    # Croatia: the 2nd is the cup winner's Europa League place only if the champion wins the cup; the 4th no place at all
    hnl = ctx.without_zones(rows_of(HNL), frozenset({"europe"}))
    assert [r.description is not None for r in hnl] == [True, False, False, False, False, False, False, False, False, True], (
        "the leader's words (the title) and the relegation stay")
    hajduk = ctx.stakes(hnl, 2, 20, with_places=True, uefa=True, confederation="UEFA")
    assert hajduk is not None and hajduk.zone is None and hajduk.zone_above == "title" and hajduk.gap_up == 2, "2 points off the leader"
    osijek = ctx.stakes(hnl, 4, 20, with_places=True, uefa=True, confederation="UEFA")
    assert osijek is not None and osijek.zone is None and osijek.places is not None and osijek.places.place is None
    # Japan: the 4th and the 5th go to the ACL Elite's preliminary stage too; no distance to the three the provider words
    j1 = ctx.without_zones(rows_of(J1), frozenset({"europe"}))
    eighth = ctx.stakes(j1, 8, 18, with_places=True, confederation="AFC")
    assert eighth is not None and eighth.zone_above == "title" and eighth.places is not None and eighth.places.place_above == "title"
    said = ctx.stakes(rows_of(J1), 8, 18, with_places=True, confederation="AFC")
    assert said is not None and said.zone_above == "europe", "what the words said"
    # Egypt: four go down, the provider words three - a place is never added, so nothing of relegation is told
    egypt = ctx.without_zones(rows_of(EGYPT2), ctx.WITHHELD_ZONES[(887, 2026)])
    sixteenth = ctx.stakes(egypt, 16, 22, with_places=True, confederation="CAF")
    assert sixteenth is not None and sixteenth.zone_below is None and sixteenth.gap_down is None
    assert [r.description for r in egypt][:3] == ["Promotion - Premier League"] * 3, "the three promotion places are right and stay"


def test_the_places_of_a_zone_are_counted_by_rank_whatever_the_order_of_the_rows_ia362() -> None:
    """The packet reads a table's rows in the order the database gives them. The merged code of 13-dic-2026 counted the places of a zone
    in that order: the measurement kept the Eerste Divisie's play-off words on its 4th and took its two straight places away («Emmen es
    7.º en la tabla, a 4 puntos de los puestos de playoff de ascenso»)."""
    import random

    shuffled_ee, shuffled_at = rows_of(EERSTE), table()
    for seed in range(20):
        random.Random(seed).shuffle(shuffled_ee)
        random.Random(seed).shuffle(shuffled_at)
        ee = ctx.with_zone_places(shuffled_ee, ctx.ZONE_PLACES[(89, 2026)])
        assert [r.rank for r in ee] == [r.rank for r in shuffled_ee], "the rows keep their order"
        assert {r.rank for r in ee if r.description} == {1, 2}, seed
        at = ctx.with_zone_places(shuffled_at, ctx.ZONE_PLACES[(219, 2026)])
        assert {r.rank for r in at if r.description == "Relegation"} == {15, 16}, seed
        assert {r.rank for r in at if r.description} == {1, 15, 16}, seed
        seventh = ctx.stakes(ee, 7, 19, with_places=True, uefa=True, confederation="UEFA", ineligible=frozenset({8, 13, 14, 20}))
        assert seventh is not None and seventh.zone_above == "promotion" and seventh.gap_up == 9, seed
        assert seventh.places is not None and seventh.places.place_above == "promotion", seed
        thirteenth = ctx.stakes(at, 13, 14, with_places=True, uefa=True, confederation="UEFA")
        assert thirteenth is not None and thirteenth.gap_down == 7, seed
