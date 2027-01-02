"""The notices of «La polla» (UX-563) against the migrated database: the scores a reader has still to say, and where they ended.

* Once for each round and at most once a day, six hours before the first match without a score - the evening before, when that hour falls at night -,
  and only to whoever has said none of it.
* Where they ended, once the group ended. Not to who left the notice, an account that cannot open the page nor somebody in a pause.

The job runs with the messenger's own user under xdist (SEG-020), as the loop does: it never reads a score.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import psycopg
import pytest

from fbi.customer import membership
from fbi.customer import push as rules
from fbi.messaging import push, push_jobs
from tests.integration import as_the_messenger
from tests.integration.conftest import XDIST_WORKER, Seed
from tests.integration.helpers import scalar

pytestmark = pytest.mark.integration

AT = datetime(2027, 2, 5, 18, 0, tzinfo=UTC)
"""A Friday, 1:00 p. m. in Bogotá."""
HOUR, DAY = timedelta(hours=1), timedelta(days=1)
FOUR, FIVE = "Apertura - 4", "Apertura - 5"
tell: Callable[..., int] = as_the_messenger.as_the_messenger(push_jobs.pool_notices) if XDIST_WORKER else push_jobs.pool_notices


class World:
    def __init__(self, conn: psycopg.Connection[Any], seed: Seed) -> None:
        self.conn, self.seed, self.n = conn, seed, 0
        self.teams = [int(scalar(conn.execute("INSERT INTO core.teams (provider_team_id, name) VALUES (%s, %s) RETURNING id", (7_764_000 + i, name))))
                      for i, name in enumerate(("Nacional", "Millonarios"))]

    def match(self, kickoff: datetime, label: str = FOUR) -> int:
        self.n += 1
        return int(scalar(self.conn.execute(
            "INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at, round) VALUES (%s, %s, %s, %s, %s, %s) RETURNING id",
            (7_764_100 + self.n, self.seed.season_id, *self.teams, kickoff, label))))

    def reader(self, name: str, *, device: bool = True, left: bool = False) -> int:
        user = int(scalar(self.conn.execute(
            "INSERT INTO auth.users (email, display_name, password_hash, role, language, timezone) VALUES (%s, %s, '$argon2id$v=19$m=65536,t=3,p=4$cm9sZXM$cm9sZXM', "
            "'USER', 'es', 'America/Bogota') RETURNING id", (f"{name}.ux563@example.org", name))))
        if device:
            self.conn.execute("INSERT INTO customer.push_subscriptions (user_id, endpoint, p256dh, auth, family, system) VALUES (%s, %s, %s, %s, 'chrome', 'android')",
                              (user, f"https://fcm.googleapis.com/fcm/send/{name}", "B" + "A" * 86, "A" * 22))
        if left:
            self.conn.execute("INSERT INTO customer.preferences (user_id, notice_level, push_off) VALUES (%s, 'mine', '{pools}')", (user,))
        return user

    def pool(self, *readers: int, name: str = "Los primos", tournament: str | None = None) -> int:
        """A group of the first one, with the others in it."""
        pid = int(scalar(self.conn.execute(
            "INSERT INTO customer.pools (code, name, owner_id, competition_season_id, tournament, since, created_at) VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id",
            (f"ux563{readers[0]:07d}"[:12], name, readers[0], self.seed.season_id, tournament, AT - DAY, AT - DAY))))
        for user in readers:
            self.conn.execute("INSERT INTO customer.pool_members (pool_id, user_id) VALUES (%s, %s)", (pid, user))
        return pid

    def says(self, user: int, *fids: int) -> None:
        for fid in fids:
            self.conn.execute("INSERT INTO customer.score_guesses (user_id, fixture_id, home, away) VALUES (%s, %s, 1, 0)", (user, fid))

    def told(self, user: int) -> list[tuple[Any, ...]]:
        return self.conn.execute("SELECT title, body, url FROM customer.push_notices WHERE user_id = %s AND category = 'pools' ORDER BY id", (user,)).fetchall()


@pytest.fixture()
def world(db: psycopg.Connection[Any], seed: Seed, monkeypatch: pytest.MonkeyPatch) -> World:
    monkeypatch.setenv(push.KEY_ENV, push.new_private_key())
    for name in (rules.SWITCH, rules.INBOX_SWITCH):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(membership, "enforced", lambda: False)
    return World(db, seed)


def test_the_scores_still_to_say_once_a_round_and_once_a_day(world: World) -> None:
    lazy, done, left = world.reader("floja"), world.reader("lista"), world.reader("sin-aviso", left=True)
    pool = world.pool(lazy, done, left, tournament="Apertura")
    first, second, third = world.match(AT + 6 * HOUR), world.match(AT + DAY), world.match(AT + 8 * DAY - HOUR, FIVE)
    world.match(AT + 2 * HOUR, "Clausura - 1")  # of another tournament
    world.says(done, first, second)
    assert tell(world.conn, at=AT - HOUR) == 0, "seven hours before is early"
    assert tell(world.conn, at=AT) == 1
    assert world.told(lazy) == [("Te faltan 2 marcadores", "El primero cierra hoy a las 19:00: Nacional\u2013Millonarios.", f"/polla/{pool}")]
    assert world.told(done) == [] == world.told(left)
    assert tell(world.conn, at=AT + HOUR) == 0 and tell(world.conn, at=AT + 18 * HOUR) == 0, "of the same round there is one"
    # the next one starts at noon: six hours before is still night, so it is told the evening before
    assert tell(world.conn, at=AT + 7 * DAY + 6 * HOUR) == 0 and tell(world.conn, at=AT + 7 * DAY + 7 * HOUR) == 2
    assert world.told(lazy)[1][:2] == ("Te falta 1 marcador", "Nacional\u2013Millonarios cierra mañana a las 12:00.") and len(world.told(done)) == 1
    assert third


def test_two_rounds_of_the_same_day_are_one_notice(world: World) -> None:
    me = world.reader("lectora")
    world.pool(me)
    world.match(AT + 6 * HOUR)
    assert tell(world.conn, at=AT) == 1
    world.match(AT + 7 * HOUR, FIVE)
    world.conn.execute("DELETE FROM core.fixtures WHERE round = %s AND provider_fixture_id > 7764000", (FOUR,))
    assert tell(world.conn, at=AT + 2 * HOUR) == 0, "one a day"


def test_who_cannot_open_it_or_asked_for_a_pause_is_not_told(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    limited, pause, football, silent = (world.reader(n) for n in ("vencida", "pausa", "solo-futbol", "sin-aparato"))
    world.conn.execute("DELETE FROM customer.push_subscriptions WHERE user_id = %s", (silent,))
    world.pool(limited, pause, football, silent)
    world.match(AT + 5 * HOUR)
    world.conn.execute("INSERT INTO customer.wellbeing (user_id, paused_until) VALUES (%s, %s)", (pause, AT + 3 * DAY))
    world.conn.execute("INSERT INTO customer.wellbeing (user_id, football_only) VALUES (%s, true)", (football,))
    real = membership.of_many

    def of_many(conn: Any, users: Any, at: Any = None) -> dict[int, membership.Membership]:
        out = real(conn, users, at)
        return {u: (membership.compute([], [], AT, enforce=True) if u == limited else m) for u, m in out.items()}

    monkeypatch.setattr(membership, "of_many", of_many)
    assert tell(world.conn, at=AT) == 1
    assert [len(world.told(u)) for u in (limited, pause, football, silent)] == [0, 0, 1, 0], "it is football: «Solo fútbol» has it"


def test_where_they_stand_when_a_round_ends(world: World) -> None:
    """The board the owner approved on 30 Dec 2026: «Terminó la fecha: vas 2.º de 8», «En «La polla de la oficina»»."""
    ana, bea, dani, eva = world.reader("ana"), world.reader("bea"), world.reader("dani"), world.reader("eva", left=True)
    office, cousins = world.pool(ana, bea, dani, eva, name="La polla de la oficina"), world.pool(bea, ana, name="Los primos")
    world.conn.execute("UPDATE customer.pools SET last_round = %s, last_round_at = %s, predigol = (id = %s) WHERE id = ANY(%s)", (FOUR, AT - HOUR, office, [office, cousins]))
    for pool, user, place in ((office, ana, 2), (office, bea, 1), (cousins, bea, 1), (office, eva, 4)):
        world.conn.execute("UPDATE customer.pool_members SET last_place = %s WHERE pool_id = %s AND user_id = %s", (place, pool, user))
    assert tell(world.conn, at=AT) == 2 and tell(world.conn, at=AT + HOUR) == 0, "once, whatever the groups they are in"
    assert world.told(ana) == [("Terminó la fecha: vas 2.º de 5", "En «La polla de la oficina».", f"/polla/{office}#tab=tabla")]
    assert world.told(bea) == [("Terminó la fecha en tus 2 pollas", "Vas 1.º de 5 en «La polla de la oficina» y 1.º de 2 en «Los primos».", "/polla")]
    assert world.told(dani) == [] == world.told(eva), "he said no score of that round, and she left them"
    world.conn.execute("UPDATE customer.pools SET last_round = 'Round of 16', last_round_at = %s WHERE id = %s", (AT + DAY, office))
    assert tell(world.conn, at=AT + DAY) == 2 and world.told(ana)[1][0] == "Terminó la ronda: vas 2.º de 5"
    late = world.pool(dani, eva, name="Los de siempre")
    world.conn.execute("UPDATE customer.pools SET last_round = %s, last_round_at = %s WHERE id = %s", (FIVE, AT - 2 * DAY, late))
    world.conn.execute("UPDATE customer.pool_members SET last_place = 1 WHERE pool_id = %s", (late,))
    assert tell(world.conn, at=AT + DAY) == 0, "a round of the day before yesterday is no news"


def test_where_each_one_ended(world: World) -> None:
    winner, second, alone = world.reader("primera"), world.reader("segundo"), world.reader("sola")
    pool, small = world.pool(winner, second, name="Los primos"), world.pool(alone, name="Yo sola")
    assert tell(world.conn, at=AT) == 0
    world.conn.execute("UPDATE customer.pools SET ended_at = %s, predigol = (id = %s) WHERE id = ANY(%s)", (AT - HOUR, pool, [pool, small]))
    for user, place in ((winner, 1), (second, 3), (alone, 1)):
        world.conn.execute("UPDATE customer.pool_members SET place = %s WHERE user_id = %s", (place, user))
    assert tell(world.conn, at=AT) == 2 and tell(world.conn, at=AT + HOUR) == 0, "once"
    assert world.told(winner) == [("Terminó «Los primos»", "Quedaste 1.º de 3. ¡Ganaste!", f"/polla/{pool}#tab=tabla")], "PrediGol is one of the three"
    assert world.told(second) == [("Terminó «Los primos»", "Quedaste 3.º de 3.", f"/polla/{pool}#tab=tabla")] and world.told(alone) == [], "alone there is nothing to tell"
