"""What the messenger does in PrediGol's group in Telegram (UX-538). Who may be in it and what is answered there: ``fbi.customer.community``.

    prepare    the owner made the group and put the bot in it: its four topics, its permissions, the link that asks to join and the rules, pinned. What is missing (the
               topics turned on, a permission) is told to him once, in his chat; tried again every five minutes or when he says that it is there
    write      once a day each, in the morning of Colombia and without a sound: today's matches (with how yesterday's vote ended), the vote on one of them and the
               challenge; at six, how many arrived; and, the days there is something, what is new in PrediGol
    close      the vote, when its match begins
    look_after whoever's membership ended is taken out by day and told in private; whoever waited for one goes in; whoever has it back is told

Each message is noted before it is sent: a messenger that stops in between leaves a day without it, never with two. Never a pick, its price nor a probability.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from typing import Any, Final

import httpx
import psycopg
import structlog
from psycopg.rows import dict_row

from fbi.core import match_state
from fbi.core.suggestions import SUGGESTED_LEAGUES
from fbi.customer import bot as private
from fbi.customer import community, membership, telegram, updates, votes
from fbi.customer import community_texts as texts
from fbi.customer.bot_say import Key, Say, e
from fbi.customer.bot_texts import words
from fbi.customer.push import zone_of
from fbi.messaging import push_texts
from fbi.messaging import telegram as wire
from fbi.messaging.clock import hour

log = structlog.get_logger("messaging.community")

ZONE: Final = zone_of("America/Bogota")
AGAIN: Final = timedelta(minutes=5)
SHOWN: Final = 8
VOTE_AHEAD: Final = timedelta(hours=1)
"""A vote on a match that begins sooner has no time to be answered."""
VOTE_OVER: Final = timedelta(minutes=30)
"""Telegram closes it by itself this long after the kick-off, if nobody here did."""
PERCENT_FROM: Final = 10
"""With fewer votes, how many got it right is said with the number."""
DAY_FROM, DAY_UNTIL = time(8, 0), time(21, 0)
"""When somebody may be taken out or told: not at night."""
OUT_KEPT: Final = timedelta(days=180)
NEWS_SHOWN: Final = 5
BATCH: Final = 40


@dataclass
class Report:
    written: int = 0
    came: int = 0
    went: int = 0
    errors: list[str] = field(default_factory=list)


def day_of(at: datetime) -> date:
    return at.astimezone(ZONE).date()


# ── the preparation ───────────────────────────────────────────────────────────────────

def _missing(bot: wire.Telegram, g: community.Group) -> list[str] | None:
    """What the group still lacks, as Telegram says it; None when it does not answer."""
    chat = bot.call("getChat", chat_id=g.chat_id)
    me = bot.call("getChatMember", chat_id=g.chat_id, user_id=telegram.bot_id())
    if not chat.ok or not me.ok or not isinstance(chat.result, dict) or not isinstance(me.result, dict):
        return None
    if chat.result.get("is_forum") is not True:
        return ["topics"]
    return [name for name in community.RIGHTS if me.result.get(name) is not True]


def _closed(bot: wire.Telegram, g: community.Group) -> bool:
    """Whether nobody but its administrators may add people, as Telegram says it - asked, and not taken from the answer to the change, which refuses one that changes
    nothing. A group is born open: whoever a member added would pass for a guest of the owner's, with no membership and for ever (SEG-043)."""
    chat = bot.call("getChat", chat_id=g.chat_id)
    may = chat.result.get("permissions") if chat.ok and isinstance(chat.result, dict) else None
    return isinstance(may, dict) and may.get("can_invite_users") is not True


def prepare(conn: psycopg.Connection[Any], bot: wire.Telegram, g: community.Group, *, at: datetime) -> bool:
    """The group made ready, each step kept as it is done. False: something is missing or Telegram did not answer, and it is tried again."""
    community.prepared(conn, g.chat_id, tried_at=at)
    conn.commit()
    missing = _missing(bot, g)
    if missing is None:
        return False
    owner = telegram.owner_chat(conn)
    said = words("en" if owner is not None and push_texts.locale_of(_language(conn, owner)) == "en" else "es")
    if missing:
        if tuple(missing) != g.missing:
            community.prepared(conn, g.chat_id, missing=missing)
            conn.commit()
            if owner is not None:
                bot.send(Say(owner, private.lacks(said, missing), [[Key(said["k_g_done"], data="u1", main=True)]]))
        return False
    topics = dict(g.topics)
    icons = bot.call("getForumTopicIconStickers")
    known = {str(s.get("emoji")).rstrip("\ufe0f"): s.get("custom_emoji_id") for s in icons.result or () if isinstance(s, dict)} if icons.ok else {}
    bot.call("editGeneralForumTopic", chat_id=g.chat_id, name=texts.GENERAL)
    for name, (title, emoji) in texts.TOPICS.items():
        if name in topics:
            continue
        icon = known.get(emoji.rstrip("\ufe0f"))
        made = bot.call("createForumTopic", chat_id=g.chat_id, name=title, **({"icon_custom_emoji_id": icon} if icon else {}))
        number = made.result.get("message_thread_id") if made.ok and isinstance(made.result, dict) else None
        if not isinstance(number, int):
            return False
        topics[name] = number
        community.prepared(conn, g.chat_id, topics=topics)
        conn.commit()
    may = {name: name in ("can_send_messages", "can_send_photos", "can_send_videos", "can_send_voice_notes", "can_send_other_messages", "can_react_to_messages") for name in PERMISSIONS}
    bot.call("setChatPermissions", chat_id=g.chat_id, permissions=may, use_independent_chat_permissions=True)
    if not _closed(bot, g):
        return False
    bot.call("setChatDescription", chat_id=g.chat_id, description=texts.ABOUT)
    link = g.invite_link
    if link is None:
        made = bot.call("createChatInviteLink", chat_id=g.chat_id, name="PrediGol", creates_join_request=True)
        found = made.result.get("invite_link") if made.ok and isinstance(made.result, dict) else None
        if not isinstance(found, str):
            return False
        link = found
        community.prepared(conn, g.chat_id, invite_link=link)
        conn.commit()
    if g.rules_id is None:
        username = telegram.bot(conn)
        way = [[Key(texts.K_BOT, link=f"https://t.me/{username}")]] if username else []
        rules = bot.write(Say(g.chat_id, texts.RULES, way, thread=topics["news"], quiet=True))
        number = _number(rules)
        if number is None:
            return False
        bot.call("pinChatMessage", chat_id=g.chat_id, message_id=number, disable_notification=True)
        community.prepared(conn, g.chat_id, rules_id=number)
        conn.commit()
    for name in texts.CLOSED:
        bot.call("closeForumTopic", chat_id=g.chat_id, message_thread_id=topics[name])
    community.prepared(conn, g.chat_id, ready_at=at, missing=[], told=True)
    conn.commit()
    log.info("community.ready")
    ready = community.group(conn)
    if owner is not None and ready is not None and (not g.told or g.missing):
        bot.send(Say(owner, f"{e(said['g_ready'])}\n\n{e(link)}", [[Key(said["k_g_go"], link=ready.url)]]))
    return True


PERMISSIONS: Final = ("can_send_messages", "can_send_audios", "can_send_documents", "can_send_photos", "can_send_videos", "can_send_video_notes", "can_send_voice_notes",
                      "can_send_polls", "can_send_other_messages", "can_add_web_page_previews", "can_react_to_messages", "can_edit_tag", "can_change_info", "can_invite_users",
                      "can_pin_messages", "can_manage_topics")
"""What a member of a group can be let do, as Telegram names it. Here: write, send a photo, a video or a voice note, stickers, and react."""


def _language(conn: psycopg.Connection[Any], chat_id: int) -> str | None:
    r = telegram.reader_of(conn, chat_id)
    return None if r is None else r.language


def _number(got: wire.Answer) -> int | None:
    """The number of a message Telegram took."""
    found = got.result.get("message_id") if got.ok and isinstance(got.result, dict) else None
    return found if isinstance(found, int) else None


# ── the day ───────────────────────────────────────────────────────────────────────────

MATCHES_SQL: Final = """
SELECT f.id, f.kickoff_at, th.name AS home, ta.name AS away, th.is_national AS home_national, ta.is_national AS away_national, count(*) OVER () AS total
  FROM core.fixtures f
  JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
  JOIN core.competitions c ON c.id = cs.competition_id AND c.is_tracked
  JOIN core.teams th ON th.id = f.home_team_id
  JOIN core.teams ta ON ta.id = f.away_team_id
 WHERE f.kickoff_at >= %(since)s AND f.kickoff_at < %(until)s AND NOT f.status_short = ANY(%(off)s)
 ORDER BY array_position(%(suggested)s::int[], c.provider_league_id) NULLS LAST,
          (SELECT count(*) FROM customer.favorites v WHERE v.kind = 'team' AND v.team_id IN (f.home_team_id, f.away_team_id)) DESC,
          f.kickoff_at, f.id
 LIMIT %(limit)s
"""
"""A day's matches, the ones that matter most to the readers first: the leagues PrediGol suggests, and then the teams more of them follow (how many, never who)."""
OFF: Final = sorted(match_state.CANCELLED | match_state.ABANDONED | match_state.NOT_PLAYED | match_state.POSTPONED)


def _matches(conn: psycopg.Connection[Any], since: datetime) -> list[dict[str, Any]]:
    """Those that begin from a moment until the end of its day in Colombia."""
    until = datetime.combine(day_of(since) + timedelta(days=1), time(), ZONE)
    with conn.cursor(row_factory=dict_row) as cur:
        return cur.execute(MATCHES_SQL, {"since": since, "until": until, "off": OFF, "suggested": list(SUGGESTED_LEAGUES), "limit": SHOWN}).fetchall()


def _sides(m: Mapping[str, Any]) -> tuple[str, str]:
    return (push_texts.team(str(m["home"]), national=bool(m["home_national"]), locale="es"), push_texts.team(str(m["away"]), national=bool(m["away_national"]), locale="es"))


FRIDAY: Final = 4
DAYS: Final = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")


def today_message(conn: psycopg.Connection[Any], at: datetime) -> str | None:
    """What is still to be played today, by its hour, and how yesterday's vote ended; None when nothing is."""
    found, day = _matches(conn, at), day_of(at)
    if not found:
        return None
    lines = [texts.TODAY.format(day=f"{DAYS[day.weekday()]} {day.day}"), ""]
    for m in sorted(found, key=lambda m: (m["kickoff_at"], m["id"])):
        home, away = _sides(m)
        lines.append(f"{hour(m['kickoff_at'].astimezone(ZONE), '12h')}  {e(home)} \u2013 {e(away)}")
    more = int(found[0]["total"]) - len(found)
    if more > 0:
        lines += ["", texts.MORE_1 if more == 1 else texts.MORE.format(n=more)]
    before = yesterdays_vote(conn, day)
    if before is not None:
        lines += ["", before]
    if day.weekday() == FRIDAY:
        lines += ["", e(texts.RESPONSIBLE)]
    return "\n".join(lines)


VOTE_SQL: Final = """
SELECT p.votes, r.reg_goals_home, r.reg_goals_away, th.name AS home, ta.name AS away, th.is_national AS home_national, ta.is_national AS away_national
  FROM customer.telegram_group_posts p
  JOIN core.fixtures f ON f.id = p.fixture_id AND f.status_short IN ('FT', 'AET', 'PEN')
  JOIN core.fixture_results r ON r.fixture_id = f.id AND r.reg_goals_home IS NOT NULL AND r.reg_goals_away IS NOT NULL
  JOIN core.teams th ON th.id = f.home_team_id
  JOIN core.teams ta ON ta.id = f.away_team_id
 WHERE p.day = %s AND p.kind = 'vote' AND p.votes IS NOT NULL
"""


def yesterdays_vote(conn: psycopg.Connection[Any], day: date) -> str | None:
    """How yesterday's vote ended, by the score at ninety minutes as on the page; None without one, without votes or with a match that was not played to its end."""
    with conn.cursor(row_factory=dict_row) as cur:
        row = cur.execute(VOTE_SQL, (day - timedelta(days=1),)).fetchone()
    if row is None or sum(row["votes"]) == 0:
        return None
    total = sum(row["votes"])
    right = row["votes"][votes.CHOICES.index(votes.outcome(row["reg_goals_home"], row["reg_goals_away"]))]
    if right == 0:
        hits = texts.HITS_0
    elif total >= PERCENT_FROM:
        hits = texts.HITS_PERCENT.format(n=round(100 * right / total))
    else:
        hits = (texts.HITS_1 if right == 1 else texts.HITS).format(n=right, total=total)
    home, away = _sides(row)
    return texts.YESTERDAY.format(home=e(home), away=e(away), home_goals=row["reg_goals_home"], away_goals=row["reg_goals_away"], hits=hits)


@dataclass(frozen=True, slots=True)
class Post:
    """What a message of the day is: the call that writes it, and what is kept of it."""

    method: str
    params: Mapping[str, Any]
    about: str | None = None
    fixture_id: int | None = None
    closes_at: datetime | None = None


def _text(say: Say) -> Post:
    keys = wire.markup(say)
    return Post("sendMessage", {"chat_id": say.chat_id, **({"message_thread_id": say.thread} if say.thread is not None else {}), "text": say.html, "parse_mode": "HTML",
                                "disable_notification": True, "link_preview_options": {"is_disabled": True}, **({"reply_markup": keys} if keys else {})})


def _today(conn: psycopg.Connection[Any], g: community.Group, at: datetime) -> Post | None:
    html = today_message(conn, at)
    return None if html is None else _text(Say(g.chat_id, html, [[Key(texts.K_MATCHES, page="/matches", main=True)]], thread=g.topics["today"]))


def _vote(conn: psycopg.Connection[Any], g: community.Group, at: datetime) -> Post | None:
    """A vote on the day's first match that has not begun: the same three answers as on the page, at ninety minutes, and nobody sees who said what."""
    ahead = _matches(conn, at + VOTE_AHEAD) if day_of(at + VOTE_AHEAD) == day_of(at) else []
    if not ahead:
        return None
    m = ahead[0]
    home, away = _sides(m)
    question = texts.VOTE.format(home=home, away=away, at=push_texts.at_words(m["kickoff_at"], "America/Bogota", "12h", "es"))
    return Post("sendPoll", {"chat_id": g.chat_id, "message_thread_id": g.topics["today"], "question": question[:300],
                             "options": [{"text": x[:100]} for x in (home, texts.DRAW, away)], "is_anonymous": True, "disable_notification": True,
                             "close_date": int((m["kickoff_at"] + VOTE_OVER).timestamp())},
                fixture_id=int(m["id"]), closes_at=m["kickoff_at"])


def _challenge(conn: psycopg.Connection[Any], g: community.Group, at: datetime) -> Post | None:
    if conn.execute("SELECT 1 FROM customer.daily_challenges WHERE day = %s", (day_of(at),)).fetchone() is None:
        return None
    return _text(Say(g.chat_id, texts.CHALLENGE, [[Key(texts.K_CHALLENGE, page="/reto", main=True)]], thread=g.topics["challenge"]))


def _welcome(conn: psycopg.Connection[Any], g: community.Group, at: datetime) -> Post | None:
    """How many arrived since yesterday's: one welcome for all of them, without their names."""
    row = conn.execute("SELECT count(*) FROM customer.telegram_group_members WHERE state = 'in' AND since > %s", (at - timedelta(days=1),)).fetchone()
    n = int(row[0]) if row else 0
    return None if n == 0 else _text(Say(g.chat_id, texts.WELCOME_1 if n == 1 else texts.WELCOME.format(n=n)))


def _news(conn: psycopg.Connection[Any], g: community.Group, at: datetime) -> Post | None:
    """What is new for the readers since the last time it was told or, the first, since the group is ready: all of it in one message."""
    assert g.ready_at is not None
    row = conn.execute("SELECT about FROM customer.telegram_group_posts WHERE kind = 'news' AND message_id IS NOT NULL ORDER BY day DESC LIMIT 1").fetchone()
    entries = updates.between(day_of(g.ready_at), day_of(at))
    ids = [u.id for u in entries]
    new = [u for u in entries[:ids.index(row[0]) if row is not None and row[0] in ids else None] if u.kind != "notice"]
    if not new:
        return None
    titles = [e(u.title_es) for u in reversed(new[:NEWS_SHOWN])]
    html = "\n".join([texts.NEWS, *(titles if len(titles) == 1 else [f"• {title}" for title in titles])])
    made = _text(Say(g.chat_id, html, [[Key(texts.K_NEWS, page="/updates", main=True)]], thread=g.topics["news"]))
    return Post(made.method, made.params, about=new[0].id)


Make = Callable[[psycopg.Connection[Any], community.Group, datetime], Post | None]
EACH_DAY: Final[tuple[tuple[str, time, time, Make], ...]] = (
    ("today", time(8, 30), time(13, 0), _today),
    ("vote", time(8, 30), time(17, 0), _vote),
    ("challenge", time(9, 15), time(15, 0), _challenge),
    ("news", time(11, 0), time(20, 0), _news),
    ("welcome", time(18, 0), time(21, 0), _welcome),
)
"""Each kind, from when and until when in Colombia. It is decided once: a morning without matches has no message, not one every fifteen seconds."""


def write(conn: psycopg.Connection[Any], bot: wire.Telegram, g: community.Group, *, at: datetime) -> int:
    local, day, done = at.astimezone(ZONE).time(), day_of(at), 0
    due = [(kind, make) for kind, since, until, make in EACH_DAY if since <= local < until]
    if not due:
        return 0
    written = {str(r[0]) for r in conn.execute("SELECT kind FROM customer.telegram_group_posts WHERE day = %s", (day,)).fetchall()}
    broken: Exception | None = None
    for kind, make in due:
        if kind in written:
            continue
        post: Post | None = None
        try:
            post = make(conn, g, at)
        except Exception as exc:  # one that cannot be made is said once in the ledger, and the others go on
            conn.rollback()
            broken = exc
        conn.execute("INSERT INTO customer.telegram_group_posts (day, kind, written_at, about, fixture_id, closes_at) VALUES (%s, %s, %s, %s, %s, %s)",
                     (day, kind, at, *((post.about, post.fixture_id, post.closes_at) if post else (None, None, None))))
        conn.commit()
        if post is None:
            continue
        got = bot.call(post.method, **post.params)
        number = _number(got)
        if number is not None:
            conn.execute("UPDATE customer.telegram_group_posts SET message_id = %s WHERE day = %s AND kind = %s", (number, day, kind))
            done += 1
        elif wire.became(got) == "later":  # Telegram will take it in a while
            conn.execute("DELETE FROM customer.telegram_group_posts WHERE day = %s AND kind = %s", (day, kind))
        conn.commit()
    if broken is not None:
        raise broken
    return done


def close(conn: psycopg.Connection[Any], bot: wire.Telegram, g: community.Group, *, at: datetime) -> None:
    """The vote of a match that begins: nobody votes any more, and what was said is kept for the next morning."""
    for day, number in conn.execute("SELECT day, message_id FROM customer.telegram_group_posts WHERE kind = 'vote' AND message_id IS NOT NULL AND closed_at IS NULL "
                                    "AND closes_at <= %s", (at,)).fetchall():
        got = bot.call("stopPoll", chat_id=g.chat_id, message_id=number)
        if wire.became(got) == "later" and at < datetime.combine(day, time(), ZONE) + timedelta(days=2):
            continue
        options = got.result.get("options") if got.ok and isinstance(got.result, dict) else None
        counts = [int(o.get("voter_count", 0)) for o in options] if isinstance(options, list) and len(options) == 3 else None
        conn.execute("UPDATE customer.telegram_group_posts SET closed_at = %s, votes = %s WHERE day = %s AND kind = 'vote'", (at, counts, day))
        conn.commit()


# ── the door ──────────────────────────────────────────────────────────────────────────

MEMBERS_SQL: Final = """
SELECT m.chat_id, m.state, m.since, u.id, u.email, u.role, u.language, l.blocked_at IS NOT NULL AS stopped, x.user_id IS NOT NULL AS put_out
  FROM customer.telegram_group_members m
  LEFT JOIN (customer.telegram_links l JOIN auth.users u ON u.id = l.user_id AND u.status = 'active') ON l.chat_id = m.chat_id
  LEFT JOIN customer.telegram_group_put_out x ON x.user_id = u.id
 WHERE m.state <> 'banned' ORDER BY m.since
"""


def look_after(conn: psycopg.Connection[Any], bot: wire.Telegram, g: community.Group, *, at: datetime) -> Report:
    """Everybody the bot let in or keeps waiting, against their membership of now. An account that is gone leaves at any hour; the others, by day and told. One the owner put
    out stays out, also with the other Telegram it links afterwards (UX-564)."""
    report = Report()
    with conn.cursor(row_factory=dict_row) as cur:
        everybody = cur.execute(MEMBERS_SQL).fetchall()
    known = membership.of_many(conn, [p for p in everybody if p["id"] is not None], at)
    by_day = DAY_FROM <= at.astimezone(ZONE).time() < DAY_UNTIL
    moved = 0
    for p in everybody:
        if moved >= BATCH:
            break
        account = p["id"] is not None
        if account and not by_day:
            continue
        may = account and not p["put_out"] and community.may_be_in(known[int(p["id"])])
        person, state = int(p["chat_id"]), str(p["state"])
        t = words("en" if p["language"] == "en" else "es")
        if state == "in" and not may:
            done = bot.call("unbanChatMember", chat_id=g.chat_id, user_id=person)
            if wire.became(done) == "later":
                continue
            # refused: the owner made them an administrator, and it is his to decide
            community.mark(conn, person, "out" if account and done.ok and not p["put_out"] else None, at=at)
            report.went += int(done.ok)
            if account and done.ok:
                _tell(bot, p, community.no_way_in(person, t) if p["put_out"] else Say(person, e(t["g_out"]), [[Key(t["k_renew"], page="/profile#membership", main=True)]]))
        elif state == "asked" and p["put_out"]:
            done = bot.call("declineChatJoinRequest", chat_id=g.chat_id, user_id=person)
            if wire.became(done) == "later":
                continue
            community.mark(conn, person, None, at=at)
            _tell(bot, p, community.no_way_in(person, t))
        elif state == "asked" and may:
            done = bot.call("approveChatJoinRequest", chat_id=g.chat_id, user_id=person)
            if wire.became(done) == "later":
                continue
            # refused: they took their request back, or they were already in and Telegram did not say so
            community.mark(conn, person, "in" if done.ok or _is_in(bot, g, person) else None, at=at)
            if done.ok:
                report.came += 1
                _tell(bot, p, Say(person, e(t["g_inside"]), [[Key(t["k_g_go"], link=g.url)]]))
        elif state == "asked" and not account and p["since"] < at - community.WAITS:
            bot.call("declineChatJoinRequest", chat_id=g.chat_id, user_id=person)
            community.mark(conn, person, None, at=at)
        elif state == "out" and may:
            community.mark(conn, person, None, at=at)
            _tell(bot, p, Say(person, e(t["g_back"]), [[Key(t["k_g_back"], link=g.invite_link, main=True)]]))
        elif state == "out" and (not account or p["since"] < at - OUT_KEPT):
            community.mark(conn, person, None, at=at)
        else:
            continue
        conn.commit()
        moved += 1
    return report


def _is_in(bot: wire.Telegram, g: community.Group, person: int) -> bool:
    got = bot.call("getChatMember", chat_id=g.chat_id, user_id=person)
    return got.ok and isinstance(got.result, dict) and community.is_in(got.result)


def _tell(bot: wire.Telegram, person: Mapping[str, Any], say: Say) -> None:
    if not person["stopped"]:
        bot.send(say)


# ── the messenger's turns ─────────────────────────────────────────────────────────────

def _bot(transport: httpx.BaseTransport | None) -> wire.Telegram | None:
    return wire.from_env(transport)


def tick(conn: psycopg.Connection[Any], *, at: datetime, transport: httpx.BaseTransport | None = None) -> int:
    """Every few seconds: the group prepared if it is new, the vote closed and what is due written. How many messages were."""
    g = community.group(conn) if telegram.token() is not None else None
    if g is None:
        return 0
    if g.ready_at is None and g.tried_at is not None and at < g.tried_at + AGAIN:
        return 0
    bot = _bot(transport)
    if bot is None:
        return 0
    try:
        if g.ready_at is None:
            prepare(conn, bot, g, at=at)
            return 0
        close(conn, bot, g, at=at)
        return write(conn, bot, g, at=at)
    finally:
        bot.close()


def cycle(conn: psycopg.Connection[Any], *, at: datetime, transport: httpx.BaseTransport | None = None) -> Report:
    """Every five minutes: the door."""
    g = community.open_group(conn)
    bot = _bot(transport) if g is not None else None
    if g is None or bot is None:
        return Report()
    try:
        return look_after(conn, bot, g, at=at)
    finally:
        bot.close()
