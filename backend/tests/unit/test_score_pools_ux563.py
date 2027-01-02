"""«La polla» (UX-563), its rules without a database: what a score is worth and who goes before, the names others read, when a group is over and when a
reader is told of the scores they have still to say."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from fbi.api.services import pool_keeper
from fbi.api.services import pools as svc
from fbi.customer import pools as store
from fbi.customer.db import CustomerError
from fbi.messaging import push_jobs
from fbi.messaging import push_texts as texts
from fbi.statmath.score_game import (
    EXACT,
    NOTHING,
    OUTCOME,
    Score,
    Tally,
    move,
    places,
    total,
    worth,
)

AT = datetime(2027, 2, 5, 20, 0, tzinfo=UTC)


def test_the_exact_score_is_three_points_and_the_outcome_one() -> None:
    final = Score(2, 1)
    assert worth(Score(2, 1), final) == Tally(EXACT, 1) and worth(Score(1, 0), final) == Tally(OUTCOME, 0)
    assert worth(Score(1, 1), final) == NOTHING == worth(Score(0, 2), final) == worth(None, final) == worth(Score(2, 1), None)
    assert worth(Score(0, 0), Score(3, 3)) == Tally(OUTCOME, 0), "a draw is right with any draw"
    assert total([worth(Score(2, 1), final), worth(Score(1, 0), final)]) == Tally(4, 1)


def test_the_exact_ones_go_before_and_whoever_is_level_shares_the_place() -> None:
    of = {"a": Tally(7, 2), "b": Tally(7, 1), "c": Tally(7, 1), "d": Tally(3, 1), "e": Tally()}
    assert places(of) == {"a": 1, "b": 2, "c": 2, "d": 4, "e": 5}
    assert (move(3, 1), move(1, 3), move(2, 2), move(None, 1)) == ("up", "down", "same", None)


@pytest.mark.parametrize("raw, kept", [("  La polla   de la oficina ", "La polla de la oficina"), ("Los\u200b primos", "Los primos"), ("Ñoños F. C.", "Ñoños F. C."),
                                       ("Los del 11", "Los del 11"), ("Grupo 2026-2027", "Grupo 2026-2027")])
def test_a_name_is_kept_clean(raw: str, kept: str) -> None:
    assert store.clean_name(raw) == kept


@pytest.mark.parametrize("raw, code", [("ab", "invalid_name"), (" \u200b\u200b\u200b ", "invalid_name"), ("x" * 41, "invalid_name"), ("mira bit.ly/abc", "name_goes_elsewhere"),
                                       ("escribe a yo@x.co", "name_goes_elsewhere"), ("apuestas.bet", "name_goes_elsewhere"), ("301 635 5952", "name_goes_elsewhere"),
                                       ("HTTPS://x", "name_goes_elsewhere")])
def test_a_name_takes_nobody_elsewhere(raw: str, code: str) -> None:
    with pytest.raises(CustomerError) as found:
        store.clean_name(raw)
    assert (found.value.status, found.value.code) == (422, code)


def test_a_name_that_says_the_address_is_not_one_they_chose() -> None:
    address = "lector.p1234@example.org"
    assert all(store.shows_address(n, address) for n in ("lector.p1234", "Lector.P1234", " lector.p1234-2 ", address, "otra@cosa"))
    assert not any(store.shows_address(n, address) for n in ("Léctor", "lector", "Lector P.", "lector.p12341"))


def _m(hours: float, group: str = "finished", label: str = "Regular Season - 38") -> dict[str, Any]:
    return {"id": 1, "round": label, "kickoff_at": AT - timedelta(hours=hours), "status_group": group, "status_short": "FT"}


@pytest.mark.parametrize("rows, alone, cup, ended", [
    ([], True, False, False),
    ([_m(30), _m(3)], True, False, True),  # its only round was played
    ([_m(30), _m(1, "live")], True, False, False),
    ([_m(30), _m(-20, "scheduled")], True, False, False),
    ([_m(100, "postponed"), _m(3)], True, False, True),  # put off days ago, without a new day
    ([_m(20, "postponed"), _m(3)], True, False, False),
    ([_m(90, "scheduled"), _m(3)], True, False, True),  # nobody ever told how it ended
    ([_m(30), _m(3)], False, False, False),  # a competition: something else may come
    ([_m(24 * 10, label="Apertura - 20")], False, False, False),  # the quadrangulars are not known yet
    ([_m(24 * 15)], False, False, True),
    ([_m(24 * 60, label="Round of 16")], False, True, False),  # a cup without its final: the next draw may be weeks away
    ([_m(24 * 80, label="Round of 16")], False, True, True),
    ([_m(200, label="Apertura - Final"), _m(19, label="Apertura - Final")], False, False, False),  # the other match of a final may be missing
    ([_m(200, label="Apertura - Final"), _m(21, label="Apertura - Final")], False, False, True),
    ([_m(21, label="Final")], False, True, True),
    ([_m(30), _m(21, label="Apertura - Semi-finals")], False, False, False),
])
def test_when_a_group_is_over(rows: list[dict[str, Any]], alone: bool, cup: bool, ended: bool) -> None:
    assert pool_keeper.over(rows, at=AT, alone=alone, cup=cup) is ended


def _of_a_round(hours: float, group: str = "finished", label: str = "Apertura - 4", *, short: str = "FT", counted: bool = True) -> dict[str, Any]:
    return {**_m(hours, group, label), "status_short": short, "counted": counted}


@pytest.mark.parametrize("rows, over", [
    ([], None),
    ([_of_a_round(48), _of_a_round(3)], "Apertura - 4"),
    ([_of_a_round(3), _of_a_round(1, "live", short="2H")], None),
    ([_of_a_round(3), _of_a_round(-20, "scheduled", short="NS")], None),  # it goes on tomorrow
    ([_of_a_round(3), _of_a_round(-24 * 9, "scheduled", short="NS")], "Apertura - 4"),  # one put off to another week is not waited for
    ([_of_a_round(3), _of_a_round(24 * 5, "postponed", short="PST")], "Apertura - 4"),
    ([_of_a_round(3), _of_a_round(2, counted=False)], None),  # its score is not written yet: the table would be wrong
    ([_of_a_round(3), _of_a_round(2, short="AWD", counted=False)], "Apertura - 4"),  # decided at a desk: worth nothing to anybody
    ([_of_a_round(31)], None),  # no news any more
    ([_of_a_round(26, label="Apertura - 3"), _of_a_round(3), _of_a_round(-24 * 5, "scheduled", "Apertura - 5", short="NS")], "Apertura - 4"),
    ([_of_a_round(3), _of_a_round(2, label="Apertura - 2")], "Apertura - 2"),  # the one that was put off, played at last: whoever was told of it is not told again
    ([{**_of_a_round(3), "round": None}], None),
])
def test_when_a_round_is_over(rows: list[dict[str, Any]], over: str | None) -> None:
    assert pool_keeper.round_over(rows, at=AT) == over


@pytest.mark.parametrize("label, tournament", [("Apertura - 4", "Apertura"), ("Clausura - Quadrangular - 2", "Clausura"), ("Regular Season - 12", None), ("Round of 16", None), (None, None)])
def test_the_tournament_of_a_round(label: str | None, tournament: str | None) -> None:
    assert svc.tournament_of(label) == tournament


def _r(fid: int, hours: float, label: str, group: str = "scheduled") -> dict[str, Any]:
    return {"id": fid, "round": label, "kickoff_at": AT + timedelta(hours=hours), "status_group": group}


def test_a_group_opens_at_the_round_that_asks_for_something() -> None:
    show = svc._round_to_show
    playing = [_r(1, -3, "4", "finished"), _r(2, -1, "4", "live"), _r(3, 20, "4"), _r(4, 150, "5"), _r(5, 400, "6")]
    assert show([], {}, AT) is None
    assert show(playing, {}, AT) == "4", "the one that starts tomorrow has no score"
    assert show(playing, {3: Score(1, 0)}, AT) == "4", "all said: what is being played"
    done = [_r(1, -60, "4", "finished"), _r(2, -50, "4", "finished"), _r(4, 90, "5"), _r(5, 400, "6")]
    assert show(done, {}, AT) == "5" and show(done, {4: Score(1, 0)}, AT) == "5", "nothing of today: what comes"
    assert show(done[:2], {}, AT) == "4", "nothing to come: the last one"


@pytest.mark.parametrize("first, told", [
    (datetime(2027, 2, 5, 23, 10, tzinfo=UTC), datetime(2027, 2, 5, 17, 10, tzinfo=UTC)),  # 6:10 p. m.: at 12:10
    (datetime(2027, 2, 6, 12, 30, tzinfo=UTC), datetime(2027, 2, 6, 1, 0, tzinfo=UTC)),    # 7:30 a. m.: the evening before, at 8
    (datetime(2027, 2, 6, 17, 59, tzinfo=UTC), datetime(2027, 2, 6, 1, 0, tzinfo=UTC)),    # 12:59 p. m.: too
    (datetime(2027, 2, 6, 18, 0, tzinfo=UTC), datetime(2027, 2, 6, 12, 0, tzinfo=UTC)),    # 1:00 p. m.: that morning, at 7
    (datetime(2027, 2, 6, 9, 30, tzinfo=UTC), datetime(2027, 2, 6, 1, 0, tzinfo=UTC)),     # 4:30 a. m.: the evening before
])
def test_when_a_reader_is_told_of_the_scores_they_have_still_to_say(first: datetime, told: datetime) -> None:
    assert push_jobs.pool_hour(first, "America/Bogota") == told and first - told <= push_jobs.POOL_LOOK


def test_the_words_of_the_notices() -> None:
    kickoff, zone = datetime(2027, 2, 5, 23, 10, tzinfo=UTC), "America/Bogota"
    assert texts.pool_missing(3, "Nacional", "Millonarios", kickoff, zone, "es", "12h", today=True) == texts.Words(
        "Te faltan 3 marcadores", "El primero cierra hoy a las 6:10\u00a0pm: Nacional\u2013Millonarios.")
    assert texts.pool_missing(1, "América", "Cali", kickoff, zone, "es", today=False) == texts.Words("Te falta 1 marcador", "América\u2013Cali cierra mañana a las 18:10.")
    assert texts.pool_missing(1, "América", "Cali", kickoff, zone, "en", today=True).body == "América\u2013Cali closes today at 18:10."
    assert texts.pool_ended("Los primos", 2, 8, "es") == texts.Words("Terminó «Los primos»", "Quedaste 2.º de 8.")
    assert texts.pool_ended("Los primos", 1, 8, "es").body == "Quedaste 1.º de 8. ¡Ganaste!"
    assert [texts.pool_ended("x", n, 200, "en").body.split()[2] for n in (1, 2, 3, 4, 11, 12, 13, 21, 111)] == [
        "1st", "2nd", "3rd", "4th", "11th", "12th", "13th", "21st", "111th"]
