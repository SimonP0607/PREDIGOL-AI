"""The rules of the readers' notices that need no database (plan UX, B7; section 34; UX-594): the quiet hours in the reader's zone,
how much each level tells and of which team, their day, the switch, the categories and limits, and the words of every notice in both
languages - short, without a price or an amount, opening a page of PrediGol."""

from __future__ import annotations

import re
from datetime import UTC, date, datetime, time
from typing import Final, get_args

import pytest

from fbi.api.contracts import push as contract
from fbi.api.services import reading
from fbi.customer import push
from fbi.messaging import push_jobs
from fbi.messaging import push_texts as texts
from fbi.messaging.clock import Locale
from fbi.messaging.match_events import Goal, SentOff

OUTCOMES: Final[tuple[texts.Outcome, ...]] = ("WIN", "LOSS", "VOID")
URL = re.compile(r"^/([A-Za-z0-9_?=&#.-][A-Za-z0-9/_?=&#.-]{0,198})?$")
"""customer.push_notices.url (migration 0104)."""
KEY = re.compile(r"^[a-z_]+:[A-Za-z0-9:_-]{1,100}$")


@pytest.mark.parametrize(("utc", "zone", "until"), [
    ("2026-10-27T02:59:00", "America/Bogota", None),                   # 21:59 Bogotá: not yet quiet
    ("2026-10-27T03:00:00", "America/Bogota", "2026-10-27T12:00:00"),  # 22:00 Bogotá: until 07:00
    ("2026-10-27T10:30:00", "America/Bogota", "2026-10-27T12:00:00"),  # 05:30 Bogotá
    ("2026-10-27T12:00:00", "America/Bogota", None),                   # 07:00 Bogotá: over
    ("2026-10-27T22:30:00", "Europe/Madrid", "2026-10-28T06:00:00"),   # 23:30 Madrid (UTC+1)
    ("2026-10-27T15:00:00", "Not/AZone", None),                        # a zone it cannot read: Bogotá's (10:00)
])
def test_the_quiet_hours_are_22_to_07_in_the_readers_zone(utc: str, zone: str, until: str | None) -> None:
    at = datetime.fromisoformat(utc).replace(tzinfo=UTC)
    got = push.quiet_until(at, zone)
    assert got == (datetime.fromisoformat(until).replace(tzinfo=UTC) if until else None)


@pytest.mark.parametrize(("start", "end", "local", "until"), [
    ("23:30", "06:15", "23:29", None), ("23:30", "06:15", "23:30", "06:15"), ("23:30", "06:15", "06:14", "06:15"), ("23:30", "06:15", "06:15", None),
    ("13:00", "15:00", "14:59", "15:00"), ("13:00", "15:00", "15:00", None), ("13:00", "15:00", "03:00", None),  # a nap, and the night open
    ("08:00", "08:00", "08:00", None), ("08:00", "08:00", "02:00", None)])  # from an hour to the same one: none
def test_the_hours_a_reader_chose(start: str, end: str, local: str, until: str | None) -> None:
    zone = push.zone_of("America/Bogota")
    at = datetime.combine(date(2026, 12, 30), time.fromisoformat(local), tzinfo=zone)
    got = push.quiet_until(at.astimezone(UTC), "America/Bogota", push.Quiet(time.fromisoformat(start), time.fromisoformat(end)))
    assert (None if got is None else got.astimezone(zone).strftime("%H:%M")) == until
    assert got is None or 0 < (got - at).total_seconds() < 86_400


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
    assert push.OF_A_TEAM == ("lineup", "start", "goals", "reds", "half", "end", "story")
    assert (*push.OF_A_TEAM, "saved_goals", "result", "picks", "pools", "challenge", "digest", "account") == push.CATEGORIES
    assert set(get_args(push.Category)) == {*push.CATEGORIES, "change", "security", "reminder", "test"}
    assert push.ANY_HOUR == ("reminder", "test", "start", "goals", "reds", "half", "end", "saved_goals")
    assert (push.NIGHT.start.hour, push.NIGHT.end.hour) == (22, 7)
    assert push.ALERT_MINUTES == (15, 30, 60) and push.ALERT_AHEAD.days == 7
    assert push.RETENTION.days == 90


def test_what_each_level_tells() -> None:
    """«Lo importante» is what a new reader starts with: what the owner's board of 30 Dec 2026 marks «De entrada»."""
    important, everything = push.Choices(), push.Choices("all")
    assert {c for c, on in important.shown().items() if not on} == {"start", "half", "story", "challenge", "digest"}
    assert all(everything.shown().values()) and push.Choices("all", frozenset({"goals"})).wants("goals"), "what «Elijo yo» left out says nothing under the others"
    mine = push.Choices("mine", frozenset({"goals", "picks"}))
    assert {c for c, on in mine.shown().items() if not on} == {"goals", "picks"}
    for level in (important, everything, mine):
        assert all(level.wants(c) for c in ("reminder", "test", "security")), "a bell they rang, their own test and their security are always told"
    assert push.topic_of("change") == "lineup" and push.topic_of("goals") == "goals"


def test_of_one_team_the_closest_choice_wins() -> None:
    mine = push.Choices("mine", frozenset({"goals", "story", "start", "half"}))
    assert push.team_topics(mine, notify=True, notices=None) == {"lineup", "reds", "end"}, "as of the others"
    assert push.team_topics(mine, notify=True, notices=["goals"]) == {"goals"}, "more of this one, or less"
    assert push.team_topics(push.Choices("all"), notify=False, notices=["goals"]) == frozenset(), "nothing of it"


def test_the_chronicles_told_are_the_ones_a_reader_is_shown() -> None:
    assert set(push_jobs.STORY_VERSIONS) == {reading.NARRATIVE_VERSION, reading.BASIC_NARRATIVE_VERSION}


def test_every_category_reaches_the_page_with_its_switch() -> None:
    """A category the API does not say has no switch in Perfil: from 28 to 30 Dec 2026 nobody could leave the notices of «La polla» (UX-593)."""
    assert tuple(contract.PushCategories.model_fields) == push.CATEGORIES == tuple(contract.PushCategoriesIn.model_fields)
    assert get_args(contract.Level) == push.LEVELS and get_args(contract.TeamTopic) == push.OF_A_TEAM and get_args(contract.TeamMode) == get_args(push.Mode)
    assert set(get_args(contract.InboxItem.model_fields["category"].annotation)) == set(push.INBOX_FILTERS["all"])
    assert set(push.INBOX_FILTERS["all"]) == {c for k in ("picks", "matches", "account") for c in push.INBOX_FILTERS[k]}, "each notice is under one of the filters"
    every = {c: c != "pools" for c in push.CATEGORIES}
    assert contract.PushCategories(**every).model_dump() == every


KICKOFF = datetime(2026, 10, 27, 23, 30, tzinfo=UTC)
NOW = datetime(2026, 10, 27, 13, 0, tzinfo=UTC)
GOALS = (Goal("home", 34, None, "C. Moreno"), Goal("away", 57, None, "A. Castro"), Goal("home", 78, None, "C. Moreno"))
ODD = (Goal("home", 12, None, "L. Peña", "penalty"), Goal("home", 90, 3, "D. Rojas", "own"))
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
        *(texts.started("Atlético Nacional", "Millonarios", told=told, locale=locale) for told in (True, False)),
        *(texts.goal("Atlético Nacional", "Millonarios", (2, 1), "home", theirs=theirs, at=at, scorers=scorers, saved=saved, locale=locale)
          for theirs in (True, False) for at in ("78'", None) for scorers in (GOALS, None) for saved in (True, False)),
        texts.goal_taken_back("Atlético Nacional", "Millonarios", (0, 0), "home", at="71'", locale=locale),
        *(texts.red_card("Atlético Nacional", "Millonarios", score, SentOff("away", 64, None, name), locale) for score in ((1, 1), None) for name in ("L. Herrera", None)),
        *(texts.half_time("Atlético Nacional", "Millonarios", score, scorers, locale) for score, scorers in (((2, 1), GOALS), ((2, 1), None), ((0, 0), []))),
        *(texts.match_over("Atlético Nacional", "Millonarios", (2, 2), pens, None, locale) for pens in (None, (4, 3), (3, 4))),
        *(texts.hour_changed("Atlético Nacional", "Millonarios", KICKOFF, before, NOW, "America/Bogota", locale) for before in (NOW, None)),
        texts.put_off("Atlético Nacional", "Millonarios", locale),
        texts.story("Atlético Nacional", "Millonarios", KICKOFF, NOW, "America/Bogota", locale),
        *(texts.several_ended(picks, parlays, OUTCOMES[:picks + parlays], locale) for picks, parlays in ((3, 0), (0, 2), (1, 1), (2, 1))),
        texts.challenge(5, locale),
        *(texts.paid(until, "America/Bogota", locale) for until in (KICKOFF, None)),
        texts.answered(14, "el acceso a tu cuenta" if locale == "es" else "getting into your account", locale),
        *(texts.reminder(m, "Atlético Nacional", "Millonarios", locale) for m in push.ALERT_MINUTES),
        *(texts.digest(teams, "Atlético Nacional", "Millonarios", others, KICKOFF, "America/Bogota", locale)
          for teams, others in (([], 0), (["Millonarios"], 1), (["Atlético Nacional", "Millonarios"], 5), (["A", "B", "C"], 9))),
        *(texts.picks_today(n, "Atlético Nacional", "Millonarios", KICKOFF, "America/Bogota", locale) for n in (1, 3)),
        *(texts.pool_round([("La polla de la oficina", 2, 8), ("Los primos", 1, 5), ("La polla de PrediGol", 114, 1230), ("Otra", 3, 4)][:n], numbered=day, locale=locale)
          for n in (1, 2, 3, 4) for day in (True, False)),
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
        assert (a.line is None) == (b.line is None)
        for w in (a, b):
            assert 1 <= len(w.title) <= 120 and 1 <= len(w.body) <= 300 and (w.line is None or 1 <= len(w.line) <= 160), w
            assert "  " not in f"{w.title}|{w.body}|{w.line}" and not w.body.endswith(" "), w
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
    assert texts.pool_round([("La polla de la oficina", 2, 8)], numbered=True, locale="es") == texts.Words("Terminó la fecha: vas 2.º de 8", "En «La polla de la oficina».")
    assert texts.pool_round([("A", 3, 9)], numbered=False, locale="en") == texts.Words("Round over: you are 3rd of 9", "In “A”.")
    assert texts.picks_today(1, "A", "B", KICKOFF, "America/Bogota", "es") == texts.Words("Hoy hay un pick", "A\u2013B, a las 18:30.")
    assert texts.picks_today(3, "A", "B", KICKOFF, "America/Bogota", "es") == texts.Words("Hoy hay 3 picks", "El primero: A\u2013B, a las 18:30.")
    assert texts.membership_ends(trial=False, today=True, locale="es").title == "Tu membresía termina hoy"
    assert texts.locale_of("en-GB") == "en" and texts.locale_of(None) == "es" and texts.locale_of("es") == "es"


def test_a_match_from_beginning_to_end_as_the_owner_read_it() -> None:
    """The board he approved on 30 Dec 2026, word for word: «Un partido de tu equipo, de principio a fin»."""
    j, n = "Junior", "Nacional"
    es: Locale = "es"
    saturday, sunday = datetime(2027, 1, 17, 1, 20, tzinfo=UTC), datetime(2027, 1, 17, 21, 0, tzinfo=UTC)
    now = datetime(2027, 1, 12, 15, 0, tzinfo=UTC)

    def said(w: texts.Words) -> tuple[str, str]:
        return w.title, w.body.replace("\u202f", " ").replace("\u00a0", " ")
    goals = [Goal("home", 34, None, "C. Moreno"), Goal("away", 57, None, "A. Castro"), Goal("home", 78, None, "C. Moreno")]
    assert said(texts.hour_changed(j, n, sunday, saturday, now, "America/Bogota", es, "12h")) == (
        "Junior\u2013Nacional cambió de hora", "Ahora es el domingo 17 a las 4:00 pm. Antes: sábado 16, 8:20 pm.")
    assert said(texts.put_off(j, n, es)) == ("Aplazado: Junior\u2013Nacional", "Todavía no hay nueva fecha.")
    assert said(texts.lineups(j, n, saturday, "America/Bogota", es, "12h")) == ("Ya hay alineaciones: Junior\u2013Nacional", "Empieza a las 8:20 pm.")
    assert said(texts.started(j, n, told=True, locale=es)) == ("Empezó Junior\u2013Nacional", "Te avisamos de cada gol.")
    assert said(texts.goal(j, n, (1, 0), "home", theirs=True, at="34'", scorers=goals[:1], locale=es)) == ("¡Gol de Junior! 1\u20130", "C. Moreno, 34'.")
    assert said(texts.goal(j, n, (1, 1), "away", theirs=False, at="57'", scorers=goals[:2], locale=es)) == ("Gol de Nacional: 1\u20131", "A. Castro, 57'. Antes: C. Moreno 34'.")
    assert said(texts.goal(j, n, (2, 1), "home", theirs=True, at="78'", scorers=goals, locale=es)) == (
        "¡Gol de Junior! 2\u20131", "C. Moreno, 78'. Antes: C. Moreno 34' y A. Castro 57'.")
    assert said(texts.goal_taken_back(j, n, (1, 1), "home", at="71'", locale=es)) == ("Gol anulado: sigue 1\u20131", "Era de Junior, 71'.")
    assert said(texts.red_card(j, n, (1, 1), SentOff("home", 64, None, "L. Herrera"), es)) == ("Roja a L. Herrera, de Junior", "64'. Van 1\u20131.")
    assert said(texts.half_time(j, n, (1, 0), goals[:1], es)) == ("Descanso: Junior 1\u20130 Nacional", "C. Moreno 34'.")
    assert said(texts.match_over(j, n, (2, 1), None, goals, es)) == ("Terminó: Junior 2\u20131 Nacional", "C. Moreno 34' y 78'; A. Castro 57'.")
    assert said(texts.match_over(j, n, (0, 0), None, [], es)) == ("Terminó: Junior 0\u20130 Nacional", "Sin goles.")
    assert said(texts.goal("Genk", "Westerlo", (1, 0), "home", theirs=False, at="23'", scorers=[Goal("home", 23, None, "P. Janssen")], saved=True, locale=es)) == (
        "Gol de Genk: 1\u20130", "P. Janssen, 23'. Tienes un pick en este partido.")
    assert said(texts.several_ended(3, 0, ["WIN", "LOSS", "WIN"], es)) == ("Terminaron 3 de tus picks", "2 ganados y 1 perdido.")
    assert said(texts.challenge(5, es)) == ("El reto de hoy ya está", "¿Quién es? Tienes cinco intentos.")
    assert said(texts.paid(datetime(2027, 2, 14, 15, 0, tzinfo=UTC), "America/Bogota", es)) == ("Confirmamos tu pago", "Tu membresía va hasta el 14 de febrero.")
    assert said(texts.answered(14, "tu cuenta o tu membresía", es)) == ("Te respondimos", "Pregunta 14, sobre tu cuenta o tu membresía.")


def test_what_nobody_has_said_yet_is_not_said() -> None:
    """The score comes first and who scored it a moment later; an hour may be the one the league wrote until it shares the round out."""
    a, b = "Junior", "Nacional"
    es: Locale = "es"
    alone = texts.goal(a, b, (1, 0), "home", theirs=True, at="34'", scorers=None, locale=es)
    assert (alone.title, alone.body, alone.line) == ("¡Gol de Junior! 1\u20130", "Minuto 34.", "Gol de Junior")
    assert texts.goal(a, b, (1, 0), "home", theirs=True, at=None, scorers=None, locale=es).body == "Toca para ver el partido."
    odd = texts.goal(a, b, (2, 0), "home", theirs=True, at="90+3'", scorers=ODD, locale=es)
    assert odd.body == "D. Rojas (autogol), 90+3'. Antes: L. Peña 12' (penalti)."
    assert texts.match_over(a, b, (2, 0), None, ODD, es).body == "L. Peña 12' (penalti) y D. Rojas 90+3' (autogol)."
    assert texts.match_over(a, b, (2, 1), None, None, es).body == "Toca para ver los goles y las estadísticas."
    assert texts.hour_changed(a, b, KICKOFF, None, NOW, "America/Bogota", es) == texts.Words(
        "Junior\u2013Nacional ya tiene hora", "Es hoy a las 18:30.", "Ya tiene hora: hoy a las 18:30")
    won = texts.match_over(a, b, (2, 2), (3, 4), None, es)
    assert (won.title, won.body, won.line) == ("Nacional gana en penaltis", "2\u20132 con Junior, y 4\u20133 en los penaltis.", "Terminó 2\u20132, 3\u20134 en penaltis")
    many = [Goal("home", m, None, f"J{m}") for m in range(10, 70, 10)]
    assert texts.goal(a, b, (6, 0), "home", theirs=True, at="60'", scorers=many, locale=es).body == "J60, 60'. Antes: J20 20', J30 30', J40 40' y J50 50'."


@pytest.mark.parametrize("url", ["/matches/123#postmatch", "/matches/123#lineups", "/matches/123#analysis", "/matches/123", "/my-picks", "/my-picks#parlay-123", "/home",
                                 "/picks", "/reto", "/help/messages/14", "/profile#membership", "/profile#security", "/profile#notifications"])
def test_every_page_a_notice_opens_is_one_the_queue_accepts(url: str) -> None:
    assert URL.fullmatch(url) and push.PAGE.fullmatch(url)
    assert URL.pattern == push.PAGE.pattern, "the queue checks what the table checks"


@pytest.mark.parametrize("url", ["//evil.example/x", "https://evil.example", "matches/1", "/x y", "/" + "a" * 200,
                                 "/\\evil.example", "javascript:alert(1)"])
def test_a_notice_never_opens_another_site(url: str) -> None:
    assert not URL.fullmatch(url) and not push.PAGE.fullmatch(url)


@pytest.mark.parametrize("key", ["result:pick:123", "result:parlay:9", "lineup:456", "reminder:456:30", "digest:2026-10-27", "picks:2026-10-27",
                                 "goals:456:1793065148:2-1:home", "reds:456:away:64:0a1b2c3d", "end:456", "change:456:off:1793065148", "story:456", "challenge:2026-10-27",
                                 "account:payment:7", "account:answer:31", "account:membership:12", "account:sign_in:Ab_9-xY", "test:1793065148099"])
def test_every_deduplication_key_is_one_the_queue_accepts(key: str) -> None:
    assert KEY.fullmatch(key)
