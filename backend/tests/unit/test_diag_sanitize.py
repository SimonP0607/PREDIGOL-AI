"""SEG-025: diag-sanitize, the filter every log, snapshot and answer of the database passes through before the diagnostic account can read it.

Two promises, both tested here: what is a secret or personal data does not survive (e-mails, public addresses, keys, passwords, tokens,
query strings), and what somebody needs to debug does (timestamps, UUIDs, image hashes, paths, private addresses, counts).
"""

from __future__ import annotations

import base64
import importlib.machinery
import importlib.util
import io
import os
import random
import string
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "deploy" / "vps" / "bin" / "diag-sanitize"
SALT = b"unit-test-salt-0123456789abcdef"


def _load() -> ModuleType:
    loader = importlib.machinery.SourceFileLoader("diag_sanitize", str(SCRIPT))
    spec = importlib.util.spec_from_loader("diag_sanitize", loader)
    assert spec is not None
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


mod = _load()


def clean(text: str, salt: bytes = SALT) -> str:
    return str(mod.Sanitizer(salt=salt).line(text))


# invented values, all of them, written in pieces so that no scanner takes one for a key that leaked
JWT = ".".join(("eyJhbGciOiJIUzI1NiJ9", "eyJzdWIiOiIxMjM0NTY3ODkwIn0", "dozjgNryP4J3jVmNHl0w5N_XgL0n3I9PlFUP0THsR8U"))
HEX64 = "9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08"
BASE64 = "7Gx2kQ9mZp4Vn8Lr3Tw6Yb1Hc5Jd0Fs/aE+uIoPxRnQwe1234567890"

# (what the line says, the pieces of it that must NOT come out)
MUST_GO = [
    ("login failed for marta.lectora77@gmail.com", ["marta.lectora77", "gmail.com"]),
    ('{"email":"ana.perez@example.org","ok":false}', ["ana.perez", "example.org"]),
    ("DETAIL:  Key (email)=(simon@x.com) already exists.", ["simon@x.com"]),
    ("DETAIL:  Key (phone)=(3001234567) already exists.", ["3001234567"]),
    ("DETAIL:  Key (user_id, nickname)=(12, La Pulga de Cali) already exists.", ["Pulga", "Cali"]),
    ("DETAIL:  Failing row contains (12, Ana (la de Cali), 3001234567, null, 2026-12-23).", ["Ana", "Cali", "3001234567"]),
    ('{"exc": "CheckViolation: ...\\nDETAIL:  Failing row contains (12, me deben dinero).\\nCONTEXT: x"}', ["dinero"]),
    ("from 86.48.25.4 port 22", ["86.48.25.4"]),
    ("from 2a01:4f8:c17:1234::1 ok", ["2a01:4f8"]),
    ("client ::ffff:8.8.8.8 closed", ["8.8.8.8"]),
    ("Authorization: Bearer abc.def.ghi-JKLMNOPQRSTUV", ["abc.def.ghi"]),
    (
        'headers {"Authorization": "Bearer sk-ant-api03-AbCdEf0123456789xyz"}',
        ["AbCdEf0123456789xyz"],
    ),
    ("proxy-authorization: Basic dXNlcjpwYXNzd29yZA==", ["dXNlcjpwYXNzd29yZA"]),
    ("Cookie: session=abc123def456; csrf=zzz999", ["abc123def456", "zzz999"]),
    ("Set-Cookie: sid=Qw3rTy8; Path=/; HttpOnly", ["Qw3rTy8"]),
    ('{"Cookie":["session=aaaa1111bbbb"]}', ["aaaa1111bbbb"]),
    ("x-api-key: " + "k3y-v4lue-n0t-for-you", ["k3y-v4lue"]),
    ('{"email":"x","password":"hunter2"}', ["hunter2"]),
    ('password="my secret pass phrase" next=1', ["secret pass", "phrase"]),
    ("passwd=correct-horse-battery user=x", ["correct-horse"]),
    ('{"msg": "x \\"password\\": \\"abc123xyz\\" y"}', ["abc123xyz"]),
    ("FBI_APIFOOTBALL_KEY=" + "3f9a8b7c6d5e4f3a" + "2b1c0d9e8f7a6b5c", ["3f9a8b7c6d5e4f3a"]),
    ("FBI_JWT_SECRET: s3cr3t-value", ["s3cr3t-value"]),
    ("api_key = 'abcDEF12'", ["abcDEF12"]),
    ("PREDIGOL_ALERT_BOT_TOKEN=123456789:" + "AAFh3kJ9sdfsd8f7sdf8sd7f8sd7f8sdf7s", ["AAFh3kJ9"]),
    ("postgresql://fbi:" + "S3cretPassw0rd" + "@db:5432/fbi", ["S3cretPassw0rd"]),
    ("postgresql+psycopg://fbi:p%40ss%3Aw0rd@127.0.0.1/fbi?sslmode=require", ["p%40ss", "sslmode"]),
    ("https://0123456789abcdef0123456789abcdef@o1.ingest.sentry.io/4", ["0123456789abcdef"]),
    (f"got {JWT} in the body", ["eyJhbGci", "dozjgNryP4J3"]),
    ("bot 123456789:" + "AAFh3kJ9sdfsd8f7sdf8sd7f8sd7f8sdf7s failed", ["AAFh3kJ9"]),
    ("key AKIAIOSFODNN7EXAMPLE used", ["AKIAIOSFODNN7EXAMPLE"]),
    ("token ghp_1234567890abcdefghijklmnopqrstuvwxyz12 leaked", ["ghp_1234567890"]),
    ("charge with sk_" + "live_4eC39HqLyjWDarjtT1zdp7dc", ["4eC39HqLyjWDarjtT1zdp7dc"]),
    ("row (1, $2b$12$KIXQJ9o5yP6mW8nV3zT1UeY7h2Hq9b1cD0eF3gH4iJ5kL6mN7oP8q)", ["KIXQJ9o5"]),
    (
        "$argon2id$v=19$m=65536,t=3,p=4$c29tZXNhbHRzb21lc2FsdA$RdescudvJCsgt3ub+b+dWRWJTmaaJObG",
        ["c29tZXNhbHRz", "RdescudvJCs"],
    ),
    (f"value {HEX64} end", [HEX64[:20]]),
    (f"secret blob {BASE64} here", ["7Gx2kQ9m", "PxRnQwe"]),
    ("GET /reset?token=abc123&email=a@b.com HTTP/2", ["abc123", "a@b.com"]),
    ("redirect https://example.com/cb?code=XYZ123&state=Q9 done", ["XYZ123", "Q9"]),
    ("GET /api/v1/auth/reset/Zk3J9aQ2Lm7Xp4Vn8Rt6Yb1Hc5Jd0FsE9wUiOp HTTP/1.1", ["Zk3J9aQ2Lm7X"]),
    (
        "session of 185.60.216.9 (simon@x.com) via 2606:4700:4700::1111",
        ["185.60.216.9", "simon@x.com", "2606:4700"],
    ),
    ("AGE-SECRET-" + "KEY-1QQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQ", ["QQQQQQQQ"]),
    (
        "password= api_key=SuperSecret99 end",
        ["SuperSecret99"],
    ),  # an empty password must not hide the next pair
    ("session_id=7f3a9c1e-0b2d-4c55-9f1e-aa11bb22cc33 user=ana", ["7f3a9c1e"]),
    ("smtp_pass: 'p4ss w0rd'", ["p4ss"]),
    ("export SECRET=" + "dGhpcyBpcyBhIHNlY3JldA==", ["dGhpcyBpcyBh"]),
]

# lines the agent needs exactly as they are
MUST_STAY = [
    "2026-10-26T23:50:01.123456789Z INFO started worker pid=123 duration_ms=45 status=200",
    "2026-10-26T23:50:01.123456789Z user 550e8400-e29b-41d4-a716-446655440000 asked /api/v1/matches/123",
    f"Loaded image sha256:{HEX64}",
    f"image id sha256 {HEX64} kept",
    "deploy c40e101b9a15 -> 6a0790f190bd (alembic 0113)",
    "connect 127.0.0.1:5432 from 172.18.0.3 via 10.73.64.2, ::1, fe80::1 and 192.168.1.28",
    "backup predigol-20261026T235001Z-pre-deploy-abcdef123456.dump 123 MB",
    "pgbackrest label 20261026-235001F_20261027-001001I (full), size 5 GB",
    "Python 3.12.3, PostgreSQL 16.4, uvicorn 0.30.1",
    'File "/opt/predigol/backend/src/fbi/api/routers/admin.py", line 88, in admin_overview',
    "token_count=12 password= secret=true api_key=null",
    "at 12:34:56 and 12:30, time=23:50:01",
    "pydantic_core._pydantic_core.ValidationError: 1 validation error for SystemOverview",
    "FAILED tests/unit/test_admin.py::test_a_super_admin_reaches_the_admin_console - assert 500 == 200",
    "/var/lib/docker/volumes/predigol_pgdata/_data/base/16384/2619_fsm",
    "GET /api/v1/fixtures?page=2 200 3ms",  # a query string goes, so this one does not stay as is: see the test below
]
MUST_STAY = MUST_STAY[:-1]


@pytest.mark.parametrize(("line", "forbidden"), MUST_GO)
def test_a_secret_or_personal_datum_does_not_survive(line: str, forbidden: list[str]) -> None:
    out = clean(line)
    for piece in forbidden:
        assert piece not in out, f"{piece!r} survived in {out!r}"


@pytest.mark.parametrize("line", MUST_STAY)
def test_what_the_agent_needs_is_left_alone(line: str) -> None:
    assert clean(line) == line


def _base64(rnd: random.Random, size: int) -> str:
    return base64.b64encode(rnd.randbytes(size)).decode().rstrip("=")


def test_the_fingerprint_of_a_key_is_whole_whatever_it_begins_with() -> None:
    """SEG-031: base64 has the slash, so one fingerprint in 64 begins like a path, and its long part was masked: nobody could tell which key it was."""
    rnd = random.Random(20261223)
    prints = [_base64(rnd, 32) for _ in range(6000)]
    assert sum(one.startswith("/") for one in prints) > 50, "the case is among them"
    for one in prints:
        for line in (
            f"  SHA256:{one} owner-laptop (ED25519) | anything: a shell",
            f"Accepted publickey for root from 10.0.0.5 port 50581 ssh2: ED25519 SHA256:{one}",
        ):
            assert clean(line) == line


def test_a_key_does_not_survive_because_it_begins_like_a_path() -> None:
    """SEG-031, the other side of the same confusion: a key in base64 that begins with a slash and has another one further on was let through whole."""
    rnd = random.Random(31)
    tried = 0
    while tried < 1500:
        secret = "/" + _base64(rnd, rnd.choice([32, 48, 64]))
        if not any(c.isdigit() for c in secret):
            continue  # letters alone may be a long name: the rule leaves them, and says so
        tried += 1
        out = clean(f"the provider said: {secret} is not valid")
        seen = [secret[i : i + 16] for i in range(len(secret) - 15) if secret[i : i + 16] in out]
        assert not seen, f"{seen[0]!r} survived in {out!r}"


def test_a_path_is_still_a_path_and_loses_only_the_key_in_it() -> None:
    one_use = "Zk3J9aQ2Lm7Xp4Vn8Rt6" + "Yb1Hc5Jd0FsE9wUiOp"
    assert clean(f"GET /api/v1/auth/reset/{one_use} HTTP/1.1") == (
        "GET /api/v1/auth/reset/<masked> HTTP/1.1"
    )
    for line in (
        "open /_data/base/16384/2619/1234567890/pg_internal_9 ok",
        "wrote /srv/predigol/backups/db/20261223T041755Z/1/2/3/4/5/6",
    ):
        assert clean(line) == line


# --- the server's own secrets, by their value -----------------------------------------------------------------------------------------------

UUID_SHAPED = "1b9d6bcd-bbfd-4b2d-9b5d-" + "ab8dfbbd4bed"  # the shape of one provider's keys
LETTERS_ONLY = "QwErTyUiOpAsDfGhJkLzXcVb" + "NmQwErTyUiOpAsDf"  # no digit: it could be a long name
SLASH_FIRST = "/UXrny2A0ksDJUa5Et4jsm/" + "zpO05XAIRaFOYIdLAfhM"
PING_ID = "7c9e6679-7425-40de-944b-" + "e07fc1f90ae7"


def _settings(folder: Path) -> str:
    one, two, conf = folder / "predigol.env", folder / "app.env", folder / "rclone.conf"
    one.write_text(
        f"# EXAMPLE_KEY=not-a-value-of-anything\nPREDIGOL_DOMAIN=predigolai.example.org\nPITR_CIPHER_PASS='{SLASH_FIRST}'\n"
        f"HC_PING_PITR=https://hc-ping.example.org/{PING_ID}\nSHORT_SECRET=abc123\nEMPTY_KEY=\n"
    )
    two.write_text(
        f'EXA_API_KEY={UUID_SHAPED}\nFBI_X_TOKEN="{LETTERS_ONLY}"\n'
        "FBI_DATABASE_URL=postgresql://fbi:" + "Un4-Clave-De-Base@postgres/fbi\n"
    )
    conf.write_text("[r2]\ntype = s3\nsecret_access_key = " + "abcdefghijkl0123\n")
    return ":".join(map(str, (one, two, conf, folder / "not-there.env")))


def test_the_secrets_of_the_server_are_known_by_their_value(tmp_path: Path) -> None:
    known = mod.load_secrets(_settings(tmp_path))
    for value in (UUID_SHAPED, LETTERS_ONLY, SLASH_FIRST, PING_ID, "Un4-Clave-De-Base", "abcdefghijkl0123"):
        assert value in known, value
    assert not [x for x in known if x in ("abc123", "predigolai.example.org", "not-a-value-of-anything")]
    assert known == sorted(known, key=lambda x: (-len(x), x)), "the longest first: one may be inside another"
    assert mod.load_secrets(str(tmp_path / "not-there.env")) == [], "whoever cannot read them has none"


def test_a_secret_of_the_server_goes_whatever_its_shape(tmp_path: Path) -> None:
    san = mod.Sanitizer(salt=SALT, secrets_here=mod.load_secrets(_settings(tmp_path)))
    other = "550e8400-e29b-41d4-a716-446655440000"
    assert san.line(f"401 Invalid API key: {UUID_SHAPED} (request {other})") == (
        f"401 Invalid API key: <masked> (request {other})"
    )
    for value in (UUID_SHAPED, LETTERS_ONLY, SLASH_FIRST, PING_ID):
        for line in (value, f"x{value}y {value}", f'{{"said": "{value}"}}'):
            assert value not in san.line(line)
    assert SLASH_FIRST[1:] not in san.line("q " + SLASH_FIRST.replace("/", "%2F") + " ok").replace("%2F", "/")
    assert san.line('{"k": "' + SLASH_FIRST.replace("/", "\\/") + '"}') == '{"k": "<masked>"}'
    # one that the cut of a long line would have left in half
    long = "word " * ((mod.MAX_LINE - 10) // 5) + UUID_SHAPED
    assert UUID_SHAPED[:12] not in san.line(long)


def test_a_masked_line_still_says_what_happened() -> None:
    assert clean("2026-10-26T23:50:01Z login failed for simon@x.com from 86.48.25.4") == (
        "2026-10-26T23:50:01Z login failed for <email> from " + clean("86.48.25.4")
    )
    assert clean("password=hunter2 user=ana") == "password=<masked> user=ana"
    assert clean('{"token": ' + '"abc123XYZ789"}') == '{"token": "<masked>"}'
    assert clean("GET /a/b?x=1&y=2 200") == "GET /a/b?<query> 200"
    assert clean("https://h.example/p?q=1") == "https://h.example/p?<query>"


def test_the_same_address_is_the_same_word_and_another_address_is_another() -> None:
    first, again = clean("from 86.48.25.4"), clean("then 86.48.25.4 again")
    other = clean("from 86.48.25.5")
    word = first.split()[-1]
    assert word.startswith("ip-") and len(word) == 11
    assert word in again
    assert other.split()[-1] != word
    assert clean("from 86.48.25.4", salt=b"another-salt-0123456789abcdef").split()[-1] != word, (
        "the salt must matter"
    )
    assert clean("from 2a01:4f8:c17:1234::1").split()[-1].startswith("ip-")


def test_the_same_ipv6_address_written_two_ways_is_one_word() -> None:
    assert clean("x 2606:4700:4700:0:0:0:0:1111 y") == clean("x 2606:4700:4700::1111 y")
    assert "2606" not in clean("x 2606:4700:4700:0:0:0:0:1111 y")


def test_a_private_key_block_is_masked_whole_and_the_line_after_it_is_not() -> None:
    san = mod.Sanitizer(salt=SALT)
    lines = [
        "-----BEGIN OPENSSH " + "PRIVATE KEY-----",
        "b3BlbnNzaC1rZXktdjEAAAAABG5vbmUAAAAEbm9uZQAAAAAAAAABAAAAMwAAAAtzc2gtZW",
        "a short body line/with+slash==",
        "-----END OPENSSH PRIVATE KEY-----",
        "next line is normal",
    ]
    out = [san.line(x) for x in lines]
    assert out[:4] == [mod.KEY_LINE] * 4
    assert out[4] == "next line is normal"


def test_a_row_that_postgresql_refused_is_not_told() -> None:
    """Its error carries the whole row, with a reader's words: also when they had a line end, and then the row goes on in the lines that follow."""
    lines = [
        "t1 ERROR:  new row for relation \"tickets\" violates check constraint \"ck_size\"",
        "t2 DETAIL:  Failing row contains (12, me deben (a mí)",
        "t3 \tdinero (mucho) y no",
        "t4 \tcontestan, 2026-12-23).",
        "t5 STATEMENT:  INSERT INTO customer.tickets ...",
        "t6 DETAIL:  Failing row contains (13, corto).",
        "t7 LOG:  checkpoint starting: time",
    ]
    sanitizer = mod.Sanitizer(salt=SALT, secrets_here=[])
    assert [sanitizer.line(x) for x in lines] == [
        lines[0], "t2 DETAIL:  Failing row contains (<masked>", "<masked>", "<masked>", lines[4], "t6 DETAIL:  Failing row contains (<masked>).", lines[6]]  # fmt: skip
    wide = sanitizer.line(f"DETAIL:  Failing row contains (ana@example.com, {', '.join(['token=x9y8z7w6v5, palabra (una)'] * 300)}).")
    assert "palabra" not in wide and sanitizer.line(lines[6]) == lines[6], "one so long that it is cut ends where it ends"
    lost = [sanitizer.line(x) for x in ["Failing row contains (1, sin final", *(f"linea {n}" for n in range(60))]]
    assert lost[40] == "<masked>" and lost[41] == "linea 40", "one that never ends does not hide the log for ever"


def test_of_a_repeated_key_the_numbers_stay_and_the_words_go() -> None:
    sanitizer = mod.Sanitizer(salt=SALT, secrets_here=[])
    for line in ("DETAIL:  Key (fixture_id, at)=(1234567, 2026-12-23 14:05:00+00) already exists.", 'DETAIL:  Key (team_id)=(5) is not present in table "teams".'):
        assert sanitizer.line(line) == line
    assert sanitizer.line('Key (id, name)=(5, Ana, la de Cali) is still referenced from table "x".') == 'Key (id, name)=(5, <masked>, <masked>) is still referenced from table "x".'


def test_a_lone_base64_line_is_taken_for_the_body_of_a_key() -> None:
    body = "QyNTUxOQAAACD3x9Y2Z1k4p3pJvQ8nQh7tq3yY5xk2WbKQ9mYvQxkQ7wAAAJCg1pBVoNaQ"
    assert clean(body) == mod.KEY_LINE
    assert clean(f"2026-10-26T23:50:01.123456789Z {body}") == mod.KEY_LINE


def test_a_block_that_never_ends_stops_masking_after_200_lines() -> None:
    san = mod.Sanitizer(salt=SALT)
    san.line("-----BEGIN RSA PRIVATE KEY-----")
    out = [san.line("plain text line") for _ in range(205)]
    assert out[:200] == [mod.KEY_LINE] * 200
    assert out[200:] == ["plain text line"] * 5


def test_a_line_that_is_too_long_is_cut() -> None:
    out = clean("x" * 5000)
    assert len(out) < 4100 and "[cut, 1000 more characters]" in out


def test_the_output_has_as_many_lines_as_the_input_whatever_the_input_is() -> None:
    rnd = random.Random(26102026)
    alphabet = (
        string.printable + "áéíóúñ€" + chr(0x2028) + chr(0x85)
    )  # the line separators that str.splitlines() honours too
    lines = [
        "".join(rnd.choice(alphabet) for _ in range(rnd.randint(0, 300))).replace("\n", " ")
        for _ in range(300)
    ]
    san = mod.Sanitizer(salt=SALT)
    out = [san.line(x) for x in lines]
    assert len(out) == len(lines)
    assert all("\n" not in x for x in out)


def test_running_it_twice_changes_nothing_more() -> None:
    corpus = [line for line, _ in MUST_GO] + MUST_STAY
    for line in corpus:
        once = clean(line)
        assert clean(once) == once, f"not idempotent on {line!r}"


# --- a fuzz: secrets planted in many surroundings ---------------------------------------------------------------------------------------

PREFIXES = [
    "",
    " ",
    "(",
    "[",
    '"',
    "'",
    "=",
    ": ",
    "key=",
    "token=",
    '"password": "',
    "Bearer ",
    "see ",
    "GET /x/",
    "value is ",
]
SUFFIXES = ["", " ", ")", "]", '"', "'", ",", ";", " ok", "\n", "/x", "&a=b"]


def _random_token(rnd: random.Random) -> str:
    alphabet = string.ascii_letters + string.digits
    body = "".join(rnd.choice(alphabet) for _ in range(rnd.randint(32, 60)))
    return body[:-2] + "a1"  # at least one letter and one digit


def test_a_long_random_key_does_not_survive_in_any_surrounding() -> None:
    rnd = random.Random(20261026)
    for _ in range(1500):
        secret = _random_token(rnd)
        line = f"{rnd.choice(PREFIXES)}{secret}{rnd.choice(SUFFIXES)}".strip("\n")
        assert secret[:16] not in clean(line), f"survived: {line!r}"


def test_an_address_and_an_email_do_not_survive_in_any_surrounding() -> None:
    rnd = random.Random(1526)
    for _ in range(1500):
        ip = f"{rnd.choice([8, 31, 45, 86, 140, 185, 203])}.{rnd.randint(0, 255)}.{rnd.randint(0, 255)}.{rnd.randint(1, 254)}"
        mail = f"u{rnd.randint(0, 99999)}@host{rnd.randint(0, 99)}.example.com"
        line = f"{rnd.choice(PREFIXES)}{ip}{rnd.choice(SUFFIXES)} {rnd.choice(PREFIXES)}{mail}{rnd.choice(SUFFIXES)}".replace(
            "\n", " "
        )
        out = clean(line)
        assert ip not in out and mail not in out and mail.split("@")[0] not in out, (
            f"survived: {line!r} -> {out!r}"
        )


def test_a_normal_line_of_the_servers_logs_is_not_touched() -> None:
    rnd = random.Random(7)
    words = [
        "INFO",
        "worker",
        "started",
        "fixtures_sync",
        "ok",
        "rows=12",
        "took",
        "310ms",
        "predigol-api",
        "alembic",
        "0113",
        "GET",
        "/health",
    ]
    for _ in range(500):
        stamp = f"2026-10-{rnd.randint(1, 28):02d}T{rnd.randint(0, 23):02d}:{rnd.randint(0, 59):02d}:{rnd.randint(0, 59):02d}.{rnd.randint(0, 10**9 - 1):09d}Z"
        line = stamp + " " + " ".join(rnd.choice(words) for _ in range(rnd.randint(1, 12)))
        assert clean(line) == line


# --- the program --------------------------------------------------------------------------------------------------------------------------


def _run(
    data: bytes, salt_file: Path, *args: str, secret_files: str = ""
) -> subprocess.CompletedProcess[bytes]:
    env = {
        **os.environ,
        "PREDIGOL_DIAG_SALT_FILE": str(salt_file),
        "PREDIGOL_DIAG_SECRET_FILES": secret_files,
    }
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        input=data,
        capture_output=True,
        env=env,
        check=False,
        timeout=60,
    )


def test_as_a_program_it_filters_a_stream_and_makes_its_salt_once(tmp_path: Path) -> None:
    salt = tmp_path / "private" / "ip-salt"
    data = b"a@b.com\n2026-10-26T23:50:01Z from 86.48.25.4\nlast line without a newline: password=hunter2"
    first = _run(data, salt)
    assert first.returncode == 0
    lines = first.stdout.decode().split("\n")
    assert lines[0] == "<email>" and lines[2].endswith("password=<masked>") and lines[3] == ""
    assert (
        salt.exists()
        and oct(salt.stat().st_mode & 0o777) == "0o600"
        and len(salt.read_text().strip()) >= 32
    )
    again = _run(data, salt)
    assert again.stdout == first.stdout, "the same salt, the same words"
    other = _run(data, tmp_path / "other-salt")
    assert other.stdout != first.stdout, "another server, another words"


def test_as_a_program_it_reads_the_secrets_of_the_server_by_itself(tmp_path: Path) -> None:
    line = f"401 Invalid API key: {UUID_SHAPED}\n".encode()
    known = _run(line, tmp_path / "salt", secret_files=_settings(tmp_path))
    assert known.returncode == 0 and known.stdout == b"401 Invalid API key: <masked>\n"
    # whoever cannot read the files (the account itself) gets the rules of shape, and no error
    assert _run(line, tmp_path / "salt", secret_files=str(tmp_path / "no")).stdout == line


def test_the_result_of_a_script_keeps_what_was_asked_for(tmp_path: Path) -> None:
    """`--results`: a fingerprint to sign, the hash of a set, a rule called `pass_rule`, a long name: nothing goes for its look alone."""
    asked = [f'  "fingerprint": "{HEX64}",', '  "pass_rule": "ECE de 0,03 como mucho",', f"dataset {HEX64[:40]}", "k" * 20 + "-1234567890-abcdefghijklmno", '{"key": "AD-K02", "token_count": "muchos"}',
             "https://www.wikidata.org/wiki/Q1?uselang=es", "7Gx2kQ9mZp4Vn8Lr3Tw6Yb1Hc5Jd0FsaEuIoPxRnQwe12"]  # fmt: skip
    files, salt = _settings(tmp_path), tmp_path / "salt"
    data = ("\n".join(asked) + "\n").encode()
    assert _run(data, salt, "--results", secret_files=files).stdout == data
    assert _run(data, salt, secret_files=files).stdout.count(b"<masked>") >= 4, "a log does lose them"


def test_the_result_of_a_script_loses_the_secrets_all_the_same(tmp_path: Path) -> None:
    files, salt = _settings(tmp_path), tmp_path / "salt"
    gone = [f"401 Invalid API key: {UUID_SHAPED}", f"session {JWT}", "postgresql://predigol_worker" + ":hunter2hunter2@postgres/fbi", "Authorization: Bearer abc.def.ghi-JKLMNOPQRSTUV",
            "ana.perez@example.org", "DETAIL:  Failing row contains (12, me deben dinero).", "-----BEGIN PRIVATE KEY-----"]  # fmt: skip
    said = _run(("\n".join(gone) + "\n").encode(), salt, "--results", secret_files=files).stdout.decode()
    for piece in (UUID_SHAPED, JWT, "hunter2hunter2", "abc.def.ghi", "ana.perez", "dinero", "BEGIN PRIVATE"):
        assert piece not in said, piece
    # and where the secrets of the server are not known, nothing is shown
    blind = _run(b"hola\n", salt, "--results", secret_files=str(tmp_path / "no"))
    assert (blind.returncode, blind.stdout) == (3, b"")


def test_it_finds_a_secret_that_got_through_and_never_says_which(tmp_path: Path) -> None:
    files, salt = _settings(tmp_path), tmp_path / "salt"
    folder = tmp_path / "snapshots"
    (folder / "logs").mkdir(parents=True)
    (folder / "status.txt").write_text("predigol-api | running\n")
    clean_folder = _run(b"", salt, "--find", str(folder), secret_files=files)
    assert (clean_folder.returncode, clean_folder.stdout) == (0, b"none\n")
    (folder / "logs" / "api.log").write_text(f"2026-12-23T12:00:00Z key {UUID_SHAPED}\n")
    found = _run(b"", salt, "--find", str(folder), secret_files=files)
    assert found.returncode == 1 and b"logs/api.log holds one" in found.stdout
    assert UUID_SHAPED.encode() not in found.stdout + found.stderr
    # it never says «none» because it did not know what to look for
    for blind in (
        _run(b"", salt, "--find", str(folder), secret_files=""),
        _run(b"", salt, "--find", str(tmp_path / "no-such-folder"), secret_files=files),
    ):
        assert blind.returncode == 2 and b"no secrets to look for, or no such folder" in blind.stderr


def test_as_a_program_it_survives_bytes_that_are_not_utf8_and_empty_input(tmp_path: Path) -> None:
    salt = tmp_path / "ip-salt"
    result = _run(b"caf\xe9 \xff\xfe broken\n\n", salt)
    assert result.returncode == 0
    assert result.stdout.decode("utf-8").count("\n") == 2
    assert _run(b"", salt).stdout == b""


def test_a_line_longer_than_the_read_chunk_does_not_add_lines() -> None:
    big = io.BytesIO(b"x" * (mod.READ_CHUNK * 2 + 17) + b"\nsecond\n")
    got = list(mod.read_lines(big))
    assert len(got) == 2 and got[1] == b"second\n"


def test_colours_and_control_characters_are_removed() -> None:
    assert clean("\x1b[31mERROR\x1b[0m something \x00failed\x07") == "ERROR something failed"
    assert clean("tab\tstays") == "tab\tstays"
