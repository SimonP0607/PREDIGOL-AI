"""C-19 served (IA-635): the picks born from the reading of their match, from what the worker kept of them. Read only, and nothing is computed here: the figures, the
reasons and the ten answers are the ones of the moment each pick was given, its life is its events and what it is worth now is the last look at it.

For the owner alone (``/admin/intelligence/…``) while ``FBI_PICK_IDEAS`` is not off - in ``shadow`` too: they are kept to be looked at. A reader has no route.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime, timedelta
from typing import Any, Final, cast

from fbi.api.contracts.intelligence import idea_picks as c19
from fbi.api.contracts.intelligence.base import Freshness, ItemList, Missing, Probability
from fbi.api.contracts.intelligence.stats_profile import Ref
from fbi.api.envelope import Envelope, ok
from fbi.api.problem import ApiError
from fbi.api.repositories import Conn, Row, fetch_all, fetch_one
from fbi.api.services.idea_board import FIRST_ID, LEVELS, TOP_WINDOW, market_key, step, text, told
from fbi.api.switches import pick_ideas_kept
from fbi.core import side_names
from fbi.core.clock import now
from fbi.picks.ideas import answers, units, words
from fbi.picks.ideas.catalogue import BY_NAME, FRONT, VERSION
from fbi.statmath import formulas as fx

STARTED_FOR: Final = timedelta(hours=36)
"""How long a match that has started stays in the list, with how its picks ended."""
NOTHING: Final = Missing(missing_reason="sin_datos")

PICKS_SQL: Final = """
SELECT p.id, p.fixture_id, p.idea, p.scope, p.band, p.strength, p.known_at, p.market_key, p.selection, p.line, p.p_page, p.p_page_at, p.p_houses, p.odds,
       p.second_odds, p.bookmaker, p.houses, p.price_at, p.min_odds, p.content,
       f.kickoff_at, th.id AS home_id, th.name AS home_name, th.is_national AS home_is_national, ta.id AS away_id, ta.name AS away_name,
       c.id AS competition_id, c.name AS competition_name, c.country AS competition_country, c.flag_url AS competition_flag,
       n.at AS now_at, n.p_page AS now_page, n.odds AS now_odds, n.bookmaker AS now_bookmaker,
       (SELECT jsonb_agg(jsonb_build_object('at', x.at, 'event', x.event, 'moved_by', x.moved_by, 'reason', x.reason, 'page', x.p_page, 'odds', x.odds,
                                            'lineups', x.detail->'lineups', 'new', x.detail->'new', 'replaced_by', x.replaced_by) ORDER BY x.at, x.id)
          FROM intel.idea_pick_events x WHERE x.pick_id = p.id) AS life,
       (SELECT jsonb_agg(jsonb_build_object('speaks', g.speaks, 'place', g.place, 'code', g.code, 'went', g.went, 'seen', g.seen)) FROM intel.idea_reason_grades g
         WHERE g.pick_id = p.id) AS grades,
       res.status AS result, res.profit_units, res.settled_at, res.detail AS closing, r.reg_goals_home, r.reg_goals_away
  FROM intel.idea_picks p
  JOIN core.fixtures f ON f.id = p.fixture_id
  JOIN core.teams th ON th.id = f.home_team_id
  JOIN core.teams ta ON ta.id = f.away_team_id
  JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
  JOIN core.competitions c ON c.id = cs.competition_id
  LEFT JOIN intel.idea_pick_now n ON n.pick_id = p.id
  LEFT JOIN core.fixture_results r ON r.fixture_id = f.id
  LEFT JOIN LATERAL (SELECT * FROM intel.idea_pick_results x WHERE x.pick_id = p.id ORDER BY x.settled_at DESC, x.id DESC LIMIT 1) res ON true
 WHERE (%(fixture)s::bigint IS NOT NULL OR (f.kickoff_at >= %(since)s AND f.kickoff_at < %(until)s)) AND (%(fixture)s::bigint IS NULL OR f.id = %(fixture)s)
 ORDER BY p.strength DESC, f.kickoff_at, p.id
"""
READING_SQL: Final = """
WITH last AS (SELECT DISTINCT ON (split_part(r.version, '-', 1)) r.* FROM intel.pick_readings r WHERE r.fixture_id = %(f)s
               ORDER BY split_part(r.version, '-', 1) DESC, r.known_at DESC, r.id DESC)
SELECT (SELECT max(known_at) FROM last) AS known_at, (SELECT jsonb_agg(i ORDER BY l.version DESC, n) FROM last l, jsonb_array_elements(l.ideas) WITH ORDINALITY AS x(i, n)) AS ideas,
       th.name AS home_name, ta.name AS away_name, th.is_national AS home_is_national
  FROM core.fixtures f JOIN core.teams th ON th.id = f.home_team_id JOIN core.teams ta ON ta.id = f.away_team_id
 WHERE f.id = %(f)s AND EXISTS (SELECT 1 FROM last)
"""
"""The last reading of each of the two catalogues, whatever the version of its rule (IA-712: a match can have been read with two): the result and the goals first (``ideas`` after
``counts`` in the alphabet), and then the counts."""


def _marks(r: Mapping[str, Any]) -> side_names.Marks:
    return side_names.marks(str(r["home_name"]), str(r["away_name"]), national=bool(r.get("home_is_national")))


def _words(es: str, en: str, of: side_names.Marks) -> c19.Words:
    return c19.Words(es=told(es, of, spanish=True), en=told(en, of, spanish=False))


def _pct(p: Any) -> int | Missing:
    return NOTHING if p is None else int(fx.half_up(float(p) * 100))


def _odds(x: Any) -> float | Missing:
    return NOTHING if x is None else round(float(x), 3)


def _idea(name: str, r: Mapping[str, Any], of: side_names.Marks, *, gave: bool = True, kept: Mapping[str, Any] | None = None) -> c19.Idea:
    """An idea by its name; ``gave``: False for one that gave no pick, which is told as what was looked for (IA-651). ``kept``: how a pick named it when it was given, which is
    how its own text does (IA-658): «el partido favorece a Bournemouth», and not «Bournemouth es superior» over it."""
    i = BY_NAME[name]
    es, en = (words.idea if gave else words.sought)(i, str(r["home_name"]), str(r["away_name"])) if kept is None else (str(kept["es"]), str(kept["en"]))
    return c19.Idea(key=i.key, family=i.family, side=i.side, apart=i.apart, label=_words(es, en, of))


FAVOURED: Final = "La lectura del partido favorece a "
"""How the text of a pick opens when it does not call its side the better one (``answers._LEAD``; a test holds the two equal)."""


def headed(kept: Mapping[str, Any], r: Mapping[str, Any]) -> Mapping[str, Any]:
    """IA-660: the name a pick is headed with, as its own text names its idea. The picks given on 30 Dec 2026 before 19:44 UTC kept the idea's general name beside a text
    that opened otherwise - «Al-Hilal Saudi FC es superior» over «La lectura del partido favorece a Al-Hilal Saudi FC» -: five of the first twelve. From IA-649 on the two
    are written alike, and IA-658 heads a pick with what it kept; what those five kept does not change, so they are headed as their text opens."""
    label, i = kept["idea"], BY_NAME[str(r["idea"])]
    lead = next((s for s in kept["text"] if s["role"] == "idea"), None)
    if lead is None or i.apart or i.key != "superior" or not str(lead["es"]).startswith(FAVOURED):
        return cast(Mapping[str, Any], label)
    es, en = words.favoured(str(r["home_name"] if i.side == "home" else r["away_name"]))
    return {**label, "es": es, "en": en}


def _list[T](kind: type[T], items: list[T]) -> ItemList[T]:
    return ItemList[kind](items=items) if items else ItemList[kind](items=[], missing_reason="sin_datos")  # type: ignore[valid-type]


def stands(life: list[Mapping[str, Any]]) -> c19.Stands:
    """How a pick stands: what its last event says, and whether anybody has looked at it with the official line-ups."""
    last = str(life[-1]["event"])
    if last in ("cambiado", "retirado"):
        return cast(c19.Stands, last)
    return "confirmado" if any(e["lineups"] for e in life) else "a_la_espera"


def _step(e: Mapping[str, Any], of: side_names.Marks) -> c19.Step:
    return c19.Step(at=e["at"], event=e["event"], moved_by=e["moved_by"], text=_words(*step(e), of), pct=_pct(e["page"]), odds=_odds(e["odds"]))


def _result(r: Row) -> c19.Result | Missing:
    if r["result"] is None:
        return NOTHING
    score = NOTHING if r["reg_goals_home"] is None or r["reg_goals_away"] is None else f"{r['reg_goals_home']}-{r['reg_goals_away']}"
    return c19.Result(result=r["result"], profit_units=float(r["profit_units"]), score=score, settled_at=r["settled_at"])


MEASURED: Final = frozenset({"chances_ahead", "shots_ahead", "chances_total", "shots_total", "goals_seen", "both_scored", "met_goals", "stands_out", "absent", "keeper_out",
                             "scorer_out", "not_starting",
                             "count_seen", "shots_volume", "chances_volume", "count_stands_out", "referee", "corners_ahead", "corners_ground"})
"""The facts a match can say by itself (``fbi.picks.ideas.grade.seen``): of the others is told where the match ended."""


def _reasons(r: Row, speaks: str, rows: list[Mapping[str, Any]], of: side_names.Marks) -> list[c19.Reason]:
    grades = {int(g["place"]): g for g in r["grades"] or () if g["speaks"] == speaks}

    def came_true(i: int) -> bool | Missing:
        g = grades.get(i)
        said = None if g is None else g["seen"] if g["code"] in MEASURED else g["went"]
        return NOTHING if said is None else bool(said)

    return [c19.Reason(layer=x["layer"], text=_words(x["es"], x["en"], of), confirmed=x["confirmed"], came_true=came_true(i)) for i, x in enumerate(rows)]


def stake(r: Mapping[str, Any], kept: Mapping[str, Any], of: side_names.Marks) -> c19.Stake | None:
    """How much of a unit a pick carries, as it was given, and why, in words (IA-722); None of one given before the rule."""
    s = kept.get("stake")
    if s is None:
        return None
    side = BY_NAME[str(r["idea"])].side
    team, rival = (None, None) if side is None else (str(r[f"{side}_name"]), str(r["away_name" if side == "home" else "home_name"]))
    none, bound = s["none"], s["bound_by"]
    return c19.Stake(
        rule=s["rule"], units=s["units"], weighed=s["weighed"], worth_pct=s["worth"],
        parts=[c19.StakePart(code=p["code"], points=p["points"], text=_words(*units.part_words(p["code"], float(p["points"]), p["params"], team=team, rival=rival), of))
               for p in s["parts"]],
        held_by=[c19.StakeHeld(code=h["code"], text=_words(*units.held_words(h["code"], h["params"]), of)) for h in s["held"]],
        fails=[c19.StakeRisk(code=f["code"], pct=int(fx.half_up(float(f["p"]) * 100)), text=_words(*units.fail_words(f["code"], team=team, rival=rival, line=float(r["line"])), of)) for f in s["fails"]],
        bound_by=bound, bound_text=None if bound is None else _words(*units.BOUND_WORDS[bound], of), none=none, none_text=None if none is None else _words(*units.NONE_WORDS[none], of))


def pick(r: Row, moment: datetime, related: Sequence[int] = ()) -> c19.IdeaPickPrivate:
    """One pick, as it was given, with its life and what it is worth now."""
    life, of = r["life"], _marks(r)
    kept = answers.with_the_lineups(r["content"]) if any(e["lineups"] for e in life) else r["content"]  # as it is told since then: what is kept does not change
    chosen, started = kept["pick"], r["kickoff_at"] <= moment
    clv = (r["closing"] or {}).get("clv")
    selection = c19.SelectionPrivate(
        market_key=market_key(r), selection=r["selection"], line=float(r["line"]), label=_words(chosen["es"], chosen["en"], of),
        figure=Probability.of(float(r["p_page"]), calibration="calibrada", as_of=r["p_page_at"], origin=str(chosen["origin"]), evaluation=NOTHING,
                              evaluation_version=NOTHING, interval=NOTHING),
        houses=NOTHING if chosen["houses_pct"] is None else c19.Houses(pct=chosen["houses_pct"], books=max(1, int(chosen["houses_in"]))), odds=float(r["odds"]),
        bookmaker=r["bookmaker"], books=int(r["houses"]), price_at=r["price_at"], least_odds=float(r["min_odds"]), second_odds=_odds(r["second_odds"]))
    current: c19.Now | Missing = NOTHING if r["now_at"] is None or started else c19.Now(
        at=r["now_at"], pct=_pct(r["now_page"]), odds=_odds(r["now_odds"]), bookmaker=r["now_bookmaker"] or NOTHING,
        pays=r["now_odds"] is not None and r["now_odds"] >= r["min_odds"])
    return c19.IdeaPickPrivate(
        id=int(r["id"]), match=c19.Match(fixture_id=int(r["fixture_id"]), kickoff_at=r["kickoff_at"], competition=c19.Competition(
                                             id=int(r["competition_id"]), name=r["competition_name"], country=r["competition_country"], flag_url=r["competition_flag"]),
                                         home=Ref(id=int(r["home_id"]), name=r["home_name"]), away=Ref(id=int(r["away_id"]), name=r["away_name"])),
        idea=_idea(str(r["idea"]), r, of, kept=headed(kept, r)), stands=stands(life), band="prioridad" if r["band"] == "prioridad" else "alta", evidence=kept["evidence"], selection=selection,
        now=current, text=[c19.Sentence(role=s["role"], es=told(s["es"], of, spanish=True), en=told(s["en"], of, spanish=False), refs=s["refs"])
                           for s in text(kept, life[-1], started=started and r["scope"] == "pick")],  # nobody looks again at one that is only studied
        answers=[c19.Answer(n=a["n"], key=a["key"], lines=[_words(es, en, of) for es, en in zip(a["es"], a["en"], strict=True)]) for a in kept["answers"]],
        reasons=_reasons(r, "for", kept["reasons"], of), against=_list(c19.Reason, _reasons(r, "against", kept["against"], of)),
        risks=_list(c19.Risk, [c19.Risk(code=x["code"], text=_words(x["es"], x["en"], of)) for x in kept["notes"]]),
        news=_list(c19.News, [c19.News(id=str(n["id"]), level=cast(c19.Level, LEVELS[n["status"]]), side=n["side"], text=_words(n["es"], n["en"], of), outlet=n["outlet"] or NOTHING, seen_at=n["seen_at"])
                              for n in kept["news"]]),
        alternatives=_list(c19.Alternative, [c19.Alternative(role=a["role"], label=_words(a["es"], a["en"], of), pct=int(a["pct"]), odds=a["odds"]) for a in kept["alternatives"]]),
        times=c19.Times(given_at=r["known_at"], data_at=kept["times"]["data_at"], figure_at=r["p_page_at"], price_at=r["price_at"]),
        life=[_step(e, of) for e in life], replaced_by=next((int(e["replaced_by"]) for e in reversed(life) if e["replaced_by"]), NOTHING), related=_list(int, list(related)), result=_result(r),
        strength=int(r["strength"]), layers_for=kept["layers_for"], layers_against=kept["layers_against"], closing_value_pct=NOTHING if clv is None else round(float(clv) * 100, 1), stake=stake(r, kept, of))


def reading(conn: Conn, fixture_id: int) -> c19.MatchReading | Missing:
    """What the last reading of a match said of each idea, and why there was no pick."""
    r = fetch_one(conn, READING_SQL, {"f": fixture_id})
    return NOTHING if r is None else reading_of(r)


def reading_of(r: Mapping[str, Any]) -> c19.MatchReading:
    of, out = _marks(r), []
    for i in r["ideas"]:
        gave = i["outcome"] == "pick"
        out.append(c19.IdeaRead(idea=_idea(str(i["idea"]), r, of, gave=gave), outcome="pick" if gave else "sin_pick", why_not=None if gave else i["why_not"],
                                why_text=None if gave else _words(*words.why_not(i), of), reasons=len(i["for"]), contrary=len(i["against"])))
    return c19.MatchReading(read_at=r["known_at"], ideas=out)


def build(conn: Conn, *, moment: datetime, fixture_id: int | None = None, hours: int = 48) -> c19.IdeaPicksPrivate:
    rows = fetch_all(conn, PICKS_SQL, {"fixture": fixture_id, "since": moment - STARTED_FOR, "until": moment + timedelta(hours=hours)})
    picks = [r for r in rows if r["scope"] == "pick"]
    given = [pick(r, moment, [int(x["id"]) for x in picks if x["fixture_id"] == r["fixture_id"] and x["id"] != r["id"]]) for r in picks]
    front = [p.id for p in given if not p.idea.apart and p.stands in ("a_la_espera", "confirmado") and isinstance(p.now, c19.Now) and p.now.pays
             and (fixture_id is not None or p.match.kickoff_at <= moment + TOP_WINDOW)][:FRONT]
    return c19.IdeaPicksPrivate(
        freshness=Freshness(generated_at=moment, stale=False), catalogue=VERSION, picks=_list(c19.IdeaPickPrivate, given), front=front,
        reading=NOTHING if fixture_id is None else reading(conn, fixture_id), studied=_list(c19.IdeaPickPrivate, [pick(r, moment) for r in rows if r["scope"] == "estudio"]))


def _open() -> None:
    if not pick_ideas_kept():
        raise ApiError(404, "not_found", "not found")


def private_list(conn: Conn, *, hours: int) -> Envelope[c19.IdeaPicksPrivate]:
    _open()
    return ok(build(conn, moment=now(), hours=hours))


def private_match(conn: Conn, fixture_id: int) -> Envelope[c19.IdeaPicksPrivate]:
    _open()
    if fetch_one(conn, "SELECT id FROM core.fixtures WHERE id = %(f)s", {"f": fixture_id}) is None:
        raise ApiError(404, "not_found", "no such fixture")
    return ok(build(conn, moment=now(), fixture_id=fixture_id))


def private_pick(conn: Conn, pick_id: int) -> Envelope[c19.IdeaPicksPrivate]:
    """The match of one pick, whenever it was played: a pick's own page opens with its number alone."""
    _open()
    r = fetch_one(conn, "SELECT fixture_id FROM intel.idea_picks WHERE id = %(p)s", {"p": pick_id})
    if r is None:
        raise ApiError(404, "not_found", "no such pick")
    return ok(build(conn, moment=now(), fixture_id=int(r["fixture_id"])))


__all__ = ["FIRST_ID", "build", "pick", "private_list", "private_match", "private_pick", "reading", "reading_of", "stands"]
