"""Settings every test run needs.

FBI_AUTH_SECRET_KEY: the second factor cannot be enrolled or checked without it. This one exists only for tests -
32 bytes that spell what they are - and is never valid anywhere else (production refuses to start without its own).

FBI_CONSENT_GATE: on wherever nobody says otherwise (UX-531). Here it is taken away, so that a test's reader reads without
accepting the legal texts first; the tests of the gate turn it on.

IA-375: production tells a table's zones only for a league season someone read against its rules
(``fbi.ai.context.REVIEWED_ZONES``). The tests' leagues are made up, so every season reads as reviewed here; the tests of
that rule put ``fbi.ai.context.zone_review_of`` back. IA-379: and only while the provider words the table as the review read it
(``fbi.ai.reviewed_words``): here every table's words read as reviewed; the tests of that rule put
``fbi.ai.context.words_as_reviewed_of`` back.
"""

from __future__ import annotations

import os
from collections.abc import Iterator

import pytest

TEST_AUTH_KEY = "dGVzdC1vbmx5LWtleS1mb3ItcHJlZGlnb2wtdGVzdHM="

os.environ.setdefault("FBI_AUTH_SECRET_KEY", TEST_AUTH_KEY)
os.environ.setdefault("FBI_CONSENT_GATE", "0")


@pytest.fixture(autouse=True)
def _every_test_league_reviewed() -> Iterator[None]:
    """IA-375: the made-up leagues of the tests read as reviewed (see the module's docstring). Set and put back by hand, not with
    ``monkeypatch``: a fixture of the root asking for it would undo every test's own patches after the test's fixtures are torn down."""
    from fbi.ai import context

    rule, words = context.zones_reviewed, context.words_reviewed
    context.zones_reviewed = lambda league_season: True
    context.words_reviewed = lambda league_season, group, rows: True  # IA-379: and their tables' words as the review read them
    yield
    context.zones_reviewed, context.words_reviewed = rule, words


@pytest.fixture(autouse=True)
def _no_test_league_kept_quiet() -> Iterator[None]:
    """IA-617: a test's league takes the next number of its database, which may be the one of a real league whose figure with no price is off
    (``fbi/outcomecal/leagues.json``). Here none is; the tests of that list put it back. IA-619: and it has no sheet, so here every one is a league."""
    from fbi.outcomecal import levels

    kept, kind = levels.off, levels.kind
    levels.off, levels.kind = frozenset, lambda league: True
    yield
    levels.off, levels.kind = kept, kind
