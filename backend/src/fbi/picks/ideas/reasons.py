"""What each fact of the reading says for an idea and against it (IA-635; step 2 of the owner's seventh axis). Pure.

A fact points somewhere, and that is all it does: to one of the two sides (or to a draw, when a draw is enough for one of them), or to more goals or fewer.
The same facts are read for every idea, so what speaks for one speaks against its contrary, and nobody chooses which ones to look at. Two facts of one layer are
one reason: a layer speaks for an idea when what it has for it weighs more than what it has against it.

Three things a fact never does here. It never raises a probability: the figure is the page's (``prices``). It is never a rumour, nor a doubt: a player in
doubt is a condition of the pick (``Note``), as the days of rest, a long trip or a cup match in four days are - measured on matches already played, none of
them moved the result (17 to 23-dic-2026). And it is never told without the matches it comes from.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass, field, replace
from typing import Any, Final

from fbi.api.services import reading as reading_service
from fbi.picks.ideas import catalogue as cat
from fbi.picks.ideas.catalogue import IDEAS, LAYERS, SIDES, Axis, Idea, Layer, Side, other
from fbi.picks.ideas.sheet import Sheet, number, obj, whole


@dataclass(frozen=True, slots=True)
class Signal:
    """A fact and where it points. ``params`` has every number and every name its sentence tells (``fbi.picks.ideas.words``)."""

    axis: Axis
    points: str
    layer: Layer
    code: str
    weight: int
    ref: str
    side: Side | None = None
    params: Mapping[str, Any] = field(default_factory=dict)
    confirmed: bool = False
    """A fact of this match - who is missing - and not of the ones before it."""
    who: tuple[int, ...] = ()
    """The players it is about, by their provider ids: what is asked of the match once it is over (``grade``)."""


@dataclass(frozen=True, slots=True)
class Note:
    """What a pick depends on, or can go wrong with it, and is no reason: told, never counted."""

    code: str
    ref: str
    side: Side | None = None
    params: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class Absent:
    player: str
    mark: str | None
    """keeper, scorer or starter; None: a player who weighs little."""
    out: bool
    """False: in doubt."""
    kind: str | None
    ref: str
    id: int | None = None


ACCOMPANY: Final = frozenset({"met_won", "met_goals"})
"""The past meetings: they weigh with the statistics of their layer and are told, and are never a reason by themselves - five or eight matches in five years, of
other line-ups and other coaches, are a small sample (rule 9 of the owner's plan)."""


@dataclass(frozen=True, slots=True)
class Reading:
    """What the reading of a match says of one idea."""

    idea: Idea
    speaks_for: tuple[Signal, ...]
    speaks_against: tuple[Signal, ...]
    looked: frozenset[Layer]

    def _weight(self, signals: Iterable[Signal], layer: Layer) -> int:
        return sum(s.weight for s in signals if s.layer == layer)

    def _ahead(self, these: tuple[Signal, ...], those: tuple[Signal, ...]) -> tuple[Layer, ...]:
        return tuple(x for x in LAYERS if self._weight(these, x) > self._weight(those, x) and any(s.layer == x and s.code not in ACCOMPANY for s in these))

    @property
    def layers_for(self) -> tuple[Layer, ...]:
        return self._ahead(self.speaks_for, self.speaks_against)

    @property
    def layers_against(self) -> tuple[Layer, ...]:
        return self._ahead(self.speaks_against, self.speaks_for)

    @property
    def strong(self) -> int:
        return sum(1 for s in self.speaks_for if s.weight > 1)

    @property
    def confirmed(self) -> bool:
        return any(s.confirmed for s in self.speaks_for)

    @property
    def of_its_own(self) -> bool:
        """Whether an idea that says a side is the better one has a fact of that side, or of the two compared, and not only what is wrong with the other (IA-643). On 30 Dec
        2026 «Kilmarnock es superior» rested on a rival with four starters out and six matches without winning, and against it had that Kilmarnock had won 2 of its 10
        matches at home and allowed the most goals of its table: a weak rival does not make a side the better one."""
        return self.idea.side is None or any(s.side == self.idea.side and s.code not in ACCOMPANY for s in self.speaks_for)

    @property
    def why_not(self) -> cat.WhyNot | None:
        """What the reading alone lacks to hold the idea; None when it holds."""
        if len(self.looked) < cat.MIN_LOOKED:
            return "sin_buscar"
        if len(self.layers_for) < cat.MIN_LAYERS:
            return "sin_razones"
        return "en_contra" if len(self.layers_against) >= len(self.layers_for) else None

    def ordered(self) -> tuple[Signal, ...]:
        """The reasons as they are told: the first of each layer that speaks for the idea, the heaviest layers first, and then the rest of them."""
        by_layer = {x: sorted((s for s in self.speaks_for if s.layer == x), key=lambda s: -s.weight) for x in self.layers_for}
        layers = sorted(by_layer, key=lambda x: (-self._weight(self.speaks_for, x) + self._weight(self.speaks_against, x), LAYERS.index(x)))
        return (*(by_layer[x][0] for x in layers), *(s for x in layers for s in by_layer[x][1:]))

    def told(self) -> tuple[Signal, ...]:
        """The same, with a fact of the side of the idea - or of the two compared - among the first three (IA-649): the one that lets it be given (``of_its_own``) can be in
        a layer that speaks as much against it as for it, and a sheet that names only what is wrong with the rival does not say why this side."""
        found, side = self.ordered(), self.idea.side
        if side is None or self.idea.apart or any(s.side == side for s in found[:3]):
            return found
        own = next((s for s in (*found[3:], *self.speaks_for) if s.side == side and s.code not in ACCOMPANY), None)
        return found if own is None else (*found[:2], own, *(s for s in found[2:] if s is not own))


def good(value: float, at: tuple[float, float]) -> int:
    """0, 1 or 2: how far over the two figures a value is."""
    return 2 if value >= at[1] else 1 if value >= at[0] else 0


def bad(value: float, at: tuple[float, float]) -> int:
    return 2 if value <= at[1] else 1 if value <= at[0] else 0


# ── how each side arrives ──────────────────────────────────────────────────────────────────────────────────────────────────────────────

def _form(s: Sheet, side: Side) -> Iterator[Signal]:
    found = s.fact("form", side)
    run = "" if found is None else str(found.params.get("sequence") or "")
    n = len(run)
    if found is None or n < cat.FORM_MATCHES:
        return
    wins, draws, losses = run.count("W"), run.count("D"), run.count("L")
    points = 3 * wins + draws
    params = {"team": s.team(side), "points": points, "of": 3 * n, "n": n, "wins": wins, "draws": draws, "losses": losses}
    if weight := good(points / n, cat.FORM_GOOD):
        yield Signal("result", side, "llegada", "form_good", weight, found.ref, side, params)
    elif weight := bad(points / n, cat.FORM_BAD):
        yield Signal("result", other(side), "llegada", "form_bad", weight, found.ref, side, params)


def _ground(s: Sheet, side: Side) -> Iterator[Signal]:
    """What a side has done this season where it plays today. Of a match on neutral ground there is nothing to say."""
    if s.neutral:
        return
    record = s.row(side).get(f"{side}_record")
    counts = [whole(x) for x in record] if isinstance(record, list) and len(record) == 3 else []
    if len(counts) != 3 or any(c is None for c in counts):
        return
    wins, draws, losses = (int(c or 0) for c in counts)
    n = wins + draws + losses
    if n < cat.GROUND_MATCHES:
        return
    params = {"team": s.team(side), "wins": wins, "draws": draws, "losses": losses, "n": n, "ground": side}
    if weight := good(wins / n, cat.GROUND_GOOD[side]):
        yield Signal("result", side, "llegada", "ground_good", weight, f"P:standings.{side}.{side}_record", side, params)
    elif weight := bad(wins / n, cat.GROUND_BAD[side]):
        yield Signal("result", other(side), "llegada", "ground_bad", weight, f"P:standings.{side}.{side}_record", side, params)


def _runs(s: Sheet, side: Side) -> Iterator[Signal]:
    seen = whole(s.last_ten(side).get("n"))
    for code, name, limits, to in (("streak_unbeaten", "unbeaten", cat.UNBEATEN, side), ("streak_winless", "winless", cat.WINLESS, other(side))):
        found = s.fact(code, side)
        n = None if found is None else whole(found.params.get("n"))
        if found is not None and n is not None and (weight := good(n, limits)):
            yield Signal("result", to, "llegada", name, weight, found.ref, side,
                         {"team": s.team(side), "n": n, "at_least": seen is not None and n >= seen})


def _similar(s: Sheet, side: Side) -> Iterator[Signal]:
    found = s.fact("table_record", side)
    if found is None:
        return
    p = found.params
    played, points = whole(p.get("played")), whole(p.get("points"))
    if played is None or points is None or played < cat.SIMILAR_MATCHES:
        return
    params = {"team": s.team(side), "rival": s.team(other(side)), "first": p.get("first"), "last": p.get("last"), "played": played,
              "wins": p.get("wins"), "draws": p.get("draws"), "losses": p.get("losses"), "points": points, "of": 3 * played}
    if weight := good(points / played, cat.SIMILAR_GOOD):
        yield Signal("result", side, "llegada", "similar_good", weight, found.ref, side, params)
    elif weight := bad(points / played, cat.SIMILAR_BAD):
        yield Signal("result", other(side), "llegada", "similar_bad", weight, found.ref, side, params)


def _placed(s: Sheet) -> tuple[Side, float, dict[str, Any]] | None:
    """Who is ahead in the table the two share, by how many points a match, and the two places; None: not one table, too few matches, or one that does not follow its
    points."""
    rows = {side: s.row(side) for side in SIDES}
    read = {side: (whole(r.get("rank")), whole(r.get("points")), whole(r.get("played"))) for side, r in rows.items()}
    if rows["home"].get("group") is None or rows["home"].get("group") != rows["away"].get("group"):
        return None
    (h_rank, h_points, h_played), (a_rank, a_points, a_played) = read["home"], read["away"]
    if h_rank is None or h_points is None or h_played is None or a_rank is None or a_points is None or a_played is None \
            or min(h_played, a_played) < cat.TABLE_MATCHES or min(h_rank, a_rank) < 1 or h_rank == a_rank:
        return None
    gap = h_points / h_played - a_points / a_played
    ahead: Side = "home" if gap > 0 else "away"
    if gap == 0 or (h_rank < a_rank) != (ahead == "home"):
        return None
    told = {"home": (h_rank, h_points, h_played), "away": (a_rank, a_points, a_played)}
    return ahead, abs(gap), {
        "team": s.team(ahead), "rival": s.team(other(ahead)), "rank": told[ahead][0], "points": told[ahead][1], "played": told[ahead][2],
        "rival_rank": told[other(ahead)][0], "rival_points": told[other(ahead)][1], "rival_played": told[other(ahead)][2]}


def _table(s: Sheet) -> Iterator[Signal]:
    """The two sides far apart in one table. It is what the season's results left, so it is told in the layer of the results."""
    found = _placed(s)
    if found is not None and (weight := good(found[1], cat.TABLE_GAP)):
        yield Signal("result", found[0], "llegada", "table_gap", weight, f"P:standings.{found[0]}.points", found[0], found[2])


# ── the statistics and the meetings ────────────────────────────────────────────────────────────────────────────────────────────────────

def _chances(s: Sheet) -> dict[Side, tuple[float, float, int]] | None:
    """What each side makes and allows, in expected goals a match, or None: not of both, or of too few matches."""
    out: dict[Side, tuple[float, float, int]] = {}
    for side in SIDES:
        found = s.fact("xg", side)
        made, allowed, n = (None, None, None) if found is None else (number(found.params.get("xg_for")), number(found.params.get("xg_against")),
                                                                     whole(found.params.get("n")))
        if made is None or allowed is None or n is None or n < cat.CHANCES_MATCHES:
            return None
        out[side] = (made, allowed, n)
    return out


def _shots(s: Sheet) -> dict[Side, tuple[float, float, int]] | None:
    """The same in shots on target, for the matches nobody counts expected goals in."""
    out: dict[Side, tuple[float, float, int]] = {}
    for side in SIDES:
        block, n = s.last_ten(side), s.known(side, "sot")
        made, allowed = number(block.get("sot")), number(block.get("sot_against"))
        if made is None or allowed is None or n < cat.SHOTS_MATCHES:
            return None
        out[side] = (made, allowed, n)
    return out


def _pair(s: Sheet, ahead: Side, of: Mapping[Side, tuple[float, float, int]]) -> dict[str, Any]:
    mine, theirs = of[ahead], of[other(ahead)]
    return {"team": s.team(ahead), "rival": s.team(other(ahead)), "made": mine[0], "allowed": mine[1], "n": mine[2],
            "rival_made": theirs[0], "rival_allowed": theirs[1], "rival_n": theirs[2]}


def _balance(s: Sheet) -> Iterator[Signal]:
    for of, limits, code, ref in ((_chances(s), cat.CHANCES_AHEAD, "chances_ahead", "P:dossier.teams"), (_shots(s), cat.SHOTS_AHEAD, "shots_ahead", "P:dossier.teams")):
        if of is None:
            continue
        gap = (of["home"][0] - of["home"][1]) - (of["away"][0] - of["away"][1])
        if weight := good(abs(round(gap, 2)), limits):
            ahead: Side = "home" if gap > 0 else "away"
            yield Signal("result", ahead, "estadistica", code, weight, f"{ref}.{ahead}", ahead, _pair(s, ahead, of))
        return  # the shots only where the chances are not counted


_STANDS_FOR: Final[dict[tuple[str, str], bool]] = {
    ("goals_for", "most"): True, ("goals_against", "least"): True, ("sot_for", "most"): True, ("sot_against", "least"): True,
    ("goals_for", "least"): False, ("goals_against", "most"): False, ("sot_for", "least"): False, ("sot_against", "most"): False}
"""Whether standing alone at that end of the table speaks well of a side. The corners say nothing of who wins."""


def _standout(s: Sheet, side: Side) -> Iterator[Signal]:
    found = s.fact("stat_standout", side)
    if found is None:
        return
    metric, end = str(found.params.get("metric")), str(found.params.get("end"))
    good = _STANDS_FOR.get((metric, end))
    if good is None:
        return
    params = {"team": s.team(side), "metric": metric, "end": end, "value": found.params.get("value"), "total": found.params.get("total"),
              "n": found.params.get("n"), "teams": found.params.get("teams")}
    yield Signal("result", side if good else other(side), "estadistica", "stands_out", 1, found.ref, side, params)
    yield Signal("goals", "open" if end == "most" else "closed", "estadistica", "stands_out", 1, found.ref, side, params)


PLACES_APART: Final = 3
GAP_APART: Final = 0.3
"""How far ahead of the side of an idea its rival is in the table for it to be told, when it is not enough to weigh (``told_apart``): three places, and a point every
three matches or so."""
MET_APART: Final = 2
SHARE_APART: Final = 2 / 3
"""The same of the meetings of the two: two or more, and the rival won two of every three."""


def told_apart(s: Sheet, reading: Reading) -> tuple[Signal, ...]:
    """What the page of a match says against the side of an idea and the reading does not weigh: its rival well ahead of it in the table, and the meetings of the two its
    rival won (IA-649). With weight 0: told with what goes against the pick, and it moves nothing - neither whether there is one, nor its strength, nor its order.

    On 30 Dec 2026 the first pick of these said «gana Kilmarnock» and its sheet, that the side had won 2 of its 10 matches at home. The chronicle beside it said that
    Kilmarnock were last and Falkirk fifth, and that Falkirk had won the four meetings of the two: half a point a match and four meetings are less than what this method
    takes for a reason (``cat.TABLE_GAP``, ``cat.MET_MATCHES``), and a reader wants to be told of both."""
    side = reading.idea.side
    if side is None or reading.idea.apart:
        return ()
    rival, weighed = other(side), {x.code for x in reading.speaks_against}
    out = []
    found = _placed(s)
    if "table_gap" not in weighed and found is not None and found[0] == rival and found[1] >= GAP_APART and found[2]["rival_rank"] - found[2]["rank"] >= PLACES_APART:
        out.append(Signal("result", rival, "llegada", "table_gap", 0, f"P:standings.{rival}.points", rival, found[2]))
    listed = s.meetings()
    won = sum((m["goals_home_side"] > m["goals_away_side"]) == (rival == "home") and m["goals_home_side"] != m["goals_away_side"] for m in listed)
    if "met_won" not in weighed and len(listed) >= MET_APART and won / len(listed) >= SHARE_APART:
        out.append(Signal("result", rival, "estadistica", "met_won", 0, "P:h2h", rival, {"team": s.team(rival), "rival": s.team(side), "wins": won, "n": len(listed)}))
    return tuple(out)


def _met(s: Sheet) -> Iterator[Signal]:
    listed = s.meetings()
    n = len(listed)
    if n < cat.MET_MATCHES:
        return
    goals = [(int(m["goals_home_side"]), int(m["goals_away_side"])) for m in listed]
    won = {"home": sum(h > a for h, a in goals), "away": sum(a > h for h, a in goals)}
    for side in SIDES:
        if weight := good(won[side] / n, cat.MET_SHARE):
            yield Signal("result", side, "estadistica", "met_won", weight, "P:h2h", side,
                         {"team": s.team(side), "rival": s.team(other(side)), "wins": won[side], "n": n})
    many = sum(h + a > 2 for h, a in goals)
    params = {"over": many, "n": n, "home_team": s.home, "away_team": s.away}
    if many / n >= cat.MET_GOALS[0]:
        yield Signal("goals", "open", "estadistica", "met_goals", 1, "P:h2h", None, params)
    elif many / n <= cat.MET_GOALS[1]:
        yield Signal("goals", "closed", "estadistica", "met_goals", 1, "P:h2h", None, params)


# ── the goals ──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────

def _seen(s: Sheet) -> Iterator[Signal]:
    """In how many of the last ten of each side there were three goals or more, or both sides scored, against what is usual where the match is played."""
    for f in s.all("market_seen"):
        p = f.params
        home, away, usual = whole(p.get("home")), whole(p.get("away")), whole(p.get("usual"))
        if p.get("home_n") != cat.GOALS_OF or p.get("away_n") != cat.GOALS_OF or home is None or away is None or usual is None:
            continue
        both, share = home + away, (home + away) * 100 / (2 * cat.GOALS_OF)
        code = {"goals": "goals_seen", "btts": "both_scored"}.get(str(p.get("market")))
        if code is None:
            continue
        params = {k: p[k] for k in ("home", "away", "home_n", "away_n", "home_team", "away_team", "usual") if k in p}
        if min(home, away) >= cat.GOALS_EACH and share - usual >= cat.GOALS_APART and (weight := good(both, cat.GOALS_MANY)):
            yield Signal("goals", "open", "llegada", code, weight, f.ref, None, params)
        elif max(home, away) <= cat.GOALS_EACH and usual - share >= cat.GOALS_APART and (weight := bad(both, cat.GOALS_FEW)):
            yield Signal("goals", "closed", "llegada", code, weight, f.ref, None, params)


def _total(s: Sheet) -> Iterator[Signal]:
    """What the two make and allow between them: expected goals of the match, or shots on target where those are not counted."""
    for of, many, few, code in ((_chances(s), cat.CHANCES_MANY, cat.CHANCES_FEW, "chances_total"), (_shots(s), cat.SHOTS_MANY, cat.SHOTS_FEW, "shots_total")):
        if of is None:
            continue
        total = round(sum(x[0] + x[1] for x in of.values()) / 2, 2)
        params = {"home_team": s.home, "away_team": s.away, "total": total, "home_made": of["home"][0], "home_allowed": of["home"][1],
                  "away_made": of["away"][0], "away_allowed": of["away"][1], "home_n": of["home"][2], "away_n": of["away"][2]}
        if weight := good(total, many):
            yield Signal("goals", "open", "estadistica", code, weight, "P:dossier.teams", None, params)
        elif weight := bad(total, few):
            yield Signal("goals", "closed", "estadistica", code, weight, "P:dossier.teams", None, params)
        return


# ── what each side plays for, and the tie the match belongs to ─────────────────────────────────────────────────────────────────────────

def pressure_of(s: Sheet, side: Side) -> str | None:
    found = s.fact("stakes_pressure", side)
    return None if found is None else str(found.params.get("pressure"))


def _stakes(s: Sheet) -> Iterator[Signal]:
    pressure = {side: pressure_of(s, side) for side in SIDES}
    for side in SIDES:
        rival = other(side)
        if pressure[side] == "settled" and pressure[rival] not in (None, "settled"):
            yield Signal("result", rival, "en_juego", "settled", 1, f"P:stakes.{side}", side,
                         {"team": s.team(side), "rival": s.team(rival), "pressure": pressure[rival]})
        claims = [f for f in s.all("match_stake") if f.params.get("side") == side]
        enough = next((f for f in (*claims, *s.all("next_phase_enough")) if f.params.get("side") == side and f.params.get("result") == "draw"
                       and (f.code == "next_phase_enough" or f.params.get("type") == "enough")), None)
        if enough is not None:
            told = {"team": s.team(side)}
            yield Signal("result", "draw", "en_juego", "draw_enough", 1, enough.ref, side, told)
            yield Signal("goals", "closed", "en_juego", "draw_enough", 1, enough.ref, side, told)
        only = next((f for f in claims if f.params.get("type") == "fail" and f.params.get("result") == "draw"), None)
        if only is not None:
            yield Signal("goals", "open", "en_juego", "needs_win", 1, only.ref, side, {"team": s.team(side)})
    if pressure["home"] == pressure["away"] == "relegation":
        yield Signal("goals", "closed", "en_juego", "both_fear", 1, "P:stakes.home", None, {"home_team": s.home, "away_team": s.away})


def _tie(s: Sheet) -> Iterator[Signal]:
    """A second leg: the side ahead does not need to win, and the other has to go and get it."""
    leg = s.fact("first_leg")
    home, away = (None, None) if leg is None else (whole(leg.params.get("home_goals")), whole(leg.params.get("away_goals")))
    if leg is None or home is None or away is None or home == away:
        return
    ahead: Side = "home" if home > away else "away"
    gap = abs(home - away)
    params = {"team": s.team(ahead), "rival": s.team(other(ahead)), "gap": gap, "goals_for": max(home, away), "goals_against": min(home, away)}
    weight = 2 if gap > 1 else 1
    yield Signal("result", "draw", "formato", "tie_ahead", weight, leg.ref, ahead, params)
    yield Signal("goals", "open", "formato", "tie_behind", weight, leg.ref, other(ahead),
                 {**params, "team": s.team(other(ahead)), "rival": s.team(ahead)})


# ── who is missing ─────────────────────────────────────────────────────────────────────────────────────────────────────────────────────

def missing(s: Sheet, side: Side) -> list[Absent]:
    """The players of a side who are out or in doubt, with what each of them is for it: the goalkeeper, the scorer or a usual starter, as the match's tab of
    absences marks them: the ones of the provider's report and then the ones the news of the match tell («las sanciones que llegan por noticias, igual que una baja», the
    owner's seventh axis), who are out when it is confirmed. Once the official line-up is in, nobody who is in it."""
    told = s.fact("key_absences", side)
    marks: dict[str, str] = {}
    if told is not None:
        names, given = told.params.get("players") or [], told.params.get("marks") or []
        marks = {str(n): str(m) for n, m in zip(names, given, strict=False)}
    kinds = {str(f.params.get("player")): str(f.params.get("kind")) for f in s.all("absence") if f.params.get("side") == side}
    eleven = s.eleven(side)
    out: list[Absent] = []
    for i, p in enumerate(obj(obj(s.content.get("absences")).get(side)).get("players") or [], start=1):
        if not isinstance(p, Mapping) or not p.get("name"):
            continue
        name, doubtful = reading_service.spelled(p["name"]), str(p.get("type") or "").startswith("Quest")
        mark = marks.get(name) or ("keeper" if p.get("first_choice_gk") else "starter" if p.get("key") else None)
        if eleven is not None and p.get("player_id") in eleven:
            continue  # the official line-up has the last word: he plays
        if any(a.player == name for a in out):
            continue  # listed twice, with two reasons: he is one man
        out.append(Absent(name, mark, not doubtful, kinds.get(name), f"P:absences.{side}.{i}", whole(p.get("player_id"))))
    scorer = s.scorer(side)
    for t in s.told:
        if t.side != side or (eleven is not None and t.id in eleven):
            continue
        at = next((i for i, a in enumerate(out) if a.id == t.id or a.player == t.player), None)
        if at is not None:
            if t.out and not out[at].out:
                out[at] = replace(out[at], out=True, kind=t.kind or out[at].kind, ref=t.ref)  # the report has him in doubt and the news confirm it
            elif t.firm and not t.out and out[at].out:
                out[at] = replace(out[at], out=False, ref=t.ref)  # the report has him out and the news confirm he may play: the two do not agree, and he is a doubt
            continue
        if t.back:
            continue  # nobody had said he was out
        mark = "scorer" if t.mark != "keeper" and scorer is not None and scorer.id == t.id else t.mark
        out.append(Absent(t.player, mark, t.out, t.kind, t.ref, t.id))
    return out


def light(s: Sheet, side: Side) -> tuple[list[Absent], bool]:
    """The players of a side who are out and give no reason: they are not usual starters, or nobody knows what they weigh. And whether it is known of all of them."""
    out = [a for a in missing(s, side) if a.out and a.mark is None]
    reported = (whole(obj(obj(s.content.get("absences")).get(side)).get("squad_known")) or 0) > 0
    weighed = {t.id for t in s.told if t.side == side and t.weighed}
    return out, all(a.id in weighed if a.ref.startswith("E:") else reported for a in out)


def in_doubt(s: Sheet, side: Side) -> list[Absent]:
    """The players of a side who may miss the match. With its official line-up out nobody is in doubt any more: he starts, or he does not (``_benched``)."""
    return [] if s.eleven(side) is not None else [a for a in missing(s, side) if not a.out and a.mark is not None]


HANGS_ON: Final[dict[str, tuple[str, ...]]] = {"superior": ("keeper", "scorer"), "abierto": ("scorer",), "cerrado": ("keeper",)}
"""Whom each idea cannot do without: a side is the better one with its goalkeeper and its scorer; the goals come with the scorers and stay away with the goalkeepers."""


def waits_for(s: Sheet, idea: Idea) -> tuple[Absent, ...]:
    """The players in doubt an idea hangs on: with one of them it waits for the official line-ups («una idea que depende de un titular espera a la alineación»)."""
    return tuple(a for side in (SIDES if idea.side is None else (idea.side,)) for a in in_doubt(s, side) if a.mark in HANGS_ON.get(idea.key, ()))


def _benched(s: Sheet, side: Side) -> Iterator[Signal]:
    """The official line-up is in and the scorer of the side is not in its eleven, or the goalkeeper who was in doubt, though nobody had said he was out."""
    eleven, scorer = s.eleven(side), s.scorer(side)
    if eleven is None:
        return
    told = missing(s, side)
    if scorer is not None and scorer.id is not None and scorer.id not in eleven and not any(a.out and (a.player == scorer.name or a.id == scorer.id) for a in told):
        params = {"team": s.team(side), "player": scorer.name, "mark": "scorer", "goals": scorer.goals, "matches": scorer.matches}
        yield Signal("result", other(side), "noticias", "not_starting", 1, f"P:lineups.{side}", side, params, confirmed=True, who=(scorer.id,))
        yield Signal("goals", "closed", "noticias", "not_starting", 1, f"P:lineups.{side}", side, params, confirmed=True, who=(scorer.id,))
    keeper = next((a for a in told if not a.out and a.mark == "keeper"), None)
    if keeper is not None:
        params = {"team": s.team(side), "player": keeper.player, "mark": "keeper"}
        who = () if keeper.id is None else (keeper.id,)
        yield Signal("result", other(side), "noticias", "not_starting", 1, keeper.ref, side, params, confirmed=True, who=who)
        yield Signal("goals", "open", "noticias", "not_starting", 1, keeper.ref, side, params, confirmed=True, who=who)


def _absent(s: Sheet, side: Side) -> Iterator[Signal]:
    gone = [a for a in missing(s, side) if a.out and a.mark is not None]
    by = {m: [a for a in gone if a.mark == m] for m in ("keeper", "scorer", "starter")}
    first = [*by["keeper"], *by["scorer"]]
    if first or len(by["starter"]) >= cat.ABSENT_STARTERS:
        told = [*first, *by["starter"]]
        weight = 2 if len(first) > 1 or (first and len(by["starter"]) > 1) else 1
        yield Signal("result", other(side), "noticias", "absent", weight, told[0].ref, side, {
            "team": s.team(side), "count": len(told), "others": len(told) - len(first), "players": [{"name": a.player, "mark": a.mark, "kind": a.kind} for a in told[:3]]}, confirmed=True, who=_ids(told))
    if by["keeper"]:
        yield Signal("goals", "open", "noticias", "keeper_out", 1, by["keeper"][0].ref, side,
                     {"team": s.team(side), "player": by["keeper"][0].player, "kind": by["keeper"][0].kind}, confirmed=True, who=_ids(by["keeper"][:1]))
    if by["scorer"]:
        yield Signal("goals", "closed", "noticias", "scorer_out", 1, by["scorer"][0].ref, side,
                     {"team": s.team(side), "player": by["scorer"][0].player, "kind": by["scorer"][0].kind}, confirmed=True, who=_ids(by["scorer"][:1]))


def _ids(of: Iterable[Absent]) -> tuple[int, ...]:
    return tuple(a.id for a in of if a.id is not None)


# ── the whole ──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────

def signals(s: Sheet) -> tuple[Signal, ...]:
    """Every fact of the match that points somewhere."""
    out: list[Signal] = [*_tie(s), *_stakes(s)]
    for side in SIDES:
        out += [*_form(s, side), *_ground(s, side), *_runs(s, side), *_similar(s, side)]
    out += [*_table(s), *_seen(s), *_balance(s), *_total(s)]
    for side in SIDES:
        out += [*_standout(s, side), *_absent(s, side), *_benched(s, side)]
    return (*out, *_met(s))


def readings(s: Sheet) -> tuple[Reading, ...]:
    """What the match says of each idea of the catalogue."""
    found = signals(s)
    return tuple(Reading(i, tuple(x for x in found if x.axis == i.axis and x.points == i.points),
                         tuple(x for x in found if x.axis == i.axis and x.points in i.against), s.looked) for i in IDEAS)


def margin(s: Sheet, side: Side) -> bool:
    """Whether there are reasons for more than a win: the side makes a goal a match more than it allows, its rival allows a goal a match more than it makes, or
    the chances of the two are as far apart. A handicap asks for them; a win does not."""
    ten, theirs = s.last_ten(side), s.last_ten(other(side))
    gaps = [(number(b.get("goals_for")), number(b.get("goals_against"))) for b in (ten, theirs)]
    if any(a is None or b is None for a, b in gaps):
        return False
    own, rival = (float(a or 0) - float(b or 0) for a, b in gaps)
    chances = next((x for x in _balance(s) if x.points == side), None)
    return own >= cat.MARGIN_GOALS and (rival <= -cat.MARGIN_GOALS / 2 or (chances is not None and chances.weight > 1))


def notes(s: Sheet, idea: Idea) -> tuple[Note, ...]:
    """What the pick of an idea depends on or can go wrong with it: of its own side, or of the two when it is about the goals. Of a corner or a card, that they stop being
    counted at ninety minutes."""
    ninety = (Note("ninety", "P:dossier.context", None, {}),) if s.kind in ("final", "second_leg", "knockout") else ()
    if idea.apart:
        return ninety
    sides: tuple[Side, ...] = SIDES if idea.side is None else (idea.side,)
    out: list[Note] = []
    for side in sides:
        out += [Note("doubt", a.ref, side, {"team": s.team(side), "player": a.player, "mark": a.mark}) for a in in_doubt(s, side)]
        for item in s.news:
            if item.news_type == "coach" and item.side == side and item.status in ("CONFIRMED", "PROBABLE"):
                out.append(Note("coach", f"N:{item.id}", side, {"team": s.team(side), "firm": item.firm}))
                break
    for code, name in (("calendar_rotation", "rotation"), ("calendar_next", "next_match"), ("calendar_rest", "rest"), ("calendar_busy", "busy"),
                       ("calendar_trip", "trip")):
        out += [Note(name, f.ref, side, {k: v for k, v in f.params.items() if k not in ("side", "league", "season", "type")})
                for side in sides for f in s.all(code) if f.params.get("side") == side]
    return (*out, *ninety)
