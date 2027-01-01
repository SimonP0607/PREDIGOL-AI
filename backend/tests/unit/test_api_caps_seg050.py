"""How much one reader may ask of the API and how much one network (SEG-050): two people who read in the same house no longer share what one may ask, and sessions that
are made up give nothing more than the network has."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from fbi.api.app import PEOPLE_BEHIND_ONE_ADDRESS, create_app
from fbi.auth.settings import session_settings

HOME, AWAY = "198.51.100.7", "203.0.113.9"
MOST = 4


@pytest.fixture
def app(monkeypatch: pytest.MonkeyPatch) -> object:
    monkeypatch.setenv("FBI_API_RATE_LIMIT", str(MOST))
    return create_app()


def reads(app: object, *, ip: str = HOME, session: str | None = None, times: int = 1) -> list[int]:
    c = TestClient(app, client=(ip, 50000))  # type: ignore[arg-type]
    headers = {"cookie": f"{session_settings().cookie_name}={session}"} if session else {}
    return [c.get("/api/v1/nothing-here", headers=headers).status_code for _ in range(times)]


def test_each_reader_of_a_house_has_their_own(app: object) -> None:
    assert reads(app, session="ana", times=MOST + 1) == [404] * MOST + [429]
    assert reads(app, session="beto", times=MOST) == [404] * MOST, "the other one goes on reading"
    assert reads(app, times=MOST + 1) == [404] * MOST + [429], "who has no session shares the connection's"
    assert reads(app, ip=AWAY, session="ana") == [429], "a reader is the same one wherever they are"
    assert reads(app, ip=AWAY, session="carla") == [404]


def test_sessions_that_are_made_up_give_no_more_than_the_network_has(app: object) -> None:
    got = [reads(app, session=f"made-up-{n}")[0] for n in range(MOST * PEOPLE_BEHIND_ONE_ADDRESS + 3)]
    assert got == [404] * (MOST * PEOPLE_BEHIND_ONE_ADDRESS) + [429] * 3
    assert reads(app, ip=AWAY, session="ana") == [404]


def test_an_ipv6_line_is_one_network(app: object) -> None:
    got = [reads(app, ip=f"2001:db8:1:2::{n:x}")[0] for n in range(1, MOST + 2)]
    assert got == [404] * MOST + [429]
