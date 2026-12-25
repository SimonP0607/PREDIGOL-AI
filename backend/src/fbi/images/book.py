"""What there is of each image, and when it is asked for again (SEG-039).

One SQLite file beside the pictures, which nobody serves. It is not in the database because it is worth nothing without the pictures and is made again with them: whoever starts
from an empty folder has everything back in a day and a half, in the same order (``mirror``). Each row is one address:

* ``waiting``  nobody has asked for it yet, or its file is no longer on the disk;
* ``here``     its file is on the disk and the front door gives it out;
* ``missing``  the provider says that it has none;
* ``drawing``  the provider has no picture and gives a drawing in its place («NO PHOTO YET», a grey figure), the same for thousands: the page has something better, the initials;
* ``refused``  what came is not let in, with the word that says why (``picture.RefusedError``);
* ``failed``   there was no answer."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable
from pathlib import Path
from typing import Final, NamedTuple

from fbi.images.address import FLAGS, Address, of_path

DAY: Final = 86_400
AGAIN: Final = {"leagues": 7 * DAY, "teams": 7 * DAY, "players": 30 * DAY, "coachs": 30 * DAY, FLAGS: 90 * DAY}
"""When each kind is asked for again, whatever came: a club changes its crest and a player gets his photo. It costs one small question, answered «it has not changed»."""
FIRST_WAIT: Final = 3_600
LAST_WAIT: Final = 7 * DAY
"""After a failure: an hour, and twice as much each time up to a week."""
SAME_FOR: Final = 30
"""One picture for this many clubs, players or coaches is a picture of none of them. The most that share one of their own are the teams of one federation: twelve, among the 12,260
clubs of the first load."""
KNOWN: Final = (
    "72f0bbb253ab54961cd5d66148e55aceb3e6bc9823da43e57a6e0812e5427430",  # a camera, «image not available»
    "7670cc2d08b0b4a846ac6ec076c99d3767c4d2b9322e2d31cd05871422ddbbda",
    "78e6132b4b2566fbab177137480d0f883aee9c2370bd9a668787263c1a2d9138",  # «OFFICIAL LOGO SOON»
    "9f8004a0b4a645c2061f82ebf7ede6520830c071eb2ca9a37fa3f150d53bef11",
    "42c386bde12e5a356baa0c95d7144dded2a3b464bca64dcc7aeea7d4883d7dcf",
    "9639475b76fd1468234969bd36b3cbf516fb8b49d27c1008c516962d1a6ce8d7",
    "a2cea5dc38d2802f6f45317809cba250357b375cd3ba0373754fa9b4938f453b",  # a grey shield
    "b602abdd01273f6dd29855a6aed585747243148768da4a5a54e3cebd9989fd36",
    "575e4487e3942dd820fe682e8b81f9c59b0b0d60265433ce5bd1884db4004035",  # a grey figure, «NO PHOTO YET»
    "2ff7d52a628fce5d954c58480dde4e47396db4bb405b7b7d6a6567134bf86422",  # a grey figure in a circle
    "59609a87011a09161ca3556b13b5d7474f3701b2ff082e2c66cdca44c57b3186",  # another one, bluish
    "cc5622bb881fd714243c33c1427b323b922d73b280fdea87a0c8e582ee22d5c8",
    "e23671b4c1d841a697f29f4f595811baedc2d59b0b5e81747ffeeaed105b0463",  # its circle, with nobody in it
)
"""The provider's drawings that somebody has looked at, by the digest of the file: the same drawing comes in several. These are known from the first one on, and also when they are
few; the others, by ``SAME_FOR``."""

_SCHEMA: Final = """
CREATE TABLE IF NOT EXISTS image (
    path     TEXT PRIMARY KEY,
    kind     TEXT NOT NULL,
    turn     INTEGER NOT NULL,
    state    TEXT NOT NULL DEFAULT 'waiting' CHECK (state IN ('waiting', 'here', 'missing', 'drawing', 'refused', 'failed')),
    word     TEXT,
    file     TEXT,
    sha      TEXT,
    bytes    INTEGER,
    etag     TEXT,
    modified TEXT,
    tries    INTEGER NOT NULL DEFAULT 0,
    asked    INTEGER,
    due      INTEGER NOT NULL DEFAULT 0
) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS image_turn ON image (turn, due);
CREATE INDEX IF NOT EXISTS image_sha ON image (sha) WHERE sha IS NOT NULL;
CREATE TABLE IF NOT EXISTS drawing (sha TEXT PRIMARY KEY) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS note (name TEXT PRIMARY KEY, value INTEGER NOT NULL) WITHOUT ROWID;
"""


class Due(NamedTuple):
    address: Address
    state: str
    file: str | None
    etag: str | None
    modified: str | None
    tries: int


class Book:
    def __init__(self, path: Path) -> None:
        self._db = sqlite3.connect(path, isolation_level=None, timeout=30)
        self._db.execute("PRAGMA journal_mode = WAL")
        self._db.execute("PRAGMA synchronous = NORMAL")
        self._db.executescript(_SCHEMA)
        self._db.executemany("INSERT OR IGNORE INTO drawing (sha) VALUES (?)", [(sha,) for sha in KNOWN])

    def close(self) -> None:
        self._db.close()

    # --- what the site may show -----------------------------------------------------------------------------------------------------------

    def want(self, turn: int, addresses: Iterable[Address]) -> int:
        """Writes down the ones it did not know, and moves up the ones that now go before. Answers how many are new."""
        before = self._count()
        self._db.execute("BEGIN")
        self._db.executemany("INSERT INTO image (path, kind, turn) VALUES (?, ?, ?) ON CONFLICT (path) DO UPDATE SET turn = excluded.turn WHERE excluded.turn < turn",
                             ((a.path, a.kind, turn) for a in addresses))
        self._db.execute("COMMIT")
        return self._count() - before

    def _count(self) -> int:
        return int(self._db.execute("SELECT count(*) FROM image").fetchone()[0])

    def lost(self, files: set[str]) -> int:
        """The ones whose file is not on the disk any more are asked for again, whole."""
        gone = [(path,) for path, file in self._db.execute("SELECT path, file FROM image WHERE state = 'here'") if file not in files]
        self._db.execute("BEGIN")
        self._db.executemany("UPDATE image SET state = 'waiting', file = NULL, etag = NULL, modified = NULL, due = 0 WHERE path = ?", gone)
        self._db.execute("COMMIT")
        return len(gone)

    def due(self, at: int, limit: int) -> list[Due]:
        """The next ones to ask for: those that never came, in their order, and then those whose time has come again."""
        rows = self._db.execute("SELECT path, state, file, etag, modified, tries FROM image WHERE due <= ? ORDER BY state NOT IN ('waiting', 'failed'), turn, due, path LIMIT ?",
                                (at, limit)).fetchall()
        return [Due(address, *rest) for path, *rest in rows if (address := of_path(path))]

    # --- what came of each one ------------------------------------------------------------------------------------------------------------

    def here(self, a: Address, at: int, *, file: str, sha: str, size: int, etag: str | None, modified: str | None) -> None:
        self._write(a, at + AGAIN[a.kind], at, state="here", file=file, sha=sha, bytes=size, etag=etag, modified=modified)

    def same(self, a: Address, at: int) -> None:
        """It has not changed since the last time."""
        self._db.execute("UPDATE image SET tries = 0, word = NULL, asked = ?, due = ? WHERE path = ?", (at, at + AGAIN[a.kind], a.path))

    def without(self, a: Address, at: int, state: str, *, word: str | None = None, sha: str | None = None) -> None:
        """There is no picture to give out: ``missing``, ``drawing`` or ``refused``."""
        self._write(a, at + AGAIN[a.kind], at, state=state, word=word, sha=sha)

    def failed(self, a: Address, at: int, word: str) -> None:
        """No answer. What there was of it stays as it was, and is still given out."""
        self._db.execute("UPDATE image SET state = CASE state WHEN 'waiting' THEN 'failed' ELSE state END, word = ?, tries = tries + 1, asked = ?, "
                         "due = ? + min(?, ? << min(tries, 16)) WHERE path = ?", (word[:80], at, at, LAST_WAIT, FIRST_WAIT, a.path))

    def _write(self, a: Address, due: int, at: int, *, state: str, word: str | None = None, file: str | None = None, sha: str | None = None, bytes: int | None = None,
               etag: str | None = None, modified: str | None = None) -> None:
        self._db.execute("UPDATE image SET state = ?, word = ?, file = ?, sha = ?, bytes = ?, etag = ?, modified = ?, tries = 0, asked = ?, due = ? WHERE path = ?",
                         (state, word, file, sha, bytes, etag, modified, at, due, a.path))

    # --- the provider's drawings ----------------------------------------------------------------------------------------------------------

    def is_drawing(self, sha: str) -> bool:
        return self._db.execute("SELECT 1 FROM drawing WHERE sha = ?", (sha,)).fetchone() is not None

    def new_drawings(self) -> list[str]:
        """The files of a picture that turned out to be the same for too many, or that is known since it was saved: they are not given out from now on, and whoever calls takes them
        off the disk."""
        found = [sha for (sha,) in self._db.execute("SELECT sha FROM image WHERE state = 'here' AND kind <> ? GROUP BY sha HAVING count(*) >= ? OR sha IN (SELECT sha FROM drawing)",
                                                    (FLAGS, SAME_FOR))]
        files: list[str] = []
        self._db.execute("BEGIN")
        for sha in found:
            self._db.execute("INSERT OR IGNORE INTO drawing (sha) VALUES (?)", (sha,))
            files += [file for (file,) in self._db.execute("SELECT file FROM image WHERE state = 'here' AND kind <> ? AND sha = ?", (FLAGS, sha))]
            self._db.execute("UPDATE image SET state = 'drawing', file = NULL, bytes = NULL WHERE state = 'here' AND kind <> ? AND sha = ?", (FLAGS, sha))
        self._db.execute("COMMIT")
        return files

    # --- when the provider asks for a rest ------------------------------------------------------------------------------------------------

    def rest_until(self, at: int | None = None) -> int:
        """Until when nothing is asked (0: nobody said so); with ``at``, from now on until then."""
        if at is not None:
            self._db.execute("INSERT INTO note (name, value) VALUES ('rest', ?) ON CONFLICT (name) DO UPDATE SET value = excluded.value", (at,))
        row = self._db.execute("SELECT value FROM note WHERE name = 'rest'").fetchone()
        return int(row[0]) if row else 0

    # --- how it goes ----------------------------------------------------------------------------------------------------------------------

    def summary(self) -> dict[str, dict[str, int]]:
        """How many there are in each state, by kind; ``kib`` is what the ones on the disk weigh."""
        out: dict[str, dict[str, int]] = {}
        for kind, state, n, size in self._db.execute("SELECT kind, state, count(*), sum(bytes) FROM image GROUP BY kind, state ORDER BY kind, state"):
            of_kind = out.setdefault(kind, {})
            of_kind[state] = n
            if state == "here":
                of_kind["kib"] = (size or 0) // 1024
        return out

    def words(self) -> dict[str, int]:
        """Why some were refused or failed, and how many."""
        return dict(self._db.execute("SELECT state || ': ' || word, count(*) FROM image WHERE word IS NOT NULL GROUP BY 1 ORDER BY 2 DESC LIMIT 20"))

    def waiting(self, turn: int | None = None) -> int:
        """How many have never been asked for, or were left without an answer; with ``turn``, only those of that turn and the ones before."""
        return int(self._db.execute("SELECT count(*) FROM image WHERE state IN ('waiting', 'failed') AND turn <= ?", (99 if turn is None else turn,)).fetchone()[0])
