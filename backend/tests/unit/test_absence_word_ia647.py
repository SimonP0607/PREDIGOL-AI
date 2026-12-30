"""IA-647: whether a man on the provider's list of absences is out, in doubt or plays - one answer for the chronicle, the picks and the page."""

from __future__ import annotations

import copy
from typing import Any

import pytest

from fbi.ai import absence_word as aw
from fbi.api.services import absence_words, reading, story

from .test_story import CONTENT, told

SQUAD = frozenset(range(1, 19))


def known(**changes: Any) -> aw.Known:
    return aw.Known(**changes)


def word(player: int = 50, name: str | None = "V. van Dijk", side: str | None = "away", reason: str | None = "Knee Injury", *, doubtful: bool = False,
         over: bool = False, **changes: Any) -> tuple[aw.Word, aw.Why]:
    return aw.word(player, name, side, reason, doubtful=doubtful, known=known(**changes), over=over)


# ── the rule ─────────────────────────────────────────────────────────────────────�

def test_nothing_else_is_known_and_the_list_stands() -> None:
    assert word() == ("out", "listed") and word(doubtful=True) == ("doubtful", "listed")


def test_the_press_only_doubts_who_the_list_has_out() -> None:
    """Aston Villa - Liverpool, 30 Dec 2026: van Dijk «Missing Fixture» on the list, and a doubt for his club and five outlets."""
    assert word(doubt=frozenset({50})) == ("doubtful", "press")
    assert word(doubt=frozenset({50}), out=frozenset({50})) == ("out", "listed"), "somebody gives him out: the list stands"
    assert word(doubt=frozenset({7})) == ("out", "listed"), "another man's doubt is not his"


def test_the_press_confirms_who_the_list_doubts() -> None:
    assert word(doubtful=True, out=frozenset({50}), confirmed=frozenset({50})) == ("out", "press")
    assert word(doubtful=True, out=frozenset({50})) == ("doubtful", "listed"), "probable: he is still what the list says"


def test_who_can_play() -> None:
    back = frozenset({50})
    assert word(back=back) == ("doubtful", "press"), "an injury the list still has: the two do not agree"
    assert word(reason="Red Card", back=back) == ("plays", "press"), "a ban that is over"
    assert word(reason="Yellow Cards", back=back, out=back) == ("out", "listed")
    assert word(reason="Red Card", back=back, doubt=back) == ("doubtful", "press"), "back from his ban, and hurt"


def test_who_the_press_does_not_name() -> None:
    assert word(named={"away": 3}) == ("doubtful", "unnamed") and word(named={"away": 2}) == ("out", "listed")
    assert word(named={"home": 5}) == ("out", "listed"), "the other team's list says nothing of him"
    assert word(named={"away": 3}, unplaced=frozenset({"dijk"})) == ("out", "listed"), "it names somebody called like him, whom nobody could place"
    assert word(named={"away": 3}, side=None) == ("out", "listed")


def test_the_record_of_the_list() -> None:
    assert word(reason="Red Card", failed=frozenset({"ban"})) == ("doubtful", "record")
    assert word(reason="Red Card", failed=frozenset({"inactive"})) == ("out", "listed")
    assert word(reason="Red Card", failed=frozenset({"ban"}), out=frozenset({50})) == ("out", "listed"), "the press gives him out too"


def test_the_official_squad_has_the_last_word() -> None:
    everything: dict[str, Any] = {"out": frozenset({7, 50}), "confirmed": frozenset({7, 50}), "doubt": frozenset({7, 50}), "named": {"away": 5}}
    assert word(player=7, squad={"away": SQUAD}, **everything) == ("plays", "official")
    assert word(squad={"away": SQUAD}, doubt=frozenset({50})) == ("out", "official") and word(doubtful=True, squad={"away": SQUAD}) == ("out", "official")
    assert word(squad={"away": frozenset(range(1, 12))}, doubt=frozenset({50})) == ("doubtful", "press"), "the eleven alone is nobody's absence"
    assert word(player=7, squad={"home": SQUAD}) == ("out", "listed"), "the squad of the other team"


def test_a_match_that_is_over_is_told_by_the_list_and_the_squad_alone() -> None:
    assert word(over=True, doubt=frozenset({50}), named={"away": 4}, failed=frozenset({"other"})) == ("out", "listed")
    assert word(player=7, over=True, squad={"away": SQUAD}) == ("plays", "official")


@pytest.mark.parametrize("reason", ["Yellow Cards", "Red Card", "Suspended", "Doping", "Knee Injury", "Illness", "Rest", "Hand Injury", "Inactive"])
def test_a_ban_is_what_the_page_calls_one(reason: str) -> None:
    assert (aw.kind_of(reason) == "ban") == (absence_words.kind(reason) == "suspension")


def test_the_kinds_the_record_is_kept_by() -> None:
    assert [aw.kind_of(x) for x in ("Inactive", None, " unknown ", "Knee Injury", "Abandoned")] == ["inactive", "inactive", "inactive", "other", "other"]
    # England's League One, sixty days to 30 Dec 2026, and the rest of the lists of its size
    assert aw.failed([("Yellow Cards", 20, 14), ("Red Card", 28, 21), ("Inactive", 303, 244), ("Knee Injury", 321, 279)]) == {"ban"}
    assert aw.failed([("Red Card", 19, 2)]) == frozenset(), "too few to judge"
    assert aw.failed([("Red Card", 20, 16)]) == frozenset() and aw.failed([("Red Card", 20, 15)]) == {"ban"}, "four in five, as any other source"


def test_a_name_is_known_by_its_own_words() -> None:
    assert aw.called("V. van Dijk") == {"dijk"} and aw.called("H. Son") == {"son"} and aw.called("Zak Norton Sturge") == {"norton", "sturge"}
    assert aw.called(None) == frozenset()


# ── what the press's facts give ────────────────────────────────────────────────────────�

def fact(player: int | None, assertion: str, status: str = "CONFIRMED", side: str | None = "away", name: str | None = None) -> dict[str, Any]:
    return {"player": player, "assertion": assertion, "status": status, "side": side, "name": name}


def test_what_the_facts_of_a_match_say_of_its_players() -> None:
    got = aw.Known(**aw.press_of([
        fact(1, "out"), fact(2, "out", "PROBABLE"), fact(3, "doubtful", "PROBABLE"), fact(4, "available"), fact(5, "starts", "PROBABLE"), fact(6, "out", "CONTRADICTORY"),
        fact(1, "doubtful"), fact(7, "doubtful", side="home"), fact(None, "out", name="Zak Norton Sturge"), fact(None, "starts", name="Virgil van Dijk")]))
    assert got.confirmed == {1} and got.out == {1, 2} and got.back == {4}, "an expected line-up confirms nobody"
    assert got.doubt == {1, 3, 6, 7} and got.named == {"away": 4, "home": 1} and got.unplaced == {"norton", "sturge"}


def test_the_list_as_it_is_told() -> None:
    def row(player: int | None, kind: str | None, reason: str | None = "Knee Injury") -> dict[str, Any]:
        return {"provider_player_id": player, "player": f"P. {player}", "side": "away", "type": kind, "reason": reason}

    rows = [row(1, "Missing Fixture"), row(2, "Missing Fixture"), row(3, "Questionable"), row(4, "Missing Fixture", "Red Card"), row(None, "Missing Fixture"), row(5, None)]
    got = aw.read(rows, known(doubt=frozenset({2}), out=frozenset({3}), confirmed=frozenset({3}), back=frozenset({4})))
    assert [(r["provider_player_id"], told, why) for r, told, why in got] == [
        (1, "Missing Fixture", "listed"), (2, "Questionable", "press"), (3, "Missing Fixture", "press"), (None, "Missing Fixture", "listed"), (5, None, "listed")]


# ── the chronicle ──────────────────────────────────────────────────────────────────�

def listed(*players: tuple[str, str, str]) -> dict[str, Any]:
    c = copy.deepcopy(CONTENT)
    c["absences"] = {"checked": True, "home": {"players": [{"player_id": 100 + i, "name": n, "type": t, "reason": r, "key": True, "weight": 0.5}
                                                           for i, (n, t, r) in enumerate(players)]}, "away": {"players": []}}
    return c


def test_nobody_is_told_in_doubt_for_a_ban() -> None:
    content = listed(("Coote", "Questionable", "Red Card"), ("Ramsay", "Questionable", "Knee Injury"), ("Pennington", "Missing Fixture", "Red Card"),
                     ("Tilt", "Missing Fixture", "Yellow Cards"), ("Weir", "Missing Fixture", "Illness"))
    facts = [f for f in told(content).facts if f.code == "absence" and f.params["side"] == "home"]
    assert [(f.ref, f.params["player"], f.params["status"]) for f in facts][:3] == [
        ("P:absences.home.2", "Ramsay", "doubtful"), ("P:absences.home.3", "Pennington", "out"), ("P:absences.home.4", "Tilt", "out")]
    assert all(f.params["player"] != "Coote" for f in facts) and len(facts) <= story.ABSENCES_PER_SIDE, "and the next one takes his place"
    r = reading.Reading()
    reading.data(r, content)
    (key,) = [f for f in r.sections["data"] if f.code == "key_absences"]
    assert "Coote" not in str(key.params["players"]) and key.params["count"] == 4
