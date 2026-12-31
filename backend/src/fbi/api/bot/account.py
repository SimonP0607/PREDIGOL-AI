"""👤 Mi cuenta (UX-605): how the account is and where it is open. Nothing is changed here: each thing is done in the profile, and the bot opens the right screen."""

from __future__ import annotations

from typing import Any

from fbi.api.bot.turn import Turn, account, does, points, steps, who
from fbi.auth import store
from fbi.auth.account_mail import device_family
from fbi.auth.settings import session_settings
from fbi.customer.bot_say import e
from fbi.messaging import preferences, templates

SECURITY = "/profile#security"
SHOWN = 6


def _open_in(turn: Turn, user_id: int) -> list[dict[str, Any]]:
    cfg = session_settings()
    return [s for s in store.list_sessions(turn.conn, user_id, idle_hours=cfg.idle_hours, admin_idle_hours=cfg.admin_idle_hours) if s["stage"] == "full"]


@does("ac", door="account")
def _account(turn: Turn, _: str) -> None:
    r = who(turn)
    if r is None:
        return
    row = turn.conn.execute("SELECT totp_enabled_at IS NOT NULL FROM auth.users WHERE id = %s", (r.user_id,)).fetchone()
    places = len(_open_in(turn, r.user_id))
    bounced = preferences.read(turn.conn, r.user_id).email_status != "ok"
    lines = [turn.said("ac_mail_bad" if bounced else "ac_mail", mail=account(r)), turn.said("ac_two_on" if row and row[0] else "ac_two_off"),
             turn.said("ac_open_1" if places == 1 else "ac_open", n=places)] if places else [
             turn.said("ac_mail_bad" if bounced else "ac_mail", mail=account(r)), turn.said("ac_two_on" if row and row[0] else "ac_two_off")]
    turn.say(f"{turn.bold('ac_title')}\n{points(lines)}\n\n{turn.said('ac_here')}",
             [turn.key("k_ac_in", "k:signin:start"), turn.key("k_ac_devices", "ac.d")],
             [turn.key("k_ac_password", "f:faq:change_password"), turn.key("k_ac_mail", "f:faq:change_email")],
             [turn.key("k_ac_who", "ac.w")], [turn.key("k_ac_more", "ac.m")], [turn.back])


@does("ac.m")
def _more(turn: Turn, _: str) -> None:
    turn.say(turn.said("ac_more"), [turn.key("k_ac_two", "f:faq:two_steps"), turn.key("k_ac_alias", "f:faq:alias")],
             [turn.key("k_ac_install", "ac.i"), turn.key("k_ac_region", "f:faq:language_zone")],
             [turn.key("k_ac_data", "f:faq:my_data"), turn.key("k_ac_delete", "f:faq:delete_account")], [turn.key("k_d_account", "ac"), turn.back])


@does("ac.d", door="account")
def _devices(turn: Turn, _: str) -> None:
    r = who(turn)
    if r is None:
        return
    found = _open_in(turn, r.user_id)
    if not found:
        turn.say(turn.said("ac_none"), [turn.key("k_ac_check", page=SECURITY)], [turn.key("k_d_account", "ac"), turn.back])
        return

    def name(s: dict[str, Any]) -> str:
        browser, system = device_family(s["user_agent"])
        words = (templates.BROWSERS.get(browser, templates.BROWSERS["other"])[turn.locale], templates.SYSTEMS.get(system, templates.SYSTEMS["other"])[turn.locale])
        return turn.t["ac_device"].format(browser=words[0], system=words[1])

    def line(s: dict[str, Any]) -> str:
        said = f"{name(s)}, {turn.when(s['last_seen_at'])}"
        return e(f"{said[:1].upper()}{said[1:]}")

    lines = [line(s) for s in found[:SHOWN]]
    if len(found) > SHOWN:
        lines.append(turn.said("ac_others", n=len(found) - SHOWN))
    turn.say(f"{turn.bold('ac_open_title')}\n{points(lines)}\n\n{turn.said('ac_not_yours')}", [turn.key("k_ac_check", page=SECURITY, main=True)],
             [turn.key("k_ac_who", "ac.w")], [turn.back])


@does("ac.w", door="account")
def somebody_else(turn: Turn, _: str) -> None:
    """Somebody may be in their account: what to do now, and in what order."""
    turn.say(f"{turn.bold('ac_who')}\n{steps(turn, 'ac_who_1', 'ac_who_2', 'ac_who_3')}", [turn.key("k_ac_change", page=SECURITY, main=True)],
             [turn.key("k_ac_devices", "ac.d")] if turn.reader else [turn.key("k_ac_in", "k:signin:start")], [turn.key("k_tell_person", "w")])


@does("ac.i", door="account")
def _install(turn: Turn, phone: str) -> None:
    """How PrediGol is put on the home screen, for the phone they have."""
    if phone not in ("iphone", "android", "computer"):
        turn.say(turn.said("ac_which"), [turn.key("k_iphone", "ac.i:iphone"), turn.key("k_android", "ac.i:android")], [turn.key("k_computer", "ac.i:computer")])
        return
    names = {"iphone": ("in_iphone_1", "in_iphone_2", "in_iphone_3"), "android": ("in_android_1", "in_android_2", "in_android_3"), "computer": ("in_computer_1", "in_computer_2")}[phone]
    turn.say(f"{turn.bold('ac_install')}\n{steps(turn, *names)}", [turn.key("k_open", page="/home")], [turn.key("k_nt_on", f"n.a:{phone}"), turn.back])
