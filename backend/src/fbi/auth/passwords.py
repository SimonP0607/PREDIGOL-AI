"""Passwords: Argon2id hashing and the one rule every new password meets.

Hashing: the parameters are the RFC 9106 "second recommended option" scaled to an interactive login on one machine:
64 MiB, three passes, two lanes. A hash made with weaker parameters is upgraded the next time its owner signs in
(``needs_rehash``).

Each hash or verification takes its 64 MiB at once and argon2-cffi releases the GIL, so the threads of one API process
run them truly in parallel: 40 sign-ins sent at once took 2.4 GiB, more than the API container may use (SEG-009,
H-AUT-01 of the audit of 18 Nov 2026: a stranger could kill the API without an account). Every Argon2 call of the process
therefore waits for one of ``FBI_AUTH_HASH_CONCURRENCY`` slots (``hashing_slot``), and gives up after
``FBI_AUTH_HASH_WAIT_SECONDS`` with ``HashingBusyError`` - the API answers 429 rate_limited and counts nothing. The
memory Argon2 can take is then that many times 64 MiB per process, whatever arrives.

The rule (R11 of the security plan, built with plan UX A7 - the phase that comes first meets both): at least 15
characters, or 12 when the account uses a second factor; at most 128, so long phrases fit; no composition rules and no
periodic expiry; not one of the common passwords of a breach corpus (``common_passwords.txt``), not the service's name,
the address or the name of the account, and not a trivial repetition or run. One validator for every way a password is
chosen: activation, change, recovery, the owner's temporary password and the command line. Pasting and password
managers are welcome; the pages show a meter.
"""

from __future__ import annotations

import re
import secrets
import threading
import unicodedata
from collections.abc import Iterator
from contextlib import contextmanager
from functools import lru_cache
from itertools import pairwise
from pathlib import Path

from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

from fbi.auth.settings import auth_settings

MIN_LENGTH = 15
"""Without a second factor (R11)."""
MIN_LENGTH_WITH_MFA = 12
MAX_LENGTH = 128
CONTEXT_WORDS = ("predigol",)
"""Words of the service a password may not contain, besides the account's own address and name."""
COMMON_FILE = Path(__file__).resolve().parent / "common_passwords.txt"

_HASHER = PasswordHasher(time_cost=3, memory_cost=64 * 1024, parallelism=2, hash_len=32, salt_len=16,
                         type=Type.ID)


class HashingBusyError(Exception):
    """Every Argon2 slot of this process stayed taken for FBI_AUTH_HASH_WAIT_SECONDS: nothing was hashed or verified.
    The API answers 429 rate_limited (fbi.api.errors); nothing is counted against the address or the account."""


_SLOTS: tuple[int, threading.BoundedSemaphore] | None = None
_SLOTS_LOCK = threading.Lock()
_HELD = threading.local()


def _semaphore() -> threading.BoundedSemaphore:
    """The process's slots, made again when FBI_AUTH_HASH_CONCURRENCY changes (tests); a slot is always given back to
    the semaphore it was taken from."""
    global _SLOTS
    size = auth_settings().hash_concurrency
    with _SLOTS_LOCK:
        if _SLOTS is None or _SLOTS[0] != size:
            _SLOTS = (size, threading.BoundedSemaphore(size))
        return _SLOTS[1]


@contextmanager
def hashing_slot(wait_seconds: float | None = None) -> Iterator[None]:
    """One of the process's Argon2 slots for the block (SEG-009, H-AUT-01). A thread that already holds one takes no
    other: the sign-in takes its slot BEFORE it opens a database connection, and the verification inside runs on it -
    so the threads waiting for a slot hold neither memory nor a connection. Raises HashingBusyError, before the block,
    when no slot frees within ``wait_seconds`` (FBI_AUTH_HASH_WAIT_SECONDS by default)."""
    if getattr(_HELD, "slot", None) is not None:
        yield
        return
    sem = _semaphore()
    wait = auth_settings().hash_wait_seconds if wait_seconds is None else wait_seconds
    if not sem.acquire(timeout=wait):
        raise HashingBusyError
    _HELD.slot = sem
    try:
        yield
    finally:
        _HELD.slot = None
        sem.release()


def hash_password(password: str) -> str:
    with hashing_slot():
        return _HASHER.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    """True only for the right password. A malformed hash is a mismatch, never an error page."""
    with hashing_slot():
        try:
            return _HASHER.verify(password_hash, password)
        except (VerifyMismatchError, VerificationError, InvalidHashError):
            return False


def needs_rehash(password_hash: str) -> bool:
    try:
        return _HASHER.check_needs_rehash(password_hash)
    except InvalidHashError:
        return True


def unusable_hash() -> str:
    """An Argon2id hash of a random password nobody is told (plan UX, A7): the hash of an invited account before it
    chooses its own, and of an anonymised one. It satisfies the rule of ``auth.users.password_hash`` and verifies
    nothing anybody can type."""
    return hash_password(secrets.token_urlsafe(48))


@lru_cache(maxsize=1)
def _dummy_hash() -> str:
    return hash_password("not-a-password-anybody-has")


def burn_verification_time(password: str) -> None:
    """Spend what a real verification costs, so an unknown address is not faster to reject
    than a wrong password - the difference would tell an attacker which addresses exist."""
    with hashing_slot():
        verify_password(_dummy_hash(), password)


def min_length(*, has_mfa: bool) -> int:
    return MIN_LENGTH_WITH_MFA if has_mfa else MIN_LENGTH


@lru_cache(maxsize=1)
def common_passwords() -> frozenset[str]:
    """The breach corpus' common passwords long enough to pass the length rule, lower-cased."""
    lines = COMMON_FILE.read_text(encoding="utf-8").splitlines()
    return frozenset(line.strip().lower() for line in lines if line.strip() and not line.startswith("#"))


def _folded(text: str) -> str:
    """Lower case, accents off, letters and digits only: «María-José» -> «mariajose»."""
    plain = unicodedata.normalize("NFKD", text.lower())
    return re.sub(r"[^a-z0-9]", "", "".join(c for c in plain if not unicodedata.combining(c)))


def _context_words(email: str | None, name: str | None) -> list[str]:
    words = list(CONTEXT_WORDS)
    if email:
        words.append(_folded(email.split("@", 1)[0]))
    if name:
        words.extend(_folded(part) for part in re.split(r"\W+", name))
    return [w for w in words if len(w) >= 4]


def _step(a: str, b: str) -> int | None:
    """+1 or -1 when ``b`` follows ``a`` in a run of letters or digits (``9`` then ``0`` counts as one more). A «²» is a digit for ``isdigit`` and no number for
    ``int``: a password with «²³» in it was an error of ours (SEG-046)."""
    if a.isdecimal() and b.isdecimal():
        d = (int(b) - int(a)) % 10
        return 1 if d == 1 else -1 if d == 9 else None
    if a.isalpha() and b.isalpha() and a.isascii() and b.isascii():
        d = ord(b.lower()) - ord(a.lower())
        return d if d in (1, -1) else None
    return None


def _trivial(password: str) -> bool:
    """Too few different characters, one short unit repeated (three times at least), or one run of letters or digits
    from end to end (``abcdefghijklmno``, ``123456789012345``)."""
    if len(set(password)) < 4:
        return True
    n = len(password)
    for unit in range(1, n // 3 + 1):
        if all(password[i] == password[i % unit] for i in range(n)):
            return True
    steps = {_step(a, b) for a, b in pairwise(password)}
    return n > 2 and len(steps) == 1 and None not in steps


def password_problems(password: str, *, email: str | None = None, name: str | None = None,
                      has_mfa: bool = False) -> list[str]:
    """Machine-readable reasons a new password is refused; empty when it is acceptable. ``has_mfa``: the account uses
    a second factor (then 12 characters are enough instead of 15)."""
    problems: list[str] = []
    if len(password) < min_length(has_mfa=has_mfa):
        problems.append("password_too_short")
    if len(password) > MAX_LENGTH:
        problems.append("password_too_long")
    if password.strip() != password:
        problems.append("password_edge_whitespace")
    lowered = password.strip().lower()
    if email and lowered in {email.lower(), email.split("@", 1)[0].lower()}:
        problems.append("password_is_email")
    elif any(word in _folded(password) for word in _context_words(email, name)):
        problems.append("password_has_context")
    if _trivial(password):
        problems.append("password_too_simple")
    if lowered in common_passwords():
        problems.append("password_common")
    return problems
