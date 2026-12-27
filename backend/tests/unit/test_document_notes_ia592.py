"""IA-592 (UX, 23-dic-2026): «Formato» showed a reader in Colombia 112 document titles with a note in English, and 42 changes of the rules in Spanish alone."""

from __future__ import annotations

import re
from pathlib import Path

import yaml

from fbi.competitions import sheet
from fbi.competitions.document_notes import NOTE, notes_file, title_es

RULES = Path(__file__).resolve().parents[2] / "config" / "rules"
ENGLISH = re.compile(r"\b(?:the|of|with|and|page|season|official|record|match(?:es)?|draw|rules?|regulations?|from|for|by|published|file|version|edition|table|article|"
                     r"announcement|round|schedule|results?|copy|summary|league|updated|amended|adopted|competition|chapter|annex|part|english|january|february|march|april|"
                     r"june|july|august|september|october|november|december|group|stage)\b", re.IGNORECASE)
"""Words that say a note is in English - some are in a club's or a league's name too: those notes are in ``kept``."""
VOICE = re.compile(r"proveedor|api-?football|fuente de datos", re.IGNORECASE)


def titles() -> set[str]:
    out: set[str] = set()
    for path in RULES.rglob("*.y*ml"):
        found = yaml.safe_load(path.read_text(encoding="utf-8"))
        for source in (found.get("sources") or []) if isinstance(found, dict) else []:
            out.add(str(source["title"]))
    return out


def test_every_note_in_english_has_its_words_in_spanish() -> None:
    file = notes_file()
    known = {*file.notes, *file.kept}
    missing = sorted({n for t in titles() for n in NOTE.findall(t) if ENGLISH.search(n) and n not in known})
    assert missing == [], "add them to config/competitions/document_notes.yaml: a reader sees them"
    in_use = {n for t in titles() for n in NOTE.findall(t)}
    assert sorted(known - in_use) == [], "a note nobody wrote"
    assert not [es for es in file.notes.values() if re.search(r"\b(?:the|of|with|and|page|draw|record)\b", es)]


def test_the_title_stays_and_its_note_and_its_date_are_told_in_spanish() -> None:
    assert title_es("天皇杯 JFA 第106回全日本サッカー選手権大会 大会要項 (competition outline)") == "天皇杯 JFA 第106回全日本サッカー選手権大会 大会要項 (bases de la competición)"
    assert title_es("ラウンド16以降のトーナメント表 (bracket from the round of 16 to the final), file of 18 December 2026") == (
        "ラウンド16以降のトーナメント表 (cuadro desde los octavos hasta la final), archivo del 18 de diciembre de 2026")
    assert title_es("Prime Round draw (プライムラウンド組み合わせ決定), 29 October 2026") == "Prime Round draw (プライムラウンド組み合わせ決定), 29 de octubre de 2026"
    assert title_es("Reglamento General de Competiciones") == "Reglamento General de Competiciones" and title_es("Laws (a new note)") == "Laws (a new note)"


def test_a_change_of_the_rules_is_told_in_the_two_languages_and_never_whose_the_data_are() -> None:
    changes = [(e.name, c) for e in sheet.loaded().sheets.competitions for c in e.changes]
    assert len(changes) >= 42 and all(c.what_en for _, c in changes)
    assert not [(name, c.what) for name, c in changes if VOICE.search(c.what) or VOICE.search(c.what_en or "")], "UX-401, the owner: PrediGol answers for its data"
