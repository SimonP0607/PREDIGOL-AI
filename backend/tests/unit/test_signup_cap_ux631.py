"""UX-631: the registration's door never lets in more people a day than the day's e-mails can confirm."""

from __future__ import annotations

import pytest

from fbi.auth import signup


@pytest.mark.parametrize(("accounts", "mails", "door"), [
    (None, None, 72),        # the free plan of the e-mails: 90 a day, one for each new account
    ("20", None, 20),        # the owner asked for fewer
    (None, "2000", 100),     # a plan without a daily limit: the door's own default
    ("500", "2000", 500),
    ("500", "300", 120),     # with room, the welcome too: two each
    ("nonsense", "0", 0),    # no e-mail, no account that could be confirmed
])
def test_the_door_s_day_is_the_smaller_of_what_was_asked_and_what_can_be_confirmed(
        monkeypatch: pytest.MonkeyPatch, accounts: str | None, mails: str | None, door: int) -> None:
    for name, value in ((signup.DAILY_CAP_ENV, accounts), ("FBI_EMAIL_DAILY_CAP", mails)):
        if value is None:
            monkeypatch.delenv(name, raising=False)
        else:
            monkeypatch.setenv(name, value)
    assert signup.daily_cap() == door
