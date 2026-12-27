"""BE-140 (plan PM, PM-11-10): the morning message of PrediGol's own Telegram channel - what it says, what it never says, when it leaves and
that it goes to the channel and to nobody else."""

from __future__ import annotations

import ast
import json
import re
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import pytest
from apps.worker import scheduler

from fbi.coverage.depth import Priority
from fbi.notify import channel_daily as cd
from fbi.notify.service import ChannelError
from fbi.ops import job_book

THURSDAY = date(2026, 12, 24)
FRIDAY = date(2026, 12, 25)
MORNING = datetime(2026, 12, 24, 13, 0, tzinfo=UTC)  # 08:00 in Bogotá
ORDER: dict[int, Priority] = {239: "P0", 13: "P1", 39: "P2", 61: "P2", 40: "P2"}
TELLS = re.compile(r"cuota|pick|apuesta|probab|pronóstic|favorit|parlay|\d\s*%|\d[.,]\d", re.I)
"""What the channel may not carry: a word of the markets, a percentage or a figure with decimals (a price)."""


def match(i: int, kickoff: datetime, home: str = "Everton", away: str = "Chelsea", *, status: str = "NS", league: int = 39,
          competition: str = "Premier League", country: str | None = "England", tier: int | None = 1, goals: tuple[int, int] | None = None,
          penalties: tuple[int, int] | None = None) -> cd.Match:
    return cd.Match(i, kickoff, status, home, away, league, competition, country, tier, goals, penalties)


AT_3PM = datetime(2026, 12, 24, 20, 0, tzinfo=UTC)
YESTERDAY = datetime(2026, 12, 23, 20, 0, tzinfo=UTC)


def test_the_message_of_a_day() -> None:
    day = cd.Day(THURSDAY, today=(
        match(1, AT_3PM),
        match(2, datetime(2026, 12, 25, 1, 0, tzinfo=UTC), "Millonarios", "Santa Fe", league=239, competition="Primera A", country="Colombia"),
        match(3, datetime(2026, 12, 24, 17, 30, tzinfo=UTC), "Arsenal", "Leeds"),
    ), yesterday=(match(4, YESTERDAY, "Lyon", "Nice", status="FT", league=61, competition="Ligue 1", country="France", goals=(2, 1)),))
    title, text = cd.compose(day, order=ORDER)
    assert title == "PrediGol · jueves 24 de diciembre"
    assert text == "\n".join([
        "HOY JUEGAN (hora de Colombia)", "",
        "Primera A (Colombia)", f"• 8:00 p. m. · Millonarios {cd.DASH} Santa Fe", "",
        "Premier League inglesa", f"• 12:30 p. m. · Arsenal {cd.DASH} Leeds", f"• 3:00 p. m. · Everton {cd.DASH} Chelsea", "", "",
        "ASÍ TERMINÓ AYER", "",
        "Ligue 1 francesa", "• Lyon 2-1 Nice", "", "",
        "Alineaciones, tablas y resultados en predigolai.com."])


def test_the_order_is_the_owners_then_the_leagues_suggested_in_colombia_then_the_division() -> None:
    names = [("Premier League", "England", 39, 1), ("Championship", "England", 40, 2), ("Ligue 1", "France", 61, 1), ("Primera A", "Colombia", 239, 1),
             ("CONMEBOL Libertadores", "World", 13, None), ("Anywhere", "Fiji", 9001, 2), ("Somewhere", "Fiji", 9000, 1)]
    day = cd.Day(THURSDAY, today=tuple(match(i, AT_3PM, league=league, competition=c, country=country, tier=tier)
                                       for i, (c, country, league, tier) in enumerate(names)))
    text = cd.compose(day, order=ORDER)[1]
    places = [text.index(name) for name in ("Primera A (Colombia)", "Copa Libertadores", "Premier League inglesa", "Ligue 1 francesa",
                                            "Championship inglesa", "Somewhere (Fiyi)", "Anywhere (Fiyi)")]
    assert places == sorted(places)


def test_how_each_match_of_today_is_told() -> None:
    said = {status: cd.today_line(match(1, AT_3PM, status=status, goals=(1, 1) if status in ("FT", "AET", "PEN") else None,
                                        penalties=(4, 3) if status == "PEN" else None)) for status in sorted(cd.SHOWN)}
    both = f"Everton {cd.DASH} Chelsea"
    assert said["NS"] == f"3:00 p. m. · {both}" and said["TBD"] == f"Hora por confirmar · {both}"
    assert said["PST"] == f"{both}, aplazado" and said["1H"] == said["SUSP"] == f"{both}, en juego"
    assert said["FT"] == "Everton 1-1 Chelsea, final" and said["PEN"] == "Everton 1-1 Chelsea (penales: 4-3), final"
    assert said["AET"] == "Everton 1-1 Chelsea (en el tiempo extra), final"


def test_the_hours_are_those_of_colombia() -> None:
    assert [cd.hour(datetime(2026, 12, 24, h, m, tzinfo=UTC)) for h, m in ((5, 0), (16, 59), (17, 5), (4, 30))] == [
        "12:00 a. m.", "11:59 a. m.", "12:05 p. m.", "11:30 p. m."]
    assert cd.day_of(datetime(2026, 12, 25, 4, 59, tzinfo=UTC)) == THURSDAY and cd.day_of(datetime(2026, 12, 25, 5, 0, tzinfo=UTC)) == FRIDAY


def test_the_names_are_the_ones_a_reader_uses() -> None:
    row = {"id": 1, "kickoff_at": AT_3PM, "status_short": "NS", "home": "Germany U21", "home_national": True, "away": "Spain", "away_national": False,
           "league": 5, "competition": "UEFA Nations League", "country": "World", "tier": None, "goals_home": 0, "goals_away": None, "pen_home": None,
           "pen_away": None}
    m = cd.match_of(row)
    assert (m.home, m.away, m.goals) == ("Alemania Sub-21", "Spain", None), "a national team in Spanish; a club that is called so, as it is called"
    assert cd.competition(m) == "Liga de Naciones de la UEFA"
    assert cd.competition(match(1, AT_3PM, competition="Cup", country="Nowhere")) == "Cup (Nowhere)"
    assert cd.competition(match(1, AT_3PM, competition="Some Trophy", country="World")) == "Some Trophy"
    assert cd.competition(match(1, AT_3PM, competition="Pro League", country="Saudi-Arabia")) == "Pro League (Arabia Saudí)"
    assert cd.competition(match(1, AT_3PM, competition="Copa Colombia", country="Colombia")) == "Copa Colombia", "the country once"


def test_a_saturday_that_does_not_fit_shows_whole_matches_and_counts_the_rest() -> None:
    long = "Universidad Autónoma de Nuevo León"
    day = cd.Day(date(2026, 12, 26), today=tuple(match(i, AT_3PM, long, long, competition=f"Liga {i // 3}", country=None, league=1000 + i // 3) for i in range(1240)),
                 yesterday=tuple(match(5000 + i, YESTERDAY, long, long, status="FT", goals=(1, 0)) for i in range(60)))
    title, text = cd.compose(day, order={})
    assert len(title) + 2 + len(text) <= cd.MAX_CHARS
    shown_today, shown_before = text.count(f"3:00 p. m. · {long}"), text.count(f"{long} 1-0 {long}")
    assert 1 <= shown_today <= cd.MAX_TODAY and 1 <= shown_before <= cd.MAX_YESTERDAY
    assert f"Y {1240 - shown_today:,}".replace(",", ".") + " partidos más hoy en predigolai.com." in text
    assert f"Y {60 - shown_before} partidos más de ayer en predigolai.com." in text


def test_a_full_round_of_one_league_does_not_leave_the_others_out() -> None:
    day = cd.Day(THURSDAY, today=(*(match(i, AT_3PM, league=40, competition="Championship", tier=2) for i in range(cd.MAX_LEAGUE + 1)),
                                  match(99, AT_3PM, "Lyon", "Nice", league=61, competition="Ligue 2", country="France", tier=2)))
    text = cd.compose(day, order=ORDER)[1]
    assert text.count("Everton") == cd.MAX_LEAGUE and "Ligue 2 (Francia)\n• 3:00 p. m. · Lyon" in text
    assert "Y 1 partido más hoy en predigolai.com." in text


def test_names_as_long_as_they_can_be_still_end_in_a_message() -> None:
    long = "x" * 240
    day = cd.Day(THURSDAY, today=tuple(match(i, AT_3PM, long, long) for i in range(9)),
                 yesterday=tuple(match(50 + i, YESTERDAY, long, long, status="FT", goals=(1, 0)) for i in range(20)))
    title, text = cd.compose(day, order=ORDER)
    assert len(title) + 2 + len(text) <= cd.MAX_CHARS and "Y 8 partidos más hoy" in text
    assert cd.compose(cd.Day(THURSDAY, today=(match(1, AT_3PM, "x" * 4000, "y"),)), order=ORDER)[1].startswith("HOY JUEGAN"), "it ends, whatever comes"


def test_a_day_without_matches_says_so() -> None:
    text = cd.compose(cd.Day(THURSDAY), order=ORDER)[1]
    assert "Hoy no hay partidos de las competiciones que sigue PrediGol." in text and "Ayer no hubo partidos" in text


def test_nothing_of_the_markets_is_ever_said() -> None:
    day = cd.Day(THURSDAY, today=(match(1, AT_3PM, "1. FC Köln", "Schalke 04"),), yesterday=(match(2, YESTERDAY, status="PEN", goals=(1, 1), penalties=(5, 4)),))
    title, text = cd.compose(day, order=ORDER)
    assert TELLS.search(title + text) is None
    assert TELLS.search("a 1,85") and TELLS.search("2.10") and TELLS.search("el 55 %"), "the test sees what it looks for"


def test_the_reading_names_only_core_and_the_module_imports_nothing_of_the_markets() -> None:
    assert set(re.findall(r"(?:FROM|JOIN)\s+(\w+)\.", cd.LOAD_SQL)) == {"core"}
    source = Path(cd.__file__).read_text(encoding="utf-8")
    imported = {n.module or "" for n in ast.walk(ast.parse(source)) if isinstance(n, ast.ImportFrom)}
    assert not [m for m in imported if m.startswith(("fbi.odds", "fbi.market", "fbi.picks", "fbi.models", "fbi.intel", "fbi.parlays", "fbi.ai", "fbi.decision"))]


def test_the_line_about_responsible_play_goes_on_fridays_and_is_the_apps() -> None:
    assert cd.RESPONSIBLE in cd.compose(cd.Day(FRIDAY), order=ORDER)[1] and cd.RESPONSIBLE not in cd.compose(cd.Day(THURSDAY), order=ORDER)[1]
    common = Path(__file__).resolve().parents[3] / "web" / "src" / "locales" / "es" / "common.json"
    if common.exists():
        assert json.loads(common.read_text(encoding="utf-8"))["disclaimer"] == cd.RESPONSIBLE


@pytest.mark.parametrize(("hour", "minute", "due"), [(12, 59, False), (13, 0, True), (16, 59, True), (17, 0, False)])
def test_it_leaves_from_eight_to_noon_in_bogota(hour: int, minute: int, due: bool) -> None:
    assert cd.due(datetime(2026, 12, 24, hour, minute, tzinfo=UTC)) is due


@pytest.mark.parametrize(("token", "channel", "owner", "where"), [
    ("t", "@predigol", "42", ("t", "@predigol")), ("", "@predigol", "42", None), ("t", " ", "42", None), ("t", "42", "42", None)])
def test_it_goes_to_the_channel_and_never_to_the_owners_chat(monkeypatch: pytest.MonkeyPatch, token: str, channel: str, owner: str,
                                                             where: tuple[str, str] | None) -> None:
    monkeypatch.setenv(cd.TOKEN_ENV, token)
    monkeypatch.setenv(cd.CHANNEL_ENV, channel)
    monkeypatch.setenv(cd.OWNER_ENV, owner)
    assert cd.target() == where
    made: list[tuple[str, str]] = []
    cd.channel_from_env(lambda t, c: made.append((t, c)))  # type: ignore[arg-type, return-value]
    assert made == ([] if where is None else [where])


def test_it_is_born_off(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(cd.ENV, raising=False)
    assert not cd.enabled()
    monkeypatch.setenv(cd.ENV, "1")
    assert cd.enabled()


# ── the worker's job ────────────────────────────────────────────────────────────────────────────────────────────────────────────

class Channel:
    def __init__(self, refusal: ChannelError | None = None) -> None:
        self.refusal, self.taken, self.closed = refusal, [], False  # type: ignore[var-annotated]

    def send(self, title: str, body: str) -> None:
        if self.refusal is not None:
            raise self.refusal
        self.taken.append((title, body))

    def close(self) -> None:
        self.closed = True


class Conn:
    def __enter__(self) -> Conn:
        return self

    def __exit__(self, *_: object) -> None:
        return None


@pytest.fixture
def job(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    seen: dict[str, Any] = {"at": MORNING, "sent": False, "channel": Channel(), "counted": 0, "skipped": [], "events": []}
    monkeypatch.setattr(scheduler, "now", lambda: seen["at"])
    monkeypatch.setattr(scheduler, "_connect", Conn)
    monkeypatch.setattr(cd, "channel_from_env", lambda: seen["channel"])
    monkeypatch.setattr(cd, "sent", lambda conn, *, day: seen["sent"])
    monkeypatch.setattr(cd, "load", lambda conn, *, day: cd.Day(day, today=(match(1, AT_3PM),)))
    monkeypatch.setattr(job_book, "count", lambda n: seen.__setitem__("counted", seen["counted"] + n))
    monkeypatch.setattr(job_book, "skip", lambda why: seen["skipped"].append(why))

    class Log:
        def __getattr__(self, level: str) -> Any:
            return lambda event, **kw: seen["events"].append((level, event, kw))

    monkeypatch.setattr(scheduler, "log", Log())
    return seen


def test_the_job_sends_once_and_counts_it(job: dict[str, Any]) -> None:
    scheduler._channel_daily_now.__wrapped__()  # type: ignore[attr-defined]
    [(title, body)] = job["channel"].taken
    assert title == "PrediGol · jueves 24 de diciembre" and "Everton" in body
    assert job["counted"] == 1 and job["skipped"] == [] and job["channel"].closed
    assert job["events"] == [("info", "ops.channel_daily.sent", {"day": "2026-12-24", "today": 1, "yesterday": 0, "version": cd.VERSION})]


@pytest.mark.parametrize(("change", "why"), [({"sent": True}, "ya enviado hoy"), ({"channel": None}, "sin canal"),
                                             ({"at": datetime(2026, 12, 24, 17, 0, tzinfo=UTC)}, "fuera de su hora")])
def test_the_job_says_why_it_sent_nothing(job: dict[str, Any], change: dict[str, Any], why: str) -> None:
    channel = job["channel"]
    job.update(change)
    scheduler._channel_daily_now.__wrapped__()  # type: ignore[attr-defined]
    assert job["skipped"] == [why] and job["counted"] == 0 and channel.taken == []


@pytest.mark.parametrize("refusal", [ChannelError("telegram unreachable (ConnectTimeout)", again=True), ChannelError("telegram answered HTTP 403")])
def test_a_channel_that_does_not_take_it_leaves_the_day_unsent_for_the_next_pass(job: dict[str, Any], refusal: ChannelError) -> None:
    job["channel"] = Channel(refusal)
    scheduler._channel_daily_now.__wrapped__()  # type: ignore[attr-defined]
    assert job["counted"] == 0 and job["skipped"] == [] and job["channel"].closed
    assert job["events"] == [("error", "ops.channel_daily.failed", {"error": str(refusal)})]


def test_the_job_never_raises(job: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(conn: object, *, day: date) -> cd.Day:
        raise RuntimeError("no database")

    monkeypatch.setattr(cd, "load", broken)
    scheduler._channel_daily_now.__wrapped__()  # type: ignore[attr-defined]
    assert job["counted"] == 0 and job["channel"].closed and job["events"][0][1:] == ("ops.channel_daily.failed", {"error": "RuntimeError: no database"})
