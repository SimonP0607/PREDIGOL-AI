"""IA-351: THE TABLE OF A MATCH IS WRITTEN BY THE CODE. One sentence a side - its position, its zone or the exact place of stakes-v6,
the points to the zone next to it, the leader's lead - from the story's own facts (``job.side_table``), at the end of the lead of the
readers' chronicle and of the basic one; their model is not sent those facts, and a sentence of its own that cites them or tells the
table is refused. Pure: no database, no model.

The ninth places LAB (11-dic-2026, 30 matches, every table sentence read by hand) had 7 chronicles of 30 with a table statement that
was false or that no fact gives, after eleven batches of checks. The sentences below are the ones the code writes for the shapes of
table facts production held those days (``tests/fixtures/chronicle_corpus/table_told_ia351.json``: the LABs of 8 to 11-dic-2026 with
stakes-v6 and the stories of the basic replay with stakes-v5), each read by hand against its facts."""

from __future__ import annotations

import copy
import hashlib
import json
import random
from pathlib import Path
from typing import Any

from fbi.ai import context
from fbi.ai.context import PLACE_CODES
from fbi.api.services import story
from fbi.narrative import job as un
from fbi.narrative import v4

from .test_user_narrative import (
    BY_MODEL,
    FACTS,
    LIV,
    F,
    S,
    good,
    good_by_model,
    inp,
    news,
    tie,
    verdict,
)

FIXTURE = Path(__file__).parents[1] / "fixtures" / "chronicle_corpus" / "table_told_ia351.json"
T = "Nacional"


def table(side: str = "home", team: str = T, *, z: tuple[Any, ...] | None = None, u: tuple[Any, ...] | None = None,
          d: tuple[Any, ...] | None = None, p: dict[str, Any] | None = None, rank: int | None = None) -> list[story.Fact]:
    """The facts of the table of one side: ``z`` (rank, zone[, place]), ``u`` and ``d`` (gap, zone[, place]), ``p`` the pressure's params;
    ``rank`` (IA-352) the story's own fact of the side's position (``story.rank_facts``: every side of a table that is read has one)."""
    ref = f"P:stakes.{side}"

    def of(code: str, x: tuple[Any, ...], first: str) -> story.Fact:
        return F(ref, side, code, side=side, team=team, **{first: x[0], "zone": x[1], **({"place": x[2]} if len(x) > 2 else {})})

    out = [of("stakes_zone", z, "rank")] if z is not None else []
    out += [of("stakes_gap_up", u, "gap")] if u is not None else []
    out += [of("stakes_gap_down", d, "gap")] if d is not None else []
    out += [F(ref, side, "stakes_pressure", side=side, team=team, **p)] if p is not None else []
    return out + ([F(f"{ref}.rank", side, story.RANK_CODE, side=side, team=team, rank=rank)] if rank is not None else [])


def said(**kw: Any) -> tuple[str, str] | None:
    told = un.side_table(T, table(**kw))
    return None if told is None else (told[0], told[1])


def es(**kw: Any) -> str | None:
    told = said(**kw)
    return None if told is None else told[0]


def test_the_real_shapes_of_table_facts_are_told_in_these_words() -> None:
    rows = json.loads(FIXTURE.read_text())
    assert len(rows) > 100 and {r["rule"] for r in rows} == {"stakes-v5", "stakes-v6"}
    for r in rows:
        facts = [F("P:stakes.home", "home", f["code"], side="home", team=r["team"], **{k: v for k, v in f.items() if k != "code"})
                 for f in r["facts"]]
        told = un.side_table(r["team"], facts)
        assert (None if told is None else told[0]) == r["es"], (r["competition"], r["facts"])
        assert (None if told is None else told[1]) == r["en"], (r["competition"], r["facts"])
        assert told is None or told[2] == ["P:stakes.home"]


def test_position_zone_and_the_exact_place() -> None:
    assert said(z=(17, "relegation")) == (f"{T} es 17.º, en zona de descenso.", f"{T} is 17th, in the relegation zone.")
    assert said(z=(3, "promotion")) == (f"{T} es 3.º, en zona de ascenso.", f"{T} is 3rd, in the promotion zone.")
    assert said(z=(4, "europe")) == (f"{T} es 4.º, en plazas internacionales.", f"{T} is 4th, in the international places.")
    assert said(z=(1, "title")) == (f"{T} es líder de la tabla.", f"{T} leads the table.")
    # stakes-v6: what the place is, as the checks of IA-323 to IA-329 read it
    assert es(z=(18, "relegation", "relegation")) == f"{T} es 18.º, en puestos de descenso directo."
    assert es(z=(16, "relegation", "relegation_playoff")) == f"{T} es 16.º, en puestos de playoff de permanencia."
    assert es(z=(2, "promotion", "promotion")) == f"{T} es 2.º, en puestos de ascenso directo."
    assert es(z=(5, "promotion", "playoff")) == f"{T} es 5.º, en puestos de playoff de ascenso."
    assert es(z=(4, "europe", "ucl")) == f"{T} es 4.º, en puestos de Champions League."
    assert es(z=(6, "europe", "continental")) == f"{T} es 6.º, en plazas internacionales."
    assert said(z=(7, "europe", "playoff")) == (f"{T} es 7.º, en puestos de playoff por una plaza internacional.",
                                                f"{T} is 7th, in the play-off places for an international place.")
    assert said(z=(3, "europe", "concacaf_cl")) == (f"{T} es 3.º, en puestos de Copa de Campeones de la Concacaf.",
                                                    f"{T} is 3rd, in the Concacaf Champions Cup places.")
    assert {place for _, place in un.TABLE_ZONES if place} | {"title"} == set(PLACE_CODES), "every place of stakes-v6 has its words"
    # a «title» zone tells its first as the leader and any other side only its position: a table with no relegation words reads «title»
    # wherever it reads «Champions» or «Libertadores»
    assert said(z=(2, "title")) == (f"{T} es 2.º en la tabla.", f"{T} is 2nd in the table.")
    assert es(z=(5, "promotion", "relegation_playoff")) == f"{T} es 5.º en la tabla.", "a pair no table says: its position alone"
    assert said(z=(None, "relegation"), d=(3, "relegation")) is None, "a zone with no position does not read as a table: nothing"
    assert said() is None and un.side_table(T, []) is None


def test_the_points_to_the_zones_next_to_it() -> None:
    assert said(u=(5, "promotion"), d=(4, "relegation")) == (
        f"{T} está a 5 puntos de la zona de ascenso y tiene 4 puntos de margen sobre la zona de descenso.",
        f"{T} is 5 points off the promotion zone and 4 points clear of the relegation zone.")
    assert said(u=(1, "europe", "uecl"), d=(1, "relegation", "relegation_playoff")) == (
        f"{T} está a 1 punto de los puestos de Conference League y tiene 1 punto de margen sobre los puestos de playoff de permanencia.",
        f"{T} is 1 point off the Conference League places and 1 point clear of the relegation play-off places.")
    # the ninth LAB: «Nancy está a cuatro puntos de la zona de playoff» of a 2nd four points ABOVE it
    assert said(z=(2, "promotion", "promotion"), d=(4, "promotion", "playoff")) == (
        f"{T} es 2.º, en puestos de ascenso directo, con 4 puntos de margen sobre los puestos de playoff de ascenso.",
        f"{T} is 2nd, in the automatic promotion places, 4 points clear of the promotion play-off places.")
    assert es(z=(3, "promotion", "playoff"), u=(2, "promotion", "promotion")) == (
        f"{T} es 3.º, en puestos de playoff de ascenso, a 2 puntos de los puestos de ascenso directo.")
    assert es(z=(18, "relegation", "relegation"), u=(2, "relegation", "relegation_playoff")) == (
        f"{T} es 18.º, en puestos de descenso directo, a 2 puntos de los puestos de playoff de permanencia.")
    assert es(z=(16, "relegation", "relegation_playoff"), d=(1, "relegation", "relegation")) == (
        f"{T} es 16.º, en puestos de playoff de permanencia, con 1 punto de margen sobre los puestos de descenso directo.")
    assert said(z=(3, "europe", "uel"), u=(2, "europe", "ucl"), d=(1, "europe", "uecl")) == (
        f"{T} es 3.º, en puestos de Europa League, a 2 puntos de los puestos de Champions League y con 1 punto de margen sobre los "
        "puestos de Conference League.",
        f"{T} is 3rd, in the Europa League places, 2 points off the Champions League places and 1 point clear of the Conference League "
        "places.")
    # stakes-v6 words «continental» an international place whose competition the provider does not name («Qualifying», «Play-offs»:
    # Ligue 1's 4th and 6th, 6-dic-2026). Of a side that holds an international place, a distance to «las plazas internacionales»
    # would tell them as if its own were none: «es 2.º, en puestos de Champions League, con 4 puntos de margen sobre las plazas
    # internacionales». Not told; nor the other way round (IA-363, below)
    assert es(z=(2, "europe", "ucl"), d=(4, "europe", "continental")) == f"{T} es 2.º, en puestos de Champions League."
    assert es(z=(5, "europe", "uel"), u=(2, "europe", "continental"), d=(2, "europe", "continental")) == (
        f"{T} es 5.º, en puestos de Europa League.")
    # IA-363: an unnamed place may lead to the competition the place next to it names - Ligue 1's 4th («Qualifying») goes to the
    # Champions League qualifiers, and «Lyon es 4.º, en plazas internacionales, a 1 punto de los puestos de Champions League» (the
    # measurement of 13-dic-2026) told it out of them. From an unnamed place no named one is told, above or below
    assert es(z=(4, "europe", "continental"), u=(2, "europe", "ucl"), d=(2, "europe", "uel")) == f"{T} es 4.º, en plazas internacionales."
    assert es(z=(4, "europe", "continental"), u=(1, "europe", "ucl"), d=(3, "relegation", "relegation")) == (
        f"{T} es 4.º, en plazas internacionales."), "never across the table either"
    assert es(z=(6, "europe", "continental"), u=(1, "title"), d=(2, "europe", "playoff")) == (
        f"{T} es 6.º, en plazas internacionales, con 2 puntos de margen sobre los puestos de playoff por una plaza internacional."), (
        "a play-off for a place is no competition named: told as before")
    assert es(z=(7, "europe", "playoff"), u=(3, "europe", "continental")) == (
        f"{T} es 7.º, en puestos de playoff por una plaza internacional, a 3 puntos de las plazas internacionales.")
    assert es(u=(2, "europe", "continental")) == f"{T} está a 2 puntos de las plazas internacionales."
    # never across the table: a side in the relegation zone and the places above, a side at the top and the relegation zone
    assert es(z=(18, "relegation"), u=(5, "europe")) == f"{T} es 18.º, en zona de descenso."
    assert es(z=(5, "promotion", "playoff"), d=(6, "relegation", "relegation")) == f"{T} es 5.º, en puestos de playoff de ascenso."
    assert es(z=(1, "title"), d=(1, "europe")) == f"{T} es líder de la tabla.", "the first place abroad may be the 5th: not the leader's margin"
    # up to MAX_GAP points, and no further
    assert es(u=(9, "promotion")) == f"{T} está a 9 puntos de la zona de ascenso." and said(u=(10, "promotion")) is None
    assert es(z=(3, "promotion", "playoff"), u=(9, "promotion", "promotion")) == (
        f"{T} es 3.º, en puestos de playoff de ascenso, a 9 puntos de los puestos de ascenso directo.")
    assert es(z=(3, "promotion", "playoff"), u=(10, "promotion", "promotion")) == f"{T} es 3.º, en puestos de playoff de ascenso."
    # IA-352: the margin of a side in no zone over the relegation zone, up to NEAR_MARGIN - the two wins within which the context reads
    # a side as pressed by a zone. «Arsenal W tiene 9 puntos de margen sobre los puestos de playoff de permanencia» (FA WSL, whose first
    # places the provider words in no way) was true and no news of one of the first of the table
    assert un.NEAR_MARGIN == context.NEAR_POINTS < un.MAX_GAP
    assert es(u=(15, "promotion"), d=(6, "relegation")) == f"{T} tiene 6 puntos de margen sobre la zona de descenso."
    assert said(u=(15, "promotion"), d=(7, "relegation")) is None and said(d=(9, "relegation", "relegation_playoff")) is None
    assert es(u=(5, "promotion", "playoff"), d=(9, "relegation", "relegation")) == f"{T} está a 5 puntos de los puestos de playoff de ascenso."
    assert es(z=(16, "relegation", "relegation_playoff"), d=(9, "relegation", "relegation")) == (
        f"{T} es 16.º, en puestos de playoff de permanencia, con 9 puntos de margen sobre los puestos de descenso directo."), \
        "between the places of its own zone, up to MAX_GAP as before"
    assert said(u=(15, "promotion"), d=(12, "relegation")) is None, "nothing within reach: nothing to tell"
    # level on points, and a distance that is no distance
    assert said(u=(0, "promotion", "playoff"), d=(6, "relegation", "relegation")) == (
        f"{T} está igualado a puntos con los puestos de playoff de ascenso y tiene 6 puntos de margen sobre los puestos de descenso directo.",
        f"{T} is level on points with the promotion play-off places and 6 points clear of the automatic relegation places.")
    assert es(u=(8, "promotion"), d=(0, "relegation")) == (
        f"{T} está a 8 puntos de la zona de ascenso e igualado a puntos con la zona de descenso."), "«e igualado», never «y igualado»"
    assert said(u=(-1, "promotion"), d=(-2, "relegation")) is None
    assert said(u=(8, "relegation"), d=(4, "relegation"), p={"pressure": "relegation"}) is None, \
        "in no zone and below a relegation zone (K League 1, 10-dic-2026): a table that does not read"
    assert said(d=(3, "promotion")) is None, "a side in no zone: the places above and the relegation below"
    assert es(u=(3, "playoff")) == f"{T} está a 3 puntos de la zona de clasificación a la siguiente fase.", (
        "IA-374: and the competition's own next phase, in the web's words")


def test_the_leader_its_lead_and_the_points_to_it() -> None:
    race = {"pressure": "title", "leader_gap": 0, "lead": 2}
    assert said(z=(1, "title", "title"), d=(2, "europe", "ucl"), p=race) == (
        f"{T} es líder de la tabla, con 2 puntos de ventaja sobre el segundo.", f"{T} leads the table, 2 points clear of second place.")
    assert said(z=(1, "title", "title"), p={**race, "lead": 0}) == (
        f"{T} es líder de la tabla, igualado a puntos con el segundo.", f"{T} leads the table, level on points with second place.")
    assert said(z=(2, "europe", "ucl"), d=(6, "europe", "uel"), p={"pressure": "title", "leader_gap": 1}) == (
        f"{T} es 2.º, en puestos de Champions League, a 1 punto del líder y con 6 puntos de margen sobre los puestos de Europa League.",
        f"{T} is 2nd, in the Champions League places, 1 point behind the leader and 6 points clear of the Europa League places.")
    assert said(z=(2, "europe", "ucl"), p={"pressure": "title", "leader_gap": 0}) == (
        f"{T} es 2.º, en puestos de Champions League, igualado a puntos con el líder.",
        f"{T} is 2nd, in the Champions League places, level on points with the leader.")
    assert es(u=(2, "europe", "ucl"), p={"pressure": "title", "leader_gap": 3}) == (
        f"{T} está a 2 puntos de los puestos de Champions League y a 3 puntos del líder.")
    # the distance to a «title» zone is the leader's only for certain: the side is 2nd, or stakes-v6 gives the same distance to the leader
    assert es(z=(2, "europe"), u=(3, "title")) == f"{T} es 2.º, en plazas internacionales, a 3 puntos del líder."
    assert es(z=(3, "europe"), u=(3, "title")) == f"{T} es 3.º, en plazas internacionales."
    assert es(z=(3, "europe", "uel"), u=(3, "title", "title"), p={"pressure": "title", "leader_gap": 3}) == (
        f"{T} es 3.º, en puestos de Europa League, a 3 puntos del líder."), "told once"
    assert said(u=(2, "title")) is None, "«a 2 puntos de la zona de título» of a side whose position no fact gives is not told"
    assert said(p={"pressure": "title"}) is None, "«plays for the title» alone: no position, no distance, nothing to tell"
    # a side is called the leader only by its own position; a lead is the first's alone
    assert said(p=race) == (f"{T} tiene 2 puntos de ventaja sobre el segundo.", f"{T} is 2 points clear of second place.")
    assert es(z=(2, "europe", "ucl"), p=race) == f"{T} es 2.º, en puestos de Champions League.", "a 2nd with a lead: facts that disagree"
    assert es(z=(1, "promotion", "promotion"), d=(5, "promotion", "playoff")) == (
        f"{T} es 1.º, en puestos de ascenso directo, con 5 puntos de margen sobre los puestos de playoff de ascenso.")


def test_nothing_left_and_a_place_in_the_next_phase() -> None:
    settled = {"pressure": "settled"}
    assert said(u=(14, "promotion"), d=(11, "relegation"), p=settled) == (
        f"{T} ya no se juega nada en la tabla.", f"{T} has nothing left to play for in the table.")
    assert said(u=(2, "promotion"), d=(1, "relegation"), p=settled) == (
        f"{T} ya no se juega nada en la tabla.", f"{T} has nothing left to play for in the table."), "and no distance with it"
    assert said(z=(20, "relegation"), u=(15, "europe"), p=settled) == (
        f"{T} es 20.º, en zona de descenso, y ya no puede salir de ella.", f"{T} is 20th, in the relegation zone, and can no longer leave it.")
    assert said(z=(4, "promotion", "playoff"), p=settled) == (
        f"{T} es 4.º, en puestos de playoff de ascenso, y ya no puede salir de ellos.",
        f"{T} is 4th, in the promotion play-off places, and can no longer leave them.")
    assert es(z=(3, "europe"), p=settled) == f"{T} es 3.º, en plazas internacionales, y ya no puede salir de ellas."
    assert said(z=(1, "title"), p=settled) == (
        f"{T} es líder de la tabla y ya no puede ser alcanzado.", f"{T} leads the table and can no longer be caught.")
    assert said(z=(1, "promotion", "promotion"), p=settled) == (
        f"{T} es 1.º, en puestos de ascenso directo, y ya no puede ser alcanzado.",
        f"{T} is 1st, in the automatic promotion places, and can no longer be caught.")
    assert es(z=(2, "title"), p=settled) == f"{T} es 2.º en la tabla y ya no se juega nada en ella."
    # the own competition's next phase (the liguilla, the play-offs, a knockout round), of a side whose zone the story does not tell
    assert said(p={"pressure": "playoff"}) == (
        f"{T} pelea por un puesto en la siguiente fase del torneo.", f"{T} is playing for a place in the next phase of the competition.")
    assert said(d=(4, "relegation"), p={"pressure": "playoff"}) == (
        f"{T} pelea por un puesto en la siguiente fase del torneo y tiene 4 puntos de margen sobre la zona de descenso.",
        f"{T} is playing for a place in the next phase of the competition and is 4 points clear of the relegation zone.")
    # what a side «plays for» is not told beyond the distances: the pressure of stakes-v5 is the nearest of them, with a label
    for pressure in ("relegation", "promotion", "europe"):
        assert said(u=(5, "promotion"), d=(5, "relegation"), p={"pressure": pressure}) == said(u=(5, "promotion"), d=(5, "relegation"))


def test_the_position_of_a_side_in_no_zone_ia352() -> None:
    """IA-352: most of a table is in no zone, and of those sides the sentence told a distance or nothing. The story now has each
    side's position (``fbi.api.services.story.rank_facts``) and the sentence starts with it."""
    assert said(rank=7) == (f"{T} es 7.º en la tabla.", f"{T} is 7th in the table."), "a table whose zones the provider words in no way"
    assert said(u=(15, "promotion"), d=(11, "relegation"), rank=9) == (f"{T} es 9.º en la tabla.", f"{T} is 9th in the table.")
    assert said(u=(2, "promotion"), d=(11, "relegation"), p={"pressure": "promotion"}, rank=4) == (
        f"{T} es 4.º en la tabla, a 2 puntos de la zona de ascenso.", f"{T} is 4th in the table, 2 points off the promotion zone.")
    assert said(u=(6, "europe", "uecl"), d=(6, "relegation", "relegation_playoff"), rank=9) == (
        f"{T} es 9.º en la tabla, a 6 puntos de los puestos de Conference League y con 6 puntos de margen sobre los puestos de playoff de "
        "permanencia.",
        f"{T} is 9th in the table, 6 points off the Conference League places and 6 points clear of the relegation play-off places.")
    assert said(d=(9, "relegation", "relegation_playoff"), rank=2) == (f"{T} es 2.º en la tabla.", f"{T} is 2nd in the table."), \
        "Arsenal W, FA WSL: its position, and no margin of nine points over a relegation play-off"
    assert es(d=(0, "relegation"), p={"pressure": "relegation"}, rank=15) == f"{T} es 15.º en la tabla, igualado a puntos con la zona de descenso."
    # the leader and the points to it (stakes-v6), of a side whose zone the table does not word
    assert said(d=(20, "relegation"), p={"pressure": "title", "leader_gap": 0, "lead": 2}, rank=1) == (
        f"{T} es 1.º en la tabla, con 2 puntos de ventaja sobre el segundo.", f"{T} is 1st in the table, 2 points clear of second place.")
    assert es(u=(2, "title", "title"), p={"pressure": "title", "leader_gap": 2}, rank=3) == f"{T} es 3.º en la tabla, a 2 puntos del líder."
    assert es(u=(3, "title"), rank=2) == f"{T} es 2.º en la tabla, a 3 puntos del líder.", "the 2nd: the zone above is the leader's"
    assert es(u=(3, "title"), rank=3) == f"{T} es 3.º en la tabla.", "… of the 3rd, the distance to a «title» zone is not the leader's for certain"
    assert es(p={"pressure": "title", "leader_gap": 0, "lead": 2}, rank=2) == f"{T} es 2.º en la tabla.", "a 2nd with a lead: not told"
    # nothing left, and the next phase
    settled = {"pressure": "settled"}
    assert said(d=(20, "relegation"), p=settled, rank=8) == (
        f"{T} es 8.º en la tabla y ya no se juega nada en ella.", f"{T} is 8th in the table and has nothing left to play for in it.")
    assert said(p=settled, rank=1) == (
        f"{T} es 1.º en la tabla y ya no puede ser alcanzado.", f"{T} is 1st in the table and can no longer be caught.")
    assert said(p={"pressure": "playoff"}, rank=7) == (
        f"{T} es 7.º en la tabla y pelea por un puesto en la siguiente fase del torneo.",
        f"{T} is 7th in the table and is playing for a place in the next phase of the competition.")
    assert said(d=(4, "relegation"), p={"pressure": "playoff"}, rank=7) == (
        f"{T} es 7.º en la tabla, pelea por un puesto en la siguiente fase del torneo y tiene 4 puntos de margen sobre la zona de descenso.",
        f"{T} is 7th in the table, is playing for a place in the next phase of the competition and is 4 points clear of the relegation zone.")
    # a side in a zone is told as before: its position is its zone's
    for kw in ({"z": (3, "promotion", "playoff"), "u": (2, "promotion", "promotion"), "p": {"pressure": "promotion"}},
               {"z": (17, "relegation"), "u": (12, "europe")}, {"z": (1, "title"), "p": {"pressure": "title"}},
               {"z": (2, "title")}, {"z": (1, "promotion"), "p": settled}):
        assert said(**kw, rank=99) == said(**kw)
    # a position that is none is not told; nor is anything of a side below a relegation zone
    assert es(u=(2, "promotion"), rank=0) == f"{T} está a 2 puntos de la zona de ascenso." and said(rank=0) is None
    assert said(u=(8, "relegation"), d=(4, "relegation"), p={"pressure": "relegation"}, rank=12) is None
    # the sentence stands on the facts it tells: the position's own, and the others' when it tells them
    cases: list[tuple[dict[str, Any], list[str]]] = [
        ({"d": (20, "relegation"), "rank": 9}, ["P:stakes.home.rank"]),
        ({"u": (2, "promotion"), "rank": 4}, ["P:stakes.home.rank", "P:stakes.home"]),
        ({"z": (17, "relegation"), "rank": 17}, ["P:stakes.home"]), ({"u": (2, "promotion")}, ["P:stakes.home"])]
    for facts, refs in cases:
        told = un.side_table(T, table(**facts))
        assert told is not None and told[2] == refs, facts


def _as_a_models(team: str, facts: list[story.Fact]) -> list[str]:
    """What the checks of a table told by a MODEL say of the sentence the code writes for these facts."""
    told = un.side_table(team, facts)
    if told is None:
        return []
    story_ = inp(version=BY_MODEL, home=team, away="Otro Club", facts=tuple(facts), news=())
    whys = [why for lang, text in (("es", told[0]), ("en", told[1]))
            if (why := un.check_sentence(un.SentenceOut(text=text, refs=told[2]), lang=lang, section="summary", inp=story_)) is not None]
    return whys if un._same_numbers(told[0], told[1], story_) else [*whys, "the English says other numbers than the Spanish"]


def test_what_the_code_writes_passes_every_check_of_a_table_told_by_a_model() -> None:
    """The words are the checks' own: every sentence the code writes is judged as a model's would be, citing the same facts - its place
    («en puestos de playoff de permanencia»), its distances and their direction, the leader, the numbers, both languages."""
    for r in json.loads(FIXTURE.read_text()):
        facts = [F("P:stakes.home", "home", f["code"], side="home", team=r["team"], **{k: v for k, v in f.items() if k != "code"})
                 for f in r["facts"]]
        assert _as_a_models(r["team"], facts) == [], (r["competition"], r["facts"])
    rng = random.Random(351)
    zones: list[tuple[Any, ...] | None] = [None, ("relegation",), ("promotion",), ("europe",), ("title",), ("title", "title"),
                                           *[k for k in un.TABLE_ZONES if k[1]]]
    gaps = [(g, *k) for g in (0, 1, 4, 9, 12) for k in zones if k is not None]
    pressures: list[dict[str, Any] | None] = [
        None, {"pressure": "settled"}, {"pressure": "playoff"}, {"pressure": "title", "leader_gap": 0, "lead": 2},
        {"pressure": "title", "leader_gap": 0, "lead": 0}, {"pressure": "title", "leader_gap": 2}, {"pressure": "title", "leader_gap": 0},
        {"pressure": "europe", "place": "uel"}, {"pressure": "relegation"}]
    told = 0
    for _ in range(1000):
        z = rng.choice(zones)
        facts = table(z=None if z is None else (rng.choice((1, 2, 5, 17)), *z), u=rng.choice([None, None, *gaps]),
                      d=rng.choice([None, None, *gaps]), p=rng.choice(pressures), rank=rng.choice((None, 1, 2, 3, 9, 14)))  # IA-352
        assert _as_a_models(T, facts) == [], [(f.code, dict(f.params)) for f in facts]
        told += un.side_table(T, facts) is not None
    assert told > 600


def test_the_readers_chronicle_is_not_sent_the_table_and_its_identity_does_not_move() -> None:
    sent = {f["code"] for f in inp().body()["facts"]}
    assert not sent & un.TABLE_CODES and "match_intro" in sent, "the model of the readers' chronicle is not sent the table"
    assert {f["code"] for f in inp(version=BY_MODEL).body()["facts"]} >= {"stakes_zone", "stakes_pressure"}, "a model that tells the table still is"
    assert {f["code"] for f in inp().body(spelled=False)["facts"]} >= {"stakes_zone", "stakes_pressure"}, "… and the input's identity has them"
    body = {k: v for k, v in inp().body(spelled=False).items() if k != "translate"}
    assert inp().hash == hashlib.sha256(json.dumps({"v": un.VERSION, "story": "b" * 64, "body": body}, sort_keys=True, ensure_ascii=False,
                                                   default=str).encode()).hexdigest(), "an input answered before IA-351 is the same input"
    assert {un.VERSION, "user-narrative-v0", v4.VERSION} == un.TABLE_VERSIONS and not inp(version=BY_MODEL).table_by_code  # IA-355
    # IA-352: each side's position, a fact of the story, is the code's to tell: NO model is sent it - a model that still tells the
    # table is sent the facts it was sent before - and the identity of the input has it
    ranked = (*[f for f in FACTS if f.code not in un.TABLE_CODES], *table(u=(2, "promotion"), d=(5, "relegation"),
                                                                          p={"pressure": "promotion"}, rank=4))
    assert story.RANK_CODE in un.NOT_SENT and story.RANK_CODE in un.TABLE_CODES
    by_model = {f["code"]: f["params"] for f in inp(version=BY_MODEL, facts=ranked).body()["facts"]}
    assert story.RANK_CODE not in by_model and by_model["stakes_gap_up"] == {"side": "home", "team": T, "gap": 2, "zone": "promotion"}
    assert by_model["stakes_pressure"] == {"side": "home", "team": T, "pressure": "promotion"}
    assert story.RANK_CODE not in {f["code"] for f in inp(facts=ranked).body()["facts"]}
    identity = {f["code"]: f["params"] for f in inp(version=BY_MODEL, facts=ranked).body(spelled=False)["facts"]}
    assert identity[story.RANK_CODE] == {"side": "home", "team": T, "rank": 4} and "rank" not in identity["stakes_gap_up"]
    zone = {f["code"]: f["params"] for f in inp(version=BY_MODEL).body()["facts"]}["stakes_zone"]
    assert "rank" in zone, "a zone's position was always sent"
    # the instruction: the readers' chronicle is told to tell nothing of the table; IA-355: the v4's too (its instruction is pinned in
    # tests/unit/test_user_narrative_v4.py)
    assert "what each side plays for" not in un.SYSTEM and "PrediGol writes it itself" in un.SYSTEM
    assert "- stakes_zone, stakes_gap_up, stakes_gap_down, stakes_pressure: (not sent)" in un.SYSTEM
    assert "what each side plays for" in un.SYSTEM_TABLE_BY_MODEL and "[leader_gap]" in un.SYSTEM_TABLE_BY_MODEL
    assert "[leader_gap]" not in v4.SYSTEM and "what EACH side plays for" not in v4.SYSTEM and "(not sent) a side's place" in v4.SYSTEM


def test_what_the_model_is_sent_is_the_same_whatever_the_table_says_ia353() -> None:
    """IA-353: ``told`` is the identity of what the MODEL is sent. A story that differs from another only in the table is the same to
    the model of the readers' chronicle - what it wrote for one is carried to the other (``job.carry``) -; anything else it is sent
    makes it another. Pure."""
    first = inp()
    rest = [f for f in FACTS if f.code not in un.TABLE_CODES]
    moved = inp(facts=(*rest, *table(u=(1, "europe"), d=(9, "relegation"), p={"pressure": "europe"}, rank=5)))
    assert first.told == moved.told and first.hash != moved.hash, "the same to the model; another input, another story"
    assert first.told == inp(facts=tuple(rest)).told, "… with no table at all, too"
    assert len(first.told) == 64 and first.told != first.hash
    # a model that still tells the table (no version since IA-355) is sent it: its chronicle is never another table's
    assert inp(version=BY_MODEL).told != inp(version=BY_MODEL, facts=moved.facts).told
    assert inp(version=BY_MODEL).told != first.told
    # anything else the model is sent makes another chronicle: a fact, a piece of news, a limit
    fewer = tuple(f for f in FACTS if f.code != "key_absences")
    assert len(fewer) < len(FACTS) and inp(facts=fewer).told != first.told
    assert inp(news=()).told != first.told
    home = first.caps["home"]
    assert inp(caps={**first.caps, "home": home + 1}).told != first.told
    assert inp(translate=False).told == first.told, "the items still to translate are no part of it, as in the input's hash"


def _why(text: str, lang: str = "es", refs: tuple[str, ...] = ("P:form.home",), **changes: Any) -> str:
    return un.check_sentence(un.SentenceOut(text=text, refs=list(refs)), lang=lang, section="home", inp=inp(**changes)) or ""


def test_a_sentence_of_the_model_that_cites_or_tells_the_table_is_refused() -> None:
    assert "cites the table" in _why("Manchester United, cuarto, pelea por las plazas internacionales.", refs=("P:stakes.home",))
    assert "cites the table" in _why("Manchester United host Liverpool with form on their side.", "en", refs=("P:form.home", "P:stakes"))
    # the seven chronicles of the ninth LAB, told now of facts that are not the table's
    for text in ("La tabla no deja nada en juego para Manchester United.",
                 "Manchester United tiene el descenso como principal objetivo tras ganar 2-1.",
                 "Manchester United está a cuatro puntos de la zona de playoff.",
                 "Manchester United está a dos puntos de la plaza de playoff.",
                 "Ambos equipos juegan para alejarse de la zona de descenso.",
                 "Manchester United llega con un punto de ventaja sobre el segundo.",
                 "Manchester United es 4.º y llega tras ganar 2-1 al Fulham.",
                 "Manchester United, líder, ganó 2-1 al Fulham.",
                 "Manchester United pelea por el ascenso.",
                 "Manchester United ya no se juega nada.",
                 "Manchester United lucha por no descender."):
        assert "tells the table, which PrediGol writes itself" in _why(text), text
    for text in ("Manchester United play for relegation.", "Manchester United sit 4th in the table.",
                 "Manchester United are in the relegation zone's margin.", "Manchester United are 2 points clear of the drop zone.",
                 "Manchester United are chasing promotion.", "Manchester United are the league leaders.",
                 "Manchester United have nothing left to play for."):
        assert "tells the table, which PrediGol writes itself" in _why(text, "en"), text
    # … and what only shares a word with the table is not read
    for text in ("Manchester United suma tres victorias en sus últimos 5 partidos, con 2,0 puntos por partido.",
                 "Manchester United ganó 2-1 al Fulham en casa.",
                 "Manchester United llega a la clasificación para el Mundial tras ganar 2-1.",
                 "Manchester United lidera los últimos 5 enfrentamientos con 3 victorias."):
        assert "the table" not in _why(text), text
    assert "the table" not in _why("Manchester United average 2.0 points per match in their last 5 matches.", "en")
    # what a piece of news says in those words is the outlet's to say
    claim = "El técnico afirmó que el equipo pelea por la permanencia."
    said_so = (news(101, "CONFIRMED", claim),)
    assert "the table" not in _why("Según Marca, el técnico afirmó que el equipo pelea por la permanencia.", refs=("E:101",), news=said_so)
    assert "tells the table" in _why("Según Marca, el equipo pelea por la permanencia.", refs=("E:101",),
                                     news=(news(101, "CONFIRMED", "Lisandro Martínez es baja."),)), "a claim that does not say it"
    assert "tells the table" in _why("Chakir y Gori compiten por una plaza en el playoff de ascenso.")
    assert "the table" not in _why("Chakir y Gori compiten por una plaza.", refs=("E:101",),
                                   news=(news(101, "CONFIRMED", "Chakir y Gori compiten por una plaza en el once."),)), "a place in a line-up"
    # a tie of a knockout round: what is at stake is the tie's to tell (IA-344); the table still is not the model's
    cup = tie(1, 2)
    for text, lang in (("El pase está en juego para ambos equipos tras la ida.", "es"), ("A place in the final is at stake.", "en")):
        why = un.check_sentence(un.SentenceOut(text=text, refs=["P:fixture"]), lang=lang, section="summary", inp=cup) or ""
        assert "the table" not in why, why
    assert "tells the table" in (un.check_sentence(un.SentenceOut(text="Manchester United, líder de su liga, recibe al Liverpool.",
                                                                  refs=["P:fixture"]), lang="es", section="summary", inp=cup) or "")
    # a version whose model tells the table is judged as before: by what it cites
    assert _why("Manchester United, cuarto, pelea por las plazas internacionales.", refs=("P:stakes.home",), version=BY_MODEL) == ""


def test_the_lead_carries_the_table_then_the_worth_of_a_second_leg() -> None:
    both = (*FACTS, F("P:stakes.away", "away", "stakes_zone", side="away", team=LIV, rank=1, zone="title"),
            F("P:stakes.away", "away", "stakes_gap_down", side="away", team=LIV, gap=3, zone="europe"))
    v = verdict(good(), facts=both)
    assert v.ok and v.content is not None, v.problems
    for lang, expected in (("es", ["Manchester United recibe al Liverpool en la jornada 9 de la Premier League.",
                                   "Manchester United es 4.º, en plazas internacionales.", "Liverpool es líder de la tabla."]),
                           ("en", ["Manchester United host Liverpool in round 9 of the Premier League.",
                                   "Manchester United is 4th, in the international places.", "Liverpool leads the table."])):
        lead = v.content[lang][0]["sentences"]
        assert [x["text"] for x in lead] == expected and [x.get("by") for x in lead] == [None, un.BY_CODE, un.BY_CODE]
        assert [x["refs"] for x in lead[1:]] == [["P:stakes.home"], ["P:stakes.away"]]
    assert un.table_told(inp(facts=both)) == {lang: v.content[lang][0]["sentences"][1:] for lang in ("es", "en")}
    assert un.table_told(inp(facts=tuple(f for f in FACTS if f.code not in un.TABLE_CODES))) == {"es": [], "en": []}
    # a version whose model tells the table gets no sentence of the code: its own stands, checked as before
    by_model = verdict(good_by_model(), version=BY_MODEL)
    assert by_model.ok and by_model.content is not None, by_model.problems
    assert [x.get("by") for x in by_model.content["es"][0]["sentences"]] == [None, None]
    assert un.table_told(inp(version=BY_MODEL)) == {"es": [], "en": []}
    # … and the readers' chronicle refuses that sentence, in both languages
    refused = verdict(good_by_model())
    assert not refused.ok and {p.where for p in refused.problems} == {"es.summary[1]", "en.summary[1]"}
    assert all(p.why == "cites the table, which PrediGol writes itself" for p in refused.problems)
    # a second leg whose story also has a table: the table, then what each result is worth
    second = inp(facts=(*FACTS, *tie(1, 2).facts[1:]))
    told = un.code_told(second)
    assert [x["text"][:12] for x in told["es"]] == ["Manchester U", "En el global"] and all(x["by"] == un.BY_CODE for x in told["es"])


def test_a_chronicle_stored_before_keeps_what_stands_and_gets_the_table_of_the_code() -> None:
    """Deployed, IA-351 judges again the chronicles readers are shown (IA-340): a sentence of the model that told the table goes, in
    both languages, the code's own takes its place in the lead, and nothing is rewritten nor paid."""
    before = verdict(good_by_model(), version=BY_MODEL).content  # as the readers' chronicle was written until IA-351
    assert before is not None
    state, again = un.rechecked(before, inp())
    assert state == "rechecked" and again is not None and again.content is not None, (state, again)
    lead = again.content["es"][0]["sentences"]
    assert [(x["text"], x.get("by")) for x in lead] == [
        ("Manchester United recibe al Liverpool en la jornada 9 de la Premier League.", None),
        ("Manchester United es 4.º, en plazas internacionales.", un.BY_CODE)]
    assert [p.why for p in again.dropped if "cites the table" in p.why and "taken out (IA-264)" in p.why]
    assert [sec["sentences"] for sec in again.content["es"][1:]] == [sec["sentences"] for sec in before["es"][1:]], "the rest as it was"
    assert un.rechecked(again.content, inp()) == ("stands", None), "judged again, it stands"
    # a lead that was only the table: it keeps the code's sentence, and the chronicle is kept
    only = copy.deepcopy(before)
    for lang in ("es", "en"):
        only[lang][0]["sentences"] = only[lang][0]["sentences"][1:]
    state, again = un.rechecked(only, inp())
    assert state == "rechecked" and again is not None and again.content is not None, (state, again)
    assert [(x["text"], x.get("by")) for x in again.content["es"][0]["sentences"]] == [
        ("Manchester United es 4.º, en plazas internacionales.", un.BY_CODE)]
    assert any("taken out with its paragraph (IA-340)" in p.why for p in again.dropped)
    # too much of it told the table: more than one sentence in three falls, and it is taken back to be written again
    much = copy.deepcopy(before)
    for lang, text in (("es", "Manchester United es cuarto, en plazas internacionales."), ("en", "Manchester United are fourth, in the international places.")):
        for key in ("home", "away", "h2h"):
            sec = next(x for x in much[lang] if x["key"] == key)
            sec["sentences"] = [*sec["sentences"][:1], S(text, "P:stakes.home"), S(text, "P:stakes.home")]
    assert un.rechecked(much, inp())[0] == "withdrawn"
