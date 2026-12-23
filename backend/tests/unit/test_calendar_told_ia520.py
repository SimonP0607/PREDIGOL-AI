"""IA-520: WHAT EACH SIDE'S CALENDAR SAYS OF THE MATCH, WRITTEN BY THE CODE. The story keeps as facts the rest of the two sides, a side's
matches of the week, its run of matches at home or away and its next match in another competition (``story.calendar_facts``: from the
packet's ``schedule`` and ``calendar_notes``, only of a calendar that is whole), and the code writes them after the table
(``job.calendar_told``), three at most. Facts - days and matches -, never what they would do to a side. Pure: no database, no model.

Since IA-521 a chronicle with a paragraph for each side writes what is of one side in that side's paragraph
(``tests/unit/test_side_told_ia521.py``); what is shown here is the lead of a chronicle without them, and the facts themselves."""

from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from fbi.ai import packet, views
from fbi.api.services import reading, story
from fbi.competitions import team_calendar as tc
from fbi.narrative import job as un

from .test_user_narrative import BY_MODEL, inp

HOME, AWAY = "Blackpool", "Huddersfield"


def side(rest: float | None = 7.0, week: int = 1, fortnight: int = 2) -> dict[str, Any]:
    return {"rest_days": rest, "matches_last_7d": week, "matches_last_14d": fortnight}


def note(*, whole: bool = True, before: int = 0, bounded: bool = True, at_home: bool, ahead: dict[str, Any] | None = None) -> dict[str, Any]:
    return {"whole": whole, "run": {"home": at_home, "before": before, "bounded": bounded}, "next": ahead}


def nxt(days: float = 3.0, competition: str = "UEFA Champions League", *, home: bool = False, opponent: str | None = "Liverpool",
        other: bool = True) -> dict[str, Any]:
    return {"days": days, "competition": competition, "type": "continental", "home": home, "opponent": opponent, "other": other}


def content(home: dict[str, Any] | None = None, away: dict[str, Any] | None = None, *, flags: list[str] | None = None,
            whole: tuple[bool, bool] = (True, True), notes: dict[str, Any] | None = None) -> dict[str, Any]:
    scope = {"complete": all(whole), "home": {"complete": whole[0]}, "away": {"complete": whole[1]}}
    out: dict[str, Any] = {"fixture": {"home": {"name": HOME}, "away": {"name": AWAY}},
                           "schedule": {"home": home or side(), "away": away or side(), "calendar": scope, "flags": flags or []}}
    out["calendar_notes"] = {"version": packet.CALENDAR_NOTES, "home": note(at_home=True), "away": note(at_home=False), **(notes or {})}
    return out


def facts(c: dict[str, Any]) -> list[tuple[str, str, dict[str, Any]]]:
    out = story.calendar_facts(c)
    assert all(f.code in story.CALENDAR_CODES and f.section == f.params["side"] for f in out)
    return [(f.code, f.ref, {k: v for k, v in f.params.items() if k not in ("side", "team")}) for f in out]


def told(c: dict[str, Any], lang: str = "es", **changes: Any) -> list[str]:
    out = un.calendar_told(inp(home=HOME, away=AWAY, facts=tuple(story.calendar_facts(c)), **changes))
    assert len(out["es"]) == len(out["en"]) and all(x["by"] == un.BY_CODE for x in out["es"] + out["en"])
    assert [x["refs"] for x in out["es"]] == [x["refs"] for x in out["en"]]
    return [x["text"] for x in out[lang]]


# ── the rest of the two sides ────────────────────────────────────────────────────────────────────

def test_the_rest_is_told_when_the_packet_flags_it_and_a_side_has_four_days_or_fewer() -> None:
    c = content(side(3.8, 2, 3), side(7.1, 0, 2), flags=["home_rest_disadvantage"])
    assert facts(c)[0] == (story.CALENDAR_REST_CODE, "P:schedule.home.rest_days", {"rival": AWAY, "days": 4, "rival_days": 7})
    assert told(c)[0] == f"{HOME} llega con 4 días de descanso y {AWAY}, con 7."
    assert told(c, "en")[0] == f"{HOME} come into the match on 4 days' rest and {AWAY} on 7."
    swapped = content(side(8.0), side(3.9), flags=["away_rest_disadvantage"])  # the side with less rest first, whichever it is
    assert told(swapped) == [f"{AWAY} llega con 4 días de descanso y {HOME}, con 8."]
    short = content(side(2.9), side(3.9), flags=["home_short_rest"])  # less than three days: flagged with no gap of three
    assert told(short) == [f"{HOME} llega con 3 días de descanso y {AWAY}, con 4."]
    both = content(side(2.6), side(2.9), flags=["home_short_rest", "away_short_rest"])
    assert told(both) == ["Los dos equipos llegan con 3 días de descanso."]
    assert told(both, "en") == ["Both sides come into the match on 3 days' rest."]
    one = content(side(1.2), side(4.4), flags=["home_short_rest", "home_rest_disadvantage"])
    assert told(one) == [f"{HOME} llega con 1 día de descanso y {AWAY}, con 4."]
    assert told(one, "en") == [f"{HOME} come into the match on 1 day's rest and {AWAY} on 4."]
    # IA-536: over two weeks since a side's last match, the sentence says what PrediGol has of its calendar and does not call it rest
    long = content(side(3.8, 2, 3), side(32.0), flags=["home_rest_disadvantage"])
    assert told(long)[0] == f"{HOME} llega con 4 días de descanso; el último partido de {AWAY} que PrediGol tiene es de hace 32 días."
    assert told(long, "en")[0] == f"{HOME} come into the match on 4 days' rest; the last match of {AWAY} that PrediGol has was 32 days ago."
    edge = content(side(3.8, 2, 3), side(14.2), flags=["home_rest_disadvantage"])
    assert told(edge)[0] == f"{HOME} llega con 4 días de descanso y {AWAY}, con 14." and un.LONG_REST == 14
    assert "de descanso y" not in told(content(side(3.8, 2, 3), side(15.0), flags=["home_rest_disadvantage"]))[0]
    none = content(side(0.4), side(4.4), flags=["home_short_rest", "home_rest_disadvantage"])
    assert facts(none) != [] and told(none) == [], "less than half a day after its last match: a calendar that does not read as one"


def test_a_week_of_rest_against_ten_days_is_no_news() -> None:
    assert story.REST_TOLD_BELOW == 4.5
    assert facts(content(side(7.0), side(10.2), flags=["home_rest_disadvantage"])) == [], "flagged, and both are rested"
    assert facts(content(side(4.5), side(8.0), flags=["home_rest_disadvantage"])) == [], "four days and a half are five"
    assert facts(content(side(4.4), side(8.0), flags=["home_rest_disadvantage"])) != []
    assert facts(content(side(3.8), side(5.0))) == [], "no flag of the packet: nothing is told"


def test_the_rest_needs_both_calendars_whole_and_both_figures() -> None:
    flags = ["home_short_rest"]
    assert facts(content(side(2.0), side(6.0), flags=flags, whole=(True, False))) == [], "the other side's rest is only a bound"
    assert facts(content(side(2.0), side(6.0), flags=flags, whole=(False, True))) == []
    assert facts(content(side(2.0), side(None), flags=flags)) == [], "a side with no match before in the calendar"
    c = content(side(2.0), side(6.0), flags=flags)
    c["schedule"]["calendar"]["complete"] = False
    assert facts(c) == [], "the block itself says it is not whole"


# ── the matches of the week ───────────────────────────────────────────────────────────────────────

def test_the_third_match_in_a_week_and_the_fifth_in_two() -> None:
    c = content(side(3.8, 2, 3))
    assert facts(c) == [(story.CALENDAR_BUSY_CODE, "P:schedule.home.matches_last_7d", {"nth": 3, "days": 7})]
    assert told(c) == [f"Es el tercer partido de {HOME} en una semana."]
    assert told(c, "en") == [f"It is the third match in a week for {HOME}."]
    long = content(away=side(4.1, 1, 4))
    assert facts(long) == [(story.CALENDAR_BUSY_CODE, "P:schedule.away.matches_last_14d", {"nth": 5, "days": 14})]
    assert told(long) == [f"Es el quinto partido de {AWAY} en dos semanas."]
    assert told(long, "en") == [f"It is the fifth match in two weeks for {AWAY}."]
    assert told(content(side(3.0, 3, 5))) == [f"Es el cuarto partido de {HOME} en una semana."], "the week first: it says more"
    assert facts(content(side(3.0, 1, 3))) == []
    assert facts(content(side(3.0, 2, 3), whole=(False, True))) == [], "a calendar that is not whole counts at least that many"
    assert facts(content(side(1.0, 7, 9))) == [], "more than the sentences have a word for: a calendar that does not read as one"


def test_two_sides_on_the_same_count_share_the_sentence() -> None:
    c = content(side(3.8, 2, 3), side(3.9, 2, 4))
    assert [f[0] for f in facts(c)] == [story.CALENDAR_BUSY_CODE] * 2
    assert told(c) == ["Es el tercer partido de los dos equipos en una semana."]
    assert told(c, "en") == ["It is the third match in a week for both sides."]
    out = un.calendar_told(inp(home=HOME, away=AWAY, facts=tuple(story.calendar_facts(c))))
    assert out["es"][0]["refs"] == ["P:schedule.home.matches_last_7d", "P:schedule.away.matches_last_7d"]
    other = content(side(3.8, 2, 3), side(3.9, 3, 4))
    assert told(other) == [f"Es el tercer partido de {HOME} en una semana.", f"Es el cuarto partido de {AWAY} en una semana."]


# ── the run at home or away ───────────────────────────────────────────────────────────────────────

def test_the_third_match_in_a_row_as_the_home_or_the_away_side() -> None:
    c = content(notes={"away": note(before=2, at_home=False)})
    assert facts(c) == [(story.CALENDAR_RUN_CODE, "P:calendar_notes.away.run", {"nth": 3, "home": False})]
    assert told(c) == [f"Es el tercer partido seguido de {AWAY} como visitante."]
    assert told(c, "en") == [f"It is the third match in a row as the away side for {AWAY}."]
    home = content(notes={"home": note(before=3, at_home=True)})
    assert told(home) == [f"Es el cuarto partido seguido de {HOME} como local."]
    assert told(home, "en") == [f"It is the fourth match in a row as the home side for {HOME}."]
    assert facts(content(notes={"away": note(before=1, at_home=False)})) == [], "two in a row are no run"
    assert facts(content(notes={"away": note(before=2, at_home=False, bounded=False)})) == [], "the calendar read ends inside the run"
    assert facts(content(notes={"away": note(before=2, at_home=False, whole=False)})) == []
    assert facts(content(notes={"away": note(before=2, at_home=False)}, whole=(True, False))) == []
    assert facts(content(notes={"away": note(before=2, at_home=True)})) == [], "a run on the other side of the fixture list"
    assert facts(content(notes={"home": note(before=7, at_home=True)})) == [], "no word for the eighth"


def test_the_two_runs_of_a_match_share_the_sentence() -> None:
    c = content(notes={"home": note(before=2, at_home=True), "away": note(before=2, at_home=False)})
    assert told(c) == [f"Es el tercer partido seguido de {HOME} como local y de {AWAY} como visitante."]
    assert told(c, "en") == [f"It is the third match in a row as the home side for {HOME} and as the away side for {AWAY}."]
    other = content(notes={"home": note(before=2, at_home=True), "away": note(before=3, at_home=False)})
    assert told(other) == [f"Es el tercer partido seguido de {HOME} como local y el cuarto de {AWAY} como visitante."]
    assert told(other, "en") == [f"It is the third match in a row as the home side for {HOME} and the fourth as the away side for {AWAY}."]
    # Club Querétaro - Atlante, 23-dic-2026: «el tercer de Atlante» is no Spanish - «tercer» is the form before its noun only
    third = content(notes={"home": note(before=4, at_home=True), "away": note(before=2, at_home=False)})
    assert told(third) == [f"Es el quinto partido seguido de {HOME} como local y el tercero de {AWAY} como visitante."]
    assert told(third, "en") == [f"It is the fifth match in a row as the home side for {HOME} and the third as the away side for {AWAY}."]


# ── the next match ────────────────────────────────────────────────────────────────────────────

def test_the_next_match_in_another_competition_within_four_days() -> None:
    c = content(notes={"home": note(at_home=True, ahead=nxt(3.0))})
    assert facts(c) == [(story.CALENDAR_NEXT_CODE, "P:calendar_notes.home.next",
                         {"days": 3, "competition": "UEFA Champions League", "home": False, "opponent": "Liverpool", "round": None,
                          "league": None, "season": None, "type": "continental"})]
    assert told(c) == [f"{HOME} vuelve a jugar 3 días después, como visitante ante Liverpool (UEFA Champions League)."]
    assert told(c, "en") == [f"{HOME} play again 3 days later, away to Liverpool (UEFA Champions League)."]
    at_home = content(notes={"away": note(at_home=False, ahead=nxt(3.6, "FA Cup", home=True, opponent="Leeds"))})
    assert told(at_home) == [f"{AWAY} vuelve a jugar 4 días después, como local ante Leeds (FA Cup)."]
    assert told(at_home, "en") == [f"{AWAY} play again 4 days later, at home to Leeds (FA Cup)."]
    unnamed = content(notes={"home": note(at_home=True, ahead=nxt(1.2, opponent=None))})
    assert told(unnamed) == [f"{HOME} vuelve a jugar 1 día después (UEFA Champions League)."]
    assert told(unnamed, "en") == [f"{HOME} play again 1 day later (UEFA Champions League)."]


@pytest.mark.parametrize(("ahead", "why"), [
    (nxt(4.1), "more than four days after"),
    (nxt(3.0, other=False), "the same competition: it is the week's matches that tell a crowded league"),
    (nxt(0.3), "less than a day after: a calendar that does not read as one"),
    (nxt(3.0, competition=" "), "a competition with no name"),
    (None, "no match within the week"),
])
def test_what_is_no_next_match_to_tell(ahead: dict[str, Any] | None, why: str) -> None:
    assert facts(content(notes={"home": note(at_home=True, ahead=ahead)})) == [], why


def test_the_next_match_needs_a_whole_calendar() -> None:
    assert facts(content(notes={"home": note(at_home=True, ahead=nxt(), whole=False)})) == []
    assert facts(content(notes={"home": note(at_home=True, ahead=nxt())}, whole=(False, True))) == []
    assert facts({k: v for k, v in content().items() if k != "calendar_notes"}) == [], "a packet of before has no such block"


# ── together ────────────────────────────────────────────────────────────────────────────────

def test_three_sentences_at_most_and_what_is_kept_first() -> None:
    assert un.CALENDAR_CAP == 3
    c = content(side(3.8, 2, 3), side(7.1, 2, 2), flags=["home_rest_disadvantage"],
                notes={"home": note(before=2, at_home=True, ahead=nxt(3.0)),
                       "away": note(before=3, at_home=False, ahead=nxt(4.0, "FA Cup", home=True, opponent="Leeds"))})
    assert [f[0] for f in facts(c)] == [story.CALENDAR_REST_CODE, story.CALENDAR_BUSY_CODE, story.CALENDAR_BUSY_CODE,
                                        story.CALENDAR_RUN_CODE, story.CALENDAR_RUN_CODE, story.CALENDAR_NEXT_CODE,
                                        story.CALENDAR_NEXT_CODE], "every fact, in the order they are told"
    assert told(c) == [f"{HOME} llega con 4 días de descanso y {AWAY}, con 7.",
                       f"{HOME} vuelve a jugar 3 días después, como visitante ante Liverpool (UEFA Champions League).",
                       f"{AWAY} vuelve a jugar 4 días después, como local ante Leeds (FA Cup)."], "the next matches and the rest are kept"
    fewer = content(side(3.8, 2, 3), side(7.1, 0, 2), flags=["home_rest_disadvantage"],
                    notes={"home": note(before=2, at_home=True), "away": note(before=2, at_home=False, ahead=nxt(2.0))})
    assert told(fewer) == [f"{HOME} llega con 4 días de descanso y {AWAY}, con 7.", f"Es el tercer partido de {HOME} en una semana.",
                           f"{AWAY} vuelve a jugar 2 días después, como visitante ante Liverpool (UEFA Champions League)."], \
        "the runs go first when there is no room"


def test_they_are_facts_only_the_code_tells_and_the_lead_carries_them_after_the_table() -> None:
    assert set(story.CALENDAR_CODES) <= story.CODE_ONLY and set(story.CALENDAR_CODES) <= un.NOT_SENT
    assert set(un._CALENDAR_KEPT) == {*story.CALENDAR_CODES, story.FORMATION_CODE}
    assert "calendar_notes" in views.CODE_BLOCKS and "calendar_notes" in reading.PACKET_BLOCKS
    assert "calendar_notes" not in views.model_view({"calendar_notes": {}, "schedule": {}})
    c = content(side(3.8, 2, 3), side(7.1, 0, 2), flags=["home_rest_disadvantage"])
    whole = story.story_facts(c, [], [])
    assert [f.code for f in whole.facts if f.code in story.CALENDAR_CODES] == [story.CALENDAR_REST_CODE, story.CALENDAR_BUSY_CODE]
    assert whole.unranked == story.story_facts(content(), [], []).unranked, "the story a model is sent is the same with them and without"
    assert whole.hash != story.story_facts(content(), [], []).hash
    lines = [x["text"] for x in un.code_told(inp(home=HOME, away=AWAY, facts=whole.facts))["es"]]
    assert lines == [f"{HOME} llega con 4 días de descanso y {AWAY}, con 7.", f"Es el tercer partido de {HOME} en una semana."]
    assert told(c, version=BY_MODEL) == [], "a version whose model tells the table writes nothing"


def test_every_sentence_is_free_of_the_words_no_chronicle_may_say_and_says_the_same_numbers_in_both_languages() -> None:
    cases = [content(side(r, w, f), side(o, 1, 2), flags=["home_short_rest"],
                     notes={"home": note(before=b, at_home=True, ahead=nxt(d, opponent=opp)),
                            "away": note(before=b + 1, at_home=False, ahead=nxt(d, "Copa del Rey", home=True))})
             for r, o in ((0.4, 3.0), (1.0, 1.0), (2.9, 8.0), (4.4, 31.9)) for w, f in ((2, 3), (3, 5), (1, 4), (0, 0))
             for b in (0, 2, 5) for d in (1.0, 2.5, 4.0) for opp in ("Liverpool", None)]
    seen = 0
    for c in cases:
        found = tuple(story.calendar_facts(c))
        for cap in (3, 99):
            out = un.calendar_told(inp(home=HOME, away=AWAY, facts=found[:cap]))
            for es, en in zip(out["es"], out["en"], strict=True):
                seen += 1
                for lang, text in (("es", es["text"]), ("en", en["text"])):
                    assert un.FORBIDDEN[lang].search(un.fold(text)) is None, text
                    assert text.endswith(".") and "  " not in text and "None" not in text, text
                assert sorted(re.findall(r"\d+", es["text"])) == sorted(re.findall(r"\d+", en["text"])), (es["text"], en["text"])
    assert seen > 500


# ── the packet's block ────────────────────────────────────────────────────────────────────────

def match(days_before: float, *, home: bool, played: bool = True, competition: str = "League", league: int | None = 1,
          opponent: str | None = "Other FC") -> tc.Match:
    kickoff = datetime(2026, 12, 26, 15, tzinfo=UTC)
    return tc.Match(provider_fixture_id=int(1000 + days_before * 10), kickoff_at=kickoff - timedelta(days=days_before),
                    status_group="finished" if played else "scheduled", followed=True, home=home, opponent=opponent,
                    competition=competition, country=None, competition_type="domestic_league", season=2026, round=None,
                    goals_for=None, goals_against=None, league_id=league)


def test_the_block_counts_the_run_on_this_matchs_side_and_reads_the_next_match() -> None:
    kickoff = datetime(2026, 12, 26, 15, tzinfo=UTC)
    played = [match(3, home=False), match(7, home=False), match(10, home=True), match(14, home=False)]  # newest first
    ahead = match(-3.5, home=True, played=False, competition="FA Cup", league=45, opponent="Leeds")
    away = packet._calendar_notes(played, ahead, kickoff, at_home=False, whole=True, league=1, competition="League")
    assert away == {"whole": True, "run": {"home": False, "before": 2, "bounded": True},
                    "next": {"days": 3.5, "competition": "FA Cup", "type": "domestic_league", "home": True, "opponent": "Leeds",
                             "other": True, "round": None, "league": 45, "season": 2026}}
    home = packet._calendar_notes(played, None, kickoff, at_home=True, whole=False, league=1, competition="League")
    assert home == {"whole": False, "run": {"home": True, "before": 0, "bounded": True}, "next": None}
    every = packet._calendar_notes(played[:2], None, kickoff, at_home=False, whole=True, league=1, competition="League")
    assert every["run"] == {"home": False, "before": 2, "bounded": False}, "every match read was away: the run may be longer"
    assert packet._calendar_notes([], None, kickoff, at_home=True, whole=True, league=1, competition="League")["run"] == {
        "home": True, "before": 0, "bounded": False}
    same = match(-3, home=True, played=False)
    assert packet._calendar_notes(played, same, kickoff, at_home=False, whole=True, league=1, competition="League")["next"]["other"] is False
    # with no provider id on one side, the competition's name decides
    unnamed = match(-3, home=True, played=False, competition="Copa", league=None)
    assert packet._calendar_notes(played, unnamed, kickoff, at_home=False, whole=True, league=1, competition="League")["next"]["other"] is True
    assert packet._calendar_notes(played, unnamed, kickoff, at_home=False, whole=True, league=None, competition="Copa")["next"]["other"] is False
