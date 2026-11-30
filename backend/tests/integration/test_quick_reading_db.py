"""RP-7.2 against a real database: every match with a plan has its quick reading in the two languages, clean by its own control; what a
reading says of a team is what the tables count; the review sheet takes the next matches in kick-off order, never chosen, with the facts of
each line; and all of it runs in a read-only transaction."""

from __future__ import annotations

import json
import re
from datetime import timedelta

import psycopg
import pytest
from scripts import ia_content_plan as script

from fbi.chronicle import plan_v2, plan_v2_report
from fbi.chronicle import plan_v2_inputs as inputs
from fbi.chronicle import quick_reading as qr

from .test_plan_v2_inputs_db import (  # noqa: F401
    AT,
    WRITTEN,
    League,
    league,
    loaded,
    quotes,
    recount,
    with_figures,
    with_prices,
)

pytestmark = pytest.mark.integration


def test_every_plan_has_its_quick_reading_and_every_reading_is_clean(league: League, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    with_figures(monkeypatch, {league.soon: (0.24, 0.26, 0.50)})
    with_prices(monkeypatch, {league.soon: quotes()})
    r = plan_v2_report.report(league.db, at=AT)
    assert (r["matches"], r["plans"], r["version"]) == (2, 2, "plan-v2-report-v2")
    assert r["readings"] == {"version": "quick-reading-v1", "written": 2, "clean": {"es": 2, "en": 2}, "problems": []}
    text = script.render(r)
    assert "Lectura rápida (quick-reading-v1): escrita para 2 planes. Sin ningún reparo de su propio control: 2 en español y 2 en inglés." in text
    json.dumps(r)


def test_a_reading_its_control_objects_to_is_counted_and_named_never_passed_as_clean(league: League, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    real = qr.check

    def fussy(reading: qr.Reading, plan: plan_v2.Plan) -> list[str]:
        found = real(reading, plan)
        return [*found, "a_favor: a number no fact gives (99)"] if (reading.lang, plan.fixture_id) == ("en", league.tomorrow) else found
    monkeypatch.setattr(qr, "check", fussy)
    r = plan_v2_report.report(league.db, at=AT, focus=inputs.FOCUS_NONE)
    assert r["readings"]["written"] == 2 and r["readings"]["clean"] == {"es": 2, "en": 1}
    assert r["readings"]["problems"] == [{"fixture_id": league.tomorrow, "lang": "en", "problems": ["a_favor: a number no fact gives (99)"]}]
    assert f"  Partido {league.tomorrow} (en): a_favor: a number no fact gives (99)" in script.render(r)
    assert "Sin ningún reparo de su propio control: 2 en español y 1 en inglés." in script.render(r)
    shown = script.run(league.db, at=AT, days=2, focus=inputs.FOCUS_NONE, fixture=league.tomorrow, asked=None)
    assert shown["reading_problems"] == {"es": [], "en": ["a_favor: a number no fact gives (99)"]}
    assert "REPAROS DE SU CONTROL: a_favor: a number no fact gives (99)" in script.render_one(shown)
    sheet = plan_v2_report.sheet(league.db, at=AT, focus=inputs.FOCUS_NONE)
    assert "**Reparos del control automático (en):** a_favor: a number no fact gives (99)" in script.render_sheet(sheet)


def test_a_match_whose_reading_cannot_be_written_is_counted_and_named_and_the_others_go_on(league: League, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    real = qr.both

    def breaks(plan: plan_v2.Plan) -> dict[str, qr.Reading]:
        if plan.fixture_id == league.soon:
            raise KeyError("a trend with no sentence")
        return real(plan)
    monkeypatch.setattr(qr, "both", breaks)
    r = plan_v2_report.report(league.db, at=AT, focus=inputs.FOCUS_NONE)
    assert (r["matches"], r["plans"], r["failed"]) == (2, 1, [{"fixture_id": league.soon, "error": "KeyError"}])
    assert r["readings"]["written"] == 1 and r["readings"]["clean"] == {"es": 1, "en": 1}, "the other match is read all the same"
    assert f"No se pudo construir el plan ni escribir la lectura de: {league.soon} (KeyError)" in script.render(r)
    sheet = plan_v2_report.sheet(league.db, at=AT, focus=inputs.FOCUS_NONE)
    assert sheet["matches"][0] == {"fixture_id": league.soon, "error": "KeyError"}, "named in its place: the sheet is never a chosen one"
    assert sheet["matches"][1]["fixture_id"] == league.tomorrow and len(sheet["matches"][1]["lines"]) == 4
    md = script.render_sheet(sheet)
    assert f"## 1. Partido {league.soon}: no se pudo escribir su lectura (KeyError)" in md and "## 2. Club EA 4 - Club EA 5 (Liga EA)" in md
    assert md.count("¿algo sin hecho? [ ] no  [ ] sí: ") == 4
    json.dumps(sheet)
    real_load = inputs.load
    monkeypatch.setattr(inputs, "load", lambda conn, fixture_id, **kw: None if fixture_id == league.tomorrow else real_load(conn, fixture_id, **kw))
    gone = plan_v2_report.sheet(league.db, at=AT, focus=inputs.FOCUS_NONE)
    assert gone["matches"][1] == {"fixture_id": league.tomorrow, "error": "no_fixture"} and gone["with_market"] == 2


def test_what_a_reading_says_of_a_team_is_what_the_tables_count(league: League, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    with_figures(monkeypatch, {league.soon: (0.24, 0.26, 0.50)})
    with_prices(monkeypatch, {league.soon: quotes()})
    got = loaded(league, league.soon, focus=inputs.FOCUS_LIKELIEST)
    plan = plan_v2.build(got.input)
    es, en = qr.write(plan, "es"), qr.write(plan, "en")
    assert qr.check(es, plan) == [] and qr.check(en, plan) == []
    assert es.lines[0].text == "Selección: victoria de Club EA 3. La estimamos en unas 5 de cada 10 ocasiones."
    assert en.lines[0].text == "Selection: Club EA 3 win. We estimate it happens about 5 in 10 times."
    by = plan.by_id()
    named = [by[f] for line in es.lines for f in line.facts if f in by and by[f].kind == "stat.trend"]
    assert named, "with the results spread as they are, the reading names a trend"
    venue_of = {"all": None, "home": "home", "away": "away"}
    for item in named:
        p = item.params
        line = next(x for x in es.lines if item.id in x.facts)
        assert f"{p['hits']} de {p['n']} partidos" in line.text and f"en su liga pasa en {p['league_pct']} de cada 100" in line.text
        assert item.known_at == WRITTEN and str(p["team"]) in ("Club EA 2", "Club EA 3")
        if p["key"] == "win":
            assert (p["hits"], p["n"]) == recount(league, int(item.id.split(":")[1]), venue=venue_of[str(p["context"])]), item.id
    info = es.line("informacion").text
    assert "referencia de precio de 3 casas (cuota justa " in info and "no consta si se buscaron noticias para este partido" in info
    assert info.endswith("no es una recomendación.") and "alineaciones" not in info, "without a packet nothing says the line-ups are unknown"
    league.covered(league.soon, at=AT - timedelta(hours=2), searched=False, kind="none")
    again = qr.write(plan_v2.build(loaded(league, league.soon, focus=inputs.FOCUS_LIKELIEST).input), "es")
    assert "sin búsqueda de noticias para este partido" in again.line("informacion").text, "the register says it was not searched: the line says so"


def test_one_matchs_answer_brings_its_quick_reading_in_both_languages(league: League, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    with_figures(monkeypatch, {league.soon: (0.24, 0.26, 0.50)})
    shown = script.run(league.db, at=AT, days=2, focus=inputs.FOCUS_LIKELIEST, fixture=league.soon, asked=None)
    assert set(shown["readings"]) == {"es", "en"} and shown["reading_problems"] == {"es": [], "en": []}
    assert [x["code"] for x in shown["readings"]["es"]["lines"]] == list(qr.LINES) and shown["readings"]["es"]["plan_hash"] == shown["hash"]
    text = script.render_one(shown)
    assert "Lectura rápida (quick-reading-v1, es):" in text and "Quick reading (quick-reading-v1, en):" in text
    assert "  Selección: victoria de Club EA 3." in text and "  Selection: Club EA 3 win." in text and "REPAROS" not in text
    plain = script.run(league.db, at=AT, days=2, focus=inputs.FOCUS_NONE, fixture=league.tomorrow, asked=None)
    assert plain["readings"]["es"]["lines"][0]["text"] == "Lectura de Club EA 4 - Club EA 5: describe el partido, sin selección."
    json.dumps(shown)


def test_the_review_sheet_takes_the_next_matches_in_kick_off_order_and_never_chooses(league: League, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    with_figures(monkeypatch, {league.soon: (0.24, 0.26, 0.50), league.tomorrow: (0.60, 0.22, 0.18)})
    with_prices(monkeypatch, {league.soon: quotes()})
    sheet = plan_v2_report.sheet(league.db, at=AT, days=2)
    assert (sheet["version"], sheet["reading_version"], sheet["asked"], sheet["with_market"]) == ("plan-v2-report-v2", "quick-reading-v1", 50, 2)
    assert [m["fixture_id"] for m in sheet["matches"]] == [league.soon, league.tomorrow], "in kick-off order"
    first = plan_v2_report.sheet(league.db, at=AT, days=2, limit=1)
    assert [m["fixture_id"] for m in first["matches"]] == [league.soon] and (first["asked"], first["with_market"]) == (1, 2)
    for m in sheet["matches"]:
        assert [x["code"] for x in m["lines"]] == list(qr.LINES) and m["problems"] == {"es": [], "en": []} and len(m["hash"]) == 64
        assert all(x["es"] and x["en"] for x in m["lines"])
        for line in m["lines"]:
            for fact in line["facts"]:
                assert fact["id"] and fact.get("source"), "every fact a line names comes with where it is from"
                if fact["id"].startswith("S:"):
                    assert fact["sample"] >= 3 and fact["source"].startswith("stat:team:") and fact["known_at"] == WRITTEN.isoformat()
    soon = {x["code"]: x for x in sheet["matches"][0]["lines"]}
    assert soon["seleccion"]["es"].startswith("Selección: victoria de Club EA 3.") and soon["seleccion"]["en"].startswith("Selection: Club EA 3 win.")
    assert all(x["es"] != x["en"] for m in sheet["matches"] for x in m["lines"]), "each line in its two languages, never one twice"
    assert [f["id"][:2] for f in soon["seleccion"]["facts"]] == ["F:"] and soon["informacion"]["facts"][0]["id"] == "P:consenso_vigente"
    trends = [f["id"] for x in sheet["matches"][0]["lines"] for f in x["facts"] if f["id"].startswith("S:")]
    assert trends, "the trends the lines name, under them"
    built = plan_v2.build(loaded(league, league.soon, focus=inputs.FOCUS_LIKELIEST).input)
    assert sheet["matches"][0] == plan_v2_report.sheet_row(built), "the row of a match is the row of its plan, read from the base"
    assert "precio" in sheet["matches"][0]["supports"], "three houses with a fresh price: the support the last sentence of the reading counts"
    text = script.run(league.db, at=AT, days=2, focus=inputs.FOCUS_LIKELIEST, fixture=None, asked=None, sheet=50)
    md = script.render_sheet(text)
    assert "## 1. Club EA 2 - Club EA 3 (Liga EA)" in md and "## 2. Club EA 4 - Club EA 5 (Liga EA)" in md
    assert md.count("¿algo sin hecho? [ ] no  [ ] sí: ") == 8 and not re.search(r"\{[a-z_]+\}", md)
    assert all(f"- hecho `{fid}`: fuente stat:team:" in md for fid in trends) and "- hecho `P:consenso_vigente`: fuente " in md
    assert re.search(r"- hecho `S:[^`]+`: fuente stat:team:\S+, muestra \d+, conocido el 20", md), "a trend with its sample and its date"
    assert "- no nombra ningún hecho" in md, "a line that names no fact says so: the reviewer knows it can only say there is nothing to say"
    assert f"Nivel de evidencia del plan: {built.level}. Apoyos: " in md and "una referencia de precio suficiente" in md
    with pytest.raises(ValueError, match="the sheet takes the modes that need no selection given"):
        plan_v2_report.sheet(league.db, at=AT, focus=inputs.FOCUS_ASKED)
    json.dumps(sheet)


def test_the_report_and_the_sheet_run_in_a_read_only_transaction(league: League) -> None:  # noqa: F811
    league.db.execute("SET LOCAL transaction_read_only = on")
    r = plan_v2_report.report(league.db, at=AT)
    assert r["readings"]["clean"] == {"es": 2, "en": 2} and r["readings"]["problems"] == []
    assert len(plan_v2_report.sheet(league.db, at=AT)["matches"]) == 2
    with pytest.raises(psycopg.errors.ReadOnlySqlTransaction):
        league.db.execute("INSERT INTO core.teams (provider_team_id, name) VALUES (1, 'x')")


def test_the_command_prints_the_review_sheet_and_refuses_what_it_cannot_do(migrated_database: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert script.main(["--dsn", migrated_database, "--at", AT.isoformat(), "--sheet", "5"]) == script.OK
    out = capsys.readouterr().out
    assert out.startswith("# Hoja de revisión de la lectura rápida (quick-reading-v1)") and "se pidieron 5; no se eligen" in out
    assert script.main(["--dsn", migrated_database, "--at", AT.isoformat(), "--sheet", "5", "--json"]) == script.OK
    assert json.loads(capsys.readouterr().out)["asked"] == 5
    for bad in (["--sheet", "0"], ["--sheet", "201"], ["--sheet", "5", "--fixture", "1"]):
        assert script.main(["--dsn", migrated_database, *bad]) == script.CANNOT, bad
    capsys.readouterr()
    assert script.main(["--dsn", migrated_database, "--at", AT.isoformat(), "--json"]) == script.OK
    report = json.loads(capsys.readouterr().out)
    assert report["readings"]["written"] == report["plans"] and report["readings"]["problems"] == []
