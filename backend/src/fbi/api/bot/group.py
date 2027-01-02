"""PrediGol's group, seen from the private chat (UX-538, UX-564): the way in for who may be in it, and for the owner how it is made, what it still lacks and who is in it.
What happens inside the group is ``fbi.customer.community``'s."""

from __future__ import annotations

from fbi.api.bot.turn import Turn, does, ids, member, member_words, press, who
from fbi.customer import community, telegram
from fbi.customer.bot_say import Do, Key, Say, e
from fbi.customer.bot_texts import words
from fbi.messaging import push_texts


def door(turn: Turn, r: telegram.Reader) -> None:
    """Whoever asked to join the group before linking their account goes in now, if they may."""
    g = community.open_group(turn.conn)
    if g is None or community.state_of(turn.conn, turn.chat) != "asked":
        return
    if community.is_put_out(turn.conn, r.user_id):  # the owner put this account out, with another Telegram (UX-564)
        community.mark(turn.conn, turn.chat, None, at=turn.at)
        turn.out += [community.stays_out(g, turn.chat), community.no_way_in(turn.chat, turn.t)]
    elif community.may_be_in(member(turn, r)):
        turn.out.append(community.lets_in(g, turn.chat, turn.t))


def keys(turn: Turn, r: telegram.Reader) -> list[Key]:
    """The way to the group: whoever is in it, or may be, and the owner, who makes it."""
    if r.super_admin:
        return [turn.key("k_group" if community.group(turn.conn) is not None else "k_g_make", "u")]
    place = community.place_of(turn.conn, r.user_id, email=r.email, super_admin=False, at=turn.at)
    return [turn.key("k_group", "u")] if place is not None and place.state in ("in", "open") else []


@does("u", door="membership")
def _group(turn: Turn, _: str) -> None:
    r, t = who(turn), turn.t
    if r is None:
        return
    if r.super_admin:
        _owners(turn)
        return
    place = community.place_of(turn.conn, r.user_id, email=r.email, super_admin=False, at=turn.at)
    if place is None:
        press(turn, "m")
    elif place.state == "in":
        turn.say(e(t["g_already"]), [Key(t["k_g_go"], link=place.url)], [turn.back])
    elif place.state == "open":
        offer = Say(turn.chat, e(t["g_offer"]), [[Key(t["k_g_enter"], link=place.url, main=True)], [turn.back]])
        g = community.open_group(turn.conn)
        waiting = g is not None and community.state_of(turn.conn, turn.chat) == "asked"
        # whoever had asked is let in without asking again
        turn.out.append(community.lets_in(g, turn.chat, t, otherwise=offer) if g is not None and waiting else offer)
    elif place.state == "put_out":
        turn.out.append(community.no_way_in(turn.chat, t))
    else:
        turn.say(f"{e(member_words(turn, r))} {e(t['g_need'])}", [turn.key("k_renew", page="/profile#membership", main=True)], [turn.back])


def _owners(turn: Turn) -> None:
    """The owner's side: how it is made, what it still lacks, or who is in it."""
    g, t = community.group(turn.conn), turn.t
    if g is None:
        turn.out.append(Say(turn.chat, e(t["g_make"]), choose_group=t["k_g_choose"]))
        return
    if g.ready_at is None:
        html = community.lacks(t, g.missing) if g.missing else e(t["g_looking"])
        turn.say(html, [turn.key("k_g_done", "u1", main=True)] if g.missing else [], [turn.back])
        return
    row = turn.conn.execute("SELECT count(*) FILTER (WHERE state = 'in'), count(*) FILTER (WHERE state = 'asked') FROM customer.telegram_group_members").fetchone()
    inside, waiting = (int(row[0]), int(row[1])) if row else (0, 0)
    lines = [e(t[f"g_state_{inside}" if inside < 2 else "g_state"].format(n=inside)), *([e(t["g_waiting"].format(n=waiting))] if waiting else [])]
    turn.say("\n".join(lines), [Key(t["k_g_go"], link=g.url)], [turn.back])


@does("u1")
def _look_again(turn: Turn, _: str) -> None:
    r = who(turn)
    if r is None or not r.super_admin:
        press(turn, "m")
        return
    community.look_again(turn.conn)
    turn.say(turn.said("g_looking"))


@does("u2")
def _let_back(turn: Turn, rest: str) -> None:
    """The owner lets an account back into the group (UX-564): here and in Telegram, which keeps out the chat he put out. Then they are told, and so is he. Pressed again,
    when Telegram did not answer, it is tried again with the chat they have now."""
    r, account = who(turn), next(iter(ids(rest)), None)
    if r is None or not r.super_admin or account is None:
        press(turn, "m")
        return
    g, chat = community.open_group(turn.conn), telegram.chat_of(turn.conn, account)
    out = community.let_back(turn.conn, account, at=turn.at) or chat
    done = Say(turn.chat, turn.said("g_let_back"), [[turn.back]])
    if g is None or out is None:
        turn.out.append(done)
        return
    reader = None if chat is None else telegram.reader_of(turn.conn, chat)
    told = done
    if chat is not None and reader is not None:
        t = words(push_texts.locale_of(reader.language))
        way = [[Key(t["k_g_back"], link=g.invite_link, main=True)]] if community.may_be_in(member(turn, reader)) else []
        told = Say(chat, e(t["g_forgiven"]), way, then=done, otherwise=done)
    turn.out.append(Do("unbanChatMember", {"chat_id": g.chat_id, "user_id": out, "only_if_banned": True}, then=told,
                       otherwise=Say(turn.chat, turn.said("g_not_now"), [[turn.key("k_g_let_back", f"u2:{account}")]])))
