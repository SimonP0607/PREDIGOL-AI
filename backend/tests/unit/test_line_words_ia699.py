"""The name of each line of a table for a reader (IA-699): every line of every regulation in force has one, in both languages, and none is the note of a
regulation."""

from __future__ import annotations

import re

from fbi.competitions import after_the_table as at
from fbi.competitions import line_words as lw
from fbi.competitions import rules as rl
from fbi.competitions import season_outlook as so

Lines = list[tuple[str, str | None, str]]


def in_force() -> dict[tuple[int, str], Lines]:
    """The lines of each table of eight clubs or more that starts from zero, as ``season_outlook`` makes them."""
    out: dict[tuple[int, str], Lines] = {}
    for f in rl.library().files:
        if f.rules.state != "coded" or max(f.rules.seasons) < 2026:
            continue
        after = at.every(f.rules)
        for t, p in f.rules.phases():
            if p.format not in ("league", "groups") or p.carries or (p.table_size or 99) < so.SMALLEST or not p.zones:
                continue
            ref = f"{t.key}.{p.key}"
            lines: Lines = [(z.kind, z.target, "table") for z in p.zones if not at.of_a_tie(z)]
            if (a := after.get(ref)) is not None:
                lines += [("promotion", a.target, "knockout") if a.decides == "promotion" else ("champion", None, "knockout")] if a.rounds else []
                lines += [(x.kind, x.target, "split") for x in a.places]
            out[(f.rules.league_id, ref)] = lines
    return out


def test_every_line_of_every_regulation_in_force_has_a_name() -> None:
    tables = in_force()
    assert len(tables) > 100
    unnamed = {(league, kind, target) for (league, _), lines in tables.items() for (kind, target, _), n in zip(lines, lw.names(lines), strict=True) if n is None}
    assert unnamed == set(), "a new regulation comes with the names of its lines (fbi.competitions.line_words)"


def test_a_name_is_short_and_in_the_reader_s_words() -> None:
    told = {n for lines in in_force().values() for n in lw.names(lines) if n is not None}
    for es, en in told:
        assert len(es) <= 42 and len(en) <= 42, es
        assert not re.search(r"\b(?:the|of|match|group|round|place|winner|relegation|barrage|baráž|two-legged)\b", es, re.IGNORECASE), es
        assert not re.search(r"\b(?:el|la|por|ronda|grupo|ascenso|descenso|campeón)\b", en, re.IGNORECASE), en
    assert ("Grupo por el título", "Championship group") in told and ("Play-off por no descender", "Relegation play-off") in told


def test_with_another_way_beside_it_a_way_up_or_down_is_the_direct_one() -> None:
    def es(*lines: tuple[str, str | None, str]) -> list[str | None]:
        return [None if n is None else n[0] for n in lw.names(lines)]

    assert es(("promotion", "Serie A", "table"), ("playoff_place", "x", "table"), ("promotion", "Serie A", "knockout"), ("relegation", "x", "table")) == [
        "Ascenso directo", "Play-off de ascenso", "Ascenso", "Descenso"]
    assert es(("promotion", "League Two", "table"), ("promotion", "League Two", "knockout")) == ["Ascenso directo", "Ascenso"], "its play-off has no line of its own"
    assert es(("promotion", "x", "table"), ("relegation_playoff", "x", "split"), ("relegation", "x", "split")) == ["Ascenso", "Play-off por no descender", "Descenso directo"]


def test_a_line_nobody_has_named_is_not_shown() -> None:
    zones: list[dict[str, str | None]] = [{"kind": "champion", "target": None, "by": "table"}, {"kind": "next_phase", "target": "some new round (see art. 3)", "by": "table"}]
    assert [z["label"] for z in so.named({"tables": [{"zones": zones}], "without": []})["tables"][0]["zones"]] == [{"es": "Campeón", "en": "Champion"}, None]
    assert "label" not in zones[0], "what is stored does not change"
