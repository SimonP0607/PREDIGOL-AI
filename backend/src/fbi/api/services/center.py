"""Assemble the Match Center detail, the Live board, Players and the Admin view."""

from __future__ import annotations

import os
from collections import Counter
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any, Final, cast

from fbi.ai import absence_cause
from fbi.ai import context as ctx
from fbi.api.cache import STALE_DAY, STALE_LONG, shared
from fbi.api.contracts.center import (
    Absence,
    AbsenceCause,
    AdminCount,
    AdminError,
    AdminOverview,
    BackfillProgress,
    BackupFile,
    CompetitionReference,
    CompetitionTable,
    FormMatch,
    H2HMatch,
    IdleSpell,
    Leader,
    LeaderList,
    LineupPlayer,
    LiveBoard,
    LiveCompleteness,
    LiveMatch,
    LiveMove,
    LiveQuote,
    LiveState,
    LiveTeam,
    MatchCenter,
    MatchEvent,
    MatchFacts,
    MatchPlayerSeason,
    PlayerAbsence,
    PlayerCareerTeam,
    PlayerClubSpell,
    PlayerDetail,
    PlayerMatch,
    PlayerNationalCap,
    PlayerProviderSeason,
    PlayerSeason,
    PlayerSidelined,
    PlayerSummary,
    PlayerTransfer,
    PlayerTrophy,
    Provenance,
    ProviderPrediction,
    ProviderPredictionView,
    SeasonRound,
    SeasonStage,
    Side,
    StageMatchday,
    StandingLine,
    StandingsTable,
    TableRow,
    TableSplit,
    TeamForm,
    TeamLineup,
    TeamStatLine,
)
from fbi.api.envelope import DataStatus, Envelope, Section, listing, ok, section, unavailable
from fbi.api.repositories import Conn, Row, fetch_all, fetch_one, fetch_value
from fbi.api.repositories import center as repo
from fbi.api.repositories import search_v2 as search_index
from fbi.api.services import absence_importance as importance
from fbi.api.services import (
    absence_list,
    center_tie,
    computed_standings,
    idle_spells,
    match_events,
    news,
    player_appearances,
)
from fbi.api.services.live_quality import completeness
from fbi.api.services.player_lines import player_lines
from fbi.api.services.reading import spelled
from fbi.api.services.round_names import match_round
from fbi.api.services.stage_matchday import stage_matchdays
from fbi.catalog.neutral_store import rule_in_force
from fbi.competitions import standing_order
from fbi.competitions.confederation import confederation
from fbi.competitions.importance import mode as importance_facts_mode
from fbi.competitions.phases import VERSION as PHASES_VERSION
from fbi.competitions.phases import Match as PhaseMatch
from fbi.competitions.phases import Stage, TableMap, current_stage
from fbi.competitions.stages import FRIENDLY, phase_of, stage_of
from fbi.competitions.tables import Season, load_season, match_tables, newest_maps
from fbi.core.clock import now
from fbi.intel.h2h import head_to_head
from fbi.knowledge import season_leaders
from fbi.people.officials import ID as IDENTITY_ID
from fbi.people.officials import referee_as_of
from fbi.truth.freshness import table_reason

STALE_AFTER = timedelta(minutes=3)
PLAYER_WINDOW = timedelta(days=400)
ACTIVE_WINDOW = timedelta(days=30)
LIVE_ODDS_WINDOW = timedelta(hours=4)
OURS: Final = "PrediGol"
"""IA-592: whose the reference rows are, for whoever reads the answer. PrediGol answers for its data (the owner, 23-dic-2026): the provider's name travelled in
the JSON of a reader's page though nothing painted it. Which call brought them is in ``raw.ingestion_payloads``, by their ``payload_hash``."""


def _sec[T](items: list[T], empty: str, *, status: DataStatus = DataStatus.EMPTY,
            code: str | None = None) -> Section[list[T]]:
    return section(items) if items else section(items, status=status, reason=empty, code=code)


NONE_ON_RECORD: Final = "none_on_record"
NOT_READ_YET: Final = "not_read_yet"
"""Why a list of a person or a season is empty, for the page to say in its own words (``common.sectionCode``): it was read and has nothing, or
it was not read yet. No reason names who supplies the list (the owner's rule of 23-dic-2026, UX-401 and UX-402)."""


def _listed[T](items: list[T], read: bool, one: str, many: str) -> Section[list[T]]:
    """A person's list: with nothing in it, whether that is what was read or nobody has read it yet."""
    if read:
        return _sec(items, f"No {one} is recorded for this player.", code=NONE_ON_RECORD)
    return _sec(items, f"This player's {many} have not been read yet.", code=NOT_READ_YET)


LINEUPS_EARLY = timedelta(minutes=60)
"""Line-ups are usually published about an hour before kick-off; closer than that, saying "an hour before" is
wrong - the provider simply has not published them yet (REVIEW 11 Oct 2026, point 7)."""


def lineups_reason(kickoff_at: datetime, status_group: str, at: datetime) -> tuple[str, str]:
    """(reason, code) for a match with no line-up stored, by how close the kick-off is."""
    if status_group in ("live", "finished"):
        return ("No line-up was published for this match.", "lineups_none")
    if kickoff_at - at > LINEUPS_EARLY:
        return ("Line-ups are usually published about an hour before kick-off.", "lineups_usually_60m")
    return ("The line-ups have not been published yet.", "lineups_not_published")


def _score(fx: Row, states: list[LiveState]) -> tuple[int, int] | None:
    """(home, away): the stored result or, while the match is played, its newest state of the fixture feed; None without either."""
    if fx["goals_home"] is not None and fx["goals_away"] is not None:
        return int(fx["goals_home"]), int(fx["goals_away"])
    if fx["status_group"] != "live":
        return None
    now_at = next((s for s in states if s.source == "fixture_feed"), None)
    return None if now_at is None or now_at.goals_home is None or now_at.goals_away is None else (now_at.goals_home, now_at.goals_away)


def _clean(row: Row, drop: tuple[str, ...] = ()) -> Row:
    return {k: v for k, v in row.items() if k not in drop}


def _with_referee_identity(conn: Conn, fixture_id: int, facts: Row | None) -> Row | None:
    """The facts of the match with the referee as the person he is, when the identity is at the newest observation
    (``fbi.people.officials``): the same man reads the same under every spelling the provider used, with his id. While the pass
    that places the facts (hourly) has not caught up with a change of the provider, the string is shown as it came, no id."""
    if facts is None:
        return None
    ref = referee_as_of(conn, fixture_id, facts["observed_at"])
    if ref.identity != IDENTITY_ID:
        return {**facts, "referee_id": None}
    return {**facts, "referee": ref.name, "referee_country": ref.country, "referee_id": ref.referee_id}


# ── Match Center ───────────────────────────────────────────────────────────

def match_center(conn: Conn, fixture_id: int) -> Envelope[MatchCenter | None]:
    fx = fetch_one(conn, repo.FIXTURE, {"f": fixture_id})
    if fx is None:
        return unavailable(None, f"No fixture {fixture_id} is stored.", status=DataStatus.EMPTY)
    f = {"f": fixture_id}
    seen = fetch_all(conn, repo.LIVE_STATES, {**f, "at": now()})
    # its record says «scheduled» to the end where only the odds follow the match: a minute seen says that it began (UX-607)
    played = fx["status_group"] in ("live", "finished") or any(r["elapsed"] for r in seen)
    # and one that nobody can believe any more does not say that it goes on (UX-613)
    states = [LiveState(**_clean(r, ("holds",))) for r in seen if r["holds"]]
    not_yet = "The match has not started: nothing of this kind exists before kick-off."

    stats = [TeamStatLine(**_clean(r, ("goals_prevented", "source"))) for r in fetch_all(conn, repo.TEAM_STATS, f)]
    lineup_rows = fetch_all(conn, repo.LINEUPS, f)
    lineup_players = fetch_all(conn, repo.LINEUP_PLAYERS, f)
    events = match_events.told(fetch_all(conn, repo.EVENTS, f), {r["provider_player_id"] for r in lineup_players if r["starter"]})
    absence_rows = _absent(conn, fixture_id, fx)
    provider = _player_seasons(conn, fx, [r["provider_player_id"] for r in (*lineup_players, *absence_rows)])
    counted = _counted_seasons(conn, fx)
    seasons = provider | counted
    team_of = {"home": fx["home_pid"], "away": fx["away_pid"]}
    players_by_side: dict[str, list[LineupPlayer]] = {}
    for r in lineup_players:
        side = r.pop("side")
        players_by_side.setdefault(side, []).append(
            LineupPlayer(**r, season=seasons.get((r["provider_player_id"], team_of.get(side)))))
    lineups = [TeamLineup(**r, players=players_by_side.get(r["side"], [])) for r in lineup_rows]
    idle = _idle(conn, fx, absence_rows)
    causes = _causes(conn, fixture_id, absence_rows)
    absences = [Absence(**r, season=seasons.get((r["provider_player_id"], team_of.get(r["side"] or ""))),
                        idle=idle.get((r["provider_player_id"], r["side"])), cause=causes.get(r["provider_player_id"])) for r in absence_rows]
    weighed = _weighed(provider, counted)
    absences = _with_importance(absences, [weighed.get((r["provider_player_id"], team_of.get(r["side"] or ""))) for r in absence_rows])
    standings, no_table, standing_tables = match_standings(conn, fx)
    facts_row = _with_referee_identity(conn, fixture_id, fetch_one(conn, repo.FIXTURE_FACTS, f))
    stage, tie = center_tie.stage_and_tie(conn, fx)
    forms: list[TeamForm] = []
    for side, team_id, name in (("home", fx["home_team_id"], fx["home"]), ("away", fx["away_team_id"], fx["away"])):
        rows = fetch_all(conn, repo.FORM, {"team": team_id, "ko": fx["kickoff_at"]})
        matches = [FormMatch(**r, result="W" if r["goals_for"] > r["goals_against"]
                             else "D" if r["goals_for"] == r["goals_against"] else "L") for r in rows]
        forms.append(TeamForm(side=side, team=name, matches=matches))  # type: ignore[arg-type]
    rule = rule_in_force(conn)
    sit = fetch_one(conn, repo.H2H_SITUATION, {"f": fixture_id, "rule": rule}) or {}
    head = head_to_head(
        conn, home_team_id=fx["home_team_id"], away_team_id=fx["away_team_id"], kickoff=fx["kickoff_at"], at=now(),
        competition_id=sit.get("competition_id"), competition_kind=sit.get("competition_kind"),
        provider_league_id=sit.get("provider_league_id"), neutral=bool(sit.get("is_neutral")), rule=rule)
    h2h = [H2HMatch(**r) for r in head.as_api()]
    lines = player_lines(fetch_all(conn, repo.PLAYER_STATS, f), fixture_id=fixture_id, kickoff_at=fx["kickoff_at"],
                         score=_score(fx, states))
    since = fx["kickoff_at"] - timedelta(minutes=30)
    quotes = [LiveQuote(**r) for r in fetch_all(conn, repo.LIVE_LATEST_QUOTES, {"f": fixture_id, "since": since})]
    quotes.sort(key=lambda q: (q.market_key is None, q.market_key or "", q.provider_bet_id, q.line, q.selection))
    moves = [LiveMove(**r) for r in fetch_all(conn, repo.LIVE_MOVEMENT, {"f": fixture_id, "limit": 200})]

    no_detail = ("No detail payload for this match yet: it arrives while the match is played "
                 "(live follow) or with the post-match detail backfill.")
    lineups_why, lineups_code = lineups_reason(fx["kickoff_at"], "live" if played else fx["status_group"], now())
    pre = None if played else "not_started"
    body = MatchCenter(
        fixture_id=fixture_id,
        status_group=fx["status_group"],
        statistics=_sec(stats, no_detail if played else not_yet, code="no_detail_yet" if played else pre),
        events=_sec(events, ("No event recorded." if played else not_yet), code="no_events" if played else pre),
        lineups=_sec(lineups, lineups_why, code=lineups_code),
        players=_sec(lines, no_detail if played else not_yet, code="no_detail_yet" if played else pre),
        absences=_sec(absences, "No injury or suspension report is stored for this match. That is not "
                                "the same as nobody being absent.", code="no_absences_report"),
        standings=_sec(standings, no_table, code="no_table"),
        standings_tables=standing_tables,
        facts=MatchFacts(**facts_row) if facts_row else None,
        stage=stage,
        tie=tie,
        form=section(forms) if any(t.matches for t in forms) else section(
            forms, status=DataStatus.EMPTY, reason="Neither team has a finished match with a result before this one.",
            code="no_form"),
        h2h=_sec(h2h, "No previous meeting with a result is stored.", code="no_h2h"),
        live_states=_sec(states, "No in-play state was captured for this match." if played else not_yet,
                         code="no_live_states" if played else pre),
        live_odds=_sec(quotes, "In-play prices are shown only while the match is being played, and only some "
                               "matches have them. They are not kept after the match."
                       if played else not_yet, code="live_odds_not_kept" if played else pre),
        live_movement=_sec(moves, "No in-play price has moved in this match's current book. Movement is shown "
                                  "while the match is played and not kept afterwards." if played else not_yet,
                           code="live_odds_not_kept" if played else pre),
    )
    return ok(body)


def _absent(conn: Conn, fixture_id: int, fx: Row) -> list[Row]:
    """The absences of a match (``repo.ABSENCES``), each man as what is known of him by now (``absence_list``, IA-647)."""
    open_ = fx["status_group"] in ("scheduled", "live")
    rows = fetch_all(conn, repo.ABSENCES, {"f": fixture_id, "home_pid": fx["home_pid"], "away_pid": fx["away_pid"], "current_only": open_})
    return absence_list.as_known(conn, fixture_id, rows, over=not open_)


def _idle(conn: Conn, fx: Row, rows: Sequence[Row]) -> dict[tuple[int, str], IdleSpell]:
    """BE-141 (PM-05-06): how long each man of the list of absences (``rows``) had not played for his team, by his number and his side."""
    out: dict[tuple[int, str], IdleSpell] = {}
    for side in ("home", "away"):
        men = {int(r["provider_player_id"]) for r in rows if r["side"] == side and r["provider_player_id"] is not None}
        if not men:
            continue
        team, cs = int(fx[f"{side}_team_id"]), fx.get("competition_season_id")
        numbers = player_appearances.club_season(conn, team, int(cs)).numbers if cs is not None else {}
        found = idle_spells.of_team(conn, team, fx["kickoff_at"], {man: numbers.get(man, frozenset({man})) for man in men})
        out |= {(man, side): IdleSpell(last_played_at=x.last_played_at, missed=x.missed, unknown=x.unknown) for man, x in found.items()}
    return out


def _causes(conn: Conn, fixture_id: int, rows: Sequence[Row]) -> dict[int, AbsenceCause]:
    """IA-587: why the ones whose reason says nothing are out, as a page read for this match told it of them (``fbi.ai.absence_cause``), with its outlet.
    Nothing while the news are hidden from the readers (``FBI_NEWS_USERS``); no query for a list where every reason says something."""
    men = {int(r["provider_player_id"]) for r in rows if r["provider_player_id"] is not None and absence_cause.needs_one(r["reason"])}
    if not men or not news.users_may_see():
        return {}
    return {man: AbsenceCause(reason=c.reason, source_name=news.source_name(c.source_name), source_url=c.source_url)
            for man, c in absence_cause.of_match(conn, fixture_id, at=now()).items() if man in men}


def _with_importance(absences: list[Absence], seasons: Sequence[MatchPlayerSeason | None]) -> list[Absence]:
    """IA-275 (C-13): each absence with its marks, side by side (``absence_importance``), from the season of each one that weighs
    (``seasons``, in the same order: ``_weighed``), as the reading of the match marks them (``absence_marks``)."""
    out = list(absences)
    for side in {a.side for a in absences}:
        idx = [i for i, a in enumerate(absences) if a.side == side]
        found = importance.marks([(absences[i].type, absences[i].position, seasons[i]) for i in idx])
        for i, m in zip(idx, found, strict=True):
            out[i] = absences[i].model_copy(update={"importance": m})
    return out


def absence_marks(conn: Conn, fixture_id: int) -> dict[str, dict[int, list[str]]]:
    """IA-282 (C-13, second part): the marks of the Bajas tab (``absence_importance``) by side and provider player id, computed exactly as
    ``match_center`` computes them, for the reading of the match (``fbi.api.services.reading``) - so the chronicle, the picks and the tab
    say the same of who weighs."""
    fx = fetch_one(conn, repo.FIXTURE, {"f": fixture_id})
    if fx is None:
        return {}
    rows = _absent(conn, fixture_id, fx)
    known = [r for r in rows if r["provider_player_id"] is not None]
    seasons = _weighed(_player_seasons(conn, fx, [r["provider_player_id"] for r in known]),
                       _counted_seasons(conn, fx, [s for s in ("home", "away") if any(r["side"] == s for r in known)]))
    team_of = {"home": fx["home_pid"], "away": fx["away_pid"]}
    out: dict[str, dict[int, list[str]]] = {}
    for side in ("home", "away"):
        mine = [r for r in rows if r["side"] == side]
        found = importance.marks([(r["type"], r["position"], None if r["provider_player_id"] is None
                                   else seasons.get((int(r["provider_player_id"]), team_of[side]))) for r in mine])
        out[side] = {int(r["provider_player_id"]): list(m) for r, m in zip(mine, found, strict=True) if r["provider_player_id"] is not None}
    return out


def _player_seasons(conn: Conn, fx: Row, players: list[Any]) -> dict[tuple[int, int | None], MatchPlayerSeason]:
    """Each player's season in this competition for the team he plays for here (provider aggregate), with the
    team's finished matches in it so a page can say "started 7 of 8"."""
    ids = sorted({int(p) for p in players if p is not None})
    if not ids or fx.get("provider_league_id") is None or fx.get("season") is None:
        return {}
    played = fetch_one(conn, repo.TEAM_PLAYED, {"cs": fx["competition_season_id"], "home": fx["home_team_id"],
                                                "away": fx["away_team_id"], "ko": fx["kickoff_at"]}) or {}
    team_matches = {fx["home_pid"]: played.get("home"), fx["away_pid"]: played.get("away")}
    out: dict[tuple[int, int | None], MatchPlayerSeason] = {}
    for r in fetch_all(conn, repo.MATCH_PLAYER_SEASONS, {"league": fx["provider_league_id"], "season": fx["season"],
                                                   "home_pid": fx["home_pid"], "away_pid": fx["away_pid"],
                                                   "players": ids}):
        team = r.pop("provider_team_id")
        pid = int(r.pop("provider_player_id"))
        out[(pid, team)] = MatchPlayerSeason(**r, team_matches=team_matches.get(team))
    return out


def _team_season(conn: Conn, team_id: int, cs_id: int) -> dict[int, MatchPlayerSeason]:
    """The season of every man of a team in a competition, by the provider's number, as his page and his club's say it (UX-379): the
    provider's own total only adds up the matches with its sheet of the players, and in the second division of Colombia it gave F. Montero
    4 matches and 3 goals of his 30. How many matches he played is left out where too many do not tell who played (UX-385)."""
    club = player_appearances.club_season(conn, team_id, cs_id)
    if club.newest is None:
        return {}
    return {man: MatchPlayerSeason(
        appearances=s.apps if club.tells else None, lineups=s.starts if club.tells else None, minutes=s.minutes if club.tells else None,
        goals=s.figures["goals"], assists=s.figures["assists"], yellow_cards=s.figures["yellow_cards"], red_cards=s.figures["red_cards"],
        team_matches=club.played, observed_at=club.newest) for man, s in club.men.items()}


def _counted_seasons(conn: Conn, fx: Row, sides: Sequence[str] = ("home", "away")) -> dict[tuple[int, int | None], MatchPlayerSeason]:
    """``_team_season`` of the teams (``sides``), by man and team as ``_player_seasons`` gives the provider's (UX-384)."""
    cs = fx.get("competition_season_id")
    if cs is None:
        return {}
    return {(man, fx[f"{side}_pid"]): season for side in sides
            for man, season in _team_season(conn, int(fx[f"{side}_team_id"]), int(cs)).items()}


def _weighed(provider: Mapping[tuple[int, int | None], MatchPlayerSeason],
             counted: Mapping[tuple[int, int | None], MatchPlayerSeason]) -> dict[tuple[int, int | None], MatchPlayerSeason]:
    """The season each absence is marked by (UX-408, with Intelligence): the one its line says, counted from the matches of his club, where
    they tell who played them but for a few (``player_appearances.Club.tells``). Where they do not, the provider's own total, goals too:
    half of a season would take the mark from a man who started every match we know nothing of."""
    return dict(provider) | {who: season for who, season in counted.items() if season.lineups is not None}


def match_standings(conn: Conn, fx: Row) -> tuple[list[StandingLine], str, list[StandingsTable]]:
    """Both teams' rows from the table that ranks this match's stage (``fbi.competitions``): a
    Clausura match is shown with the Clausura table, a knock-out round with its phase's league table,
    a match between two groups with each team's group. Never a row from another phase's table."""
    cs = int(fx["competition_season_id"])
    home, away = int(fx["home_team_id"]), int(fx["away_team_id"])
    stage = stage_of(fx.get("round"))
    season = load_season(conn, cs)
    found = match_tables(conn, cs, fx.get("round"), fx["kickoff_at"], home, away, season=season)
    if found is None:
        if not fetch_value(conn, repo.SEASON_HAS_TABLE, {"cs": cs}):
            return [], "No league table is stored for this competition-season (cups often have none).", []
        return [], (f"No stored table ranks this match's stage ({stage or 'no round label'}): each phase and group has its "
                    "own, and none of them covers this round. A table of another phase is never shown in its place."), []
    # IA-495: the places of the regulation where the provider's order of level clubs is known not to be the official one
    places = standing_order.places(conn, cs, found.snapshot_at, league=fx.get("provider_league_id"), season=fx.get("season"))
    rows = {(int(r["team_id"]), str(r["group_key"])): r for r in standing_order.apply(
        fetch_all(conn, repo.STANDING_ROWS, {"cs": cs, "at": found.snapshot_at, "teams": [home, away]}), places)}
    checked = fetch_value(conn, repo.TABLE_CHECKED, {"cs": cs})
    state, reason = table_reason(found.snapshot_at, found.last_finished_before, checked, None)
    lines = []
    sides: tuple[tuple[Side, int], ...] = (("home", home), ("away", away))
    for side, team in sides:
        key = found.choice.keys.get(team)
        r = rows.get((team, key)) if key is not None else None
        if key is None or r is None:
            continue
        m = found.maps[key]
        lines.append(StandingLine(
            side=side, team=r["team"], rank=r["rank"], points=r["points"], played=r["played"], wins=r["wins"],
            draws=r["draws"], losses=r["losses"], goals_for=r["goals_for"], goals_against=r["goals_against"],
            form=r["form"], group=r["group"], snapshot_at=found.snapshot_at,
            before_kickoff=found.snapshot_at <= fx["kickoff_at"], description=r["description"], checked_at=checked,
            table_state=state.value, table_reason=reason, table=m.label, table_key=key, table_kind=m.kind,
            table_teams=m.rows, stage=m.stage, phase=m.phase, fixture_stage=stage or None,
            selection=found.choice.reason, team_logo=r["team_logo"]))
    keys = list(dict.fromkeys(found.choice.keys.values()))
    full: dict[str, list[TableRow]] = {}
    for r in standing_order.apply(fetch_all(conn, repo.COMPETITION_TABLE, {"cs": cs, "at": found.snapshot_at}), places):
        if r["group_key"] in keys:
            full.setdefault(str(r["group_key"]), []).append(_table_row(r))
    zoned = {k: _zoned(full.get(k, []), league_season=_league_season(fx.get("provider_league_id"), fx.get("season")), key=k,
                       country=fx.get("competition_country"), pairs=_stage_pairs(season.matches, found.maps[k].stage),
                       table=found.maps[k]) for k in keys}  # IA-391: each row with the zone the reading tells of its side
    tables = [StandingsTable(key=k, label=found.maps[k].label, stage=found.maps[k].stage,
                             stages=list(found.maps[k].stages), phase=found.maps[k].phase, kind=found.maps[k].kind,
                             method=found.maps[k].method, agreement=f"{found.maps[k].agree}/{found.maps[k].counted}",
                             note=found.maps[k].note, is_current=False, rows=zoned[k][0], zones_reviewed=zoned[k][1]) for k in keys]
    return lines, "No row for either team in the table of this match's stage.", tables


def _league_season(league: Any, season: Any) -> tuple[int, int] | None:
    """IA-391: the key the zone reviews are kept by (``fbi.ai.context.REVIEWED_ZONES``); None without one."""
    return None if league is None or season is None else (int(league), int(season))


def _stage_pairs(matches: Sequence[PhaseMatch], stage: str | None) -> list[tuple[int, int]]:
    """IA-391: who plays whom in a table's stage - what tells apart the groups the provider files under one name (IA-348)."""
    return [] if stage is None else [(m.home, m.away) for m in matches if m.stage == stage]


ZONED_TABLES: frozenset[str] = frozenset({"full", "group"})
"""IA-391: the kinds of table whose rows are given a zone - the table of a league stage of the season, whole or one of its groups
(``fbi.competitions.phases``): the tables the packet reads a side's stakes from. A ranking, an aggregate (Colombia's «Tabla Anual») or a
table no stage maps (the Eerste Divisie's four period tables: the measurement of 15-dic-2026 read «Promotion - Eredivisie (Promotion)»
of a period's first as a straight promotion; it leads to the play-off) gives none."""


def _zoned(rows: list[TableRow], *, league_season: tuple[int, int] | None, key: str, country: str | None,
           pairs: list[tuple[int, int]], table: TableMap | None) -> tuple[list[TableRow], bool]:
    """IA-391 (UX/UI, 15-dic-2026): each row of a table with the zone the reading tells of that side (``fbi.ai.context.row_zones``,
    with every correction the packet makes) and, with FBI_CONTEXT_PLACES on, its concrete place. Only in the table of a league stage
    (``ZONED_TABLES``, mapped to a stage). A season whose zones nobody read against its rules, or a table worded otherwise than at that
    review, gives none: the web then marks the provider's words. The second value says whether the table's zones were read at all
    (``StandingsTable.zones_reviewed``): with it, a row with no zone is in none."""
    if league_season is None or not rows or table is None or table.kind not in ZONED_TABLES or table.stage is None:
        return rows, False
    conf = confederation(country)
    zones = ctx.row_zones([ctx.TableRow(r.team_id, r.rank, r.points, r.played, r.description) for r in rows],
                          league_season=league_season, group=key, pairs=pairs, uefa=conf == "UEFA", confederation=conf,
                          reserves=frozenset(r.team_id for r in rows if ctx.cannot_go_up(r.team, league_season)),
                          with_places=ctx.places_mode() == "on")
    if zones is None:
        return rows, False
    return [r.model_copy(update={"zone": z[0], "place": z[1]}) if (z := zones.get(r.team_id)) else r for r in rows], True


# ── Live board ─────────────────────────────────────────────────────────────

def live_board(conn: Conn, *, at: datetime | None = None) -> Envelope[LiveBoard]:
    moment = at or now()
    rows = fetch_all(conn, repo.LIVE_BOARD, {"at": moment})
    ids = [int(r["fixture_id"]) for r in rows]
    events: dict[int, list[MatchEvent]] = {}
    stats: dict[int, list[TeamStatLine]] = {}
    quotes: dict[int, list[LiveQuote]] = {}
    if ids:
        for r in fetch_all(conn, repo.LIVE_BOARD_EVENTS, {"ids": ids}):
            events.setdefault(int(r.pop("fixture_id")), []).append(MatchEvent(**r))
        for r in fetch_all(conn, repo.LIVE_BOARD_STATS, {"ids": ids}):
            stats.setdefault(int(r.pop("fixture_id")), []).append(TeamStatLine(**_clean(r, ("goals_prevented", "source"))))
        for r in fetch_all(conn, repo.LIVE_BOARD_ODDS, {"ids": ids, "at": moment}):
            quotes.setdefault(int(r.pop("fixture_id")), []).append(LiveQuote(**r))
    matches: list[LiveMatch] = []
    for r in rows:
        feed_at, odds_at = r["feed_at"], r["odds_at"]
        # The fixture feed wins when it is current AND says the match has started: it
        # lags kick-off by up to a minute, and an 'NS' from it is staler news than an
        # odds feed already pricing the match in play.
        feed_started = r["feed_status"] not in (None, "NS", "TBD")
        use_feed = feed_at is not None and (odds_at is None or (
            feed_started and feed_at >= odds_at - timedelta(seconds=90)))
        state_at = feed_at if use_feed else odds_at
        age = int((moment - state_at).total_seconds())
        fid = int(r["fixture_id"])
        q = sorted(quotes.get(fid, []), key=lambda x: (x.market_key or "", x.line, x.selection))
        elapsed = r["feed_elapsed"] if use_feed else r["odds_elapsed"]
        gh = r["feed_gh"] if use_feed else r["odds_gh"]
        ga = r["feed_ga"] if use_feed else r["odds_ga"]
        fx_events, fx_stats = events.get(fid, []), stats.get(fid, [])
        score, level, signals = completeness(
            goals_home=gh, goals_away=ga, elapsed=elapsed, events=len(fx_events), stats=len(fx_stats),
            lineups=bool(r.get("has_lineups")), players=bool(r.get("has_player_stats")),
            live_quotes=sum(1 for x in q if x.odds is not None), markets_offered=r["markets_offered"])
        matches.append(LiveMatch(
            fixture_id=fid, kickoff_at=r["kickoff_at"], competition=r["competition"], country=r["country"],
            competition_id=r.get("competition_id"), competition_logo=r.get("competition_logo"),
            competition_flag=r.get("competition_flag"), country_code=r.get("country_code"),
            home=LiveTeam(id=r["home_id"], name=r["home_name"], logo_url=r.get("home_logo")),
            away=LiveTeam(id=r["away_id"], name=r["away_name"], logo_url=r.get("away_logo")),
            status=(r["feed_status"] if use_feed else r["odds_status"]) or "?",
            elapsed=elapsed,
            extra=r["feed_extra"] if use_feed else None,
            goals_home=gh,
            goals_away=ga,
            state_at=state_at, state_source="fixture_feed" if use_feed else "odds_feed", state_age_seconds=age,
            odds_feed_at=odds_at, markets_offered=r["markets_offered"], values_suspended=r["values_suspended"],
            events=fx_events, statistics=fx_stats, main_odds=q,
            data_status="stale" if age > STALE_AFTER.total_seconds() else ("ok" if odds_at else "no_odds"),
            has_lineups=bool(r.get("has_lineups")), has_player_stats=bool(r.get("has_player_stats")),
            completeness=LiveCompleteness(score=score, level=level, signals=signals),
        ))
    # Richest first: the matches we can show most of lead the board; within a level the
    # board keeps its competition order (tier, then name) and kick-off.
    order = {m.fixture_id: i for i, m in enumerate(matches)}
    matches.sort(key=lambda m: (-(m.completeness.score if m.completeness else 0), order[m.fixture_id]))
    feeds = fetch_one(conn, repo.LIVE_FEEDS, {"at": moment}) or {}
    board = LiveBoard(matches=matches, followed_by_fixture_feed=sum(1 for m in matches if m.state_source ==
                                                                    "fixture_feed"),
                      priced_by_odds_feed=int(feeds.get("priced") or 0),
                      last_fixture_feed_at=feeds.get("fixture_feed_at"), last_odds_feed_at=feeds.get("odds_feed_at"))
    if not matches:
        return unavailable(board, "No tracked match is in play right now.", status=DataStatus.EMPTY, count=0)
    return ok(board, count=len(matches))


# ── Players ────────────────────────────────────────────────────────────────

def players_named(conn: Conn, q: str, *, limit: int, offset: int) -> list[int]:
    """The players a search names, the best first (UX-374): the reader's own index (C-10, ``core.search_entries``), which reads «guzman» as
    «Guzmán», forgives a typo and puts the known ones first; without the index, or when it finds nobody, the names that hold the letters."""
    state = search_index.index_state(conn)
    key = search_index.search_key(conn, q) if state is not None and state["populated"] else None
    if key:
        found = [int(r["entity_id"]) for r in search_index.entities(conn, key, offset + limit) if r["kind"] == "player"]
        if found or offset:
            return found[offset:]
    letters = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return [int(r["id"]) for r in fetch_all(conn, repo.PLAYERS_NAMED, {"like": f"%{letters}%", "limit": limit, "offset": offset})]


def players(conn: Conn, *, q: str | None, team_id: int | None, limit: int, offset: int,
            at: datetime | None = None) -> Envelope[list[PlayerSummary]]:
    moment = at or now()
    params: dict[str, Any] = {"since": moment - PLAYER_WINDOW, "limit": limit, "offset": offset}
    if q and q.strip():
        ids = players_named(conn, q.strip(), limit=limit, offset=offset)
        rows = fetch_all(conn, repo.PLAYERS_FOUND, {**params, "ids": ids}) if ids else []
        empty = f"No stored player matches “{q.strip()}”."
    elif team_id is not None:
        rows = _squad(conn, team_id, at)[offset:offset + limit]
        empty = "No squad is stored for this team, nor an appearance in the last 400 days."
    else:
        rows = (most_active(conn, at)[offset:offset + limit] if offset + limit <= ACTIVE_KEPT
                else fetch_all(conn, repo.PLAYERS_ACTIVE, {**params, "recent": moment - ACTIVE_WINDOW, "at": moment}))
        empty = "No player statistics were stored for matches in the last 30 days."
    return listing([PlayerSummary(**r) for r in rows], empty_reason=empty, limit=limit, offset=offset)


ACTIVE_SECONDS: Final = 1800
ACTIVE_KEPT: Final = 200


@shared(ACTIVE_SECONDS)
def most_active(conn: Conn, at: datetime | None = None) -> list[Row]:
    """The most productive players of the last 30 days, the first ``ACTIVE_KEPT``, kept half an hour (``fbi.api.warm`` keeps them ready): adding
    up everybody's matches took the console's list from 4 to 10 s in production on 23-dic-2026, and one of them ran out of the ten seconds a query has
    (UX-405). Only this one may take longer."""
    conn.execute("SET LOCAL statement_timeout = '30s'")
    moment = at or now()
    return fetch_all(conn, repo.PLAYERS_ACTIVE, {"recent": moment - ACTIVE_WINDOW, "at": moment, "limit": ACTIVE_KEPT, "offset": 0})


SQUAD_SECONDS: Final = 300


@shared(SQUAD_SECONDS, stale=STALE_LONG)
def _squad(conn: Conn, team_id: int, at: datetime | None) -> list[Row]:
    """A club's squad now with what each man has done for it in its current season (``repo.TEAM_LIST_MATCHES``), with the provider's sheets
    or without them (``fbi.api.services.player_appearances``); the ones with most minutes first. Where too many of its matches do not tell who
    played, nobody's matches are counted: a man would have the ones that name him (UX-385)."""
    moment = at or now()
    played = fetch_all(conn, repo.TEAM_LIST_MATCHES, {"team": team_id, "since": moment - PLAYER_WINDOW, "at": moment})
    club = player_appearances.kept_club(conn, ("squad", team_id), {int(r["id"]): str(r["side"]) for r in played})
    out: list[Row] = []
    seen: set[int] = set()
    for r in sorted(fetch_all(conn, repo.PLAYERS_OF_TEAM, {"team": team_id, "played": sorted(club.first)}),
                    key=lambda r: int(r["provider_player_id"]) not in club.first):
        number = int(r["provider_player_id"])
        if number in seen:  # the other number of the same man
            continue
        seen |= club.numbers.get(number, frozenset({number}))
        s = club.men.get(number)
        out.append({**r, **_season_of(s, club.tells), "last_played": s.last_played} if s is not None
                   else {**r, "apps": 0 if club.tells else None, **dict.fromkeys(("minutes", "goals", "assists", "avg_rating", "last_played"))})
    return sorted(out, key=lambda r: (-(r["minutes"] or 0), r["shirt_number"] is None, r["shirt_number"] or 0, str(r["name"]), int(r["id"])))


def _season_of(s: player_appearances.Sum, tells: bool = True) -> Row:
    """``tells``: his matches are known, but for a few; without it, his goals and his assists alone."""
    return {"apps": s.apps if tells else None, "minutes": s.minutes if tells else None, "goals": s.figures["goals"],
            "assists": s.figures["assists"], "avg_rating": None if s.rating is None or not tells else round(Decimal(s.rating), 2)}


SEASON_NOW: Final = timedelta(days=60)
"""How long before his last match with a club a competition of his still says which season he is in."""


def _season_now(rows: Sequence[tuple[PlayerSeason, datetime]]) -> int | None:
    """The season a player is in, of each of his with the day of its last match (UX-502): the one of the club's competition he has played most
    among the ones he played in the two months before his last match with a club. Not the highest number: the qualifiers of a cup bear the year of
    the cup (Africa Cup of Nations 2027, played in 2026), and a friendly of January or the continental cup of a Mexican club bear the new year while his
    league goes on with the one it began in. A friendly never says it. Without a competition of a club, the newest. Pure."""
    club = [(r, last) for r, last in rows if not r.national and not FRIENDLY.search(r.competition)]
    if not club:
        return max((r.season for r, _ in rows), default=None)
    since = max(last for _, last in club) - SEASON_NOW
    return max((r for r, last in club if last >= since), key=lambda r: (r.minutes or 0, r.apps or 0, r.goals or 0, r.season)).season


def _seasons(man: player_appearances.Man) -> list[PlayerSeason]:
    """One row per competition, season AND team - the provider's own scope (a transfer gives two) -, the newest season first and then the one
    with most appearances. Where too many matches do not tell who played, his goals, his assists and his cards alone (UX-385). Pure."""
    groups: dict[tuple[int, int], list[player_appearances.Appearance]] = {}
    for a in man.found:
        groups.setdefault((a.cs_id, int(a.row["team_id"])), []).append(a)
    rows = []
    for his in groups.values():
        s, r, tells = man.season(his[0]) or player_appearances.summed(his), his[0].row, man.whole(his[0])
        rows.append((PlayerSeason(
            competition=str(r["competition"]), competition_country=r["country"], season=int(r["season"]), team=r["team"],
            national=bool(r["national"]), starts=s.starts if tells else None,
            yellow_cards=s.figures["yellow_cards"], red_cards=s.figures["red_cards"], **_season_of(s, tells)), max(a.kickoff_at for a in his)))
    now_ = _season_now(rows)
    return sorted((r.model_copy(update={"current": now_ is not None and r.season >= now_}) for r, _ in rows), key=lambda x: (-x.season, -(x.apps or 0)))


def _last_teams(window: Sequence[player_appearances.Appearance]) -> dict[str, int | None]:
    """The team of the last match he played, of the last with a club and of the last with a national side; the latest first. Pure."""
    def last(*sides: bool) -> int | None:
        return next((int(a.row["team_id"]) for a in window if bool(a.row["national"]) in sides), None)
    return {"last_team": last(True, False), "last_club": last(False), "last_national": last(True)}


def _match_of(a: player_appearances.Appearance) -> PlayerMatch:
    return PlayerMatch(
        fixture_id=a.fixture_id, kickoff_at=a.kickoff_at, competition=str(a.row["competition"]), competition_country=a.row["country"],
        team=a.row["team"], opponent=a.row["opponent"],
        minutes=a.minutes, rating=None if a.rating is None else round(Decimal(a.rating), 2), goals=a.figures["goals"], assists=a.figures["assists"],
        substitute=None if a.started is None else not a.started)


PLAYER_MATCHES_SHOWN: Final = 25


def player(conn: Conn, player_id: int, *, at: datetime | None = None) -> Envelope[PlayerDetail | None]:
    moment = at or now()
    who = fetch_one(conn, repo.PLAYER_NUMBER, {"id": player_id})
    if who is None:
        return unavailable(None, f"No player {player_id} is stored.", status=DataStatus.EMPTY)
    man = player_appearances.of_player(conn, int(who["provider_player_id"]), moment)
    window = [a for a in man.found if a.kickoff_at > moment - PLAYER_WINDOW]
    r = cast(Row, fetch_one(conn, repo.PLAYER, {"id": player_id, **_last_teams(window)}))
    extra = {k: r.pop(k) for k in ("firstname", "lastname", "height_cm", "weight_kg")}
    pid = {"pid": r["provider_player_id"]}
    if window:
        year = player_appearances.summed(window)
        r.update(_season_of(year), last_played=year.last_played)
    else:
        r.update(apps=0, **dict.fromkeys(("minutes", "goals", "assists", "avg_rating", "last_played")))
    seasons, matches = _seasons(man), [_match_of(a) for a in man.latest()[:PLAYER_MATCHES_SHOWN]]
    absences = [PlayerAbsence(**a) for a in fetch_all(conn, repo.PLAYER_ABSENCES, pid)]
    checks = {str(c["feed"]): c["checked_at"] for c in fetch_all(
        conn, repo.PERSON_CHECKS, {"key": f"player:{r['provider_player_id']}"})}
    provenance: dict[str, Provenance] = {}
    lists: dict[str, list[Row]] = {}
    for name, sql, source, feed in (("transfers", repo.PLAYER_TRANSFERS, OURS, None),
                                    ("sidelined", repo.PLAYER_SIDELINED, OURS,
                                     "sidelined_players"),
                                    ("trophies", repo.PLAYER_TROPHIES, OURS, "trophies_players")):
        rows = fetch_all(conn, sql, pid)
        lists[name] = rows
        first = rows[0] if rows else {}
        if rows or (feed and checks.get(feed)):
            provenance[name] = Provenance(source=source, observed_at=first.get("observed_at"),
                                          payload_hash=first.get("payload_hash"),
                                          normalizer_version=first.get("normalizer_version"),
                                          checked_at=checks.get(feed) if feed else None)
    drop = ("observed_at", "payload_hash", "normalizer_version")
    transfers = [PlayerTransfer(**_clean(x, drop)) for x in lists["transfers"]]
    sidelined = [PlayerSidelined(**_clean(x, drop)) for x in lists["sidelined"]]
    trophies = [PlayerTrophy(**_clean(x, drop)) for x in lists["trophies"]]
    provider_rows = fetch_all(conn, repo.PLAYER_PROVIDER_SEASONS, pid)
    if provider_rows:
        newest = max(provider_rows, key=lambda x: x["observed_at"])
        provenance["provider_seasons"] = Provenance(source=OURS, observed_at=newest["observed_at"],
                                                    payload_hash=newest["payload_hash"],
                                                    normalizer_version=newest["normalizer_version"])
    provider_seasons = [PlayerProviderSeason(**_clean(x, ("payload_hash", "normalizer_version")))
                        for x in provider_rows]
    career_rows = fetch_all(conn, repo.PLAYER_CAREER, pid)
    if career_rows or checks.get("players_teams"):
        first = career_rows[0] if career_rows else {}
        provenance["career"] = Provenance(source=OURS, observed_at=first.get("observed_at"),
                                          payload_hash=first.get("payload_hash"),
                                          normalizer_version=first.get("normalizer_version"),
                                          checked_at=checks.get("players_teams"))
    career = [PlayerCareerTeam(**_clean(x, drop)) for x in career_rows]
    spells = [PlayerClubSpell(**x) for x in fetch_all(conn, repo.PLAYER_SPELLS, pid)]
    caps = [PlayerNationalCap(**x) for x in fetch_all(conn, repo.PLAYER_NATIONAL_CAPS, pid)]
    return ok(PlayerDetail(
        player=PlayerSummary(**r), **extra,
        seasons=_sec(seasons, "No match of this player is stored with his statistics or his side's line-up."),
        matches=_sec(matches, "No match of this player is stored with his statistics or his side's line-up."),
        absences=_sec(absences, "No injury or suspension is recorded for this player."),
        transfers=_listed(transfers, "transfers" in provenance, "transfer", "transfers"),
        sidelined=_listed(sidelined, "sidelined" in provenance, "period out", "periods out"),
        trophies=_listed(trophies, "trophies" in provenance, "trophy", "trophies"),
        provider_seasons=_sec(provider_seasons, "No season aggregate is recorded for this player (they are read weekly for the current "
                                                "seasons of tracked competitions).", code=NONE_ON_RECORD),
        career=_listed(career, "career" in provenance, "team", "teams"),
        club_history=_sec(spells, "No club streak is built for this player yet (the history is rebuilt every few hours from squad "
                                  "sheets, statistics and transfers)."),
        national_caps=_sec(caps, "No match of a senior national team carries this player in its squad sheet."),
        provenance=provenance,
    ))


LEADERS_SECONDS: Final = 300
"""How long the lists of a season are kept: as the other leaders (``fbi.api.services.player_leaders``)."""
LEADER_FIGURE: Final[dict[season_leaders.Kind, str]] = {
    "topscorers": "goals", "topassists": "assists", "topyellowcards": "yellow_cards", "topredcards": "red_cards"}


@shared(LEADERS_SECONDS, stale=STALE_LONG)
def _leader_lists(conn: Conn, competition_season_id: int) -> list[LeaderList]:
    """The lists of a season counted from its matches (``fbi.knowledge.season_leaders``, IA-503): only the ones its matches record. What the
    count does not have - the matches, the minutes, the rating - comes from the provider's row of the same man, when it has the same
    figure. With no match of the season to check it with, the provider's own lists, as they were read."""
    provider: dict[str, list[Row]] = {}
    for row in fetch_all(conn, repo.COMPETITION_LEADERS, {"cs": competition_season_id}):
        provider.setdefault(str(row["list"]), []).append(row)
    drop = ("list", "observed_at", "payload_hash", "normalizer_version")
    season, newest = player_appearances.season_count(conn, competition_season_id)
    if not season.seen:
        return [LeaderList(kind=name, rows=[Leader(**_clean(x, drop)) for x in sent], matches=None, unnamed=None, season=None, provenance=Provenance(
                    source=OURS, observed_at=sent[0]["observed_at"], payload_hash=sent[0]["payload_hash"],
                    normalizer_version=sent[0]["normalizer_version"]))
                for name in season_leaders.KINDS if (sent := provider.get(name))]
    counted = {kind: season_leaders.rows(season, kind) for kind in season_leaders.KINDS}
    men = [r.tally for places in counted.values() for r in places]
    people = {int(r["provider_player_id"]): r for r in fetch_all(conn, repo.LEADER_PEOPLE, {"ids": sorted({i for t in men for i in t.ids})})}
    clubs = {int(r["team_id"]): r for r in fetch_all(conn, repo.LEADER_CLUBS, {"ids": sorted({t.team for t in men if t.team is not None})})}
    given = {kind for kind in season_leaders.KINDS if season.given(kind)}
    provenance = Provenance(source="PrediGol: goles, asistencias y tarjetas de cada partido", observed_at=newest,
                            normalizer_version=season_leaders.VERSION)
    out: list[LeaderList] = []
    for kind, places in counted.items():
        told = {int(x["provider_player_id"]): x for x in provider.get(kind, ())}
        listed: list[Leader] = []
        for n, r in enumerate(places, start=1):
            t = r.tally
            who = people.get(t.player or 0) or next((people[i] for i in sorted(t.ids) if i in people), {})
            club = clubs.get(t.team or 0, {})
            theirs = next((told[i] for i in t.ids if i in told and told[i][LEADER_FIGURE[kind]] == t.value(kind)), {})
            listed.append(Leader(
                rank=r.rank, provider_player_id=t.player or -n, player_id=who.get("player_id"), name=leader_name(who.get("name"), t.name),
                photo_url=who.get("photo_url") or theirs.get("photo_url"), team_id=club.get("team_id"),
                provider_team_id=club.get("provider_team_id"), team=club.get("team"), team_logo=club.get("team_logo"),
                appearances=theirs.get("appearances"), minutes=theirs.get("minutes"),
                goals=t.goals if "topscorers" in given else None, assists=t.assists if "topassists" in given else None,
                penalties_scored=t.penalties if "topscorers" in given else None,
                yellow_cards=t.yellows if "topyellowcards" in given else None,
                yellowred_cards=t.second_yellows if "topredcards" in given else None, red_cards=t.reds if "topredcards" in given else None,
                rating=theirs.get("rating"), unrated_matches=theirs.get("unrated_matches") or 0))
        if listed:
            out.append(LeaderList(kind=kind, rows=listed, provenance=provenance, matches=season.matches,
                                  unnamed=season.unnamed if kind == "topscorers" else None, season=None))
    return out


def leader_name(ours: str | None, matches: str | None) -> str | None:
    """The name of his page, unless it is stored with its accents broken; then the one the matches write."""
    name = matches if not ours or season_leaders.MISREAD.search(ours) else ours
    return spelled(name) if name else None


def competition_reference(conn: Conn, competition_id: int, *, season: int | None = None,
                          at: datetime | None = None) -> Envelope[CompetitionReference | None]:
    """The leaders of a competition season, counted from its matches, and the provider's round calendar. With no season asked and the newest
    one still to begin, the leaders of the last season played, which say so (IA-508: the provider opens a season weeks before its first match,
    and on 22-dec-2026 nineteen competitions, the Libertadores among them, had lost their list that way)."""
    seasons = fetch_all(conn, repo.REFERENCE_SEASONS, {"c": competition_id})
    chosen = next((r for r in seasons if season is None or int(r["season"]) == season), None)
    if chosen is None:
        return unavailable(None, f"No season {season} is stored for this competition." if season
                           else "No season is stored for this competition.", status=DataStatus.EMPTY)
    cs = {"cs": int(chosen["id"])}
    lists = _leader_lists(conn, int(chosen["id"]))
    if not lists and season is None and not chosen["played"]:
        last = max((r for r in seasons if r["played"] and int(r["season"]) < int(chosen["season"])), key=lambda r: int(r["season"]), default=None)
        if last is not None:
            lists = [x.model_copy(update={"season": int(last["season"])}) for x in _leader_lists(conn, int(last["id"]))]
    current_row = fetch_one(conn, repo.CURRENT_ROUNDS, cs)
    current = list(current_row["rounds"]) if current_row and current_row["rounds"] else []
    round_rows = fetch_all(conn, repo.COMPETITION_ROUNDS, cs)
    league = fetch_one(conn, repo.COMPETITION_ROUND_KEY, {"c": competition_id}) or {}
    rounds = [SeasonRound(ordinal=int(x["ordinal"]), round=str(x["round"]),
                          round_name=match_round(league.get("provider_league_id"), int(chosen["season"]), str(x["round"]),
                                                league.get("competition_type")), stage=stage_of(str(x["round"])),
                          phase=phase_of(str(x["round"])), dates=list(x["dates"] or []),
                          is_current=str(x["round"]) in current) for x in round_rows]
    provenance = None
    if round_rows:
        provenance = Provenance(source=OURS,
                                observed_at=round_rows[0]["observed_at"], payload_hash=round_rows[0]["payload_hash"],
                                normalizer_version=round_rows[0]["normalizer_version"])
    return ok(CompetitionReference(
        competition_id=competition_id, season=int(chosen["season"]),
        leaders=_sec(lists, "The matches of this season do not record who scored, assisted or was booked in full, so it has no list."),
        rounds=_sec(rounds, "The round calendar has not been read for this season yet.", code=NOT_READ_YET),
        rounds_provenance=provenance, current_rounds=current))


def provider_prediction(conn: Conn, fixture_id: int) -> Envelope[ProviderPredictionView | None]:
    """Admin only: the provider's own forecast of a match, every version kept, labelled as the provider's."""
    fx = fetch_one(conn, "SELECT provider_fixture_id FROM core.fixtures WHERE id = %(f)s", {"f": fixture_id})
    if fx is None:
        return unavailable(None, f"No fixture {fixture_id} is stored.", status=DataStatus.EMPTY)
    history = [ProviderPrediction(**x) for x in fetch_all(conn, repo.PROVIDER_PREDICTIONS, {"f": fixture_id})]
    checks = int(fetch_value(conn, repo.PREDICTION_CHECKS, {"pf": str(fx["provider_fixture_id"])}) or 0)
    view = ProviderPredictionView(fixture_id=fixture_id, history=history, checks=checks)
    if not history:
        return unavailable(view, "The external forecast has not been read for this match "
                                 + ("(asked, nothing returned)." if checks else "yet (it is asked 48 h, 24 h and 3 h "
                                                                                 "before kick-off)."),
                           status=DataStatus.EMPTY)
    return ok(view)


# ── Admin ──────────────────────────────────────────────────────────────────

def _backup_dirs() -> list[Path]:
    raw = os.environ.get("FBI_BACKUP_DIRS")
    if raw:
        return [Path(p).expanduser() for p in raw.split(os.pathsep) if p.strip()]
    root = Path(__file__).resolve().parents[4]
    return [Path.home() / "backups", root / "data" / "backups"]


def backups(limit: int = 15) -> list[BackupFile]:
    found: list[BackupFile] = []
    for d in _backup_dirs():
        # A folder this process may not read lists nothing; it never turns the System page into a 500 (on the
        # server the backups belong to root and the API runs as an unprivileged user).
        try:
            if not d.is_dir():
                continue
            entries = list(d.iterdir())
        except OSError:
            continue
        for p in entries:
            try:
                st = p.stat()
            except OSError:
                continue
            if p.is_dir():
                size = sum(f.stat().st_size for f in p.rglob("*") if f.is_file())
            elif p.suffix in (".dump", ".sql", ".gz", ".zst") or p.name.endswith(".dump.part"):
                size = st.st_size
            else:
                continue
            found.append(BackupFile(name=p.name, location=str(d), bytes=size,
                                    modified_at=datetime.fromtimestamp(st.st_mtime, tz=UTC)))
    found.sort(key=lambda b: b.modified_at, reverse=True)
    return found[:limit]


def admin_overview(conn: Conn, *, frontend_version: str | None = None) -> Envelope[AdminOverview]:
    from fbi.api.services.ops import VERSION, system_health
    from fbi.core.config import settings
    from fbi.core.version import code_version
    from fbi.providers.quota import read_usage

    moment = now()
    health = system_health(conn)
    worker = health.worker.model_dump(mode="json")
    beat = (worker.get("data") or {}).get("heartbeat") or {}
    jobs_next = {str(k): (str(v) if v else None) for k, v in (beat.get("jobs") or {}).items()}
    cfg = settings.api_football
    usage = read_usage(conn, budget=min(cfg.daily_budget, cfg.per_day_limit))
    quota = {"date": usage.quota_date.isoformat(), "spent": usage.spent, "budget": usage.budget,
             "remaining": usage.remaining, "plan_limit_per_day": cfg.per_day_limit,
             "ledger_api_calls": usage.ledger_api_calls,
             "provider_status": health.football_provider.model_dump(mode="json")}
    facts = fetch_one(conn, repo.ADMIN_FACTS) or {}
    progress = [BackfillProgress(**r) for r in fetch_all(conn, repo.BACKFILL_PROGRESS)]
    conn.execute("SET LOCAL jit = off")  # fourteen small counts: compiling them cost more than counting (UX-369)
    c = fetch_one(conn, repo.CAPTURES, {"at": moment}) or {}
    captures = [
        AdminCount(key="prematch_1h", label="Pre-match prices, last hour", value=c.get("prematch_1h"),
                   at=c.get("prematch_last")),
        AdminCount(key="prematch_24h", label="Pre-match prices, last 24 h", value=c.get("prematch_24h")),
        AdminCount(key="live_priced_now", label="Matches priced in play now", value=c.get("live_priced_now"),
                   at=c.get("live_last")),
        AdminCount(key="live_quotes_now", label="In-play prices held now (current book, not kept)",
                   value=c.get("live_quotes_now"), at=c.get("live_tick_last"),
                   note="in-play odds are ephemeral: the book holds the current price only and is emptied "
                        "when the match ends (revision 0068)"),
        AdminCount(key="match_states_24h", label="Match states (fixture feed), last 24 h",
                   value=c.get("match_states_24h"),
                   at=c.get("match_states_last")),
        AdminCount(key="upcoming_7d", label="Fixtures in the next 7 days", value=c.get("upcoming_7d")),
        AdminCount(key="finished_total", label="Finished fixtures stored", value=c.get("finished_total")),
        AdminCount(key="awaiting_result", label="Kicked off > 3 h ago, still scheduled",
                   value=c.get("awaiting_result"),
                   note="should fall to 0 after the next results sync"),
        AdminCount(key="predictions_24h", label="Predictions written, last 24 h", value=c.get("predictions_24h")),
        AdminCount(key="candidates_24h", label="Pick candidates evaluated, last 24 h",
                   value=c.get("candidates_24h")),
    ]
    errors = [AdminError(**r) for r in fetch_all(conn, repo.RECENT_ERRORS, {"at": moment})]
    qrows = fetch_all(conn, repo.QUALITY_COUNTS)
    quality = [AdminCount(key=f"open_{r['severity']}", label=f"Open {r['severity']} issues", value=r["n"],
                          at=r["at"]) for r in
               sorted(qrows, key=lambda r: ["critical", "error", "warning", "info"].index(r["severity"])
                      if r["severity"] in ("critical", "error", "warning", "info") else 9)]
    files = backups()
    body = AdminOverview(
        backend_version=VERSION, code_version=code_version(), schema_revision=facts.get("schema_revision"),
        database_bytes=facts.get("database_bytes"), worker=worker, quota=quota, jobs_next=jobs_next,
        migration=_sec(progress, "No backfill task was ever seeded.", status=DataStatus.NOT_AVAILABLE),
        captures=captures,
        errors=_sec(errors, "No failed, partial, aborted or interrupted run in the last 72 hours."),
        quality=quality,
        backups=_sec(files, "No backup file found in " + ", ".join(str(d) for d in _backup_dirs()) + ".",
                     status=DataStatus.NOT_AVAILABLE),
    )
    del frontend_version
    return ok(body, data_as_of=moment)


def _matchdays(conn: Conn, cs_id: int) -> dict[str, StageMatchday]:
    """PM-05-08 (BE-121): «Jornada X de Y» of each league stage of the season whose calendar is whole (``fbi.api.services.stage_matchday``)."""
    calendar = fetch_all(conn, repo.STAGE_CALENDAR, {"cs": cs_id})
    current_row = fetch_one(conn, repo.CURRENT_ROUNDS, {"cs": cs_id})
    current = [str(r) for r in current_row["rounds"]] if current_row and current_row["rounds"] else []
    return {stage: StageMatchday(current=m.current, total=m.total, basis=m.basis)
            for stage, m in stage_matchdays(calendar, current).items()}


@shared(60, stale=STALE_DAY)
def competition_table(conn: Conn, competition_id: int, *, season: int | None = None) -> Envelope[CompetitionTable | None]:
    """A competition season's tables, each kept apart and mapped to the stage it ranks (its newest
    season with a table, or the season asked): Apertura and Clausura, groups, conferences, a ranking
    of third-placed teams, an annual aggregate - never one table built from all of them. Of a season the
    provider gives none of, the ones its matches and its rulebook give (IA-514)."""
    seasons = fetch_all(conn, repo.COMPETITION_SEASONS, {"c": competition_id})
    zone_key = fetch_one(conn, repo.COMPETITION_ZONE_KEY, {"c": competition_id}) or {}
    given = [int(r["season"]) for r in seasons]
    own = computed_standings.of_season(conn, competition_id, zone_key.get("provider_league_id"), season=season, given=given)
    if own is not None:
        return _computed_table(conn, competition_id, own, given)
    chosen = next((r for r in seasons if season is None or int(r["season"]) == season), None)
    newest = None
    if chosen is not None:
        structure = load_season(conn, int(chosen["id"]))
        newest = newest_maps(conn, structure)
    if chosen is None or newest is None:
        return unavailable(None, "No league table is stored for this competition"
                                 + (f" in {season}" if season else "") + " (cups and friendlies usually have none).",
                           status=DataStatus.EMPTY)
    at, maps = newest
    rows_by_key: dict[str, list[TableRow]] = {}
    for r in standing_order.reorder(conn, fetch_all(conn, repo.COMPETITION_TABLE, {"cs": int(chosen["id"]), "at": at}), cs_id=int(chosen["id"]),
                                    at=at, league=zone_key.get("provider_league_id"), season=int(chosen["season"])):  # IA-495
        rows_by_key.setdefault(str(r["group_key"]), []).append(_table_row(r))
    map_of = {m.key: m for m in maps}
    zoned = {k: _zoned(v, league_season=_league_season(zone_key.get("provider_league_id"), chosen["season"]), key=k,
                       country=zone_key.get("country"), table=map_of.get(k),
                       pairs=_stage_pairs(structure.matches, map_of[k].stage if k in map_of else None))
             for k, v in rows_by_key.items()}  # IA-391: each row with the zone the reading tells of its side
    rows_by_key = {k: v[0] for k, v in zoned.items()}
    flat = [row for rows in rows_by_key.values() for row in rows]
    current = current_stage(structure.stages, now())
    order = {s.name: s.ordinal for s in structure.stages}
    matchdays = _matchdays(conn, int(chosen["id"])) if importance_facts_mode() == "on" else {}

    def rank(m: TableMap) -> tuple[int, int, str]:
        first = min((order.get(x, 999) for x in m.stages), default=999)
        kind = {"full": 0, "group": 1, "ranking": 2, "aggregate": 3, "other": 4}[m.kind]
        return (first if m.stages else 1000, kind, m.key)

    tables = [StandingsTable(
        key=m.key, label=m.label, stage=m.stage, stages=list(m.stages), phase=m.phase, kind=m.kind, method=m.method,
        agreement=f"{m.agree}/{m.counted}", note=m.note,
        is_current=current is not None and m.stage == current.name,
        rows=rows_by_key.get(m.key, []), zones_reviewed=zoned[m.key][1] if m.key in zoned else False,
        matchday=matchdays.get(m.stage) if m.stage and m.kind in ("full", "group") else None) for m in sorted(maps, key=rank)]
    stages = _season_stages(structure, Counter(m.stage for m in maps if m.stage is not None), current)
    body = CompetitionTable(
        competition_id=competition_id, season=int(chosen["season"]), snapshot_at=at,
        seasons=[int(r["season"]) for r in seasons], stages=stages, tables=tables, mapping_version=PHASES_VERSION,
        rows=flat)
    return ok(body, data_as_of=at)


def _season_stages(structure: Season, tables: Mapping[str, int], current: Stage | None, called: Mapping[str, str] | None = None
                   ) -> list[SeasonStage]:
    """The season's stages as its tables' page reads them; ``tables``: how many rank each. ``called``: the name of a stage the provider
    labels as something it is not (IA-514)."""
    last: dict[str, datetime] = {}
    for match in structure.matches:
        if match.finished and (match.stage not in last or match.kickoff > last[match.stage]):
            last[match.stage] = match.kickoff
    names = called or {}
    return [SeasonStage(name=names.get(s.name, s.name), phase=phase_of(names[s.name]) if s.name in names else s.phase, kind=s.kind,
                        first_kickoff=s.first_kickoff, last_kickoff=s.last_kickoff, fixtures=s.fixtures, finished=s.finished,
                        last_finished=last.get(s.name), tables=tables.get(s.name, 0), is_current=current is not None and s.name == current.name)
            for s in structure.stages]


def _computed_table(conn: Conn, competition_id: int, own: computed_standings.Computed, given: Sequence[int]) -> Envelope[CompetitionTable | None]:
    """IA-514: the season's tables from its matches and its rulebook, in the shape of the provider's."""
    structure = load_season(conn, own.cs_id)
    current = current_stage(structure.stages, now())
    matchdays = _matchdays(conn, own.cs_id) if importance_facts_mode() == "on" else {}
    tables = [x.table.model_copy(update={"is_current": current is not None and x.stage == current.name, "matchday": matchdays.get(x.stage)})
              for x in own.tables]
    called = {x.stage: x.table.stage for x in own.tables if x.table.stage is not None and x.table.stage != x.stage}
    at = now()
    return ok(CompetitionTable(
        competition_id=competition_id, season=own.season, snapshot_at=at, seasons=sorted({own.season, *given}, reverse=True),
        stages=_season_stages(structure, Counter(x.stage for x in own.tables), current, called), tables=tables,
        mapping_version=PHASES_VERSION, computed=True, rows=[row for t in tables for row in t.rows]), data_as_of=at)


def _split(r: Row, side: str) -> TableSplit | None:
    if r.get(f"{side}_played") is None:
        return None
    return TableSplit(**{k: r.get(f"{side}_{k}") for k in ("played", "wins", "draws", "losses", "goals_for",
                                                          "goals_against")})


def _table_row(r: Row) -> TableRow:
    return TableRow(rank=r["rank"], team_id=r["team_id"], team=r["team"], played=r["played"], wins=r["wins"],
                    draws=r["draws"], losses=r["losses"], goals_for=r["goals_for"], goals_against=r["goals_against"],
                    points=r["points"], form=r["form"], group=r["group"], team_logo=r["team_logo"],
                    goals_diff=r["goals_diff"], description=r["description"], zone_status=r["zone_status"],
                    home=_split(r, "home"), away=_split(r, "away"))
