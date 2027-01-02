"""The readers' notices on their devices over HTTP (plan UX, B7; section 34). Mirrored by web/src/lib/api/v1/types_push.ts."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Family = Literal["chrome", "firefox", "safari", "edge", "other"]
System = Literal["android", "ios", "windows", "macos", "linux", "other"]


class PushDevice(BaseModel):
    """A browser the reader allowed (never the push service's address nor the keys)."""

    id: int
    family: Family
    system: System
    installed: bool = Field(description="Subscribed from the installed app (an iPhone needs it).")
    created_at: datetime
    last_ok_at: datetime | None = Field(description="The last notice its push service took.")


Level = Literal["important", "all", "mine"]
TeamMode = Literal["profile", "own", "none"]
TeamTopic = Literal["lineup", "start", "goals", "reds", "half", "end", "story"]


class PushCategories(BaseModel):
    """What the reader is told, whichever level says it (UX-594)."""

    lineup: bool = Field(description="Of the teams they follow: the line-ups, and a match that changes its hour or is put off.")
    start: bool = Field(description="That their match begins.")
    goals: bool = Field(description="Each goal, and the one taken back.")
    reds: bool = Field(description="A man sent off.")
    half: bool = Field(description="The half-time.")
    end: bool = Field(description="How it ended.")
    story: bool = Field(description="The chronicle of a match still to be played.")
    saved_goals: bool = Field(description="The goals of the matches in which they saved something, whoever plays.")
    result: bool = Field(description="The result of what they saved.")
    picks: bool = Field(description="The day's picks, once a day and only on a day with picks (UX-521).")
    pools: bool = Field(description="«La polla» (UX-563): the scores still to say, once a round, and where they ended.")
    challenge: bool = Field(description="The day's challenge (UX-526).")
    digest: bool = Field(description="The day's summary of their teams and leagues, once a day at most.")
    account: bool = Field(description="Their membership, their payment and the answers to what they asked. Their security is always told.")


class PushTeam(BaseModel):
    """What the reader hears of one team they follow: as in their profile, what they chose for it, or nothing."""

    team_id: int
    mode: TeamMode
    topics: list[TeamTopic] = Field(description="What they get of it, whichever way it was decided.")


class PushState(BaseModel):
    available: bool = Field(description="FBI_PUSH on and PrediGol's VAPID key set (P12): false hides every invitation.")
    public_key: str | None = Field(description="The application server key the browser subscribes with (base64url).")
    devices: list[PushDevice]
    level: Level = Field(description="How much: what matters, everything, or what the reader chose.")
    categories: PushCategories
    teams: list[PushTeam]
    quiet_start: str = Field(description="The reader's quiet hours, in their zone: what falls inside waits. From an hour to the same one: none.")
    quiet_end: str


class PushLevelIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    level: Level


class PushQuietIn(BaseModel):
    """From one o'clock to another, in the reader's zone; from one to the same: no quiet hours."""

    model_config = ConfigDict(extra="forbid")

    start: int = Field(ge=0, le=23)
    end: int = Field(ge=0, le=23)


class PushTeamIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mode: TeamMode
    topics: list[TeamTopic] = Field(default_factory=list, max_length=7, description="Read only with `own`.")


class PushCheck(BaseModel):
    """What «¿No te llegan los avisos?» looks at on the server's side; the device's permission, the page sees itself."""

    devices: int
    last_title: str | None = Field(description="The last notice that left for a device, or that could not reach any.")
    last_at: datetime | None
    last_arrived: bool | None
    teams: int = Field(description="The teams the reader follows.")
    teams_muted: int = Field(description="The ones they asked to hear nothing of.")
    quiet_now: bool = Field(description="It is one of the reader's quiet hours.")
    quiet_start: str
    quiet_end: str


class PushKeys(BaseModel):
    model_config = ConfigDict(extra="forbid")

    p256dh: str = Field(min_length=86, max_length=90)
    auth: str = Field(min_length=21, max_length=26)


class PushSubscribeIn(BaseModel):
    """``PushSubscription.toJSON()`` of the browser, with what the page knows of it."""

    model_config = ConfigDict(extra="forbid")

    endpoint: str = Field(min_length=12, max_length=1024)
    keys: PushKeys
    family: Family = "other"
    system: System = "other"
    installed: bool = False


class PushUnsubscribeIn(BaseModel):
    """This browser (its address) or another of the list (its id)."""

    model_config = ConfigDict(extra="forbid")

    endpoint: str | None = Field(default=None, max_length=1024)
    device_id: int | None = Field(default=None, ge=1)


class PushCategoriesIn(BaseModel):
    """Only the ones that change: from then on, «Elijo yo»."""

    model_config = ConfigDict(extra="forbid")

    lineup: bool | None = None
    start: bool | None = None
    goals: bool | None = None
    reds: bool | None = None
    half: bool | None = None
    end: bool | None = None
    story: bool | None = None
    saved_goals: bool | None = None
    result: bool | None = None
    picks: bool | None = None
    pools: bool | None = None
    challenge: bool | None = None
    digest: bool | None = None
    account: bool | None = None


class PushTestOut(BaseModel):
    id: int


class MatchAlert(BaseModel):
    """The bell of a match for this reader."""

    fixture_id: int
    on: bool
    minutes_before: int | None
    kickoff_at: datetime | None
    goals: bool = Field(default=False, description="Also each goal of the match and its end (UX-594).")
    more: bool = Field(default=False, description="Also when it starts and its half-time.")
    muted: bool = Field(default=False, description="Nothing of this match, even if the reader follows its teams or saved something in it.")


class MatchAlertIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    minutes_before: Literal[15, 30, 60] | None = Field(default=30, description="Empty only with something else: the goals, the start and half-time, or silence.")
    goals: bool = False
    more: bool = False
    muted: bool = Field(default=False, description="Silence: the other three are not read.")


class PushFamilyCount(BaseModel):
    family: Family
    system: System
    devices: int


class PushCategoryCount(BaseModel):
    category: str
    sent: int
    dropped: int


class PushOverview(BaseModel):
    """The owner's view (/admin/product): live devices and the last 7 days of notices - counts, never who."""

    available: bool
    readers: int = Field(description="Readers with at least one live device.")
    devices: list[PushFamilyCount]
    notices: list[PushCategoryCount]
    gone: int = Field(description="Devices their push service dropped in the last 7 days (404/410).")


# ── «Avisos»: the reader's inbox (plan maestro UX/UI 2026, decision 1) ───────────────────────────────────────────────

InboxFilter = Literal["all", "picks", "matches", "account"]


class InboxSide(BaseModel):
    id: int
    name: str
    logo_url: str | None
    is_national: bool


class InboxMatch(BaseModel):
    """The match a notice is about, as it stands now: what is written above everything that was told of it."""

    fixture_id: int
    home: InboxSide
    away: InboxSide
    status_group: str
    status_short: str
    kickoff_at: datetime
    goals_home: int | None
    goals_away: int | None


class InboxItem(BaseModel):
    id: int
    category: Literal["lineup", "start", "goals", "reds", "half", "end", "story", "saved_goals", "result", "picks", "pools", "challenge", "digest", "account",
                      "change", "security", "reminder"]
    title: str
    body: str
    outcome: Literal["WIN", "HALF_WIN", "LOSS", "HALF_LOSS", "PUSH", "VOID"] | None = Field(
        default=None, description="How what a «result» notice tells ended, read from its own title (UX-517); null for the others.")
    url: str = Field(description="The page of PrediGol it opens: a path, never another site.")
    at: datetime = Field(description="When it was due to reach the reader.")
    read: bool
    match_id: int | None = Field(default=None, description="The match it is about, in `matches`: the page shows together what was told of one (UX-594).")
    moment: str | None = Field(default=None, description="The minute it tells, «78'»; null for what has only its hour.")
    line: str | None = Field(default=None, description="What it adds under its match, whose name and score are already there.")


class Inbox(BaseModel):
    items: list[InboxItem] = Field(description="A page, newest first: the last 30 days.")
    matches: list[InboxMatch] = Field(default_factory=list, description="The matches of this page's notices.")
    total: int = Field(description="How many the filter leaves.")
    unread: int = Field(description="Unread cards in all, whatever the filter, a match being one: the bell's figure.")
    next_offset: int | None


class InboxUnread(BaseModel):
    unread: int


class InboxReadIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ids: list[int] | None = Field(default=None, max_length=200, description="These notices; left out: all of them.")
