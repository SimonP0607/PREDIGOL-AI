"""C-20 served (IA-672): the account of a finished match, from what the worker kept of it (``intel.match_accounts``) and of its seal. Read only: no figure is worked out here, and the
sentences are the ones of ``fbi.api.services.aftermath.say``.

For the owner alone, until he has looked at a sample of twenty (his third decision of 31-dic-2026). 404 while there is none: before the match is over, and in the hour after.
"""

from __future__ import annotations

from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from datetime import datetime
from decimal import Decimal
from typing import Any, Final, cast

from fbi.api.contracts.intelligence import match_account as c20
from fbi.api.contracts.intelligence.base import Freshness, ItemList, Missing
from fbi.api.contracts.intelligence.idea_picks import (
    Competition,
    Houses,
    IdeaKey,
    Layer,
    Match,
    Words,
)
from fbi.api.contracts.intelligence.stats_profile import Ref
from fbi.api.contracts.transparency import CalibrationBin
from fbi.api.envelope import Envelope, ok
from fbi.api.problem import ApiError
from fbi.api.repositories import Conn, Row, fetch_all, fetch_one
from fbi.api.services import transparency
from fbi.api.services.aftermath import account, changed, say, seal, surprise
from fbi.api.services.aftermath.happened import SCORES, SIDES, one_name
from fbi.api.services.aftermath.played import with_added_time
from fbi.api.services.aftermath.seen import seen
from fbi.api.services.idea_board import told
from fbi.core import side_names
from fbi.core.clock import now
from fbi.picks.ideas import words
from fbi.picks.ideas.catalogue import BY_NAME
from fbi.statmath import formulas as fx

NOTHING: Final = Missing(missing_reason="sin_datos")
HOW: Final[Mapping[str, str]] = {"W": "se_dio", "w": "se_dio_a_medias", "P": "devuelta", "l": "fallo_a_medias", "L": "no_se_dio", "-": "sin_datos"}
SAID: Final[Mapping[str, str]] = {"out": "baja", "doubt": "duda", "back": "vuelve"}
MORE: Final = ("passes", "key_passes", "tackles", "duels", "duels_won", "dribbles")
"""What a man did besides the goals, the shots and the cards (IA-721)."""
COUNTED: Final[Mapping[tuple[str, float], str | None]] = {("1X2", 0.0): None, ("OU", 2.5): "over", ("BTTS", 0.0): "yes"}
"""What the page's own record counts (``fbi.api.services.transparency``): of who wins, the three results; of 2.5 goals, the side over; of both scoring, the yes."""

type Record = Mapping[str, Sequence[CalibrationBin]]
"""Per market of the record, its ranges: what the page said and how often it happened."""

ACCOUNT_SQL: Final = """
SELECT a.id, a.stage, a.version, a.made_at, a.data_at, a.content, a.changes, s.sealed_at, s.complete, s.content AS sealed,
       f.id AS fixture_id, f.kickoff_at, th.id AS home_id, th.name AS home_name, th.is_national AS home_is_national, ta.id AS away_id, ta.name AS away_name,
       c.id AS competition_id, c.name AS competition_name, c.country AS competition_country, c.flag_url AS competition_flag
  FROM core.fixtures f JOIN core.teams th ON th.id = f.home_team_id JOIN core.teams ta ON ta.id = f.away_team_id
  JOIN core.competition_seasons cs ON cs.id = f.competition_season_id JOIN core.competitions c ON c.id = cs.competition_id
  JOIN LATERAL (SELECT * FROM intel.match_accounts x WHERE x.fixture_id = f.id ORDER BY x.made_at DESC, x.id DESC LIMIT 1) a ON true
  LEFT JOIN intel.match_seals s ON s.id = a.seal_id
 WHERE f.id = %(f)s
"""
PEOPLE_SQL: Final = "SELECT provider_player_id AS number, id FROM core.players WHERE provider_player_id = ANY(%(men)s::bigint[])"
PICKS_SQL: Final = "SELECT id, content->'pick' AS pick FROM intel.idea_picks WHERE id = ANY(%(ids)s::bigint[])"


class _Told:
    """The account of a match with the names and the people of its page."""

    def __init__(self, r: Mapping[str, Any], people: Mapping[int, int]) -> None:
        self.r, self.people = r, people
        self.of = side_names.marks(str(r["home_name"]), str(r["away_name"]), national=bool(r.get("home_is_national")))
        self.teams = {"home": str(r["home_name"]), "away": str(r["away_name"])}

    def words(self, pair: tuple[str, str]) -> Words:
        return Words(es=told(pair[0], self.of, spanish=True), en=told(pair[1], self.of, spanish=False))

    def person(self, p: Mapping[str, Any] | None) -> c20.Person:
        number = None if p is None or p["id"] is None else int(p["id"])
        return c20.Person(id=None if number is None else self.people.get(number), name=None if p is None else p["name"])


def _list[T](kind: type[T], items: Iterable[T]) -> ItemList[T]:
    kept = list(items)
    return ItemList[kind](items=kept) if kept else ItemList[kind](items=[], missing_reason="sin_datos")  # type: ignore[valid-type]


def _or_nothing(x: Any) -> Any:
    return NOTHING if x is None else x


def _pct(p: float | None) -> int | Missing:
    return NOTHING if p is None else int(fx.half_up(float(p) * 100))


def _of_whole(p: int | None) -> int | Missing:
    return _pct(seal.share(p))


def _sure(p: int | float) -> int:
    return int(fx.half_up(float(p) * 100))


def _score(s: Sequence[Any] | Mapping[str, Any]) -> c20.Score:
    return c20.Score(home=s["home"], away=s["away"]) if isinstance(s, Mapping) else c20.Score(home=s[0], away=s[1])


def _happened(h: Mapping[str, Any], t: _Told) -> c20.Happened:
    r, story = h["result"], h["story"]
    minutes = None if story is None else story["minutes"]
    men = {side: [c20.Man(player=t.person(m), started=m["started"], minutes=int(m["minutes"]),
                          **{k: m.get(k) for k in ("goals", "assists", "shots", "on_target", "fouls", "yellow", "red", "saves", "rating", *MORE)}) for m in h["men"][side]] for side in ("home", "away")}
    return c20.Happened(
        result=c20.MatchResult(score=_score(r), winner=r["winner"], half_time=NOTHING if r["half_time"] is None else _score(r["half_time"]), decided_by=r["decided_by"],
                               after_extra_time=None if not r.get("final") else _score(r["final"]), shootout=None if not r.get("shootout") else _score(r["shootout"])),
        figures=_list(c20.Figure, [c20.Figure(key=s["key"], home=_or_nothing(s["home"]), away=_or_nothing(s["away"])) for s in h["stats"]]),
        story=NOTHING if minutes is None or None in minutes.values() else c20.Story(
            home_ahead=minutes["home"], level=minutes["level"], away_ahead=minutes["away"],
            first_goal=NOTHING if story["first_goal"] is None else c20.Moment(minute=story["first_goal"]["minute"], side=story["first_goal"]["side"])),
        events=_list(c20.Happening, [c20.Happening(kind=e["kind"], minute=e["minute"], extra=e["extra"], side=e["side"], player=t.person(e["player"]),
                                                   other=None if e["other"] is None else t.person(e["other"]), score=_score(e["score"])) for e in h["events"] or ()]),
        home_men=_list(c20.Man, men["home"]), away_men=_list(c20.Man, men["away"]))


def _ranges(market: str) -> list[CalibrationBin]:
    """The same ranges as they were measured once, for what the record does not count: the corners, the cards, the goals before half-time."""
    return [CalibrationBin(low=Decimal(str(b["low"])), high=Decimal(str(b["high"])), predicted=Decimal(str(b["said"])), observed=Decimal(str(b["happened"])), n=int(b["n"]))
            for b in surprise.measured(market)]


def _like_it(e: Mapping[str, Any], record: Record) -> c20.LikeIt | Missing:
    """How often one like it happens: the number the page puts beside a forecast, off the same record (IA-693). The match said «se cumplen 60 de cada 100» and its account said 64."""
    market, share = str(e["market"]), int(e["p"]) / seal.WHOLE
    which = (market, float(e["line"] or 0))
    other = COUNTED.get(which) not in (None, e["outcome"])  # the record counts the other side of it
    seen = transparency.happens_of(record.get(market, ()), 1 - share if other else share) if which in COUNTED else None
    if seen is None:
        other, seen = False, transparency.happens_of(_ranges(market), share)
    return NOTHING if seen is None else c20.LikeIt(matches=seen[1], pct=100 - seen[0] if other else seen[0])


def _went_on(result: Mapping[str, Any]) -> bool:
    """Whether the match was not decided in its ninety minutes, which is what everything else is measured on."""
    return bool(result.get("final") or result.get("shootout"))


def _expected(rows: Sequence[Mapping[str, Any]], happened: Mapping[str, Any], t: _Told, record: Record) -> list[c20.Expected]:
    out, went_on = [], _went_on(happened["result"] or {})
    for e in rows:
        there, usual = seen(e, happened, t.teams)
        out.append(c20.Expected(
            market=e["market"], label=t.words(say.thing(e["market"], e["outcome"], e["line"], t.teams)), pct=_sure(e["p"] / seal.WHOLE),
            houses=NOTHING if e["houses"] is None else Houses(pct=_sure(e["houses"]["p"] / seal.WHOLE), books=max(1, int(e["houses"]["books"]))),
            happened=_or_nothing(e["happened"]), found=NOTHING if e["found"] is None else t.words(say.was(e["market"], e["found"], t.teams, went_on=went_on)), in_chronicle=e["in_chronicle"],
            like_it=_like_it(e, record), seen=None if there is None else t.words(there), usual=None if usual is None else t.words(usual)))
    return out


def _lines(kept: Mapping[str, Any] | None, sealed: Mapping[str, Any] | None) -> c20.Lines | Missing:
    """Every line of the seal with its letter: the two were kept in the same order."""
    if kept is None or sealed is None:
        return NOTHING
    tallies = {m["key"]: m for m in kept["markets"]}
    markets = []
    for m in sealed["figures"]:
        rows = [c20.Settled(selection=selection, line=float(row[0]), pct=_of_whole(row[1]), houses_pct=_of_whole(row[3]), how=cast(c20.How, HOW[how]))
                for selection, lines in m["rows"].items() for row, how in zip(lines, kept["graded"][m["key"]][selection], strict=True)]
        tally = tallies.get(m["key"], {"told": 0, "happened": 0, "expected": 0.0})
        markets.append(c20.Market(code=m["key"], unit=m["unit"], told=tally["told"], happened=tally["happened"], expected=tally["expected"], rows=rows))
    return c20.Lines(told=kept["told"], happened=kept["happened"], expected=kept["expected"], markets=_list(c20.Market, markets))


def _given(content: Mapping[str, Any], sealed: Mapping[str, Any] | None) -> list[Mapping[str, Any]]:
    """The picks that were given of the match, as the account keeps them: an idea that was only looked into for its price («en estudio») is kept among them and never was one (IA-716)."""
    kept = (sealed or {}).get("picks")
    looked_into = {p["id"] for p in kept if p["scope"] != "pick"} if isinstance(kept, list) else set()
    return [p for p in content["picks"] if p["id"] not in looked_into]


def _reading(rows: Sequence[Mapping[str, Any]] | None, given: Collection[str], t: _Told) -> list[c20.IdeaAccount]:
    """``given``: the ideas a pick was given of. The last look before the kick-off says what it would give then, and a pick of the day before stood without being given again (IA-716)."""
    def facts(of: Sequence[Mapping[str, Any]]) -> ItemList[c20.Fact]:
        return _list(c20.Fact, [c20.Fact(layer=cast(Layer, f["layer"]), text=t.words((f["es"], f["en"])), came_true=_or_nothing(f["came_true"])) for f in of if f["weight"]])

    out = []
    for i in rows or ():  # an idea nothing spoke for is not told: what went against it is what spoke for another
        idea = BY_NAME[i["idea"] if i["side"] is None else f"{i['idea']}:{i['side']}"]
        gave = i["gave_a_pick"] or idea.name in given
        if not (gave or any(f["weight"] for f in i["for"])):
            continue
        out.append(c20.IdeaAccount(key=cast(IdeaKey, i["idea"]), side=i["side"], label=t.words(words.sought(idea, t.teams["home"], t.teams["away"])), gave_a_pick=gave,
                                   held=_or_nothing(i["held"]), reasons=facts(i["for"]), against=facts(i["against"])))
    return out


def _picks(rows: Sequence[Mapping[str, Any]], named: Mapping[int, Mapping[str, str]], t: _Told) -> list[c20.PickAccount]:
    return [c20.PickAccount(id=p["id"], label=t.words((named[p["id"]]["es"], named[p["id"]]["en"])), odds=p["odds"], pct=_sure(p["p"] / seal.WHOLE), stands=p["stands"],
                            result=_or_nothing(p["result"]), profit_units=_or_nothing(p["profit"]), closing_value_pct=NOTHING if p["clv"] is None else round(p["clv"] * 100, 1)) for p in rows]


def _chronicle(c: Mapping[str, Any] | None, t: _Told) -> c20.ChronicleAccount | Missing:
    """How the chronicle had been made, and how much of it held. An account of before IA-718 counted its men on what the page said once the line-ups were in, which cannot be wrong: of
    those nothing is told."""
    if c is None:
        return NOTHING
    told, text = c.get("told"), say.who_played(c.get("told") or ())
    men = (0, 0) if told is None else c["men"]
    wrong = [c20.ManTold(side=m["side"], player=t.person(m), said=cast(Any, SAID[m["level"]]), firm=m["firm"], fate=m["fate"]) for m in told or () if m["held"] is False]
    return c20.ChronicleAccount(
        written_by=c["by"], written_at=c["written_at"], hours_before=c["hours_before"], sentences=c["sentences"], with_news=c["with_news"], outlets=c["outlets"],
        with_line_ups=c["with_line_ups"], versions=c["written"], refused=c["refused"], sentences_refused=c["sentences_refused"],
        announced=c20.Kept(so=c["announced"][0], of=c["announced"][1]), men=c20.Kept(so=men[0], of=men[1]), men_text=None if text is None else t.words(text),
        men_wrong=None if text is None else _list(c20.ManTold, wrong))


def _played(content: Mapping[str, Any], t: _Told) -> c20.Played:
    p = content["played"]

    def missed(m: Mapping[str, Any], fate: str) -> c20.Missed:
        return c20.Missed(player=t.person(m), pct=_sure(m["p"] / seal.WHOLE), fate=cast(c20.Fate, fate), said=cast(Any, SAID.get(str(m.get("said")))))

    def side(s: Mapping[str, Any]) -> c20.SideAccount:
        e = s["eleven"]
        return c20.SideAccount(
            official=s["official"], eleven=NOTHING if e is None else c20.Eleven(right=e["right"], missed=_list(c20.Missed, [missed(m, m["fate"]) for m in e["missed"]]),
                                                                              instead=_list(c20.Person, [t.person(m) for m in e["instead"]]), as_of=e.get("known_at")),
            unannounced=_list(c20.Missed, [missed(m, "no_convocado") for m in s["unannounced"]]),
            changes=_list(c20.Change, [c20.Change(minute=c["minute"], extra=c["extra"], on=t.person(c["on"]), off=None if c["off"] is None else t.person(c["off"]), score=_score(c["score"]))
                                       for c in s["changes"]]))

    return c20.Played(
        home=side(p["home"]), away=side(p["away"]),
        absences=_list(c20.AbsenceAccount, [c20.AbsenceAccount(
            side=a["side"], player=t.person(a), said=cast(Any, SAID.get(a["level"], "duda")), by=a["by"], firm=a["firm"], weighs=a["key"], in_chronicle=a["told"], fate=a["fate"],
            held=_or_nothing(a["held"])) for a in p["absences"]]),
        goals_by_substitutes=_list(c20.LateGoal, [c20.LateGoal(side=g["side"], player=t.person(g["player"]), minute=g["minute"], extra=extra, came_on=g["came_on"])
                                                  for g, extra in with_added_time(content["played"]["goals_by_substitutes"], content["happened"]["events"])]))


def _beside(content: Mapping[str, Any], about: str, f: Mapping[str, Any] | None, record: Record) -> say.Beside:
    """What the account says elsewhere of what its questions ask: how the match was decided, who was ahead in the added time, who was in doubt, and how often a figure like the one of the
    favourite comes true, as ``_expected`` tells it."""
    result, mine = content["happened"]["result"] or {}, SIDES.index(about)
    like = None if f is None else _like_it({"market": "1X2", "outcome": f["side"], "line": None, "p": round(f["p"] * seal.WHOLE)}, record)
    return say.Beside(went_on=_went_on(result), doubts=sum(1 for a in content["played"]["absences"] if a["level"] == "doubt"), like=like.pct if isinstance(like, c20.LikeIt) else None,
                      at_the_end=any(e["kind"] in SCORES and e["minute"] <= 90 and e["score"][mine] > e["score"][1 - mine] for e in content["happened"]["events"] or ()))


def _surprise(content: Mapping[str, Any], t: _Told, record: Record) -> c20.Surprise | Missing:
    s = surprise.again(content)
    if s is None:
        return NOTHING
    least, f = s["least"], s["favourite"]
    label, beside = None if least is None else t.words(say.least(least, t.teams)), _beside(content, s["about"], f, record)
    return c20.Surprise(
        version=s["version"], unexpected=_or_nothing(s["unexpected"]), at_most_pct=_sure(s["at_most"]), least=NOTHING if label is None else c20.Least(label=label, pct=_sure(least["p"])),
        favourite=NOTHING if f is None else c20.Favourite(side=f["side"], pct=_sure(f["p"]), houses_pct=_pct(f["houses"])), about=s["about"],
        questions=[c20.Question(key=q["key"], ask=t.words(say.ASKED[q["key"]]), answer=q["answer"], text=t.words(say.answered(q, t.teams, beside))) for q in s["questions"]],
        hypotheses=_list(c20.Hypothesis, [c20.Hypothesis(key=h["key"], text=t.words(say.supposed(h, t.teams, s["about"])), won=c20.Seen(**h["won"]), drew=c20.Seen(**h["drew"]),
                                                         lost=c20.Seen(**h["lost"])) for h in s["hypotheses"]]),
        unproven=t.words(say.UNPROVEN))


def _numbers(content: Any) -> set[int]:
    """Every player the account names, by the provider's number: whoever has an ``id`` and a ``name`` beside it."""
    if isinstance(content, Mapping):
        own = {int(content["id"])} if content.get("id") is not None and "name" in content else set()
        return own.union(*(_numbers(v) for v in content.values()))
    return set().union(*(_numbers(v) for v in content)) if isinstance(content, list) else set()


def page_record(conn: Conn) -> Record:
    """What «Cómo le va a PrediGol» counts, as it is kept for every reader: the keeper of the site renews it."""
    return {f.market: f.bins for f in transparency.common_now(conn).forecasts}


def build(conn: Conn, r: Row, *, moment: datetime, record: Record | None = None) -> c20.MatchAccount:
    """The account of a row of ``ACCOUNT_SQL``, with the page each man has and how each pick was called."""
    content = r["content"]
    people = {int(p["number"]): int(p["id"]) for p in fetch_all(conn, PEOPLE_SQL, {"men": sorted(_numbers(content))})}
    picks = [int(p["id"]) for p in content["picks"]]
    return sheet(r, people, {int(p["id"]): p["pick"] for p in fetch_all(conn, PICKS_SQL, {"ids": picks})} if picks else {}, moment=moment,
                 record=record)


def sheet(r: Mapping[str, Any], people: Mapping[int, int], picks: Mapping[int, Mapping[str, str]], *, moment: datetime, record: Record | None = None) -> c20.MatchAccount:
    """The answer, from what was kept. Pure. ``people``: the number of the provider -> the man's page; ``picks``: how each was called; ``record``: ``page_record``, and without it how often
    a figure comes true is what was measured once."""
    content, t = one_name(r["content"]), _Told(r, people)
    given, told_again = _given(content, r["sealed"]), changed.told(r["changes"], content, t.teams, picks)
    return c20.MatchAccount(
        freshness=Freshness(generated_at=moment, stale=False),
        match=Match(fixture_id=int(r["fixture_id"]), kickoff_at=r["kickoff_at"], competition=Competition(id=int(r["competition_id"]), name=r["competition_name"],
                                                                                                          country=r["competition_country"], flag_url=r["competition_flag"]),
                    home=Ref(id=int(r["home_id"]), name=r["home_name"]), away=Ref(id=int(r["away_id"]), name=r["away_name"])),
        stage=r["stage"], version=r["version"], made_at=r["made_at"], data_at=r["data_at"],
        firm_at=r["kickoff_at"] + account.FIRM_BY if r["stage"] == account.PROVISIONAL else None,
        seal=NOTHING if r["sealed_at"] is None else c20.Sealed(at=r["sealed_at"], complete=r["complete"]), happened=_happened(content["happened"], t),
        expected=_list(c20.Expected, _expected(content["expected"], content["happened"], t, record or {})), lines=_lines(content["lines"], r["sealed"]),
        reading=_list(c20.IdeaAccount, _reading(content["reading"], {p["idea"] for p in given}, t)), picks=_list(c20.PickAccount, _picks(given, picks, t)), chronicle=_chronicle(content["chronicle"], t), played=_played(content, t),
        surprise=_surprise(content, t, record or {}), changes=_list(c20.Correction, [c20.Correction(what=c["what"], was=c["was"], now=c["now"]) for c in r["changes"]]),
        changed=_list(Words, [t.words(x) for x in told_again]) if told_again else None)


def private_match(conn: Conn, fixture_id: int, *, record: Callable[[Conn], Record] | None = None) -> Envelope[c20.MatchAccount]:
    """``record``: where the page's own record is asked for. The site passes ``page_record``, which it keeps; somebody going through many accounts in a process that keeps nothing asks
    for it once, or does without."""
    r = fetch_one(conn, ACCOUNT_SQL, {"f": fixture_id})
    if r is None:
        raise ApiError(404, "not_found", "no account of this match")
    return ok(build(conn, r, moment=now(), record=None if record is None else record(conn)))
