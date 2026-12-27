"""IA-554 (the owner's fifth axis, step 3; his yes of 24 Dec 2026): how sure a piece of news about who plays is, by the measured record
of its source and by the official matchday list. Held on the pure functions: the rules (``fbi.ai.evidence.classify``), the record
(``fbi.ai.source_record``) and the status kept beside the one a reader is told (``fbi.ai.news_certainty``).

The figures behind the rule (read in production on 24 Dec 2026, 14 days, 5,354 «he is out» set against the official list): a site
nobody had listed held 93.5 %, a listed outlet 93.2 %, and one listed outlet whose pages copy the injured of a live blog 52 %.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from typing import Any

import pytest

from fbi.ai import news_certainty, source_record
from fbi.ai.evidence import CLEAN_RECORD, FAILED_RECORD, WHOLE_LIST, Row, Sheet, classify

AT = datetime(2026, 12, 24, 12, 0, tzinfo=UTC)
KO = AT + timedelta(hours=20)
FIXTURE, HOME, AWAY = 1, 10, 20
BLOG, OUTLET, OTHER, LIVE, SOCIAL = "blog.example.org", "elespectador.com", "futbolred.com", "live.example.net", "x.com"


def said(i: int, domain: str, tier: str, *, player: str = "Delantero Uno", kind: str = "injury", assertion: str = "out", squad: int | None = None,
         team: int = HOME, hours_ago: float = 5, typed: bool = False, published: bool = False, origin: str = "web") -> Row:
    """A fact of the web as v1's collector stores it: no provider id, the player by the name it wrote - and, since IA-553, by the squads."""
    when = AT - timedelta(hours=hours_ago)
    attributes: dict[str, Any] = {"player_name": player, "assertion": assertion} | ({} if squad is None else {"squad_player_id": squad})
    side = "home" if team == HOME else "away"
    return Row(i, FIXTURE, team, None, player.lower(), kind, origin, tier, domain, assertion, when if published else None, when,
               f"web:{FIXTURE}:{side}:{player.lower()}:{kind}:{assertion}", "RUMOR", attributes, typed=typed)


def reported(i: int, player: int, *, kind: str = "injury", assertion: str = "out", team: int = HOME) -> Row:
    """An item of the provider's injury report: it has the provider's id of the player."""
    return Row(i, FIXTURE, team, player, f"player {player}", kind, "provider", "provider", None, assertion, None, AT - timedelta(hours=6),
               f"absence:{FIXTURE}:{player}", "PROBABLE", {"player_name": f"Player {player}", "assertion": assertion})


def decide(*rows: Row, failing: frozenset[str] | None = frozenset(), sheets: dict[int, Sheet] | None = None,
           starters: dict[int, set[int]] | None = None) -> dict[int, tuple[str, str]]:
    return dict(classify(list(rows), kickoff=KO, at=AT, lineup_starters=starters or {}, absences_checked_at=None, failing=failing, sheets=sheets))


# ── the record decides, not the list the source is in ────────────────────────────────────────────────────────────────

def test_a_site_nobody_listed_is_probable_while_its_record_has_not_failed_and_was_a_rumour_before() -> None:
    row = said(1, BLOG, "unknown")
    assert decide(row)[1] == ("PROBABLE", CLEAN_RECORD)
    assert decide(row, failing=None)[1] == ("RUMOR", "only unknown sources"), "the rules before IA-554, for whoever does not bring the record"


def test_two_papers_of_one_house_are_one_voice_for_the_reader_and_two_for_what_was_decided_before_ia595() -> None:
    one, other = said(1, OUTLET, "media"), said(2, OTHER, "media")
    house = [replace(one, publisher="una casa"), replace(other, publisher="una casa")]
    assert decide(one, other)[1] == ("CONFIRMED", "2 independent media outlets")
    assert decide(*house)[1][0] == "PROBABLE", "two papers of one group carry the same text under two names"
    assert decide(*house, failing=None)[1] == ("CONFIRMED", "2 independent media outlets"), "what a pick reads is of the seventh axis"
    assert decide(*house, replace(said(3, "tercero.example", "media"), publisher="otra casa"))[1] == ("CONFIRMED", "2 independent media outlets")


def test_a_source_whose_record_fails_is_a_rumour_whatever_its_tier() -> None:
    for tier in ("media", "journalist", "aggregator", "unknown"):
        assert decide(said(1, LIVE, tier), failing=frozenset({LIVE}))[1] == ("RUMOR", FAILED_RECORD), tier
    assert decide(said(1, LIVE, "media"), failing=None)[1] == ("PROBABLE", "one media source"), "it was PROBABLE: a listed outlet"


def test_a_listed_outlet_keeps_the_words_it_always_had() -> None:
    """Nothing changed for it, so its reason is not written again."""
    assert decide(said(1, OUTLET, "media"))[1] == decide(said(1, OUTLET, "media"), failing=None)[1] == ("PROBABLE", "one media source")


def test_one_source_that_stands_is_enough_for_the_story() -> None:
    """The same absence told by a source that fails and by one that does not: it is PROBABLE - somebody who can be believed says it."""
    out = decide(said(1, LIVE, "media"), said(2, BLOG, "unknown"), failing=frozenset({LIVE}))
    assert out[1] == out[2] == ("PROBABLE", CLEAN_RECORD)


def test_a_source_that_fails_is_not_one_of_the_two_outlets_that_confirm() -> None:
    two = (said(1, OUTLET, "media"), said(2, OTHER, "media"))
    assert decide(*two)[1] == ("CONFIRMED", "2 independent media outlets")
    out = decide(*two, failing=frozenset({OTHER}))
    assert out[1] == out[2] == ("PROBABLE", "one media source"), "one outlet that stands is one outlet"
    assert decide(*two, failing=frozenset({OUTLET, OTHER}))[1] == ("RUMOR", FAILED_RECORD)


def test_an_official_source_with_a_date_confirms_as_always() -> None:
    row = said(1, "alfafc.example", "club", published=True)
    assert decide(row, failing=frozenset({"alfafc.example"}))[1] == ("CONFIRMED", "an official source (club) with a date")


def test_a_social_post_stays_a_rumour() -> None:
    assert decide(said(1, SOCIAL, "social"))[1] == ("RUMOR", "only social sources")
    assert decide(said(1, SOCIAL, "social"), said(2, BLOG, "unknown"))[1] == ("PROBABLE", CLEAN_RECORD)


@pytest.mark.parametrize("kind", ["doubtful", "lineup", "suspension"])
def test_it_is_about_every_kind_of_news_of_who_plays(kind: str) -> None:
    assert decide(said(1, BLOG, "unknown", kind=kind, assertion="doubtful" if kind == "doubtful" else "out"))[1][0] == "PROBABLE"


@pytest.mark.parametrize("kind", ["coach", "news", "transfer"])
def test_every_other_story_keeps_the_rules_it_had(kind: str) -> None:
    """A coach, a signing, a statement: nothing measures them yet. The record on who plays says nothing of them, either way."""
    assert decide(said(1, BLOG, "unknown", kind=kind, assertion="info"))[1] == ("RUMOR", "only unknown sources")
    assert decide(said(1, LIVE, "media", kind=kind, assertion="info"), failing=frozenset({LIVE}))[1] == ("PROBABLE", "one media source")


def test_the_claims_of_research_v2_are_decided_without_it() -> None:
    assert decide(said(1, BLOG, "unknown", typed=True))[1] == ("RUMOR", "only unknown sources")


def test_the_provider_report_is_what_it_was() -> None:
    assert decide(reported(1, 9001))[1] == ("PROBABLE", "the data provider's report")


# ── the official matchday list ───────────────────────────────────────────────────────────────────────────────────────

ELEVEN = frozenset(range(100, 111))
BENCH = frozenset(range(200, 209))
WHOLE = {HOME: Sheet(ELEVEN, BENCH)}
ONLY_ELEVEN = {HOME: Sheet(ELEVEN, frozenset())}


def listed(*rows: Row, sheets: dict[int, Sheet] = WHOLE) -> dict[int, tuple[str, str]]:
    return decide(*rows, sheets=sheets, starters={team: set(sheet.starters) for team, sheet in sheets.items()})


def test_the_list_is_whole_from_eighteen_players() -> None:
    assert WHOLE_LIST == 18 and Sheet(ELEVEN, BENCH).whole and Sheet(ELEVEN, frozenset(range(200, 207))).whole
    assert not Sheet(ELEVEN, frozenset(range(200, 206))).whole and not Sheet(ELEVEN, frozenset()).whole


def test_the_absence_of_a_player_the_list_names_is_outdated_in_the_eleven_or_on_the_bench() -> None:
    out = listed(said(1, BLOG, "unknown", player="Uno", squad=100), said(2, OUTLET, "media", player="Dos", squad=200),
                 said(3, OUTLET, "media", player="Tres", squad=201, kind="doubtful", assertion="doubtful"))
    assert out[1] == ("OUTDATED", "the player is in the confirmed starting line-up")
    assert out[2] == out[3] == ("OUTDATED", news_certainty.ON_THE_BENCH)


def test_the_absence_of_a_player_a_whole_list_does_not_name_is_confirmed_whoever_said_it() -> None:
    out = listed(said(1, BLOG, "unknown", player="Uno", squad=999), said(2, LIVE, "media", player="Dos", squad=998))
    assert out[1] == out[2] == ("CONFIRMED", news_certainty.NOT_LISTED)
    assert decide(said(2, LIVE, "media", player="Dos", squad=998), failing=frozenset({LIVE}), sheets=WHOLE,
                  starters={HOME: set(ELEVEN)})[2] == ("CONFIRMED", news_certainty.NOT_LISTED), "the list is the fact, not the source"


def test_what_a_pick_reads_of_the_list_is_only_what_it_disproves() -> None:
    """The status BEFORE (``confirm_web=False``, ``fbi.ai.evidence._decide``): the absence of the web the list confirms is not made
    stronger for a pick; the one it disproves is gone for everybody, and the provider's own report is confirmed as it always was."""
    rows = (said(1, BLOG, "unknown", player="Uno", squad=999), said(2, OUTLET, "media", player="Dos", squad=200), reported(3, 9001))
    was = dict(classify(list(rows), kickoff=KO, at=AT, lineup_starters={HOME: set(ELEVEN)}, absences_checked_at=None, sheets=WHOLE,
                        confirm_web=False))
    assert was[1] == ("RUMOR", "only unknown sources") and listed(rows[0])[1] == ("CONFIRMED", news_certainty.NOT_LISTED)
    assert was[2] == ("OUTDATED", news_certainty.ON_THE_BENCH)
    assert was[3] == ("CONFIRMED", news_certainty.NOT_LISTED)


def test_the_eleven_alone_confirms_only_what_it_always_confirmed() -> None:
    """Without a bench, a player who is not in the eleven may be on it: a fact of the web waits for a whole list; the provider's own
    report keeps the rule it had."""
    out = listed(said(1, BLOG, "unknown", player="Uno", squad=999), reported(2, 9001), sheets=ONLY_ELEVEN)
    assert out[1] == ("PROBABLE", CLEAN_RECORD)
    assert out[2] == ("CONFIRMED", "absent from the confirmed starting line-up")


def test_a_player_of_the_provider_report_who_is_on_the_bench_is_not_absent() -> None:
    """Before IA-554 he was «confirmed absent» - absent from the eleven, and sitting on the bench."""
    assert listed(reported(1, 200))[1] == ("OUTDATED", news_certainty.ON_THE_BENCH)
    assert decide(reported(1, 200), failing=None, starters={HOME: set(ELEVEN)})[1] == ("CONFIRMED", "absent from the confirmed starting line-up")
    assert listed(reported(2, 9001))[2] == ("CONFIRMED", news_certainty.NOT_LISTED)


def test_news_that_a_player_is_back_is_never_outdated_by_his_name_in_the_list() -> None:
    back = said(1, OUTLET, "media", player="Uno", squad=100, kind="suspension", assertion="available")
    assert listed(back)[1] == ("PROBABLE", "one media source")


def test_a_doubt_is_not_confirmed_and_a_fact_without_its_player_is_left_alone() -> None:
    out = listed(said(1, OUTLET, "media", player="Uno", squad=999, kind="doubtful", assertion="doubtful"), said(2, OUTLET, "media", player="Dos"))
    assert out[1] == out[2] == ("PROBABLE", "one media source")


def test_the_list_of_the_other_team_says_nothing() -> None:
    assert listed(said(1, OUTLET, "media", player="Uno", squad=100, team=AWAY))[1] == ("PROBABLE", "one media source")


def test_without_the_list_a_fact_of_the_web_is_never_set_against_the_eleven() -> None:
    """The rules before IA-554 (``sheets`` left out): the player the squads told is not read."""
    row = said(1, OUTLET, "media", player="Uno", squad=100)
    assert decide(row, failing=None, starters={HOME: set(ELEVEN)})[1] == ("PROBABLE", "one media source")
    assert row.squad_id == 100 and reported(2, 9001).squad_id == 9001 and said(3, BLOG, "unknown").squad_id is None
    assert said(4, BLOG, "unknown", squad=True).squad_id is None, "a flag is not a player"


# ── the status beside the one a reader is told ───────────────────────────────────────────────────────────────────────

def test_the_status_before_is_kept_at_the_end_of_the_reason_and_read_back() -> None:
    reason = news_certainty.marked(CLEAN_RECORD, "RUMOR")
    assert reason == f"{CLEAN_RECORD} [before IA-554: RUMOR]"
    assert news_certainty.before("PROBABLE", reason) == "RUMOR"
    assert news_certainty.before("PROBABLE", "one media source") == "PROBABLE" and news_certainty.before("RUMOR", None) == "RUMOR"
    assert news_certainty.before("PROBABLE", "[before IA-554: RUMOR] and more") == "PROBABLE", "only at the end, only as it is written"
    assert news_certainty.before("PROBABLE", f"{CLEAN_RECORD} [before IA-554: SURE]") == "PROBABLE", "only a status"
    assert "status_reason" in news_certainty.before_sql("x") and "x.status)" in news_certainty.before_sql("x")


def test_a_reader_is_told_the_status_of_the_block_and_the_items_own_without_one() -> None:
    item = {"id": 7, "status": "RUMOR"}
    assert news_certainty.told(item, {"7": "PROBABLE"}) == "PROBABLE"
    assert news_certainty.told(item, {"8": "PROBABLE"}) == news_certainty.told(item, None) == news_certainty.told(item, ["7"]) == "RUMOR"
    assert news_certainty.told(item, {"7": 3}) == "RUMOR", "a block that is not one says nothing"
    assert news_certainty.TOLD_SQL.format(packet="p", item="e") == "COALESCE(p.content->'news_certainty'->(e->>'id'), e->'status')"
    assert news_certainty.TOLD_TEXT_SQL.format(packet="p", item="e") == "COALESCE(p.content->'news_certainty'->>(e->>'id'), e->>'status')"


# ── the record of a source ───────────────────────────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize(("judged", "held", "fails"), [(19, 0, False), (20, 15, True), (20, 16, False), (130, 68, True), (54, 43, True),
                                                       (54, 44, False), (0, 0, False), (1000, 799, True), (1000, 800, False)])
def test_a_source_fails_under_four_in_five_of_twenty_or_more(judged: int, held: int, fails: bool) -> None:
    """Twenty judged and under 80 % held (footmercato.net: 68 of 130; dailyil.com: 43 of 54 is 79.6 %). Fewer than twenty is no record."""
    assert source_record.fails(judged, held) is fails


CUT = datetime(2026, 12, 25, 3, 0, tzinfo=UTC)


def seed_of(*facts: tuple[datetime, str, bool]) -> source_record.Seed:
    return source_record.parse_seed(source_record.seed_document(facts, cut=CUT))


def test_the_seed_is_written_per_day_and_source_and_read_back() -> None:
    day = datetime(2026, 12, 20, 18, 0, tzinfo=UTC)
    document = source_record.seed_document([(day, LIVE, True), (day, LIVE, False), (day + timedelta(hours=2), BLOG, True),
                                            (CUT + timedelta(minutes=1), BLOG, False)], cut=CUT)
    assert document == {"version": source_record.SEED_VERSION, "record": source_record.VERSION, "cut": CUT.isoformat(),
                        "days": {"2026-12-20": {BLOG: [1, 1], LIVE: [2, 1]}}}, "a match after the cut is the facts' own"
    got = source_record.parse_seed(document)
    assert got.cut == CUT and got.days == {date(2026, 12, 20): {BLOG: (1, 1), LIVE: (2, 1)}}


@pytest.mark.parametrize("raw", [None, [], {}, {"version": "another", "cut": CUT.isoformat(), "days": {}},
                                 {"version": source_record.SEED_VERSION, "cut": "2026-12-25T03:00:00", "days": {}},
                                 {"version": source_record.SEED_VERSION, "cut": CUT.isoformat(), "days": {"2026-12-20": {LIVE: [1, 2]}}},
                                 {"version": source_record.SEED_VERSION, "cut": CUT.isoformat(), "days": {"not a day": {LIVE: [2, 1]}}},
                                 {"version": source_record.SEED_VERSION, "cut": CUT.isoformat(), "days": {"2026-12-20": {LIVE: "2/1"}}}])
def test_what_is_not_a_seed_is_no_seed(raw: Any) -> None:
    assert source_record.parse_seed(raw) == source_record.Seed()


def test_the_seed_counts_the_days_inside_the_window_and_never_a_match_not_yet_played() -> None:
    november, december = datetime(2026, 11, 24, 20, 0, tzinfo=UTC), datetime(2026, 12, 22, 20, 0, tzinfo=UTC)
    seed = seed_of((november, LIVE, False), (december, LIVE, True), (december, BLOG, True))
    assert source_record.seeded(seed, at=CUT + timedelta(hours=1)) == {LIVE: (1, 1), BLOG: (1, 1)}, "thirty days back, no more"
    assert source_record.seeded(seed, at=CUT + timedelta(days=28)) == {}, "thirty days on, no day of the seed is inside the window"
    # the record of a moment before the cut: only the days that were settled by then
    assert source_record.seeded(seed, at=datetime(2026, 12, 22, 12, 0, tzinfo=UTC)) == {LIVE: (1, 0)}, "the day of the match is not over"
    assert source_record.seeded(seed, at=datetime(2026, 12, 23, 3, 0, tzinfo=UTC)) == {LIVE: (2, 1), BLOG: (1, 1)}
    assert source_record.seeded(source_record.Seed(), at=CUT) == {}


def test_two_records_of_other_matches_add_up() -> None:
    assert source_record.merged({LIVE: (10, 4), BLOG: (3, 3)}, {LIVE: (12, 5), OUTLET: (1, 1)}) == {LIVE: (22, 9), BLOG: (3, 3), OUTLET: (1, 1)}
    assert source_record.fails(*source_record.merged({LIVE: (10, 4)}, {LIVE: (12, 5)})[LIVE]), "neither half alone was a record"


def test_the_seed_of_the_code_is_one_or_none() -> None:
    """The file is the measured one or absent: never a shape the reader cannot read (it would silently be no seed)."""
    if source_record.SEED_FILE.exists():
        got = source_record.seed()
        assert got.cut is not None and got.days, "a seed file that does not parse"
        assert all(h <= n for per in got.days.values() for n, h in per.values())


# ── the reading of a match ───────────────────────────────────────────────────────────────────────────────────────────

def test_the_reading_counts_its_rumours_as_a_reader_is_told_them() -> None:
    """The API's projection of a packet carries, beside each item's status, the one a reader is told (``told``); an item without it - a
    packet read whole, or built before IA-554 - is told its own."""
    from fbi.api.services import reading

    def rumours(evidence: list[dict[str, Any]]) -> int:
        built = reading.build({"evidence": evidence}, [], [], forecast_code=None, packet=True, pre_match=True)
        return next((int(str(f.params["count"])) for f in built.sections["risks"] if f.code == "rumours"), 0)

    assert rumours([{"status": "RUMOR", "told": "PROBABLE"}, {"status": "PROBABLE", "told": "RUMOR"}, {"status": "RUMOR"}]) == 2
    assert rumours([{"status": "RUMOR", "told": "PROBABLE"}, {"status": "RUMOR", "told": "CONFIRMED"}]) == 0
