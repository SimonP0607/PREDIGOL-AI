"""The legal texts, their versions and their sha256, and the gate's rules (plan UX, A4; plan de seguridad, section 23).

A text cannot change without a new version: the register's hash of every document in every language is recomputed
here. The two languages say the same thing in the same places (same sections, same boxes). A reader owes the gate a
purpose they never answered, withdrew, or answered on a version a material change replaced - never one a
non-material change touched.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterator
from pathlib import Path

import pytest

from fbi.customer import consents, contact, legal

TEXTS = legal.TEXTS


@pytest.fixture(autouse=True)
def fresh_caches() -> Iterator[None]:
    legal.register.cache_clear()
    legal.load.cache_clear()
    legal.controller.cache_clear()
    yield
    legal.register.cache_clear()
    legal.load.cache_clear()
    legal.controller.cache_clear()


def test_every_text_has_the_hash_the_register_gives_it() -> None:
    for name in legal.DOCUMENTS:
        version = legal.current(name)
        for locale in legal.LOCALES:
            doc = legal.load(name, locale)
            assert doc.sha256 == version.sha256[locale], (
                f"{locale}/{name}.json (or controller.json) changed without a new version: add one to versions.json "
                f"(python -m scripts.legal_texts hashes)")


def test_the_hash_is_of_the_text_shown_so_one_changed_letter_changes_it(monkeypatch: pytest.MonkeyPatch,
                                                                        tmp_path: Path) -> None:
    original = legal.load("terms", "es")
    copy = tmp_path / "texts"
    copy.mkdir()
    for item in TEXTS.rglob("*.json"):
        target = copy / item.relative_to(TEXTS)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(item.read_text(encoding="utf-8"), encoding="utf-8")
    data = json.loads((copy / "es" / "terms.json").read_text(encoding="utf-8"))
    data["sections"][1]["blocks"][0]["p"] = data["sections"][1]["blocks"][0]["p"].replace("garantiza", "asegura")
    (copy / "es" / "terms.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr(legal, "TEXTS", copy)
    legal.load.cache_clear()
    changed = legal.load("terms", "es")
    assert changed.sha256 != original.sha256
    assert changed.version == original.version  # the register is what the test above catches


def test_the_two_languages_have_the_same_sections_and_the_same_boxes() -> None:
    for name in legal.DOCUMENTS:
        es, en = legal.load(name, "es"), legal.load(name, "en")
        assert [s["id"] for s in es.sections] == [s["id"] for s in en.sections], name
        assert [len(s["blocks"]) for s in es.sections] == [len(s["blocks"]) for s in en.sections], name
        assert set(es.statements) == set(en.statements), name
        assert len({s["id"] for s in es.sections}) == len(es.sections), f"{name}: an anchor appears twice"


def test_every_purpose_has_its_box_in_both_languages_and_the_database_takes_it() -> None:
    assert legal.REQUIRED == ("terms", "privacy", "age_18", "risk_notice")
    for purpose in legal.PURPOSES:
        for locale in legal.LOCALES:
            doc, sentence = legal.statement(purpose.kind, locale)
            assert doc.document == purpose.document
            assert 1 <= len(sentence.strip()) <= 500, "customer.consents.statement holds 1 to 500 characters"
    # B8: the weekly summary by e-mail, optional and withdrawable, on the processing policy (its box, never ticked
    # beforehand) - the gate never asks for it
    marketing = legal.BY_KIND["marketing_email"]
    assert (marketing.document, marketing.required, marketing.withdrawable) == ("privacy", False, True)
    assert "marketing_email" not in legal.REQUIRED
    with pytest.raises(legal.LegalTextError):
        legal.statement("nonsense", "es")  # only the purposes of the register have a box


def test_the_texts_are_plain_text_with_every_placeholder_filled() -> None:
    for name in legal.DOCUMENTS:
        for locale in legal.LOCALES:
            raw = (TEXTS / locale / f"{name}.json").read_text(encoding="utf-8")
            assert "{{" not in json.dumps(legal._fill(json.loads(raw)), ensure_ascii=False)
            assert "<" not in raw and "](" not in raw, f"{locale}/{name}: no HTML or markdown, the page renders text"
            for section in json.loads(raw)["sections"]:
                for block in section["blocks"]:
                    assert set(block) <= {"p", "ul"} and len(block) == 1, (name, section["id"])


def test_a_final_text_has_no_hole_and_says_who_answers_for_the_data() -> None:
    """UX-531: a hole («[Pendiente…]», «[P4 · …]», «[fecha…]») is a draft's; a reader never accepts one."""
    for name in legal.DOCUMENTS:
        for locale in legal.LOCALES:
            doc = legal.load(name, locale)
            if doc.draft:
                continue
            said = json.dumps([doc.summary, doc.sections, doc.statements], ensure_ascii=False)
            for hole in ("[P", "[fecha", "[date", "pendiente]", "pending]"):
                assert hole not in said, f"{locale}/{name}: {hole}"
            if name != "responsible_gaming":
                assert all(legal.controller()[k] in said for k in ("name", "address", "phone")), f"{locale}/{name}"
            assert "@" not in said or name == "responsible_gaming", "PrediGol has no mailbox yet: none is promised"


def test_the_help_and_the_legal_texts_give_the_same_way_to_write(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("FBI_SUPPORT_WHATSAPP", "FBI_EMAIL_REPLY_TO"):
        monkeypatch.delenv(name, raising=False)
    said = legal.controller()
    assert contact.whatsapp() == re.sub(r"\D", "", said["phone"]) and contact.email() == said.get("email")


def test_every_text_says_what_the_owner_decided_on_26_december() -> None:
    """Football only, it recommends selections, it takes no money for bets; the price is the whole price and no tax is named."""
    said: tuple[tuple[legal.Locale, str, str, str], ...] = (("es", "solo de fútbol", "recomienda selecciones", "dinero de apuestas"),
                                                            ("en", "for football only", "recommends selections", "money for bets"))
    for locale, football, recommends, money in said:
        for name in ("terms", "responsible_gaming"):
            text = _words(name, locale)
            assert football in text and recommends in text and money in text, (locale, name)
        assert not re.search(r"\b(iva|vat|impuestos?|tax(es)?)\b", _words("terms", locale)), locale


def test_the_versions_are_dated_ordered_and_bilingual() -> None:
    for name in legal.DOCUMENTS:
        versions = legal.register()[name]
        assert versions[0].material
        for v in versions:
            assert legal.VERSION_FORMAT.match(v.version) and v.version.startswith(v.date)
            assert set(v.changes) == {"es", "en"} and all(v.changes.values())


def _words(name: legal.DocumentName, locale: legal.Locale) -> str:
    doc = legal.load(name, locale)
    return json.dumps([doc.summary, doc.sections], ensure_ascii=False).lower()


def test_the_terms_and_the_policy_say_what_predigol_is_and_what_it_is_not_in_both_languages() -> None:
    """Plan de cierre UX, 1.1: one sentence everywhere - an analysis and value-detection platform that guarantees no
    result or profit, is not a bookmaker, takes no money for bets and is for people aged 18 or over."""
    must: dict[legal.Locale, list[str]] = {
        "es": ["plataforma de análisis deportivo y detección de valor", "no garantiza resultados ni beneficios",
               "no es una casa de apuestas", "recibe dinero de apuestas", "18 años"],
        "en": ["sports-analysis and value-detection platform", "does not guarantee results or profits",
               "is not a bookmaker", "money for bets", "18 or over"],
    }
    for locale, phrases in must.items():
        for name in ("terms", "privacy"):
            text = _words(name, locale)
            for phrase in phrases:
                assert phrase in text, f"{locale}/{name} must say: {phrase}"
        # the summary of the terms is what a reader sees first: it carries the whole sentence
        summary = legal.load("terms", locale).summary.lower()
        assert phrases[0] in summary and phrases[1] in summary and phrases[2] in summary


def test_the_membership_section_states_the_decided_facts_and_no_figure() -> None:
    for locale in legal.LOCALES:
        doc = legal.load("terms", locale)
        section = next(s for s in doc.sections if s["id"] == "membresia")
        text = json.dumps(section, ensure_ascii=False)
        assert ("cinco días hábiles" if locale == "es" else "five business days") in text and "[Pend" not in text
        assert "P6" not in text, "the price was decided by the owner: no longer pending"
        # nothing in a hashed legal text may hard-code a price, a trial length or a discount: they live in the
        # configuration and the profile shows them (a change of price must not need a new legal version)
        for figure in ("150", "50 usd", "usd 50", "20 días", "20 days", "%"):
            assert figure not in text.lower(), (locale, figure)


def test_the_drafts_stay_in_the_register_and_the_final_texts_ask_everybody_to_accept() -> None:
    """UX-531: what was accepted on a draft does not hold for the final text (a draft was never in force); the drafts are still told."""
    kept = {n: [v.version for v in legal.register()[n] if v.draft] for n in legal.DOCUMENTS}
    assert kept == {"terms": ["2026-10-25-draft1", "2026-11-05-draft3"], "responsible_gaming": ["2026-10-25-draft1"],
                    "privacy": ["2026-10-25-draft1", "2026-10-27-draft2", "2026-11-05-draft3", "2026-11-05-draft4", "2026-11-05-draft5",
                                "2026-12-27-draft6"]}
    for name in legal.DOCUMENTS:
        finals = [v for v in legal.register()[name] if not v.draft]
        assert not legal.current(name).draft and finals[0].material
        assert legal.valid_versions(name) == frozenset(v.version for v in finals), "and what was accepted of a final text still holds"
    bot, group, pools, put_out = legal.register()["privacy"][-4:]
    assert (bot.version, bot.material) == ("2026-12-28-v1", False), "UX-537: one more way to write to us, for whoever uses it: nobody accepts again"
    assert (group.version, group.material) == ("2026-12-28-v2", False), "UX-538: the group, for whoever joins it"
    assert (pools.version, pools.material) == ("2026-12-28-v3", False), "UX-563: the score pools, for whoever plays"
    assert (put_out.version, put_out.material) == (legal.current("privacy").version, False), "UX-564: who is put out of the group, kept with the account"
    line = legal.current("responsible_gaming")
    assert line.material is False, "UX-570: the help line is the national one, 106: nobody accepts again"
    for locale in legal.LOCALES:
        said = str(legal.load("responsible_gaming", locale))
        assert "Línea 106" in said and "192" not in said


def test_the_usage_statistics_are_an_optional_box_of_their_own_never_part_of_the_general_authorisation() -> None:
    """Plan de cierre UX, 1.2: unticked, withdrawable, never asked for by the gate, and the policy's general
    authorisation no longer says «statistics»."""
    purpose = legal.BY_KIND["analytics"]
    assert (purpose.document, purpose.required, purpose.withdrawable) == ("privacy", False, True)
    assert "analytics" not in legal.REQUIRED
    assert legal.due({}) == ["terms", "privacy", "age_18", "risk_notice"], "the gate never waits for it"
    for locale in legal.LOCALES:
        _, sentence = legal.statement("analytics", locale)
        assert ("seudónimo" if locale == "es" else "pseudonymous") in sentence
        _, general = legal.statement("privacy", locale)
        assert ("estadística" if locale == "es" else "statistic") not in general.lower()


def test_the_gate_is_on_without_a_line_and_waits_only_for_a_draft(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(consents.GATE_ENV, raising=False)
    assert not legal.any_draft() and consents.gate_mode() == "on" and consents.gate_enabled()
    for raw in ("0", "off", "false", "no"):
        monkeypatch.setenv(consents.GATE_ENV, raw)
        assert consents.gate_mode() == "off" and not consents.gate_enabled(), raw
    monkeypatch.setattr(legal, "any_draft", lambda: True)
    for raw, asks in (("1", False), ("", False), ("drafts", True)):
        monkeypatch.setenv(consents.GATE_ENV, raw)
        assert consents.gate_enabled() is asks, "over a draft only QA asks"


def test_the_controller_and_the_synthetic_journey_are_exempt(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FBI_SYNTHETIC_EMAIL", " Robot@PrediGol.test ")
    assert consents.exempt("robot@predigol.test", super_admin=False)
    assert consents.exempt("owner@predigol.test", super_admin=True)
    assert not consents.exempt("reader@predigol.test", super_admin=False)
    monkeypatch.delenv("FBI_SYNTHETIC_EMAIL")
    assert not consents.exempt("", super_admin=False), "no synthetic account set: nobody matches an empty address"


def _register(versions: list[dict[str, object]]) -> dict[str, tuple[legal.Version, ...]]:
    def v(e: dict[str, object]) -> legal.Version:
        return legal.Version(version=str(e["version"]), date=str(e["version"])[:10], draft=False,
                             material=bool(e["material"]), changes={"es": "x", "en": "x"},
                             sha256={"es": "0" * 64, "en": "0" * 64})
    fixed = (v({"version": "2026-10-25", "material": True}),)
    return {"terms": tuple(v(e) for e in versions), "privacy": fixed, "responsible_gaming": fixed}


def test_a_reader_owes_what_they_never_answered_withdrew_or_answered_before_a_material_change(
        monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(legal, "register", lambda: _register([
        {"version": "2026-10-25", "material": True},
        {"version": "2026-11-02", "material": False},   # a clearer sentence
        {"version": "2026-12-01", "material": True},    # a new obligation
        {"version": "2026-12-05", "material": False},
    ]))
    assert legal.valid_versions("terms") == frozenset({"2026-12-01", "2026-12-05"})
    everything = {"terms": (True, "2026-12-05"), "privacy": (True, "2026-10-25"), "age_18": (True, "2026-12-01"),
                  "risk_notice": (True, "2026-10-25")}
    assert legal.due(everything) == []
    assert legal.due({}) == ["terms", "privacy", "age_18", "risk_notice"], "in the order of the boxes"
    assert legal.due({**everything, "privacy": (False, "2026-10-25")}) == ["privacy"], "withdrawn"
    assert legal.due({**everything, "terms": (True, "2026-11-02")}) == ["terms"], "before the material change"
    assert legal.due({**everything, "age_18": (True, "2026-10-25")}) == ["age_18"]


def test_a_broken_register_is_refused_before_it_reaches_a_reader(monkeypatch: pytest.MonkeyPatch,
                                                                tmp_path: Path) -> None:
    good = json.loads((TEXTS / "versions.json").read_text(encoding="utf-8"))
    cases = {
        "undated": lambda d: d["terms"]["versions"][0].update(version="draft1"),
        "one language": lambda d: d["terms"]["versions"][0]["sha256"].pop("en"),
        "first not material": lambda d: d["terms"]["versions"][0].update(material=False),
        "out of order": lambda d: d["terms"]["versions"].insert(0, {**d["terms"]["versions"][0],
                                                                    "version": "2026-12-01", "date": "2026-12-01"}),
        "missing": lambda d: d.pop("privacy"),
    }
    for label, damage in cases.items():
        data = json.loads(json.dumps(good))
        damage(data)
        folder = tmp_path / label.replace(" ", "_")
        folder.mkdir()
        (folder / "versions.json").write_text(json.dumps(data), encoding="utf-8")
        monkeypatch.setattr(legal, "TEXTS", folder)
        legal.register.cache_clear()
        with pytest.raises(legal.LegalTextError):
            legal.register()


def test_the_policy_names_what_a_reader_chooses_and_answers() -> None:
    """UX-526, UX-527 and UX-563: nothing of a reader's is kept that the policy does not name - nor seen by other readers without saying it."""
    for locale, words in (("es", ("favoritos", "alertas", "avisos", "calendario", "votos", "El reto del día", "La polla", "encuestas")),
                          ("en", ("favourite", "alerts", "notices", "calendar", "votes", "Daily challenge", "score pools", "surveys"))):
        text = json.loads((legal.TEXTS / locale / "privacy.json").read_text(encoding="utf-8"))
        kept = " ".join(text["sections"][1]["blocks"][0]["ul"])
        assert all(word in kept for word in words), (locale, [w for w in words if w not in kept])
        shared = " ".join(b.get("p", "") for b in text["sections"][3]["blocks"])
        assert ("solo te ven, por tu nombre visible, quienes están en tu polla" if locale == "es" else "only the people in your pool see you, by your visible name") in shared


def test_the_policy_names_what_the_usage_statistics_measure() -> None:
    """Closing plan 3.3: the screens (by kind), the market of a pick saved or a parlay's leg, and the league and teams of
    the matches opened - said in the list of what is collected, with the box that makes it optional still there."""
    for locale, words in (("es", ("pantallas", "mercado", "parlay", "liga", "equipos", "no los recogemos aparte")),
                          ("en", ("screens", "market", "parlay", "league", "teams", "do not collect them separately"))):
        text = json.loads((legal.TEXTS / locale / "privacy.json").read_text(encoding="utf-8"))
        line = next(x for x in text["sections"][1]["blocks"][0]["ul"] if ("seudónimo" if locale == "es" else "pseudonymous") in x)
        assert all(word in line for word in words), (locale, line)
        assert "aceptas" in line or "accept" in line, "only with the reader's own box"
