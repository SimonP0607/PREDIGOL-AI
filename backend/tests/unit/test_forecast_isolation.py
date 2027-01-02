"""A forecast is not a value and not a pick (plan F5): nothing that decides reads it.

PrediGol's forecast (``models.match_forecasts``) is what it expects of a match - a probability and the interval around it. The decision
layer (``intel.decisions``: edge, expected value, the ten filters) needs a price and the pick engine freezes what passed; neither may
take the forecast as an input, or the "probable" and the "well paid" would mix again in the numbers that decide, and a forecast that
moves for a reason of its own (a refit, a calibrator promoted, a price that went stale) would move a pick. The forecast is written by
one module, read by the page, by the AI's packet (a probability a review or a brief may cite - they can confirm, lower or reject, never
raise a probability or create a pick), by the AI's package (the forecasts of the counts, for the Statistics Agent in shadow: same
rule) and by the nightly proof that no packet read the future.

This file holds the door shut: the files that name the table, and the files that import the module that writes it, are listed here, with
why. A new reader fails the test until someone decides it may read."""

from __future__ import annotations

import ast
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src" / "fbi"
SCRIPTS = ROOT / "scripts"

TABLE = re.compile(r"\bmodels\.match_forecasts\b|\bFROM\s+match_forecasts\b|\bJOIN\s+match_forecasts\b")

NAMES_THE_TABLE = {
    "forecasting/match_forecast.py": "the writer: the only module that inserts, and the one that reads back its own rows",
    "api/services/market_probs.py": "C-14 (plan EA, EA-201): the published forecast's figure of an EVALUABLE market for the reader, and the figure of a model still in calibration for the owner only (decision D-EA-2); it reads, never writes, and nothing it serves feeds a pick or a decision",
    "picks/ideas/criteria.py": "IA-679 (the criteria of the seventh axis, read only): since when a forecast was being written at the moment a pick was given, so that the pick is asked about the figure the page was still showing",
    "chronicle/club_sheet_job.py": "IA-673 (the owner's eighth axis): of the matches a club has finished, how often what the page had seen likelier before each one happened, for the sheet the owner alone reads; it reads the last calibrated figure of before the kick-off, never writes, and nothing it makes feeds a forecast, a pick or a decision",
    "api/services/market_status.py": "AD-E01 (IA-070): the catalogue of market states asks whether a market has a model writing its forecast in the last 14 days (`models.match_forecasts`, counted, never its values); a state served to the contracts, never an input of a pick or a decision",
    "api/services/forecast.py": "the page of a match: the product's forecast (`forecast-v1`) and the Admin Console's preview, which also reads `family-v1` for a section of its own",
    "ai/packet.py": "the packet's `forecast` block: context a review or a brief may cite, never an input of a computation",
    "ai/package.py": "the `families` block of the `mcp-v1` package (IA phase 1): the forecasts of the counts (`family-v1`), read as of the pass's moment, that the Statistics Agent may cite in shadow - context, never an input of a computation",
    "intel/leakage.py": "the nightly proof (`forecast_known`) that no packet cited a forecast from after its moment",
    "intel/leakage_v11.py": "the nightly proof, said again (IA-663): the same rule, with a newer forecast explained when the pass that stated it had not closed at the "
                            "packet's moment; it reads when a forecast is known and whether one is there, never its values",
    "familylevel/match_job.py": "IA-578: which matches have both line-ups in and have not been stated with them yet (read-only: the rows are written by the writer), never an input",
    "families/score.py": "the scoreboard of the family forecasts (`family-v1`) after the matches: read-only, a measure of the research, never an input",
    "familydecisions/decide.py": "the decision layer for a family (F11, shadow): reads the last `family-v1` forecast of each selection to see which the model finds valuable; "
                          "the rows it writes are research under their own decision version, and the pipeline's decision layer does not import it",
    "research/trace.py": "the trace of the model code's promotions (F12): counts the stored forecasts per model version to say which code production used; read-only, never an input",
    "ai/exp_e10.py": "IA-399 and IA-688 (EXP-E10): a preregistered experiment counts the finished matches that had a 1X2 forecast stored before kick-off and, once "
                     "its sample is there, judges after the matches whether counting the regular starters missing unannounced improves it; read-only, a measure of "
                     "the research, never an input of a pick or a decision",
    "research/exp_e11.py": "IA-399 (EXP-E11): the sample of a preregistered experiment counts the last forecast before kick-off whose raw probability "
                           "strays from the market's it used; a measure of the research, read-only, never an input of a pick or a decision",
    "research/seal_b03.py": "IA-403 (AD-B03 v2): the stable seal judged after the matches - the readings of `forecast-v1-seal` in force at fixed "
                            "moments before kick-off against the result, beside `forecast-v1`; read-only, a measure for the owner's signature, "
                            "never an input of a pick or a decision",
    "research/noprice_b10.py": "IA-406 (AD-B10): the model's own calibrator judged after the matches on the readings of `forecast-v1-seal` that "
                               "had no price at all, against the result; read-only, a measure for the owner's signature, never an input of a "
                               "pick or a decision",
    "research/fresh_figure.py": "IA-715 (SA-IA715-HORA): the shadow version with the prices of now (`forecast-v1-fresh`) judged after the matches beside `forecast-v1`, the last of each before the "
                                "kick-off against the result; read-only, a measure for the owner's word, never an input of a pick or a decision",
    "research/pick_risks.py": "IA-724 (SA-IA724-RIESGOS): the page's figure a day before its match beside what became of it, read after the matches to measure the risks of a pick again; "
                              "it counts and answers, and writes nothing",
    "ops/owner_parlays.py": "IA-728: of each selection of the owner's own parlays, what the page gave it when he made the parlay, to ask after its match whether there had been a sign of what became of "
                            "it; told to him alone, read-only, never an input of a pick or a decision",
    "parlays/one_match.py": "IA-731 (SA-IA731-JUNTAS): what the page of a match that is over said last before it, read to ask whether several things of one match come in together as often as Mi "
                                  "parlay says; a measure, read-only, never an input of a pick, a parlay or a decision",
    "research/units_forward.py": "IA-722 (SA-IA722-PRECIO): what a price paid over the houses, with the page's figure of that moment, read after the matches to ask whether the units of the picks "
                                 "rest on something that goes on; it counts and judges, and writes nothing",
    "research/outcome_cal.py": "IA-407 (AD-B11): a calibrator fitted on every outcome, judged after the matches on the readings of `forecast-v1`, "
                               "`forecast-v1-seal` and `family-v1` against the result; read-only, a measure for the owner's signature, never an "
                               "input of a pick or a decision",
    "api/services/transparency.py": "«Cómo le va a PrediGol» (plan UX, A12): the forecast's calibration after the matches - the last forecast before kick-off against the result; read-only, never an input",
    "scripts/transparency_check.py": "the contrast of that page (A12): the same calibration counted by an independent query at each deploy; read-only",
    "scripts/ia_score_matrix.py": "AD-B04 (IA-074): the score matrix of each match beside what the page states (`forecast-v1`), over a READ ONLY "
                                  "connection; a measure of coherence printed for a person - never an input of a pick or a decision",
    "scripts/ia_single_figure.py": "AD-B05/AD-B09 (IA-083/IA-084): the page's stored sets (`forecast-v1`, `forecast-v1-seal`) beside the single "
                                   "figure, over a READ ONLY connection; a measure of parity printed for a person - never an input of a pick or a decision",
    "coverage/resolve.py": "C-16 (plan PM, PM-02-04): state 4 of availability asks only WHETHER a forecast is stored for the match and market "
                           "(``SELECT DISTINCT market_key``), never its values; nothing it answers feeds a pick or a decision",
    "coverage/model_segments.py": "PM-12-06 (IA-152): the owner's private evaluation by competition and coverage level scores the last "
                                  "`forecast-v1` set before kick-off against the result, over the weekly batch or a READ ONLY command; a "
                                  "measure, and the verdict it stores only gates state 5 of C-16 (behind its own switch) - never an input of "
                                  "a pick or a decision",
    "scripts/consumers_map.py": "RP-0.3 (IA-167): looks for the NAME of the table in the code to say who reads it; it reads source files, never the table, and nothing it prints feeds a pick or a decision",
    "scripts/compare_probabilities.py": "PICKS F3 (BE-021): puts the page's forecast beside the board's and Intelligence's probability, selection by selection, over a READ ONLY connection; "
                                        "a measure of whether the two agree, printed for a person - never an input of a pick or a decision",
    "research/protocol.py": "IA-598: the protocol SA-IA598-COUNTS says in its text where PrediGol's figure is read; it is words, it queries nothing",
    "scripts/ia_counts_ahead.py": "IA-598: sets the counts of `family-match-v1` a day before a match beside the prices of that moment, over a READ ONLY connection, for its registered "
                                  "protocol; printed for a person - never an input of a pick or a decision",
}

IMPORTS_THE_WRITER = {
    "picks/pipeline.py": "runs the writer as a step of its own, in a savepoint, after the forecasts of the models",
    "families/forecast.py": "the counts of F10 (halves, corners, cards): same table, version `family-v1` that the forecast of the page of the match never reads (only the Admin Console's preview does, apart)",
    "familylevel/job.py": "IA-564 (shadow): each family with the mean of each side multiplied by the week's level, written through the writer under a version of its own "
                          "(`family-level-v1`) and only beside a market the family has stated; read by the prices board alone (C-14, IA-571), a line at a time and only once it was measured; "
                          "never an input of a pick or a decision",
    "familylevel/own.py": "IA-567 (shadow): the shots and the shots on target, which no family states, written through the writer under a version of its own "
                         "(`family-own-v1`) that the owner's sheet of a match and the prices board (C-14, IA-571: the measured lines) ask for; never an input of a pick or a decision",
    "familylevel/match_job.py": "IA-578 and IA-582 (shadow): the corners, the cards, the shots and the fouls stated again with their match, written through the writer under a version "
                                "of its own (`family-match-v1`) that the prices board alone asks for (C-14), and only with FBI_FAMILY_MATCH on; never an input of a pick or a decision",
    "familylevel/starters_job.py": "IA-584 (shadow): only which matches are fit for a forecast (`fit_fixtures`); it stores what each man who starts will do in a table of its own "
                                   "(`intel.starter_forecasts`) that no reader, pick or decision reads",
}
"""(``api/services/forecast.py``, ``ai/packet.py`` and ``ai/package.py`` do not import it: they duplicate its constants and a test holds
them equal, so that neither the API nor the AI layer depends on the worker's package.)"""


def python_files(*roots: Path) -> list[Path]:
    return sorted(p for r in roots for p in r.rglob("*.py") if "__pycache__" not in p.parts)


def rel(path: Path) -> str:
    return path.relative_to(SRC).as_posix() if SRC in path.parents else f"scripts/{path.name}"


def test_only_the_listed_files_name_the_table() -> None:
    naming = {rel(p) for p in python_files(SRC, SCRIPTS) if TABLE.search(p.read_text(encoding="utf-8"))}
    # the script prints what the writer wrote through the writer's own module and the table's name in its queries
    allowed = set(NAMES_THE_TABLE) | {"scripts/match_forecast.py"}
    assert naming == allowed, (
        f"files naming models.match_forecasts that are not listed: {sorted(naming - allowed)}; "
        f"listed files that no longer do: {sorted(allowed - naming)}")


def imports_of(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            found.add(node.module)
            found.update(f"{node.module}.{a.name}" for a in node.names)
        elif isinstance(node, ast.Import):
            found.update(a.name for a in node.names)
    return found


def test_only_the_listed_files_import_the_module_that_writes_it() -> None:
    importing = {rel(p) for p in python_files(SRC, SCRIPTS) if "fbi.forecasting.match_forecast" in imports_of(p)}
    allowed = set(IMPORTS_THE_WRITER) | {"scripts/match_forecast.py"}
    assert importing == allowed, (
        f"files importing fbi.forecasting.match_forecast that are not listed: {sorted(importing - allowed)}; "
        f"listed files that no longer do: {sorted(allowed - importing)}")


PROOFS = {"intel/leakage.py", "intel/leakage_v11.py", "picks/ideas/criteria.py"}
"""The nightly proofs that no packet read the future, and what the owner's seventh axis is closed with: they name the table to check what a packet or a pick says of it, and decide nothing."""


def test_the_decision_layer_and_the_pick_engine_do_not_read_it() -> None:
    """The names, in words: whatever else changes, these never appear in a file that decides."""
    deciding = [p for p in python_files(SRC) if rel(p).split("/")[0] in {"intel", "picks", "domain"} and rel(p) not in PROOFS]
    assert deciding, "the decision layer and the pick engine are where the test looks"
    for path in deciding:
        text = path.read_text(encoding="utf-8")
        name = rel(path)
        if name == "picks/pipeline.py":
            # it runs the writer; it does not read the table nor take a forecast as an input to a pick
            assert not TABLE.search(text), name
            continue
        assert "match_forecast" not in text, f"{name} must not take PrediGol's forecast as an input: a forecast is not a value"


def test_the_probability_view_is_pure_and_reads_neither_the_forecast_nor_the_writer() -> None:
    """``market_view`` (the computation the forecast is written from, and decision-v2 measures against) takes rows and reads nothing; ``market_reader``
    reads the models' numbers and the market's consensus, never the stored forecast. Neither imports the writer (that would let a decision reach it)."""
    for name in ("market_view", "market_reader", "single_figure", "figure_text"):
        path = SRC / "forecasting" / f"{name}.py"
        text = path.read_text(encoding="utf-8")
        assert not TABLE.search(text), f"{name} must not name the forecast table"
        assert not [i for i in imports_of(path) if "match_forecast" in i], f"{name} must not import the writer"
    for name in ("market_view", "single_figure", "figure_text"):  # the single figure (AD-B05) and its text check (AD-B09) take rows too
        pure = imports_of(SRC / "forecasting" / f"{name}.py")
        assert not [i for i in pure if i.startswith(("psycopg", "fbi.api", "fbi.picks", "fbi.db"))], f"{name} takes rows: it opens no connection"
        assert "execute" not in (SRC / "forecasting" / f"{name}.py").read_text(encoding="utf-8")
    assert not [i for i in imports_of(SRC / "forecasting" / "figure_text.py") if i.startswith("fbi")], "the text check depends on nothing"
