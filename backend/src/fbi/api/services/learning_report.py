"""C-23 served (IA-674): the learning report of a Monday, from the row the worker kept (``intel.learning_reports``). Read only, for the owner alone: nothing is worked out here."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date, datetime
from typing import Any, Final, cast

from fbi.api.contracts.intelligence import learning_report as c23
from fbi.api.contracts.intelligence.base import Freshness, ItemList
from fbi.api.contracts.intelligence.idea_picks import Competition, Match, Words
from fbi.api.contracts.intelligence.match_account import Score
from fbi.api.contracts.intelligence.stats_profile import Ref
from fbi.api.envelope import Envelope, ok
from fbi.api.problem import ApiError
from fbi.api.repositories import Conn, fetch_all, fetch_one
from fbi.api.services.aftermath import forward_say, lab_say, learning, learning_say, say
from fbi.api.services.idea_board import told as named
from fbi.core import side_names
from fbi.core.clock import now
from fbi.research import pick_risks
from fbi.statmath import formulas as fx

REPORT_SQL: Final = """
SELECT r.week, r.version, r.since, r.until, r.made_at, r.content FROM intel.learning_reports r
 WHERE r.version = %(version)s AND (%(week)s::date IS NULL OR r.week = %(week)s::date) ORDER BY r.week DESC LIMIT 1
"""
WEEKS_SQL: Final = "SELECT r.week FROM intel.learning_reports r WHERE r.version = %(version)s ORDER BY r.week DESC"
MATCHES_SQL: Final = """
SELECT f.id, f.kickoff_at, th.id AS home_id, th.name AS home, th.is_national, ta.id AS away_id, ta.name AS away, c.id AS competition_id, c.name AS competition, c.country, c.flag_url
  FROM core.fixtures f JOIN core.teams th ON th.id = f.home_team_id JOIN core.teams ta ON ta.id = f.away_team_id
  JOIN core.competition_seasons cs ON cs.id = f.competition_season_id JOIN core.competitions c ON c.id = cs.competition_id
 WHERE f.id = ANY(%(ids)s::bigint[])
"""
YES: Final = "si"
UNKNOWN: Final = "no_se_sabe"


def _words(pair: tuple[str, str]) -> Words:
    return Words(es=pair[0], en=pair[1])


def _side(answers: Mapping[str, int]) -> c23.QuestionCount:
    return c23.QuestionCount(answered=sum(n for a, n in answers.items() if a != UNKNOWN), yes=answers.get(YES, 0))


def _unexpected(m: Mapping[str, Any], r: Mapping[str, Any]) -> c23.UnexpectedMatch:
    """A line of the list: the match with the names of its page, and what happened in the words of its account."""
    es, en = say.least(m["least"], {"home": r["home"], "away": r["away"]})
    of = side_names.marks(str(r["home"]), str(r["away"]), national=bool(r["is_national"]))
    return c23.UnexpectedMatch(
        match=Match(fixture_id=int(r["id"]), kickoff_at=r["kickoff_at"], competition=Competition(id=int(r["competition_id"]), name=r["competition"], country=r["country"], flag_url=r["flag_url"]),
                    home=Ref(id=int(r["home_id"]), name=r["home"]), away=Ref(id=int(r["away_id"]), name=r["away"])),
        score=Score(**m["goals"]), what=Words(es=named(es, of, spanish=True), en=named(en, of, spanish=False)), pct=int(fx.half_up(100 * m["least"]["p"])), yes=m["yes"])


def _facts(look: Mapping[str, Any] | None) -> c23.FactsLook | None:
    """The table of a look at the facts of the reading; none when its control spoke."""
    if look is None or not look["valid"]:
        return None
    return c23.FactsLook(look=look["look"], matches=look["matches"], rows=[
        c23.FactRow(key=x["key"], name=_words(learning_say.FACTS.get(x["key"], (x["key"], x["key"]))), answer=x["answer"], answer_text=_words(learning_say.ANSWERS[x["answer"]]), matches=x["matches"],
                    said_pct=round(100 * x["said"], 1), happened_pct=round(100 * x["happened"], 1)) for x in look["rows"]])


def _test(t: Mapping[str, Any]) -> c23.ForwardTest:
    protocol = str(t["protocol"])
    return c23.ForwardTest(code=protocol.lower(), name=_words(forward_say.name(protocol)), state=t["state"], state_text=_words(forward_say.STATES[t["state"]]), have=t["have"], asked=t["asked"],
                           have_text=_words(forward_say.how_far(t)))


def _ends(told: Sequence[float] | None) -> c23.Ends | None:
    return None if told is None else c23.Ends(value=told[0], low=told[1], high=told[2])


def _risks(look: Mapping[str, Any] | None) -> c23.RisksLook | None:
    """The table of a look at the risks of a pick; none when its control spoke."""
    if look is None or not look["valid"]:
        return None
    rows = []
    for x in look["rows"]:
        (about, name), how = forward_say.RISKS[x["key"]], forward_say.counted(x["key"], pick_risks.COUNTED.get(x["key"]))
        rows.append(c23.RiskRow(code=x["key"], about=_words(about), name=_words(name), with_it=x["with"], without=x["without"], takes=_ends(x["takes"]), moves=_ends(x["moves"]), misses=_ends(x["misses"]),
                                answer=x["answer"], answer_text=_words(forward_say.ANSWERS[x["answer"]]), moves_more=x["less_sure"], counted=None if how is None else _words(how)))
    return c23.RisksLook(look=look["look"], of=look["of"], sample=_words(forward_say.risks_sample(look)), rows=rows)


def _lab(look: Mapping[str, Any] | None) -> c23.LabLook | None:
    if look is None:
        return None
    questions = [c23.LabQuestion(code=q["key"], supposed=_words(lab_say.SUPPOSED.get(q["key"], (q["title"], q["title"]))), state=q["state"], state_text=_words(lab_say.STATES[q["state"]]),
                                 sides=None if (told := lab_say.sides(q)) is None else _words(told), have_text=_words(lab_say.have(q))) for q in look["questions"]]
    rows = [c23.LabRow(code=f"{x['by']}:{x['kind']}".lower(), by=x["by"], name=_words(lab_say.KINDS[(x["by"], x["kind"])]), combinations=x["combinations"], days=x["days"], enough=x["enough"],
                       houses_pct=round(100 * x["houses"], 1), won_pct=round(100 * x["came_in"], 1),
                       lost=c23.Ends(value=round(-100 * x["left"], 1), low=round(-100 * x["left_ci95"][1], 1), high=round(-100 * x["left_ci95"][0], 1)), announced=round(-100 * x["announced"], 1))
            for x in look["table"]]
    return c23.LabLook(until=look["until"], questions=questions, rows=rows)


def sheet(r: Mapping[str, Any], weeks: Sequence[date], matches: Mapping[int, Mapping[str, Any]], *, moment: datetime) -> c23.LearningReport:
    """A kept report in the words of the contract. Pure. ``matches``: the rows of ``MATCHES_SQL`` of the ones in its list."""
    content = r["content"]
    listed = [_unexpected(m, matches[m["match"]]) for m in content["not_expected"] if m["match"] in matches]
    rows = [c23.FigureRow(key=x["key"], about=x["key"].partition(":")[0], name=Words(es=x["name_es"], en=x["name_en"]), matches=x["matches"], said_pct=round(100 * x["said"], 1),
                          happened_pct=round(100 * x["happened"], 1), away=x["away"]) for x in content["figures"]]
    moving = learning_say.moving(content)
    told = [c23.Conclusion(key=c["key"], rung=c["rung"], rung_text=_words(learning_say.RUNGS[c["rung"]]), text=Words(es=c["es"], en=c["en"]), sample=Words(es=c["sample_es"], en=c["sample_en"]),
                           next=Words(es=c["next_es"], en=c["next_en"])) for c in content["conclusions"]]
    return c23.LearningReport(
        freshness=Freshness(generated_at=moment, stale=False), version=r["version"], week=r["week"], since=r["since"], until=r["until"], made_at=r["made_at"], head=_words(learning_say.head(content)),
        conclusions=ItemList[c23.Conclusion](items=told, missing_reason=None if told else "sin_datos"), moving=None if moving is None else _words(moving),
        questions=[c23.QuestionRow(key=cast(c23.QuestionKey, key), question=_words(say.ASKED[key]), unexpected=_side(sides["unexpected"]), others=_side(sides["others"]))
                   for key, sides in content["questions"]["answers"].items()],
        unexpected=ItemList[c23.UnexpectedMatch](items=listed, missing_reason=None if listed else "sin_datos"),
        figures=ItemList[c23.FigureRow](items=rows, missing_reason=None if rows else "sin_datos"), facts=_facts(content["facts"]),
        tests=None if content.get("tests") is None else [_test(t) for t in content["tests"]], risks=_risks(content.get("risks")), lab=_lab(content.get("lab")), weeks=list(weeks))


def private_report(conn: Conn, week: date | None) -> Envelope[c23.LearningReport]:
    r = fetch_one(conn, REPORT_SQL, {"version": learning.VERSION, "week": week})
    if r is None:
        raise ApiError(404, "not_found", "no report of that week yet")
    ids = [m["match"] for m in r["content"]["not_expected"]]
    matches = {int(x["id"]): x for x in fetch_all(conn, MATCHES_SQL, {"ids": ids})} if ids else {}
    return ok(sheet(r, [x["week"] for x in fetch_all(conn, WEEKS_SQL, {"version": learning.VERSION})], matches, moment=now()))


__all__ = ["private_report", "sheet"]
