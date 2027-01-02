"""PrediGol's bot as the readers' help centre (UX-605), with neither a database nor a net: what it understands, its accounts, who shows a match, its words and its
migration (0217). What each door reads and says is in tests/integration/test_bot_doors_ux605."""

from __future__ import annotations

import importlib.util
import re
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from types import ModuleType

import pytest

from fbi.api import bot
from fbi.api.bot import asked, football, menu, sums, tv
from fbi.api.bot import turn as turns
from fbi.api.bot.texts import EN, ES
from fbi.customer.bot_help import fold

ROOT = Path(__file__).resolve().parents[2]


# ── its buttons ──────────────────────────────────────────────────────────────────────

def test_every_way_in_leads_to_a_button_there_is() -> None:
    known = bot.DOES.keys()
    assert {to for _, to in menu.DOORS} <= known and {to.partition(":")[0] for to in menu.TOPICS.values()} <= known
    assert set(bot.COMMANDS.values()) <= known
    assert {data.partition(":")[0] for table in (asked.SAYS, asked.OWN) for data, _ in table} <= known
    assert set(turns.DOOR_OF.values()) <= set(turns.DOORS), "each one is counted in a door there is"
    # what a link of Telegram may carry, and never mistaken for the code that links an account
    assert all(re.fullmatch(r"[a-z]{1,20}", t) for t in menu.TOPICS) and all(not re.fullmatch(r"[A-Za-z0-9_-]{43}", menu.TOPIC + t) for t in menu.TOPICS)


def test_two_things_cannot_be_one_button() -> None:
    with pytest.raises(ValueError, match="two things"):
        turns.does("m")(lambda *_: None)


def test_the_ids_a_button_carries_are_numbers_or_nothing() -> None:
    assert turns.ids("12,7") == [12, 7] and turns.ids("x,²,,-1," + "9" * 30) == [] and turns.ids("") == []


# ── its words ────────────────────────────────────────────────────────────────────────

def test_the_two_languages_say_the_same_things_with_the_same_gaps() -> None:
    assert ES.keys() == EN.keys()
    for name in ES:
        assert set(re.findall(r"\{(\w+)\}", ES[name])) == set(re.findall(r"\{(\w+)\}", EN[name])), name
        assert ES[name].strip() and EN[name].strip(), name


def test_it_never_says_who_the_data_comes_from_nor_how_the_house_is_made() -> None:
    said = fold(" ".join([*ES.values(), *EN.values()]))
    for word in ("proveedor", "provider", "api", "base de datos", "database", "servidor", "server", "ticket", "webhook", "token", "sombra", "shadow", "backend"):
        assert not re.search(rf"\b{word}\b", said), word


def test_it_recommends_nothing() -> None:
    said = fold(" ".join(ES.values()))
    for word in ("te recomendamos", "apuesta segura", "apuestale", "fija del dia", "gana seguro", "sin riesgo"):
        assert word not in said, word


# ── what people write ────────────────────────────────────────────────────────────────

def door(text: str) -> str | None:
    """What a message is about by its words alone: the first of the table that fits."""
    plain = " ".join(re.split(r"[^a-z0-9'ñ/.,+$-]+", fold(text))).strip()
    return next((data for data, r in asked.SAYS if r.search(plain)), None)


@pytest.mark.parametrize(("text", "to"), [
    ("Alguien entró a mi cuenta", "ac.w"), ("me hackearon", "ac.w"), ("somebody got into my account", "ac.w"),
    ("Ya consigné y nada", "s.p"), ("¿vieron mi pago?", "s.p"), ("ya pagué", "s.p"), ("hice la transferencia ayer", "s.p"), ("I already paid", "s.p"), ("¿en qué va mi pago?", "s.p"),
    ("no me llegan los avisos", "n.q"), ("las notificaciones no me suenan", "n.q"), ("I don't get any notifications", "n.q"),
    ("cómo activo los avisos", "n.a"), ("quiero recibir notificaciones", "n.a"), ("turn on alerts", "n.a"),
    ("no me carga la página", "t.p"), ("la app no abre", "t.p"), ("se cayó predigol?", "t.p"), ("pantalla en blanco", "t.p"), ("no carga nada", "t.p"), ("is the site down?", "t.p"),
    ("¿por dónde empiezo?", "m.1"), ("soy nuevo", "m.1"), ("where do I start", "m.1"),
    ("esto es serio o es una estafa?", "v.s"), ("¿es confiable?", "v.s"), ("is this legit?", "v.s"),
    ("cómo voy en la polla", "j.p"), ("la polla", "j.p"), ("how am I doing in my pool", "j.p"),
    ("el reto", "j.r"), ("quién acierta más", "j.v"), ("cómo voy", "y"), ("mis picks", "y"), ("cómo quedó mi parlay", "y"),
    ("¿por qué no hay picks hoy?", "p"), ("xq no hay picks", "p"), ("cómo se lee un pick", "l.5"), ("quiero aprender", "l"), ("enséñame", "l"),
    ("quiero hacer una pausa", "cu.p"), ("me quiero autoexcluir", "cu.x"), ("mis dispositivos", "ac.d"), ("me equivoqué de correo", "f:faq:change_email"),
    ("mi cuenta", "ac"), ("mis avisos", "n"), ("calculadora", "q"), ("diccionario", "l.d"), ("¿qué hay de nuevo?", "l.n")])
def test_said_in_many_ways_it_is_one_thing(text: str, to: str) -> None:
    assert door(text) == to


@pytest.mark.parametrize("text", [
    "cuándo juega nacional", "hola", "gracias", "qué es un pick", "qué es una cuota", "cómo pago", "¿cuánto cuesta la membresía?", "quiero cancelar", "¿es legal apostar en Colombia?",
    "la alineación de junior", "¿dónde juega el Real Madrid?", "tabla de la liga betplay", "cambiar mi contraseña", "me gusta la página", "qué casas de apuestas tienen"])
def test_and_what_is_something_else_is_left_for_the_rest(text: str) -> None:
    assert door(text) is None


def test_a_trouble_with_money_and_a_mistake_in_a_match() -> None:
    for text in ("pagué dos veces", "me cobraron doble", "consigne 2 veces", "quiero un reembolso", "I was charged twice"):
        assert asked.TWICE.search(fold(text)), text
    for text in ("el gol de junior no fue de moreno", "el marcador de millonarios está mal", "la alineación está equivocada", "the score is wrong"):
        assert asked.MISTAKE.search(fold(text)) and asked.OF_A_MATCH.search(fold(text)), text
    assert not asked.TWICE.search("cuando juegan los dos") and not asked.OF_A_MATCH.search("mi correo esta mal")


# ── its accounts ─────────────────────────────────────────────────────────────────────

def one(text: str) -> tuple[str, list[str], int | None] | None:
    s = sums.read(text)
    return None if s is None else (s.kind, [str(o.normalize()) for o in s.odds], None if s.stake is None else int(s.stake))


@pytest.mark.parametrize(("text", "sum_"), [
    ("20 mil a 1.85", ("pays", ["1.85"], 20_000)), ("50 a 1.85", ("pays", ["1.85"], 50)), ("¿cuánto paga una cuota de 1,85 con 20.000?", ("pays", ["1.85"], 20_000)),
    ("cuanto me pagan si meto 50 mil a 2.10", ("pays", ["2.1"], 50_000)), ("$20.000 a 3", ("pays", ["3"], 20_000)), ("2 mil 500 a 1.9", ("pays", ["1.9"], 2_500)),
    ("1,5 millones a 1.2", ("pays", ["1.2"], 1_500_000)), ("20k a 1.85", ("pays", ["1.85"], 20_000)), ("10 lucas a 2.5", ("pays", ["2.5"], 10_000)),
    ("1.5 x 1.8 x 2", ("parlay", ["1.5", "1.8", "2"], None)), ("10 mil a 1.5 x 1.8 x 2", ("parlay", ["1.5", "1.8", "2"], 10_000)), ("1.5 1.8 2", ("parlay", ["1.5", "1.8", "2"], None)),
    ("-110", ("odds", ["1.909090909090909090909090909"], None)), ("+150", ("odds", ["2.5"], None)), ("5/2", ("odds", ["3.5"], None)), ("1.85", ("odds", ["1.85"], None)),
    ("cuota 2", ("odds", ["2"], None)), ("1.500", ("odds", ["1.5"], None)), ("margen 1.90 1.90", ("margin", ["1.9", "1.9"], None)),
    ("cuánto se queda la casa 2.10 3.30 3.60", ("margin", ["2.1", "3.3", "3.6"], None)), ("how much would 20 thousand pay at 1.85", ("pays", ["1.85"], 20_000))])
def test_a_sum_is_read_however_it_is_written(text: str, sum_: tuple[str, list[str], int | None]) -> None:
    assert one(text) == sum_


@pytest.mark.parametrize("text", [
    "2-1", "nacional 2-1 junior", "3016355952", "mi pregunta es la 14", "cuando juega el 23 de enero", "pagué 150000 el lunes", "2", "150000", "a qué hora es el partido de las 8.20",
    "el 1.85 de nacional es bueno?", "0.5", "1 x 2", "20 mil", "1.85 con 20 mil y 30 mil", "", "x", "hace 3 dias pague", "100000000000 a 2", "margen 1.90", "+20"])
def test_what_is_not_a_sum_is_not_answered_with_one(text: str) -> None:
    assert one(text) is None


def test_the_accounts_are_right() -> None:
    assert [sums.american(Decimal(o)) for o in ("1.91", "2.50", "2.00", "1.50", "11")] == [-110, 150, 100, -200, 1000]
    assert [str(sums.of_american(x).quantize(Decimal("0.01"))) for x in ("-110", "+150", "-200", "+100")] == ["1.91", "2.50", "1.50", "2.00"]
    assert [sums.fraction(Decimal(o)) for o in ("2.50", "1.50", "3.50", "1.91")] == ["3/2", "1/2", "5/2", "10/11"]


# ── who shows a match ────────────────────────────────────────────────────────────────

def test_a_channel_is_said_only_while_it_holds() -> None:
    found = tv.where(39, datetime(2026, 12, 30, 15, tzinfo=UTC))
    assert found is not None and "ESPN" in found.on and found.how == "all"
    assert tv.where(39, datetime(2040, 1, 1, tzinfo=UTC)) is None, "its rights ended"
    assert tv.where(13, datetime(2026, 12, 30, tzinfo=UTC)) is None or tv.where(13, datetime(2027, 3, 1, tzinfo=UTC)) is not None
    assert tv.where(999_999, datetime(2026, 12, 30, tzinfo=UTC)) is None


def test_the_leagues_people_name_are_ones_it_follows() -> None:
    assert all(name == fold(name) for name in football.LEAGUES), "as they are looked for: without accents nor capitals"


# ── the migration ────────────────────────────────────────────────────────────────────

def load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("migration_0217", ROOT / "migrations" / "versions" / "0217_bot_days.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Recorder:
    def __init__(self) -> None:
        self.statements: list[str] = []

    def execute(self, sql: str) -> None:
        self.statements.append(sql)


def render(direction: str) -> list[str]:
    module, recorder = load(), Recorder()
    vars(module)["op"] = recorder
    getattr(module, direction)()
    return recorder.statements


def test_the_migration_adds_a_table_of_figures_that_knows_nobody() -> None:
    m = load()
    assert (m.revision, m.down_revision) == ("0217", "0216")
    first, create = render("upgrade")
    assert first == render("downgrade")[0] == "SET LOCAL lock_timeout = '10s'"
    assert create.count("CREATE TABLE") == 1 and "REFERENCES" not in create, "no column leads to a person"
    assert set(m.TOPICS) == set(turns.DOORS), "the doors the bot counts, and no other"
    assert not re.search(r"\b(user_id|chat_id|text_said|message)\b", create)


def test_who_may_touch_it() -> None:
    grants = (ROOT / "deploy" / "vps" / "db" / "grants.sql").read_text(encoding="utf-8")
    assert "'customer.bot_days:INSERT, UPDATE'," in grants or "customer.bot_days: INSERT, UPDATE" in grants
