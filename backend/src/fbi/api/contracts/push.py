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


class PushCategories(BaseModel):
    result: bool = Field(description="The result of what the reader saved.")
    goals: bool = Field(description="Each goal of the teams the reader follows, while they play, and how the match ended (UX-594).")
    lineup: bool = Field(description="The line-ups of the teams the reader follows.")
    digest: bool = Field(description="The day's summary of their teams and leagues, once a day at most.")
    picks: bool = Field(description="The day's picks, once a day and only on a day with picks (UX-521).")
    pools: bool = Field(description="«La polla» (UX-563): the scores still to say, once a round, and where they ended.")
    account: bool = Field(description="Their account: the membership's end, a new sign-in.")


class PushState(BaseModel):
    available: bool = Field(description="FBI_PUSH on and PrediGol's VAPID key set (P12): false hides every invitation.")
    public_key: str | None = Field(description="The application server key the browser subscribes with (base64url).")
    devices: list[PushDevice]
    categories: PushCategories
    quiet_start: str = Field(description="The quiet hours, in the reader's zone: what falls inside waits.")
    quiet_end: str
    daily_cap: int = Field(description="At most this many results, line-ups, summaries, days of picks and notices of «La polla» a day.")
    telegram: bool = Field(default=False, description="They go to the reader's Telegram chat too (UX-537): one more device, with the same rules.")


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
    model_config = ConfigDict(extra="forbid")

    result: bool | None = None
    goals: bool | None = None
    lineup: bool | None = None
    digest: bool | None = None
    picks: bool | None = None
    pools: bool | None = None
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


class MatchAlertIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    minutes_before: Literal[15, 30, 60] | None = Field(default=30, description="Empty only with `goals`, in a match already in play.")
    goals: bool = False


class PushFamilyCount(BaseModel):
    family: Family
    system: System
    devices: int


class PushCategoryCount(BaseModel):
    category: Literal["result", "goals", "lineup", "digest", "picks", "pools", "reminder", "account", "test"]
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


class InboxItem(BaseModel):
    id: int
    category: Literal["result", "goals", "lineup", "digest", "picks", "pools", "reminder", "account"]
    title: str
    body: str
    outcome: Literal["WIN", "HALF_WIN", "LOSS", "HALF_LOSS", "PUSH", "VOID"] | None = Field(
        default=None, description="How what a «result» notice tells ended, read from its own title (UX-517); null for the others.")
    url: str = Field(description="The page of PrediGol it opens: a path, never another site.")
    at: datetime = Field(description="When it was due to reach the reader.")
    read: bool


class Inbox(BaseModel):
    items: list[InboxItem] = Field(description="A page, newest first: the last 30 days.")
    total: int = Field(description="How many the filter leaves.")
    unread: int = Field(description="Unread ones in all, whatever the filter: the bell's figure.")
    next_offset: int | None


class InboxUnread(BaseModel):
    unread: int


class InboxReadIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ids: list[int] | None = Field(default=None, max_length=200, description="These notices; left out: all of them.")
