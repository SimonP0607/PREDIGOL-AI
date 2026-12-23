"""What each circumstance the chronicle tells adds to the model that would read it - the measurement of the owner's second axis, step 11
(protocol ``context-ab-v3``, ``fbi.research.context_ab``).

    python -m scripts.context_ab run --since D [--until D] [--out FILE.json] [--observations FILE.jsonl] [--limit N]
                                                 # the test: for every circumstance, does the model that reads it score better?
                                                 # each verdict is arithmetic fixed before the run: promising / harmful / inconclusive
    python -m scripts.context_ab replay --observations FILE.jsonl [--out FILE.json]
                                                 # the same test on a sample a run left behind: no database is read

For every finished match of the window with the feature set production read and a whole calendar on both sides (``rest-v1``), the
circumstances are made by the chronicle's OWN code from data as of kick-off: the calendar of each side (``packet._calendar_notes``),
its line-ups (``PacketBuilder._rotation``), how far from its own ground it plays and has just played (``PacketBuilder._trips``), its formations (``fbi.intel.tactics``), the table of the match's stage and the results
behind it (``PacketBuilder._standings``) - and then the facts the story would tell (``story.calendar_facts``, ``formation_facts``,
``record_facts``, ``rival_facts``). A match carries a circumstance exactly when its chronicle would have told it.

It reads and nothing else: the connection is read-only, no model is trained that production reads, no pick, price, page or chronicle
changes. ``promising`` promotes nothing - using a circumstance in a forecast or a pick is the seventh axis and needs its own gate.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections import Counter
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import psycopg

from fbi.ai import context as ctx
from fbi.ai import packet
from fbi.api.services import story
from fbi.catalog.neutral_store import rule_in_force
from fbi.competitions import team_calendar as tc
from fbi.core.clock import now
from fbi.core.config import settings
from fbi.features.data import load_matches
from fbi.features.engine import FEATURE_VERSION
from fbi.features.store import load_feature_matrix
from fbi.intel import tactics
from fbi.models.families import MNLOGIT_SOURCE_FEATURES
from fbi.research import context_ab
from fbi.research.context_ab import Observation
from fbi.research.rest_features import side_rest
from scripts.calendar_features import calendars

Say = Callable[[str], None]
SIDES = ("home", "away")
OF_A_SIDE: Mapping[str, str] = {"busy": story.CALENDAR_BUSY_CODE, "run": story.CALENDAR_RUN_CODE, "next": story.CALENDAR_NEXT_CODE,
                                "rotation": story.CALENDAR_ROTATION_CODE, "formation": story.FORMATION_CODE,
                                "trip": story.CALENDAR_TRIP_CODE, "came": story.CALENDAR_CAME_CODE}
"""Circumstance -> the fact of the story a side carries it by."""


def _day(text: str | None) -> datetime | None:
    return None if text is None else datetime.fromisoformat(text).replace(tzinfo=UTC)


def next_played(cal: tc.TeamCalendar, kickoff: datetime) -> tc.Match | None:
    """The side's first match after ``kickoff`` within the week, played since or still to be played - looking back, the next match
    is the one it went on to play (``TeamCalendar.next_after`` knows only what is still to be played)."""
    later = sorted((m for m in cal.matches if kickoff < m.kickoff_at <= kickoff + tc.AHEAD
                    and m.status_group in ("finished", "scheduled", "live")), key=lambda m: m.kickoff_at)
    return later[0] if later else None


def content_of(conn: psycopg.Connection[Any], builder: packet.PacketBuilder, f: dict[str, Any],
               cals: Mapping[str, tc.TeamCalendar]) -> dict[str, Any]:
    """The blocks of a packet the circumstances are read from, as of the match's kick-off, each side's calendar being whole."""
    kickoff: datetime = f["kickoff_at"]
    content: dict[str, Any] = {"fixture": {side: {"id": int(f[f"{side}_team_id"]), "name": f[f"{side}_name"]} for side in SIDES}}
    schedule: dict[str, Any] = {}
    notes: dict[str, Any] = {"version": packet.CALENDAR_NOTES}
    for side in SIDES:
        cal = cals[side]
        rest = cal.rest_days(kickoff)
        schedule[side] = {"rest_days": rest, "matches_last_7d": len(cal.played_within(kickoff, tc.WEEK)),
                          "matches_last_14d": len(cal.played_within(kickoff, tc.FORTNIGHT))}
        notes[side] = packet._calendar_notes(cal.played_before(kickoff), next_played(cal, kickoff), kickoff, at_home=side == "home",
                                             whole=True, league=f.get("provider_league_id"), competition=f.get("competition"))
        if rest is not None and rest <= packet.ROTATION_REST:
            rotation = builder._rotation(int(f[f"{side}_team_id"]), kickoff, kickoff)
            if rotation is not None:
                notes[side]["rotation"] = rotation
            previous = cal.previous(kickoff)
            if previous is not None and (came := builder._came(previous, kickoff)) is not None:
                notes[side]["came"] = {**came, "days": rest, "competition": previous.competition}
    for side, trip in builder._trips(int(f["id"]), kickoff).items():
        notes[side]["trip"] = trip.as_dict()
    schedule["calendar"] = {"complete": True, "home": {"complete": True}, "away": {"complete": True}}
    schedule["flags"] = ctx.rest_flags(schedule["home"]["rest_days"], schedule["away"]["rest_days"])
    content["schedule"], content["calendar_notes"] = schedule, notes
    standings, stakes, _effect, moves, _certain, _least, games, record, _lately = builder._standings(f, kickoff, [], [])
    content["standings"], content["stakes"] = standings, stakes
    for key, block in (("table_moves", moves), ("table_games", games), ("table_record", record)):
        if block is not None:
            content[key] = block
    content["dossier"] = {"tactics": {side: {"formations": tactics.formations(
        tactics.played_by(conn, int(f[f"{side}_team_id"]), kickoff=kickoff, at=kickoff, with_events=False))} for side in SIDES}}
    return content


def inputs_of(content: Mapping[str, Any]) -> dict[str, float | None]:
    """The input of each circumstance of the protocol for a match with these blocks: what its chronicle would have told."""
    facts = [*story.calendar_facts(content), *story.formation_facts(content), *story.record_facts(content), *story.rival_facts(content)]

    def flag(code: str, side: str) -> float:
        return 1.0 if any(f.code == code and f.section == side for f in facts) else 0.0

    out: dict[str, float | None] = {name: flag(code, "home") - flag(code, "away") for name, code in OF_A_SIDE.items()}
    rest = next((f for f in facts if f.code == story.CALENDAR_REST_CODE), None)
    out["short_rest"] = 0.0 if rest is None or rest.params.get("days") == rest.params.get("rival_days") else \
        1.0 if rest.section == "home" else -1.0
    told = {f.section: f for f in facts if f.code == story.RECORD_CODE}
    rows = content.get("standings") or {}

    def edge(side: str) -> float | None:
        f, row = told.get(side), rows.get(side) or {}
        played, points = row.get("played"), row.get("points")
        if f is None or not played or points is None:
            return None
        return float(f.params["points"]) / float(f.params["played"]) - float(points) / float(played)

    home, away = edge("home"), edge("away")
    out["record"] = None if home is None or away is None else round(home - away, 4)
    out["rivals"] = 1.0 if any(f.code == story.RIVALS_CODE for f in facts) else 0.0
    return out


def build(conn: psycopg.Connection[Any], *, since: datetime, until: datetime, at: datetime, say: Say | None = None,
          limit: int | None = None) -> tuple[list[Observation], dict[str, Any]]:
    """The observations of the window and how the sample came to be (finished, with features, with whole calendars, read)."""
    finished = [m for m in load_matches(conn) if m.has_result and since <= m.kickoff_at < until]
    features = load_feature_matrix(conn, version=FEATURE_VERSION, fixture_ids=[m.fixture_id for m in finished])
    held = [m for m in finished if m.fixture_id in features]
    if say:
        say(f"{len(finished)} finished matches, {len(held)} with a stored feature set; reading the calendar of their teams")
    teams = calendars(conn, (t for m in held for t in (m.home_team_id, m.away_team_id)), at=at, since=since, until=until)
    whole = [m for m in held if side_rest(teams[m.home_team_id], m.kickoff_at).whole and side_rest(teams[m.away_team_id], m.kickoff_at).whole]
    if say:
        say(f"{len(whole)} with a whole calendar on both sides; reading their tables, results and line-ups as of kick-off"
            + ("" if limit is None else f" (only the newest {limit})"))
    n_whole = len(whole)
    if limit is not None:
        whole = whole[-limit:]
    builder, rule = packet.PacketBuilder(conn), rule_in_force(conn)
    observations: list[Observation] = []
    failed: Counter[str] = Counter()
    started = time.monotonic()
    for i, m in enumerate(whole, 1):
        try:
            with conn.transaction():
                f = packet._row(conn, packet.FIXTURE_SQL, {"fixture": m.fixture_id, "rule": rule})
                if f is None:
                    failed["no_fixture"] += 1
                    continue
                content = content_of(conn, builder, f, {"home": teams[m.home_team_id], "away": teams[m.away_team_id]})
        except psycopg.Error as exc:
            failed[type(exc).__name__] += 1
            continue
        assert m.settle_home is not None and m.settle_away is not None
        outcome = 0 if m.settle_home > m.settle_away else 1 if m.settle_home == m.settle_away else 2
        observations.append(Observation(m.fixture_id, m.kickoff_at, outcome, features[m.fixture_id][1], inputs_of(content)))
        if say and i % 500 == 0:
            say(f"  {i} of {len(whole)} read ({time.monotonic() - started:.0f} s)")
    coverage = {"finished": len(finished), "with_features": len(held), "with_whole_calendars": n_whole, "read": len(observations),
                "not_read": dict(failed), "seconds": round(time.monotonic() - started, 1)}
    return observations, coverage


def observation_record(o: Observation) -> dict[str, Any]:
    """A match of the sample as a line of the file a run leaves behind: what production's model read of it and its circumstances."""
    return {"fixture_id": o.fixture_id, "kickoff_at": o.kickoff_at.isoformat(), "outcome": o.outcome,
            "values": {k: o.values.get(k) for k in MNLOGIT_SOURCE_FEATURES}, "inputs": dict(o.inputs)}


def observation_of(record: Mapping[str, Any]) -> Observation:
    """The match a line of that file is."""
    return Observation(int(record["fixture_id"]), datetime.fromisoformat(record["kickoff_at"]), int(record["outcome"]),
                       dict(record["values"]), dict(record["inputs"]))


def result_lines(result: context_ab.Result, coverage: Mapping[str, Any]) -> list[str]:
    came = (f"sample: {coverage['read']} matches of {coverage['replayed_from']}" if "replayed_from" in coverage else
            f"sample: {coverage['finished']} finished matches, {coverage['with_features']} with the feature set production read, "
            f"{coverage['with_whole_calendars']} with a whole calendar on both sides, {coverage['read']} read")
    lines = [f"protocol {context_ab.PROTOCOL}", came,
             f"{result.n_tested} predicted in {result.blocks} walk-forward blocks"
             + ("" if result.loss_reference is None else f"; production's log loss {result.loss_reference:.5f}")]
    for f in result.findings:
        lines.append(f"{f.circumstance}: {f.verdict.upper()} - {f.why}")
        lines.append(f"    carried by {f.in_sample} matches of the sample; its arm was asked of {f.asked} matches, {f.flagged} of which "
                     f"carry it")
        if f.pair is not None:
            p = f.pair
            lines.append(f"    change in log loss {p.diff:+.5f}, family interval [{p.lo:+.5f}, {p.hi:+.5f}], 95% [{p.lo95:+.5f}, "
                         f"{p.hi95:+.5f}]; the sample would show {p.minimum_detectable:.5f} with 80% power")
        if f.carried is not None:
            c = f.carried
            what = "draws" if f.circumstance in context_ab.OF_THE_MATCH else "points a match of the side that carries it"
            lines.append(f"    {what}: {c.actual:.3f} against {c.expected:.3f} expected, {c.diff:+.3f} [{c.lo95:+.3f}, {c.hi95:+.3f}] "
                         f"over {c.n} matches (a description, not a verdict)")
    return lines


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("run", "replay"))
    ap.add_argument("--since", help="run: first kick-off of the finished matches (YYYY-MM-DD, UTC)")
    ap.add_argument("--until", help="run: kick-offs before this date (YYYY-MM-DD, UTC); default: now")
    ap.add_argument("--out", type=Path, help="also write the result as JSON")
    ap.add_argument("--limit", type=int, help="run: only the newest N matches of the sample (a rehearsal: the verdicts need the whole window)")
    ap.add_argument("--observations", type=Path, help="run: also write the sample, one match a line (JSON); replay: the sample to test")
    args = ap.parse_args(argv)

    def say(msg: str) -> None:
        print(msg, file=sys.stderr, flush=True)

    if args.command == "replay":
        if args.observations is None:
            print("replay needs --observations FILE.jsonl", file=sys.stderr)
            return 2
        with args.observations.open(encoding="utf-8") as handle:
            observations = [observation_of(json.loads(line)) for line in handle if line.strip()]
        coverage: dict[str, Any] = {"replayed_from": args.observations.name, "read": len(observations)}
        window: dict[str, Any] = {}
    else:
        at = now()
        since, until = _day(args.since), _day(args.until) or at
        if since is None:
            print("run needs --since YYYY-MM-DD", file=sys.stderr)
            return 2
        with psycopg.connect(settings.database.psycopg_url) as conn:
            conn.read_only = True
            observations, coverage = build(conn, since=since, until=until, at=at, say=say, limit=args.limit)
        window = {"since": since.isoformat(), "until": until.isoformat(), "at": at.isoformat()}
        if args.observations is not None:
            with args.observations.open("w", encoding="utf-8") as handle:
                for o in observations:
                    handle.write(json.dumps(observation_record(o), sort_keys=True) + "\n")
            say(f"{len(observations)} matches written to {args.observations}")
    result = context_ab.run(observations)
    if args.out is not None:
        args.out.write_text(json.dumps({**result.as_dict(), "window": window, "coverage": coverage}, indent=2, sort_keys=True),
                            encoding="utf-8")
    print("\n".join(result_lines(result, coverage)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
