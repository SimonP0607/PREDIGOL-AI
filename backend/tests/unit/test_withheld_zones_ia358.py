"""IA-358: A ZONE THE PROVIDER WORDS THAT THE COMPETITION DOES NOT HAVE THIS SEASON IS NOT TOLD.

The provider words the 13th of the Indian Super League 2026-27 «Relegation»; the league has no relegation battle this season (Diamond
Harbour FC, which did not take up its promoted place, is placed at the bottom by default). The readers' chronicles of 5 to 12-dic-2026
told «Inter Kashi es 13.º, en zona de descenso». The table below is the provider's own, read on 12-dic-2026: (rank, points, played, words).
"""

from __future__ import annotations

from fbi.ai import context as ctx

ISL: list[tuple[int, int, int, str | None]] = [
    (1, 19, 7, "Promotion - ISL (Play Offs: Semi-finals)"), (2, 19, 9, "Promotion - ISL (Play Offs: Semi-finals)"),
    (3, 15, 9, "Promotion - ISL (Play Offs: Quarter-finals)"), (4, 15, 9, "Promotion - ISL (Play Offs: Quarter-finals)"),
    (5, 14, 8, "Promotion - ISL (Play Offs: Quarter-finals)"), (6, 12, 7, "Promotion - ISL (Play Offs: Quarter-finals)"),
    (7, 11, 7, None), (8, 10, 8, None), (9, 7, 6, None), (10, 6, 8, None), (11, 2, 6, None), (12, 2, 7, None), (13, 2, 7, "Relegation")]


def table() -> list[ctx.TableRow]:
    return [ctx.TableRow(team_id=rank, rank=rank, points=points, played=played, description=words) for rank, points, played, words in ISL]


def read(rank: int, rows: list[ctx.TableRow]) -> ctx.Stakes:
    st = ctx.stakes(rows, rank, 17, with_places=True, uefa=False, confederation="AFC")
    assert st is not None and st.places is not None
    return st


def test_the_indian_super_leagues_relegation_this_season_is_withheld() -> None:
    kinds = ctx.WITHHELD_ZONES[(323, 2026)]
    assert kinds == frozenset({"relegation"}) and (323, 2025) not in ctx.WITHHELD_ZONES, "only the season the sources speak of"
    before, after = table(), ctx.without_zones(table(), kinds)
    assert read(13, before).zone == "relegation", "what the provider's words say"
    last = read(13, after)
    assert last.zone is None and last.pressure != "relegation" and last.places is not None and last.places.place is None
    for rank in (9, 11, 12):
        st = read(rank, after)
        assert st.zone_below is None and st.gap_down is None and st.pressure != "relegation", f"{rank}.º: no distance to a zone that is not"
        assert st.places is not None and st.places.place_below is None
    fifth = read(5, after)
    assert fifth.zone == "playoff" and fifth.pressure == "playoff", "the play-off places stay as they are"
    assert [r.description for r in after][:6] == [r.description for r in before][:6]


def test_without_zones_keeps_the_table_when_nothing_is_withheld() -> None:
    assert ctx.without_zones(table(), frozenset()) == table()
    assert [r.description for r in ctx.without_zones(table(), frozenset({"promotion"}))] == [r.description for r in table()], (
        "a kind the table does not have changes nothing")
