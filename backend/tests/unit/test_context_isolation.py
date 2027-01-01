"""What PrediGol says about a match's context is not an input of what it predicts (plan F6, pre-match v3).

The weighted head-to-head, the scenarios of a table or a tie, the factors registry and the tactical profile are DESCRIPTIONS: the AI packet
carries them so the brief can reason about them, the match page shows them to the owner, and ``intel.context_factors`` says which of them
(if any) an experiment has shown to add something. Until one is promoted by a person with the evidence in the registry, no model, pick,
forecast or settlement reads them - and the fingerprint of the model code (``fbi.core.version``) does not move when they change, which is
only true because they live outside the packages it covers. Each module is listed with the files that import it, and why; a new importer
fails the test until someone decides it may."""

from __future__ import annotations

import ast
from pathlib import Path

from fbi.core.version import MODEL_PACKAGES

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src" / "fbi"
SCRIPTS = ROOT / "scripts"

CONTEXT_MODULES: dict[str, dict[str, str]] = {
    "fbi.intel.h2h": {
        "ai/packet.py": "the packet: the head-to-head of the match, weighed, as of its moment",
        "intel/dossier.py": "the dossier: how much the head-to-head is worth (its words, read by the narrative)",
        "intel/factors.py": "the registry: the key and the version of the head-to-head, which a validation is about",
        "intel/leakage.py": "the nightly proof: the rule h2h_known (it reads the constant N and nothing else)",
        "intel/leakage_v11.py": "the nightly proof, said again (IA-663): the same rule with a meeting read again explained (the same constant and nothing else)",
        "api/services/center.py": "the match page: the same head-to-head, asked for now",
    },
    "fbi.competitions.scenarios": {
        "competitions/scenario_store.py": "the shadow store (IA-082): a competition season as known at a moment, our goal model's "
                                          "distributions, and the append-only record of the readings",
        "competitions/scenario_replay.py": "the closing test (IA-082): a closed season replayed day by day against its final table",
        "competitions/season_outlook.py": "how a season ends (IA-696): what a page shows of the seasons the engine played out, and the table it is kept in",
        "scripts/ia_scenarios.py": "the command (IA-082): read, compare with stakes-v5, replay (read-only) and the shadow step",
        "chronicle/plan.py": "the single chronicle's plan (IA-103) reads only the name of the fact that a team has no proved objective "
                             "left (FACT_NO_OBJECTIVE), to authorise that class of sentence; it runs nothing of the engine",
        "chronicle/review_v2.py": "the factual review of the single chronicle (IA-118) reads the same name (FACT_NO_OBJECTIVE) to check "
                                  "«nothing at stake» against the engine's reading after the match; it runs nothing of the engine",
        "ai/stakes_facts.py": "what each team plays for as a calculated context fact (RP-4.2): it reads the names of the engine's "
                                        "own facts (FACT_NO_OBJECTIVE, NOT_CODED) and says what the stored reading proved; it runs nothing of the engine",
    },
    "fbi.intel.scenarios": {
        "ai/packet.py": "the packet: what the match alone does to its table and to its tie, as of its moment",
        "intel/factors.py": "the registry: the key and the version of the scenarios, which a validation is about",
    },
    "fbi.intel.tactics": {
        "intel/dossier.py": "the dossier: the observable tactics of each side, as of the packet's moment (and which sheets are crossed)",
        "intel/factors.py": "the registry: the key and the version of the tactics, which a validation is about",
        "intel/leakage.py": "the nightly proof: the rule tactics_known (it reads the constants N and WINDOW and nothing else)",
        "intel/leakage_v11.py": "the nightly proof, said again (IA-662): the same rule with what v9 takes for a leak and is not one (the same two constants and nothing else)",
        "scripts/context_ab.py": "the measurement of the owner's second axis (IA-522): the formations of each side as of kick-off, to "
                                 "know when a chronicle would have told another formation; it reads, and no model production reads is trained",
    },
    "fbi.intel.factors": {
        "ai/views.py": "what each reader of the packet reads: the pick reviewer is not given the blocks of a factor that is still DESCRIPTIVE "
                       "(it reads the catalogue's keys and blocks and the words DESCRIPTIVE and VALIDATED, and nothing else)",
        "ai/brief.py": "the brief: which block of the packet carries which factor, so that a reason for a selection that rests on a "
                       "DESCRIPTIVE one is refused (it reads the catalogue and the words DESCRIPTIVE and VALIDATED)",
        "ai/packet.py": "the packet: the status of each context factor as of its moment, and the status each block says",
        "ai/stats_factors.py": "the Statistics Agent (phase 4): which blocks and driver codes of the packet a stance may not rest on while a factor is "
                               "DESCRIPTIVE, and the two relations it records as DESCRIPTIVE in the registry (it reads the catalogue's keys and blocks "
                               "and the words DESCRIPTIVE and VALIDATED, and nothing else; it never validates)",
        "intel/leakage.py": "the nightly proof: the rule factors_known (it reads the catalogue's keys and blocks and nothing else)",
        "intel/factor_block.py": "the typed facts of the structured-context block (RP-4.5): their first row in the registry and the coverage of every "
                                 "factor's status (it writes DESCRIPTIVE rows by the system and reads statuses; it validates nothing)",
        "intel/factor_residual.py": "the residual test of a factor against the market (RP-4.5): the names of the two measured states its verdict "
                                    "supports; it reads no model, no forecast and no packet, and writes nothing",
        "familydecisions/decide.py": "the decision of a family (F11, shadow) writes on its record which context factors could explain the family and "
                                     "the standing each had when it decided (it reads each factor's version and the words DESCRIPTIVE and VALIDATED, and "
                                     "nothing else; the state, the score and the stake of the decision are the same with or without them: held by "
                                     "tests/unit/test_familydecisions_decide.py)",
        "api/services/intelligence.py": "the console's page of the registry: the catalogue, the standing of each factor and the decisions "
                                        "behind it, read and shown to the owner (it writes nothing: only the person's door below does)",
        "scripts/context_factors.py": "the person's door: list, history, promote and retire a factor",
    },
}
"""Module -> the files that may import it (a path under ``src/fbi``, or ``scripts/<name>``), each with its reason."""

DECIDING = set(MODEL_PACKAGES) | {"picks", "parlays", "market", "odds", "datasets", "forecasting", "settlement"}
"""The packages that train a model, predict, price, decide or settle."""


def python_files(*roots: Path) -> list[Path]:
    return sorted(p for r in roots for p in r.rglob("*.py") if "__pycache__" not in p.parts)


def rel(path: Path) -> str:
    return path.relative_to(SRC).as_posix() if SRC in path.parents else f"scripts/{path.name}"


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


def test_the_modules_live_outside_the_model_packages() -> None:
    """A change to them must not renew the version of every model (``fbi.core.version``)."""
    for module in CONTEXT_MODULES:
        top = module.split(".")[1]
        assert top not in MODEL_PACKAGES, f"{module} would change the fingerprint of the model code"
        assert (SRC / Path(*module.split(".")[1:])).with_suffix(".py").exists(), f"{module} is listed and does not exist"


def test_only_the_listed_files_import_each_module() -> None:
    for module, allowed in CONTEXT_MODULES.items():
        own = (Path(*module.split(".")[1:])).with_suffix(".py").as_posix()
        importing = {
            rel(p) for p in python_files(SRC, SCRIPTS)
            if rel(p) != own and any(name == module or name.startswith(module + ".") for name in imports_of(p))
        }
        assert importing == set(allowed), (
            f"{module}: imported by files that are not listed: {sorted(importing - set(allowed))}; "
            f"listed files that no longer import it: {sorted(set(allowed) - importing)}")


def test_nothing_that_trains_predicts_prices_decides_or_settles_imports_them() -> None:
    deciding = [p for p in python_files(SRC) if rel(p).split("/")[0] in DECIDING]
    assert deciding, "the packages that decide are where the test looks"
    for path in deciding:
        names = imports_of(path)
        for module in CONTEXT_MODULES:
            assert not any(n == module or n.startswith(module + ".") for n in names), (
                f"{rel(path)} takes {module} as an input: it is context, not a model feature")
