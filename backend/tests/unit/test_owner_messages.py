"""OPS-039: what the server's scripts write to the owner's Telegram is said in his words (the owner, 27-dec-2026: «que hable claro»).

Each message is a sentence or two: what happened and what to do. A name of the system, if it helps whoever has to look at it, goes on a line of its own, after them.
And the texts of the alerts (OPS-040), that alerts_lib.sh finishes with how serious it is and what to do; docs/owner/SIMULACROS_AVISOS.md shows them one by one.
"""

from __future__ import annotations

import re

import pytest

from tests.unit._vps_sandbox import BIN

# `notify "..."`, up to the quote that closes it: a \" inside is part of the text, and so is what a $( ) says between its own quotes. A «$(» is only read as that:
# with a second way to read it, a line of many would take for ever (CodeQL, py/redos)
CALL = re.compile(r"\bnotify(?:_ok)? \"((?:\\.|\$\((?:[^()]|\((?:[^()]|\([^()]*\))*\))*\)|\$(?!\()|[^\"\\$])*)\"")
# words of the machine, and the shouting it did with them
OURS = re.compile(r"FALL[ÓO]|FALLARON|CRÍTICO|DESHECHO|\bSEV\d|\bPITR\b|\bR2\b|\bRAW\b|\bWAL\b|\bCaddy\b|\bworker\b|\broot\b|predigolctl|despliegue|interruptor|laboratorio|\bMB\b|\.sh\b|PrediGol")


def _said() -> list[tuple[str, str]]:
    found = []
    for path in sorted(BIN.iterdir()):
        if path.is_file():
            for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
                if not line.lstrip().startswith("#"):
                    found += [(path.name, text) for text in CALL.findall(line)]
    return found


SAID = _said()
DRILL = re.search(r"cat << 'TABLE'\n(.*?)\nTABLE\n", (BIN / "alert-drill.sh").read_text(encoding="utf-8"), flags=re.S)
ALERTS = [tuple(line.split("|", 2)) for line in DRILL[1].splitlines()] if DRILL else []
SENTENCES = [(name, text) for name, text in SAID if not text.startswith(("$", "SIMULACRO"))]


def test_the_messages_are_found() -> None:
    names = {name for name, _ in SENTENCES}
    assert {"alert-test.sh", "backup.sh", "lab.sh", "pitr.sh", "post-boot.sh", "predigolctl", "restore-test.sh", "root-door.sh", "switch.sh", "task.sh"} <= names
    # and what begins with a variable is a text that another test reads: a drill, the summary, the reason of a switch, what failed in a copy, how much the base grew
    assert {text.split("$'")[0][:14] for name, text in SAID if (name, text) not in SENTENCES} <= {"$*", "$@", "$2", "$3", "$msg", "$said", "SIMULACRO · $3", "$what La anter", "$what En el se", "$(jq -r 'def g"}


@pytest.mark.parametrize(("name", "text"), SENTENCES)
def test_it_is_a_sentence_and_not_a_line_of_a_log(name: str, text: str) -> None:
    assert re.match(r"[A-ZÁÉÍÓÚÑ¿«]", text), f"{name}: it begins as a sentence does"
    assert re.search(r"[.»]$", text), f"{name}: and it ends as one"
    assert not (found := OURS.search(text)), f"{name}: «{found[0] if found else ''}» is a word of ours: on the line under it, if at all"


@pytest.mark.parametrize(("key", "sev", "text"), ALERTS)
def test_an_alert_says_what_happens_without_a_word_of_ours(key: str, sev: str, text: str) -> None:
    """The table of the drill is the one of the scripts (test_owner_simulacros_doc.py): what is right here is right on the phone."""
    said = text.replace("{nombre}", "api")
    assert re.match(r"[a-záéíóúñ0-9]", said), f"{key}: it goes on after «Grave: »"
    own = said.endswith(".")
    assert not own or re.search(r"[.] (Si|Renuévalo|Cámbiala|Quítaselo) .+\.$", said), f"{key}: a text that ends in a stop has to say what to do"
    ours = re.compile(OURS.pattern + r"|\bsesión caducada\b|\bhealth|/login|/auth|5xx|40[13]|\bCPU\b|\bAPI\b(?!-Football)|contenedor|ingesta|liquidar|latir|\bcubo\b|repositorio|PostgreSQL|línea base|\(s\)|\bUTC\b|\bMFA\b")
    assert not (found := ours.search(said.replace("MB al día", ""))), f"{key}: «{found[0] if found else ''}» is a word of ours"


def test_he_is_told_whom_to_tell_when_something_did_not_go_well() -> None:
    for name, text in SENTENCES:
        if re.search(r"fall[óa]|no quedó|no pasó|no acabó|no se pud", text, re.IGNORECASE) and "puede fallar" not in text:
            assert re.search(r"Díselo a (Seguridad|Intelligence)", text), f"{name}: {text}"
