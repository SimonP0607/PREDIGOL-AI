"""THE LAST MATCHES AS THEY ENDED (IA-529, the owner's third axis): what a side's form, its record at a ground and its runs are when a
match decided in extra time counts for the side that won it.

A packet reads every past match by its 90 minutes, and so do its models: the markets are settled there (``fbi.ai.packet.PAST_SQL``,
``fbi.ai.context.form``, ``fbi.intel.dossier.MATCHES_SQL``). A reader does not: a cup tie won 2-1 after extra time was told to him as «un
empate 1-1», one draw more in the form and one win less in the run. In the seven days from 23-dic-2026, 16 of 214 matches have such a
result among the last five of one of their sides.

So the packet keeps its figures as they are, and beside them the ones a reader is told, only of a side with a match that extra time
changed (``block``): the form (``form``), the record at the ground it plays on today (``venue``) and the runs (``streaks``). A block ONLY CODE
READS (``fbi.ai.views.CODE_BLOCKS``): no model is given it, and what the models are given is what it was. The structured reading, the match
centre's form and the chronicle read their figures from here (``form_of``, ``venue_of``, ``streaks_of``), which give the packet's own when the
block says nothing of a side; a packet with no such block reads as before.

A match decided on penalties is a draw in every one of these figures, as in the competitions' own statistics: the shoot-out says who goes
through, not who won the match. Who won it is told with the result itself (``fbi.api.services.story.result_facts``)."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Final

from fbi.ai import context as ctx

VERSION: Final = "as-ended-v1"
SIDES: Final = ("home", "away")


@dataclass(frozen=True, slots=True)
class Played:
    """One past match of a side: its goals after 90 minutes and when it ended."""

    kickoff_at: datetime
    home_team_id: int
    away_team_id: int
    reg_home: int
    reg_away: int
    final_home: int
    final_away: int

    @property
    def changed(self) -> bool:
        return (self.reg_home, self.reg_away) != (self.final_home, self.final_away)


def played(rows: Sequence[Mapping[str, Any]]) -> list[Played]:
    """The rows of ``fbi.ai.packet.PAST_SQL``, in their order. A match with no final score on record ended as its 90 minutes did."""
    out = []
    for r in rows:
        reg = int(r["reg_goals_home"]), int(r["reg_goals_away"])
        final = (int(r["goals_home"]), int(r["goals_away"])) if r.get("goals_home") is not None and r.get("goals_away") is not None else reg
        out.append(Played(r["kickoff_at"], int(r["home_team_id"]), int(r["away_team_id"]), *reg, *final))
    return out


def _letters(team: int, matches: Sequence[Played], *, final: bool) -> str:
    """W, D or L of each match for the side, in the order given."""
    out = []
    for m in matches:
        h, a = (m.final_home, m.final_away) if final else (m.reg_home, m.reg_away)
        f, g = (h, a) if m.home_team_id == team else (a, h)
        out.append("W" if f > g else "D" if f == g else "L")
    return "".join(out)


def _run(letters: str, stays: Callable[[str], bool]) -> int:
    n = 0
    for x in letters:
        if not stays(x):
            break
        n += 1
    return n


def of_side(team: int, side: str, matches: Sequence[Played], *, form_n: int, dossier: Mapping[str, Any]) -> dict[str, Any] | None:
    """What a side's figures are with its last matches (``matches``, newest first) as they ended, or None when extra time changed none of
    them. The record at the ground and the runs are the dossier's, so they are only given when the dossier counts these very matches: the
    same results after 90 minutes, one by one. Pure."""
    if not any(m.changed for m in matches):
        return None
    out: dict[str, Any] = {}
    last = matches[:form_n]
    if any(m.changed for m in last):
        out["form"] = ctx.form(team, [ctx.PastMatch(m.kickoff_at, m.home_team_id, m.away_team_id, m.final_home, m.final_away) for m in last])
    letters = _letters(team, matches, final=True)
    if dossier.get("results") == _letters(team, matches, final=False) != letters:
        here = [x for x, m in zip(letters, matches, strict=True) if (m.home_team_id == team) == (side == "home")]
        out["venue"] = {"n": len(here), "wins": here.count("W"), "draws": here.count("D"), "losses": here.count("L")}
        out["streaks"] = {"unbeaten": _run(letters, lambda x: x != "L"), "winless": _run(letters, lambda x: x != "W")}
    return out or None


def block(teams: Mapping[str, int], past: Mapping[str, Sequence[Played]], *, form_n: int, dossier: Mapping[str, Any]) -> dict[str, Any] | None:
    """The packet's ``as_ended`` block, or None when extra time changed no match of either side. ``dossier``: the packet's own block."""
    of = dossier.get("teams")
    known: Mapping[str, Any] = of if isinstance(of, Mapping) else {}
    found = {}
    for side in SIDES:
        theirs = known.get(side)
        told = of_side(teams[side], side, past.get(side) or (), form_n=form_n, dossier=theirs if isinstance(theirs, Mapping) else {})
        if told is not None:
            found[side] = told
    return {"version": VERSION, **found} if found else None


# ── what a reader is told ─────────────────────────────────────────────────────────────────────────────────────────────

def _obj(x: Any) -> Mapping[str, Any]:
    return x if isinstance(x, Mapping) else {}


def _told(content: Mapping[str, Any], side: str, name: str) -> Mapping[str, Any]:
    return _obj(_obj(_obj(content.get("as_ended")).get(side)).get(name))


def form_of(content: Mapping[str, Any], side: str) -> Mapping[str, Any]:
    """A side's form as its matches ended; the packet's own when extra time changed none of them."""
    return _told(content, side, "form") or _obj(_obj(content.get("form")).get(side))


def venue_of(content: Mapping[str, Any], side: str) -> Mapping[str, Any]:
    """A side's record at the ground it plays on today (the home side's at home, the away side's away), as its matches ended."""
    return _told(content, side, "venue") or _obj(_obj(_obj(_obj(content.get("dossier")).get("teams")).get(side)).get(side))


def streaks_of(content: Mapping[str, Any], side: str) -> Mapping[str, Any]:
    """A side's runs without defeat and without a win, as its matches ended."""
    return _told(content, side, "streaks") or _obj(_obj(_obj(_obj(content.get("dossier")).get("teams")).get(side)).get("streaks"))
