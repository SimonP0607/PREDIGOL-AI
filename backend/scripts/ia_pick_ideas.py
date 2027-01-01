"""The picks that are born from the reading of their match (IA-635, ``fbi.picks.ideas``). Read only: it writes nothing and asks nobody anything.

    python -m scripts.ia_pick_ideas dry [--hours 48] [--limit 60] [--skip 0] [--fixture ID] [--counts] [--json]
        what each match of the next hours would give right now, before the switch is on: its ideas, its reasons, its price and, where there is a pick, its words
    python -m scripts.ia_pick_ideas past [--days 14] [--limit 300] [--skip 0] [--counts] [--json]
        the same over matches already played, each read five minutes before it began: how many come out, how they read and what became of them. It is a simulation: it
        counts for no measurement and moves no threshold (the protocol says so)
    python -m scripts.ia_pick_ideas kept [--days 3] [--json]
        the picks kept, with their life and their result
    python -m scripts.ia_pick_ideas criteria [--days 14]
        what the axis is closed with, asked of the picks kept: nothing told twice, the page's number, the ten answers, the reasons, the line-ups and the chronicle
    python -m scripts.ia_pick_ideas pages [--fixture ID] [--limit 70] [--days N]
        what the parts of the page of the matches about to be played do not say alike, asked now (IA-650, ``fbi.api.audits.one_account``); with ``--days``, what the looks of
        the worker have kept of the last N days: how many there were, what they compared and each difference with how long it lasted
    python -m scripts.ia_pick_ideas progress
        how many picks of each protocol there are: how many, never how they go
    python -m scripts.ia_pick_ideas look [--counts] [--second]
        the registered look (``SA-IA712-IDEAS2``; with ``--counts``, that of the corners, the cards and the shots: ``SA-IA636-COUNTS``); it refuses until its sample is there

With ``--counts``, the corners, the cards and the shots too. With ``--json`` each match is a line, with everything a pick keeps of why it is one. The connection is READ ONLY with a 95-second statement timeout. Exit 0 when it
ran, 1 when the protocol does not allow the look yet, 2 when it cannot.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections import Counter
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any, Final

import psycopg
from psycopg.rows import dict_row

from fbi.api.audits import one_account
from fbi.api.repositories import Conn
from fbi.core.config import settings
from fbi.market.eligibility import CORE
from fbi.picks.ideas import answers, criteria, job, measure, store, units, words
from fbi.picks.ideas import catalogue as cat
from fbi.picks.ideas.choose import Choice
from fbi.picks.ideas.measure import Settled
from fbi.picks.ideas.sheet import Sheet
from fbi.picks.settlement import Status, market_outcome
from fbi.research import protocol

OK, NOT_YET, CANNOT = 0, 1, 2
READ_ONLY: Final = "-c default_transaction_read_only=on -c statement_timeout=95000 -c TimeZone=UTC"
SINCE: Final = datetime(2026, 12, 30, 5, tzinfo=UTC)
"""The first pick the protocol reads: midnight in Bogotá of 30-dic-2026."""
BOGOTA: Final = timedelta(hours=-5)
BEFORE: Final = timedelta(minutes=5)

AHEAD_SQL: Final = """
SELECT f.id, f.kickoff_at FROM core.fixtures f
 WHERE f.status_group = 'scheduled' AND f.kickoff_at > %(at)s AND f.kickoff_at <= %(until)s AND (%(only)s::bigint IS NULL OR f.id = %(only)s)
   AND EXISTS (SELECT 1 FROM ai.match_packets p WHERE p.fixture_id = f.id) ORDER BY f.kickoff_at, f.id LIMIT %(limit)s OFFSET %(skip)s
"""
PAST_SQL: Final = """
SELECT f.id, f.kickoff_at, r.reg_goals_home AS home, r.reg_goals_away AS away FROM core.fixtures f JOIN core.fixture_results r ON r.fixture_id = f.id
 WHERE f.status_short = 'FT' AND f.kickoff_at >= %(since)s AND f.kickoff_at < %(until)s AND r.reg_goals_home IS NOT NULL AND r.reg_goals_away IS NOT NULL
   AND EXISTS (SELECT 1 FROM ai.match_packets p WHERE p.fixture_id = f.id AND p.as_of < f.kickoff_at)
 ORDER BY f.kickoff_at DESC, f.id LIMIT %(limit)s OFFSET %(skip)s
"""
KEPT_SQL: Final = """
SELECT p.id, p.version, p.known_at, p.idea, p.scope, p.band, p.odds, p.second_odds, p.p_page, p.p_houses, p.content, th.name AS home, ta.name AS away, f.kickoff_at,
       last.event, last.moved_by, last.reason, res.status, res.profit_units, res.closing_fair
  FROM intel.idea_picks p JOIN core.fixtures f ON f.id = p.fixture_id JOIN core.teams th ON th.id = f.home_team_id JOIN core.teams ta ON ta.id = f.away_team_id
  JOIN LATERAL (SELECT * FROM intel.idea_pick_events x WHERE x.pick_id = p.id ORDER BY x.at DESC, x.id DESC LIMIT 1) last ON true
  LEFT JOIN LATERAL (SELECT * FROM intel.idea_pick_results x WHERE x.pick_id = p.id ORDER BY x.settled_at DESC, x.id DESC LIMIT 1) res ON true
 WHERE p.version = ANY(%(versions)s) AND p.known_at >= %(since)s ORDER BY p.id
"""


def summed(c: Choice, s: Sheet) -> dict[str, Any]:
    """One idea of a match in a line, with why it gave no pick as the page would say it."""
    p = c.price
    return {"idea": c.idea.name, "label": words.idea(c.idea, s.home, s.away)[0], "outcome": c.outcome, "why_not": c.why_not,
            "why": None if c.why_not is None else words.why_not(store.as_row(c))[0], "for": list(c.reading.layers_for), "against": list(c.reading.layers_against),
            "reasons": [f"{s.code}{'*' * (s.weight - 1)}" for s in c.reading.ordered()], "contrary": [s.code for s in c.reading.speaks_against], "confirmed": c.reading.confirmed,
            **({} if p is None else {"market": p.market, "selection": p.selection, "line": float(p.line), "odds": float(p.odds), "second": None if p.second is None else float(p.second),
                                     "books": p.books, "page": p.page, "houses": p.houses, "band": c.band, "evidence": c.evidence, "strength": c.strength, "unmet": list(c.unmet)})}


def looked(conn: Conn, fixture_id: int, at: datetime, *, counted: bool = False) -> dict[str, Any] | None:
    """A match read at a moment, with everything it would give; None when there is nothing to read."""
    begun = time.monotonic()
    seen = job.look(conn, fixture_id, at=at, counted=counted)
    if seen is None:
        return None
    s = seen.sheet
    picks = [{"idea": c.idea.name, "outcome": c.outcome, "unbacked": answers.unbacked(kept), "content": {**kept, "stake": units.weigh(c, s, seen.board).kept()}}
             for c in seen.choices if c.outcome != "sin_pick" for kept in (answers.content(c, s),)]
    return {"fixture": fixture_id, "home": s.home, "away": s.away, "competition": s.competition, "kickoff": s.kickoff_at.isoformat(), "read_at": at.isoformat(), "kind": s.kind,
            "has_stats": s.has_stats, "lineups": s.lineups, "looked": sorted(s.looked), "ideas": [summed(c, s) for c in seen.choices], "picks": picks,
            "seconds": round(time.monotonic() - begun, 2)}


def holds(idea: Mapping[str, Any]) -> bool:
    """Whether there is a reading in an idea: two layers for it and more than against it."""
    return len(idea["for"]) >= cat.MIN_LAYERS and len(idea["against"]) < len(idea["for"])


def counted(matches: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """What a set of matches gives: how many hold an idea, how many end in a pick and why the others do not."""
    ideas = [i for m in matches for i in m["ideas"]]
    held = [i for i in ideas if holds(i)]
    picks = [p for m in matches for p in m["picks"]]
    given = [i for i in ideas if i["outcome"] == "pick"]
    return {"matches": len(matches), "with_stats": sum(m["has_stats"] for m in matches), "ideas_that_hold": len(held), "given": len(given),
            "matches_with_a_pick": sum(any(i["outcome"] == "pick" for i in m["ideas"]) for m in matches), "studied": sum(i["outcome"] == "estudio" for i in ideas),
            "by_idea": dict(Counter(i["idea"] for i in given)), "by_band": dict(Counter(i["band"] for i in given)), "by_evidence": dict(Counter(i["evidence"] for i in given)),
            "why_not": dict(Counter(i["why_not"] for i in ideas if i["why_not"]).most_common()),
            "why_not_of_those_that_hold": dict(Counter(i["why_not"] for i in held if i["why_not"]).most_common()),
            "reasons": dict(Counter(r.rstrip("*") for i in held for r in i["reasons"]).most_common()),
            "sentences": dict(Counter(len(p["content"]["text"]) for p in picks)), "unbacked": [p["unbacked"] for p in picks if p["unbacked"]],
            "seconds": round(sum(m["seconds"] for m in matches), 1)}


def simulated(matches: Sequence[Mapping[str, Any]]) -> list[Settled]:
    """The picks that matches already played would have given five minutes before they began, graded; a push counts for nothing. Without a closing price: theirs was it."""
    out: list[Settled] = []
    for m in matches:
        for i in m["ideas"]:
            if i["outcome"] != "pick":
                continue
            if i["market"] not in CORE:
                continue  # a score does not say how many corners there were
            status = market_outcome(i["market"], i["selection"], Decimal(str(i["line"])), *m["score"])
            if status in (Status.WIN, Status.LOSS):
                day = (datetime.fromisoformat(m["kickoff"]) + BOGOTA).date()
                out.append(Settled(len(out), day, i["idea"], i["band"], i["evidence"], len(i["for"]), i["confirmed"], True, i["page"], i["houses"], i["odds"], i["second"],
                                   status == Status.WIN, None))
    return out


def settled(rows: Sequence[Mapping[str, Any]]) -> list[Settled]:
    """The kept picks whose match is over, won or lost, as the protocol reads them."""
    return [Settled(int(r["id"]), (r["known_at"] + BOGOTA).date(), str(r["idea"]), str(r["band"]), str(r["content"]["evidence"]), len(r["content"]["layers_for"]),
                    any(x["confirmed"] for x in r["content"]["reasons"]), r["event"] in store.STANDING, float(r["p_page"]), _float(r["p_houses"]), float(r["odds"]),
                    _float(r["second_odds"]), r["status"] == Status.WIN, _float(r["closing_fair"]))
            for r in rows if r["scope"] == "pick" and r["status"] in (Status.WIN, Status.LOSS)]


def _float(x: Any) -> float | None:
    return None if x is None else float(x)


def progress(rows: Sequence[Mapping[str, Any]], protocol: str = measure.PROTOCOL) -> dict[str, Any]:
    """How many of a protocol's picks there are, and nothing of how they go."""
    done = settled(rows)
    with_close = [r for r in done if r.closing is not None]
    return {"protocol": protocol, "given": sum(r["scope"] == "pick" for r in rows), "settled": len(done), "with_close": len(with_close), "days": len({r.day for r in with_close}),
            "needs": {"picks": list(measure.LOOKS), "days": measure.MIN_DAYS}}


def _rows(conn: psycopg.Connection[Any], sql: str, params: Mapping[str, Any]) -> list[dict[str, Any]]:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(sql, params)
        return cur.fetchall()


def over(conn: psycopg.Connection[Any], rows: Sequence[Mapping[str, Any]], at: datetime | None, *, counted: bool = False) -> list[dict[str, Any]]:
    """Each match read at ``at``, or five minutes before it began; one that cannot be read is told and does not stop the others."""
    out = []
    for r in rows:
        try:
            with conn.transaction():
                found = looked(conn, int(r["id"]), at or r["kickoff_at"] - BEFORE, counted=counted)
        except job.UNREADABLE as exc:
            print(f"-- {r['id']}: {type(exc).__name__}: {str(exc)[:160]}", file=sys.stderr)
            continue
        if found is not None:
            out.append(found if at is not None else {**found, "score": [int(r["home"]), int(r["away"])]})
    return out


def _print(body: Any) -> None:
    print(json.dumps(body, ensure_ascii=False, default=str))


def tell(m: Mapping[str, Any]) -> str:
    """A match for a person to read."""
    lines = [f"\n{m['home']} - {m['away']}{' ' + '-'.join(map(str, m['score'])) if 'score' in m else ''} · {m['competition']} · {m['kickoff']}{' · con alineaciones' if m['lineups'] else ''}"]
    for i in m["ideas"]:
        if holds(i) or i["outcome"] != "sin_pick":
            priced = "" if "market" not in i else f" · {i['market']} {i['selection']} {i['line']:g} a {i['odds']} ({i['books']} casas; página {i['page']}, casas {i['houses']})"
            why = "" if i["why_not"] is None else f" · {i['why']}"
            lines.append(f"  {i['idea']}: {i['outcome']}{why} · a favor {'+'.join(i['for'])} · en contra {'+'.join(i['against']) or 'nada'} · {', '.join(i['reasons'])}{priced}")
    for p in m["picks"]:
        said = p["content"]["pick"]
        lines.append(f"  >> {said['es']} a {said['odds']} (mínima {said['least']}, {said['pct']} %)\n     {' '.join(s['es'] for s in p['content']['text'])}")
        if p["unbacked"]:
            lines.append(f"  !! números sin respaldo: {p['unbacked']}")
    return "\n".join(lines)


def _of_matches(conn: psycopg.Connection[Any], args: argparse.Namespace, at: datetime) -> int:
    ahead = args.what == "dry"
    rows = _rows(conn, AHEAD_SQL, {"at": at, "until": at + timedelta(hours=args.hours), "only": args.fixture, "limit": args.limit, "skip": args.skip}) if ahead else \
        _rows(conn, PAST_SQL, {"since": at - timedelta(days=args.days), "until": at - timedelta(hours=3), "limit": args.limit, "skip": args.skip})
    matches = over(conn, rows, at if ahead else None, counted=args.counts)
    for m in matches:
        if args.json:
            _print(m)
        elif any(holds(i) for i in m["ideas"]):
            print(tell(m))
    _print({"asked": len(rows), **counted(matches)})
    if not ahead:
        done = simulated(matches)
        _print({"simulated": measure.summary(done, seed=1), "by_idea": measure.by(done, lambda r: r.idea, seed=1), "by_band": measure.by(done, lambda r: r.band, seed=1),
                "by_evidence": measure.by(done, lambda r: r.evidence, seed=1)})
    return OK


def _of_kept(rows: Sequence[Mapping[str, Any]], as_json: bool) -> int:
    for r in rows:
        line = {"id": r["id"], "match": f"{r['home']} - {r['away']}", "kickoff": r["kickoff_at"], "scope": r["scope"], "said": r["content"]["pick"]["es"], "odds": r["odds"],
                "pct": r["content"]["pick"]["pct"], "evidence": r["content"]["evidence"], "last": [r["event"], r["moved_by"], r["reason"]], "result": r["status"], "profit": r["profit_units"]}
        if as_json:
            _print({**line, "content": r["content"]})
        else:
            print(" · ".join(str(v) for v in line.values()))
    return OK


LOOKS_SQL: Final = """
SELECT c.checked_at, c.rule, c.n_checked, c.n_violations, c.examples FROM intel.audit_checks c
 WHERE c.version = %(version)s AND c.checked_at >= %(since)s ORDER BY c.checked_at, c.id
"""


def _of_pages(conn: Conn, args: argparse.Namespace, at: datetime) -> int:
    """What a look finds now, or what the looks of the last days have kept."""
    if args.days is None:
        found = one_account.look(conn, at=at, clock=time.monotonic, fixture_ids=None if args.fixture is None else [args.fixture], most=args.limit)
        _print({**found.as_log(), "compared": dict(found.checked)})
        for what, line in one_account.lines(conn, found):
            print(f"{line['match']} {line['home']} - {line['away']} · {what} · {line['es']}")
        return OK
    rows = _rows(conn, LOOKS_SQL, {"version": one_account.VERSION, "since": at - timedelta(days=args.days)})
    looks = {r["checked_at"] for r in rows}
    matches = {m for r in rows if r["rule"] == one_account.SEEN for m in r["examples"]}
    checked: Counter[str] = Counter()
    apart: dict[str, tuple[str, dict[str, Any], datetime]] = {}
    for r in rows:
        if r["rule"] != one_account.SEEN:
            checked[r["rule"]] += r["n_checked"]
            apart.update({x["key"]: (r["rule"], x, r["checked_at"]) for x in r["examples"]})
    _print({"looks": len(looks), "matches": len(matches), "compared": dict(checked), "differences": len(apart)})
    for what, x, last in sorted(apart.values(), key=lambda v: v[2] - datetime.fromisoformat(v[1]["since"]), reverse=True):
        minutes = int((last - datetime.fromisoformat(x["since"])).total_seconds() // 60)
        print(f"{x['match']} {x['home']} - {x['away']} · {what} · {minutes} min · {x['es']}")
    return OK


PROTOCOLS: Final = {cat.VERSION: measure.PROTOCOL, cat.COUNTS_VERSION: measure.COUNTS_PROTOCOL}
"""Each catalogue in force is measured by its own. The one of ``ideas-v1`` is closed (``measure.CLOSED``): its picks are counted and not looked at."""


def _the_look(rows: Sequence[Mapping[str, Any]], *, second: bool, version: str = cat.VERSION) -> int:
    done, plan = settled(rows), protocol.require(PROTOCOLS[version])
    try:
        said = measure.verdict(done, seed=plan.seed, taken=int(second), protocol=plan.key)
    except LookupError as exc:
        print(exc)
        return NOT_YET
    _print({"stamp": protocol.stamp(plan.key), **said, "by_idea": measure.by(done, lambda r: r.idea, seed=plan.seed), "by_band": measure.by(done, lambda r: r.band, seed=plan.seed),
            "by_evidence": measure.by(done, lambda r: r.evidence, seed=plan.seed), "stood": measure.by(done, lambda r: r.stood, seed=plan.seed),
            "with_a_confirmed_fact": measure.by(done, lambda r: r.confirmed, seed=plan.seed)})
    return OK


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="what", required=True)
    dry, past, kept, asked = sub.add_parser("dry"), sub.add_parser("past"), sub.add_parser("kept"), sub.add_parser("criteria")
    dry.add_argument("--hours", type=int, default=48)
    dry.add_argument("--fixture", type=int)
    past.add_argument("--days", type=int, default=14)
    kept.add_argument("--days", type=int, default=3)
    asked.add_argument("--days", type=int, default=14)
    for p, limit in ((dry, 60), (past, 300)):
        p.add_argument("--limit", type=int, default=limit)
        p.add_argument("--skip", type=int, default=0)
        p.add_argument("--counts", action="store_true")
    for p in (dry, past, kept):
        p.add_argument("--json", action="store_true")
    pages = sub.add_parser("pages")
    pages.add_argument("--fixture", type=int)
    pages.add_argument("--limit", type=int, default=70)
    pages.add_argument("--days", type=int)
    sub.add_parser("progress")
    look = sub.add_parser("look")
    look.add_argument("--second", action="store_true")
    look.add_argument("--counts", action="store_true")
    args = ap.parse_args(argv)
    at = datetime.now(UTC)
    with psycopg.connect(settings.database.psycopg_url, options=READ_ONLY) as conn:
        if args.what in ("dry", "past"):
            return _of_matches(conn, args, at)
        if args.what == "criteria":
            _print(criteria.of(conn, since=at - timedelta(days=args.days), at=at))
            return OK
        if args.what == "pages":
            return _of_pages(conn, args, at)
        rows = _rows(conn, KEPT_SQL, {"versions": list(cat.GIVEN), "since": at - timedelta(days=args.days) if args.what == "kept" else SINCE})
    if args.what == "kept":
        return _of_kept(rows, args.json)
    of = {v: [r for r in rows if r["version"] == v] for v in cat.GIVEN}
    if args.what == "progress":
        for version, key in {**PROTOCOLS, cat.FIRST: f"{measure.CLOSED} (cerrado el 1-ene-2027 sin mirarse)"}.items():
            _print(progress(of[version], key))
        return OK
    version = cat.COUNTS_VERSION if args.counts else cat.VERSION
    return _the_look(of[version], second=args.second, version=version)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except psycopg.OperationalError as exc:
        print(f"no se pudo leer la base: {type(exc).__name__}", file=sys.stderr)
        sys.exit(CANNOT)
