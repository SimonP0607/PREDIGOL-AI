"""The pass that brings the images of the site (SEG-039): which ones, in what order, and how they are asked for.

It runs in a process of its own that the worker starts every half hour (``scripts.image_mirror``), only while ``FBI_IMAGE_MIRROR`` is on and there is a folder for it
(``FBI_MEDIA_DIR``). Of everything the database knows an address for, first what most pages show: the competitions and the flags, the clubs with matches these weeks, the other
clubs, the players of the squads and of the lists of leaders, the coaches and, last, every other player: about 250,000, a day and a half once. From then on, only the new ones and
those whose time has come again.

The provider's images do not count for its quota, but it limits how many it gives to one address, and the football itself comes to this same address. So it is one place that asks,
at a pace that no limit is about (``PER_SECOND``), never because a reader has opened a page, and it stops at the first «too many»."""

from __future__ import annotations

import contextlib
import hashlib
import os
import shutil
import struct
import time
import zlib
from collections.abc import Callable, Iterable, Iterator, Mapping
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Final

import httpx
import psycopg

from fbi.images import picture
from fbi.images.address import FLAGS, KINDS, LISTED, SMALL, Address, parse, small_of
from fbi.images.book import DAY, Book, Due
from fbi.images.small import small

SWITCH: Final = "FBI_IMAGE_MIRROR"
FOLDER: Final = "FBI_MEDIA_DIR"
JOB: Final = "image_mirror"
EVERY_MINUTES: Final = 30
MAX_SECONDS: Final = 27 * 60
PER_SECOND: Final = 2.0
MOST_PER_SECOND: Final = 5.0
"""Not even by hand: a page of ours asked for a hundred at once, and nobody knows where the provider draws the line."""
TIMEOUT: Final = 20.0
REST: Final = 3_600
"""How long nothing is asked after a «too many», unless the provider says how long."""
SILENCE: Final = 10
"""This many failures in a row are not of the images: the pass ends and the next one tries again."""
GONE_AFTER: Final = 5
"""How many times in a row the provider must say that a picture we have is no longer there before it leaves the pages: about a day and a half (``book.FIRST_WAIT``)."""
FREE: Final = 15 * 1024**3
"""Nothing is written with less than this free: the database is on the same disk."""
SHRINKING: Final = 120.0
"""How long a pass gives at most to the small ones that are missing (``fbi.images.small``): 22 ms each. All the crests there were when they came to be take a few passes, and
from then on each one is written with its crest."""
HEADERS: Final = {"User-Agent": "PrediGol", "Accept": "image/png, image/jpeg, image/svg+xml", "Accept-Encoding": "identity"}
"""As they are, and not packed: a picture is already, and what is counted while it comes (``picture.MAX_BYTES``) is what there is."""

TURNS: Final[tuple[tuple[int, str], ...]] = (
    (0, "SELECT logo_url FROM core.competitions UNION SELECT flag_url FROM core.competitions UNION SELECT flag_url FROM core.countries"),
    (1, "SELECT t.logo_url FROM core.teams t WHERE t.id IN (SELECT unnest(ARRAY[f.home_team_id, f.away_team_id]) FROM core.fixtures f "
        "WHERE f.kickoff_at BETWEEN now() - interval '60 days' AND now() + interval '30 days')"),
    (2, "SELECT logo_url FROM core.teams UNION SELECT team_logo FROM core.player_team_seasons"),
    (3, "SELECT photo_url FROM core.season_leaders UNION SELECT photo_url FROM core.squad_members"),
    (4, "SELECT photo_url FROM core.coach_profiles GROUP BY 1"),
    (5, "SELECT photo_url FROM core.players"),
)
"""Every column a page takes the address of an image from, in the order they are brought. From the tables and not from their `_latest` views, whose sorting takes ten times as long
(measured in production on 23-dec-2026: 0.7 s all of it, and 9)."""
SHOWN: Final = 4
"""The last turn of what a reader meets without looking for it; the last one is the players no squad of today has."""


def on(env: Mapping[str, str] | None = None) -> bool:
    """``FBI_IMAGE_MIRROR``: off unless said. Off, nothing is asked, and what is on the disk is still given out."""
    return (os.environ if env is None else env).get(SWITCH, "").strip().lower() in ("1", "true", "yes", "on")


def folder(env: Mapping[str, str] | None = None) -> Path | None:
    """Where the images live, or None where nobody has given them a place (a developer's machine, the tests)."""
    said = (os.environ if env is None else env).get(FOLDER, "").strip()
    return Path(said) if said else None


@dataclass
class Report:
    """What a pass did: it goes whole to the ledger."""

    asked: int = 0
    saved: int = 0
    same: int = 0
    missing: int = 0
    drawings: int = 0
    refused: int = 0
    failed: int = 0
    new: int = 0
    left: int = 0
    left_shown: int = 0
    small: int = 0
    left_small: int = 0
    seconds: float = 0.0
    error: str | None = None
    resting: bool = False
    kinds: dict[str, dict[str, int]] = field(default_factory=dict)

    def as_json(self) -> dict[str, Any]:
        return asdict(self)


def wanted(connect: Callable[[], psycopg.Connection[Any]]) -> Iterator[tuple[int, Iterator[Address]]]:
    """The images of each turn, as they come out of the database. The connection is closed after the last one, before anything is asked of the provider."""
    with connect() as conn:
        for turn, query in TURNS:
            with conn.cursor(name="images") as rows:
                rows.itersize = 10_000
                yield turn, (a for (url,) in rows.execute(query) if (a := parse(url)) is not None)


class Shelf:
    """The folder: ``files/`` is what the front door gives out, and nothing gets there half written."""

    def __init__(self, root: Path) -> None:
        self.files, self._new = root / "files", root / "new"
        for folder in (root, self.files, self._new, self.files / "football", *(self.files / _folder(kind) for kind in KINDS)):
            folder.mkdir(mode=0o755, exist_ok=True)
        for left in self._new.iterdir():  # of a pass that was cut
            left.unlink()

    def names(self) -> set[str]:
        """What came from the provider; the small ones are ours, and the book knows nothing of them."""
        return {f"{_folder(kind)}/{entry.name}" for kind in KINDS for entry in os.scandir(self.files / _folder(kind)) if not entry.name.endswith(SMALL)}

    def put(self, a: Address, what: picture.Picture, before: str | None) -> str:
        name = f"{_folder(a.kind)}/{a.key}.{what.extension}"
        new = self._new / f"{a.kind}-{a.key}"
        new.write_bytes(what.body)
        new.chmod(0o644)
        new.replace(self.files / name)
        if before and before != name:  # it was a JPEG and now it is a PNG, say
            self.take_off([before])
        self.shrink(name)
        return name

    def shrink(self, name: str) -> None:
        """Writes the small one beside a crest. Where there is nothing to gain it is the same picture, so that no pass tries again."""
        beside = small_of(name)
        if beside is None:
            return
        body = (self.files / name).read_bytes()
        # one that is not whole any more goes on as it is, whatever is wrong with it: this comes before asking for anything, and a file
        # that should not be there must not leave the shelf without its new pictures (Seguridad, on #1330)
        with contextlib.suppress(ValueError, LookupError, MemoryError, zlib.error, struct.error):
            body = small(body) or body
        new = self._new / "small"
        new.write_bytes(body)
        new.chmod(0o644)
        new.replace(self.files / beside)

    def without_small(self) -> list[str]:
        """The crests that have no small one beside them."""
        out = []
        for kind in LISTED:
            there = {f"{_folder(kind)}/{entry.name}" for entry in os.scandir(self.files / _folder(kind))}
            out += sorted(name for name in there if not name.endswith(SMALL) and (beside := small_of(name)) and beside not in there)
        return out

    def take_off(self, names: Iterable[str]) -> None:
        for name in names:
            (self.files / name).unlink(missing_ok=True)
            if beside := small_of(name):
                (self.files / beside).unlink(missing_ok=True)


def _folder(kind: str) -> str:
    return FLAGS if kind == FLAGS else f"football/{kind}"


class TooManyError(Exception):
    """The provider asks for a rest."""

    def __init__(self, status: int, seconds: int) -> None:
        super().__init__(f"el proveedor pide parar ({status})")
        self.seconds = seconds


def _ask(client: httpx.Client, due: Due) -> tuple[int, bytes, httpx.Headers]:
    headers = {} if due.state != "here" else {k: v for k, v in (("If-None-Match", due.etag), ("If-Modified-Since", due.modified)) if v}
    with client.stream("GET", due.address.source, headers=headers) as answer:
        body = bytearray()
        if answer.status_code == 200:
            for piece in answer.iter_bytes():
                body += piece
                if len(body) > picture.MAX_BYTES:
                    break
        return answer.status_code, bytes(body), answer.headers


def _one(client: httpx.Client, book: Book, shelf: Shelf, due: Due, at: int, report: Report) -> None:
    """One image, from the question to its line in the book. An answer that is not of the image itself (no network, a server that fails) is left to the caller."""
    a = due.address
    status, body, headers = _ask(client, due)
    if status in (403, 429):
        said = headers.get("retry-after", "")
        raise TooManyError(status, min(max(int(said), 60), DAY) if said.isdigit() else REST)
    if status == 304:
        report.same += 1
        return book.same(a, at)
    if status in (404, 410):
        if due.file and due.tries < GONE_AFTER:
            return book.failed(a, at, f"HTTP {status}")
        report.missing += 1
        book.without(a, at, "missing")
        return shelf.take_off([due.file] if due.file else [])
    if status >= 500:
        raise httpx.HTTPError(f"HTTP {status}")
    sha = hashlib.sha256(body).hexdigest()
    try:
        if status != 200:  # a redirection is not followed: the images are at one address and no other
            raise picture.RefusedError(f"HTTP {status}")
        if a.kind != FLAGS and book.is_drawing(sha):
            report.drawings += 1
            book.without(a, at, "drawing", sha=sha)
            return shelf.take_off([due.file] if due.file else [])
        clean = picture.clean(a.kind, body)
    except picture.RefusedError as no:
        report.refused += 1  # the one we have, if there is one, stays: a page of theirs that says «we are working on it» is not a new crest
        return book.failed(a, at, str(no)) if due.file else book.without(a, at, "refused", word=str(no))
    file = shelf.put(a, clean, due.file)
    report.saved += 1
    return book.here(a, at, file=file, sha=sha, size=len(clean.body), etag=headers.get("etag"), modified=headers.get("last-modified"))


def run(root: Path, wants: Iterable[tuple[int, Iterable[Address]]], *, client: httpx.Client | None = None, max_seconds: float = MAX_SECONDS, per_second: float = PER_SECOND,
        clock: Callable[[], float] = time.time, sleep: Callable[[float], None] = time.sleep) -> Report:
    """One pass. ``wants`` is read whole before anything is asked."""
    report, started = Report(), clock()
    shelf, book = Shelf(root), Book(root / "book.sqlite")
    asks = client or httpx.Client(timeout=TIMEOUT, follow_redirects=False, headers=HEADERS)
    try:
        for turn, addresses in wants:
            report.new += book.want(turn, addresses)
        book.lost(shelf.names())
        roomy = shutil.disk_usage(root).free >= FREE
        if roomy:
            report.small, report.left_small = _shrink(shelf, min(started + max_seconds, clock() + SHRINKING), clock)
        if book.rest_until() > clock():
            report.resting = True
        elif not roomy:
            report.error = "queda poco disco: no se guarda nada más"
        else:
            _ask_for(asks, book, shelf, report, started + max_seconds, per_second, clock, sleep)
        drawn = book.new_drawings()
        shelf.take_off(drawn)
        report.drawings += len(drawn)
        report.left, report.left_shown, report.kinds = book.waiting(), book.waiting(SHOWN), book.summary()
    finally:
        book.close()
        if client is None:
            asks.close()
    report.seconds = round(clock() - started, 1)
    return report


def _shrink(shelf: Shelf, until: float, clock: Callable[[], float]) -> tuple[int, int]:
    """The small ones that are missing: how many were written and how many are left for the next pass."""
    names = shelf.without_small()
    done = 0
    for name in names:
        if clock() >= until:
            break
        shelf.shrink(name)
        done += 1
    return done, len(names) - done


def _ask_for(client: httpx.Client, book: Book, shelf: Shelf, report: Report, until: float, per_second: float, clock: Callable[[], float], sleep: Callable[[float], None]) -> None:
    in_a_row, at = 0, clock()
    for due in book.due(int(at), int((until - at) * per_second) + 1):
        at = clock()
        if at >= until:
            return
        report.asked += 1
        try:
            _one(client, book, shelf, due, int(at), report)
            in_a_row = 0
        except TooManyError as stop:
            book.rest_until(int(at) + stop.seconds)
            report.error = str(stop)
            return
        except httpx.HTTPError as exc:
            report.failed += 1
            in_a_row += 1
            book.failed(due.address, int(at), f"{type(exc).__name__}: {exc}" if str(exc) else type(exc).__name__)
            if in_a_row >= SILENCE:
                report.error = f"{SILENCE} seguidas sin respuesta: {type(exc).__name__}"
                return
        sleep(max(0.0, at + 1 / per_second - clock()))


@contextlib.contextmanager
def alone(root: Path) -> Iterator[bool]:
    """One pass at a time, whoever started it: False when another one is on it."""
    import fcntl

    root.mkdir(mode=0o755, exist_ok=True)
    lock = os.open(root / "lock", os.O_RDWR | os.O_CREAT, 0o644)
    try:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            yield False
        else:
            yield True
    finally:
        os.close(lock)
