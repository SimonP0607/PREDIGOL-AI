"""PrediGol's group in Telegram (UX-538) without a database nor a net: what it writes, what it takes out, who may be in it and its migration."""

from __future__ import annotations

import importlib.util
import json
import re
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from fbi.customer import community, membership
from fbi.customer import community_texts as texts
from fbi.customer.bot_help import fold
from fbi.customer.bot_say import Say
from fbi.messaging import community as jobs
from fbi.messaging import telegram as wire

ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT.parent / "web" / "src"
AT = datetime(2026, 11, 7, 15, 0, tzinfo=UTC)
SAID = {name: value for name, value in vars(texts).items() if name.isupper() and isinstance(value, str)}


# ── what it writes ───────────────────────────────────────────────────────────────────

def test_it_never_says_a_price_a_selection_nor_who_gives_the_data() -> None:
    said = fold(" ".join(SAID.values()))
    for word in ("cuota", "probabilidad", "apuesta segura", "gana dinero", "stake", "proveedor", "base de datos", "servidor", "token", "interruptor", "iva"):
        assert not re.search(rf"\b{word}\b", said), word
    assert "Los picks no se publican aquí" in texts.RULES and "nadie de PrediGol les pide dinero ni contraseñas" in texts.RULES


def test_what_telegram_lets_each_text_measure() -> None:
    assert len(texts.RULES) < 4096 and len(texts.ABOUT) <= 255 and 1 <= len(texts.C_REPORT) <= 256
    assert all(1 <= len(title) <= 128 for title, _ in texts.TOPICS.values()) and set(texts.CLOSED) <= texts.TOPICS.keys()
    assert all(len(value) <= 40 for name, value in SAID.items() if name.startswith("K_")), "a button is one line"
    for title, _ in texts.TOPICS.values():
        assert title == "Anuncios" or title in texts.RULES, "the rules say what each topic is for"


def test_the_line_of_fridays_is_the_one_at_the_foot_of_every_page() -> None:
    assert json.loads((WEB / "locales" / "es" / "common.json").read_text(encoding="utf-8"))["disclaimer"] == texts.RESPONSIBLE


def test_the_buttons_open_pages_that_exist() -> None:
    routes = {p.name for p in (WEB / "routes").rglob("*.tsx")}
    for page in ("matches", "reto", "updates"):
        assert any(page in name for name in routes), page


# ── what it takes out ────────────────────────────────────────────────────────────────

@pytest.mark.parametrize(("address", "out"), [
    ("https://predigolai.com/picks", False), ("predigolai.com", False), ("www.predigolai.com/reto", False), ("https://PREDIGOLAI.COM.", False),
    ("https://predigolai.com.evil.example", True), ("https://evil.example/predigolai.com", True), ("https://predigolai.com@evil.example", True),
    ("https://notpredigolai.com", True), ("t.me/otro", True), ("http://[", True), ("", True)])
def test_a_link_leads_to_predigol_or_out(monkeypatch: pytest.MonkeyPatch, address: str, out: bool) -> None:
    monkeypatch.delenv("FBI_WEB_BASE_URL", raising=False)
    assert community.promotes({"text": "x", "entities": [{"type": "text_link", "offset": 0, "length": 1, "url": address}]}) is out


def test_a_link_is_found_where_telegram_says_even_after_emojis() -> None:
    text = "👨‍👩‍👧 y 🔥 predigolai.com, otro.example"
    ours, other = text.index("predigolai.com"), text.index("otro.example")
    at = lambda i: len(text[:i].encode("utf-16-le")) // 2  # noqa: E731
    assert community.promotes({"text": text, "entities": [{"type": "url", "offset": at(ours), "length": 14}]}) is False
    assert community.promotes({"text": text, "entities": [{"type": "url", "offset": at(other), "length": 12}]}) is True
    assert community.promotes({"text": "3-0, 20 minutos y #Junior", "entities": [{"type": "hashtag", "offset": 18, "length": 7}]}) is False
    assert community.promotes({}) is False


# ── who may be in it ─────────────────────────────────────────────────────────────────

def period(kind: str, start: datetime, days: int, number: int = 1) -> membership.Period:
    return membership.Period(number, kind, start, start + timedelta(days=days), start)  # type: ignore[arg-type]


@pytest.mark.parametrize(("periods", "events", "may"), [
    ([period("paid", AT - timedelta(days=5), 30)], [], True), ([period("courtesy", AT - timedelta(days=5), 30)], [], True),
    ([period("paid", AT - timedelta(days=28), 30)], [], True), ([period("paid", AT - timedelta(days=32), 30)], [], True),
    ([period("paid", AT - timedelta(days=34), 30)], [], False), ([], [], False),
    ([period("trial", AT - timedelta(days=2), 20)], [], False), ([period("trial", AT - timedelta(days=18), 20)], [], False),
    ([period("trial", AT - timedelta(days=21), 20)], [], False),
    ([period("trial", AT - timedelta(days=2), 20), period("paid", AT + timedelta(days=18), 30, 2)], [], True),
    ([period("paid", AT - timedelta(days=5), 30)], [membership.Event(1, "suspended", AT - timedelta(days=1), "x")], False)],
    ids=["paid", "given", "about to end", "its days of grace", "ended", "none", "trial", "a trial that ends", "the grace of a trial", "paid during the trial", "suspended"])
@pytest.mark.parametrize("enforce", [True, False])
def test_an_active_membership_and_not_a_trial(periods: list[membership.Period], events: list[membership.Event], may: bool, enforce: bool) -> None:
    assert community.may_be_in(membership.compute(periods, events, AT, enforce=enforce)) is may, "whether the page shuts its doors has nothing to do with it"
    assert community.may_be_in(membership.EXEMPT) is True, "the owner"


# ── its calls ────────────────────────────────────────────────────────────────────────

def test_the_bot_asks_for_what_it_needs_and_no_more() -> None:
    mine, his = wire.rights(of_the_owner=False), wire.rights(of_the_owner=True)
    assert {name for name, on in mine.items() if on} == {"can_manage_chat", *community.RIGHTS} and set(community.RIGHTS) <= set(wire.ADMIN_RIGHTS)
    assert not mine["can_promote_members"] and not mine["is_anonymous"] and all(his[name] for name, on in mine.items() if on)


def test_a_message_of_the_group_says_where_it_goes() -> None:
    keyboard = wire.markup(Say(1, "x", choose_group="Crear el grupo"))
    assert keyboard is not None and keyboard["one_time_keyboard"] is True and keyboard["keyboard"][0][0]["request_chat"]["chat_is_forum"] is True
    assert wire.markup(Say(1, "x", clear=True)) == {"remove_keyboard": True}


def test_every_kind_of_the_day_is_one_the_table_takes_and_none_at_night() -> None:
    table = (ROOT / "migrations" / "versions" / "0208_telegram_group.py").read_text(encoding="utf-8")
    kinds = re.search(r"CHECK \(kind IN \(([^)]*)\)\)", table)
    assert kinds is not None and {k.strip(" '") for k in kinds.group(1).split(",")} == {kind for kind, *_ in jobs.EACH_DAY}
    assert all(since.hour >= 8 and until.hour <= 21 for _, since, until, _ in jobs.EACH_DAY)


# ── the migration ────────────────────────────────────────────────────────────────────

def load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("migration_group", ROOT / "migrations" / "versions" / "0208_telegram_group.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def render(direction: str) -> list[str]:
    said: list[str] = []
    module: Any = load()
    module.op = type("Op", (), {"execute": staticmethod(said.append)})
    getattr(module, direction)()
    return said


def test_the_migration_adds_three_tables_and_nothing_of_what_is_written() -> None:
    m = load()
    assert (m.revision, m.down_revision) == ("0208", "0207")
    sql = " ".join(render("upgrade"))
    assert sql.count("CREATE TABLE") == 3
    for word in ("INSERT", "UPDATE ", "DROP TABLE", "first_name", "username", "text_body", "user_id"):
        assert word not in sql, word


def test_the_downgrade_never_loses_the_group() -> None:
    down = render("downgrade")
    assert "RAISE EXCEPTION" in down[1] and "customer.telegram_group)" in down[1] and len([s for s in down if s.startswith("DROP TABLE")]) == 3


def test_grants_sql_names_the_tables() -> None:
    grants = (ROOT / "deploy" / "vps" / "db" / "grants.sql").read_text(encoding="utf-8")
    assert "'customer.telegram_group:INSERT, UPDATE, DELETE', 'customer.telegram_group_members:INSERT, UPDATE, DELETE'," in grants
    assert "'customer.daily_challenges: SELECT (day)'," in grants, "the messenger never reads who is hidden"
