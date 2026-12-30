"""The rules of the readers' notices that need no database (plan UX, B7; section 34): the quiet hours in the reader's zone,
their day, the switch, the categories and limits, and the words of every notice in both languages - short, without a
price or an amount, opening a page of PrediGol."""

from __future__ import annotations

import re
from datetime import UTC, datetime

import pytest

from fbi.api.contracts import push as contract
from fbi.customer import push
from fbi.messaging import push_texts as texts
from fbi.messaging.clock import Locale

URL = re.compile(r"^/([A-Za-z0-9_?=&#.-][A-Za-z0-9/_?=&#.-]{0,198})?$")
"""customer.push_notices.url (migration 0104)."""
KEY = re.compile(r"^[a-z_]+:[A-Za-z0-9:_-]{1,100}$")


@pytest.mark.parametrize(("utc", "zone", "until"), [
    ("2026-10-27T02:59:00", "America/Bogota", None),                   # 21:59 Bogotá: not yet quiet
    ("2026-10-27T03:00:00", "America/Bogota", "2026-10-27T13:00:00"),  # 22:00 Bogotá: until 08:00
    ("2026-10-27T10:30:00", "America/Bogota", "2026-10-27T13:00:00"),  # 05:30 Bogotá
    ("2026-10-27T13:00:00", "America/Bogota", None),                   # 08:00 Bogotá: over
    ("2026-10-27T22:30:00", "Europe/Madrid", "2026-10-28T07:00:00"),   # 23:30 Madrid (UTC+1)
    ("2026-10-27T15:00:00", "Not/AZone", None),                        # a zone it cannot read: Bogotá's (10:00)
])
def test_the_quiet_hours_are_22_to_08_in_the_readers_zone(utc: str, zone: str, until: str | None) -> None:
    at = datetime.fromisoformat(utc).replace(tzinfo=UTC)
    got = push.quiet_until(at, zone)
    assert got == (datetime.fromisoformat(until).replace(tzinfo=UTC) if until else None)


def test_the_readers_day_is_theirs() -> None:
    at = datetime(2026, 10, 28, 3, 30, tzinfo=UTC)  # 22:30 of the 27th in Bogotá
    assert push.local_day(at, "America/Bogota").isoformat() == "2026-10-27"
    start, end = push.day_bounds(push.local_day(at, "America/Bogota"), "America/Bogota")
    assert (start.isoformat(), end.isoformat()) == ("2026-10-27T05:00:00+00:00", "2026-10-28T05:00:00+00:00")


@pytest.mark.parametrize(("value", "on"), [(None, True), ("", True), ("1", True), ("on", True), ("0", False),
                                           ("off", False), ("maybe", False)])
def test_the_switch_is_on_until_the_owner_says_otherwise(monkeypatch: pytest.MonkeyPatch, value: str | None,
                                                         on: bool) -> None:
    if value is None:
        monkeypatch.delenv(push.SWITCH, raising=False)
    else:
        monkeypatch.setenv(push.SWITCH, value)
    assert push.enabled() is on


def test_without_the_owners_key_nothing_is_offered(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(push.SWITCH, raising=False)
    monkeypatch.delenv("FBI_VAPID_PRIVATE_KEY", raising=False)
    monkeypatch.setattr("fbi.messaging.push.environment", lambda: {})
    assert push.enabled() and not push.available()


def test_the_plans_categories_and_limits() -> None:
    assert push.CATEGORIES == ("result", "goals", "lineup", "digest", "picks", "pools", "account")
    assert push.CAPPED == ("result", "lineup", "digest", "picks", "pools") and push.DAILY_CAP == 3
    assert push.ANY_HOUR == ("reminder", "goals", "test")
    assert (push.QUIET_START.hour, push.QUIET_END.hour) == (22, 8)
    assert push.ALERT_MINUTES == (15, 30, 60) and push.ALERT_AHEAD.days == 7
    assert push.RETENTION.days == 90


def test_every_category_reaches_the_page_with_its_switch() -> None:
    """A category the API does not say has no switch in Perfil: from 28 to 30 Dec 2026 nobody could leave the notices of «La polla» (UX-593)."""
    assert set(contract.PushCategories.model_fields) == set(push.CATEGORIES) == set(contract.PushCategoriesIn.model_fields)
    every = {c: c != "pools" for c in push.CATEGORIES}
    assert contract.PushCategories(**every).model_dump() == every


KICKOFF = datetime(2026, 10, 27, 23, 30, tzinfo=UTC)
PARLAYS: tuple[tuple[str, list[str]], ...] = (
    ("WON", ["WIN", "WIN", "WIN"]), ("LOST", ["WIN", "LOSS", "PENDING"]), ("LOST", ["WIN", "LOSS", "WIN"]), ("LOST", ["HALF_LOSS", "HALF_LOSS"]),
    ("VOID", ["VOID", "PUSH"]), ("PARTIAL_VOID", ["WIN", "HALF_WIN"]), ("PARTIAL_VOID", ["WIN", "WIN", "PUSH"]),
    ("PARTIAL_VOID", ["WIN", "VOID", "PUSH"]), ("PARTIAL_VOID", ["WIN", "WIN", "HALF_LOSS"]))


def every_notice(locale: Locale) -> list[texts.Words]:
    return [
        *(texts.pick_result(s, "Más de 2,5 goles" if locale == "es" else "Over 2.5 goals", "Atlético Nacional", "Millonarios",
                            texts.Score(3, 1), locale) for s in texts.RESULT_WORD),
        texts.pick_result("WIN", "Empate" if locale == "es" else "Draw", "Atlético Nacional", "Millonarios", texts.Score(1, 1, extra=True), locale),
        texts.pick_result("VOID", "Empate" if locale == "es" else "Draw", "Atlético Nacional", "Millonarios", None, locale),
        *(texts.parlay_result(s, "El del sábado" if locale == "es" else "Saturday's", legs, locale) for s, legs in PARLAYS),
        texts.parlay_result("WON", None, ["WIN", "WIN"], locale),
        texts.lineups("Atlético Nacional", "Millonarios", KICKOFF, "America/Bogota", locale),
        *(texts.goal("Atlético Nacional", "Millonarios", (1, 0), "Atlético Nacional", theirs=theirs, elapsed=45, extra=2, locale=locale) for theirs in (True, False)),
        texts.goal_taken_back("Atlético Nacional", "Millonarios", (0, 0), elapsed=71, extra=None, locale=locale),
        *(texts.match_over("Atlético Nacional", "Millonarios", (2, 2), pens, locale) for pens in (None, (4, 3), (3, 4))),
        *(texts.reminder(m, "Atlético Nacional", "Millonarios", locale) for m in push.ALERT_MINUTES),
        *(texts.digest(teams, "Atlético Nacional", "Millonarios", others, KICKOFF, "America/Bogota", locale)
          for teams, others in (([], 0), (["Millonarios"], 1), (["Atlético Nacional", "Millonarios"], 5), (["A", "B", "C"], 9))),
        *(texts.picks_today(n, "Atlético Nacional", "Millonarios", KICKOFF, "America/Bogota", locale) for n in (1, 3)),
        *(texts.membership_ends(trial=trial, today=today, locale=locale) for trial in (False, True) for today in (False, True)),
        texts.new_sign_in("Chrome en Android" if locale == "es" else "Chrome on Android", locale),
        texts.test_notice(locale),
    ]


LINE = re.compile(r"(Más|Menos) de \d+,\d+ goles|(Over|Under) \d+\.\d+ goals")
"""The only figure with decimals a notice says: the line of the selection, which is its name."""


def test_every_notice_has_its_words_in_both_languages_short_and_without_a_price_or_an_amount() -> None:
    es, en = every_notice("es"), every_notice("en")
    assert len(es) == len(en)
    for a, b in zip(es, en, strict=True):
        assert a != b, "each language its own words"
        for w in (a, b):
            assert 1 <= len(w.title) <= 120 and 1 <= len(w.body) <= 300, w
            assert not re.search(r"\$|COP|USD|€|\bcuota\b|\bodds\b|\bapuesta\b|\bbet\b|\d+[.,]\d+",
                                 LINE.sub("", f"{w.title} {w.body}"), re.IGNORECASE), w


def test_how_a_result_ended_is_read_back_from_its_own_title() -> None:
    """«Avisos» draws it as Mis picks does (UX-517) and the notice keeps no code: every title this file writes says it, in both languages."""
    for locale in ("es", "en"):
        for status in texts.RESULT_WORD:
            assert texts.outcome_of(texts.pick_result(status, "X", "A", "B", None, locale).title) == status
        ends = {s: texts.outcome_of(texts.parlay_result(s, "Domingo: el bueno", ["WIN", "PUSH"], locale).title) for s in texts.PARLAY_WORD}
        assert ends == {"WON": "WIN", "LOST": "LOSS", "VOID": "VOID", "PARTIAL_VOID": "WIN"}
    # the notices of before, that stay thirty days
    assert [texts.outcome_of(t) for t in ("Perdido: tu parlay «Locura»", "Con patas anuladas: tu parlay", "Won: your pick of A\u2013B",
                                          "Ganado con parciales o anuladas: tu parlay")] == ["LOSS", "WIN", "WIN", "WIN"]
    assert texts.outcome_of("Ya hay alineaciones: A\u2013B") is None


def test_the_words_say_what_happened() -> None:
    won = texts.pick_result("WIN", "Más de 2,5 goles", "Nacional", "Millonarios", texts.Score(3, 1), "es")
    assert (won.title, won.body) == ("Ganado · Más de 2,5 goles", "Nacional 3\u20131 Millonarios.")
    extra = texts.pick_result("LOSS", "Nacional to win", "Nacional", "Millonarios", texts.Score(1, 1, extra=True), "en")
    assert (extra.title, extra.body) == ("Lost · Nacional to win", "Nacional 1\u20131 Millonarios after 90 minutes.")
    void = texts.pick_result("VOID", "Empate", "Nacional", "Millonarios", None, "es")
    assert (void.title, void.body) == ("Anulado · Empate", "Nacional\u2013Millonarios. No suma ni resta.")
    said = [texts.parlay_result(s, None, legs, "es").body for s, legs in PARLAYS]
    assert said == ["Acertó 3 de 3 selecciones.", "Falló 1 de 3 selecciones.", "Acertó 2 de 3 selecciones.", "Acertó 0 de 2 selecciones.",
                    "No suma ni resta.", "Acertó 2 de 2 selecciones, alguna a medias.", "Acertó 2 de 3 selecciones; la otra se devolvió.",
                    "Acertó 1 de 3 selecciones; las otras 2 se devolvieron.", "Acertó 2 de 3 selecciones; alguna quedó a medias."]
    assert texts.parlay_result("PARTIAL_VOID", "Domingo", ["WIN", "PUSH"], "es").title == "Ganado · Tu parlay «Domingo»"
    assert texts.lineups("A", "B", KICKOFF, "America/Bogota", "es").body == "Empieza a las 18:30."
    # when, before which match: a locked phone cuts a long title at its end
    assert texts.reminder(30, "A", "B", "es").title == "En 30 minutos: A\u2013B"
    assert texts.reminder(60, "A", "B", "es").title == "En 1 hora: A\u2013B"
    today = texts.digest(["B"], "A", "B", 2, KICKOFF, "America/Bogota", "es")
    assert (today.title, today.body) == ("Hoy juega B", "A\u2013B, a las 18:30. Y 2 partidos más de lo que sigues.")
    assert texts.digest([], "A", "B", 0, KICKOFF, "America/Bogota", "es") == texts.Words(
        "Hoy hay partidos de tus ligas", "A\u2013B, a las 18:30.")
    assert texts.picks_today(1, "A", "B", KICKOFF, "America/Bogota", "es") == texts.Words("Hoy hay un pick", "A\u2013B, a las 18:30.")
    assert texts.picks_today(3, "A", "B", KICKOFF, "America/Bogota", "es") == texts.Words("Hoy hay 3 picks", "El primero: A\u2013B, a las 18:30.")
    assert texts.membership_ends(trial=False, today=True, locale="es").title == "Tu membresía termina hoy"
    assert texts.locale_of("en-GB") == "en" and texts.locale_of(None) == "es" and texts.locale_of("es") == "es"


@pytest.mark.parametrize("url", ["/matches/123#postmatch", "/matches/123#lineups", "/matches/123", "/my-picks", "/my-picks#parlay-123", "/home", "/picks",
                                 "/profile#membership", "/profile#security", "/profile#notifications"])
def test_every_page_a_notice_opens_is_one_the_queue_accepts(url: str) -> None:
    assert URL.fullmatch(url) and push.PAGE.fullmatch(url)
    assert URL.pattern == push.PAGE.pattern, "the queue checks what the table checks"


@pytest.mark.parametrize("url", ["//evil.example/x", "https://evil.example", "matches/1", "/x y", "/" + "a" * 200,
                                 "/\\evil.example", "javascript:alert(1)"])
def test_a_notice_never_opens_another_site(url: str) -> None:
    assert not URL.fullmatch(url) and not push.PAGE.fullmatch(url)


@pytest.mark.parametrize("key", ["result:pick:123", "result:parlay:9", "lineup:456", "reminder:456:30", "digest:2026-10-27", "picks:2026-10-27",
                                 "account:membership:12", "account:sign_in:Ab_9-xY", "test:1793065148099"])
def test_every_deduplication_key_is_one_the_queue_accepts(key: str) -> None:
    assert KEY.fullmatch(key)
