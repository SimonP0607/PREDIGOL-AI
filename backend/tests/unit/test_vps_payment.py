"""SEG-052: where the readers pay is written on the server and nowhere else (deploy/vps/bin/payment.sh). The script runs for real on a folder that plays the server, and
what answers in the place of the API's container is the API's own code (SEG-051) reading that same folder: what these tests see is what a reader would."""

from __future__ import annotations

import base64
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from tests.unit._vps_sandbox import BIN, Sandbox, tools_present

KIT = BIN.parent
SRC = KIT.parents[1] / "src"
PNG, JPG, WEBP = b"\x89PNG\r\n\x1a\n" + b"p" * 90, b"\xff\xd8\xff\xe0" + b"j" * 90, b"RIFF\x10\x00\x00\x00WEBP" + b"w" * 90
ANA = {"holder": "Ana María Peña", "breb_key": "@AnaPeña25", "qr": None}
pytestmark = pytest.mark.skipif(not tools_present(), reason="bash, jq, flock and sha256sum are needed")

DOCKER = """#!/usr/bin/env bash
[[ "$1 $2 $3 $4" == "exec predigol-api python -c" ]] || { echo "docker: $*" >&2; exit 9; }
[[ -z "${API_DOWN:-}" ]] || exit 1
[[ -z "${API_OLD:-}" ]] || { echo '{"holder": null, "breb_key": null, "qr": false, "locks": ["payment_not_configured"]}'; exit 0; }
exec env FBI_PAYMENT_DIR="@data@/payment" PYTHONPATH="@src@" "@python@" -c "$5"
"""
CURL = """#!/usr/bin/env bash
cat > /dev/null; printf '%s\\n' "$*" >> "@home@/telegram"
"""


@pytest.fixture
def sb(tmp_path: Path) -> Sandbox:
    box = Sandbox(tmp_path)
    fill = {"data": str(box.data), "src": str(SRC), "python": sys.executable, "home": str(tmp_path / "home")}
    for name, text in {"docker": DOCKER, "curl": CURL}.items():
        for token, value in fill.items():
            text = text.replace(f"@{token}@", value)
        (box.stubs / name).write_text(text)
        (box.stubs / name).chmod(0o755)
    (tmp_path / "memory").mkdir()
    box.set_env(PREDIGOL_ALERT_BOT_TOKEN="1:x", PREDIGOL_ALERT_CHAT_ID="1")
    box.extra_env.update(PAYMENT_MEMORY=str(tmp_path / "memory"), VPS_DIR=str(tmp_path / "none"), PREDIGOL_ETC=str(tmp_path / "none"), SSHD_DIR=str(tmp_path / "none"))
    for name in ("FBI_PAYMENT_HOLDER", "FBI_PAYMENT_BREB_KEY", "FBI_PAYMENT_QR_FILE"):
        box.extra_env[name] = ""
    return box


def told(box: Sandbox) -> list[str]:
    file = box.root / "home" / "telegram"
    return file.read_text(encoding="utf-8").splitlines() if file.exists() else []


def publish(box: Sandbox, said: Any, **env: str) -> dict[str, Any]:
    text = said if isinstance(said, str) else json.dumps(said, ensure_ascii=False)
    done = subprocess.run(["bash", str(BIN / "payment.sh"), "set"], input=text, env=box.env(**env), capture_output=True, text=True, timeout=120, check=False)
    lines = done.stdout.splitlines()
    assert len(lines) == 1, done.stdout + done.stderr
    answer = json.loads(lines[0])
    assert done.returncode == (0 if answer["ok"] else 1), done.stderr
    assert not list((box.root / "memory").iterdir()), "nothing is left in memory"
    return answer


def show(box: Sandbox) -> dict[str, Any]:
    return json.loads(box.run("payment.sh", "show").stdout)


def b64(raw: bytes) -> str:
    return base64.b64encode(raw).decode()


def test_what_he_publishes_is_what_the_api_shows(sb: Sandbox) -> None:
    assert show(sb)["holder"] is None and "payment_not_configured" in show(sb)["locks"]
    answer = publish(sb, {"holder": "  Ana  María Peña ", "breb_key": "@Ana Peña25", "qr": b64(PNG)})
    assert (answer["ok"], answer["same"], answer["holder"], answer["breb_key"], answer["qr"]) == (True, False, "Ana María Peña", "@AnaPeña25", True)
    assert {k: v for k, v in answer.items() if k not in ("ok", "same")} == show(sb) and "payment_not_configured" not in answer["locks"]
    folder = sb.data / "payment"
    said = json.loads((folder / "pago.json").read_text(encoding="utf-8"))
    assert (folder / said["qr"]).read_bytes() == PNG and sorted(p.name for p in folder.iterdir()) == sorted(["pago.json", said["qr"]])
    assert {oct(p.stat().st_mode & 0o777) for p in folder.iterdir()} == {"0o644"}, "the API, which is not root, reads them"


def test_the_owner_is_told_every_time_without_his_whole_key_and_at_any_hour(sb: Sandbox) -> None:
    publish(sb, ANA)
    [message] = told(sb)
    assert "a nombre de Ana María Peña, llave que termina en ña25. Si no los cambiaste tú" in message and "@AnaPeña25" not in message
    assert publish(sb, ANA)["same"] is True and len(told(sb)) == 1, "the same again is nothing to tell"
    publish(sb, {**ANA, "breb_key": "3001234567"}, FAKE_NOW="2027-01-02T08:30:00Z")
    assert "disable_notification" not in told(sb)[1], "at half past three in the morning it sounds"
    kept = sorted((sb.state / "payment").iterdir())
    assert [json.loads(p.read_text(encoding="utf-8"))["breb_key"] for p in kept] in (["@AnaPeña25", "3001234567"], ["3001234567", "@AnaPeña25"])
    assert {oct(p.stat().st_mode & 0o777) for p in kept} == {"0o600"}


@pytest.mark.parametrize(("raw", "ends"), [(PNG, ".png"), (JPG, ".jpg"), (WEBP, ".webp"), (PNG + b"p" * 1_900_000, ".png")], ids=["png", "jpg", "webp", "a big one"])
def test_a_picture_is_what_its_bytes_say_and_it_stays_until_he_takes_it_away(sb: Sandbox, raw: bytes, ends: str) -> None:
    assert publish(sb, {"holder": "Ana Peña", "breb_key": None, "qr": b64(raw)})["qr"] is True
    assert json.loads((sb.data / "payment" / "pago.json").read_text())["qr"].endswith(ends)
    assert publish(sb, {"holder": "Ana Peña", "breb_key": "@ana1", "qr": "same"})["qr"] is True
    assert publish(sb, {"holder": "Ana Peña", "breb_key": "@ana1", "qr": None})["qr"] is False


@pytest.mark.parametrize("said", [
    "", "{", "[]", "{}{}", "null", {}, {"holder": "", "breb_key": "@ana1"}, {"holder": "Al", "breb_key": "@ana1"}, {"holder": "123", "breb_key": "@ana1"}, {"holder": "A" * 81, "breb_key": "@ana1"},
    {"holder": "Ana <b>", "breb_key": "@ana1"}, {"holder": "Ana\u202ePeña", "breb_key": "@ana1"}, {"holder": "Ana $(id)", "breb_key": "@ana1"}, {"holder": ["Ana Peña"], "breb_key": "@ana1"},
    {"holder": "Ana Peña", "breb_key": None}, {"holder": "Ana Peña", "breb_key": "   "}, {"holder": "Ana Peña", "breb_key": "@an"}, {"holder": "Ana Peña", "breb_key": "https://pay.example/ana"},
    {"holder": "Ana Peña", "breb_key": "@" + "a" * 60}, {"holder": "Ana Peña", "breb_key": None, "qr": "same"}, {"holder": "Ana Peña", "breb_key": "@ana1", "qr": "!!!"},
    {"holder": "Ana Peña", "breb_key": "@ana1", "qr": b64(b"<svg onload=alert(1)>")}, {"holder": "Ana Peña", "breb_key": "@ana1", "qr": b64(b"")}, {"holder": "Ana Peña", "breb_key": "@ana1", "qr": 7},
    {"holder": "Ana Peña", "breb_key": "@ana1", "qr": b64(PNG + b"p" * 2_000_000)}, {"holder": "Ana Peña", "breb_key": "@ana1", "qr": "A" * 2_800_000},
])  # fmt: skip
def test_what_is_not_right_is_refused_and_what_there_was_stays(sb: Sandbox, said: Any) -> None:
    publish(sb, ANA)
    before = {p.name: p.read_bytes() for p in (sb.data / "payment").iterdir()}
    answer = publish(sb, said)
    assert answer["ok"] is False and answer["why"][0].isupper() and len(answer) == 2
    assert {p.name: p.read_bytes() for p in (sb.data / "payment").iterdir()} == before and len(told(sb)) == 1


@pytest.mark.parametrize("trouble", ["API_DOWN", "API_OLD"])
def test_if_the_api_does_not_show_them_everything_goes_back(sb: Sandbox, trouble: str) -> None:
    assert publish(sb, ANA, **{trouble: "1"}) == {"ok": False, "why": "El servidor no los tomó y todo sigue como antes. Díselo a Seguridad"}
    assert not (sb.data / "payment" / "pago.json").exists() and told(sb) == [], "the first time there was nothing, and nothing there is"
    publish(sb, ANA)
    assert publish(sb, {**ANA, "breb_key": "@otra1"}, **{trouble: "1"})["ok"] is False
    assert show(sb)["breb_key"] == "@AnaPeña25" and len(told(sb)) == 1


def test_a_change_by_hand_is_an_alert_and_his_is_not(sb: Sandbox) -> None:
    sb.run("config-baseline.sh")
    publish(sb, ANA)
    assert sb.run("config-baseline.sh", "--status").returncode == 0, "the one of the owner is part of the baseline"
    file = sb.data / "payment" / "pago.json"
    file.write_text(file.read_text(encoding="utf-8").replace("@AnaPeña25", "@ladron"), encoding="utf-8")
    seen = sb.run("config-baseline.sh", "--status")
    assert seen.returncode == 1 and "pago.json" in seen.stdout and "ladron" not in seen.stdout


def test_the_order_is_the_owners_and_not_the_sessions() -> None:
    ctl, door = (BIN / "predigolctl").read_text(encoding="utf-8"), (BIN / "predigol-switch").read_text(encoding="utf-8")
    assert '  payment) shift; exec "$BIN/payment.sh" "$@" ;;' in ctl and "predigolctl payment show | set" in ctl
    assert "payment" not in door, "the key of the sessions does not say where the money goes"
    assert os.access(BIN / "payment.sh", os.X_OK)


@pytest.mark.skipif(shutil.which("shellcheck") is None, reason="shellcheck is not installed")
def test_shellcheck_has_nothing_to_say() -> None:
    done = subprocess.run(["shellcheck", "-S", "warning", "-x", "-P", str(KIT), str(BIN / "payment.sh")], capture_output=True, text=True, timeout=120, check=False)
    assert done.returncode == 0, done.stdout


def test_the_window_of_the_owners_computer_asks_for_this_and_shows_no_key_to_anybody() -> None:
    """«Mis datos de cobro» (scripts/windows/datos_de_cobro.ps1). PowerShell 5.1 reads a file without this mark as if it had no accents; what he types travels on the standard
    input and never on a command line, which any program of that computer could read."""
    raw = (KIT.parents[1] / "scripts" / "windows" / "datos_de_cobro.ps1").read_bytes()
    text = raw.decode("utf-8-sig")
    assert raw.startswith(b"\xef\xbb\xbf") and "$orden = 'predigolctl payment '" in text
    [arguments] = [line for line in text.splitlines() if "$i.Arguments" in line]
    assert "$orden + $que" in arguments and "Titular" not in arguments and "Llave" not in arguments
    assert "Pedir 'show' ''" in text and "Pedir 'set' (" in text
    assert not [word for word in ("Set-Content", "Out-File", "Add-Content", "Start-Transcript") if word in text], "nothing he types stays on the disk"
