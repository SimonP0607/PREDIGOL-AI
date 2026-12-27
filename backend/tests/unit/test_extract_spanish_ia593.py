"""IA-593: the extractor of who plays, told how to write its sentence (``extract-v6``). It asks for the very facts of ``extract-v1`` in the same form, and takes
its place only by the owner's word."""

from __future__ import annotations

import pytest

from fbi.ai import gates, outputs, prompts
from fbi.ai.agents.registry import AGENTS, REGISTRY
from fbi.ai.collectors import extract_request, extract_user
from fbi.ai.config import AiSettings
from fbi.analyst.search import SearchResult

USER = extract_user({"home": "Catanzaro", "away": "Arezzo", "kickoff_at": "2026-12-27T19:00:00+00:00", "competition": "Serie B"},
                    {"R1": SearchResult(url="https://giornale.example/1", title="Renzi", publisher="Giornale", published_at=None, retrieved_at="2026-12-27T08:00:00+00:00",
                                        snippet="Renzi non è al meglio.")})


@pytest.mark.parametrize(("raw", "on"), [(None, False), ("", False), ("off", False), ("shadow", False), ("si", False), ("on", True), (" ON ", True), ("1", True)])
def test_only_a_word_that_says_so_changes_who_reads(monkeypatch: pytest.MonkeyPatch, raw: str | None, on: bool) -> None:
    if raw is None:
        monkeypatch.delenv("FBI_AI_EXTRACT_SPANISH", raising=False)
    else:
        monkeypatch.setenv("FBI_AI_EXTRACT_SPANISH", raw)
    settings = AiSettings.from_env()
    assert settings.extract_spanish is on and settings.public()["extract_spanish"] is on
    assert gates.switch_words(settings).get("extract_spanish") == ("on" if on else None), "putting the code in place is not a change of the owner's words"


def test_the_extractor_of_today_is_asked_as_it_always_was() -> None:
    asked = extract_request(USER)
    assert (asked.system, asked.user) == (prompts.EXTRACT_SYSTEM, USER)


def test_the_new_one_asks_for_the_same_facts_in_the_same_form() -> None:
    today, new = extract_request(USER), extract_request(USER, spanish=True)
    assert new.system == prompts.EXTRACT_V6_SYSTEM and new.user == USER + prompts.EXTRACT_V6_LAST, "the last thing it reads says the language"
    assert (new.schema, new.schema_name, new.max_tokens) == (today.schema, today.schema_name, today.max_tokens)
    assert new.system.startswith(today.system), "the task is the one of today, word for word; what follows is how to write the sentence"
    assert "ALWAYS in Spanish" in new.system and new.user.endswith("also when the result is written in another language.")


def test_it_is_an_agent_of_its_own_until_the_owner_says_so() -> None:
    spec = next(s for s in AGENTS if s.agent == "spanish_extractor")
    entry = REGISTRY.in_force("spanish_extractor")
    assert spec.replaces == "extractor" and entry.version == prompts.EXTRACT_V6_VERSION == "extract-v6" and entry.born_as == "CHALLENGER"
    assert REGISTRY.in_force("extractor").version == prompts.EXTRACT_VERSION == "extract-v1"
    surface = next(s for s in outputs.SURFACES if s.name == "extract-v1")
    assert surface.versions == ("extract-v1", "extract-v6"), "one form, whichever of the two is asked"
