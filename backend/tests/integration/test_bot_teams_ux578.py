"""When a team plays, for whoever asks PrediGol's bot (UX-578), through its webhook and a real database with the page's search in it.

* The owner's own question, with its letters swapped, gets Atlético Nacional's next match and how the last one ended - and not what happens when a membership ends.
* Of the teams with one name the reader's comes first, then their country's, and the others are a button away; a side of women or youths, only if it is asked for.
* A match being played, one whose hour the league has not said, one of two teams, a player's club, and a team with nothing ahead.
* A team is followed with one tap, with what the reader had. The day's matches are the day's, whoever they follow.
* Who may read it is who may read football on the page. In the group it is answered in its topic of help, for everybody.
* Nothing of a price, a probability or a forecast; a request for one is answered as before.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any

import psycopg
import pytest

from fbi.core.clock import FrozenClock, set_clock
from fbi.customer import bot_teams, community, consents
from tests.integration.conftest import Seed
from tests.integration.helpers import scalar
from tests.integration.test_telegram_readers_ux537 import (  # noqa: F401  (the bot's fixtures and its Telegram)
    AT,
    LAURA,
    NOBODY,
    READER,
    FakeTelegram,
    database,
    keys,
    link,
    one,
    pressed,
    tg,
    uid,
    wrote,
)

pytestmark = pytest.mark.integration

TEAMS: dict[str, tuple[str, str | None, bool]] = {
    "nacional": ("Atlético Nacional", "Colombia", False), "nacional_w": ("Atlético Nacional W", "Colombia", False), "madeira": ("Nacional", "Portugal", False),
    "montevideo": ("Club Nacional", "Uruguay", False), "quito": ("El Nacional", "Ecuador", False), "junior": ("Junior", "Colombia", False),
    "boca": ("Boca Juniors", "Argentina", False), "cali": ("Deportivo Cali", "Colombia", False), "america": ("América de Cali", "Colombia", False),
    "aguilas": ("América", "Mexico", False), "caldas": ("Once Caldas", "Colombia", False), "bayern": ("Bayern München", "Germany", False),
    "colombia": ("Colombia", "Colombia", True), "corea": ("South Korea", "South-Korea", True), "inter": ("Inter", "Italy", False),
    "bogota": ("Internacional de Bogotá", "Colombia", False), "boca_cali": ("Boca Juniors de Cali", "Colombia", False),
}
ID, LEAGUE = 7_780_000, 7_780


def at(day: int, hour: int, minute: int = 0) -> datetime:
    """An hour of November in Bogotá."""
    return datetime(2026, 11, day, hour, minute, tzinfo=UTC) + timedelta(hours=5)


class Football:
    """The teams, their matches and the search of one test."""

    def __init__(self, conn: psycopg.Connection[Any]) -> None:
        self.conn, self.n = conn, 0
        league = scalar(conn.execute("INSERT INTO core.competitions (provider_league_id, name, country, type, entity_scope, competition_type, tier, is_tracked) "
                                     "VALUES (%s, 'Primera A', 'Colombia', 'league', 'club', 'domestic_league', 2, true) RETURNING id", (LEAGUE,)))
        self.season = int(scalar(conn.execute("INSERT INTO core.competition_seasons (competition_id, season) VALUES (%s, 2026) RETURNING id", (league,))))
        self.ids = {name: int(scalar(conn.execute("INSERT INTO core.teams (provider_team_id, name, country, is_national) VALUES (%s, %s, %s, %s) RETURNING id",
                                                  (ID + i, *TEAMS[name])))) for i, name in enumerate(TEAMS)}
        player = scalar(conn.execute("INSERT INTO core.players (provider_player_id, name) VALUES (%s, 'Luis Díaz') RETURNING id", (ID,)))
        conn.execute("INSERT INTO core.squad_members (team_id, provider_player_id, player_name, first_seen_at, last_seen_at, payload_hash, player_id) "
                     "VALUES (%s, %s, 'Luis Díaz', %s, %s, 'ux578', %s)", (self.ids["bayern"], ID, AT - timedelta(days=90), AT, player))

    def match(self, home: str, away: str, kickoff: datetime, *, state: str = "NS", goals: tuple[int, int] | None = None, pens: tuple[int, int] | None = None,
              round_: str | None = None, venue: str | None = None) -> int:
        self.n += 1
        group = {"NS": "scheduled", "TBD": "scheduled", "1H": "live"}.get(state, "finished")
        fid = int(scalar(self.conn.execute(
            "INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at, status_short, status_group, round, venue_name, "
            "venue_city) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING id",
            (ID + self.n, self.season, self.ids[home], self.ids[away], kickoff, state, group, round_, venue, None if venue is None else "Múnich"))))
        if goals is not None:
            self.conn.execute("INSERT INTO core.fixture_results (fixture_id, goals_home, goals_away, pen_home, pen_away) VALUES (%s, %s, %s, %s, %s)",
                              (fid, *goals, *(pens or (None, None))))
        return fid

    def first(self, home: str, away: str) -> int:
        return int(scalar(self.conn.execute("SELECT id FROM core.fixtures WHERE home_team_id = %s AND away_team_id = %s ORDER BY kickoff_at LIMIT 1", (self.ids[home], self.ids[away]))))

    def ready(self) -> None:
        self.conn.execute("REFRESH MATERIALIZED VIEW core.search_entries")


def forget(conn: psycopg.Connection[Any]) -> None:
    conn.execute("DELETE FROM customer.favorites WHERE team_id IN (SELECT id FROM core.teams WHERE provider_team_id BETWEEN %s AND %s)", (ID, ID + 99))
    conn.execute("DELETE FROM core.fixture_results WHERE fixture_id IN (SELECT id FROM core.fixtures WHERE provider_fixture_id BETWEEN %s AND %s)", (ID, ID + 999))
    conn.execute("DELETE FROM core.fixtures WHERE provider_fixture_id BETWEEN %s AND %s", (ID, ID + 999))
    conn.execute("DELETE FROM core.squad_members WHERE provider_player_id = %s", (ID,))
    conn.execute("DELETE FROM core.players WHERE provider_player_id = %s", (ID,))
    conn.execute("DELETE FROM core.teams WHERE provider_team_id BETWEEN %s AND %s", (ID, ID + 99))
    conn.execute("DELETE FROM core.competition_seasons WHERE competition_id IN (SELECT id FROM core.competitions WHERE provider_league_id IN (%s, %s, 94))", (LEAGUE, LEAGUE + 1))
    conn.execute("DELETE FROM core.competitions WHERE provider_league_id IN (%s, %s, 94)", (LEAGUE, LEAGUE + 1))


@pytest.fixture()
def football(database: str, seed: Seed) -> Iterator[Football]:  # noqa: F811
    with psycopg.connect(database, autocommit=True) as conn:
        forget(conn)
        yield Football(conn)
        forget(conn)
        conn.execute("REFRESH MATERIALIZED VIEW core.search_entries WITH NO DATA")  # as a database without it is: other files count on it


@pytest.fixture()
def laura(tg: FakeTelegram, football: Football) -> FakeTelegram:  # noqa: F811
    """A reader in Colombia, linked, on a Saturday at ten; Nacional plays tonight and drew on Wednesday."""
    football.match("caldas", "nacional", at(4, 19, 30), state="FT", goals=(2, 2))
    football.match("nacional", "junior", at(7, 20, 20))
    football.match("madeira", "boca", at(8, 13))
    football.ready()
    link(tg, READER, LAURA)
    return tg


NACIONAL = "<b>Atlético Nacional juega hoy a las 20:20</b>\nAtlético Nacional \u2013 Junior\nEl último: Once Caldas 2\u20132 Atlético Nacional, el miércoles 4 de noviembre."


def ask(tg: FakeTelegram, text: str) -> str:  # noqa: F811
    return str(one(tg, wrote(LAURA, text))["text"])


def test_the_owners_question_is_answered_with_the_match(laura: FakeTelegram, football: Football) -> None:
    said = one(laura, wrote(LAURA, "Cuanod juega nacional?"))
    assert said["text"] == NACIONAL
    ids = football.ids
    does = keys(said)
    others = does.pop("No es ese").removeprefix("eo:").split(",")
    match = football.first("nacional", "junior")
    assert does == {"Ver el partido": f"/matches/{match}", "Dónde lo dan": f"g.v:{match}", "Quién no juega": f"g.q:{match}", "Cómo llega Atlético Nacional": f"g.f:{ids['nacional']}",
                    "Sus noticias": f"g.n:{ids['nacional']}", "⭐ Seguir a este equipo": f"ef:{ids['nacional']}", "↩ Menú": "m"}, "the match, and the team of whoever asks"
    assert sorted(int(i) for i in others) == sorted(ids[name] for name in ("madeira", "montevideo", "quito"))
    for same in ("¿Cuándo juega el Nacional?", "a qué hora juega nacional hoy", "contra quien juega nacional", "Nacional", "cuando juega nacinal", "when does nacional play?"):
        assert ask(laura, same) == NACIONAL, same
    assert ask(laura, "¿cómo quedó Nacional?") == ("<b>Once Caldas 2\u20132 Atlético Nacional</b>\nFue el miércoles 4 de noviembre.\n"
                                                  "El próximo: Atlético Nacional \u2013 Junior, hoy a las 20:20.")


def test_the_others_of_that_name_are_a_button_away(laura: FakeTelegram, football: Football) -> None:
    ids = football.ids
    which = one(laura, pressed(LAURA, f"eo:{ids['madeira']},{ids['montevideo']},{ids['quito']},x,999999999"))
    assert which["text"] == "¿Cuál de estos?"
    assert keys(which) == {"Nacional (Portugal)": f"e:{ids['madeira']}", "Club Nacional (Uruguay)": f"e:{ids['montevideo']}", "El Nacional (Ecuador)": f"e:{ids['quito']}", "↩ Menú": "m"}
    assert one(laura, pressed(LAURA, f"e:{ids['madeira']}"))["text"] == "<b>Nacional juega mañana a las 13:00</b>\nNacional \u2013 Boca Juniors"
    assert one(laura, pressed(LAURA, f"e:{ids['montevideo']}"))["text"] == "<b>Club Nacional no tiene partidos programados</b>"
    assert ask(laura, "cuando juega el nacional de portugal").startswith("<b>Nacional juega mañana"), "its country, said"
    assert ask(laura, "cuando juega el nacional femenino") == "<b>Atlético Nacional Femenino no tiene partidos programados</b>"
    for gone in ("e:999999999", "e:x", "eo:", "eo:x", "e:²", "eo:²,³", "ef:²", "e:" + "9" * 30):  # by hand, one may send what one likes
        assert "¿En qué te ayudo?" in one(laura, pressed(LAURA, gone))["text"], gone


def test_each_reader_has_their_own_nacional(laura: FakeTelegram, football: Football, database: str) -> None:  # noqa: F811
    reader = uid(database, READER)
    football.conn.execute("UPDATE auth.users SET timezone = %s WHERE id = %s", ("America/Montevideo", reader))
    try:
        assert ask(laura, "cuando juega nacional").startswith("<b>Club Nacional "), "the one of their country"
        football.conn.execute("INSERT INTO customer.favorites (user_id, kind, ref_id, team_id, created_at) VALUES (%s, 'team', %s, %s, %s)",
                              (reader, football.ids["quito"], football.ids["quito"], AT))
        assert ask(laura, "cuando juega nacional").startswith("<b>El Nacional "), "the one they follow, before any other"
    finally:
        football.conn.execute("UPDATE auth.users SET timezone = %s WHERE id = %s", ("America/Bogota", reader))


def test_the_country_counts_for_the_first_division_and_a_whole_word(tg: FakeTelegram, football: Football) -> None:  # noqa: F811
    f = football
    second = scalar(f.conn.execute("INSERT INTO core.competitions (provider_league_id, name, country, type, entity_scope, competition_type, tier, is_tracked) "
                                   "VALUES (%s, 'Primera B', 'Colombia', 'league', 'club', 'domestic_league', 7, true) RETURNING id", (LEAGUE + 1,)))
    f.match("boca", "junior", at(9, 20))
    f.match("inter", "bogota", at(10, 20))
    f.season = int(scalar(f.conn.execute("INSERT INTO core.competition_seasons (competition_id, season) VALUES (%s, 2026) RETURNING id", (second,))))
    f.match("boca_cali", "quito", at(11, 20))
    f.ready()
    link(tg, READER, LAURA)
    assert ask(tg, "cuando juega boca").startswith("<b>Boca Juniors juega el lunes 9"), "the one of Buenos Aires, and not one of the second division"
    assert ask(tg, "cuando juega el inter").startswith("<b>Inter juega el martes 10"), "«inter» is not a word of «Internacional»"
    assert ask(tg, "cuando juega el internacional").startswith("<b>Internacional de Bogotá juega")
    assert ask(tg, "cuando juega el boca juniors de cali").startswith("<b>Boca Juniors de Cali juega")


def test_what_is_known_of_a_match_is_what_is_said(tg: FakeTelegram, football: Football) -> None:  # noqa: F811
    f = football
    f.match("colombia", "corea", AT - timedelta(minutes=30), state="1H")
    f.match("montevideo", "boca", at(1, 15), state="PEN", goals=(1, 1), pens=(4, 3))
    f.match("bayern", "madeira", at(14, 9, 30), venue="Allianz Arena")
    f.match("junior", "boca", at(18, 15), state="TBD")
    f.match("aguilas", "quito", AT - timedelta(hours=1))
    for a, b in (("cali", "america"), ("quito", "nacional"), ("caldas", "nacional_w"), ("montevideo", "madeira")):
        f.match(a, b, at(28, 16), round_="Apertura - 1")
    f.ready()
    link(tg, READER, LAURA)
    assert ask(tg, "¿juega Colombia hoy?") == "<b>Colombia está jugando ahora</b>\nColombia \u2013 Corea del Sur"
    assert ask(tg, "a que hora juega el america de mexico") == "<b>El partido de América empezó a las 09:00</b>\nAmérica \u2013 El Nacional", "it began, and nobody has said more"
    assert ask(tg, "cuando juega el cali") == ("<b>Deportivo Cali juega hacia el sábado 28 de noviembre</b>\nDeportivo Cali \u2013 América de Cali. "
                                              "El día y la hora están por confirmar."), "a whole round at one hour, three weeks ahead"
    assert ask(tg, "cuando juega el junior") == "<b>Junior juega el miércoles 18 de noviembre</b>\nJunior \u2013 Boca Juniors. La hora está por confirmar."
    assert ask(tg, "como quedo el nacional de uruguay") == ("<b>Club Nacional 1\u20131 Boca Juniors (4\u20133 en penaltis)</b>\nFue el domingo 1 de noviembre.\n"
                                                           "El próximo: Club Nacional \u2013 Nacional, hacia el sábado 28 de noviembre.")
    assert ask(tg, "¿cuándo juega Luis Díaz?") == "<b>Bayern München juega el sábado 14 de noviembre a las 09:30</b>\nBayern München \u2013 Nacional\nEs el equipo de Luis Díaz."
    assert "\nSe juega en Allianz Arena, Múnich.\n" in ask(tg, "dónde juega el bayern") + "\n"
    set_clock(FrozenClock(at(28, 10)))
    assert ask(tg, "cuando juega el cali").startswith("<b>Deportivo Cali juega hoy a las 16:00</b>"), "on its day the hour is the hour"


def test_a_match_of_two(laura: FakeTelegram, football: Football) -> None:
    for text in ("nacional vs junior", "¿a qué hora es Nacional contra Junior?", "cuando juegan nacional y junior"):
        said = one(laura, wrote(LAURA, text))
        assert said["text"] == "<b>Atlético Nacional \u2013 Junior es hoy a las 20:20</b>", text
        match = football.first("nacional", "junior")
        assert keys(said) == {"Ver el partido": f"/matches/{match}", "Dónde lo dan": f"g.v:{match}", "Quién no juega": f"g.q:{match}", "Entre ellos": f"g.h:{match}", "↩ Menú": "m"}
    assert ask(laura, "nacional vs boca") == "<b>Atlético Nacional \u2013 Boca Juniors: no hay ninguno programado</b>"
    assert "No doy pronósticos" in ask(laura, "quién gana, nacional o junior?"), "who wins is not said"


def test_nobody_of_that_name(laura: FakeTelegram) -> None:
    said = one(laura, wrote(LAURA, "¿cuándo juega Xqwzt?"))
    assert said["text"] == "No encontré ningún equipo que se llame así. Escríbelo completo, o mira los partidos en la página."
    assert keys(said) == {"Ver los partidos": "/matches", "💬 Hablar con una persona": "w", "↩ Menú": "m"}
    assert ask(laura, "cuando juega mi equipo").startswith("Todavía no sigues a ningún equipo"), "theirs"
    assert "Tu cuenta" in ask(laura, "hasta cuándo va mi membresía") or "membresía" in ask(laura, "hasta cuándo va mi membresía")


def test_a_team_is_followed_with_one_tap(laura: FakeTelegram, football: Football, database: str) -> None:  # noqa: F811
    nacional, reader = football.ids["nacional"], uid(database, READER)
    done = one(laura, pressed(LAURA, f"ef:{nacional}"))
    assert done["text"] == "Listo: ya sigues a Atlético Nacional."
    assert "⭐ Seguir a este equipo" not in keys(one(laura, wrote(LAURA, "cuando juega nacional")))
    assert "• Atlético Nacional: hoy a las 20:20 con Junior" in one(laura, pressed(LAURA, "g"))["text"]
    mine = football.conn.execute("SELECT count(*) FILTER (WHERE kind = 'team' AND team_id = %s), count(*) FROM customer.favorites WHERE user_id = %s", (nacional, reader)).fetchone()
    assert mine is not None and mine[0] == 1 and mine[1] > 1, "with what was suggested to whoever had not chosen"
    assert one(laura, pressed(LAURA, f"ef:{nacional}"))["text"] == done["text"], "twice is once"
    football.conn.execute("DELETE FROM customer.favorites WHERE user_id = %s", (reader,))
    others = [int(r[0]) for r in football.conn.execute("INSERT INTO core.teams (provider_team_id, name) SELECT %s + n, 'Otro ' || n FROM generate_series(50, 69) n RETURNING id",
                                                       (ID,)).fetchall()]
    for other in others:
        football.conn.execute("INSERT INTO customer.favorites (user_id, kind, ref_id, team_id, created_at) VALUES (%s, 'team', %s, %s, %s)", (reader, other, other, AT))
    assert one(laura, pressed(LAURA, f"ef:{nacional}"))["text"].startswith("Ya sigues 20 equipos, que es el máximo.")


def test_the_day_is_everybodys(laura: FakeTelegram) -> None:
    today = one(laura, wrote(LAURA, "¿qué partidos hay hoy?"))
    assert today["text"] == "<b>Hoy juegan</b>\n20:20  Atlético Nacional \u2013 Junior"
    assert keys(today) == {"Ver los partidos": "/matches", "⚽ Partidos y equipos": "g", "↩ Menú": "m"}
    assert ask(laura, "quién juega mañana") == "<b>Mañana juegan</b>\n13:00  Nacional \u2013 Boca Juniors"
    set_clock(FrozenClock(at(9, 10)))
    assert ask(laura, "partidos de hoy") == "Hoy ya no quedan partidos." and ask(laura, "partidos de mañana") == "Mañana no hay partidos."


def test_the_leagues_a_reader_knows_go_first(tg: FakeTelegram, football: Football) -> None:  # noqa: F811
    f = football
    portugal = scalar(f.conn.execute("INSERT INTO core.competitions (provider_league_id, name, type, entity_scope, competition_type, is_tracked) "
                                     "VALUES (94, 'Primeira Liga', 'league', 'club', 'domestic_league', true) RETURNING id"))
    for hour in range(11, 20):
        f.match("aguilas", "quito", at(7, hour))
    f.season = int(scalar(f.conn.execute("INSERT INTO core.competition_seasons (competition_id, season) VALUES (%s, 2026) RETURNING id", (portugal,))))
    f.match("nacional", "junior", at(7, 20, 20))
    f.match("cali", "america", AT - timedelta(minutes=50), state="2H")
    f.match("caldas", "boca", AT - timedelta(hours=3), state="FT", goals=(1, 0))
    f.match("bayern", "madeira", AT - timedelta(hours=3))  # nobody has said more of it: it is over
    f.ready()
    link(tg, READER, LAURA)
    said = ask(tg, "¿qué partidos hay hoy?").split("\n")
    assert said[1] == "Deportivo Cali \u2013 América de Cali, en juego"
    assert said[2:8] == [f"{hour}:00  América \u2013 El Nacional" for hour in range(11, 17)] and said[8] == "20:20  Atlético Nacional \u2013 Junior" and said[-1] == "Y 3 más en la página."


def test_who_may_read_it_is_who_may_read_football_on_the_page(laura: FakeTelegram, football: Football, monkeypatch: pytest.MonkeyPatch) -> None:
    for text in ("cuando juega nacional", "¿qué partidos hay hoy?"):
        said = one(laura, wrote(NOBODY, text))
        assert "Conecta tu cuenta" in said["text"] and "Junior" not in said["text"]
    assert "Conecta tu cuenta" in one(laura, pressed(NOBODY, f"e:{football.ids['nacional']}"))["text"]
    assert "Conecta tu cuenta" in one(laura, pressed(NOBODY, f"ef:{football.ids['nacional']}"))["text"]
    monkeypatch.setenv("FBI_CONSENT_GATE", "on")
    assert consents.gate_enabled()
    assert "acepta los términos" in ask(laura, "cuando juega nacional")


def test_without_the_search_the_rest_goes_on(laura: FakeTelegram, football: Football) -> None:
    football.conn.execute("REFRESH MATERIALIZED VIEW core.search_entries WITH NO DATA")
    assert "No encontré ningún equipo" in ask(laura, "cuando juega nacional")
    football.ready()


def test_in_the_group_it_is_said_for_everybody(laura: FakeTelegram, football: Football) -> None:
    g = community.Group(-1001234567890, None, {"news": 1, "today": 2, "challenge": 3, "help": 4}, None, AT, None, (), True)

    def asked(text: str) -> list[Any]:
        message = {"message_id": 9, "message_thread_id": 4, "text": text, "from": {"id": LAURA, "is_bot": False}}
        return community._question(football.conn, g, message, LAURA, 4, text, AT)

    [said] = asked("¿Cuándo juega Nacional?")
    assert said.html == NACIONAL.replace("20:20", "8:20\u00a0pm") and said.thread == 4 and said.reply_to == 9 and said.quiet
    assert [[(k.text, k.page) for k in row] for row in said.keys] == [[("Ver el partido", f"/matches/{football.first('nacional', 'junior')}")]]
    assert asked("nacional juega muy mal") == [], "two people talking"
    assert bot_teams.asked("nacional juega muy mal") is None
