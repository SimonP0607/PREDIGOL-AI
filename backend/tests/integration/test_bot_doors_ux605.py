"""PrediGol's bot as the readers' help centre (UX-605), against a real database: what each of its eleven doors reads and says.

* Every button answers, also the ones somebody sends by hand; and so does each thing people write, with its errors.
* The menu begins with what is theirs: a payment being looked at, what is missing - two things at most -, who of their teams plays today. In a pause it asks for nothing.
* Of a payment it says what became of it, and never asks for it again. Of a league, a match and a team, what the page says of them, and an hour only if its league has said it.
* Of what the reader saved, how it goes and never which selection it is.
* What does not arrive or does not load is looked at first; what goes on goes to a person with what was already tried, and a mistake with its match.
* Whoever is hurting is answered that, also in the middle of something else.
* It counts what it was asked about and keeps neither who asked nor what they wrote.
"""

from __future__ import annotations

import itertools
import json
import os
from collections.abc import Iterator
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

import psycopg
import pytest

from fbi.api import bot
from fbi.api.bot.turn import DOES
from fbi.api.contracts.common import TeamRef
from fbi.api.contracts.intelligence.projection import to_public
from fbi.api.contracts.intelligence.stories import News
from fbi.api.contracts.player_leaders import (
    LeaderEntry,
    LeaderList,
    LeadersCompetition,
    PlayerLeadersOut,
)
from fbi.api.contracts.votes import VoteDuel
from fbi.api.envelope import ok
from fbi.api.services import news_v2, player_leaders
from fbi.api.services import votes as page_votes
from fbi.customer import challenge, membership, pools, telegram, wellbeing
from fbi.customer.bot_say import Say
from fbi.customer.db import write_connection
from fbi.messaging import push
from fbi.messaging import telegram as wire
from tests.integration.conftest import Seed
from tests.integration.helpers import forget_memberships, scalar
from tests.integration.test_bot_teams_ux578 import Football, football  # noqa: F401
from tests.integration.test_bot_teams_ux578 import at as november
from tests.integration.test_news_store_db import build_story
from tests.integration.test_news_v2_db import NORTE, NOW, SIGNED
from tests.integration.test_telegram_readers_ux537 import (  # noqa: F401  (the bot's fixtures and its Telegram)
    AT,
    LAURA,
    NOBODY,
    OTHER,
    OWNER,
    READER,
    SIMON,
    FakeTelegram,
    database,
    keys,
    link,
    pressed,
    tg,
    told,
    uid,
    wrote,
)

pytestmark = pytest.mark.integration

LATER = itertools.count(1)
"""Two things a reader does are never at the same instant: a test notice is one for each."""


@pytest.fixture()
def laura(tg: FakeTelegram, football: Football) -> Iterator[FakeTelegram]:  # noqa: F811
    """A reader in Colombia, linked, on a Saturday at ten, who follows Junior and Nacional: they play each other tonight."""
    f = football
    f.conn.execute("UPDATE core.competitions SET provider_league_id = 239 WHERE provider_league_id = 7780")
    f.match("caldas", "nacional", november(4, 19, 30), state="FT", goals=(2, 2))
    f.match("junior", "caldas", november(1, 15), state="FT", goals=(2, 0))
    f.match("cali", "junior", november(2, 15), state="FT", goals=(1, 0))
    f.match("nacional", "junior", november(3, 15), state="FT", goals=(1, 2))
    f.match("nacional", "junior", november(7, 20, 20))
    f.match("colombia", "corea", november(12, 15))
    f.ready()
    link(tg, READER, LAURA)
    f.conn.execute("INSERT INTO customer.favorites (user_id, kind, ref_id, team_id, created_at) SELECT %s, 'team', id, id, %s FROM core.teams WHERE id = ANY(%s)",
                   (uid_of(f, READER), AT, [f.ids["junior"], f.ids["nacional"]]))
    yield tg
    f.conn.execute("UPDATE core.competitions SET provider_league_id = 7780 WHERE provider_league_id = 239 AND id IN (SELECT competition_id FROM core.competition_seasons WHERE id = %s)", (f.season,))


def uid_of(f: Football, email: str) -> int:
    return int(scalar(f.conn.execute("SELECT id FROM auth.users WHERE email = %s", (email,))))


def tonight(f: Football) -> int:
    return int(scalar(f.conn.execute("SELECT id FROM core.fixtures WHERE home_team_id = %s AND away_team_id = %s AND kickoff_at > %s", (f.ids["nacional"], f.ids["junior"], AT))))


def gone(conn: psycopg.Connection[Any], *what: str, of: int | None = None) -> None:
    """Takes away what a test wrote, append-only or not."""
    with conn.transaction():
        conn.execute("SET LOCAL session_replication_role = 'replica'")
        for table in what:
            conn.execute(f"DELETE FROM {table}", (of,) if "%s" in table else None)


# ── a conversation ──────────────────────────────────────────────────────────────────

def said(update: dict[str, Any], at: datetime | None = None) -> Say:
    """What it answers in that chat: one message."""
    chat = (update.get("message") or update["callback_query"]["message"])["chat"]["id"]
    [one] = [m for m in bot.answer(update, at=at or AT + timedelta(milliseconds=next(LATER))) if isinstance(m, Say) and m.chat_id == chat]
    return one


def tap(data: str, chat: int = LAURA, *, under: Say | None = None, at: datetime | None = None, language: str = "es") -> Say:
    return said(pressed(chat, data, language, under=None if under is None else {"text": under.html}), at)


def say(text: str, chat: int = LAURA, *, to: Say | None = None, at: datetime | None = None, language: str = "es") -> Say:
    return said(wrote(chat, text, to=None if to is None else {"text": to.html}, language=language), at)


def plain(m: Say) -> str:
    return wire.plain(m.html)


def does(m: Say) -> dict[str, str | None]:
    return {k.text: k.data or k.page or k.link for row in m.keys for k in row}


# ── nothing is left without an answer ───────────────────────────────────────────────

def test_every_button_answers_something(laura: FakeTelegram, football: Football) -> None:  # noqa: F811
    """Also the ones somebody sends by hand: each one says something, and none breaks."""
    match, team = football.first("nacional", "junior"), football.ids["junior"]
    out: list[dict[str, Any]] = []
    for chat in (LAURA, NOBODY):
        for name in sorted(DOES):
            for rest in ("", f":{match}", f":{team}", ":x", ":1,2", ":iphone", ":android", ":computer", ":sent,iphone", ":faq:paid", ":term:pick", ":signin:start"):
                if name == "x1" or (name == "g.x" and rest):
                    continue
                messages = bot.answer(pressed(chat, f"{name}{rest}"), at=AT)
                assert messages, (name, rest)
                for m in messages:
                    if isinstance(m, Say):
                        assert m.html.strip() and len(m.html) < 4096 and all(k.data is None or len(k.data.encode()) <= 64 for row in m.keys for k in row), (name, rest)
                        out.append({"chat": chat, "data": f"{name}{rest}", "text": m.html, "ask": m.ask, "keys": [[(k.text, k.data or k.page or k.link) for k in row] for row in m.keys]})
    if where := os.environ.get("CHARLA"):
        Path(where).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    assert len(out) > 300


HELPED = [
    ("hola", "¡Hola, Laura!"), ("por donde empiezo?", "Vas 3 de 6"), ("esto es serio o es una estafa?", "Buena pregunta"), ("cuanto vale", "¿Qué quieres saber?"),
    ("cuanto cuesta", "La membresía cuesta"), ("cuanto cuesta la membresia", "La membresía cuesta"), ("ya consigne y nada", "No encuentro ningún pago tuyo por revisar"),
    ("vieron mi pago?", "No encuentro ningún pago tuyo por revisar"), ("pague 2 veces sin querer", "¿Se lo envío a Simón?"), ("no me deja entrar esa vaina", "Lamento que no puedas entrar."),
    ("cuanod juega nacioanl", "Atlético Nacional juega hoy a las 20:20"), ("donde dan el de junior", "Junior juega hoy a las 20:20"), ("quien no juega en junior", "Bajas y dudas"),
    ("ya hay alineacion de junior?", "Todavía no hay alineaciones"), ("como viene junior", "Junior, sus últimos tres"), ("como les ha ido a junior y nacional", "Su último partido entre ellos"),
    ("noticias de junior", "Ahora no hay noticias de Junior."), ("como quedo junior", "Atlético Nacional 1\u20132 Junior"), ("Junior", "Junior juega hoy"),
    ("20 mil a 1.85", "Si aciertas, recibes $\u00a037.000"), ("50 a 1.85", "Si aciertas, recibes $\u00a093"), ("1.5 x 1.8 x 2", "Ese parlay paga 5,40"),
    ("por q no hay picks hoy", "Hoy no hay picks"), ("hay picks hoy?", "Hoy no hay picks"), ("como voy", "Todavía no has guardado nada"), ("mis picks", "Todavía no has guardado nada"),
    ("como voy en la polla", "Todavía no estás en ninguna polla"), ("el reto", "Hoy no hay reto. Mañana sí."), ("el gol de junior no fue de moreno", "Atlético Nacional 1\u20132 Junior, el martes 3 de noviembre"),
    ("el marcador de millonarios esta mal", "¿De qué partido es?"), ("no me llegan los avisos", "Ningún dispositivo tuyo recibe avisos"), ("activar notificaciones", "¿Qué teléfono tienes?"),
    ("alguien entro a mi cuenta", "Haz esto ahora, en este orden"), ("no carga la pagina", "Prueba esto:"), ("se cayo predigol?", "Prueba esto:"), ("dame una fija", "Aquí no doy pronósticos ni consejos de apuesta."),
    ("perdi mucha plata y no puedo parar", "Gracias por contarlo"), ("ya no aguanto mas", "Si estás pensando en hacerte daño"), ("quiero hacer una pausa", "Una pausa de PrediGol"),
    ("quiero autoexcluirme", "Gracias por contarlo"), ("que es un parlay", "Parlay"), ("quiero aprender", "Aprende en cinco pasos"), ("diccionario", "El diccionario:"),
    ("que hay de nuevo", "Lo último que cambió"), ("mis dispositivos", "Tu cuenta está abierta en:"), ("mi cuenta", "Tu cuenta"), ("quien eres", "Soy tu ayuda en PrediGol."),
    ("blablabla xyz", "No encontré «blablabla xyz» en la ayuda."), ("el lunes 10 de noviembre pague 150000 y no me ha llegado nada, me dijeron que un dia y ya van 3", "No encuentro ningún pago tuyo"),
    ("tabla", "¿De qué liga?"), ("quien no juega", "¿De qué equipo?"), ("partidos de hoy", "Hoy juegan"), ("mis partidos", "Sigues a 2 equipos"), ("me equivoque de correo", "¿Cómo cambio el correo de mi cuenta?")]


def test_what_people_write_gets_its_answer(laura: FakeTelegram, football: Football, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    monkeypatch.setenv("FBI_MEMBERSHIP_PRICE_COP", "150000")
    monkeypatch.setenv(push.KEY_ENV, push.new_private_key())
    out = []
    for text, begins in HELPED:
        m = say(text)
        out.append({"chat": LAURA, "data": text, "text": m.html, "ask": m.ask, "keys": [[(k.text, k.data or k.page or k.link) for k in row] for row in m.keys]})
        assert plain(m).startswith(begins), (text, plain(m)[:120])
        assert plain(say(text, NOBODY)).strip(), text
    if where := os.environ.get("CHARLA"):
        Path(where).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")


# ── the menu ────────────────────────────────────────────────────────────────────────

@pytest.fixture()
def paying(laura: FakeTelegram, football: Football, monkeypatch: pytest.MonkeyPatch) -> Iterator[psycopg.Connection[Any]]:  # noqa: F811
    monkeypatch.setenv("FBI_MEMBERSHIP_PRICE_COP", "150000")
    monkeypatch.setenv("FBI_MEMBERSHIP_PRICE_USD", "off")
    yield football.conn
    gone(football.conn, "customer.payment_requests", "customer.payments")
    forget_memberships(football.conn)


def tells(conn: psycopg.Connection[Any], me: int, ago: timedelta) -> int:
    """They told about a payment."""
    return int(scalar(conn.execute(
        "INSERT INTO customer.payment_requests (user_id, expected_amount, currency, declared_amount, declared_paid_on, method, terms_version, terms_sha256, accepted_at, created_at) "
        "VALUES (%s, 150000, 'COP', 150000, '2026-11-06', 'nequi', '2026-11-01draft1', %s, %s, %s) RETURNING id", (me, "b" * 64, AT, AT - ago))))


def test_a_payment_in_each_of_its_moments(paying: psycopg.Connection[Any], database: str) -> None:  # noqa: F811
    me, owner = uid(database, READER), uid(database, OWNER)
    assert plain(tap("s.p")).startswith("No encuentro ningún pago tuyo por revisar") and plain(tap("s.h")) == "Todavía no tienes pagos confirmados."
    first = tells(paying, me, timedelta(hours=16))
    waits = tap("s.p")
    assert plain(waits) == ("Tu pago está por confirmar\nLo avisaste ayer a las 18:00. Una persona revisa que el dinero llegó, a más tardar el martes 10 de noviembre, y te avisamos por correo."
                            "\n\nNo pagues otra vez.") and "/profile#membership" in does(waits).values()
    menu = tap("m")
    assert "Todavía no tienes una membresía. Tu pago está por confirmar." in plain(menu) and menu.keys[0][0].data == "s.p", "nobody who has paid is asked to pay"
    mine = tap("s")
    assert "Tu pago está por confirmar." in plain(mine) and "Activar mi membresía" not in does(mine)
    paying.execute("UPDATE customer.payment_requests SET status = 'rejected', decided_at = %s, decision_code = 'not_received', decided_by = %s WHERE id = %s", (AT - timedelta(hours=1), owner, first))
    assert plain(tap("s.p")).startswith("No pudimos confirmar tu pago del 6 de noviembre\nEl dinero todavía no aparece en nuestra cuenta.")
    again = tap("m")
    assert "No pudimos confirmar tu pago del 6 de noviembre: el dinero todavía no aparece en nuestra cuenta." in plain(again) and does(again)["Ver qué pasó"] == "s.p"
    # confirmed
    paying.execute("INSERT INTO customer.payments (user_id, amount, currency, method, idempotency_key, recorded_at) VALUES (%s, 150000, 'COP', 'nequi', 'ux605-first', %s), "
                   "(%s, 20, 'USD', 'other', 'ux605-second', %s)", (me, AT - timedelta(hours=1), me, AT - timedelta(days=400)))
    membership.grant_courtesy(owner, me, days=30, reason="prueba", at=AT)
    assert plain(tap("s.h")) == "Tus pagos\n• $\u00a0150.000, el 7 de noviembre\n• US$\u00a020, el 3 de octubre de 2025", "the year, only of another"
    assert plain(tap("s")).startswith("Tu membresía va hasta el 7 de diciembre de 2026.") and "Activar mi membresía" not in does(tap("s"))


def test_the_menu_says_what_is_missing_and_who_plays(laura: FakeTelegram, football: Football, database: str, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    c, me = football.conn, uid(database, READER)
    monkeypatch.setenv(push.KEY_ENV, push.new_private_key())
    membership.grant_courtesy(uid(database, OWNER), me, days=30, reason="prueba", at=AT)
    try:
        menu = tap("m")
        assert plain(menu) == ("¡Hola, Laura! 👋\nTu membresía va hasta el 7 de diciembre de 2026.\n\nTe falta:\n• Activar los avisos en tu teléfono\n\n"
                               "Hoy juegan 2 de tus equipos. El primero, Atlético Nacional, a las 20:20.\n\n¿En qué te ayudo?")
        assert menu.keys[0][0].data == "n.a" and list(does(menu).values())[1:] == ["ac", "s", "g", "p", "q", "l", "n", "j", "t", "cu", "w"]
        # his e-mail bounces, and somebody answered on the page: that goes before
        c.execute("INSERT INTO customer.preferences (user_id, email_status, email_status_at) VALUES (%s, 'bounced', %s) "
                  "ON CONFLICT (user_id) DO UPDATE SET email_status = 'bounced', email_status_at = excluded.email_status_at", (me, AT))
        assert "Tu buzón está rechazando nuestros correos." in plain(tap("m")) and "Te falta:" in plain(tap("m"))
        # a rest is a rest
        monkeypatch.setattr(wellbeing, "enabled", lambda: True)
        c.execute("INSERT INTO customer.wellbeing (user_id, football_only, paused_until) VALUES (%s, false, %s)", (me, AT + timedelta(days=7)))
        rest = tap("m")
        assert "Te falta" not in plain(rest) and not {"p", "q"} & {str(d) for d in does(rest).values()}
        odds = tap("q")
        assert plain(odds) == "Estás en pausa hasta el 14 de noviembre, así que aquí no hablo de cuotas, picks ni parlays."
        assert does(odds) == {"Con quién hablar": "cu.t", "⚽ Partidos y equipos": "g", "↩ Menú": "m"}, "and nobody shows them how to end it"
        assert plain(tap("cu.p")).startswith("Estás en pausa hasta el 14 de noviembre\n")
    finally:
        c.execute("DELETE FROM customer.wellbeing")
        forget_memberships(c)


def test_the_first_steps(laura: FakeTelegram, football: Football) -> None:  # noqa: F811
    steps = tap("m.1")
    assert plain(steps) == ("Vas 3 de 6\n✅ Crear tu cuenta\n✅ Conectar Telegram\n✅ Elegir tus equipos\n▫️ Marcar tus casas de apuestas\n▫️ Activar los avisos en tu teléfono\n"
                            "▫️ Aprender a leer un pick\n\nLo que sigue toma un minuto.")
    assert does(steps) == {"Marcar mis casas": "/profile/houses", "Activar mis avisos": "n.a", "Aprender a leer un pick": "l.1", "↩ Menú": "m"}


def test_from_a_page_it_opens_in_its_topic(laura: FakeTelegram) -> None:
    for topic, begins in (("pago", "No encuentro ningún pago tuyo"), ("avisos", "Ningún dispositivo tuyo"), ("membresia", "Todavía no tienes una membresía."), ("nada", "¡Hola, Laura!")):
        assert plain(say(f"/start tema-{topic}")).startswith(begins), topic
    assert plain(say("/start tema-pago", NOBODY)).startswith("Para eso necesito saber quién eres.")


# ── football ────────────────────────────────────────────────────────────────────────

RANKED = ("junior", "nacional", "cali", "america", "caldas", "bogota", "boca_cali", "nacional_w", "quito", "montevideo")


def test_a_league(laura: FakeTelegram, football: Football, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    f, c = football, football.conn
    for rank, name in enumerate(RANKED, start=1):
        c.execute('INSERT INTO core.standings (competition_season_id, team_id, snapshot_at, rank, points, played, wins, draws, losses, goals_for, goals_against, "group") '
                  "VALUES (%s, %s, %s, %s, %s, 19, 5, 5, 9, 20, 20, 'Clausura')", (f.season, f.ids[name], AT - timedelta(hours=8), rank, 40 - 2 * rank))
    league = int(scalar(c.execute("SELECT competition_id FROM core.competition_seasons WHERE id = %s", (f.season,))))
    try:
        table = say("tabla de la betplay")
        lines = plain(table).split("\n")
        assert lines[:3] == ["Liga BetPlay", "1. Junior ⭐, 38", "2. Atlético Nacional ⭐, 36"] and len([x for x in lines if x[:1].isdecimal()]) == 8
        assert does(table)["Ver la tabla completa"] == f"/competitions/{league}" and does(table)["Goleadores"] == f"g.s:{league}"
        assert plain(say("en que puesto va el cali")).startswith("Deportivo Cali va 3.º, con 34 puntos\n\nLiga BetPlay\n1. Junior"), "what is asked goes first"
        f.match("montevideo", "quito", november(5, 15), state="FT", goals=(1, 1))
        assert "\n10. Club Nacional, 20" in plain(say("en que puesto va el nacional de uruguay")), "theirs too, wherever it is"
        assert plain(say("como viene junior")) == ("Junior, sus últimos tres\n✅ 2\u20131 a Atlético Nacional\n❌ 0\u20131 con Deportivo Cali\n✅ 2\u20130 a Once Caldas\n\n"
                                                  "Va 1.º en la Liga BetPlay, con 38 puntos.\nLa última vez con Atlético Nacional, ganó.")
        assert plain(say("goleadores de la betplay")).startswith("De esa liga todavía no tenemos goleadores.")
        men = [("Luis Muriel", TeamRef(id=f.ids["junior"], name="Junior", provider_team_id=1), 14), ("Edwin Cardona", TeamRef(id=f.ids["nacional"], name="Atl. Nacional", provider_team_id=2), 11),
               ("Alguien sin equipo", None, 9)]
        out = PlayerLeadersOut(version="player-leaders-v1", competition=LeadersCompetition(id=league, name="Primera A", country="Colombia"), season=2026, matches=90, played=90, unnamed=0,
                               lists=[LeaderList(metric="goals", mode="total", min_minutes=0, entries=[LeaderEntry(
                                   rank=n, player_id=None, player_name=who, team=team, value=goals, total=goals, matches_with_data=18, minutes_with_data=1500)
                                   for n, (who, team, goals) in enumerate(men, start=1)])], min_minutes=450, rule="x", rating_label="x", source="x")
        monkeypatch.setattr(player_leaders, "leaders", lambda *_: out)
        assert plain(say("goleadores de la betplay")) == "Goleadores de la Liga BetPlay\n1. Luis Muriel (Junior), 14\n2. Edwin Cardona (Atlético Nacional), 11\n3. Alguien sin equipo, 9"
    finally:
        c.execute("DELETE FROM core.standings WHERE competition_season_id = %s", (f.season,))


def test_a_match(laura: FakeTelegram, football: Football, seed: Seed, database: str, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    c, match = football.conn, tonight(football)
    of = c.execute("SELECT f.provider_fixture_id, h.provider_team_id, a.provider_team_id FROM core.fixtures f JOIN core.teams h ON h.id = f.home_team_id JOIN core.teams a ON a.id = f.away_team_id "
                   "WHERE f.id = %s", (match,)).fetchone()
    assert of is not None
    try:
        assert plain(tap(f"g.v:{match}")) == "Atlético Nacional \u2013 Junior, hoy a las 20:20\nLiga BetPlay.\nLo da Win Sports."
        assert "Suelen salir una hora antes: hoy a las 19:20." in plain(tap(f"g.l:{match}")) and plain(tap(f"g.q:{match}")).endswith("No sabemos de ninguna baja.")
        assert plain(tap(f"g.h:{match}")) == "Su último partido entre ellos\nAtlético Nacional 1\u20132 Junior, noviembre de 2026"
        for n, (team, man, kind, reason) in enumerate(((2, "Didier Moreno", "Missing Fixture", "Suspended"), (2, "Bryan Castrillón", "Questionable", "Knock"), (1, "Edwin Cardona", "Missing Fixture", "Knee Injury"))):
            c.execute("INSERT INTO core.player_absences (fixture_id, source, provider_player_id, fetched_at, provider_fixture_id, provider_team_id, player_name, absence_type, reason, payload_hash) "
                      "VALUES (%s, 'api-football', %s, %s, %s, %s, %s, %s, %s, %s)", (match, 900 + n, AT - timedelta(hours=3), of[0], of[team], man, kind, reason, seed.payload_hash))
        assert plain(say("quien no juega en junior")) == ("Bajas y dudas\nAtlético Nacional \u2013 Junior, Liga BetPlay.\n\nAtlético Nacional\n• Edwin Cardona: lesión de rodilla\n\n"
                                                         "Junior\n• Bryan Castrillón: en duda (golpe)\n• Didier Moreno: sancionado")
        for side, shape in (("home", "4-3-3"), ("away", "4-2-3-1")):
            c.execute("INSERT INTO core.fixture_lineups (fixture_id, team_side, source, formation, coach_name, payload_hash, fetched_at) VALUES (%s, %s, 'api-football', %s, 'DT', %s, %s)",
                      (match, side, shape, seed.payload_hash, AT))
            for i in range(18):
                c.execute("INSERT INTO core.fixture_lineup_players (fixture_id, team_side, source, provider_player_id, player_name, shirt_number, position, is_starter) "
                          "VALUES (%s, %s, 'api-football', %s, %s, %s, 'M', %s)", (match, side, (1000 if side == "home" else 2000) + i, f"{side[0].upper()}. Uno{i}", i + 1, i < 11))
        eleven = plain(say("alineacion de junior", at=AT + timedelta(hours=9, minutes=40)))
        assert eleven.startswith("Ya hay alineaciones\nAtlético Nacional \u2013 Junior, Liga BetPlay.\n\nAtlético Nacional, 4-3-3\nH. Uno0, H. Uno1") and "Junior, 4-2-3-1" in eleven and "Uno11" not in eleven
        assert plain(tap(f"g.v:{match}")).endswith("Ya hay alineaciones.")
        # its news are the page's own words
        assert plain(say("noticias de junior")) == "Ahora no hay noticias de Junior."
        with psycopg.connect(database) as other:
            other.execute("SELECT 1")  # in a transaction already: nothing the store does in one of its own stays
            build_story(other)
            found = to_public(news_v2.build_search(other, news_v2.Filters(team=NORTE, limit=4), at=NOW, followed=None, publish=SIGNED), News)
            other.rollback()
        monkeypatch.setattr(news_v2, "search", lambda *_, **__: ok(found))
        news = say("noticias de junior")
        assert plain(news) == "Noticias de Junior\nClub Ejemplo Norte cita a sus dos atacantes titulares" and str(does(news)["Leer la noticia"]).startswith("/news/")
    finally:
        for table in ("core.player_absences", "core.fixture_lineup_players", "core.fixture_lineups"):
            c.execute(f"DELETE FROM {table} WHERE fixture_id = %s", (match,))


def test_an_hour_only_if_its_league_has_said_it(laura: FakeTelegram, football: Football) -> None:  # noqa: F811
    """The first round of a season, all of it at one hour and weeks ahead: the day is not sure yet, and the page does not say it either (UX-582)."""
    f = football
    f.conn.execute("DELETE FROM core.fixtures WHERE id = %s", (tonight(f),))
    for a, b in (("junior", "cali"), ("quito", "nacional"), ("caldas", "nacional_w"), ("montevideo", "madeira")):
        match = f.match(a, b, november(28, 16), round_="Apertura - 1")
    f.match("bogota", "america", november(9, 16), state="TBD")
    assert plain(tap("g")).split("\n")[1:3] == ["• Atlético Nacional: hacia el sábado 28 de noviembre con El Nacional", "• Junior: hacia el sábado 28 de noviembre con Deportivo Cali"]
    where = plain(say("donde dan el de junior")).split("\n")
    assert where[0] == "Junior juega hacia el sábado 28 de noviembre" and "El día y la hora están por confirmar." in where
    assert "Suelen salir una hora antes del partido." in plain(tap(f"g.l:{match}")), "an hour before nobody knows which"
    assert "Internacional de Bogotá \u2013 América de Cali, hora por confirmar" in plain(tap("d1", at=november(8, 10)))


# ── what they saved, and the games ──────────────────────────────────────────────────

def test_how_what_they_saved_is_going(laura: FakeTelegram, football: Football, database: str) -> None:  # noqa: F811
    f, c, me = football, football.conn, uid(database, READER)
    playing, ahead = f.match("junior", "cali", AT - timedelta(minutes=40), state="1H", goals=(1, 0)), tonight(f)
    won, lost = f.first("caldas", "nacional"), f.first("cali", "junior")

    def saves(match: int, status: str = "PENDING", days: int | None = None, line: int = 0) -> None:
        c.execute("INSERT INTO picks.user_picks (user_id, fixture_id, market_key, selection, line, origin, odds, snapshot, saved_at, status, settled_at) "
                  "VALUES (%s, %s, '1X2', 'Home', %s, 'market', 2.1, '{}', %s, %s, %s)", (me, match, line, AT - timedelta(days=6), status, None if days is None else AT - timedelta(days=days)))

    try:
        saves(playing)
        saves(ahead)
        for n in range(3):
            saves(won, "WIN", 2, n)
        saves(lost, "LOSS", 3)
        saves(lost, "VOID", 3, 9)
        parlay = int(scalar(c.execute("INSERT INTO picks.user_parlays (user_id, created_at, combined_odds, validation) VALUES (%s, %s, 5.2, '{}') RETURNING id", (me, AT - timedelta(days=1)))))
        for n, (match, status) in enumerate(((won, "WIN"), (lost, "WIN"), (ahead, "PENDING")), start=1):
            c.execute("INSERT INTO picks.user_parlay_legs (user_parlay_id, leg_no, fixture_id, market_key, selection, line, odds, snapshot, status, settled_at) "
                      "VALUES (%s, %s, %s, '1X2', 'Home', 0, 1.7, '{}', %s, %s)", (parlay, n, match, status, None if status == "PENDING" else AT))
        going = say("como voy")
        assert plain(going) == ("Lo que guardaste\n• En juego, 1: Junior \u2013 Deportivo Cali\n• Por jugarse, 1: hoy a las 20:20\n"
                                "• Esta semana terminaron 5: 3 ganados, 1 perdido y 1 devuelto\n\n"
                                "Tu parlay de ayer\nVan 2 de 3 cumplidas. Falta la de Atlético Nacional \u2013 Junior.")
        assert not [w for w in ("2.1", "2,1", "Home", "Local", "1X2") if w in going.html], "the match, never the selection"
        c.execute("UPDATE picks.user_parlay_legs SET status = 'LOSS' WHERE user_parlay_id = %s AND leg_no = 1", (parlay,))
        assert plain(tap("y")).endswith("Tu parlay de ayer\nNo se cumplió.")
    finally:
        gone(c, "picks.user_parlay_legs WHERE user_parlay_id IN (SELECT id FROM picks.user_parlays WHERE user_id = %s)", "picks.user_parlays WHERE user_id = %s",
             "picks.user_picks WHERE user_id = %s", of=me)


def test_the_games(laura: FakeTelegram, football: Football, database: str, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    f, c, me, friend = football, football.conn, uid(database, READER), uid(database, OTHER)
    round_, since = "Regular Season - 9", AT - timedelta(days=30)
    played = f.match("junior", "america", november(6, 15), state="FT", goals=(2, 0), round_=round_)
    c.execute("UPDATE core.fixture_results SET ft_goals_home = 2, ft_goals_away = 0 WHERE fixture_id = %s", (played,))
    f.match("cali", "bogota", november(7, 18), round_=round_)
    f.match("caldas", "boca_cali", november(8, 18), round_=round_)
    try:
        assert plain(tap("j.p")).startswith("Todavía no estás en ninguna polla\n")
        pool = pools.make(me, name="Los del barrio", season_id=f.season, tournament=None, round_=None, predigol=False, at=since)
        assert plain(tap("j.p")).startswith("Los del barrio"), "before anybody has a point"
        c.execute("INSERT INTO customer.pool_members (pool_id, user_id, joined_at) VALUES (%s, %s, %s)", (pool.id, friend, since))
        for who, home, away in ((me, 1, 0), (friend, 2, 0)):  # the friend, the exact score; the reader, who won
            c.execute("INSERT INTO customer.score_guesses (user_id, fixture_id, home, away, created_at, updated_at) VALUES (%s, %s, %s, %s, %s, %s)", (who, played, home, away, since, since))
        going = say("como voy en la polla")
        assert plain(going) == "Los del barrio: vas 2.º de 2\nTienes 1 punto; quien va primero, 3.\n\nTe faltan 4 marcadores. El primero cierra hoy a las 18:00."
        assert does(going)["Poner mis marcadores"] == f"/polla/{pool.id}"
        # the challenge: tried, solved and how many days in a row; never who it is
        man = int(scalar(c.execute("SELECT id FROM core.players WHERE name = 'Luis Díaz' ORDER BY id DESC LIMIT 1")))
        for back in range(3):
            challenge.hide(challenge.day_of(AT) - timedelta(days=back), man, name="Luis Díaz", position="F", born=date(1997, 1, 13), country="Colombia", stops=())
        assert plain(tap("j.r")).startswith("El reto de hoy: ¿quién es?\nUn jugador escondido, el mismo para todos. Tienes 5 intentos.") and "Díaz" not in tap("j.r").html
        challenge.guess(me, challenge.day_of(AT), man + 1, right=False, at=AT)
        assert plain(tap("j.r")).startswith("Vas por el reto de hoy: te quedan 4 intentos")
        for back in (2, 1, 0):
            challenge.guess(me, challenge.day_of(AT) - timedelta(days=back), man, right=True, at=AT)
        solved = tap("j.r")
        assert "3" in plain(solved) and "Díaz" not in solved.html and does(solved)["Ver el reto"] == "/reto", plain(solved)
        # the votes: how many are compared, and who is ahead
        c.execute("INSERT INTO customer.match_votes (user_id, fixture_id, choice, created_at, updated_at) VALUES (%s, %s, 'home', %s, %s)", (me, played, since, since))
        assert "1" in plain(tap("j.v")), plain(tap("j.v"))
        monkeypatch.setattr(page_votes, "duel", lambda *_: VoteDuel(votes=14, compared=12, reader=7, predigol=6, needed=10))
        ahead = plain(tap("j.v"))
        assert "7" in ahead and "6" in ahead and "12" in ahead, ahead
    finally:
        gone(c, "customer.score_guesses", "customer.pool_members", "customer.pools", "customer.challenge_plays", "customer.daily_challenges", "customer.match_votes")


def test_the_five_steps(laura: FakeTelegram) -> None:
    said_ = tap("l.1")
    for n in range(1, 6):
        assert plain(said_).startswith(f"Paso {n} de 5 · ") and len(said_.keys[0]) == 2
        right = plain(tap(f"l.a:{n},{ {1: 2, 2: 1, 3: 2, 4: 2, 5: 1}[n]}"))
        wrong = tap(f"l.a:{n},{ {1: 1, 2: 2, 3: 1, 4: 1, 5: 2}[n]}")
        assert right.startswith("Eso es\n") and plain(wrong).startswith("Era «"), n
        if n < 5:
            said_ = tap(str(wrong.keys[0][0].data))
        else:
            assert "Terminaste ✅" in plain(wrong) and does(wrong)["Ver los picks de hoy"] == "/picks"


# ── what goes wrong ─────────────────────────────────────────────────────────────────

def test_a_notice_that_does_not_arrive(laura: FakeTelegram, football: Football, database: str, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    c, me = football.conn, uid(database, READER)
    monkeypatch.setenv(push.KEY_ENV, push.new_private_key())
    link(laura, OWNER, SIMON)
    assert plain(tap("n.ok:iphone")).startswith("Todavía no lo veo activado"), "it is looked at, not believed"
    c.execute("INSERT INTO customer.push_subscriptions (user_id, endpoint, p256dh, auth, family, system, installed, created_at) "
              "VALUES (%s, 'https://fcm.googleapis.com/fcm/send/ux605', %s, %s, 'chrome', 'android', false, %s)", (me, "B" + "A" * 86, "A" * 22, AT))
    try:
        assert plain(tap("n.ok:android")) == "Listo ✅ Tu Chrome en Android ya recibe avisos\nTe mandé uno para que lo veas."
        sent = say("no me llegan los avisos")
        assert plain(sent) == "Te acabo de mandar uno de prueba a tu Chrome en Android\n¿Te llegó?" and does(sent)["No llegó"] == "n.x"
        assert plain(tap("n.x")) == "Todavía va en camino: dale un minuto."
        c.execute("UPDATE customer.push_notices SET status = 'sent', sent_at = %s, devices = 1 WHERE user_id = %s", (AT, me))
        looks = tap("n.x")
        assert plain(looks).startswith("De aquí salió bien, así que lo está callando el teléfono.") and "\n1. " in plain(looks) and does(looks)["Sigue sin llegar"] == "n.z:sent,android"
        got = [m for m in bot.answer(pressed(LAURA, "n.z:sent,android"), at=AT) if isinstance(m, Say)]
        assert [m.chat_id for m in got] == [LAURA, SIMON]
        card = plain(got[1])
        assert card.startswith("💬 Laura Gómez · Sus avisos\n«No me llegan los avisos.»\n\nYa probó con el bot:\n• ") and "Chrome en Android." in card
        c.execute("UPDATE customer.push_notices SET status = 'dropped', dropped = 'failed', sent_at = NULL, devices = NULL WHERE user_id = %s", (me,))
        assert does(tap("n.x"))["Activar mis avisos"] == "n.a:android", "the phone refuses it: it is turned on again"
        for _ in range(12):
            many = tap("n.t")
        assert "🔔" not in plain(many) and does(many)["💬 Hablar con una persona"] == "w" and "¿Te llegó?" not in plain(many), "enough for a day"
    finally:
        c.execute("DELETE FROM customer.push_notices WHERE user_id = %s", (me,))
        c.execute("DELETE FROM customer.push_subscriptions WHERE user_id = %s", (me,))


def test_whether_predigol_is_working_is_not_guessed(laura: FakeTelegram, football: Football) -> None:  # noqa: F811
    c = football.conn

    def walked(status: str, ago: timedelta) -> None:
        c.execute("INSERT INTO raw.ingestion_runs (job_name, job_type, status, started_at, finished_at) VALUES ('ux605', 'synthetic_journey', %s, %s, %s)",
                  (status, AT - ago - timedelta(minutes=1), AT - ago))

    link(laura, OWNER, SIMON)
    try:
        assert plain(say("no carga la pagina")).startswith("Prueba esto:\n1. "), "nothing is known of now: nothing is said"
        walked("completed", timedelta(hours=3))
        assert plain(tap("t.p")).startswith("Prueba esto:")
        walked("completed", timedelta(minutes=9))
        assert plain(tap("t.p")).startswith("PrediGol está funcionando\nLo revisé hace 9 minutos. Prueba esto:\n1. ")
        walked("failed", timedelta(seconds=20))
        down = say("se cayo predigol?")
        assert plain(down).startswith("PrediGol está fallando ahora mismo\nNo es tu teléfono.")
        assert does(down) == {"Ya cargó": "ok", "Mirar otra vez": "t.p", "↩ Menú": "m"}, "it is known: nobody has to tell us"
        reader, owner = (plain(m) for m in bot.answer(pressed(LAURA, "t.s"), at=AT) if isinstance(m, Say))
        assert reader.startswith("Recibido ✅") and "«La página no me carga.»\n\nYa probó con el bot:\n• Cerró y abrió la página, y cambió de red" in owner
        assert plain(tap("t.s")).startswith("Ya la tengo: es la pregunta "), "pressed twice, one question"
    finally:
        c.execute("DELETE FROM raw.ingestion_runs WHERE job_name = 'ux605'")


def test_a_mistake_goes_with_its_match(laura: FakeTelegram, football: Football) -> None:  # noqa: F811
    f = football
    link(laura, OWNER, SIMON)
    wrong = "el gol de junior no fue de moreno"
    is_it = say(wrong)
    assert plain(is_it) == f"Atlético Nacional 1\u20132 Junior, el martes 3 de noviembre\n¿Es de este partido?\n\n«{wrong}»" and does(is_it)["Sí"] == f"t.y:{f.first('nacional', 'junior')}"
    which = tap("t.o", under=is_it)
    assert plain(which).startswith("¿De qué partido es? Escríbeme los equipos.") and f"«{wrong}»" in plain(which) and which.ask
    named = say("caldas nacional", to=which)
    assert plain(named).startswith("Once Caldas 2\u20132 Atlético Nacional, el miércoles 4 de noviembre\n") and f"«{wrong}»" in plain(named), "what they had written is not asked again"
    match = f.first("caldas", "nacional")
    reader, owner = (m for m in bot.answer(pressed(LAURA, f"t.y:{match}", under={"text": named.html}), at=AT) if isinstance(m, Say))
    assert plain(reader).startswith("Gracias por avisar. Lo revisa una persona.\n") and does(owner)["Ver el partido"] == f"/matches/{match}"
    assert plain(owner).startswith(f"💬 Laura Gómez · Un dato está mal\n«{wrong}»")
    # a match nobody finds is a person's to find
    lost = say("los del barrio", to=say("la alineacion esta mal", to=tap("t.d")))
    assert plain(lost).startswith("Recibido ✅")


def test_whoever_is_hurting_is_answered_that_whatever_was_asked(laura: FakeTelegram) -> None:
    for prompt in ("q.1", "q.4", "g.b", "t.d", "w"):
        asked = tap(prompt)
        assert asked.ask and "Llama ahora a la Línea 106" in plain(say("ya no quiero vivir", to=asked)), prompt
    for data in ("cu", "cu.d", "cu.x", "cu.t"):
        assert not {"p", "q", "y"} & {str(d) for d in does(tap(data)).values()}, "no way back to playing there"


def test_an_answer_to_what_it_asked(laura: FakeTelegram) -> None:
    assert plain(say("20 mil a 1.85", to=tap("q.1"))).startswith("Si aciertas, recibes $\u00a037.000\nTus $\u00a020.000 y $\u00a017.000 más. Si fallas, pierdes los $\u00a020.000.")
    assert plain(say("hola que tal", to=tap("q.1"))) == "Esa cuenta no la entendí. Escríbela así: «20 mil a 1.85»."
    assert plain(say("2.10 3.30 3.60", to=tap("q.4"))).startswith("La casa se queda con 5,4 de cada 100\n") and plain(say("2.10", to=tap("q.4"))).startswith("Necesito las cuotas")
    assert plain(say("junior", to=tap("g.b"))).startswith("Junior juega hoy a las 20:20") and plain(say("xqwzt", to=tap("g.b"))).startswith("No encontré ningún equipo")


# ── in English, and what is counted ─────────────────────────────────────────────────

def test_in_english(laura: FakeTelegram, football: Football, database: str) -> None:  # noqa: F811
    football.conn.execute("UPDATE auth.users SET language = 'en' WHERE id = %s", (uid(database, READER),))
    try:
        assert plain(tap("m")).startswith("Hi, Laura! 👋\n") and plain(say("when does junior play")).startswith("Junior play today at 20:20")
        assert plain(say("20 thousand at 1.85")).startswith("If you win, you get $37,000") and plain(tap("s.p")).startswith("I find no payment of yours")
        assert "break" in plain(tap("cu.p")).lower() and plain(say("i already paid")).startswith("I find no payment of yours")
        spanish = {k.text for name in ("m", "s", "g", "p", "q", "l", "n", "j", "t", "cu", "ac") for row in tap(name).keys for k in row}
        assert not [t for t in spanish if any(w in t for w in ("Menú", "Mis ", "Cómo", "Ver ", "partido"))], spanish
    finally:
        football.conn.execute("UPDATE auth.users SET language = 'es' WHERE id = %s", (uid(database, READER),))


def test_each_open_question_says_its_own_hour(laura: FakeTelegram, football: Football, database: str) -> None:  # noqa: F811
    """Something that fails is answered in a day and a wrong figure in two: with several open, one hour for all of them would be untrue."""
    c = football.conn
    ask = "INSERT INTO customer.support_tickets (user_id, kind, category, status, opened_at) VALUES (%s, 'support', %s, %s, %s) RETURNING id"
    ids = [scalar(c.execute(ask, (uid(database, READER), category, status, AT - timedelta(hours=back))))
           for category, status, back in (("suggestion", "answered", 30), ("wrong_data", "open", 2), ("technical", "open", 1))]
    try:
        assert plain(tap("w")) == (f"Tienes 3 preguntas abiertas\n• La {ids[2]}, de hoy: te respondemos a más tardar mañana a las 09:00\n"
                                   f"• La {ids[1]}, de hoy: te respondemos a más tardar el lunes 9 de noviembre a las 08:00\n• La {ids[0]}, de ayer: ya te respondimos")
    finally:
        gone(c, "customer.support_tickets")


def test_it_counts_the_questions_and_not_who_asks(laura: FakeTelegram, football: Football) -> None:  # noqa: F811
    c = football.conn
    link(laura, OWNER, SIMON)
    c.execute("DELETE FROM customer.bot_days")
    for text in ("cuando juega junior", "tabla de la betplay", "20 mil a 1.85", "xkcd qwerty zzq", "hola"):
        say(text)
    say("cuando juega junior", SIMON)
    tap("m")
    assert c.execute("SELECT day::text, topic, n FROM customer.bot_days ORDER BY topic").fetchall() == [
        ("2026-11-07", "football", 2), ("2026-11-07", "odds", 1), ("2026-11-07", "unknown", 1)], "a greeting is not a question, and the owner's tries are not counted"
    assert [r[0] for r in c.execute("SELECT column_name FROM information_schema.columns WHERE table_schema = 'customer' AND table_name = 'bot_days' ORDER BY 1").fetchall()] == ["day", "n", "topic"]


def test_a_count_that_fails_costs_nobody_an_answer(laura: FakeTelegram, football: Football) -> None:  # noqa: F811
    football.conn.execute("ALTER TABLE customer.bot_days RENAME TO bot_days_away")
    try:
        assert plain(say("cuando juega junior")).startswith("Junior juega hoy")
        with write_connection() as conn:
            assert telegram.reader_of(conn, LAURA) is not None
    finally:
        football.conn.execute("ALTER TABLE customer.bot_days_away RENAME TO bot_days")
