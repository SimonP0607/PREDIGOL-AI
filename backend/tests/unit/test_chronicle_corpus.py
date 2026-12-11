"""IA-342: the sentences about past matches read by hand on 10-dic-2026, kept as a test.

``tests/fixtures/chronicle_corpus/past_matches.jsonl`` holds sentences the readers' chronicle wrote about real matches - where a past
meeting was played, in what order a side's last results came, whose record at which venue, what a first leg left - each with the facts
it cited and what a person who read it against those facts found:

- ``refuse``: false, or readable two ways with one of them false. From the read-only replay of seven days of readers' chronicles (782
  sentences the checks of IA-336 to IA-339 refuse and the code deployed that day accepted; a sample of each kind, in both languages) and
  seven sentences the LAB A/B's branch accepted and a person read false or misleading (a side called «el visitante» of a match it
  hosted, «City» taken for nobody, a score told with its host's goals second).
- ``pass``: true. The 53 sentences earlier versions of the checks refused wrongly («Swansea ganó los dos últimos enfrentamientos con
  Bolton: 2-0 en casa…» given to Bolton; «el Rio Ave ganó 3-1 en casa» taken for Casa Pia), and the sentences of the two LAB A/B read one
  by one.
- ``open``: false and judged by no check yet. Counted, never asserted: the day a check refuses one, it moves to ``refuse``.

No change to a check may turn a ``refuse`` into something a reader is shown, nor take a ``pass`` away from them, without this test
saying which sentence. The corpus grows with every LAB that is read by hand.

IA-344: ``rounds.jsonl`` holds what the readers' chronicles of 21 days said of the ROUND of a knockout match and of how it is settled (133
matches, read on 11-dic-2026 against the calendar): each sentence with the provider's round, what the packet's phase knew of the tie
(``tie``: a single match, the first or the second leg, or nothing) and the section it was written in. ``refuse``: «Es una final a partido
único» of the first leg of a final, «un partido de eliminatoria en el que el ganador avanza» of a first leg, «semifinal» of the 27
matches the provider filed as «Semi-finals» (``round_size``; it was the fourth round), «16 avos de final» of a round of 16. ``pass``:
the same words where they are true, and a round called by its name."""

from __future__ import annotations

import datetime as dt
import json
from collections import Counter
from pathlib import Path
from typing import Any

from fbi.api.services import story
from fbi.narrative import job as un

CORPUS = Path(__file__).resolve().parents[1] / "fixtures" / "chronicle_corpus" / "past_matches.jsonl"
ROUNDS = CORPUS.with_name("rounds.jsonl")
CHECK_OF = {"meeting": "meeting", "role": "meeting", "score order": "meeting", "later": "order", "earlier": "order", "latest": "order",
            "record": "record", "tie worth": "tie", "first leg": "tie", "tie format": "legs", "round name": "round"}
"""Which check refuses each kind of false sentence."""
WHOLE_ROUNDS = {"open/round name": 2, "open/tie format": 4, "pass/round name": 95, "pass/tie format": 117, "refuse/round name": 38, "refuse/tie format": 31}
WHOLE = {"open/meeting": 1, "open/results": 1, "open/role": 1, "pass/later": 1, "pass/latest": 12, "pass/meeting": 174,
         "pass/results": 59, "pass/role": 21, "refuse/earlier": 30, "refuse/first leg": 6, "refuse/later": 36, "refuse/latest": 24,
         "refuse/meeting": 112, "refuse/record": 18, "refuse/role": 12, "refuse/score order": 4, "refuse/tie worth": 20}
"""How many rows of each verdict and kind the corpus has: a row lost or relabelled is seen here."""


def corpus(path: Path = CORPUS) -> list[dict[str, Any]]:
    with path.open(encoding="utf-8") as lines:
        return [json.loads(line) for line in lines if line.strip()]


def judged(row: dict[str, Any]) -> dict[str, str | None]:
    """What each check of a past match says of the sentence, with the facts it cited and nothing else (as ``check_sentence`` calls them)."""
    if "round" in row:
        return judged_round(row)
    cited = [story.Fact(f["ref"], "h2h", f["code"], f["p"]) for f in row["facts"]]
    text, lang, home, away = str(row["text"]), str(row["lang"]), str(row["home"]), str(row["away"])
    whole = un.fold(text)
    inp = un.NarrativeInput(fixture_id=0, packet_id=0, data_at=dt.datetime(2026, 12, 10, tzinfo=dt.UTC), story_hash="corpus", home=home,
                            away=away, competition="", facts=tuple(cited), news=(), caps={})
    played_in = tuple({str(c) for f in cited if f.code == "result" and (c := f.params.get("competition"))})
    return {"meeting": un._meeting_problem(whole, lang, cited, home, away, text),
            "order": un._order_problem(whole, lang, cited, home, away, played_in),
            "record": un._record_venue_problem(whole, lang, cited),
            "tie": un._tie_problem(whole, lang, cited, inp, text)}


def judged_round(row: dict[str, Any]) -> dict[str, str | None]:
    """IA-344: what the checks of the round say of a sentence, given the provider's round and what the packet's phase knew of the tie."""
    lead = [story.Fact("P:fixture", "summary", "match_intro", {"competition": row["competition"], "round": row["round"]})]
    if row["tie"] == "second_leg":
        lead.append(story.Fact("P:dossier.context.second_leg", "summary", "first_leg", {"home_goals": 0, "away_goals": 0}))
    inp = un.NarrativeInput(fixture_id=0, packet_id=0, data_at=dt.datetime(2026, 12, 11, tzinfo=dt.UTC), story_hash="corpus",
                            home=str(row["home"]), away=str(row["away"]), competition=str(row["competition"]), facts=tuple(lead),
                            news=(), caps={}, tie={**({"kind": row["tie"]} if row["tie"] else {}),
                                                   **({"round_size": row["round_size"]} if row.get("round_size") else {})})
    whole, lang, section = un.fold(str(row["text"])), str(row["lang"]), str(row["section"])
    return {"legs": un._legs_problem(whole, lang, lead if section == "summary" else [], inp, section),
            "round": un._round_problem(whole, lang, inp)}


def told(row: dict[str, Any]) -> str:
    return f"[{row['lang']}] {row['home']} - {row['away']}: {row['text']}"


def test_the_corpus_is_whole() -> None:
    rows = corpus()
    assert dict(sorted(Counter(f"{r['expect']}/{r['kind']}" for r in rows).items())) == WHOLE
    assert {r["expect"] for r in rows} == {"refuse", "pass", "open"} and {r["lang"] for r in rows} == {"es", "en"}
    assert all(r["facts"] and r["text"] and r["source"] for r in rows), "every sentence with the facts it cited and where it was read"
    assert len({(r["lang"], r["home"], r["away"], r["text"], r["expect"]) for r in rows}) >= len(rows) - 6, "the same sentence twice"


def test_the_corpus_of_rounds_is_whole_ia344() -> None:
    rows = corpus(ROUNDS)
    assert dict(sorted(Counter(f"{r['expect']}/{r['kind']}" for r in rows).items())) == WHOLE_ROUNDS
    assert {r["lang"] for r in rows} == {"es", "en"} and all(r["text"] and r["round"] and r["source"] for r in rows)
    assert {r["tie"] for r in rows} <= {*un.TIE_KINDS, None} and len({(r["lang"], r["home"], r["away"], r["text"]) for r in rows}) == len(rows)
    assert not [told(r) for r in rows if r["expect"] == "open" and any(judged(r).values())], "an open sentence a check now refuses: relabel it"


def test_what_was_read_false_stays_refused() -> None:
    shown = [told(r) for r in corpus() + corpus(ROUNDS) if r["expect"] == "refuse" and judged(r)[CHECK_OF[r["kind"]]] is None]
    assert not shown, f"{len(shown)} sentences read false would be shown to readers:\n" + "\n".join(shown[:12])


def test_what_was_read_true_goes_through() -> None:
    lost = [f"{told(r)}\n    -> {next(why for why in judged(r).values() if why)}" for r in corpus() + corpus(ROUNDS)
            if r["expect"] == "pass" and any(judged(r).values())]
    assert not lost, f"{len(lost)} sentences read true would be taken from readers:\n" + "\n".join(lost[:12])
