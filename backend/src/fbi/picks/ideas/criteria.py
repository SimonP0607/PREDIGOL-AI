"""What the owner's seventh axis is closed with (IA-635), asked of the picks that were kept and not of the code that made them:

    repeated     no idea told twice in a match, and no two picks that say the contrary of one another
    page         every pick with the page's own number, asked again of the page as it was at that moment
    answers      every pick with its ten answers, and every number of its words in its data
    reasons      every pick with reasons of two layers or more, and with what goes against it written
    lineups      the picks of the matches whose official line-ups came in, looked at with them (his 95 %)
    chronicle    no pick that says the contrary of «Qué puede esperarse» of the chronicle as a reader sees it

Read only. Each answers how many it asked, how many it found right and which ones it did not, so that whoever reads it can go and look.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any, Final

from fbi.api.repositories import Conn, fetch_all
from fbi.api.services import reading as reading_service
from fbi.core import side_names
from fbi.picks.ideas import answers, prices
from fbi.picks.ideas.catalogue import BY_NAME
from fbi.picks.ideas.store import STANDING
from fbi.statmath import formulas as fx

LINEUPS_AT_LEAST: Final = 0.95
NOTICE: Final = timedelta(minutes=15)
"""How long before kick-off the two official line-ups have to be known for a pick to be asked whether it was looked at with them: what a pass takes to come round
(``job.EVERY_MINUTES``). Until IA-653 only the matches with a packet built after them were asked, and the ones nobody had looked at again were not even counted."""

PICKS_SQL: Final = """
SELECT p.id, p.fixture_id, p.idea, p.family, p.market_key, p.selection, p.line, p.p_page, p.known_at, p.content, f.kickoff_at, th.name AS home, ta.name AS away, th.is_national AS national,
       (SELECT jsonb_agg(jsonb_build_object('at', x.at, 'event', x.event, 'lineups', x.detail->'lineups') ORDER BY x.at, x.id) FROM intel.idea_pick_events x
         WHERE x.pick_id = p.id) AS life,
       (SELECT count(*) FROM core.fixture_lineups l WHERE l.fixture_id = p.fixture_id AND coalesce(l.first_seen_at, l.fetched_at) <= f.kickoff_at - %(notice)s) = 2 AS lineups_came
  FROM intel.idea_picks p JOIN core.fixtures f ON f.id = p.fixture_id JOIN core.teams th ON th.id = f.home_team_id JOIN core.teams ta ON ta.id = f.away_team_id
 WHERE p.scope = 'pick' AND p.known_at >= %(since)s ORDER BY p.id
"""

WRITING_SQL: Final = "SELECT min(x.known_at) AS began FROM models.match_forecasts x WHERE x.fixture_id = %(f)s AND x.known_at <= %(at)s AND x.created_at > %(at)s"
"""When the pass that was being written at a moment had begun, of the forecasts of a match."""


@dataclass
class Asked:
    """One criterion: how many were asked, and the ones that did not meet it."""

    of: int = 0
    wrong: list[str] = field(default_factory=list)

    @property
    def share(self) -> float | None:
        return None if not self.of else 1 - len(self.wrong) / self.of

    def note(self, right: bool, what: str) -> None:
        self.of += 1
        if not right:
            self.wrong.append(what)

    def as_dict(self) -> dict[str, Any]:
        return {"of": self.of, "right": self.of - len(self.wrong), "share": None if self.share is None else round(self.share, 4), "wrong": self.wrong[:20]}


def stood(life: Sequence[Mapping[str, Any]], until: datetime) -> list[tuple[datetime, datetime]]:
    """The stretches of time a pick stood, by its events, up to when its match began."""
    out: list[tuple[datetime, datetime]] = []
    begun: datetime | None = None
    for e in life:
        at = e["at"] if isinstance(e["at"], datetime) else datetime.fromisoformat(str(e["at"]))
        if e["event"] in STANDING:
            begun = begun or at
        elif begun is not None:
            out.append((begun, at))
            begun = None
    return out if begun is None else [*out, (begun, until)]


def _together(a: Iterable[tuple[datetime, datetime]], b: Sequence[tuple[datetime, datetime]]) -> bool:
    return any(x[0] < y[1] and y[0] < x[1] for x in a for y in b)


def repeated(rows: Sequence[Mapping[str, Any]]) -> Asked:
    """Two picks of a match that stood at once and are of one family, or contrary."""
    out, by_match = Asked(), defaultdict(list)
    for r in rows:
        by_match[int(r["fixture_id"])].append(r)
    for fid, of in by_match.items():
        when = [stood(r["life"], r["kickoff_at"]) for r in of]
        bad = [f"{a['id']}+{b['id']}" for i, a in enumerate(of) for j, b in enumerate(of[i + 1:], start=i + 1)
               if _together(when[i], when[j]) and (a["family"] == b["family"] or BY_NAME[a["idea"]].opposite(BY_NAME[b["idea"]]))]
        out.note(not bad, f"{fid}: {', '.join(bad)}")
    return out


def answered(rows: Sequence[Mapping[str, Any]]) -> Asked:
    out = Asked()
    for r in rows:
        kept = r["content"]
        ten = len(kept["answers"]) == len(answers.QUESTIONS) and all(a["es"] and a["en"] for a in kept["answers"])
        lacking = answers.unbacked(kept)
        out.note(ten and not lacking, f"{r['id']}: {lacking or 'answers'}")
    return out


def reasoned(rows: Sequence[Mapping[str, Any]]) -> Asked:
    out = Asked()
    for r in rows:
        kept = r["content"]
        out.note(len({x["layer"] for x in kept["reasons"]}) >= 2 and any(s["role"] == "against" for s in kept["text"]), str(r["id"]))
    return out


def looked_with_lineups(rows: Sequence[Mapping[str, Any]]) -> Asked:
    """Of the picks still of their match when its line-ups came in: one changed for another before that had nothing left to look at."""
    out = Asked()
    for r in rows:
        if r["lineups_came"] and r["life"][-1]["event"] != "cambiado":
            out.note(any(e["lineups"] is True for e in r["life"]), str(r["id"]))
    return out


# ── the page and the chronicle, asked again ────────────────────────────────────────────────────────────�

def with_the_page(conn: Conn, rows: Sequence[Mapping[str, Any]]) -> Asked:
    """The figure each pick was given with, against the one the page had of the same selection at that moment. One nobody prices any more cannot be asked, and is not
    counted. A forecast is of the moment its pass began and is seen when that pass has written it, up to a quarter of an hour later (31-dic-2026): a pick given in between
    has the figure the page still showed, the one of before (``WRITING_SQL``)."""
    out = Asked()
    for r in rows:
        fixture, at = int(r["fixture_id"]), r["known_at"]

        def page(moment: datetime, r: Mapping[str, Any] = r, fixture: int = fixture) -> float | None:
            p = prices.read(conn, fixture, at=moment).get(str(r["market_key"]), str(r["selection"]), Decimal(r["line"]))
            return None if p is None else p.page

        def same(shown: float | None, r: Mapping[str, Any] = r) -> bool:
            return shown is not None and abs(shown - float(r["p_page"])) < 1e-6 and r["content"]["pick"]["pct"] == fx.half_up(shown * 100)

        shown = page(at)
        if shown is None:
            continue
        if not same(shown) and (began := fetch_all(conn, WRITING_SQL, {"f": fixture, "at": at})[0]["began"]) is not None:
            shown = page(began - timedelta(microseconds=1)) or shown
        out.note(same(shown), f"{r['id']}: {float(r['p_page']):.4f} / {shown:.4f}")
    return out


TOLD: Final = (("OU", "un partido con goles", "over"), ("OU", "un partido de pocos goles", "under"), ("BTTS", "que marquen los dos equipos", "yes"),
               ("BTTS", "al menos uno de los dos se quede sin marcar", "no"))
"""How the chronicle leans to a side of the goals and of both sides scoring (``fbi.narrative.job.outlook_told``: a test reads every one of its sentences)."""


def expected_by(sentences: Iterable[Mapping[str, Any]], home: str, away: str) -> dict[str, str]:
    """What «Qué puede esperarse» leans to, read from its Spanish sentences and what each rests on: the likeliest result, goals or few of them, both sides scoring or
    not. A sentence that takes no side says nothing."""
    out: dict[str, str] = {}
    for s in sentences:
        text, refs = str(s["text"]), {str(x) for x in s["refs"]}
        if "P:forecast.1X2" in refs:
            named = {side: text.find(f"la victoria de {name}") for side, name in (("home", home), ("away", away))}
            sides = [side for side, at in named.items() if at >= 0]
            if len(sides) == 2:  # «Inter» is also the beginning of «Inter Miami»
                sides = ["home" if len(home) > len(away) else "away"]
            if sides or "el empate" in text:
                out.setdefault("1X2", sides[0] if sides else "draw")
        for market, said, side in TOLD:
            if f"P:forecast.{market}" in refs and said in text:
                out.setdefault(market, side)
    return out


def contrary(row: Mapping[str, Any], expected: Mapping[str, str]) -> bool:
    """Whether a pick says the contrary of what its match's chronicle expects."""
    idea, market = BY_NAME[str(row["idea"])], str(row["market_key"])
    if idea.side is not None:
        return expected.get("1X2", idea.side) != idea.side
    more = idea.key == "abierto"
    if expected.get("OU", "over" if more else "under") != ("over" if more else "under"):
        return True
    return market == "BTTS" and expected.get("BTTS", "yes" if more else "no") != ("yes" if more else "no")


def with_the_chronicle(conn: Conn, rows: Sequence[Mapping[str, Any]], *, at: datetime) -> Asked:
    """The picks that stand, or stood when their match began, against the chronicle as a reader sees it now (after the start, the one of before it)."""
    out = Asked()
    for r in rows:
        if r["life"][-1]["event"] not in STANDING:
            continue
        shown = reading_service.narrative_for(conn, reading_service.reading_basis(conn, int(r["fixture_id"]), at=at), preview=False)
        said = next((sec for sec in (() if shown is None else shown.es) if sec.key == reading_service.OUTLOOK_KEY), None)
        if said is None:
            continue
        marks = side_names.marks(str(r["home"]), str(r["away"]), national=bool(r["national"]))
        home, away = (side_names.told(str(r[side]), marks) for side in ("home", "away"))  # as the chronicle is shown (IA-613)
        expected = expected_by([{"text": s.text, "refs": s.refs} for s in said.sentences], home, away)
        out.note(not contrary(r, expected), f"{r['id']}: {r['idea']} / {expected}")
    return out


def of(conn: Conn, *, since: datetime, at: datetime) -> dict[str, Any]:
    """Every criterion over the picks given since a moment."""
    rows = fetch_all(conn, PICKS_SQL, {"since": since, "notice": NOTICE})
    lineups = looked_with_lineups(rows)
    asked = {"repeated": repeated(rows), "page": with_the_page(conn, rows), "answers": answered(rows), "reasons": reasoned(rows), "chronicle": with_the_chronicle(conn, rows, at=at)}
    return {"picks": len(rows), "matches": len({r["fixture_id"] for r in rows}), **{k: v.as_dict() for k, v in asked.items()}, "lineups": lineups.as_dict(),
            "met": bool(rows) and not any(v.wrong for v in asked.values()) and (lineups.share is None or lineups.share >= LINEUPS_AT_LEAST)}
