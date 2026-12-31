"""An invented league for the memory of the clubs (IA-673): ten clubs that nobody plays for, two seasons of a double round, every number made by a rule and none by chance.

Costa Verde (11) allows little and makes much; Cabo Sereno (99) is the other way round; the others are alike. Costa Verde has the same coach in both seasons; Puerto Azul (22) changed
it in the middle of this one; Bahía Norte (33) keeps its coach and plays with other men."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from fbi.stats import club_history as history

CLUBS = {11: "Costa Verde", 22: "Puerto Azul", 33: "Bahía Norte", 44: "Villa Marejada", 55: "Faro Viejo", 66: "Dunas Blancas", 77: "Isla Mayor", 88: "Muelle Real", 99: "Cabo Sereno",
         110: "Ribera Alta"}
MAKES = {11: 2.3, 99: 0.8}
"""What their chances are worth a match, before the rival; 1.4 the others."""
ALLOWS = {11: 0.7, 99: 2.2}
SEASON = 2026
OPENING = datetime(2026, 8, 1, 20, tzinfo=UTC).timestamp() / 86400
YEAR = 365.0
STAR = 1101
"""A regular of Costa Verde who misses a match in four."""


def rounds(clubs: list[int]) -> list[list[tuple[int, int]]]:
    """Everybody against everybody, home and away."""
    ring, first = list(clubs), []
    for n in range(len(ring) - 1):
        pairs = [(ring[i], ring[-1 - i]) for i in range(len(ring) // 2)]
        first.append([(b, a) if n % 2 else (a, b) for a, b in pairs])
        ring = [ring[0], ring[-1], *ring[1:-1]]
    return [*first, *([(b, a) for a, b in r] for r in first)]


def turn(*xs: int) -> float:
    """A number from -0.5 to 0.5 that is always the same for the same match, and that goes round so that it adds up to nothing."""
    k = 0
    for x in xs:
        k = (k * 31 + x * 17 + 7) % 101
    return k / 100 - 0.5


def eleven(club: int, played: int, *, new: bool) -> frozenset[int]:
    """The same ten men and one more; the first of them misses the matches of four in four."""
    men = [club * 100 + 50 * new + i for i in range(1, 13)]
    return frozenset(men[1:12] if played % 4 == 3 else men[:11])


def coach(club: int, season: int, played: int) -> int:
    return club * 10 + 1 if club != 22 or (season == SEASON and played >= 9) else 220


def league(season: int, played: int = 18) -> list[history.Played]:
    """The first ``played`` rounds of a season."""
    out = []
    day = OPENING - YEAR * (SEASON - season)
    for n, matches in enumerate(rounds(list(CLUBS))[:played]):
        for h, a in matches:
            wave = turn(h, a, n), turn(a, h, n + 50)
            made = [round(max(0.05, (MAKES.get(x, 1.4) + ALLOWS.get(y, 1.4)) / 2 + 0.9 * w + (0.15 if x == h else -0.15)), 2) for x, y, w in ((h, a, wave[0]), (a, h, wave[1]))]
            luck = turn(n, h, a + 3), turn(n, a, h + 9)
            lost = [1.4 if s == 11 and STAR not in eleven(s, n, new=False) else 0.0 for s in (h, a)]
            goals = max(0, round(made[0] - lost[0] + 2.6 * luck[0])), max(0, round(made[1] - lost[1] + 2.6 * luck[1]))
            first = None if sum(goals) == 0 else "home" if goals[0] and (not goals[1] or wave[0] >= 0) else "away"
            out.append(history.Played(
                match=season * 1000 + n * 10 + matches.index((h, a)), day=day + 7 * n - (3.6 if n % 3 == 2 else 0.0), clubs=(h, a), goals=goals, half=(goals[0] // 2, goals[1] // 2),
                corners=(float(5 + round(4 * wave[0])), float(5 + round(4 * wave[1]))), cards=(float(2 + round(2 * wave[1])), float(2 + round(2 * wave[0]))), chances=(made[0], made[1]),
                first=first, reds=(int(wave[0] > 0.46), int(wave[1] > 0.46)), coaches=(coach(h, season, n), coach(a, season, n)),  # type: ignore[arg-type]
                starters=(eleven(h, n, new=h == 33 and season == SEASON), eleven(a, n, new=a == 33 and season == SEASON))))
    return out


def days(*seasons: list[history.Played]) -> dict[int, list[float]]:
    return history.days_of((m.clubs[0], m.clubs[1], m.day) for ms in seasons for m in ms)


def said(matches: list[history.Played]) -> dict[int, dict[str, dict[str, float]]]:
    """What the page stated of each one: the home side a little likelier, Costa Verde the clear favourite and Cabo Sereno nobody's."""
    out: dict[int, dict[str, dict[str, float]]] = {}
    for m in matches:
        strength = {11: 0.25, 99: -0.2}
        home = 0.43 + strength.get(m.clubs[0], 0.0) - strength.get(m.clubs[1], 0.0)
        home = min(0.74, max(0.12, home))
        draw = 0.18 if abs(home - 0.43) > 0.1 else 0.27
        over = 0.55 + turn(m.match) / 10
        out[m.match] = {"1X2": {"Home": round(home, 4), "Draw": draw, "Away": round(1 - home - draw, 4)}, "OU": {"Over": round(over, 4), "Under": round(1 - over, 4)},
                        "BTTS": {"Yes": 0.52, "No": 0.48}}
    return out


def kept(content: dict[str, Any], names: dict[int, str] | None = None) -> dict[str, Any]:
    """A sheet as the pass keeps it: with the names of the coach and of the men, and the season before."""
    if content["tecnico"] is not None:
        content["tecnico"]["name"] = (names or {}).get(content["tecnico"]["id"], "Olmo Rivas")
    for man in content["ausencias"]["men"]:
        man["name"] = "Iván Ferro"
    content["before"]["season"] = SEASON - 1
    return content


__all__ = ["CLUBS", "OPENING", "SEASON", "STAR", "days", "kept", "league", "said"]
