"""The account of a match (IA-672, ``account-v5`` since IA-721): what was expected and what happened, once it is over. Pure.

WHY. The owner's 11.1 (31-dic-2026): «Quiero que cada encuentro permita comparar lo esperado con lo observado.» What a match left was spread over a dozen tables, twenty-six hours
late, and judged the method of picks he had replaced. This is one sheet a match, made of the seal of before (``seal``) and of what was written down of it:

    happened    the score, the figures of both sides, the story of the scoreboard, everything with a minute, what each man did (``happened``)
    expected    each thing the page tells by its name - the result, the goals, the corners, the cards -, what it gave it, what the houses did, and whether it happened (``lines``)
    lines       every selection of the seal with a letter: how it was settled; and of each market how many of the likelier sides happened beside how many were to be expected
    reading     each idea of the reading and each fact behind it, in every match that had one (``ideas``)
    picks       each pick given and how it ended
    chronicle   who wrote it, how long before, with how much news, with the line-ups or without them, what the checks refused of it; and what it had said of who plays before the
                official line-ups were in, with what became of each man
    played      the eleven expected against the official one, each absence with what became of the man, the regulars missing unannounced, each change with its minute and score (``played``)
    surprise    whether it was unexpected, the eight questions, and apart the hypotheses with their frequencies (``surprise``)

It comes at two moments and says which: ``provisional`` about an hour after the end, ``firme`` the next day, when everything has been read again. What the provider says of the match
later than that makes a third, ``corregida``. Each is a row of its own, and ``changes`` says what is not as it was in the one before.

No figure of before is worked out again here: they are the ones of the seal. And no word is written here: it keeps facts and codes, and ``say`` tells them.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Final, Literal

from fbi.api.services.aftermath import ideas, lines, played, seal, surprise

VERSION: Final = "account-v5"
"""``v1`` took a man the provider files under two numbers for two men, and answered of a rival with more chances than goals that it had made the most of few (31-dic-2026). ``v2``
counted how the chronicle did with who plays on what the page said once the official line-ups were in, and nobody can be wrong there (IA-718, ``played``)."""
Stage = Literal["provisional", "firme", "corregida"]
PROVISIONAL: Final = "provisional"
FIRM: Final = "firme"
CORRECTED: Final = "corregida"
FIRM_BY: Final = timedelta(hours=28)
"""The firm account is made this long after the kick-off at the latest, whatever has been read again."""
NO_SEAL: Final = "sin_sello"
MOST_CHANGES: Final = 60


@dataclass(frozen=True, slots=True)
class Pick:
    id: int
    status: str
    profit: float
    clv: float | None


@dataclass(frozen=True, slots=True)
class Finished:
    """What there is to know of a match when it is over, as it was read."""

    kickoff_at: datetime
    happened: Mapping[str, Any]
    outcome: Mapping[str, Any]
    """The numbers every market is settled on (``market.fixture_outcomes``)."""
    after: played.After
    readings: Sequence[Mapping[str, Any]] = ()
    """The readings the seal names, with their ideas."""
    results: Mapping[int, Pick] = field(default_factory=dict)
    attempts: Mapping[str, int] = field(default_factory=dict)
    """How many chronicles were written of the match before it, how many the checks refused, and how many sentences."""
    said: Sequence[Mapping[str, Any]] = ()
    """Who the chronicle had out, in doubt or back before the official line-ups were in (``played.said_of_men``)."""


def _made(content: Mapping[str, Any], kickoff: datetime, attempts: Mapping[str, int]) -> dict[str, Any] | None:
    """How the chronicle that was on the page had been made."""
    told = content.get("chronicle")
    if not isinstance(told, Mapping) or seal.is_empty(told):
        return None
    written = datetime.fromisoformat(told["written_at"])
    official = [(content["line_ups"].get(side) or {}).get("official") for side in ("home", "away")] if not seal.is_empty(content["line_ups"]) else [None, None]
    came_in = [datetime.fromisoformat(o["seen_at"]) for o in official if o and o["seen_at"]]
    return {"by": "modelo" if told["level"] == "full" else "codigo", "version": told["version"], "written_at": told["written_at"],
            "hours_before": round((kickoff - written).total_seconds() / 3600, 1), "sentences": told["sentences"], "with_news": told["with_news"], "outlets": told["outlets"],
            "with_line_ups": len(came_in) == 2 and written >= max(came_in), "written": int(attempts.get("written", 0)), "refused": int(attempts.get("refused", 0)),
            "sentences_refused": int(attempts.get("sentences", 0))}


def _kept_its_word(expected: Iterable[Mapping[str, Any]], told: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Of what the chronicle announced, how much happened; of the men it had out or back before the official line-ups as certain, of how many it was so. Each as [so many, of so many
    that can be told], and ``told`` has them one by one, with the ones it left in the mouth of their outlet."""
    announced = [e["happened"] for e in expected if e["in_chronicle"] and e["happened"] is not None]
    men = [t["held"] for t in told if t["firm"] and t["held"] is not None]
    return {"announced": [sum(announced), len(announced)], "men": [sum(men), len(men)], "told": list(told)}


def _picks(content: Mapping[str, Any], results: Mapping[int, Pick]) -> list[dict[str, Any]]:
    rows = content.get("picks")
    if not isinstance(rows, list):
        return []
    out = []
    for p in rows:
        r = results.get(int(p["id"]))
        out.append({k: p[k] for k in ("id", "idea", "market", "selection", "line", "p", "odds", "state", "stands", "with_lineups")}
                   | {"result": None if r is None else r.status, "profit": None if r is None else r.profit, "clv": None if r is None else r.clv})
    return out


def account(content: Mapping[str, Any] | None, f: Finished) -> dict[str, Any]:
    """The whole sheet. ``content``: what the seal kept; None when the match had none, and then there is only what happened."""
    if content is None:
        return {"seal": NO_SEAL, "happened": f.happened, "expected": [], "lines": None, "reading": None, "picks": [], "chronicle": None,
                "played": played.played({}, f.after, f.happened["events"]), "surprise": None}
    people = played.played(content, f.after, f.happened["events"])
    expected = lines.told(content, f.outcome)
    graded = lines.grades(content, f.outcome)
    squads = [f.after.squad(side) for side in ("home", "away")]
    m = ideas.match_of(f.happened, on_the_pitch={x for s in squads if s.known for x in s.every(s.eleven | s.on)}, started={x for s in squads if s.known for x in s.every(s.eleven)})
    read = ideas.ideas(f.readings, m) if m is not None and f.readings else None
    made = _made(content, f.kickoff_at, f.attempts)
    return {
        "seal": seal.VERSION, "happened": f.happened, "expected": expected, "lines": None if not graded else {**lines.tally(content, graded), "graded": graded},
        "reading": read, "picks": _picks(content, f.results), "chronicle": None if made is None else {**made, **_kept_its_word(expected, played.told(f.said, f.after))}, "played": people,
        "surprise": surprise.surprise(surprise.Match(content, f.outcome, f.happened, people, None if read is None else ideas.signals(read)))}


# ── what is not as it was ─────────────────────────────────────────────────────────────────────────

PASSES: Final = frozenset({"passes", "passes_ok"})
"""The provider counts them again for days: one more of four hundred is no change of a match."""
SINCE_V5: Final = ("off_target", "blocked", "in_box")
"""The figures no account before ``account-v5`` has."""


def _flat(block: Mapping[str, Any]) -> dict[str, Any]:
    """The facts of an account that a later reading of the match may change, one a path."""
    h, out = block["happened"], {}
    result = h["result"] or {}
    for k in ("home", "away", "decided_by"):
        out[f"result.{k}"] = result.get(k)
    for k in ("home", "away"):
        out[f"result.half_time.{k}"] = (result.get("half_time") or {}).get(k)
    for s in h["stats"]:
        if s["key"] not in PASSES:
            out[f"stats.{s['key']}.home"], out[f"stats.{s['key']}.away"] = s["home"], s["away"]
    for kind in sorted({e["kind"] for e in h["events"] or ()}):
        out[f"events.{kind}"] = sum(1 for e in h["events"] if e["kind"] == kind)
    for e in block["expected"]:
        out[f"expected.{e['market']}"] = e["happened"]
    if block["lines"] is not None:
        out["lines.told"], out["lines.happened"] = block["lines"]["told"], block["lines"]["happened"]
    if block["surprise"] is not None:
        out["surprise.unexpected"] = block["surprise"]["unexpected"]
    for p in block["picks"]:
        out[f"picks.{p['id']}"] = p["result"]
    return out


def changes(before: Mapping[str, Any] | None, now: Mapping[str, Any]) -> list[dict[str, Any]]:
    """What this account says and the one before did not, or said otherwise. What was not known and is known now is a change too: ``was`` is null."""
    if before is None:
        return []
    a, b = _flat(before), _flat(now)
    never = {f"stats.{k}.{side}" for k in SINCE_V5 for side in ("home", "away")} - a.keys()  # the account before was made when nobody kept it: that it is known now is not news of the match
    return [{"what": k, "was": a.get(k), "now": b.get(k)} for k in sorted((a.keys() | b.keys()) - never) if a.get(k) != b.get(k)][:MOST_CHANGES]


__all__ = ["CORRECTED", "FIRM", "FIRM_BY", "NO_SEAL", "PROVISIONAL", "VERSION", "Finished", "Pick", "Stage", "account", "changes"]
