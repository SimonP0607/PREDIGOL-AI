"""Where the readers pay (SEG-051): the owner writes it on his computer and it ends in a file of the server that the API only reads. What is there is what is shown; what
cannot be understood shows nothing, so that no reader's money goes to a key that nobody wrote."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from fbi.customer import payment_requests as pay

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 40


@pytest.fixture
def folder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    for name in ("FBI_PAYMENT_HOLDER", "FBI_PAYMENT_BREB_KEY", "FBI_PAYMENT_QR_FILE"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv(pay.DETAILS_DIR_ENV, str(tmp_path))
    return tmp_path


def wrote(folder: Path, said: Any) -> None:
    (folder / pay.DETAILS).write_text(said if isinstance(said, str) else json.dumps(said, ensure_ascii=False), encoding="utf-8")


def shown() -> tuple[str, str | None, bool] | None:
    found = pay.info()
    return None if found is None else (found.holder, found.breb_key, found.has_qr)


def test_nothing_is_shown_while_he_has_written_nothing(folder: Path) -> None:
    assert shown() is None and "payment_not_configured" in pay.locks()


def test_what_he_writes_is_shown_at_once_and_so_is_what_he_changes(folder: Path) -> None:
    wrote(folder, {"holder": "  Ana   María Peña ", "breb_key": "@AnaPeña25", "qr": None})
    assert shown() == ("Ana María Peña", "@AnaPeña25", False) and "payment_not_configured" not in pay.locks()
    (folder / "qr-1.png").write_bytes(PNG)
    wrote(folder, {"holder": "Ana María Peña", "breb_key": None, "qr": "qr-1.png"})
    assert shown() == ("Ana María Peña", None, True) and pay.qr_bytes() == (PNG, "image/png")


def test_the_file_is_all_there_is_once_it_is_there(folder: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (folder / "old.png").write_bytes(PNG)
    monkeypatch.setenv("FBI_PAYMENT_HOLDER", "Titular de antes")
    monkeypatch.setenv("FBI_PAYMENT_BREB_KEY", "@antes")
    monkeypatch.setenv("FBI_PAYMENT_QR_FILE", str(folder / "old.png"))
    assert shown() == ("Titular de antes", "@antes", True), "the settings of before, while there is no file"
    wrote(folder, {"holder": "Titular de ahora", "breb_key": "@ahora", "qr": None})
    assert shown() == ("Titular de ahora", "@ahora", False), "and nothing of them afterwards"


@pytest.mark.parametrize("said", [
    "", "{", "[]", "null", '"@llave"', "7", "\x00",
    {}, {"holder": "Ana Peña"}, {"breb_key": "@ana"}, {"holder": "", "breb_key": "@ana"}, {"holder": "Ana Peña", "breb_key": ""},
    {"holder": ["Ana"], "breb_key": "@ana"}, {"holder": "Ana Peña", "breb_key": 3001234567}, {"holder": {"a": 1}, "breb_key": None, "qr": 1},
    {"holder": "A" * 81, "breb_key": "@ana"}, {"holder": "Ana Peña", "breb_key": "@" + "a" * 60}, {"holder": "Ana\u202ePeña", "breb_key": "@ana"},
    {"holder": "Ana Peña", "breb_key": None, "qr": "missing.png"}, {"holder": "Ana Peña", "breb_key": None, "qr": "pago.json"},
    {"holder": "Ana Peña", "breb_key": "@ana", "x": "y" * 10_000},
])
def test_what_cannot_be_understood_closes_the_payments(folder: Path, monkeypatch: pytest.MonkeyPatch, said: Any) -> None:
    monkeypatch.setenv("FBI_PAYMENT_HOLDER", "Titular de antes")
    monkeypatch.setenv("FBI_PAYMENT_BREB_KEY", "@antes")
    wrote(folder, said)
    assert shown() is None and "payment_not_configured" in pay.locks(), "and the ones of before do not come back"


@pytest.mark.parametrize("name", ["../secret.png", "/etc/secret.png", "sub/inside.png", "..", ".", "", "big.png", "empty.png", "page.html", "a\x00.png"])
def test_the_picture_is_one_of_that_folder_and_of_the_size_of_a_picture(folder: Path, name: str) -> None:
    (folder.parent / "secret.png").write_bytes(PNG)
    (folder / "sub").mkdir()
    (folder / "sub" / "inside.png").write_bytes(PNG)
    (folder / "big.png").write_bytes(b"\x00" * (pay.QR_MAX_BYTES + 1))
    (folder / "empty.png").write_bytes(b"")
    (folder / "page.html").write_bytes(b"<script>")
    wrote(folder, {"holder": "Ana Peña", "breb_key": "@ana", "qr": name})
    assert shown() == ("Ana Peña", "@ana", False) and pay.qr_bytes() is None, "the key goes on, without a picture"


def test_no_page_of_the_api_writes_there() -> None:
    """The folder comes into the API and into nothing else, and read only: the console cannot change where the money goes either."""
    yaml = pytest.importorskip("yaml")
    compose = yaml.safe_load((Path(__file__).resolve().parents[2] / "deploy" / "vps" / "docker-compose.yml").read_text(encoding="utf-8"))
    mounts = {name: [v for v in service.get("volumes", []) if "/payment" in str(v)] for name, service in compose["services"].items()}
    assert {name: found for name, found in mounts.items() if found} == {"api": [f"${{PREDIGOL_DATA:-/srv/predigol}}/payment:{pay.DETAILS_DIR}:ro"]}
    assert pay.DETAILS_DIR_ENV not in json.dumps(compose), "the folder is the one the code knows"
