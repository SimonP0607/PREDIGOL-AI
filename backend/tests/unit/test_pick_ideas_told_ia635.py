"""How a pick is told once it has been looked at again (IA-635): each step of its life says who it found that plays or does not, the justification ends with how that look
ended and not with what it was waiting for, and «¿Por qué este pick?» answers with it in the shape the page already draws. What is kept is never written over."""

from __future__ import annotations

import copy
import json
from collections.abc import Callable
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest

from fbi.api.services import idea_board
from fbi.picks.ideas import answers, choose, reasons, reviews, words
from fbi.picks.ideas import catalogue as cat
from fbi.picks.ideas.reasons import Reading
from fbi.picks.ideas.sheet import Sheet

from .idea_matches import (
    AT,
    AWAY,
    HOME,
    KICKOFF,
    absent,
    better_away,
    board_of,
    goals,
    open_match,
    result,
    sheet_of,
    usual_board,
)

Change = Callable[[dict[str, Any]], None]
AWAY_IDEA = "superior:away"


def with_(side: str, *players: dict[str, Any], starters: tuple[int, ...] | None = None) -> Change:
    """The better away side, with these players missing or in doubt on one side; ``starters``: and the official line-ups in, with these of the side."""
    def change(c: dict[str, Any]) -> None:
        better_away(c)
        c["absences"][side]["players"] = list(players)
        if starters is not None:
            own, rival = [*starters, *range(200, 211 - len(starters))], [7, *range(300, 310)]
            c["lineups"] = {"confirmed": True, side: {"starters": own}, ("away" if side == "home" else "home"): {"starters": rival}}
    return change


def reading(sheet: Sheet, idea: str = AWAY_IDEA) -> Reading:
    return next(r for r in reasons.readings(sheet) if r.idea.name == idea)


def found(before: Sheet, now: Sheet, idea: str = AWAY_IDEA) -> list[tuple[str, str, str]]:
    new = reviews.who_is_new(reviews.who_plays(reading(before, idea), before), now, reading(now, idea))
    return [(x["player"], x["team"], x["how"]) for x in new]


DOUBT = absent("Mario Soto", player_id=31, key=True, doubt=True)
KEEPER = absent("Lucas França", player_id=8, first_choice_gk=True)


def test_a_look_finds_who_is_out_who_is_in_doubt_and_who_is_back() -> None:
    whole = sheet_of(better_away)
    assert found(whole, sheet_of(with_("home", KEEPER))) == [("Lucas França", HOME, "out")]
    assert found(whole, sheet_of(with_("away", DOUBT))) == [("Mario Soto", AWAY, "doubt")]
    assert found(sheet_of(with_("home", KEEPER)), whole) == [("Lucas França", HOME, "back")]
    assert found(sheet_of(with_("home", KEEPER)), sheet_of(with_("home", KEEPER))) == [], "nothing new is nothing told"


@pytest.mark.parametrize(("starters", "how"), [((31,), "starts"), ((), "bench")])
def test_with_the_official_line_ups_a_doubt_starts_or_does_not(starters: tuple[int, ...], how: str) -> None:
    before, now = sheet_of(with_("away", DOUBT)), sheet_of(with_("away", DOUBT, starters=(7, *starters)))
    assert found(before, now) == [("Mario Soto", AWAY, how)]


def test_a_doubt_who_ends_up_out_is_told_though_the_idea_does_not_count_him() -> None:
    gone = absent("Mario Soto", player_id=31, key=True)
    assert found(sheet_of(with_("away", DOUBT)), sheet_of(with_("away", gone))) == [("Mario Soto", AWAY, "out")]


def test_a_player_still_out_is_no_news_when_the_idea_stops_naming_him() -> None:
    """Three usual starters out are one fact; with one of them back it is no fact any more, and the other two are as they were."""
    three = [absent(n, player_id=i, key=True) for i, n in enumerate(("Uno Díaz", "Dos Ríos", "Tres Paz"), start=41)]
    before, now = sheet_of(with_("home", *three)), sheet_of(with_("home", *three[:2]))
    assert reviews.who_plays(reading(before), before) == ["absent:home:Dos Ríos|Tres Paz|Uno Díaz"] and reviews.who_plays(reading(now), now) == []
    assert found(before, now) == [("Tres Paz", HOME, "back")]


def test_a_player_the_line_up_does_not_know_is_not_told() -> None:
    nameless = absent("Mario Soto", key=True, doubt=True) | {"player_id": None}
    out = sheet_of(with_("away", starters=(7,)))
    assert found(sheet_of(with_("away", nameless)), out) == []


@pytest.mark.parametrize(("event", "by", "reason", "new", "es", "en"), [
    ("confirmado", "alineacion", None, [("Mario Soto", AWAY, "starts")], "Confirmado con la alineación oficial: Mario Soto (Braga) es titular.",
     "Confirmed with the official line-ups: Mario Soto (Braga) starts."),
    ("confirmado", "noticia", None, [("Uno Díaz", HOME, "out"), ("Dos Ríos", HOME, "out"), ("Mario Soto", AWAY, "doubt")],
     "Confirmado tras una novedad sobre quién juega: Uno Díaz y Dos Ríos (Marítimo) no juegan y Mario Soto (Braga) está en duda.",
     "Confirmed after news of who plays: Uno Díaz and Dos Ríos (Marítimo) are out and Mario Soto (Braga) is a doubt."),
    ("retirado", "alineacion", "sin_razones", [("Lucas França", HOME, "starts")],
     "Retirado con la alineación oficial: Lucas França (Marítimo) es titular; ya no quedan dos razones de distinto tipo.",
     "Withdrawn with the official line-ups: Lucas França (Marítimo) starts; two reasons of different kinds are no longer there."),
    ("cambiado", "noticia", "en_contra", [("Mario Soto", AWAY, "back")],
     "Cambiado por otro pick de este partido tras una novedad sobre quién juega: Mario Soto (Braga) ya no figura entre las bajas.",
     "Changed for another pick of this match after news of who plays: Mario Soto (Braga) is no longer listed as missing."),
    ("retirado", "dato", "en_contra", [], "Retirado con los datos nuevos: ya hay tanto en contra como a favor.", "Withdrawn with the new data: there is now as much against it as for it.")])
def test_a_step_says_who_it_found(event: str, by: str, reason: str | None, new: list[tuple[str, str, str]], es: str, en: str) -> None:
    told = words.step(event, by, reason, price=1.9, least=1.8, lineups=by == "alineacion", new=[{"player": p, "team": t, "how": h} for p, t, h in new])
    assert told == (es, en)


# ── the justification as it stands ────────────────────────────────────

def kept_of(*changes: Change, idea: str = AWAY_IDEA) -> dict[str, Any]:
    sheet = sheet_of(*changes)
    c = next(c for c in choose.decide(reasons.readings(sheet), sheet, usual_board(), at=sheet.at) if c.idea.name == idea)
    assert c.outcome == "pick"
    body: dict[str, Any] = json.loads(json.dumps(answers.content(c, sheet)))
    return body


def last(event: str, by: str = "pase", *, lineups: bool = False, new: list[dict[str, str]] | None = None, odds: float | None = 1.86) -> dict[str, Any]:
    return {"at": AT.isoformat(), "event": event, "moved_by": by, "reason": None, "page": 0.55, "odds": odds, "lineups": lineups, "new": new}


STARTS = [{"player": "Mario Soto", "side": "away", "team": AWAY, "how": "starts"}]
WAITS = "Falta la alineación oficial y Mario Soto está en duda: cuando salga, lo volvemos a mirar."


@pytest.mark.parametrize(("step", "started", "es"), [
    (last("publicado"), False, WAITS),
    (last("publicado"), True, "El partido empezó antes de que pudiéramos mirarlo con la alineación oficial."),
    (last("publicado", lineups=True), True, WAITS),
    (last("confirmado", "alineacion", lineups=True, new=STARTS), False, "Confirmado con la alineación oficial: Mario Soto (Braga) es titular."),
    (last("confirmado", "noticia"), False, "Confirmado tras una novedad sobre quién juega. Falta la alineación oficial: cuando salga, lo volvemos a mirar."),
    (last("confirmado", "cuota"), True, "Confirmado: vuelve a pagar lo justo, 1,86. El partido empezó antes de que pudiéramos mirarlo con la alineación oficial."),
    (last("retirado", "cuota", odds=None), False, "Retirado: la cuota ya no paga lo justo.")])
def test_the_last_sentence_says_how_the_pick_stands(step: dict[str, Any], started: bool, es: str) -> None:
    kept = kept_of(with_("away", DOUBT))
    before = copy.deepcopy(kept)
    told = idea_board.text(kept, step, started=started)
    assert told[-1]["role"] == "depends" and told[-1]["es"] == es and told[:-1] == kept["text"][:-1]
    assert kept == before, "what is kept does not change"


def test_once_looked_at_with_the_line_ups_nothing_is_told_as_unknown_that_is_known() -> None:
    kept = kept_of(with_("away", DOUBT))
    by_key = {a["key"]: a["es"] for a in kept["answers"]}
    assert by_key["unknown"] == ["Las alineaciones oficiales y noticias de los dos equipos."] and "Que falte Ricardo Horta en Braga: lleva 6 goles en sus últimos 10 partidos." in by_key["changes"]
    assert "Mario Soto, titular de Braga, está en duda." in by_key["risk"]
    now_ = answers.with_the_lineups(kept)
    told = {a["key"]: a["es"] for a in now_["answers"]}
    assert told["unknown"] == ["Noticias de los dos equipos."] and told["changes"] == [by_key["changes"][-1]] and told["changes"][0].startswith("Que la cuota baje de")
    assert told["risk"] == by_key["risk"][:-1] and [n["code"] for n in now_["notes"]] == [n["code"] for n in kept["notes"] if n["code"] != "doubt"]
    assert {k: v for k, v in told.items() if k not in ("unknown", "changes", "risk")} == {k: v for k, v in by_key.items() if k not in ("unknown", "changes", "risk")}
    assert answers.with_the_lineups(now_) == now_, "told twice it is the same"


@pytest.mark.parametrize(("page", "fails"), [(0.55, 5), (0.62, 4), (0.65, 4), (0.951, 1), (0.999, 1), (0.02, 9)])
def test_how_often_one_like_it_fails_is_counted_as_the_page_counts_it(page: float, fails: int) -> None:
    assert answers.fails_in_ten(page) == fails, "``failsInTen`` of the web: half up, never none and never all ten"


def test_the_risk_begins_with_how_often_one_like_it_fails() -> None:
    kept = kept_of(better_away)
    risk = next(a for a in kept["answers"] if a["key"] == "risk")
    assert risk["es"][0] == "Un pick así falla unas 5 de cada 10 veces." and risk["en"][0] == "A pick like this fails about 5 in 10 times." and answers.unbacked(kept) == []


def test_one_kept_to_be_studied_says_so_and_waits_for_nothing() -> None:
    sheet = sheet_of(better_away)
    c = next(c for c in choose.decide(reasons.readings(sheet), sheet, board_of(*result(0.42, 0.30, 0.28, odds=(2.3, 3.3, 3.75))), at=sheet.at) if c.outcome != "sin_pick")
    kept = answers.content(c, sheet)
    assert c.outcome == "estudio" and kept["text"][-1]["es"] == "Paga más de 3,00: queda en estudio, para medirlo, y no sale como pick."
    assert not answers.unbacked(kept) and 4 <= len(kept["text"]) <= 6
    assert kept["idea"]["es"].startswith("el partido favorece a ") and "superior" not in " ".join(s["es"] for s in kept["text"]), "28 % of a side is not called the better one (IA-658)"


# ── «¿Por qué este pick?», in the shape the page draws ───────────────────────

def row(kept: dict[str, Any], step: dict[str, Any], **more: Any) -> dict[str, Any]:
    names = {"m_home_id": 11, "m_home_name": HOME, "m_home_logo": None, "m_away_id": 22, "m_away_name": AWAY, "m_away_logo": None, "m_competition_id": 3,
             "m_competition_name": "Primeira Liga", "m_competition_country": "Portugal", "m_competition_logo": None, "m_competition_flag": None, "m_score_home": None,
             "m_score_away": None, "m_status_short": "NS", "m_status_group": "scheduled", "m_fixture_id": 4242, "m_kickoff_at": KICKOFF}
    return {"pick_id": idea_board.FIRST_ID + 7, "fixture_id": 4242, "rule": cat.VERSION, "idea": AWAY_IDEA, "market_key": "1X2", "selection": "Away", "line": Decimal(0), "known_at": AT,
            "odds": Decimal("1.86"), "min_odds": Decimal("1.82"), "bookmaker": "Bet365", "p_page": Decimal("0.55"), "p_houses": Decimal("0.55"), "content": kept, "step": step,
            "home_is_national": False, "looked": True, "now_page": Decimal("0.56"), "now_houses": Decimal("0.54"), "now_odds": Decimal("1.90"), "now_bookmaker": "Bwin",
            "now_price_at": AT + timedelta(hours=1), **names} | more


def explained(monkeypatch: pytest.MonkeyPatch, given: dict[str, Any] | None, moment: datetime = AT + timedelta(hours=2)) -> Any:
    monkeypatch.setattr(idea_board, "fetch_one", lambda conn, sql, params: given)
    return idea_board.explanation(None, idea_board.FIRST_ID + 7, moment=moment)  # type: ignore[arg-type]


def test_why_this_pick_is_answered_with_its_own_justification(monkeypatch: pytest.MonkeyPatch) -> None:
    kept = kept_of(with_("away", DOUBT))
    e = explained(monkeypatch, row(kept, last("publicado"))).data
    assert e.narrative.level == "basic", "the code writes it, no model: the page does not say «Escrito con IA»"
    for_, risks = e.narrative.es
    assert (for_.key, risks.key) == ("away", "risks") and [s.key for s in e.narrative.en] == ["away", "risks"]
    assert [s.text for s in for_.sentences] == [s["es"] for s in kept["text"] if s["role"] in ("idea", "reason")]
    told = [s.text for s in risks.sentences]
    assert told[-1] == WAITS and [a["es"] for a in kept["against"]] == told[:len(kept["against"])] and "Mario Soto, titular de Braga, está en duda." not in told
    m = e.market
    assert (m.p_model, m.p_market, m.published_odds, m.odds_now, m.bookmaker_now, m.value_now, m.p_low, m.p_high) == (
        Decimal("0.56"), Decimal("0.54"), Decimal("1.86"), Decimal("1.90"), "Bwin", True, None, None)
    assert (e.user_status, e.status_reason, e.started, e.market_key, e.version, e.context, e.risks, e.day) == ("EVALUATION", "evaluation", False, "1X2", "ideas-v2", [], [], None)


def test_after_the_line_ups_and_after_the_kick_off_it_is_told_as_it_stands(monkeypatch: pytest.MonkeyPatch) -> None:
    kept = kept_of(with_("away", DOUBT))
    e = explained(monkeypatch, row(kept, last("confirmado", "alineacion", lineups=True, new=STARTS)), KICKOFF + timedelta(minutes=5)).data
    assert [s.text for s in e.narrative.es[1].sentences][-1] == "Confirmado con la alineación oficial: Mario Soto (Braga) es titular."
    assert not any("duda" in s.text for section in e.narrative.es for s in section.sentences)
    assert (e.started, e.market.p_model, e.market.p_market, e.market.odds_now, e.market.value_now) == (True, Decimal("0.55"), Decimal("0.55"), None, None), "as it was taken"


def test_a_price_under_the_least_is_said_and_one_nobody_gives_too(monkeypatch: pytest.MonkeyPatch) -> None:
    kept = kept_of(better_away)
    assert explained(monkeypatch, row(kept, last("publicado"), now_odds=Decimal("1.80"))).data.market.value_now is False
    gone = explained(monkeypatch, row(kept, last("publicado"), now_odds=None, now_page=None, now_houses=None, now_bookmaker=None, now_price_at=None)).data.market
    assert (gone.p_model, gone.odds_now, gone.value_now) == (Decimal("0.55"), None, False)
    assert explained(monkeypatch, None) is None, "one that no longer stands"


def test_an_idea_about_the_two_sides_is_told_of_the_two(monkeypatch: pytest.MonkeyPatch) -> None:
    sheet = sheet_of(open_match)
    c = next(c for c in choose.decide(reasons.readings(sheet), sheet, board_of(*goals(0.61, odds=(1.70, 2.2))), at=sheet.at) if c.outcome == "pick")
    kept = json.loads(json.dumps(answers.content(c, sheet)))
    e = explained(monkeypatch, row(kept, last("publicado"), idea="abierto", market_key="OU", selection="Over", line=Decimal("2.5"))).data
    assert c.idea.name == "abierto" and e.narrative.es[0].key == "h2h" and e.selection == "Over"
