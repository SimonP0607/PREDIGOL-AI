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
