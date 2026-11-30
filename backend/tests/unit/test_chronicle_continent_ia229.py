"""IA-229: the code of a table zone (``europe``) names no continent, and a chronicle may not either.

Measured in production on 29-nov-2026 (14 days, 2.363 chronicles): 778 plans carry ``zone`` or ``pressure`` = ``europe``, the code of the places of ANY
international club competition, and 22 chronicles of Thailand, Japan, South Korea and Paraguay spoke of a «European» place - 17 of them in the 14 hours after
IA-222 stopped reading «European» as a name. The prompt's glossary never said what the code means (the readers' narrative's does). These tests hold both
halves: the prompt explains the code and gives the words for it, and the verifier refuses the continent in either language unless a name of the match, a
cited fact outside the codes or a cited claim says it."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any, cast

from fbi.chronicle import verify, writer
from fbi.narrative.job import fold
from tests.unit.test_chronicle_verify import CLAIMS, one


def facts(*params: dict[str, Any]) -> Any:
    return cast(Any, [SimpleNamespace(params=p) for p in params])


def test_the_prompt_says_what_the_code_means_and_which_words_to_use() -> None:
    for kind in ("table.position", "table.pressure"):
        assert "europe = international places" in writer.GLOSSARY[kind], kind
    assert "zone: the same codes" in writer.GLOSSARY["table.gap"]
    assert "«plazas internacionales» / «international places»" in writer.SYSTEM
    assert "NEVER write Europa, europea, europeo, Europe or European" in writer.SYSTEM
    assert writer.PROMPT_REVISION == 3, "a changed prompt is a new revision: the chronicles written with it are told apart"


def test_the_words_the_prompt_gives_name_no_continent() -> None:
    for text in ("El equipo pelea por las plazas internacionales.", "The team are fighting for the international places."):
        assert verify.CONTINENT.search(fold(text)) is None


def test_a_table_fact_does_not_give_the_continent_but_a_name_or_a_claim_does() -> None:
    assert not verify.continent_given(facts({"zone": "europe", "gap": 6, "team": "Sukhothai FC"}, {"pressure": "europe"}), [], {})
    assert verify.continent_given(facts({"competition": "UEFA Europa League"}), [], {})
    assert verify.continent_given(facts({"zone": "europe"}), ["E:1"], {"E:1": "El club aspira a competiciones europeas, según su presidente."})
    assert not verify.continent_given(facts({"zone": "europe"}), ["E:1"], {"E:2": "competiciones europeas"}), "only a claim the sentence cites"


def test_a_sentence_that_names_the_continent_from_a_table_fact_is_refused_in_both_languages() -> None:
    v = one("que_se_juega", "El Getafe llega en el puesto 17, lejos de la zona europea.", "Getafe arrive in 17th place, far from the European zone.",
            ["P:stakes.home"])
    whys = [d.why for d in v.dropped]
    assert len(whys) == 2 and all(w.startswith("names a continent no fact has") for w in whys), whys
    noun = one("que_se_juega", "El Getafe llega en el puesto 17, lejos de Europa.", "Getafe arrive in 17th place, far from Europe.", ["P:stakes.home"])
    assert all(d.why.startswith("names a continent no fact has") for d in noun.dropped) and len(noun.dropped) == 2


def test_a_cited_claim_that_says_it_in_its_own_words_supports_it() -> None:
    texts = {**CLAIMS, "E:102": "Marca apunta a que Juan Iglesias podría volver para las competiciones europeas."}
    v = one("novedades", "Según Marca, Juan Iglesias podría volver para las competiciones europeas.",
            "According to Marca, Juan Iglesias could return for the European competitions.", ["E:102"], texts=texts)
    assert not any("continent" in d.why for d in v.dropped), [d.as_json() for d in v.dropped]
