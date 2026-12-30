"""IA-641 on a real database: who is out by the news of the match, as the page tells it, counts for a pick as who is out by the provider's report - what he is for his side
from his season with it, once when the two name him - and the official line-up has the last word."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import pytest

from fbi.ai import evidence
from fbi.ai.evidence import EvidenceIn, store
from fbi.picks.ideas import answers, reasons
from fbi.picks.ideas import sheet as sheet_module
from tests.integration.conftest import Seed
from tests.integration.test_match_forecast import AT, KO, world  # noqa: F401  (the fixture)
from tests.integration.test_news_certainty_ia554 import OUTLET, SECOND, URL
from tests.integration.test_pick_ideas_db_ia635 import (  # noqa: F401  (match is the fixture)
    LATER,
    Match,
    lined_up,
    match,
    packet,
    private,
)

pytestmark = pytest.mark.integration

SCORER, KEEPER, RESERVE = 7, 31, 64
SAID = {OUTLET: "{} no jugará el partido por lesión.", SECOND: "El técnico contó que {} sigue lesionado y mira el partido desde la tribuna."}
"""Each in its own words: a sentence copied from one outlet to another is one source (IA-554)."""


def side(match: Match, which: str) -> tuple[int, int]:  # noqa: F811
    row = match.db.execute(f"SELECT t.id, t.provider_team_id FROM core.fixtures f JOIN core.teams t ON t.id = f.{which}_team_id WHERE f.id = %s", (match.fid,)).fetchone()
    assert row is not None
    return int(row[0]), int(row[1])


def press(match: Match, player: str, man: int | None, *, which: str = "home", kind: str = "injury", outlets: int = 2) -> None:  # noqa: F811
    """What the outlets say of a player, as the news of the match keep it; two of them confirm it."""
    team, at = side(match, which)[0], AT - timedelta(hours=3)
    for name in (OUTLET, SECOND)[:outlets]:
        store(match.db, EvidenceIn(fixture_id=match.fid, team_id=team, kind=kind, claim=SAID[name].format(player), origin="web", source_name=name, source_tier="media", retrieved_at=at,
                                   source_url=URL[name] + player.lower().replace(" ", "-"), story_key=f"web:{match.fid}:{which}:{player.lower()}:{name}:{kind}:out", assertion="out",
                                   attributes={"player_name": player} | ({} if man is None else {"squad_player_id": man})), at=at)
    evidence.refresh_statuses(match.db, match.fid, at=AT - timedelta(hours=1), kickoff=KO, lineup_starters={}, absences_checked_at=None, failing=frozenset())


def season(match: Match, seed: Seed, *players: tuple[int, str, int], which: str = "home") -> None:  # noqa: F811
    """(player, position, minutes) of a side's season, as the provider counts them."""
    league = match.db.execute("SELECT c.provider_league_id, cs.season FROM core.fixtures f JOIN core.competition_seasons cs ON cs.id = f.competition_season_id "
                              "JOIN core.competitions c ON c.id = cs.competition_id WHERE f.id = %s", (match.fid,)).fetchone()
    assert league is not None
    for man, position, minutes in players:
        match.db.execute("INSERT INTO core.player_season_stats (provider_player_id, provider_league_id, season, provider_team_id, observed_at, appearances, lineups, minutes, position, "
                         "payload_hash, normalizer_version) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'v1')",
                         (man, league[0], league[1], side(match, which)[1], AT - timedelta(days=2), minutes // 90, minutes // 90, minutes, position, seed.payload_hash))


def read(match: Match, at: Any = AT) -> sheet_module.Sheet:  # noqa: F811
    page = sheet_module.read(match.db, match.fid, at=at)
    assert page is not None
    return page


def test_a_scorer_confirmed_out_by_the_press_is_out_for_the_pick(match: Match, seed: Seed) -> None:  # noqa: F811
    season(match, seed, (SCORER, "Attacker", 860), (KEEPER, "Goalkeeper", 900), (RESERVE, "Defender", 90))
    press(match, "Bruno Miguel Fernandes", SCORER)
    page = read(match)
    (he,) = page.told
    assert (he.side, he.id, he.out, he.kind, he.mark, he.weighed) == ("home", SCORER, True, "injury", "starter", True) and he.ref.startswith("E:")
    assert [(a.player, a.mark) for a in reasons.missing(page, "home")] == [(he.player, "scorer")]
    match.run(AT)
    given = {r["idea"]: r["content"] for r in match.rows("idea_picks")}
    assert "abierto" in given and [a["code"] for a in given["abierto"]["against"]] == ["scorer_out"]
    assert all(x["id"] != SCORER for x in given["abierto"]["leans_on"]) and answers.unbacked(given["abierto"]) == []
    told = " ".join(x for a in given["abierto"]["answers"] for x in a["es"])
    assert "Que falte Bruno Fernandes" not in told and "Bruno" in " ".join(given["abierto"]["answers"][4]["es"])


def test_the_first_choice_goalkeeper_by_one_outlet_is_a_doubt_the_idea_waits_for(match: Match, seed: Seed) -> None:  # noqa: F811
    season(match, seed, (KEEPER, "Goalkeeper", 900), (RESERVE, "Goalkeeper", 90))
    press(match, "Arquero Uno", KEEPER, outlets=1)
    page = read(match)
    assert [(a.player, a.mark, a.out) for a in reasons.missing(page, "home")] == [("Arquero Uno", "keeper", False)]
    match.run(AT)
    assert {i["idea"]: i["why_not"] for r in match.rows("pick_readings") for i in r["ideas"]}["superior:home"] == "en_duda"


def test_one_who_does_not_weigh_is_told_and_gives_no_reason(match: Match, seed: Seed) -> None:  # noqa: F811
    season(match, seed, (SCORER, "Attacker", 860), (RESERVE, "Defender", 90))
    press(match, "Suplente Uno", RESERVE)
    match.run(AT)
    content = next(r["content"] for r in match.rows("idea_picks") if r["idea"] == "superior:home")
    lines = content["answers"][4]["es"]
    assert "le falta Suplente Uno, que no es titular habitual." in lines[0] and "las noticias" not in lines[-1] and content["layers_against"] == []


def test_the_official_line_up_says_that_he_plays_after_all(match: Match, seed: Seed, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    season(match, seed, (KEEPER, "Goalkeeper", 900), (SCORER, "Attacker", 860))
    press(match, "Arquero Uno", KEEPER, which="away")
    season(match, seed, (KEEPER, "Goalkeeper", 900), which="away")
    match.run(AT)
    given = next(r for r in match.rows("idea_picks") if r["idea"] == "superior:home")
    assert "absent" in [x["code"] for x in given["content"]["reasons"]], "the rival's goalkeeper is out: it speaks for this side"
    later = AT + LATER
    c = lined_up(SCORER)
    c["lineups"]["away"]["starters"] = [KEEPER, *range(300, 310)]
    match.packet(c, later)
    match.run(later + timedelta(minutes=5))
    life = private(match, monkeypatch, f"/matches/{match.fid}/idea-picks", at=later + timedelta(minutes=10)).json()["data"]["picks"]["items"][0]["life"]
    assert life[-1]["event"] == "confirmado" and "Arquero Uno" in life[-1]["text"]["es"] and "es titular" in life[-1]["text"]["es"]
    assert packet()["absences"]["away"].get("players") in (None, []), "nobody reported him"
