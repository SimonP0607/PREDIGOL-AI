"""A reader's favourites, the welcome and the hints (plan UX, A13 and 3.1) - the rules that need no database.

Limits refuse rather than trim, a search ignores accents and case, a hint the plan does not have is refused, the switches read
as the owner writes them, and on Home a match says why it is the reader's: a followed team first (the nearer reason), then a
followed league. The database half - the table, the API, the identical boards for two readers - is
``tests/integration/test_customer_favorites.py``."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any, cast, get_args

import psycopg
import pytest

from fbi.api.contracts.personal import MarketKey
from fbi.api.contracts.product import CompetitionBadge, TeamBadge
from fbi.api.contracts.today import TodayMatch
from fbi.api.services import today
from fbi.api.services.follows import Follows
from fbi.customer import favorites
from fbi.customer.db import CustomerError


class Rows:
    """A connection that answers every query with the given rows (enough for validate's two lookups)."""

    def __init__(self, *answers: Sequence[tuple[Any, ...]]) -> None:
        self.answers = list(answers)
        self.queries: list[str] = []

    def execute(self, sql: str, params: Any = None) -> Rows:
        self.queries.append(sql)
        self._next = self.answers.pop(0) if self.answers else []
        return self

    def fetchall(self) -> list[tuple[Any, ...]]:
        return list(self._next)

    def fetchone(self) -> tuple[Any, ...] | None:
        return self._next[0] if self._next else None


def conn(*answers: Sequence[tuple[Any, ...]]) -> psycopg.Connection[Any]:
    return cast("psycopg.Connection[Any]", Rows(*answers))


def test_the_limits_refuse_rather_than_trim() -> None:
    with pytest.raises(CustomerError) as leagues:
        favorites.validate(conn(), list(range(1, favorites.MAX_LEAGUES + 2)), [])
    assert (leagues.value.status, leagues.value.code) == (422, "too_many_leagues")
    with pytest.raises(CustomerError) as teams:
        favorites.validate(conn(), [], list(range(1, favorites.MAX_TEAMS + 2)))
    assert (teams.value.status, teams.value.code) == (422, "too_many_teams")
    # the same id twice counts once: ten distinct leagues and a repeat are within the limit
    ten = list(range(1, favorites.MAX_LEAGUES + 1))
    kept = favorites.validate(conn([(i,) for i in ten]), [*ten, 3], [])
    assert kept.leagues == tuple(ten) and kept.teams == ()


def test_only_leagues_predigol_follows_and_teams_that_play_in_them() -> None:
    with pytest.raises(CustomerError) as league:
        favorites.validate(conn([(1,)]), [1, 2], [])
    assert league.value.code == "unknown_league" and "2" in str(league.value)
    with pytest.raises(CustomerError) as team:
        favorites.validate(conn([(7,)]), [], [7, 8])
    assert team.value.code == "unknown_team" and "8" in str(team.value)
    chosen = favorites.validate(conn([(2,), (1,)], [(8,), (7,)]), [2, 1], [8, 7])
    assert chosen == favorites.Chosen(leagues=(2, 1), teams=(8, 7)), "kept in the reader's own order"


def test_nothing_is_asked_of_the_database_for_an_empty_choice() -> None:
    rows = Rows()
    assert favorites.validate(cast("psycopg.Connection[Any]", rows), [], []) == favorites.Chosen((), ())
    assert rows.queries == []


def test_the_limits_of_players_and_markets_refuse_rather_than_trim() -> None:
    with pytest.raises(CustomerError) as players:
        favorites.validate_extras(conn(), list(range(1, favorites.MAX_PLAYERS + 2)), [])
    assert (players.value.status, players.value.code) == (422, "too_many_players")
    eight = ["1X2", "OU", "BTTS", "AH", "DC", "CORNERS", "CARDS", "XX"]
    with pytest.raises(CustomerError) as markets:
        favorites.validate_extras(conn(), [], eight)
    assert (markets.value.status, markets.value.code) == (422, "too_many_markets")
    twenty = list(range(1, favorites.MAX_PLAYERS + 1))
    kept = favorites.validate_extras(conn([(i,) for i in twenty]), [*twenty, 3], ["OU", "OU"])
    assert kept == favorites.Extras(players=tuple(twenty), markets=("OU",)), "a repeat counts once"


def test_only_the_markets_predigol_reads_and_players_of_the_line_ups_can_be_followed() -> None:
    with pytest.raises(CustomerError) as market:
        favorites.validate_extras(conn(), [], ["1X2", "CS"])
    assert market.value.code == "unknown_market" and "CS" in str(market.value)
    with pytest.raises(CustomerError) as player:
        favorites.validate_extras(conn([(5,)]), [5, 6], [])
    assert player.value.code == "unknown_player" and "6" in str(player.value)
    ok = favorites.validate_extras(conn([(6,), (5,)]), [6, 5], ["DC", "1X2"])
    assert ok == favorites.Extras(players=(6, 5), markets=("DC", "1X2")), "kept in the reader's own order"


def test_a_player_already_followed_is_not_asked_for_again() -> None:
    rows = Rows([(7,)])
    got = favorites.validate_extras(cast("psycopg.Connection[Any]", rows), [4, 7], [],
                                    already=favorites.Extras(players=(4,)))
    assert got.players == (4, 7) and len(rows.queries) == 1, "only the new one goes to the database"
    only_old = Rows()
    assert favorites.validate_extras(cast("psycopg.Connection[Any]", only_old), [4], [],
                                     already=favorites.Extras(players=(4,))).players == (4,)
    assert only_old.queries == [], "a favourite that aged out of the window never blocks a save"
    nothing = Rows()
    assert favorites.validate_extras(cast("psycopg.Connection[Any]", nothing), [], []) == favorites.Extras()
    assert nothing.queries == []


def test_the_markets_a_reader_may_follow_are_the_products_markets() -> None:
    assert set(favorites.FOLLOWABLE_MARKETS) == set(get_args(MarketKey)), "one list: the API's MarketKey"
    assert len(favorites.FOLLOWABLE_ALL) <= favorites.MAX_MARKETS, "every market can be followed"
    assert favorites.PLAYER_SEARCH_MIN > 2, "a player's name is searched from three letters"


def test_a_search_ignores_accents_and_case() -> None:
    assert favorites.fold("Atlético NACIONAL") == favorites.fold("atletico nacional") == "atletico nacional"
    assert favorites.fold("São Paulo") == "sao paulo" and favorites.fold("Peñarol") == "penarol"
    assert len(favorites.ACCENTS[0]) == len(favorites.ACCENTS[1]), "the same pair in Python and in SQL's translate"


def test_a_hint_the_plan_does_not_have_is_refused_before_anything_is_written() -> None:
    with pytest.raises(CustomerError) as refused:
        favorites.dismiss(1, "everything", at=datetime.now(UTC))
    assert (refused.value.status, refused.value.code) == (422, "unknown_hint")
    assert favorites.HINTS == ("picks", "match", "parlay", "my_picks"), "the four pages of plan section 20"


@pytest.mark.parametrize(("raw", "on"), [(None, True), ("", True), ("  ", True), ("1", True), ("on", True),
                                         ("TRUE", True), ("0", False), ("off", False), ("no", False),
                                         ("maybe", False)])
def test_the_switches_are_born_on_and_turn_off_with_a_line(monkeypatch: pytest.MonkeyPatch, raw: str | None,
                                                           on: bool) -> None:
    for name in (favorites.ONBOARDING_SWITCH, favorites.PERSONALIZATION_SWITCH):
        if raw is None:
            monkeypatch.delenv(name, raising=False)
        else:
            monkeypatch.setenv(name, raw)
    assert favorites.onboarding_on() is on and favorites.personalization_on() is on


def test_the_welcome_is_owed_to_readers_only_once_and_never_with_the_switch_off(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(favorites.ONBOARDING_SWITCH, raising=False)
    done = datetime(2026, 10, 1, tzinfo=UTC)
    assert favorites.welcome_due(conn([]), 1, reader=True) is True, "no preferences yet: owed"
    assert favorites.welcome_due(conn([(None, [])]), 1, reader=True) is True
    assert favorites.welcome_due(conn([(done, [])]), 1, reader=True) is False, "once"
    assert favorites.welcome_due(conn([]), 1, reader=False) is False, "never the owner's"
    monkeypatch.setenv(favorites.ONBOARDING_SWITCH, "0")
    assert favorites.welcome_due(conn([]), 1, reader=True) is False, "FBI_ONBOARDING=0: straight to Home"


def test_a_new_account_sees_the_whole_welcome_an_older_one_the_favourites_alone() -> None:
    assert favorites.welcome_steps(conn([(True,)]), 1, houses=False) == ("football", "about")
    assert favorites.welcome_steps(conn([(True,)]), 1, houses=True) == ("football", "houses", "about"), "and where they play (UX-568)"
    for known in ([(False,)], []):
        assert favorites.welcome_steps(conn(known), 1, houses=True) == ("football",)


def match(home: tuple[int, str], away: tuple[int, str], league: tuple[int, str]) -> TodayMatch:
    return TodayMatch(
        fixture_id=1, kickoff_at=datetime(2026, 10, 26, 20, tzinfo=UTC), status_group="scheduled", status="NS",
        elapsed=None, goals_home=None, goals_away=None,
        competition=CompetitionBadge(id=league[0], name=league[1], country=None, logo_url=None, flag_url=None),
        home=TeamBadge(id=home[0], name=home[1], logo_url=None), away=TeamBadge(id=away[0], name=away[1], logo_url=None),
        suggested=False, forecast=None, headline=None, has_reading=False)


def test_a_match_says_why_it_is_the_readers_a_team_first_then_the_league() -> None:
    m = match((10, "Atlético Nacional"), (11, "Millonarios"), (5, "Liga BetPlay"))
    follows = Follows(leagues=(5,), teams=(11,), suggested=False)
    reason = today.why(m, follows)
    assert reason is not None and (reason.kind, reason.names) == ("team", ["Millonarios"]), "the nearer reason"
    both = today.why(m, Follows(leagues=(), teams=(11, 10), suggested=False))
    assert both is not None and both.names == ["Atlético Nacional", "Millonarios"], "home first"
    league = today.why(m, Follows(leagues=(5,), teams=(), suggested=False))
    assert league is not None and (league.kind, league.names) == ("league", ["Liga BetPlay"])
    assert today.why(m, Follows(leagues=(6,), teams=(12,), suggested=False)) is None, "not theirs"


def test_seven_markets_are_kept_and_the_two_families_are_markets_of_their_own() -> None:
    """AP-B05: the five classic markets and Córners and Tarjetas; an eighth is refused, never trimmed."""
    seven = ["1X2", "OU", "BTTS", "AH", "DC", "CORNERS", "CARDS"]
    got = favorites.validate_extras(conn(), [], seven)
    assert got.markets == tuple(seven) and got.catalog == (), "a family is a market for the reader, never a catalogue key"
    with pytest.raises(CustomerError) as eighth:
        favorites.validate_extras(conn(), [], [*seven, "XX"])
    assert eighth.value.code == "too_many_markets"
    with pytest.raises(CustomerError) as unknown:
        favorites.validate_extras(conn(), [], ["CORNER"])
    assert unknown.value.code == "unknown_market"


def test_a_family_is_stored_apart_from_the_markets_table_and_read_back_as_a_market() -> None:
    """The odds' ingestion reads ``market.markets``: the families live as ``catalog`` rows under a reserved key."""
    assert favorites.FAMILIES == {"CORNERS": "family.corners", "CARDS": "family.cards"}
    rows = [("market", None, "OU"), ("catalog", None, "family.corners"), ("catalog", None, "goals_over_under.FT.match"),
            ("catalog", None, "family.cards"), ("player", 7, None)]
    got = favorites.extras(conn(rows), 1)
    assert got.markets == ("OU", "CORNERS", "CARDS"), "in the order the reader chose them"
    assert got.catalog == ("goals_over_under.FT.match",), "a family never counts against the ten catalogue markets"
    assert got.players == (7,)


def test_a_followed_team_with_no_match_we_follow_is_named_in_the_order_given() -> None:
    """AP-B06: following such a team is allowed (any team with a profile); Home says why it does not appear."""
    assert favorites.teams_without_matches(conn([(7,), (9,)]), [9, 8, 7]) == [8]
    assert favorites.teams_without_matches(conn(), []) == []
    rows = Rows()
    assert favorites.teams_without_matches(cast("psycopg.Connection[Any]", rows), []) == [] and rows.queries == []
    kept = favorites.validate(conn([(2,), (1,)], [(5,), (4,)]), [2, 1], [5, 4])
    assert kept.teams == (5, 4), "any team of the base: the window of matches no longer decides"
