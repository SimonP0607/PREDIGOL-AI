"""The owner's bot, in one voice (UX-603; the board he approved on 30 Dec 2026): its words, the message of the day's picks, his week, what he can ask and who it listens to."""

from __future__ import annotations

import json
import threading
import time
from collections import Counter
from contextlib import nullcontext
from datetime import date, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace
from typing import Any

import httpx
import pytest

from fbi.notify import service, week, words
from fbi.ops.owner_parlays import Leg, Parlay
from fbi.ownerbot import finish, listen, menu, picks_day, reports
from fbi.picks.ideas import day as page

NB = "\u00a0"
DAY = date(2027, 1, 16)


def said(text: str) -> str:
    return text.replace(NB, " ")


def at(hour: int, minute: int = 0, *, day: int = 16) -> datetime:
    """An hour of his, in Bogotá."""
    return datetime(2027, 1, day, hour, minute, tzinfo=words.ZONE)


# ── the words ────────────────────────────────────────────────────────────────────────────────────────────────────────────


def test_the_hours_are_said_as_a_person_says_them() -> None:
    assert [said(words.the_hour(at(h, m))) for h, m in ((14, 10), (13, 5), (1, 0), (12, 0), (0, 20))] == [
        "las 2:10 p. m.", "la 1:05 p. m.", "la 1:00 a. m.", "las 12:00 m.", "las 12:20 a. m."]
    now = at(15)
    assert [said(words.when(x, now)) for x in (at(14, 10), at(23, day=15), at(9, day=17), at(9, day=3))] == [
        "las 2:10 p. m.", "ayer a las 11:00 p. m.", "mañana a las 9:00 a. m.", "el 3 de enero a las 9:00 a. m."]
    assert said(words.span(at(14, 10), at(14, 22))) == "de 2:10 a 2:22 p. m." and said(words.span(at(11, 50), at(12, 20))) == "de 11:50 a. m. a 12:20 p. m."
    assert said(words.span(at(23, 50, day=15), at(0, 20))) == "desde el 15 de enero a las 11:50 p. m. hasta el 16 de enero a las 12:20 a. m."
    assert [words.lasted(timedelta(minutes=m)) for m in (0, 14, 60, 125, 1500)] == ["1 minuto", "14 minutos", "1 hora", "2 horas y 5 minutos", "1 día y 1 hora"]
    assert words.sentence("Desde las 2:10 p. m.") == "Desde las 2:10 p. m." and words.sentence("Ninguna") == "Ninguna."


def test_money_and_units() -> None:
    assert said(words.pesos(Decimal(150000))) == "$ 150.000" and said(words.pesos(Decimal("1250000.4"))) == "$ 1.250.000"
    assert [said(words.dollars(Decimal(x))) for x in ("186.4", "0.4", "0")] == ["US$ 186", "US$ 0,40", "US$ 0"]
    assert [words.units(Decimal(x)) for x in ("1.84", "-1.2", "0")] == ["+1,84 unidades", "\u22121,20 unidades", "0,00 unidades"]
    assert words.week_words(date(2027, 1, 11), date(2027, 1, 17)) == "Del 11 al 17 de enero"
    assert words.week_words(date(2026, 12, 28), date(2027, 1, 3)) == "Del 28 de diciembre al 3 de enero"


# ── a message that can be written again, and one that asks ───────────────────────────────────────────────────────────────


def _telegram(*answers: tuple[int, dict[str, Any]]) -> tuple[list[tuple[str, dict[str, Any]]], httpx.MockTransport]:
    asked: list[tuple[str, dict[str, Any]]] = []
    left = list(answers)

    def handler(request: httpx.Request) -> httpx.Response:
        asked.append((request.url.path.rsplit("/", 1)[1], json.loads(request.content)))
        code, body = left.pop(0)
        return httpx.Response(code, json=body)

    return asked, httpx.MockTransport(handler)


def test_a_message_keeps_its_number_and_is_written_again_with_it(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(service, "WEB_BASE", "https://predigol.example")
    asked, transport = _telegram((200, {"ok": True, "result": {"message_id": 77}}), (200, {"ok": True, "result": True}),
                                 (400, {"description": "Bad Request: message is not modified: …"}), (400, {"description": "message can't be edited"}), (400, {}))
    bot = service.TelegramChannel("123:x", "42", transport=transport)
    assert bot.send("t", "1. Junior\nQué hacer: nada", buttons=[[["Ver lo analizado", "ask:seen:2027-01-16"], ["Abrir", "/admin"]]], bold=("1. Junior", "Qué hacer:")) == 77
    assert asked[0][1]["text"] == "<b>t</b>\n\n<b>1. Junior</b>\n<b>Qué hacer:</b> nada", "what a line starts with, and not the whole of it"
    assert asked[0][1]["reply_markup"]["inline_keyboard"] == [[{"text": "Ver lo analizado", "callback_data": "seen:2027-01-16"}, {"text": "Abrir", "url": "https://predigol.example/admin"}]]
    bot.edit(77, "t", "otra")
    assert asked[1][0] == "editMessageText" and asked[1][1]["message_id"] == 77 and "disable_notification" not in asked[1][1]
    bot.edit(77, "t", "otra")  # the same words: Telegram refuses it, and nothing is wrong
    assert len(asked) == 3
    with pytest.raises(service.ChannelError) as refused:
        bot.edit(77, "t", "b")
    assert refused.value.again is False


def test_every_question_fits_in_what_telegram_takes() -> None:
    asks = [what for row in menu.MENU for _, what in row] + [what for _, what, _ in menu.COMMANDS] + [f"seen:{DAY.isoformat()}"]
    assert all(len(x.encode()) <= 64 for x in asks) and set(menu.WORDS.values()) >= {what for _, what, _ in menu.COMMANDS}


# ── the picks of the day ─────────────────────────────────────────────────────────────────────────────────────────────────


def pick(n: int, home: str, away: str, hour: int, says: str, odds: str, book: str, page: float, ended: str | None = None, score: tuple[int, int] | None = None) -> picks_day.Pick:
    return picks_day.Pick(n, n, home, away, at(hour, 20 if hour == 20 else 0), says, Decimal(odds), book, page, ended, score)


THREE = (pick(1, "Junior", "Nacional", 20, "Más de 2,5 goles", "1.92", "Bet365", .57), pick(2, "Milan", "Torino", 14, "Gana Milan", "1.75", "Betsson", .62),
         pick(3, "Genk", "Westerlo", 12, "Marcan los dos", "1.80", "Bwin", .60))
SEEN = picks_day.Matches(priced=72, read=58, gave=3, lacks=Counter({"price": 41, "data": 9, "doubt": 5}))


def test_the_message_of_the_picks_says_which_at_what_price_and_what_the_others_lacked() -> None:
    draft = picks_day.message(DAY, picks_day.Picks(THREE), SEEN)
    assert (draft.kind, draft.dedup_key, draft.title) == ("picks_day", "picks_day:2027-01-16", "Picks de hoy: 3")
    assert said(draft.body) == f"""De 72 partidos con cuotas, se analizaron 58 y 3 dieron un pick.

1. Junior {words.DASH} Nacional, 8:20 p. m.
Más de 2,5 goles, a 1,92 en Bet365
Probabilidad 57 %. La cuota pide 52 %.

2. Milan {words.DASH} Torino, 2:00 p. m.
Gana Milan, a 1,75 en Betsson
Probabilidad 62 %. La cuota pide 57 %.

3. Genk {words.DASH} Westerlo, 12:00 m.
Marcan los dos, a 1,80 en Bwin
Probabilidad 60 %. La cuota pide 56 %.

Los otros 55: 41 no pagaban lo suficiente, 5 quedaron en duda y 9 no tenían datos."""
    assert draft.payload["bold"] == [f"1. Junior {words.DASH} Nacional", f"2. Milan {words.DASH} Torino", f"3. Genk {words.DASH} Westerlo"]
    assert draft.payload["buttons"] == [[["Ver los picks", "/picks", "success"]], [["Ver lo analizado", "ask:seen:2027-01-16"]]] and "done" not in draft.payload


def test_it_fills_up_as_they_end_and_then_it_is_closed() -> None:
    a, b, _ = THREE
    genk = pick(3, "Genk", "Westerlo", 12, "Marcan los dos", "1.80", "Bwin", .60, "WIN", (2, 1))
    half = picks_day.message(DAY, picks_day.Picks((a, b, genk), evaluation=True), SEEN)
    assert half.title == "Picks de hoy: 3" and f"✅ Genk 2{words.DASH}1 Westerlo. Marcan los dos" in half.body and "2. Milan" in half.body, "each keeps its number"
    assert half.body.endswith("En evaluación: solo los ves tú.")
    milan = pick(2, "Milan", "Torino", 14, "Gana Milan", "1.75", "Betsson", .62, "LOSS", (1, 1))
    junior = pick(1, "Junior", "Nacional", 20, "Más de 2,5 goles", "1.92", "Bet365", .57, "WIN", (2, 1))
    over = picks_day.message(DAY, picks_day.Picks((junior, milan, genk)), SEEN)
    assert over.title == "Picks de hoy: 2 ganados y 1 perdido" and over.payload["done"] is True
    assert over.body == (f"✅ Genk 2{words.DASH}1 Westerlo. Marcan los dos\n❌ Milan 1{words.DASH}1 Torino. Gana Milan\n✅ Junior 2{words.DASH}1 Nacional. Más de 2,5 goles"), "by their hour"


def test_one_taken_back_before_its_match_is_said_and_many_are_cut_short() -> None:
    draft = picks_day.message(DAY, picks_day.Picks(THREE[:1], withdrawn=THREE[1:2]), picks_day.Matches(priced=1, read=1, gave=1))
    assert f"Se retiró antes del partido: Milan {words.DASH} Torino." in draft.body and draft.body.startswith("De 1 partido con cuotas, se analizó 1 y 1 dio un pick.")
    many = picks_day.message(DAY, picks_day.Picks(tuple(pick(i, f"A{i}", f"B{i}", 14, "Empate", "3.1", "Bwin", .4) for i in range(1, 12))), SEEN)
    assert "Y 3 más, en la página." in many.body and len(many.payload["bold"]) == picks_day.SHOWN


@pytest.mark.parametrize(("why", "lack"), [(["sin_razones", "precio_corto"], "price"), (["en_duda", "sin_razones"], "doubt"), (["sin_estadistica", "sin_buscar"], "data"),
                                           (["sin_estadistica", "sin_razones"], "reasons"), (["cifra_en_contra"], "reasons"), (["amistoso"], "reasons")])
def test_a_match_counts_once_by_the_idea_that_got_furthest(why: list[str], lack: str) -> None:
    """As the page counts them (``day.without``), in the four words of the message."""
    [w] = page.without([{"fixture_id": 1, "ideas": [{"idea": "abierto", "outcome": "sin_pick", "why_not": x} for x in why]}], [], [])
    assert picks_day.LACK_OF[w.code] == lack and w.matches == 1


def test_every_reason_of_the_catalogue_is_known_here() -> None:
    from typing import get_args

    from fbi.picks.ideas.catalogue import WhyNot

    assert set(picks_day.LACK_OF) == set(get_args(WhyNot)) and set(picks_day.LACK_OF.values()) == set(picks_day.LACKS)
    assert page.WITHDRAWN not in picks_day.LACK_OF, "a match whose pick was taken back is told by its name"


def test_a_pick_no_house_prices_now_is_told_without_a_price() -> None:
    alone = picks_day.Pick(1, 1, "Junior", "Nacional", at(14, 0), "Gana Junior", None, "", .52)
    body = picks_day.message(DAY, picks_day.Picks((alone,)), SEEN).body
    assert "Gana Junior\nProbabilidad 52 %.\n" in body and "La cuota pide" not in body and "None" not in body


# ── his morning and his week ─────────────────────────────────────────────────────────────────────────────────────────────


def test_a_day_without_picks_says_why_and_which_came_closest() -> None:
    near = picks_day.Near(f"Junior {words.DASH} Nacional", "Más de 2,5 goles", Decimal("1.80"), Decimal("1.86"))
    seen = picks_day.Matches(priced=49, read=47, lacks=Counter({"price": 39, "data": 6, "doubt": 2}), near=near)
    assert finish.picks_lines(picks_day.Picks(), seen) == [
        "No hubo picks. De 47 partidos analizados, 39 no pagaban lo suficiente, 2 quedaron en duda y 6 no tenían datos",
        f"El que más cerca estuvo: Junior {words.DASH} Nacional, más de 2,5 goles. Pagaba 1,80 y tenía que pagar 1,86"]
    ended = tuple(pick(i, "A", "B", 14, "x", "2", "B", .5, e) for i, e in enumerate(("WIN", "WIN", "LOSS")))
    assert finish.picks_lines(picks_day.Picks(ended), seen) == ["Se analizaron 47 partidos, de los 49 con cuotas", "3 picks: 2 ganados y 1 perdido"]
    assert finish.picks_lines(picks_day.Picks(ended[:1], evaluation=True), picks_day.Matches()) == ["1 pick, en evaluación: ganado"]


def test_the_week_in_two_lines_each() -> None:
    days = [picks_day.Picks((pick(1, "A", "B", 14, "x", "1.92", "B", .5, "WIN"), pick(2, "A", "B", 14, "x", "1.80", "B", .5, "LOSS"))), picks_day.Picks(),
            picks_day.Picks((pick(3, "A", "B", 14, "x", "2.00", "B", .5, "PUSH"), pick(4, "A", "B", 14, "x", "2.00", "B", .5, "HALF_WIN")))]
    assert finish.week_picks(days) == ["4: 1 ganado, 1 medio ganado, 1 perdido y 1 devuelto", "+0,42 unidades"]
    assert finish.week_picks([picks_day.Picks()]) == ["No hubo picks"]

    def parlay(status: str, units: str | None, *legs: str) -> Parlay:
        return Parlay(1, at(10, day=12), status, None if units is None else Decimal(units), tuple(Leg("OU_FT", Decimal("1.5"), x) for x in legs))

    made = [parlay("WON", "1.80", "WIN", "WIN"), parlay("LOST", "-1", "WIN", "LOSS"), parlay("LOST", "-1", "LOSS", "LOSS"), parlay("LOST", "-1", "LOSS", "WIN", "WIN")]
    assert finish.parlay_lines(made, date(2027, 1, 11), date(2027, 1, 17)) == ["4: 1 ganado y 3 perdidos, \u22121,20 unidades", "2 se cayeron por una sola selección"]
    assert finish.parlay_lines(made, date(2027, 1, 4), date(2027, 1, 10)) == ["No hiciste ninguno"]
    kept = {"faults": 2, "longest_min": 14, "open": 0, "disk_pct": 61, "disk_until": f"{datetime.now(words.ZONE).year}-03-20"}
    assert finish.server_lines(kept) == ["2 fallas, la más larga de 14 minutos. Ninguna sigue abierta", "Disco al 61 %: alcanza hasta marzo"]
    assert finish.server_lines({"faults": 0}) == ["Ninguna falla"] and finish.server_lines({}) == []
    assert week.before(at(7, 5, day=18)) == (date(2027, 1, 11), date(2027, 1, 17)), "Monday tells the week that ended on Sunday"


def test_the_budget_says_where_the_month_is_heading_and_what_happens_when_it_is_over() -> None:
    def alert(scope: str, threshold: int, spent: str, kind: str = "month") -> dict[str, Any]:
        return {"scope": scope, "threshold": threshold, "month": date(2027, 1, 1), "spent_usd": Decimal(spent), "budget_usd": Decimal(200), "kind": kind, "created_at": at(12, day=22)}

    near = service.budget_draft(alert("production", 85, "170"), heading=Decimal("226"))
    assert (near.title, near.dedup_key) == ("IA: vas en el 85 % del mes", "ai_budget:2027-01:85")
    assert said(near.body) == "US$ 170 de US$ 200, y faltan 9 días. A este ritmo cerraría en US$ 226.\n\nAl llegar al 100 % se deja de analizar hasta el 1 de febrero."
    out = service.budget_draft(alert("production", 100, "200"), heading=Decimal("226"))
    assert out.title == "IA: se acabó el dinero del mes" and said(out.body) == "US$ 200 de US$ 200.\n\nNo se analiza ningún partido más hasta el 1 de febrero."
    exa = service.budget_draft(alert("exa", 100, "35"))
    assert exa.title == "Se acabó el dinero de las búsquedas del mes" and "hasta el 1 de febrero" in exa.body and exa.dedup_key == "ai_budget:2027-01:exa:month:100"
    assert [t for t in (50, 70, 85, 95, 100) if service.at_once(alert("production", t, "1"))] == [50, 85, 100]
    assert [t for t in (50, 95, 100) if service.at_once(alert("exa", t, "1"))] == [100] and not service.at_once(alert("production", 100, "1", "projection"))


# ── what he can ask, and who is listened to ──────────────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(("text", "what"), [("/menu", "menu"), ("/start", "menu"), ("¿Cómo van los LECTORES?", "readers"), ("/picks", "picks"), ("hoy", "today"), ("día", "today"),
                                            ("búsquedas", "searches"), ("¿qué fallas hay?", "system"), ("hola", "unknown"), ("", "unknown")])
def test_a_word_is_enough(text: str, what: str) -> None:
    assert menu.heard(text) == what


def _update(**over: Any) -> dict[str, Any]:
    chat = {"id": 42, "type": "private"}
    return {"update_id": 9, "message": {"chat": chat, "from": {"id": 42}, "date": int(time.time()), "text": "picks", **over}}


def test_only_his_own_chat_is_heard() -> None:
    now = time.time()
    assert listen.asked(_update(), "42", at=now) == ("picks", None)
    touched: dict[str, Any] = {"update_id": 9, "callback_query": {"id": "7", "from": {"id": 42}, "data": "seen:2027-01-16", "message": {"chat": {"id": 42, "type": "private"}, "date": 0}}}
    assert listen.asked(touched, "42", at=now) == ("seen:2027-01-16", "7"), "a button of an old message still answers"
    for stranger in (_update(chat={"id": 43, "type": "private"}), _update(**{"from": {"id": 43}}), _update(chat={"id": 42, "type": "group"}), {"update_id": 9}, _update(date=int(now) - 3600),
                     {"update_id": 9, "callback_query": {**touched["callback_query"], "from": {"id": 43}}}):
        assert listen.asked(stranger, "42", at=now) is None


def test_a_turn_answers_him_passes_over_the_rest_and_sends_what_waits(monkeypatch: pytest.MonkeyPatch) -> None:
    waited: list[int] = []
    monkeypatch.setattr(menu, "answer", lambda conn, what, at: menu.Answer(f"«{what}»", "cuerpo", [menu.BACK]))
    monkeypatch.setattr(service, "send_queued", lambda conn, bot, at, report, hands: waited.append(1))
    mine, other = _update(), {**_update(chat={"id": 43, "type": "private"}), "update_id": 10}
    asked, transport = _telegram((200, {"ok": True, "result": [mine, other]}), (200, {"ok": True, "result": {"message_id": 5}}), (200, {"ok": True, "result": []}))
    bot = listen.Ears("123:x", "42", transport=transport)
    conn = SimpleNamespace(commit=lambda: None)
    after = listen.turn(lambda: nullcontext(conn), bot, "42", None, wait=0)  # type: ignore[arg-type]
    assert after == 10 and waited == [1] and [m for m, _ in asked] == ["getUpdates", "sendMessage"], "one answer, to him"
    assert "offset" not in asked[0][1] and asked[0][1]["allowed_updates"] == ["message", "callback_query"]
    assert asked[1][1]["chat_id"] == "42" and asked[1][1]["disable_notification"] is True, "he has just asked: it makes no sound"
    listen.turn(lambda: nullcontext(conn), bot, "42", after, wait=0)  # type: ignore[arg-type]
    assert asked[2][1]["offset"] == 11, "asking for what comes next is what says the others were heard"


def test_a_group_is_never_listened_to_and_without_a_key_there_is_no_bot(monkeypatch: pytest.MonkeyPatch) -> None:
    listen.listen(lambda: nullcontext(None), token="123:x", chat_id="-100123", stop=threading.Event())  # type: ignore[arg-type]
    for token in ("", "not-here"):
        monkeypatch.setenv("FBI_TELEGRAM_BOT_TOKEN", token)
        monkeypatch.setenv("FBI_TELEGRAM_CHAT_ID", "42")
        assert listen.start(lambda: nullcontext(None), stop=threading.Event()) is None  # type: ignore[arg-type]


def test_the_worker_starts_even_if_the_bot_cannot(monkeypatch: pytest.MonkeyPatch) -> None:
    import apps.worker.scheduler as scheduler

    tried: list[threading.Event] = []

    def broken(connect: Any, *, stop: threading.Event) -> None:
        tried.append(stop)
        raise RuntimeError("no more threads")

    monkeypatch.setattr(listen, "start", broken)
    deaf = threading.Event()
    scheduler._owner_bot(deaf)
    assert tried == [deaf]


# ── the long reports, in his words ───────────────────────────────────────────────────────────────────────────────────────

OURS = ("sombra", "stake", "Kelly", "C-17", "D8", "sobre", "pasada", "nivel", "liquidad", "calibr", "Exa", "Claude", "v1")


def test_the_searches_of_a_day_are_said_without_the_names_of_the_system() -> None:
    from fbi.ai.exa_cuts import CutNotice, DayReport, GeneralNews, Line

    line = Line(1, "Liga BetPlay", "Junior", "Nacional", at(20, 20), "A", "sobre de Exa agotado")
    report = DayReport(DAY, 49, 48, (line,), 0, 0, Decimal("1.20"), refreshed=23, no_refresh=(line,) * 6, today=DAY + timedelta(days=1), general=GeneralNews(4, 0, Decimal("0.1")))
    text = said(reports.searches(report))
    assert text.startswith("Ayer, PrediGol buscó noticias de 48 de los 49 partidos con cuotas.\n23 se volvieron a mirar antes de empezar y 6 no, porque se acababa el dinero del día.\n"
                           "Uno se quedó sin buscar, porque se acabó el dinero.\nCostó US$ 1,20. Con US$ 0,03 más habrían entrado todos.\nAdemás miró las noticias generales 4 veces.")
    assert f"Sin buscar\n• Junior {words.DASH} Nacional, Liga BetPlay, 8:20 p. m." in text and not [w for w in OURS if w in text]
    title, body = reports.cut(CutNotice(at(15), "day_cap", Decimal(2), Decimal(2), Decimal(35), Decimal(20), (line,) * 18))
    assert (title, body) == ("Se acabó el cupo de búsquedas de hoy", "18 partidos se analizan sin noticias nuevas. Mañana vuelve solo.")


def test_the_units_in_trial_are_compared_in_two_lines() -> None:
    from fbi.ops.owner_stakes import MIN_LINES, Line

    lines = [Line(1, DAY, "pick", Decimal("1.92"), Decimal("0.5"), ((Decimal("1.92"), "win"),), True), Line(2, DAY, "pick", Decimal("2"), Decimal("0.25"), ((Decimal("2"), "loss"),), True)]
    text = reports.stakes(lines, date(2027, 1, 11), date(2027, 1, 17))
    assert "Del 11 al 17 de enero\n• 2 terminados\n• Siempre una unidad: \u22120,08 unidades\n• Según lo claro que lo ve: +0,21 unidades" in text
    assert not [w for w in OURS if w in text] and text.endswith(f"hacen falta {MIN_LINES} terminados para sacar una conclusión.")
    assert reports.stakes([], date(2027, 1, 11), date(2027, 1, 17)).endswith("Todavía no ha terminado ninguno.")


def test_the_competitions_to_review_are_counted_by_name() -> None:
    from fbi.competitions.card import WatchItem

    items = [WatchItem(39, "Premier League", "England", "entry_due", "", 0), WatchItem(239, "Primera A", "Colombia", "entry_due", "", 3),
             WatchItem(239, "Primera A", "Colombia", "no_sheet", "", 3), WatchItem(0, "Lo que falta", None, "review_planned", "", 0)]
    assert reports.to_review(items) == {"Primera A (Colombia)": 2, "Premier League (Inglaterra)": 1}
    assert "• Primera A (Colombia): 2 cosas\n• Premier League (Inglaterra)\n\nEs trabajo de Intelligence. No tienes que hacer nada." in reports.competitions(items)


def test_the_readings_with_a_date_are_told_from_their_day() -> None:
    from fbi.competitions.card import WatchItem

    dated = WatchItem(239, "Colombia, Liga BetPlay 2027", None, "review_planned", "hace falta antes del 22-01-2027: el reglamento, en la página de la Dimayor", 0)
    assert reports.planned([dated]) == ["Colombia, Liga BetPlay 2027, hace falta antes del 22 de enero"], "what to read there is Intelligence's"
    assert reports.competitions([dated]) == ("Reglamentos por leer\n• Colombia, Liga BetPlay 2027, hace falta antes del 22 de enero\n\n"
                                             "Es trabajo de Intelligence. No tienes que hacer nada.")
    assert reports.competitions([]) == "Ninguna competición por revisar."
