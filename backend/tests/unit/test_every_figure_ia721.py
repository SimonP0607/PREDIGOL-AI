"""IA-721, asked by the owner in his eighth axis: «saber todas sus estadísticas… todas esas estadísticas que nos brinda el proveedor, todo eso hay que analizarlo siempre». The account kept ten
of the fifteen figures of a side, and of each man what he did with the ball at the other end and nothing else."""

from __future__ import annotations

import copy
from typing import Any

from fbi.api.services.aftermath import account, changed, happened
from fbi.knowledge.layers import TEAM_STAT_KEYS

from .account_matches import TEAMS, content, the_account
from .test_match_account_contract_ia672 import served


def test_every_figure_of_a_side_is_in_its_account() -> None:
    """Two are left out: the shots from outside the box are the ones that were not from inside, and the goals a keeper prevented are the provider's own estimate."""
    assert set(TEAM_STAT_KEYS.values()) - set(happened.STATS) == {"out_box", "prevented"}
    told = {f["key"]: (f["home"], f["away"]) for f in the_account()["happened"]["stats"]}
    assert tuple(told) == happened.STATS and (told["in_box"], told["blocked"], told["passes"], told["passes_ok"]) == ((5, 11), (2, 5), (312, 538), (236, 471))
    assert told["shots"] == tuple(a + b + c for a, b, c in zip(told["on_target"], told["off_target"], told["blocked"], strict=True)), "on target, off it and blocked are all the shots"


def test_what_each_man_did_without_the_ball_at_his_feet_is_told_too() -> None:
    men = {m.player.name: m for m in served(the_account(), "provisional", sealed=content()).happened.home_men.items}
    bruno = men["Bruno Oca"]
    assert (bruno.passes, bruno.key_passes, bruno.tackles, bruno.duels, bruno.duels_won) == (31, 2, 4, 9, 5)
    assert "dribbles" not in bruno.model_dump() and "tackles" not in men["Teo Rial"].model_dump(), "what nobody says of a man is not there, and it is never a nought"


def moved(now: dict[str, Any], **stats: tuple[float, float] | None) -> dict[str, Any]:
    """The same account with other figures; None takes the figure out of it."""
    out = copy.deepcopy(now)
    out["happened"]["stats"] = [{**f, **({} if f["key"] not in stats else dict(zip(("home", "away"), stats[f["key"]] or (), strict=False)))} for f in out["happened"]["stats"]
                                if stats.get(f["key"], ()) is not None]
    return out


def test_one_pass_more_is_no_change_of_a_match() -> None:
    now = the_account()
    assert account.changes(moved(now, passes=(311, 538), passes_ok=(236, 470)), now) == [], "the provider counts them again for days"
    assert [c["what"] for c in account.changes(moved(now, passes=(311, 538), blocked=(1, 5)), now)] == ["stats.blocked.home"]
    assert changed.told(account.changes(moved(now, blocked=(1, 5)), now), now, TEAMS, {})[0][0] == "Tiros bloqueados: 2-5; en la cuenta anterior, 1-5."


def test_a_figure_the_account_before_did_not_keep_is_not_news_of_the_match() -> None:
    now = the_account()
    assert account.changes(moved(now, off_target=None, blocked=None, in_box=None), now) == [], "it was made when nobody kept them (until account-v4)"
    assert [c["what"] for c in account.changes(moved(now, xg=None), now)] == ["stats.xg.away", "stats.xg.home"], "one that came later is"
