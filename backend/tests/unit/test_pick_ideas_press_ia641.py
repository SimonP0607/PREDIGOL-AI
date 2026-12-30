"""IA-641: who is out by the news of the match counts as who is out by the provider's report. In most leagues nobody reports it but the press, and on 30-dic-2026 a real pick
of «más de 2,5 goles» said «confirmada: Mateta está lesionado y fuera» and, four answers later, that what would change it was «que falte J. Mateta»."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from typing import Any

import pytest

from fbi.ai.context import PlayerSeason
from fbi.api.services.story import Fact
from fbi.picks.ideas import answers, choose, reasons, reviews, words
from fbi.picks.ideas.catalogue import AWAY_BETTER, HOME_BETTER, OPEN
from fbi.picks.ideas.reasons import Note
from fbi.picks.ideas.sheet import NewsLine, Sheet, told_out

from .idea_matches import (
    AT,
    absent,
    better_away,
    board_of,
    goals,
    news_item,
    open_match,
    price,
    result,
    sheet_of,
    usual_board,
)

Change = Callable[[dict[str, Any]], None]


def man(pid: int, name: str, *, minutes: int = 100, position: str = "Midfielder", scored: int = 0) -> PlayerSeason:
    return PlayerSeason(pid, name, position, minutes, 10, scored, 0, None)


AWAY_SQUAD = [man(7, "Ricardo Horta", minutes=1400, position="Attacker", scored=6), man(8, "Tiago S&aacute;", minutes=1500, position="Goalkeeper"),
              *(man(20 + i, f"Titular {i}", minutes=1300) for i in range(8)), man(60, "J. Reserva")]


def pressed(*changes: Change, news: list[NewsLine], squad: list[PlayerSeason] | None = None) -> Sheet:
    sheet = sheet_of(*changes, news=news)
    squads = {"away": AWAY_SQUAD if squad is None else squad}
    return replace(sheet, told=told_out(sheet.news, squads), called={(str(n.side), words_name(n, squads)): n.man for n in sheet.news if n.man})  # type: ignore[arg-type]


def words_name(n: NewsLine, squads: dict[str, list[PlayerSeason]]) -> str:
    return next((p.name.replace("&aacute;", "á") for p in squads.get(str(n.side), []) if p.provider_player_id == n.man and p.name), str(n.player))


def codes(sheet: Sheet) -> dict[str, list[str]]:
    return {s.code: [p["name"] for p in s.params["players"]] if "players" in s.params else [s.params["player"]] for s in reasons.signals(sheet)
            if s.code in ("absent", "scorer_out", "keeper_out")}


def out(key: str, player: str, who: int | None, **more: Any) -> NewsLine:
    return news_item(key, player=player, man=who, side="away", es=f"{player} se pierde el partido", en=f"{player} misses the match", **more)


def test_the_scorer_the_press_gives_out_counts_against_a_match_with_goals_and_is_not_what_would_change_it() -> None:
    def both(c: dict[str, Any]) -> None:
        better_away(c)
        open_match(c)
        c["dossier"]["players"]["home"] = [{"id": 9, "name": "Joel Tagueu", "goals": 4, "minutes": 700, "apps": 9}]

    board = board_of(*result(0.21, 0.24, 0.55), *goals(0.58, odds=(1.80, 2.0)), *goals(0.8, 1.5, odds=(1.2, 4.0)), *goals(0.35, 3.5, odds=(2.8, 1.4)),
                     price("BTTS", "Yes", odds=1.7, page=0.57))
    known = pressed(both, news=[out("n31", "Ricardo Horta Santos", 7)])
    plain = sheet_of(both)
    assert codes(known) == {"absent": ["Ricardo Horta"], "scorer_out": ["Ricardo Horta"]}, "called as the provider calls him"
    before, now = (next(c for c in choose.decide(reasons.readings(s), s, board, at=AT) if c.idea.name == OPEN.name) for s in (plain, known))
    assert before.outcome == now.outcome == "pick" and now.reading.layers_against == ("noticias",) and now.strength < before.strength
    kept = answers.content(now, known)
    assert [a["code"] for a in kept["against"]] == ["scorer_out"] and kept["against"][0]["ref"] == "E:31"
    assert [x["player"] for x in answers.content(before, plain)["leans_on"]] == ["Joel Tagueu", "Ricardo Horta"]
    assert [x["player"] for x in kept["leans_on"]] == ["Joel Tagueu"], "he is out already: his missing changes nothing"
    assert "Ricardo Horta" in next(s["es"] for s in kept["text"] if s["role"] == "against") and answers.unbacked(kept) == []


@pytest.mark.parametrize(("more", "how"), [({}, True), ({"status": "PROBABLE"}, False), ({"status": "CONTRADICTORY"}, False), ({"assertion": "doubtful", "kind": "doubtful"}, False)])
def test_only_what_is_confirmed_is_a_reason_and_the_rest_is_a_doubt(more: dict[str, Any], how: bool) -> None:
    sheet = pressed(better_away, news=[out("n1", "Tiago Sá", 8, **more)])
    (he,) = reasons.missing(sheet, "away")
    assert (he.player, he.mark, he.out, he.id) == ("Tiago Sá", "keeper", how, 8)
    choice = next(c for c in choose.decide(reasons.readings(sheet), sheet, usual_board(), at=AT) if c.idea.name == AWAY_BETTER.name)
    assert (choice.why_not == "en_duda") is not how, "the idea hangs on its goalkeeper: with him in doubt it waits for the line-ups"
    assert [n.params["player"] for n in reasons.notes(sheet, AWAY_BETTER) if n.code == "doubt"] == ([] if how else ["Tiago Sá"])


@pytest.mark.parametrize("more", [{"status": "RUMOR"}, {"man": None}, {"assertion": "available", "status": "PROBABLE"}, {"kind": "lineup"}, {"side": None}])
def test_a_rumour_a_name_nobody_told_and_who_is_back_are_nothing(more: dict[str, Any]) -> None:
    item = replace(out("n1", "Tiago Sá", 8), **more)
    assert told_out([item], {"away": AWAY_SQUAD}) == ()


def test_the_report_and_the_news_are_one_man_and_the_news_can_settle_his_doubt() -> None:
    def reported(doubt: bool) -> Change:
        def change(c: dict[str, Any]) -> None:
            better_away(c)
            c["absences"]["away"]["players"] = [absent("Tiago Sá", player_id=8, first_choice_gk=True, doubt=doubt)]
        return change

    twice = pressed(reported(False), news=[out("n1", "Tiago Magalhães Sá", 8)])
    assert [(a.player, a.out, a.ref) for a in reasons.missing(twice, "away")] == [("Tiago Sá", True, "P:absences.away.1")]
    settled = pressed(reported(True), news=[out("n4", "Tiago Magalhães Sá", 8, kind="suspension")])
    assert [(a.player, a.mark, a.out, a.kind, a.ref) for a in reasons.missing(settled, "away")] == [("Tiago Sá", "keeper", True, "suspension", "E:4")]


def test_three_usual_starters_out_by_the_press_are_a_reason_and_two_are_not() -> None:
    three = [out(f"n{i}", f"Titular {i}", 20 + i) for i in range(3)]
    assert codes(pressed(better_away, news=three)) == {"absent": ["Titular 0", "Titular 1", "Titular 2"]}
    assert codes(pressed(better_away, news=three[:2])) == {}


def test_who_is_out_and_does_not_weigh_is_told_and_the_news_are_not_said_to_be_silent() -> None:
    def told(sheet: Sheet) -> tuple[list[str], str]:
        choice = next(c for c in choose.decide(reasons.readings(sheet), sheet, usual_board(), at=AT) if c.idea.name == AWAY_BETTER.name)
        kept = answers.content(choice, sheet)
        assert answers.unbacked(kept) == []
        return next(a["es"] for a in kept["answers"] if a["key"] == "against"), next(s["es"] for s in kept["text"] if s["role"] == "against")

    lines, text = told(pressed(better_away, news=[out("n1", "Joao Reserva", 60)]))
    assert lines[0] == "A Braga le falta J. Reserva, que no es titular habitual." and "las noticias" not in lines[-1] and "las noticias" not in text
    lines, _ = told(pressed(better_away, news=[out("n1", "Joao Reserva", 60), out("n2", "Pedro Nuevo", 77)]))
    assert lines[0] == "A Braga le faltan J. Reserva y Pedro Nuevo, y no sabemos cuánto pesan en el equipo."
    lines, _ = told(pressed(better_away, news=[out(f"n{i}", f"Nuevo {i}", 70 + i) for i in range(5)], squad=[]))
    assert lines[0] == "A Braga le faltan, entre otros, Nuevo 0, Nuevo 1 y Nuevo 2, y no sabemos cuánto pesan en el equipo."
    lines, text = told(pressed(better_away, news=[replace(out("n1", "Otro", 60), side="home")]))
    assert "las noticias" in lines[-1] and "las noticias" in text, "one of the other side is not against this one"


def test_what_influences_an_idea_is_who_plays_and_what_can_weigh_each_player_once() -> None:
    news = [out("n1", "Joao Reserva", 60, relevance="high"), out("n2", "Tiago Sá", 8, relevance="high"), out("n3", "Tiago Magalhães Sá", 8, relevance="high", status="PROBABLE"),
            news_item("n4", kind="news", news_type="statement", side="away", player=None, relevance="low", es="Fulano dijo que Mengano le recuerda a Zutano"),
            news_item("n5", kind="news", news_type="discipline", side="away", player=None, relevance="medium", status="PROBABLE", es="La federación cerró una tribuna")]
    sheet = pressed(better_away, news=news)
    assert [n.id for n in answers.touching(sheet, AWAY_BETTER)] == ["n2", "n1", "n5"], "who gives a reason first; a player once; and nothing that cannot weigh"


def test_what_is_missing_of_the_news_is_said_of_the_sides_that_have_none() -> None:
    """The packet's gap is of when it was written: on 30-dic-2026 a pick told two items of Celtic and, at its end, that it had no news of either side."""
    away = out("n1", "Joao Reserva", 60)
    for news, expected in (([], ["news"]), ([away], ["news_one"]), ([away, replace(away, id="n2", side="home")], []), ([replace(away, side=None)], [])):
        sheet = pressed(better_away, news=news)
        sheet = replace(sheet, facts=(*(f for f in sheet.facts if f.code != "not_known"), Fact(section="risks", code="not_known", ref="P:missing", params={"gaps": ["news"]})))
        assert [g for g in answers.unknown(sheet, AWAY_BETTER) if g.startswith("news")] == expected
    assert words.UNKNOWN["news_one"][0] == "noticias de uno de los dos equipos"


def test_who_was_out_by_the_press_and_starts_is_said_to_start() -> None:
    """The official line-up ends the news of his absence: the item is gone, and who he is stays (``Sheet.called``)."""
    before = pressed(better_away, news=[out("n1", "Tiago Magalhães Sá", 8)])
    was = reviews.who_plays(next(r for r in reasons.readings(before) if r.idea is HOME_BETTER), before)
    assert was == ["absent:away:Tiago Sá"]

    def lined_up(c: dict[str, Any]) -> None:
        better_away(c)
        c["lineups"] = {"confirmed": True, "home": {"starters": list(range(100, 111))}, "away": {"starters": [7, 8, *range(200, 209)]}}

    now = replace(sheet_of(lined_up), called=before.called)
    reading = next(r for r in reasons.readings(now) if r.idea is HOME_BETTER)
    assert reviews.who_is_new(was, now, reading) == [{"player": "Tiago Sá", "side": "away", "team": "Braga", "how": "starts"}]


def test_the_third_match_in_seven_days_is_written_as_it_is_said() -> None:
    told = {n: words.note(Note("busy", "P:x", "home", {"team": "Benfica", "nth": n, "days": 7}))[0] for n in (3, 4, 8)}
    assert told == {3: "es el tercer partido de Benfica en 7 días", 4: "es el cuarto partido de Benfica en 7 días", 8: "es el 8.º partido de Benfica en 7 días"}
