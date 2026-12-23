"""SEG-028 (H-AUT-08): an API started as production refuses the settings that suit http://localhost."""

from __future__ import annotations

import base64
from collections.abc import Iterator

import pytest

from fbi.auth.settings import reset as reset_auth_settings
from fbi.core.config import reset_cache


@pytest.fixture
def production(monkeypatch: pytest.MonkeyPatch) -> Iterator[pytest.MonkeyPatch]:
    monkeypatch.setenv("FBI_ENV", "production")
    monkeypatch.setenv("FBI_AUTH_SECRET_KEY", base64.b64encode(b"k" * 32).decode())
    for name in ("SECURE", "NAME", "SAMESITE"):
        monkeypatch.delenv(f"FBI_SESSION_COOKIE_{name}", raising=False)
    monkeypatch.setenv("FBI_API_WARM", "0")
    reset_cache()
    reset_auth_settings()
    yield monkeypatch
    monkeypatch.undo()
    reset_cache()
    reset_auth_settings()


@pytest.mark.parametrize(("secure", "name", "starts"), [
    (None, None, False), ("1", None, False), (None, "__Host-predigol_session", False), ("0", "__Host-predigol_session", False),
    ("1", "__Host-predigol_session", True)])
def test_a_production_api_starts_only_with_a_cookie_of_its_own(production: pytest.MonkeyPatch, secure: str | None, name: str | None,
                                                               starts: bool) -> None:
    from fbi.api.app import create_app

    for key, value in (("FBI_SESSION_COOKIE_SECURE", secure), ("FBI_SESSION_COOKIE_NAME", name)):
        if value is not None:
            production.setenv(key, value)
    reset_auth_settings()
    if starts:
        assert create_app() is not None
    else:
        with pytest.raises(RuntimeError, match="FBI_SESSION_COOKIE_SECURE"):
            create_app()
