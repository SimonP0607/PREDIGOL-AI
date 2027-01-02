"""What the accounts of the matches leave to learn, once a week (IA-674, ``learning-report-v1``; the owner's fifth decision of 31-dic-2026): five conclusions at most, each with the
rung of his ladder it stands on. Pure.

THE QUESTIONS ARE ALWAYS THE SAME, and were written on 31 December 2026, before the first account was made. Of each group, whether what happened is away from what the page had said:

    tramo       of each thing the page tells by its name (the result, the goals, both to score, corners, cards, goals before half-time), band by band of probability
    liga        of each competition, all of those things together
    idea        where the reading had reasons for an idea and where it had none: whether the page's own figure was short or long there
    once        of the men it saw in the eleven, by how sure it was of them
    cronica     of what «Qué puede esperarse» said; and of that, apart, by how the chronicle had been made: with the official line-ups in or before them, with news of the match or
                without, by the language model or by rules (IA-695, added that same night, before the first firm account: «cómo se hizo la crónica y qué resultados dio»)
    inesperado  how many matches were unexpected, against what is usual: 477 of 6,301

A group is an OBSERVATION when over the last four weeks it is further from its word than chance explains once paid for every group looked at (``calibration_watch.by_group``, Holm) and by
three points or more. An observation is looked at ONCE MORE, by itself, in the matches that came after the ones that showed it and when there are as many: away on the same side, it
``se_repite``; otherwise ``no_se_repite`` and it is closed. Out of one day, or one week, nothing comes out but an observation, and out of the accounts nothing else: a hypothesis is
written with its test, by a person, before looking at more data. What a study found (``fbi.research.learned``), what a test of the plan answered and what the alarm withdrew come with
the rung they have; and two tests are made here, each when its matches are there: which facts of the reading say something the page's figure does not (``facts``), and whether both
teams to score is still said with too much confidence (``both``). Two things are asked of the matches themselves and come already asked (IA-724): the tests of the picks and of the page's
figure that wait for a sample, each told the Monday it has it (``tests``); and, in the first report of a month, the risks of a pick measured again (``risks``). And the questions of the
parlay laboratory, asked every Monday of combinations that share no match: the ones answered since the last one go in one conclusion (``lab``, IA-727).

A conclusion is told once at each rung. When there are more than five, the ones further up go first and the rest wait for the next Monday (``held_back``): none is lost.

With them goes THE LIST of the matches of the week nobody expected (``not_expected``), and the eight questions counted among those and among the others: a fact that is as common on both
sides is not taken for a cause. And THE FIGURES of every group looked at (``figures``), the ones that keep their word beside the ones that do not.
"""

from __future__ import annotations

from collections.abc import Hashable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Any, Final

from fbi.api.services.aftermath import (
    both,
    facts,
    forward_say,
    lab_say,
    learning_say,
    lines,
    seal,
    surprise,
)
from fbi.api.services.aftermath.say import Pair
from fbi.intel import calibration_watch as cw
from fbi.parlaylab import answers as lab
from fbi.research import pick_risks
from fbi.research.learned import Study

VERSION: Final = "learning-report-v1"
MOST: Final = 5
WINDOW: Final = timedelta(days=28)
LEAST: Final = 50
"""The matches a group needs."""
GAP: Final = 0.03
"""A difference of less than three points is not worth a conclusion, however sure it is."""
AGAIN: Final = 1.96
"""An observation is looked at again by itself: one question, one look."""
BANDS: Final = (0.0, 0.50, 0.60, 0.70, 0.80, 1.0)
SURE: Final = (0.0, 0.70, 0.90, 1.0)
REASONS: Final = 2
"""Facts for an idea from which the reading had reasons for it."""
USUAL_UNEXPECTED: Final = 518 / 6301
ORDER: Final = ("su_si", "prueba", "adelante", "seguimiento", "publicado", "hipotesis", "se_repite", "no_se_repite", "observacion")
"""Which conclusions go first: what waits for his yes, what a test answered and what the alarm withdrew that week, before what was published earlier. The ones that do not fit are told
the Monday after."""
STATED: Final[Mapping[tuple[str, str], tuple[str, str]]] = {
    ("superior", "home"): ("1X2", "Home"), ("superior", "away"): ("1X2", "Away"), ("abierto", ""): ("OU", "Over"), ("cerrado", ""): ("OU", "Under")}
"""The figure the page states of what an idea says. The ideas about counts have none of their own."""


@dataclass(frozen=True, slots=True)
class Account:
    """What the report reads of a match: its newest firm account and the seal it was made against."""

    match: int
    kickoff: datetime
    competition: int
    content: Mapping[str, Any]
    seal: Mapping[str, Any] | None


@dataclass(frozen=True, slots=True)
class Open:
    """An observation told on an earlier Monday that nobody has looked at again yet."""

    key: str
    until: datetime
    """The end of the matches that showed it: only the ones after them count."""
    matches: int
    above: bool
    """More happened than was said."""


def band(p: float, edges: Sequence[float]) -> str:
    """«60-70», the band a probability falls in."""
    i = next(i for i in range(len(edges) - 1) if p < edges[i + 1] or i == len(edges) - 2)
    return f"{round(100 * edges[i])}-{round(100 * edges[i + 1])}"


def told(a: Account) -> list[cw.Told]:
    """Every figure of a match that was said before it, with the groups it is read in."""
    out: list[cw.Told] = []

    def add(group: Hashable, said: float, happened: bool) -> None:
        out.append(cw.Told(group, a.match, said, float(happened)))

    made = ways(a.content.get("chronicle"))
    for e in a.content.get("expected") or ():
        if e["happened"] is None:
            continue
        p = e["p"] / seal.WHOLE
        add(f"tramo:{e['market']}:{band(p, BANDS)}", p, e["happened"])
        add(f"liga:{a.competition}", p, e["happened"])
        if e["in_chronicle"]:
            for group in ("cronica", *made):
                add(group, p, e["happened"])
    stated = {} if a.seal is None else lines.stated(a.seal)
    for i in a.content.get("reading") or ():
        where = STATED.get((i["idea"], i["side"] or ""))
        p = None if where is None else stated.get(where[0], {}).get(where[1])
        if p is None or i["held"] is None:
            continue
        for_it = sum(1 for f in i["for"] if f["weight"])
        add(f"idea:{i['idea']}:{'con' if for_it >= REASONS else 'sin'}", p, i["held"])
    for p, started in elevens(a):
        add(f"once:{band(p, SURE)}", p, started)
    what = a.content.get("surprise")
    if what is not None and what["unexpected"] is not None:
        add("inesperado", USUAL_UNEXPECTED, what["unexpected"])
    return out


def ways(chronicle: Mapping[str, Any] | None) -> tuple[str, ...]:
    """How the chronicle that was on the page had been made, each way a group of its own; none of a match without one."""
    if chronicle is None:
        return ()
    return (f"cronica:alineacion:{'con' if chronicle['with_line_ups'] else 'sin'}", f"cronica:noticias:{'con' if chronicle['with_news'] else 'sin'}",
            f"cronica:autor:{chronicle['by']}")


def elevens(a: Account) -> list[tuple[float, bool]]:
    """Each man the page saw in the eleven, with how sure it was and whether he started; none of a side without its official one."""
    line_ups = None if a.seal is None else a.seal.get("line_ups")
    played = a.content.get("played")
    if not isinstance(line_ups, Mapping) or not isinstance(played, Mapping):
        return []
    out = []
    for side in ("home", "away"):
        seen, found = (line_ups.get(side) or {}).get("expected"), played[side]["eleven"]
        if seen and found is not None:
            missed = {int(m["id"]) for m in found["missed"]}
            out += [(p / seal.WHOLE, int(man) not in missed) for man, p in seen["eleven"]]
    return out


def _figures(g: cw.Group, until: datetime) -> dict[str, Any]:
    return {"n": g.n, "matches": g.matches, "said": round(g.said, 4), "happened": round(g.happened, 4), "error": round(g.error, 4), "z": round(g.z, 2), "until": until.isoformat()}


def _conclusion(key: str, rung: str, figures: Mapping[str, Any], names: Mapping[int, Pair]) -> dict[str, Any]:
    (es, en), (sample_es, sample_en), (next_es, next_en) = learning_say.group(key, figures, names), learning_say.sample(figures["matches"]), learning_say.follows(rung)
    return {"key": key, "rung": rung, "es": es, "en": en, "sample_es": sample_es, "sample_en": sample_en, "next_es": next_es, "next_en": next_en, "figures": dict(figures)}


def looked(accounts: Iterable[Account], *, until: datetime) -> list[cw.Group]:
    """Every group of the last four weeks that has its matches."""
    return cw.by_group([t for a in accounts if until - WINDOW <= a.kickoff < until for t in told(a)], least=LEAST)


def figures(groups: Iterable[cw.Group], names: Mapping[int, Pair]) -> list[dict[str, Any]]:
    """What was said and what happened of every group looked at, question by question: the ones that keep their word too."""
    rows = []
    for g in groups:
        name_es, name_en = learning_say.name(str(g.group), names)
        rows.append({"key": str(g.group), "name_es": name_es, "name_en": name_en, "matches": g.matches, "said": round(g.said, 4), "happened": round(g.happened, 4), "away": g.away})
    return sorted(rows, key=lambda r: (learning_say.KINDS.index(r["key"].partition(":")[0]), learning_say.place(r["key"]), r["name_es"]))


def observations(groups: Iterable[cw.Group], *, until: datetime, closed: frozenset[str], names: Mapping[int, Pair]) -> list[dict[str, Any]]:
    """The groups that are away. ``closed``: the ones that are waiting to be looked at again, or were not long ago."""
    return [_conclusion(str(g.group), "observacion", _figures(g, until), names) for g in groups if g.away and abs(g.happened - g.said) >= GAP and str(g.group) not in closed]


def again(accounts: Iterable[Account], waiting: Iterable[Open], *, until: datetime, names: Mapping[int, Pair]) -> list[dict[str, Any]]:
    """Each observation of before, looked at once more in the matches after the ones that showed it, when there are as many."""
    held, out = list(accounts), []
    for o in waiting:
        rows = [t for a in held if o.until <= a.kickoff < until for t in told(a) if t.group == o.key]
        found = cw.by_group(rows, least=max(LEAST, o.matches))
        if not found:
            continue
        g = found[0]
        same = (g.happened > g.said) == o.above and abs(g.z) >= AGAIN
        out.append(_conclusion(o.key, "se_repite" if same else "no_se_repite", _figures(g, until), names))
    return out


def of_study(s: Study) -> dict[str, Any]:
    return {"key": s.key, "rung": s.rung, "es": s.es, "en": s.en, "sample_es": s.sample_es, "sample_en": s.sample_en, "next_es": s.next_es, "next_en": s.next_en, "figures": {"on": s.on.isoformat()}}


def of_verdict(v: Mapping[str, Any]) -> dict[str, Any] | None:
    """What a test of the plan answered. One that ran without its sample answers nothing: it is counted, and is no conclusion."""
    if v["verdict"] == "insuficiente":
        return None
    which, passed = str(v["experiment"]), v["verdict"] == "exito"
    es, en = learning_say.verdict(which, str(v["title"]), passed)
    (sample_es, sample_en), (next_es, next_en) = learning_say.of_the_test(int(v["n"])), learning_say.after_verdict(passed)
    return {"key": f"prueba:{v['experiment']}:{v['id']}", "rung": "prueba", "es": es, "en": en, "sample_es": sample_es, "sample_en": sample_en, "next_es": next_es, "next_en": next_en,
            "figures": {"n": int(v["n"]), "mean": v["mean"], "low": v["low"], "high": v["high"], "verdict": v["verdict"]}}


def of_withdrawal(r: Mapping[str, Any]) -> dict[str, Any]:
    """A correction the alarm withdrew."""
    c = r["criteria"]
    es, en = learning_say.withdrawn(str(r["market"]), float(c["said"]), float(c["happened"]), bool(c.get("off")))
    (sample_es, sample_en), (next_es, next_en) = learning_say.sample(int(c["matches"])), learning_say.follows("seguimiento")
    return {"key": f"alarma:{r['id']}", "rung": "seguimiento", "es": es, "en": en, "sample_es": sample_es, "sample_en": sample_en, "next_es": next_es, "next_en": next_en,
            "figures": {k: c[k] for k in ("n", "matches", "said", "happened")}}


def of_facts(look: Mapping[str, Any] | None) -> list[dict[str, Any]]:
    """What the look at the facts of the reading answered. When its control speaks the sums are wrong, and nothing is told."""
    if look is None or not look["valid"]:
        return []
    (es, en), (sample_es, sample_en), (next_es, next_en) = learning_say.facts(look), learning_say.sample(look["matches"]), learning_say.after_facts(look, look["look"] < len(facts.LOOKS))
    return [{"key": f"hechos:{look['look']}", "rung": "prueba", "es": es, "en": en, "sample_es": sample_es, "sample_en": sample_en, "next_es": next_es, "next_en": next_en,
             "figures": {"matches": look["matches"], "look": look["look"]}}]


def of_both(look: Mapping[str, Any] | None) -> list[dict[str, Any]]:
    """What the look at both teams to score answered: a correction that passed waits for the owner's yes, and anything else is what a test answered."""
    if look is None:
        return []
    (es, en), (sample_es, sample_en), (next_es, next_en) = learning_say.both(look), learning_say.sample(look["matches"]), learning_say.after_both(look)
    return [{"key": f"ambos:{look['look']}", "rung": "su_si" if look["answer"] == "se_propone" else "prueba", "es": es, "en": en, "sample_es": sample_es, "sample_en": sample_en,
             "next_es": next_es, "next_en": next_en, "figures": {"matches": look["matches"], "look": look["look"], "answer": look["answer"]}}]


def of_tests(rows: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """What the tests that wait for a sample answered this Monday (``scripts.forward_tests``). What passed and changes something a reader could see waits for the owner's yes."""
    out = []
    for r in rows:
        if (answer := r["answer"]) is None:
            continue
        his, unknown = forward_say.TESTS[r["protocol"]].his and answer["verdict"] == "pasa", answer["verdict"] == "inconcluso"
        (es, en), (sample_es, sample_en), (next_es, next_en) = forward_say.test(r), forward_say.sample(r), forward_say.after(r)
        out.append({"key": f"adelante:{r['protocol']}:{r['looks']}", "rung": "su_si" if his else "adelante" if unknown and r["state"] == "en_marcha" else "prueba", "es": es, "en": en,
                    "sample_es": sample_es, "sample_en": sample_en, "next_es": next_es, "next_en": next_en, "figures": {"n": answer["n"], "look": r["looks"], "verdict": answer["verdict"]}})
    return out


def of_risks(look: Mapping[str, Any] | None) -> list[dict[str, Any]]:
    """What the look of a month at the risks of a pick answered (``fbi.research.pick_risks``). When its control speaks the sums are wrong, and nothing is told."""
    if look is None or not look["valid"]:
        return []
    last = look["look"] == look["of"]
    month = None if last else learning_say.MONTHS[pick_risks.MONTHS[look["look"]][1] - 1]
    (es, en), (sample_es, sample_en), (next_es, next_en) = forward_say.risks(look), forward_say.risks_sample(look), forward_say.after_risks(look, month)
    return [{"key": f"riesgos:{look['look']}", "rung": "prueba" if last else "adelante", "es": es, "en": en, "sample_es": sample_es, "sample_en": sample_en, "next_es": next_es, "next_en": next_en,
             "figures": {"selections": look["selections"], "matches": look["matches"], "look": look["look"]}}]


def of_lab(look: Mapping[str, Any] | None, earlier: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """What the questions of the parlay laboratory answered since they were last asked (``scripts.lab_answers``), in one conclusion."""
    if look is None:
        return []
    before = {str(q["key"]) for r in earlier if r.get("lab") for q in r["lab"]["questions"] if q["state"] in lab.ANSWERED}
    new = [q for q in look["questions"] if q["state"] in lab.ANSWERED and q["key"] not in before]
    if not new:
        return []
    left = sum(1 for q in look["questions"] if q["state"] not in lab.CLOSED)
    (es, en), (sample_es, sample_en), (next_es, next_en) = lab_say.answered(new, len(look["questions"])), lab_say.sample(new), lab_say.after(left)
    return [{"key": f"laboratorio:{look['until']}", "rung": "prueba", "es": es, "en": en, "sample_es": sample_es, "sample_en": sample_en, "next_es": next_es, "next_en": next_en,
             "figures": {"answered": [str(q["key"]) for q in new], "open": left}}]


@dataclass(frozen=True, slots=True)
class Given:
    """Everything a report is made of."""

    week: date
    """The Monday."""
    until: datetime
    accounts: Sequence[Account]
    names: Mapping[int, Pair]
    """How each competition is called, in Spanish and in English."""
    studies: Sequence[Study] = ()
    verdicts: Sequence[Mapping[str, Any]] = ()
    withdrawals: Sequence[Mapping[str, Any]] = ()
    earlier: Sequence[Mapping[str, Any]] = ()
    """The reports of before, the oldest first."""
    counts: Mapping[str, Any] = field(default_factory=dict)
    """The hypotheses by where they stand and what waits for his yes."""
    tests: Sequence[Mapping[str, Any]] = ()
    """Where each test that waits for a sample stands this Monday."""
    risks: Mapping[str, Any] | None = None
    """The look at the risks of a pick, in the first report of a month."""
    lab: Mapping[str, Any] | None = None
    """Where the questions of the parlay laboratory stand."""

    @property
    def since(self) -> datetime:
        return self.until - timedelta(days=7)


LOOKED_AGAIN: Final = ("se_repite", "no_se_repite")
"""The rungs an observation of the accounts ends on."""


def _of_the_accounts(c: Mapping[str, Any]) -> bool:
    """Whether a conclusion is an observation of the weekly accounts, that has a day it was looked up to. A study may stand on one of the same rungs, and it is told once like any other
    (IA-704): the second report of one that «se repite» asked it for that day."""
    return "until" in c["figures"]


def standing(earlier: Iterable[Mapping[str, Any]], until: datetime) -> tuple[list[Open], frozenset[str]]:
    """The observations nobody has looked at again, and every group that cannot be observed anew: those, and the ones closed in the last four weeks."""
    waiting: dict[str, Open] = {}
    closed: dict[str, datetime] = {}
    for report in earlier:
        for c in filter(_of_the_accounts, (*report["conclusions"], *report["held_back"])):
            f = c["figures"]
            if c["rung"] == "observacion":
                waiting[c["key"]] = Open(c["key"], datetime.fromisoformat(f["until"]), int(f["matches"]), f["happened"] > f["said"])
            elif c["rung"] in LOOKED_AGAIN:
                waiting.pop(c["key"], None)
                closed[c["key"]] = datetime.fromisoformat(f["until"])
    return list(waiting.values()), frozenset(waiting) | {k for k, at in closed.items() if at > until - WINDOW}


def not_expected(week: Iterable[Account]) -> list[dict[str, Any]]:
    """The matches of the week in which something the page had hardly seen happened, that one first which it saw least: what it was, how the match ended, and which of the eight questions
    were answered with a yes."""
    out = [{"match": a.match, "least": dict(what["least"]), "goals": {side: a.content["happened"]["result"][side] for side in ("home", "away")},
            "yes": [q["key"] for q in what["questions"] if q["answer"] == "si"]} for a in week if (what := surprise.again(a.content)) is not None and what["unexpected"]]
    return sorted(out, key=lambda m: (m["least"]["p"], m["match"]))


def own_tests(g: Given, look: Mapping[str, Any] | None, scored: Mapping[str, Any] | None) -> list[dict[str, Any]]:
    """The two tests made of the accounts, as the others are listed: how many looks they have had, and how many matches there are for the next one."""
    done, (looks, closed) = facts.looked(g.earlier)[0] + (look is not None), both.looked([*g.earlier, {"both": scored}])
    out = []
    for protocol, taken, over, asked, have in ((facts.PROTOCOL, done, done >= len(facts.LOOKS), facts.LOOKS, facts.matches), (both.PROTOCOL, looks, closed, both.LOOKS, both.matches)):
        out.append({"protocol": protocol, "looks": taken, "state": "contestada" if over else "en_marcha", "have": asked[max(0, taken - 1)] if over else have(g.accounts),
                    "asked": asked[max(0, taken - 1) if over else taken], "days": None, "asked_days": None, "answer": None})
    return out


def report(g: Given) -> dict[str, Any]:
    """The report of a Monday, whole."""
    waiting, closed = standing(g.earlier, g.until)
    told_before = {(c["key"], c["rung"]) for r in g.earlier for c in r["conclusions"]}
    look, scored, groups = facts.look(g.accounts, g.earlier), both.look(g.accounts, g.earlier), looked(g.accounts, until=g.until)
    everything = [*(g.earlier[-1]["held_back"] if g.earlier else ()), *(of_study(s) for s in g.studies), *(c for v in g.verdicts if (c := of_verdict(v)) is not None), *(of_withdrawal(r) for r in g.withdrawals), *of_facts(look), *of_both(scored),
                  *of_tests(g.tests), *of_risks(g.risks), *of_lab(g.lab, g.earlier),
                  *again(g.accounts, waiting, until=g.until, names=g.names), *observations(groups, until=g.until, closed=closed, names=g.names)]
    once = {(c["key"], c["rung"]): c for c in reversed(everything)}
    new = [c for k, c in once.items() if (c["rung"] in (*LOOKED_AGAIN, "observacion") and _of_the_accounts(c)) or k not in told_before]
    new.sort(key=lambda c: (ORDER.index(c["rung"]), -abs(float(c["figures"].get("z", 0.0))), c["key"]))
    rest = [c for c in new[MOST:] if c["rung"] != "observacion"]
    week = [a for a in g.accounts if g.since <= a.kickoff < g.until]
    blocks = [what for a in week if (what := surprise.again(a.content)) is not None and what["unexpected"] is not None]
    seen_again = {c["key"] for c in new if c["rung"] in LOOKED_AGAIN}
    return {"week": g.week.isoformat(), "accounts": {"matches": len(week), "with_figures": len(blocks), "unexpected": sum(1 for b in blocks if b["unexpected"]), "usual": round(USUAL_UNEXPECTED, 4)},
            "conclusions": new[:MOST], "held_back": rest, "waiting": sorted(o.key for o in waiting if o.key not in seen_again), "questions": surprise.count(blocks), "not_expected": not_expected(week), "figures": figures(groups, g.names),
            "tests_without_sample": sum(1 for v in g.verdicts if v["verdict"] == "insuficiente" and v["at"] >= g.since), "counts": dict(g.counts), "facts": look, "both": scored,
            "tests": [*(dict(t) for t in g.tests), *own_tests(g, look, scored)], "risks": None if g.risks is None else dict(g.risks), **({} if g.lab is None else {"lab": dict(g.lab)})}


__all__ = ["LEAST", "LOOKED_AGAIN", "MOST", "ORDER", "VERSION", "WINDOW", "Account", "Given", "Open", "again", "band", "figures", "looked", "not_expected", "observations", "of_both", "of_facts", "of_lab", "of_risks", "of_study", "of_tests", "of_verdict", "of_withdrawal", "own_tests", "report", "standing", "told"]
