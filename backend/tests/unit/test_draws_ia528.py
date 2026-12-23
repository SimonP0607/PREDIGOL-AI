"""IA-528 (asked by UX on 23-dic-2026 for the «Formato» tab): how the ties of each knock-out phase are paired and who is at home, as two closed codes
beside the regulation's prose. Every code was read from that prose; these tests hold what a slip would break."""

from __future__ import annotations

import re

import pytest

from fbi.competitions import rules as rl

LIB = rl.library()
PHASES = [(f.rules, t.key, p, p.knockout) for f in LIB.files if f.rules.state == "coded" for t, p in f.rules.phases()
          if p.format == "knockout" and p.knockout is not None]


def newest(league: int) -> rl.CompetitionRules:
    return max((f.rules for f in LIB.versions(league) if f.rules.state == "coded"), key=lambda r: max(r.seasons))


def codes(league: int) -> dict[str, tuple[str | None, str | None]]:
    return {p.key: (p.knockout.pairing, p.knockout.home) for _t, p in newest(league).phases() if p.knockout is not None}


def test_a_code_stands_on_the_regulations_words() -> None:
    for rules, _t, p, ko in PHASES:
        if ko.pairing is not None or ko.home is not None:
            assert ko.seeding, (rules.league_id, p.key, "a code with no text behind it")


def test_most_phases_have_them_and_what_is_not_said_stays_empty() -> None:
    with_text = [ko for _r, _t, _p, ko in PHASES if ko.seeding]
    assert len(with_text) > 380
    assert sum(ko.pairing is not None for ko in with_text) > 280 and sum(ko.home is not None for ko in with_text) > 260
    egypt = codes(895)  # «The regulation does not say who meets whom, nor who is at home first»
    assert egypt["quarter_finals"] == (None, None) and egypt["semi_finals"] == (None, None) and egypt["final"] == (None, "neutral")


def test_a_neutral_ground_is_of_a_single_match_and_no_final_is_drawn() -> None:
    for rules, _t, p, ko in PHASES:
        where = (rules.league_id, p.key)
        assert ko.home != "neutral" or ko.legs == 1, where
        if p.key in ("final", "finale", "endspiel"):
            assert ko.pairing is None, (*where, "its two clubs are the ones left")


def test_the_words_of_the_text_and_the_code_agree() -> None:
    first = re.compile(r"(?:club|the) drawn first (?:is )?at home|drawn first is at home", re.IGNORECASE)
    for rules, _t, p, ko in PHASES:
        text, where = ko.seeding or "", (rules.league_id, p.key)
        if first.search(text) and "always" not in text:  # Austria's cup: the lower level first, and only then the draw
            assert ko.home == "draw", where
        if re.search(r"\bopen draw\b|\bfree draw\b|\bunseeded draw\b", text, re.IGNORECASE):
            assert ko.pairing == "draw", where
        if re.search(r"\b1st v 8th|\b1v8\b|\b3rd v 6th and 4th v 5th", text) and "bracket" not in text and "winner of 1st" not in text.lower():
            assert ko.pairing == "by_rank", where


@pytest.mark.parametrize(("league", "phase", "pairing", "home"), [
    (143, "primera", "draw", "lower_division"), (143, "semifinales", "draw", "draw"), (143, "final", None, "neutral"),  # Copa del Rey
    (2, "knockout", "by_rank", "higher_seed"), (2, "final", None, "neutral"),  # Champions League
    (13, "round_of_16", "draw", "higher_seed"), (13, "quarter_semi", "bracket", "higher_seed"),  # Libertadores
    (239, "cuartos", "draw", "higher_seed"), (241, "fase_1b", "by_rank", "lower_division"),  # Primera A, Copa Colombia
    (45, "third_round_proper", "draw", "draw"), (45, "semi_finals", "draw", "neutral"),  # FA Cup
    (242, "semifinales", "by_rank", "higher_seed"), (253, "wild_card", "by_rank", "higher_seed"),  # Ecuador, MLS
    (61, "barrage", "by_rank", "higher_division"), (137, "ottavi", "bracket", "higher_seed"),  # Ligue 1, Coppa Italia
    (81, "round_1", "draw", "lower_division"), (81, "achtelfinale", "draw", None),  # DFB-Pokal: an amateur at home, else the draw
    (128, "eliminatorias", "by_rank", None)])  # Argentina: the final has another rule
def test_the_ones_a_reader_sees_most(league: int, phase: str, pairing: str | None, home: str | None) -> None:
    assert codes(league)[phase] == (pairing, home)


def test_an_older_text_that_does_not_say_it_has_none() -> None:
    old = next(f.rules for f in LIB.versions(61) if 2025 in f.rules.seasons)
    ko = next(p.knockout for _t, p in old.phases() if p.key == "barrage")
    assert ko is not None and (ko.pairing, ko.home) == ("by_rank", None), "the return at the Ligue 1 club is in the text of 2026/27 only"
