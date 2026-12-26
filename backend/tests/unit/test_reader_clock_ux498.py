"""What PrediGol sends outside the page speaks as the page does (UX-498): the hour with the reader's clock, the zone by its city as it is
written in their language, a national side by its country's name, and the end of a parlay with the words of Mis picks."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from zoneinfo import available_timezones

import pytest

from fbi.messaging import push_texts as texts
from fbi.messaging.clock import CITIES_ES, Locale, TimeFormat, hour, time_format_of, zone_label
from fbi.messaging.templates import TEMPLATES, render

LOCALES = Path(__file__).resolve().parents[3] / "web" / "src" / "locales"
KICKOFF = datetime(2026, 12, 26, 23, 30, tzinfo=UTC)
NBSP = "\u00a0"


@pytest.mark.parametrize(("at", "day", "twelve"), [
    ((0, 5), "00:05", "12:05 am"), ((1, 0), "01:00", "1:00 am"), ((11, 59), "11:59", "11:59 am"), ((12, 0), "12:00", "12:00 pm"),
    ((13, 5), "13:05", "1:05 pm"), ((23, 30), "23:30", "11:30 pm"),
])
def test_an_hour_is_written_as_the_page_writes_it(at: tuple[int, int], day: str, twelve: str) -> None:
    local = datetime(2026, 12, 25, *at, tzinfo=UTC)
    assert hour(local, "24h") == day
    assert hour(local, "12h") == twelve.replace(" ", NBSP), "the hour and its half never apart"


def test_a_reader_without_the_choice_reads_24_hours() -> None:
    assert [time_format_of(v) for v in ("12h", "24h", None, "", "h12")] == ["12h", "24h", "24h", "24h", "24h"]


def test_the_zone_goes_by_its_city_as_it_is_written_in_the_readers_language() -> None:
    assert zone_label("America/Bogota", "es") == "hora de Bogotá"
    assert zone_label("America/Mexico_City", "es") == "hora de Ciudad de México"
    assert zone_label("America/Argentina/Cordoba", "es") == "hora de Córdoba"
    assert zone_label("America/Santo_Domingo", "es") == "hora de Santo Domingo", "written the same: no line of its own"
    assert zone_label("America/New_York", "en") == "New York time"
    assert zone_label("UTC", "es") == "hora UTC"
    cities = {z.rsplit("/", 1)[-1] for z in available_timezones()}
    assert set(CITIES_ES) <= cities, "a city no zone has is never read"
    assert all(es != city.replace("_", " ") for city, es in CITIES_ES.items())


def test_an_e_mail_says_the_hour_with_the_readers_clock() -> None:
    params = dict(TEMPLATES["new_sign_in"].sample)
    day = render("new_sign_in", "es", params, {"name": "Ana"}, zone="America/Bogota")
    twelve = render("new_sign_in", "es", params, {"name": "Ana"}, zone="America/Bogota", time_format="12h")
    assert "25 de octubre de 2026, 13:05 (hora de Bogotá)" in day.text
    assert f"25 de octubre de 2026, 1:05{NBSP}pm (hora de Bogotá)" in twelve.text
    # the moment a one-use link expires too
    until = datetime(2026, 12, 27, 18, 5, tzinfo=UTC)
    link = render("invitation", "es", dict(TEMPLATES["invitation"].sample), {"name": "Ana"}, zone="America/Bogota", time_format="12h",
                  link="x" * 43, until=until)
    assert f"27 de diciembre de 2026, 1:05{NBSP}pm (hora de Bogotá)" in link.text


def test_the_line_ups_notice_says_when_it_starts_with_the_readers_clock() -> None:
    def body(at: datetime, locale: Locale, time_format: TimeFormat) -> str:
        return texts.lineups("A", "B", at, "America/Bogota", locale, time_format).body.replace(NBSP, " ")

    assert body(KICKOFF, "es", "24h") == "Empieza a las 18:30."
    assert body(KICKOFF, "es", "12h") == "Empieza a las 6:30 pm."
    assert body(KICKOFF, "en", "12h") == "Kick-off at 6:30 pm."
    one = datetime(2026, 12, 26, 18, 0, tzinfo=UTC)
    assert body(one, "es", "12h") == "Empieza a la 1:00 pm." and body(one, "es", "24h") == "Empieza a las 13:00."


def test_a_national_side_goes_by_its_countrys_name_and_a_club_by_its_own() -> None:
    assert texts.team("South Korea", national=True, locale="es") == "Corea del Sur"
    assert texts.team("Colombia", national=True, locale="es") == "Colombia"
    assert texts.team("South Korea", national=True, locale="en") == "South Korea"
    assert texts.team("England Boys Club", national=False, locale="es") == "England Boys Club"


@pytest.mark.parametrize("locale", ["es", "en"])
def test_how_a_parlay_or_a_pick_ended_is_said_as_in_mis_picks(locale: Locale) -> None:
    page = json.loads((LOCALES / locale / "records.json").read_text(encoding="utf-8"))
    # one that won without all its selections says «Ganado», and why in its line (UX-517)
    assert {code: words[locale] for code, words in texts.PARLAY_WORD.items()} == {
        code: page["parlayStatus"]["WON" if code == "PARTIAL_VOID" else code] for code in texts.PARLAY_WORD}
    said = {code: words[locale] for code, words in texts.RESULT_WORD.items()}
    assert said == {code: page["status"][code] for code in said}
