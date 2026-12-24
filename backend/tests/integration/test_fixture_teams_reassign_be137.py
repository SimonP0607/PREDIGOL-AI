"""BE-137: a match the provider filed under the wrong teams, or in the wrong order, is pointed at the two that played it.

``scripts.reassign_fixture_teams`` moves one match with one audit row, and only when the men of its lists say so; the sync keeps the teams while the
payload repeats the pair the match was moved away from; and what arrives later of that match is still filed by the teams the provider names."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from typing import Any

import psycopg
import pytest
from scripts import reassign_fixture_teams as tool

from fbi.ingestion import match_teams, period_stats
from fbi.ingestion.details import _fixture_map
from fbi.ingestion.fixtures import FixtureRepository, PayloadLineage
from fbi.people import side_corrections as sc
from fbi.providers.base import FixtureRef
from fbi.truth.audit import db_fixtures
from tests.integration.test_player_history_store import World, world  # noqa: F401  (the fixture and the data)
from tests.integration.test_side_corrections import KICKOFF, MATCH, C, G, K, L, Pair, S, U, score

EVERY_LIST = {S, L, K, G, C, U}


@dataclass
class Swapped:
    """The match as it was played - ``pair.home`` 0-1 ``pair.away``, every list of it right - under the two teams in the other order."""

    pair: Pair
    fixture: int

    @property
    def db(self) -> Any:
        return self.pair.world.db

    @property
    def right(self) -> match_teams.Pair:
        return self.pair.home, self.pair.away

    @property
    def wrong(self) -> match_teams.Pair:
        return self.pair.away, self.pair.home

    @property
    def number(self) -> int:
        return int(self.pair.world.one("SELECT provider_fixture_id FROM core.fixtures WHERE id = %s", self.fixture))

    def teams(self, fixture: int | None = None) -> match_teams.Pair:
        home, away = self.db.execute("SELECT home_team_id, away_team_id FROM core.fixtures WHERE id = %s", (fixture or self.fixture,)).fetchone()
        return int(home), int(away)

    def repairs(self) -> list[tuple[Any, ...]]:
        return self.db.execute("SELECT rule, field, provider_ref, before_value, after_value, reason FROM audit.data_repairs WHERE entity = 'core.fixtures' AND entity_id = %s "
                               "ORDER BY id", (self.fixture,)).fetchall()

    def ask(self, pair: match_teams.Pair, *, fixture: int | None = None, apply: bool = True) -> tool.Plan:
        return tool.reassign(self.db, fixture or self.fixture, *pair, reason="the provider changed their order", source="https://example.org/match", apply=apply)

    def sync(self, pair: match_teams.Pair, hours: int, *, day: int = MATCH) -> tuple[int, int, int]:
        """A refresh that names those two teams, home first; (inserted, updated, unchanged)."""
        its = self.pair.world
        league, season = self.db.execute("SELECT c.provider_league_id, s.season FROM core.competition_seasons s JOIN core.competitions c ON c.id = s.competition_id WHERE s.id = %s",
                                         (its.club_season,)).fetchone()
        ref = FixtureRef(provider_fixture_id=self.number, provider_league_id=league, season=season, kickoff_at=KICKOFF + timedelta(days=day - MATCH), status_short="FT",
                         provider_home_team_id=its.provider(pair[0]), provider_away_team_id=its.provider(pair[1]))
        repo = FixtureRepository(self.db)
        done = repo.upsert_fixtures([ref], {(league, season): its.club_season}, {its.provider(t): t for t in pair},
                                    lineage=PayloadLineage(its.seed.payload_hash, KICKOFF + timedelta(hours=hours)))
        return (*done, repo.unchanged)


@pytest.fixture()
def swapped(world: World, monkeypatch: pytest.MonkeyPatch) -> Swapped:  # noqa: F811
    pair = Pair(world)
    pair.others(5, 10)
    pair.learn()
    fid = pair.play(pair.away, pair.home, MATCH, turned=EVERY_LIST, without={G})
    pair.event(fid, 70, "away", pair.men[pair.away][3])
    score(pair, fid, 0, 1)
    world.db.execute("UPDATE core.fixtures SET status_short = 'FT' WHERE id = %s", (fid,))
    # The tool ends its own transaction; the test's is undone whole.
    monkeypatch.setattr(world.db, "commit", lambda: None)
    monkeypatch.setattr(world.db, "rollback", lambda: None)
    return Swapped(pair, fid)


def test_it_is_one_of_the_matches_the_rule_of_the_sides_leaves_for_a_person(swapped: Swapped) -> None:
    assert sc.refresh(swapped.db, fixtures=[swapped.fixture], apply=False).against_the_score == [swapped.fixture]


def test_a_dry_run_says_what_it_would_do_and_writes_nothing(swapped: Swapped) -> None:
    plan = swapped.ask(swapped.right, apply=False)
    assert (plan.refused, plan.done, plan.written, plan.agree, plan.men) == ([], False, False, 24, 24), "the men of the two sheets, with their substitute"
    assert (plan.line(plan.now), plan.line(plan.asked)) == ("Away Club 0-1 Home Club", "Home Club 0-1 Away Club")
    assert swapped.teams() == swapped.wrong and swapped.repairs() == []


def test_the_match_gets_the_teams_that_played_it_with_one_audit_row(swapped: Swapped) -> None:
    before = swapped.db.execute("SELECT updated_at FROM core.fixtures WHERE id = %s", (swapped.fixture,)).fetchone()
    assert swapped.ask(swapped.right).written and swapped.teams() == swapped.right
    row = ("fixture_teams_reassigned", "home_team_id/away_team_id", swapped.number, match_teams.written(swapped.wrong), match_teams.written(swapped.right),
           "the provider changed their order")
    assert swapped.repairs() == [row]
    assert swapped.db.execute("SELECT updated_at FROM core.fixtures WHERE id = %s", (swapped.fixture,)).fetchone() >= before
    evidence = swapped.pair.world.one("SELECT evidence FROM audit.data_repairs WHERE entity_id = %s AND entity = 'core.fixtures'", swapped.fixture)
    assert evidence.startswith("https://example.org/match; 24 of 24 men of its lists; Away Club 0-1 Home Club -> Home Club 0-1 Away Club; code ")
    again = swapped.ask(swapped.right)
    assert again.done and not again.written and swapped.repairs() == [row], "a second run finds nothing to do"
    report = sc.refresh(swapped.db, fixtures=[swapped.fixture], apply=False)
    assert (report.against_the_score, dict(report.turned)) == ([], {}), "and its lists were right all along"


def test_two_other_teams_when_its_men_are_theirs(swapped: Swapped) -> None:
    """201849: the provider said two teams, and two others had played it."""
    team = swapped.pair.world.team
    swapped.db.execute("UPDATE core.fixtures SET home_team_id = %s, away_team_id = %s WHERE id = %s", (team("Third Club", False), team("Fourth Club", False), swapped.fixture))
    plan = swapped.ask(swapped.right)
    assert plan.written and (plan.agree, plan.men) == (24, 24) and swapped.teams() == swapped.right


def test_a_list_that_did_not_keep_the_order_of_the_goals_is_no_witness(swapped: Swapped) -> None:
    """4568492, Drogheda 1-2 UCD of 7-nov-2026: the sheets and the goals under the old order, the statistics of the players under the new one."""
    pair, turn = swapped.pair, "UPDATE core.fixture_player_stats SET team_side = CASE team_side WHEN 'home' THEN 'away' ELSE 'home' END WHERE fixture_id = %s"
    swapped.db.execute(turn, (swapped.fixture,))
    plan = swapped.ask(swapped.right)
    assert plan.written and (plan.agree, plan.men) == (24, 24), "the sheets say it"
    assert {k: v[:3] for k, v in pair.found(swapped.fixture).items()} == {(swapped.fixture, S): (sc.BY_MATCHES, 22, 22)}, "and the rule of the sides turns the statistics"


def test_the_statistics_say_it_where_there_are_no_sheets(swapped: Swapped) -> None:
    swapped.db.execute("DELETE FROM core.fixture_lineup_players WHERE fixture_id = %s", (swapped.fixture,))
    plan = swapped.ask(swapped.right)
    assert plan.written and (plan.agree, plan.men) == (22, 22)


def test_the_goals_have_to_give_the_score(swapped: Swapped) -> None:
    score(swapped.pair, swapped.fixture, 1, 0)
    assert swapped.ask(swapped.right).refused == ["its goals, as they came, do not give the score: 0-1"]
    score(swapped.pair, swapped.fixture, 0, 3)
    assert swapped.ask(swapped.right).refused == ["its goals, as they came, do not give the score: 0-1"]
    pair = swapped.pair
    pair.event(swapped.fixture, 71, "away", pair.men[pair.home][5], detail="Own Goal")
    pair.event(swapped.fixture, 72, "home", pair.men[pair.home][6], detail="Missed Penalty")
    pair.event(swapped.fixture, 73, "away", pair.men[pair.home][7], detail="Own Goal")
    assert swapped.ask(swapped.right).written, "an own goal is of the team that gets it, not of its man's, and a penalty missed is not one"


def test_a_shoot_out_has_its_scorers_too(swapped: Swapped) -> None:
    """191957, Pachuca 0-0 Houston, by penalties."""
    db, pair = swapped.db, swapped.pair
    db.execute("DELETE FROM core.fixture_events WHERE fixture_id = %s AND event_type = 'Goal'", (swapped.fixture,))
    score(pair, swapped.fixture, 0, 0, pens=(2, 3))
    assert "0 of the 0" in swapped.ask(swapped.right).refused[0], "nobody scored: nothing says which order the score keeps"
    pair.event(swapped.fixture, 90, "home", pair.men[pair.home][2], detail="Penalty")
    db.execute("UPDATE core.fixture_events SET comments = 'Penalty Shootout' WHERE fixture_id = %s AND seq = 90", (swapped.fixture,))
    assert swapped.ask(swapped.right).written


def test_it_refuses_what_the_men_do_not_say(swapped: Swapped) -> None:
    pair = swapped.pair
    fine = pair.play(pair.home, pair.away, MATCH + 2)
    score(pair, fine, 1, 1)
    plan = swapped.ask(swapped.wrong, fixture=fine)
    assert plan.refused == ["the men of its lists do not say so: 0 of the 24 with another match of one of the two are on the side asked"]
    assert swapped.teams(fine) == swapped.right
    bare = pair.play(pair.away, pair.home, MATCH + 3, turned=EVERY_LIST, without={S, L})
    score(pair, bare, 1, 1)
    assert "0 of the 0" in swapped.ask(swapped.right, fixture=bare).refused[0], "nobody says anything"
    new, third = pair.world.team("New Club", False), pair.world.team("Third Club", False)
    alone = pair.play(new, third, MATCH + 4)
    score(pair, alone, 1, 1)
    assert "0 of the 0" in swapped.ask((new, pair.away), fixture=alone).refused[0], "the match does not vouch for itself"


@pytest.mark.parametrize(("men", "wrong_side", "goes"), [(5, 0, True), (4, 0, False), (10, 2, True), (10, 3, False)])
def test_five_men_and_four_in_five_of_them(swapped: Swapped, men: int, wrong_side: int, goes: bool) -> None:
    db, pair = swapped.db, swapped.pair
    db.execute("DELETE FROM core.fixture_player_stats WHERE fixture_id = %s", (swapped.fixture,))
    db.execute("DELETE FROM core.fixture_lineup_players WHERE fixture_id = %s", (swapped.fixture,))
    db.execute("DELETE FROM core.fixture_events WHERE fixture_id = %s AND event_type = 'Goal'", (swapped.fixture,))
    its = pair.men[pair.home][:men]
    pair.event(swapped.fixture, 70, "home", its[-1])
    score(pair, swapped.fixture, 1, 0)
    pair.world.lineup(swapped.fixture, "home", [(p, True) for p in its[wrong_side:]])
    pair.world.lineup(swapped.fixture, "away", [(p, True) for p in its[:wrong_side]])
    plan = swapped.ask(swapped.right)
    assert (plan.agree, plan.men, plan.written) == (men - wrong_side, men, goes)


def test_a_man_counts_with_his_nearest_other_match_against_a_third(swapped: Swapped) -> None:
    """Ten of the home side changed clubs long after; and the two had met again, a match filed as badly as this one."""
    pair = swapped.pair
    pair.play(pair.away, pair.home, MATCH + 1, turned=EVERY_LIST)
    late = pair.world.fixture(pair.away, pair.world.team("Fifth", False), MATCH + 200)
    pair.world.lineup(late, "home", [(p, True) for p in pair.men[pair.home][:10]])
    assert swapped.ask(swapped.right).agree == 24


def test_it_refuses_a_match_or_a_team_that_cannot_be(swapped: Swapped) -> None:
    pair, db = swapped.pair, swapped.db
    assert swapped.ask(swapped.right, fixture=-1).refused == ["core.fixtures -1 does not exist"]
    assert swapped.ask((pair.home, pair.home)).refused == ["--home and --away are the same team"]
    assert swapped.ask((pair.home, 987_654_321)).refused == ["core.teams 987654321 does not exist"]
    db.execute("UPDATE core.fixtures SET status_group = 'scheduled' WHERE id = %s", (swapped.fixture,))
    assert swapped.ask(swapped.right).refused == ["the match is not over (scheduled): the provider may still correct it"]
    assert swapped.teams() == swapped.wrong and swapped.repairs() == []


def test_the_sync_keeps_the_teams_until_the_provider_names_others(swapped: Swapped) -> None:
    assert swapped.sync(swapped.wrong, 1) == (0, 1, 1) and swapped.teams() == swapped.wrong, "before, the match is what the payload says"
    swapped.ask(swapped.right)
    row = swapped.repairs()
    assert swapped.sync(swapped.wrong, 2) == (0, 1, 1), "the refresh repeats the old order: nothing changes but the lineage"
    assert swapped.sync(swapped.wrong, 3, day=MATCH + 1) == (0, 1, 0), "nor when something else of the match does"
    assert swapped.teams() == swapped.right and swapped.repairs() == row, "and no row says the provider changed its sides"
    third = swapped.pair.world.team("Third Club", False)
    assert swapped.sync((third, swapped.pair.away), 5) == (0, 1, 0) and swapped.teams() == (third, swapped.pair.away), "another pair is a real change"
    assert [r[0] for r in swapped.repairs()] == ["fixture_teams_reassigned", "fixture_sides"]
    swapped.sync(swapped.wrong, 6)
    assert swapped.teams() == swapped.wrong, "and the correction was about the pair it gave, which the match no longer has"


def test_the_day_the_provider_names_them_right_the_match_is_one_more(swapped: Swapped) -> None:
    db, world_ = swapped.db, swapped.pair.world

    def named() -> tuple[int, ...]:
        return _fixture_map(db, [swapped.number])[swapped.number][1:]

    names = (world_.provider(swapped.pair.home), world_.provider(swapped.pair.away))
    swapped.ask(swapped.right)
    assert named() == names[::-1]
    for hour in (1, 2):
        assert swapped.sync(swapped.right, hour)[:2] == (0, 1) and swapped.teams() == swapped.right
        assert [r[3:] for r in swapped.repairs()][1:] == [(match_teams.written(swapped.right),) * 2 + ("the provider names the teams that played it",)], "said once"
    assert named() == names, "and its lists come under the right names"
    swapped.sync(swapped.wrong, 3)
    assert swapped.teams() == swapped.wrong, "if it changes them again, it is a change of the provider"


def test_a_match_corrected_twice_still_knows_the_pair_the_provider_gives_it(swapped: Swapped) -> None:
    db, third = swapped.db, swapped.pair.world.team("Third Club", False)
    mistaken = (third, swapped.pair.away)
    db.execute("INSERT INTO audit.data_repairs (rule, entity, entity_id, provider_ref, field, before_value, after_value, reason) VALUES (%s, 'core.fixtures', %s, %s, %s, %s, %s, 'x')",
               (match_teams.RULE, swapped.fixture, swapped.number, match_teams.FIELD, match_teams.written(swapped.wrong), match_teams.written(mistaken)))
    db.execute("UPDATE core.fixtures SET home_team_id = %s, away_team_id = %s WHERE id = %s", (*mistaken, swapped.fixture))
    assert swapped.ask(swapped.right).written
    assert [r[3:5] for r in swapped.repairs()] == [(match_teams.written(swapped.wrong), match_teams.written(mistaken)),
                                                   (match_teams.written(swapped.wrong), match_teams.written(swapped.right))]
    swapped.sync(swapped.wrong, 1)
    assert swapped.teams() == swapped.right


def test_a_correction_the_provider_left_behind_says_nothing_of_the_next_one(swapped: Swapped) -> None:
    swapped.ask(swapped.right)
    changed = (swapped.pair.world.team("Third Club", False), swapped.pair.away)
    swapped.sync(changed, 1)
    assert swapped.ask(swapped.right).written and swapped.repairs()[-1][3:5] == (match_teams.written(changed), match_teams.written(swapped.right))
    swapped.sync(changed, 2)
    assert swapped.teams() == swapped.right, "it is the pair the provider gives it now"


def test_what_arrives_later_is_filed_by_the_teams_the_provider_names(swapped: Swapped) -> None:
    """The payload's home block is the home side's, under the team the provider thinks it is."""
    db, world_ = swapped.db, swapped.pair.world
    db.execute("INSERT INTO raw.ingestion_payloads (hash, run_id, endpoint, params, fetched_at, http_status, file_path, bytes) VALUES ('be137-half', %s, %s, "
               "jsonb_build_object('half', 'true', 'fixture', %s::text), now(), 200, 'be137-half', 1)", (world_.seed.run_id, period_stats.ENDPOINT, swapped.number))

    def named() -> set[match_teams.Pair]:
        details = _fixture_map(db, [swapped.number])[swapped.number]
        halves = db.execute(period_stats.PROBE_ANSWERS_SQL, {"endpoint": period_stats.ENDPOINT, "limit": 5}).fetchall()
        audited = db_fixtures(db, [swapped.number])[swapped.number]
        assert details[0] == swapped.fixture and [h[0] for h in halves] == [swapped.fixture]
        return {details[1:], (halves[0][2], halves[0][3]), (audited["home_provider_id"], audited["away_provider_id"])}

    def numbers(pair: match_teams.Pair) -> match_teams.Pair:
        return world_.provider(pair[0]), world_.provider(pair[1])

    assert named() == {numbers(swapped.wrong)}
    swapped.ask(swapped.right)
    assert named() == {numbers(swapped.wrong)}, "its own teams changed; the names in the payload did not"
    third = world_.team("Third Club", False)
    db.execute("UPDATE core.fixtures SET home_team_id = %s WHERE id = %s", (third, swapped.fixture))
    assert named() == {numbers((third, swapped.pair.away))}, "the correction is about the pair it gave"


def test_the_matches_the_halves_are_asked_of_read_the_names_too() -> None:
    assert match_teams.AS_THE_PROVIDER_NAMES_THEM in period_stats.TARGETS_SQL


def test_the_command(swapped: Swapped, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    class Same:
        def __enter__(self) -> Any:
            return swapped.db

        def __exit__(self, *_: object) -> None:
            return None

    monkeypatch.setattr(psycopg, "connect", lambda *_a, **_k: Same())
    asked = ["--fixture", str(swapped.fixture), "--home", str(swapped.pair.home), "--away", str(swapped.pair.away), "--reason", "r", "--source", "s"]
    assert tool.main(asked) == 0 and "dry run: nothing written" in capsys.readouterr().out and swapped.teams() == swapped.wrong
    assert tool.main([*asked, "--apply"]) == 0
    out = capsys.readouterr().out
    assert "now:   Away Club 0-1 Home Club" in out and "asked: Home Club 0-1 Away Club (24 of 24 men of its lists say so)" in out and out.endswith("written\n")
    assert tool.main([*asked, "--apply"]) == 0 and "nothing to do" in capsys.readouterr().out
    assert tool.main(["--fixture", "0", *asked[2:]]) == 2 and "REFUSED core.fixtures 0 does not exist\nnothing written" in capsys.readouterr().out
