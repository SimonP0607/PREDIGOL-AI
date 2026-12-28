"""The file of a reader's picks and parlays that a person opens (UX-499): a sheet in the words of Mis picks, each cell as what it is, that
Excel, Google Sheets or a phone read without settings - and in which no name can run as a formula."""

from __future__ import annotations

import io
import json
import re
import zipfile
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any
from xml.etree import ElementTree
from zoneinfo import ZoneInfo

import pytest

from fbi.api.services import mypicks_sheet, xlsx
from fbi.api.services.pick_filter import PickFilter
from fbi.core import selection_words as words

LOCALES = Path(__file__).resolve().parents[3] / "web" / "src" / "locales"
NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
KICKOFF = datetime(2026, 12, 25, 23, 30, tzinfo=UTC)


def page(lang: str, name: str) -> dict[str, Any]:
    return dict(json.loads((LOCALES / lang / f"{name}.json").read_text(encoding="utf-8")))


def cells(body: bytes) -> list[list[tuple[str, str, str]]]:
    """Each row as (reference, type and look, value)."""
    with zipfile.ZipFile(io.BytesIO(body)) as z:
        assert z.testzip() is None
        for part in z.namelist():
            ElementTree.fromstring(z.read(part))  # each part is XML
        sheet = ElementTree.fromstring(z.read("xl/worksheets/sheet1.xml"))
    out = []
    for row in sheet.iterfind(".//m:row", NS):
        line = []
        for c in row.iterfind("m:c", NS):
            text = c.find("m:is/m:t", NS)
            number = c.find("m:v", NS)
            line.append((c.get("r", ""), c.get("t") or c.get("s") or "",
                         (text.text or "") if text is not None else (number.text or "") if number is not None else ""))
        out.append(line)
    return out


def values(body: bytes) -> list[dict[str, str]]:
    """Each row by the heading of its column."""
    rows = cells(body)
    heads = {re.sub(r"\d", "", ref): text for ref, _, text in rows[0]}
    return [{heads[re.sub(r"\d", "", ref)]: text for ref, _, text in row} for row in rows[1:]]


@pytest.mark.parametrize(("index", "ref"), [(0, "A"), (25, "Z"), (26, "AA"), (51, "AZ"), (52, "BA")])
def test_a_column_goes_by_its_letters(index: int, ref: str) -> None:
    assert xlsx.letters(index) == ref


def test_each_cell_is_what_it_is_and_a_text_is_never_a_formula() -> None:
    at = datetime(2026, 12, 25, 18, 30, tzinfo=ZoneInfo("America/Bogota"))
    columns = [xlsx.Column("Texto"), xlsx.Column("Día", "moment"), xlsx.Column("Cuota", "price"), xlsx.Column("Nada")]
    body = xlsx.workbook("Mis [picks]: hoy/ayer, una hoja con un nombre muy largo", columns,
                         [('=HYPERLINK("http://x","<b>&\x07")', at, Decimal("1.85"), None), ("+1", None, Decimal("2"), "")])
    first, second = cells(body)[1:]
    assert first[0] == ("A2", "inlineStr", '=HYPERLINK("http://x","<b>&")'), "a text, whatever it starts with; no control character"
    # 46381 is 25 December 2026 in a sheet; 18:30 is 0.770833 of the day - the reader's own hour, not UTC's
    assert first[1] == ("B2", "2", "46381.7708333333")
    assert first[2] == ("C2", "3", "1.85") and len(first) == 3, "an empty cell is not written"
    assert second == [("A3", "inlineStr", "+1"), ("C3", "3", "2")]
    with zipfile.ZipFile(io.BytesIO(body)) as z:
        name = re.search(r'<sheet name="([^"]+)"', z.read("xl/workbook.xml").decode())
        sheet = z.read("xl/worksheets/sheet1.xml").decode()
    assert name and len(name.group(1)) <= 31 and not re.search(r"[\[\]:*?/\\]", name.group(1))
    assert 'state="frozen"' in sheet and '<autoFilter ref="A1:D3"/>' in sheet
    with pytest.raises(ValueError, match="another number of cells"):
        xlsx.workbook("x", columns, [("one",)])


@pytest.mark.parametrize("lang", ["es", "en"])
def test_the_words_are_the_pages(lang: words.Language) -> None:
    n = 0 if lang == "es" else 1
    markets, match, common, records = page(lang, "markets"), page(lang, "match"), page(lang, "common"), page(lang, "records")
    assert {k: v[n] for k, v in words.MARKETS.items()} == {k: markets["name"][k] for k in words.MARKETS}
    said = {f"{m}.{s}": text for m, by in markets["selection"].items() for s, text in by.items()}
    assert {k: v[n] for k, v in words.SELECTIONS.items()} == said
    assert {k: v[n] for k, v in words.CATALOGUE.items()} == match["catalog"]["market"]
    assert {k: v[n] for k, v in words.PERIODS.items()} == {k: match["catalog"]["period"][k] for k in ("1H", "2H")}
    answers = {f"{kind}.{s}": text for kind, by in match["catalog"]["selection"].items() if isinstance(by, dict) for s, text in by.items()}
    assert {k: v[n] for k, v in words.ANSWERS.items()} == answers
    assert words.DRAW[n] == common["draw"] and match["catalog"]["selection"]["htft"] == "{ht} / {ft}"
    assert {k: v[n] for k, v in words.SIDES.items()} == {"home": common["home"], "away": common["away"]}
    assert {k: v[n] for k, v in mypicks_sheet.RESULTS.items()} == records["status"]
    assert {k: v[n] for k, v in mypicks_sheet.ENDS.items()} == records["parlayStatus"]
    origin = records["mine"]["filters"]["origin"]
    assert {k: v[n] for k, v in mypicks_sheet.CHOSE.items()} == {"predigol_pick": origin["predigol"], "market": origin["mine"]}
    unnamed = records["mine"]["parlays"]
    assert mypicks_sheet.UNNAMED[n] == (unnamed["unnamed_one"], unnamed["unnamed_other"])
    assert mypicks_sheet.SHEETS["picks"][n] == records["mine"]["title"]
    heads = {c.heading for c in mypicks_sheet.PICKS[lang]}
    assert {records["mine"]["summary"]["units"], records["mine"]["filters"]["originLabel"]} <= heads


@pytest.mark.parametrize(("key", "chosen", "line", "es", "en"), [
    ("1X2", "Home", None, "Gana Junior", "Junior to win"), ("1X2", "Draw", "0", "Empate", "Draw"),
    ("OU", "Over", "2.50", "Más de 2,5 goles", "Over 2.5 goals"), ("OU", "Under", "1.00", "Menos de 1 gol", "Under 1 goal"),
    ("AH", "Away", "-0.75", "Cali {-}0,75", "Cali {-}0.75"), ("AH", "Home", "0.50", "Junior +0,5", "Junior +0.5"),
    ("AH", "Home", "0.00", "Junior 0", "Junior 0"), ("BTTS", "Yes", "0", "Ambos marcan: Sí", "Both teams score: Yes"),
    ("DC", "X2", "0", "Empate o Cali", "Draw or Cali"), ("corners_over_under.FT.match", "Over", "9.5", "Más de 9,5", "Over 9.5"),
    ("result_1x2.1H.match", "Away", "0", "Cali", "Cali"), ("half_time_full_time.FT.match", "Home/Draw", "0", "Junior / Empate", "Junior / Draw"),
    ("goals_odd_even.FT.match", "Odd", "0", "Impar", "Odd"), ("corners_double_chance.FT.match", "1X", "0", "Junior o empate", "Junior or draw"),
    ("highest_scoring_half.FT.match", "2nd Half", "0", "2.º tiempo", "2nd half"), ("result_asian_handicap.1H.match", "Home", "-0.5", "Junior {-}0,5", "Junior {-}0.5"),
    ("goals_btts.1H.match", "Yes", "0", "Sí", "Yes"), ("half_time_full_time.FT.match", "Home", "0", "Home", "Home"),
    ("nobody_named_it.FT.match", "Exactly 3", "0", "Exactly 3", "Exactly 3"),
    ("goals_exact_score.FT.match", "2:1", "0", "2-1", "2-1"), ("goals_exact_score.FT.match", "Any other", "0", "Any other", "Any other"),
    ("result_european_handicap.FT.match", "Home", "-1", "Junior {-}1", "Junior {-}1"),
    ("result_european_handicap.FT.match", "Draw", "-1", "Empate (Junior {-}1)", "Draw (Junior {-}1)"),
    ("result_european_handicap.FT.match", "Away", "-1", "Cali +1", "Cali +1"), ("fouls_1x2.FT.match", "Away", "0", "Cali", "Cali"),
])
def test_a_selection_reads_as_in_mis_picks(key: str, chosen: str, line: str | None, es: str, en: str) -> None:
    at = None if line is None else Decimal(line)
    # {-}: the page's true minus, not a hyphen
    assert words.selection(key, chosen, at, home="Junior", away="Cali", lang="es") == es.replace("{-}", words.MINUS)
    assert words.selection(key, chosen, at, home="Junior", away="Cali", lang="en") == en.replace("{-}", words.MINUS)


def test_a_market_of_the_catalogue_says_its_team_and_its_half() -> None:
    assert words.market("corners_over_under.FT.match", "es") == "Más/menos córners"
    assert words.market("corners_over_under.1H.home", "es") == "Más/menos córners · Local · 1.er tiempo"
    assert words.market("nobody_named_it.2H.match", "en") == "Other market · 2nd half"
    # the result of a half is not the final one (UX-524)
    assert words.market("result_1x2.FT.match", "es") == "Resultado final (1X2)"
    assert words.market("result_1x2.1H.match", "es") == "Resultado (1X2) · 1.er tiempo"
    assert words.market("result_1x2.2H.match", "en") == "Result (1X2) · 2nd half"


ROW: dict[str, Any] = {
    "kickoff_at": KICKOFF, "competition": "Premier League", "country": "Egypt", "home": "South Korea", "away": "Junior", "home_national": True,
    "away_national": None, "market_key": "OU", "selection": "Over", "line": Decimal("2.50"), "origin": "market", "odds": Decimal("1.850"),
    "bookmaker": "Bet365", "user_odds": Decimal("1.90"), "status": "HALF_WIN", "profit_units": Decimal("0.4500"), "p_close": Decimal("0.5400"),
    "saved_at": KICKOFF - timedelta(hours=6), "settled_at": KICKOFF + timedelta(hours=2),
}


def test_the_picks_of_a_reader_in_their_language_with_their_hours(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(mypicks_sheet, "fetch_all", lambda *_: [ROW, {**ROW, "country": "World", "user_odds": None, "p_close": None}])

    def made(language: str, clock: str) -> bytes:
        return mypicks_sheet.picks(None, user_id=1, flt=PickFilter(), tz="America/Bogota", language=language, time_format=clock)  # type: ignore[arg-type]

    es = values(made("es", "24h"))
    assert es[0] == {
        "Fecha del partido": "46381.7708333333", "Liga": "Premier League de Egipto", "País": "Egipto", "Local": "Corea del Sur", "Visitante": "Junior",
        "Mercado": "Más/Menos goles", "Selección": "Más de 2,5 goles", "Quién lo eligió": "Tú", "Cuota mostrada": "1.850", "Casa": "Bet365",
        "Tu cuota": "1.90", "Resultado": "Medio ganado", "Unidades": "0.4500", "Valor de línea": "0.0260", "Guardado": "46381.5208333333",
        "Terminó": "46381.8541666667"}
    assert "País" not in es[1] and "Tu cuota" not in es[1] and "Valor de línea" not in es[1]
    en = values(made("en", "12h"))[0]
    assert (en["League"], en["Country"], en["Home"], en["Selection"], en["Result"]) == (
        "Premier League (Egypt)", "Egypt", "South Korea", "Over 2.5 goals", "Half won")
    for language, clock, form in (("es", "24h", "dd/mm/yyyy hh:mm"), ("es", "12h", "dd/mm/yyyy h:mm AM/PM"), ("en", "24h", "d mmm yyyy hh:mm")):
        with zipfile.ZipFile(io.BytesIO(made(language, clock))) as z:
            assert f'formatCode="{form}"' in z.read("xl/styles.xml").decode()


def test_the_parlays_one_line_per_selection(monkeypatch: pytest.MonkeyPatch) -> None:
    leg = {**ROW, "id": 7, "name": None, "created_at": KICKOFF - timedelta(days=1), "combined_odds": Decimal("3.42"), "status": "PARTIAL_VOID",
           "leg_no": 2, "leg_status": "PUSH", "market_key": "DC", "selection": "1X", "line": Decimal(0)}
    monkeypatch.setattr(mypicks_sheet, "fetch_all", lambda *_: [leg])
    row = values(mypicks_sheet.parlays(None, user_id=1, tz="America/Bogota", language="es", time_format="24h"))[0]  # type: ignore[arg-type]
    assert (row["Parlay"], row["Resultado"], row["N.º"], row["Selección"], row["Resultado de la selección"], row["Cuota combinada"]) == (
        "Parlay de 1 selección", "Ganado con parciales o anuladas", "2", "Corea del Sur o empate", "Devuelto", "3.42")


def test_a_womens_side_goes_by_the_name_the_page_gives_it() -> None:
    """UX-550: «Arsenal W» is what is stored, and nobody's words."""
    match = {"home": "Arsenal W", "home_national": None, "away": "Germany W", "away_national": True}
    said = {lang: [mypicks_sheet._side(match, side, lang) for side in ("home", "away")] for lang in ("es", "en")}
    assert said == {"es": ["Arsenal Femenino", "Alemania Femenina"], "en": ["Arsenal Women", "Germany W"]}
