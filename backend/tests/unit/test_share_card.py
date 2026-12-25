"""The picture of a shared match (PM-14-09): what it says, how it is drawn, and what it never carries."""

from __future__ import annotations

import dataclasses
import json
import re
import struct
import subprocess
import sys
import zlib
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from fbi.api.routers import share as router
from fbi.api.services import share_card as said
from fbi.core.match_state import Phase
from fbi.share import Card, card

WEB = Path(__file__).resolve().parents[3] / "web" / "src"
NOW = datetime(2026, 12, 24, 18, tzinfo=UTC)


def row(**kw: Any) -> dict[str, Any]:
    return {"kickoff_at": datetime(2026, 12, 26, 20, tzinfo=UTC), "status_short": "NS", "round": "Regular Season - 18", "home": "Newcastle",
            "home_national": False, "away": "Manchester City", "away_national": False, "competition": "Premier League", "country": "England",
            "provider_league_id": 39, "competition_type": "domestic_league", "season": 2026, "goals_home": None, "goals_away": None,
            "pen_home": None, "pen_away": None, **kw}


def test_before_the_match_it_says_the_hour_in_colombia() -> None:
    assert said.card_of(row(), now=NOW) == Card("Newcastle", "Manchester City", "Premier League", "3:00", "p. m. en Colombia",
                                                "Sábado 26 de diciembre · Jornada 18")
    assert said.hour(datetime(2026, 12, 26, 5, 5, tzinfo=UTC)) == ("12:05", "a. m. en Colombia")
    assert said.hour(datetime(2026, 12, 26, 17, tzinfo=UTC)) == ("12:00", "p. m. en Colombia")
    assert said.day(datetime(2026, 12, 27, 3, tzinfo=UTC), now=NOW) == "Sábado 26 de diciembre", "ten at night of the 26th in Colombia"
    assert said.day(datetime(2025, 12, 27, 20, tzinfo=UTC), now=NOW) == "Sábado 27 de diciembre de 2025"


@pytest.mark.parametrize(("given", "circle"), [
    ({"status_short": "FT", "goals_home": 1, "goals_away": 0}, ("1\u20130", "Finalizado")),
    ({"status_short": "AET", "goals_home": 2, "goals_away": 1}, ("2\u20131", "Final · prórroga")),
    ({"status_short": "PEN", "goals_home": 2, "goals_away": 2, "pen_home": 4, "pen_away": 3}, ("2\u20132", "Penaltis 4\u20133")),
    ({"status_short": "PEN", "goals_home": 2, "goals_away": 2}, ("2\u20132", "Finalizado")),
    ({"status_short": "FT"}, ("vs", "Finalizado")),
    ({"status_short": "PST"}, ("vs", "Aplazado")), ({"status_short": "CANC"}, ("vs", "Cancelado")), ({"status_short": "SUSP"}, ("vs", "Suspendido")),
    ({"status_short": "ABD"}, ("vs", "Abandonado")), ({"status_short": "AWD"}, ("vs", "No jugado")),
    ({"status_short": "TBD"}, ("vs", "Hora por confirmar")),
    ({"status_short": "2H", "goals_home": 1, "goals_away": 0}, ("3:00", "p. m. en Colombia"))])
def test_the_circle_says_how_it_ended_and_never_a_score_that_will_change(given: dict[str, Any], circle: tuple[str, str]) -> None:
    assert said.middle(row(**given)) == circle


def test_the_same_in_words_and_an_address_that_changes_with_it() -> None:
    before, after = said.card_of(row(), now=NOW), said.card_of(row(status_short="FT", goals_home=1, goals_away=0), now=NOW)
    assert said.words_of(before) == ("Newcastle vs Manchester City", "Premier League · Sábado 26 de diciembre · Jornada 18 · 3:00 p. m. en Colombia")
    assert said.words_of(after) == ("Newcastle 1\u20130 Manchester City", "Premier League · Sábado 26 de diciembre · Jornada 18 · Finalizado")
    assert said.words_of(said.card_of(row(status_short="PST"), now=NOW))[1].endswith(" · Aplazado")
    assert said.key_of(before) != said.key_of(after) and re.fullmatch(r"[0-9a-f]{8}", said.key_of(before))


def test_the_words_are_the_ones_of_the_page() -> None:
    states = json.loads((WEB / "locales" / "es" / "common.json").read_text(encoding="utf-8"))["status"]
    assert {p: states[p.value] for p in said.STATES} == dict(said.STATES) and Phase.LIVE not in said.STATES
    header = json.loads((WEB / "locales" / "es" / "match.json").read_text(encoding="utf-8"))["header"]
    assert (header["timeTbd"], header["afterExtraTime"], header["penalties"]) == (said.TO_BE_SET, "Final · prórroga", "Penaltis {score}")


def test_a_team_has_the_letters_and_the_colour_of_the_page() -> None:
    cases = json.loads((WEB / "components" / "football" / "crestCode.cases.json").read_text(encoding="utf-8"))["cases"]
    assert len(cases) > 10
    assert [(card.code_of(x["name"]), card.hue_of(x["name"])) for x in cases] == [(x["code"], x["hue"]) for x in cases]
    assert card.code_of("") == "?" and "oklch(0.4 0.085 ${hue(name)})" in (WEB / "components" / "football" / "Logos.tsx").read_text(encoding="utf-8")
    # what a browser paints for oklch(0.4 0.085 64) and oklch(0.4 0.085 215)
    assert card.colour_of("Newcastle") == (103, 60, 9) and card.colour_of("Manchester City") == (0, 82, 100)


LONG = "Universidad Nacional Autónoma de la República Bolivariana y de sus Alrededores"


def read(made: bytes) -> np.ndarray[Any, np.dtype[np.uint8]]:
    """The pixels of a PNG of ours: three chunks, every row told by the one above."""
    kinds, at = [], 8
    body = b""
    while at < len(made):
        size, kind = struct.unpack(">I4s", made[at:at + 8])
        kinds.append(kind)
        body += made[at + 8:at + 8 + size] if kind == b"IDAT" else b""
        at += 12 + size
    assert made[:8] == b"\x89PNG\r\n\x1a\n" and kinds == [b"IHDR", b"IDAT", b"IEND"], "nothing in it but the picture"
    wide, high, *rest = struct.unpack(">IIBBBBB", made[16:29])
    assert rest == [8, 2, 0, 0, 0]
    rows = np.frombuffer(zlib.decompress(body), np.uint8).reshape(high, 1 + 3 * wide)
    assert set(rows[:, 0].tolist()) == {2}
    return np.cumsum(rows[:, 1:], axis=0, dtype=np.uint8).reshape(high, wide, 3)


@pytest.mark.parametrize("what", [
    Card("Newcastle", "Manchester City", "Premier League", "3:00", "p. m. en Colombia", "Sábado 26 de diciembre · Jornada 18"),
    Card("Beşiktaş", "Hà Nội", "Türkiye Kupas\u0131", "12:30", "p. m. en Colombia", "Jueves 24 de diciembre · Octavos de final"),
    Card(LONG, "Llanfairpwllgwyngyllgogerychwyrndrobwllllantysiliogogogoch", LONG * 2, "10\u201310", LONG, LONG * 2),
    Card("Спартак", "東京", "", "vs", "", ""), Card("?", "", "", "vs", "", "")], ids=["usual", "letters", "long", "unknown letters", "empty"])
def test_every_match_has_a_picture_of_the_size_a_link_asks_for(what: Card) -> None:
    made = card.draw(what)
    pixels = read(made)
    assert pixels.shape == (630, 1200, 3) and 100_000 < len(made) < 250_000
    assert tuple(pixels[250, 200]) != tuple(card._pitch()[250, 200]), "the shield of the first team is there"


def test_nothing_runs_into_its_neighbour() -> None:
    """The longest names stay in their half, clear of the edge of the picture and of the other team."""
    nobody = read(card.draw(Card("", "", "", "", "", ""))).astype(int)
    left = read(card.draw(Card(LONG, "", "", "", "", ""))).astype(int)
    columns = np.flatnonzero(np.abs(left - nobody).sum(axis=(0, 2)))
    assert columns.min() >= 50 and columns.max() <= 425, "a name never touches the circle, whose edge is at 460 where names are written"
    assert not np.abs(left - nobody)[540:].any(), "nor on the line of the day"
    # the line of halves ends before the day and the round, which are read over nothing (UX)
    middle = nobody[:, 596:604].sum(axis=2)
    assert np.ptp(middle[card.LINE_END + 4:560], axis=1).max() <= 6 < np.ptp(middle[40:90], axis=1).max()


def test_a_line_is_cut_only_when_it_does_not_fit() -> None:
    lines = card.wrap("Universidad Autónoma del Caribe", "wide", 38, card.NAME_WIDTH)
    assert " ".join(lines) == "Universidad Autónoma del Caribe" and all(card.width(x, "wide", 38) <= card.NAME_WIDTH for x in lines)
    assert card.fit("Copa Colombia", "text", 32, 700, floor=22) == ("Copa Colombia", 32)
    cut, size = card.fit(LONG, "text", 32, 300, floor=22)
    assert cut.endswith("…") and size == 22 and card.width(cut, "text", size) <= 300


def test_every_letter_of_a_name_can_be_drawn() -> None:
    """The names of the clubs come in Latin letters, those of Turkey, Poland, Romania and Vietnam among them; what is missing loses its accent."""
    needed = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789.,:;·–-'’&/()[]+%ºª…áéíóúüñçãõâêôàèìòùäëïöåøæœßşğıİčćžšđłńśźżąęőűțșăîūųūėņļķģīāēěřůýÁÉÍÓÚÑÇÖÜŞÇŁŚŽŠČĐØÅÆ")  # noqa: RUF001 - the letters as they are
    needed |= set("ộếạảấầẩậắằặẹẻẽềểễệỉịọỏốồổỗớờởỡợụủứừửữựỳỵỷỹơư")
    for style in ("wide", "text"):
        assert not [c for c in sorted(needed) if card.known(c, style) != c], style
        assert card.known("Ḩ  東a", style) == "H a"


def test_it_carries_nothing_but_the_match() -> None:
    assert [f.name for f in dataclasses.fields(Card)] == ["home", "away", "competition", "big", "small", "foot"]
    sql = said.CARD_SQL.lower()
    for table in ("odds", "market.", "picks", "predictions", "logo", "photo", "customer", "auth.", "venue", "referee"):
        assert table not in sql
    assert "OPEN FONT LICENSE" in card.LETTERS.with_name("OFL.txt").read_text(encoding="utf-8")


def test_only_the_picture_may_be_kept() -> None:
    assert router.cache_control("/api/v1/share/matches/7.png", 200) == "public, max-age=300"
    assert router.cache_control("/api/v1/share/matches/7.png", 404) == "no-store" and router.cache_control("/api/v1/matches/7", 200) == "no-store"


def test_the_letters_wait_for_the_first_picture() -> None:
    code = "import sys; import fbi.api.app; print('fbi.share.card' in sys.modules, 'PIL' in sys.modules)"
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True, env=_environment())
    assert out.stdout.split() == ["False", "False"]


def _environment() -> dict[str, str]:
    import os

    return {**os.environ, "PYTHONPATH": str(Path(__file__).resolve().parents[2] / "src")}


def test_the_robots_may_read_the_picture_and_nothing_else_of_the_api() -> None:
    lines = [x.strip() for x in (WEB.parent / "public" / "robots.txt").read_text(encoding="utf-8").splitlines()]
    everybody = lines[lines.index("User-agent: *"):lines.index("User-agent: GPTBot")]
    assert "Disallow: /api/" in everybody and "Allow: /api/v1/share/" in everybody
    assert not [x for x in everybody if re.match(r"Allow: /api/(?!v1/share/$)", x)]
