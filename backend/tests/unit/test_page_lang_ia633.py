"""IA-633 (asked by UX on 28-dic-2026): the language of each article of a story, C-06 1.3.

«Leer en…» under a general story should lead first to an outlet the reader can read. What says an article's language - what was stored with it,
its address, its outlet's one language in the directory - and that what none of them says is left out, never guessed. Nothing is stored: two
articles with a language each are grouped by other rules than two without (``fbi.news.grouping``).
"""

from __future__ import annotations

import inspect
import re
from typing import Any

import pytest
from pydantic import ValidationError

from fbi.ai import outlet_sources, page_lang
from fbi.ai.source_registry import bundled_directory
from fbi.api.contracts.intelligence.projection import to_public
from fbi.api.contracts.intelligence.stories import News, StorySource
from fbi.news import search_bank, sweep
from fbi.newsdesk import reads
from tests.unit import news_contract_world as world

CODE = re.compile(r"[a-z]{2,3}")


@pytest.mark.parametrize(("url", "want"), [
    ("https://www.goal.com/es/noticias/un-fichaje/abc", "es"),
    ("https://www.goal.com/en-gb/news/a-signing/abc", "en"),
    ("https://www.goal.com/pt-br/noticias/uma-contratacao/abc", "pt"),
    ("https://www.marca.com/en/football/real-madrid/2026/12/28/x.html", "en"),
    ("https://en.as.com/soccer/a-signing-n/", "en"),
    ("https://es.uefa.com/uefachampionsleague/news/x/", "es"),
    ("es.uefa.com/noticias/x", "es"),
    # a step that is not a language, or is one and a country of another language too
    ("https://www.marca.com/futbol/real-madrid/2026/12/28/x.html", None),
    ("https://www.tycsports.com/ar/futbol/x.html", None),
    ("https://www.goal.com/co/noticias/x", None),
    ("https://www.elsalvador.com/sv/deportes/x", None),
    ("https://www.espn.com.co/futbol/nota/_/id/1", None),
    ("https://colombia.as.com/futbol/x.html", None),
    # «en-vivo» is Spanish for «live», not English for anything
    ("https://www.futbolred.com/en-vivo/partido/x", None),
    # a site called «es» under a country's «co», not the Spanish edition of anything
    ("https://es.co.uk/noticias/x", None),
    ("https://it.com/x", None),
    ("", None),
    (None, None),
    ("http://[not-an-address", None),
])
def test_an_address_says_a_language_only_when_a_step_of_it_is_one_and_nothing_else(url: str | None, want: str | None) -> None:
    assert page_lang.of_address(url) == want


def test_the_directory_gives_an_outlet_its_one_language_and_none_when_it_writes_in_several() -> None:
    assert outlet_sources.lang_of("marca.com") == outlet_sources.lang_of("www.marca.com") == "es"
    assert outlet_sources.lang_of("colombia.as.com") == "es"  # a desk on its house's address
    assert outlet_sources.lang_of("bbc.com") == "en" and outlet_sources.lang_of("ge.globo.com") == "pt"
    assert outlet_sources.lang_of("lanazione.it") == "it" and outlet_sources.lang_of("kicker.de") == "de"
    assert outlet_sources.lang_of("fifa.com") is None  # the directory says three
    assert outlet_sources.lang_of("sitio.ejemplo.invalid") is None and outlet_sources.lang_of(None) is None and outlet_sources.lang_of("") is None
    # the house writes in English and this desk of it in Spanish: told by hand
    assert outlet_sources.lang_of("espn.com") == "en" and outlet_sources.lang_of("espndeportes.espn.com") == "es"
    known = outlet_sources._langs()
    assert len(known) > 1500 and all(CODE.fullmatch(code) for code in known.values())
    several = {s.domain for s in bundled_directory().sources if s.domain and re.search(r"[,;/]", str(s.record.get("idiomas") or ""))}
    assert several and not (several & set(known)) - set(outlet_sources.EDITIONS)


def test_what_was_stored_goes_first_then_the_address_then_the_outlet() -> None:
    assert outlet_sources.lang_of("goal.com") == "pt"  # the directory lists its desk of Brazil
    assert page_lang.of_article(stored="pt", url="https://www.goal.com/es/noticias/x") == "pt"
    assert page_lang.of_article(stored=None, url="https://www.goal.com/es/noticias/x") == "es"
    assert page_lang.of_article(stored=None, url="https://www.goal.com/br/noticias/x") == "pt"
    assert page_lang.of_article(stored=" ES ", url="https://www.bbc.com/sport/football/x") == "es"
    # what is not a code is not taken for one
    assert page_lang.of_article(stored="en-US", url="https://www.marca.com/futbol/x.html") == "es"
    assert page_lang.of_article(stored="", url="https://sitio.ejemplo.invalid/x") is None
    assert page_lang.of_article(stored=None, url=None) is None


def _articles(node: Any) -> list[dict[str, Any]]:
    """Every article of an answer, as the answer writes it."""
    if isinstance(node, dict):
        return ([node] if "url" in node and "known_at" in node else []) + [a for value in node.values() for a in _articles(value)]
    return [a for value in node for a in _articles(value)] if isinstance(node, list) else []


def _languages(answer: Any) -> dict[str, str]:
    """Each article's address -> its language, «absent» when the answer does not carry the key at all."""
    return {a["url"]: a.get("lang", "absent") for a in _articles(world.dumped(answer))}


def test_the_answer_carries_the_language_of_each_article_and_leaves_out_the_one_nothing_says() -> None:
    private = world.c06_cases()["portada_barrido"]
    want = {"https://diario.ejemplo.invalid/fichajes/l-ejemplo": "es",  # stored with it
            "https://radio.ejemplo.invalid/deportes/l-ejemplo": "absent",  # nothing says it: no key, not a null
            "https://portal.ejemplo.invalid/en/l-ejemplo": "en"}  # its address
    for answer in (private, to_public(private, News)):
        assert answer.contract_version == News.CONTRACT_VERSION == "1.3.0"
        got = _languages(answer)
        assert {url: got[url] for url in want} == want
        assert {lang for url, lang in got.items() if url not in want} == {"absent"}  # the other story of the page: nothing says its article's
    # the other examples have no language to say, and say none
    assert set(_languages(world.c06_cases()["noticia"]).values()) == {"absent"}


def test_it_is_optional_and_a_code() -> None:
    schema = StorySource.model_json_schema()
    assert "lang" in schema["properties"] and "lang" not in schema["required"]
    base = next(a for a in _articles(world.dumped(to_public(world.c06_cases()["portada_barrido"], News))) if "lang" not in a)
    assert StorySource.model_validate(base).lang is None
    assert StorySource.model_validate(base | {"lang": "pt"}).lang == "pt"
    for bad in ("EN", "en-us", "español", ""):
        with pytest.raises(ValidationError):
            StorySource.model_validate(base | {"lang": bad})


def test_the_read_brings_what_was_stored_and_no_writer_of_articles_stores_one() -> None:
    assert reads.Item.__dataclass_fields__["lang"].default is None
    assert re.search(r"\bi\.lang\b", reads.ITEMS_SQL)
    # an article found by a search is stored without a language: one on each would change how they are grouped into stories
    for module in (sweep, search_bank):
        assert not re.search(r"\blang\s*=", "\n".join(line for line in inspect.getsource(module).splitlines() if "store.Article(" in line
                                                       or "source_title=" in line))
