"""IA-268 over a real database: with ``FBI_USER_NARRATIVE_VERSION=shadow`` the job writes the paragraph chronicle (``user-narrative-v4``)
beside v3, for the match v3 just told, with the same checks and the readers' budget; readers keep reading v3; with the switch at its
default nothing of v4 is written or paid. The transaction is rolled back."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
from typing import Any

import psycopg
import pytest

from fbi.narrative import job as un
from fbi.narrative import v4
from tests.integration.conftest import Seed
from tests.integration.test_match_forecast import World, world  # noqa: F401  (the fixture)
from tests.integration.test_user_narrative import (  # noqa: F401
    MODEL,
    MOVED,
    STORY,
    Model,
    S,
    answer,
    count,
    frozen,
    match,
    narrative,
    newer_packet,
    run,
)

pytestmark = pytest.mark.integration


def chronicle(ids: dict[str, int]) -> dict[str, Any]:
    """A paragraph chronicle that passes every check against the story of the v3 tests (basic edition: no press to tell)."""
    doubt, rum = f"E:{ids['doubt']}", f"E:{ids['rumour']}"

    def lang(es: bool) -> dict[str, Any]:
        t = (lambda a, b: a) if es else (lambda a, b: b)
        return {
            # IA-355: nothing of the table - the code writes it at the end of the paragraph
            "context": [S(t("Partido de la Premier League, jornada 9.", "A Premier League match in round 9."), "P:fixture")],
            "form": [S(t("El Manchester United viene de ganar 2-1 al Mainz en casa, tras empatar 0-0 con el Brighton.",
                         "Manchester United come off a 2-1 home win over Mainz, after a 0-0 draw at Brighton."),
                       "P:results.home.1", "P:results.home.2"),
                     S(t("El Liverpool llega tras ganar 3-0 en el campo del Chelsea.", "Liverpool arrive after a 3-0 win at Chelsea."),
                       "P:results.away.1")],
            "availability": [S(t("Lisandro Martínez, titular habitual, es baja por una lesión en el isquiotibial y Tom Heaton es duda "
                                 "por un golpe.", "Lisandro Martínez, a regular starter, is out with a hamstring injury and Tom Heaton "
                                 "is a doubt after a knock."), "P:absences.home.1", "P:absences.home.2"),
                             S(t("Según marca.com, Mohamed Salah es duda por unas molestias en el tobillo.",
                                 "According to marca.com, Mohamed Salah is a doubt with discomfort in his ankle."), doubt)],
            "press": [],
            "h2h": [S(t("Los últimos cruces fueron un 2-2 hace 6 meses y una victoria del Liverpool por 0-1 hace 12 meses.",
                        "The last meetings were a 2-2 draw 6 months ago and a Liverpool win by 0-1 12 months ago."),
                      "P:h2h.meeting.1", "P:h2h.meeting.2")],
            "risks": [S(t("Hay un rumor sin confirmar sobre el portero titular del Manchester United.",
                          "There is an unconfirmed rumour about Manchester United's first-choice goalkeeper."), rum)],
            "closing": [S(t("Habrá que ver cómo suple el Manchester United la baja de Lisandro Martínez.",
                            "It remains to be seen how Manchester United cover for Lisandro Martínez."), "P:absences.home.1")],
        }

    return {"es": lang(True), "en": lang(False)}  # IA-285: v4 answers no news list


def test_v4_is_written_beside_v3_in_shadow_and_readers_keep_v3(
        db: psycopg.Connection[Any], world: World, seed: Seed, monkeypatch: pytest.MonkeyPatch, frozen: None) -> None:  # noqa: F811
    fid, _, ids = match(db, world, seed)
    monkeypatch.setenv(v4.SWITCH, "shadow")
    model = Model(answer(ids), chronicle(ids))
    report = run(db, model)
    assert report.counts["ok"] == 1 and report.counts["v4_ok"] == 1, report.counts
    assert len(model.asked) == 2 and model.asked[1].schema_name == "submit_chronicle"
    sent = model.asked[1].user
    assert '"context"' in sent and '"translate": []' in sent and "Parte del proveedor" not in sent
    assert "PARAPHRASE ONLY" in model.asked[1].system
    assert '"stakes_' not in sent and '"table_' not in sent, "IA-355: the v4's model is not sent the table"
    assert "Nothing of the table" in model.asked[1].system
    rows = db.execute("SELECT version, status, content FROM ai.user_narratives WHERE fixture_id = %s ORDER BY id", (fid,)).fetchall()
    assert [(r[0], r[1]) for r in rows] == [("user-narrative-v3", "ok"), ("user-narrative-v4", "ok")]
    content = rows[1][2]
    assert [s["key"] for s in content["es"]] == ["context", "form", "availability", "h2h", "risks", "closing"]
    assert content["edition"] == "basic" and len(content["es"]) >= 4
    # IA-355: the code's own sentences close the context paragraph - the very sentences that close the readers' lead
    lead_v3 = [x for x in rows[0][2]["es"][0]["sentences"] if x.get("by") == "code"]
    context = content["es"][0]["sentences"]
    assert lead_v3 and [x for x in context if x.get("by") == "code"] == lead_v3 and context[-len(lead_v3):] == lead_v3
    assert context[0]["text"] == "Partido de la Premier League, jornada 9."
    shown = narrative(db, monkeypatch, fid, mode="on")
    assert shown is not None and shown["version"] == "user-narrative-v3", "readers keep v3"
    spent = db.execute("SELECT count(*) FROM ai.user_usage WHERE fixture_id = %s", (fid,)).fetchone()
    assert spent is not None and spent[0] == 2, "v4 is paid from the readers' budget, like v3"
    again = run(db, Model())
    assert again.counts["v4_ok"] == 0, "the same match is not written again within two hours"


def test_with_the_switch_at_its_default_nothing_of_v4_is_written(
        db: psycopg.Connection[Any], world: World, seed: Seed, monkeypatch: pytest.MonkeyPatch, frozen: None) -> None:  # noqa: F811
    fid, _, ids = match(db, world, seed)
    monkeypatch.delenv(v4.SWITCH, raising=False)
    model = Model(answer(ids))
    report = run(db, model)
    assert report.counts["ok"] == 1 and not any(k.startswith("v4_") for k in report.counts)
    assert len(model.asked) == 1
    versions = [r[0] for r in db.execute("SELECT version FROM ai.user_narratives WHERE fixture_id = %s", (fid,)).fetchall()]
    assert versions == ["user-narrative-v3"]


def test_a_v4_with_a_literal_quote_is_refused_and_v3_is_untouched(
        db: psycopg.Connection[Any], world: World, seed: Seed, monkeypatch: pytest.MonkeyPatch, frozen: None) -> None:  # noqa: F811
    fid, _, ids = match(db, world, seed)
    monkeypatch.setenv(v4.SWITCH, "shadow")
    bad = chronicle(ids)
    for lang in ("es", "en"):
        bad[lang]["closing"] = [S("El técnico dijo: «vamos a ganar».", "P:absences.home.1")]
    report = run(db, Model(answer(ids), bad, bad))
    assert report.counts["ok"] == 1 and report.counts["v4_rejected"] == 1, report.counts
    row = db.execute("SELECT status, rejected FROM ai.user_narratives WHERE fixture_id = %s AND version = %s",
                     (fid, v4.VERSION)).fetchone()
    assert row is not None and row[0] == "rejected" and any("quotation" in p["why"] for p in row[1])


def test_a_v4_answer_refused_for_its_shape_is_asked_once_more_ia292(
        db: psycopg.Connection[Any], world: World, seed: Seed, monkeypatch: pytest.MonkeyPatch, frozen: None) -> None:  # noqa: F811
    """IA-292: the whole answer wrapped inside «en» (seen in 2 of 10 real answers on 5-dic-2026) is refused by the output guard, never
    loosened; the v4 asks once more with the reasons and keeps the second answer. v3 is untouched."""
    from dataclasses import replace

    from fbi.ai import user_budget
    from fbi.ai.usage import shared
    from fbi.narrative import job as un
    from tests.integration.test_user_narrative import MODEL, RUN_AT, SETTINGS

    fid, _, ids = match(db, world, seed)
    monkeypatch.setenv(v4.SWITCH, "shadow")
    model = Model(answer(ids), {"en": chronicle(ids)}, chronicle(ids))
    report = un.run(db, replace(SETTINGS, output_guard="enforce"), at=RUN_AT, monthly=Decimal("30"), mode="on",
                    ledger=user_budget.UserUsageLedger(shared(db)), provider=(model, MODEL))
    assert report.counts["ok"] == 1 and report.counts["v4_ok"] == 1, report.counts
    assert len(model.asked) == 3 and "Answer with exactly two keys" in model.asked[2].user
    statuses = [r[0] for r in db.execute("SELECT status FROM ai.user_usage WHERE fixture_id = %s ORDER BY id", (fid,)).fetchall()]
    assert statuses == ["ok", "invalid_output", "ok"], "the refused answer is recorded as refused"


def test_a_refused_shape_does_not_spend_the_second_chance_at_the_content_ia298(
        db: psycopg.Connection[Any], world: World, seed: Seed, monkeypatch: pytest.MonkeyPatch, frozen: None) -> None:  # noqa: F811
    """IA-298: the shape's retry (IA-292) is a call more, not the content's second chance: a wrapped answer, then one refused for its
    content (a literal quote in the closing), then a good one - the good one is kept. Before, the content's refusal was the last call."""
    from dataclasses import replace

    from fbi.ai import user_budget
    from fbi.ai.usage import shared
    from fbi.narrative import job as un
    from tests.integration.test_user_narrative import MODEL, RUN_AT, SETTINGS

    fid, _, ids = match(db, world, seed)
    monkeypatch.setenv(v4.SWITCH, "shadow")
    quoted = chronicle(ids)
    for lang in ("es", "en"):
        quoted[lang]["closing"] = [S("El técnico dijo: «vamos a ganar».", "P:absences.home.1")]
    model = Model(answer(ids), {"en": chronicle(ids)}, quoted, chronicle(ids))
    report = un.run(db, replace(SETTINGS, output_guard="enforce"), at=RUN_AT, monthly=Decimal("30"), mode="on",
                    ledger=user_budget.UserUsageLedger(shared(db)), provider=(model, MODEL))
    assert report.counts["ok"] == 1 and report.counts["v4_ok"] == 1, report.counts
    assert len(model.asked) == 4, "v3, then the v4's three calls: shape, content, content"
    assert "quotation" in model.asked[3].user or "REFUSED" in model.asked[3].user
    row = db.execute("SELECT status, attempts FROM ai.user_narratives WHERE fixture_id = %s AND version = %s", (fid, v4.VERSION)).fetchone()
    assert row is not None and row[0] == "ok" and row[1] == 3


def test_the_paragraphs_say_where_rumours_and_news_may_go_ia298() -> None:
    """IA-298: press and availability tell only CONFIRMED and PROBABLE items, risks takes the rumours and contradictions, the closing cites
    no news ref - the v3 rules for news, said where they bite (LAB, 5-dic-2026: those were most of the v4's refusals)."""
    plan = v4.PLAN_TEXT
    press = plan[plan.index("- press:"):plan.index("- h2h:")]
    assert "CONFIRMED or PROBABLE" in press
    assert "CONFIRMED or PROBABLE" in plan[plan.index("- availability:"):plan.index("- press:")]
    assert "goes HERE and nowhere else" in plan[plan.index("- risks:"):plan.index("- closing:")]
    assert "never a news ref" in plan[plan.index("- closing:"):] and "never a news ref" in v4.SYSTEM


def test_a_change_of_the_table_alone_does_not_write_the_v4_again_ia432(
        db: psycopg.Connection[Any], world: World, seed: Seed, monkeypatch: pytest.MonkeyPatch, frozen: None) -> None:  # noqa: F811
    """IA-432 (IA-353 for the v4): a result of another match moves a side's place in the table. The v4's model is not sent the table
    (IA-355): what it would be sent is what it was sent. When the match is due again, its v4 is judged again as a v4 (its paragraphs,
    its own checks) against the story of now and stored as that story's, with the table of now at the end of its context. No model is
    called, nothing is paid and it is no call of the day."""
    fid, _, ids = match(db, world, seed)
    monkeypatch.setenv(v4.SWITCH, "shadow")
    first = run(db, Model(answer(ids), chronicle(ids)))
    assert first.counts["ok"] == 1 and first.counts["v4_ok"] == 1, first.counts
    spent = count(db, "ai.user_usage")
    newer_packet(db, fid, 10, stakes=MOVED)
    soon = run(db, Model(), later=timedelta(minutes=10))  # v3 carries at once; the v4 is due again only after two hours
    assert soon.counts["carried"] == 1 and not any(k.startswith("v4_") for k in soon.counts), soon.counts
    late = run(db, Model(), later=un.RECHECK_AFTER + timedelta(minutes=10))  # a model with no answer: asking it would fail the match
    assert late.counts["v4_carried"] == 1 and late.cost_usd == 0, late.counts
    assert count(db, "ai.user_usage") == spent, "no call, nothing paid"
    rows = db.execute("SELECT id, version, model, cost_usd, content, input_hash FROM ai.user_narratives WHERE fixture_id = %s ORDER BY id",
                      (fid,)).fetchall()
    assert [(r[1][-2:], r[2]) for r in rows] == [("v3", MODEL), ("v4", MODEL), ("v3", "recheck"), ("v4", "recheck")]
    old, new = rows[1], rows[3]
    assert new[3] == 0 and new[5] != old[5], "the row of the new story, answered for its own input"
    assert new[4]["carried"]["of"] == old[0] and new[4]["told"] == old[4]["told"], "what the model was sent, the same for both"
    assert [s["key"] for s in new[4]["es"]] == [s["key"] for s in old[4]["es"]]
    code = [x["text"] for x in new[4]["es"][0]["sentences"] if x.get("by") == "code"]
    assert code[:2] == ["Manchester United es 5.º en la tabla, a 1 punto de las plazas internacionales.",
                        "Liverpool es líder de la tabla."], code
    model_said = [[x for x in s["sentences"] if x.get("by") != "code"] for s in new[4]["es"]]
    assert model_said == [[x for x in s["sentences"] if x.get("by") != "code"] for s in old[4]["es"]], "the model's own, word for word"
    again = run(db, Model(), later=2 * un.RECHECK_AFTER + timedelta(minutes=20))
    assert again.counts.get("v4_already_answered", 0) + again.counts.get("v4_carried", 0) <= 1 and again.cost_usd == 0, again.counts
    assert STORY["stakes"]["home"]["rank"] == 4, "the story of the v3 tests is untouched"


def test_a_stored_v4_is_judged_again_with_the_v4s_own_checks_ia432(
        db: psycopg.Connection[Any], world: World, seed: Seed, monkeypatch: pytest.MonkeyPatch, frozen: None) -> None:  # noqa: F811
    """IA-432: a stored v4 read back as the v4 it was (``v4.stored_out``) and judged with its paragraphs and its added checks - a quotation
    mark (DM-08) is a v4 check that v3's never had; the sentence goes, the rest stands. Read as a v3, its paragraphs are not there."""
    fid, _, ids = match(db, world, seed)
    monkeypatch.setenv(v4.SWITCH, "shadow")
    assert run(db, Model(answer(ids), chronicle(ids))).counts["v4_ok"] == 1
    row = db.execute("SELECT content, created_at FROM ai.user_narratives WHERE fixture_id = %s AND version = %s",
                     (fid, v4.VERSION)).fetchone()
    assert row is not None
    content, at = row
    inp = v4.build_input(db, fid, at=at)
    assert not isinstance(inp, str)
    assert un.rechecked(content, inp, v4.SPEC) == ("stands", None), "what was accepted stands when nothing changed"
    quoted = {**content, "es": [dict(sec) for sec in content["es"]]}
    avail = next(i for i, sec in enumerate(quoted["es"]) if sec["key"] == "availability")
    sentences = [dict(x) for x in quoted["es"][avail]["sentences"]]
    sentences[1]["text"] = "Según marca.com, Mohamed Salah dijo: «estoy bien», aunque es duda por unas molestias en el tobillo."
    quoted["es"][avail] = {**quoted["es"][avail], "sentences": sentences}
    state, verdict = un.rechecked(quoted, inp, v4.SPEC)
    assert state == "rechecked" and verdict is not None and verdict.content is not None
    kept = next(sec for sec in verdict.content["es"] if sec["key"] == "availability")["sentences"]
    assert [x["text"] for x in kept] == [sentences[0]["text"]], "the quoted sentence goes, in both languages"
    assert any("quotation mark" in p.why for p in verdict.dropped), verdict.dropped
    assert un.rechecked(content, inp)[0] != "stands", "read as a v3 (its paragraphs are not the v4's), a v4 never stands"
