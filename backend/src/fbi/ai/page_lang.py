"""The language of an article (IA-633).

WHY
---
On 28-dic-2026 UX asked that «Leer en…», under a story, lead first to an outlet in the reader's language. A story of the sweep of general news is
told by pages in many (``fbi.news.general``), and the page said only what each outlet is called. A stored article has had a language of its own
since the store exists (migration 0146) and only the feeds fill it: an article found by a search comes without one.

WHAT
----
Three things say it, in this order, and what none of them says is left unsaid (``of_article``):

1. the article's own, as it was stored (a feed's entry);
2. its address: a first step of the path or a first label of the host that is a language and nothing else («/es/», «/pt-br/», «en.as.com»). Only
   the eight languages whose code is not also the code of a country that speaks another one: «ar» is Arabic and Argentina, «co» Corsican and
   Colombia, «sv» Swedish and El Salvador;
3. its outlet's one language in the directory of sources (``outlet_sources.lang_of``).

WHAT IT DOES NOT DO. Store anything: an article found by a search keeps no language. Two articles with a language each are grouped into a story by
other rules than two without (``fbi.news.grouping``: ``_same_fact`` and ``_across``), so writing one on every article would change which stories
there are - that needs its own measure. Nor read the words of a title: a dozen words do not say a language safely.

Pure but for the pinned directory. A language says where to send a reader first, never anything of the news.
"""

from __future__ import annotations

import re
from typing import Final
from urllib.parse import urlparse

from fbi.ai import outlet_sources

VERSION: Final = "page-lang-v1"
MARKERS: Final = frozenset({"es", "en", "pt", "fr", "de", "it", "nl", "tr"})
"""What a step of an address means a language by, and no country of another language."""
_CODE: Final = re.compile(r"^[a-z]{2,3}$")
_LOCALE: Final = re.compile(r"^([a-z]{2})(?:[-_][a-z]{2})?$")
_SECOND_LEVEL: Final = frozenset({"co", "com", "org", "net", "gov", "ac", "edu", "or", "ne"})
"""«es.co.uk» is a site called «es», not the Spanish edition of «co.uk»."""


def of_address(url: str | None) -> str | None:
    """The language an address says by itself, or None: «https://www.goal.com/es/noticias/…» and «https://en.as.com/…»."""
    raw = (url or "").strip()
    if not raw:
        return None
    try:
        parts = urlparse(raw if "://" in raw else f"https://{raw}")
        host = (parts.hostname or "").lower()
    except ValueError:
        return None
    step = _LOCALE.match(next((s for s in parts.path.split("/") if s), "").lower())
    if step is not None and step.group(1) in MARKERS:
        return step.group(1)
    labels = host.removeprefix("www.").split(".")
    edition = len(labels) >= 4 or (len(labels) == 3 and not (len(labels[2]) == 2 and labels[1] in _SECOND_LEVEL))
    return labels[0] if edition and labels[0] in MARKERS else None


def of_article(*, stored: str | None, url: str | None) -> str | None:
    """What a reader is told of an article: what was stored with it, or its address, or its outlet's one language. None when none of them says."""
    own = (stored or "").strip().lower()
    if _CODE.match(own):
        return own
    return of_address(url) or outlet_sources.lang_of(outlet_sources.host_of(url))
