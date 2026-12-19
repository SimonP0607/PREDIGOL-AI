"""«Mis casas» (BE-132): what a reader may keep, without a database.

The rule of ``fbi.customer.favorites.validate_extras`` for the houses: up to MAX_BOOKMAKERS, in the reader's order and without
repeats; a new house must be one with a recent price (``bookmaker_valid``); one the reader already keeps stays even when it no
longer prices; refused (422) rather than trimmed. The houses never touch the database here: only a new player would.
"""

from __future__ import annotations

from typing import Any

import pytest

from fbi.customer import favorites
from fbi.customer.db import CustomerError


class NoDatabase:
    """A connection that fails if anything is asked of it: the houses are checked in memory."""

    def execute(self, *_: Any, **__: Any) -> Any:
        raise AssertionError("the houses are checked without the database")


def check(books: list[int], *, valid: set[int], kept: tuple[int, ...] = ()) -> favorites.Extras:
    return favorites.validate_extras(NoDatabase(), [], [], already=favorites.Extras(bookmakers=kept),  # type: ignore[arg-type]
                                     bookmakers=books, bookmaker_valid=frozenset(valid))


def test_the_houses_are_kept_in_the_readers_order_without_repeats() -> None:
    assert check([3, 1, 3, 2], valid={1, 2, 3}).bookmakers == (3, 1, 2)


def test_a_new_house_needs_a_recent_price() -> None:
    with pytest.raises(CustomerError) as refused:
        check([1, 9], valid={1, 2})
    assert refused.value.status == 422 and refused.value.code == "unknown_bookmaker" and "9" in str(refused.value)


def test_a_house_the_reader_keeps_stays_when_it_no_longer_prices() -> None:
    assert check([9, 1], valid={1}, kept=(9,)).bookmakers == (9, 1)


def test_beyond_the_limit_is_refused_never_trimmed() -> None:
    assert favorites.MAX_BOOKMAKERS == 10
    assert len(check(list(range(1, 11)), valid=set(range(1, 11))).bookmakers) == 10
    with pytest.raises(CustomerError) as refused:
        check(list(range(1, 12)), valid=set(range(1, 12)))
    assert refused.value.status == 422 and refused.value.code == "too_many_bookmakers"


def test_without_houses_nothing_changes_for_the_rest() -> None:
    out = favorites.validate_extras(NoDatabase(), [], ["BTTS"], already=favorites.Extras(),  # type: ignore[arg-type]
                                    catalog=[])
    assert out.bookmakers == () and out.markets == ("BTTS",)


def test_the_window_and_the_query_say_the_same_thing() -> None:
    assert favorites.BOOKMAKER_WINDOW_DAYS == 30
    assert "final_prematch_odds" in favorites.RECENT_BOOKMAKERS_SQL and "%(days)s" in favorites.RECENT_BOOKMAKERS_SQL
