"""What each reader of a packet reads of it (plan F6).

A packet says everything PrediGol can say about a match as of a moment. Two readers take it to a language model, and they do not need
the same part of it:

* **The brief** (``fbi.ai.brief``: the economical model, one call per match, a fraction of a cent) reads the packet whole. It DESCRIBES the
  match for the owner, and the server refuses a reason for a selection that rests on a context block nobody has validated.
* **The pick reviewer** (``fbi.ai.review``: Sonnet, Opus on the last look - the dearest call PrediGol makes and the one whose answer
  weighs on whether a pick is shown) reads the packet as it was before plan F6, until a person validates what packet-v8 added. The
  weighted head-to-head, the scenarios, the tactics and the registry of the factors describe a match and no experiment has shown that
  they predict anything: a block that must not weigh on a pick is a block the reviewer is not given. It is also what keeps a review at the
  price it has - those blocks are about half as many tokens again as the packet had, and every review reads all of the packet it is given.

A factor a person has VALIDATED (``intel.context_factors``: who, which experiment, what it showed) is given back to the reviewer whole,
with its entry in the registry, from the next packet on. ``review_view`` reads only what the packet itself says about that
(``factors``, written from the registry when the packet was built): the safe side of every doubt is DESCRIPTIVE, which stays out.

The same view is what the reviewer's claims are checked against and what its answer is remembered by: a number that only a block it was
not given contains does not support a claim, and a change that only a block it was not given shows does not buy a second review.

Everything here is a pure function of a packet's content: nothing is read from the database and nothing is written.
"""

from __future__ import annotations

import copy
from collections.abc import Sequence
from typing import Any, Final

from fbi.ai.packet import Packet, content_hash
from fbi.intel import factors

PLAIN: Final[dict[str, tuple[str, ...] | None]] = {
    factors.H2H: ("n", "home_view"),
    factors.SCENARIOS: None,
    factors.TACTICS: None,
}
"""The context factors whose block the reviewer is not given while they are DESCRIPTIVE, each with the keys of its block that the packet
carried before plan F6 and that the reviewer keeps (``None``: the block did not exist and is left out whole). A factor of the catalogue
that is in neither this table nor ``OLDER`` is left out whole: not knowing is DESCRIPTIVE."""

OLDER: Final = frozenset({factors.CALENDAR})
"""The context factors whose block is older than the registry: ``schedule`` came with packet-v7 and says nothing of its own status, and the
reviewer has always read it. What happens to it is not a question of plan F6."""

HIDDEN_MISSING: Final = frozenset({"factors"})
"""The names in a packet's ``missing`` that speak of a block the reviewer is not given (the registry could not be read)."""

CODE_BLOCKS: Final = ("table_moves", "table_secured", "table_enough", "table_games", "match_stakes", "calendar_notes", "table_record", "as_ended",
                      "table_form", "market_form", "count_form", "news_certainty", "absence_causes")
"""IA-354: the blocks of a packet that only CODE reads: no model is given them - not the pick reviewer (``review_view``), not the
brief, which reads the rest of the packet whole (``model_view``), and the agents' package never took a block it does not name
(``fbi.ai.package``). ``table_moves`` is the table of the match's stage after each of its results as the stakes read it
(``fbi.ai.context.after_match``), kept for a sentence the code writes in the readers' chronicle
(``fbi.api.services.story.move_facts``). It describes the match and no experiment has shown it predicts anything; and a block a
reader is not given cannot move that reader's hash (``review_hash``), so it never buys a review. A block that only code reads is
named here BEFORE it is added to a packet. IA-376: ``table_secured``, whether a side can no longer finish outside the places of the
competition's own next phase (``fbi.ai.context.next_phase_secured``), kept for another sentence the code writes
(``fbi.api.services.story.secured_facts``). IA-389: ``table_enough``, the least result of its last match that would put a side there
whatever the others give (``fbi.ai.context.next_phase_with``), for one more (``fbi.api.services.story.enough_facts``). IA-515:
``table_games``, the matches each side has played and those of the clubs its distances are measured to (``fbi.ai.context.Stakes.games``),
for what the code writes next to a distance and of the matches left (``fbi.api.services.story.games_facts``). IA-517:
``match_stakes``, what the scenarios engine has proved of each side's objectives now and after each result of the match
(``fbi.ai.match_stakes``), for the sentences of what the match decides (``fbi.api.services.story.stakes_facts``). IA-520:
``calendar_notes``, each side's run of matches at home or away and its next match with its opponent (``fbi.ai.packet.CALENDAR_NOTES``),
for the sentences of the calendar (``fbi.api.services.story.calendar_facts``). IA-521: ``table_record``, what each side has done against
the clubs of the third of the table its rival is in (``fbi.ai.packet.TABLE_RECORD``), for a sentence of its own paragraph
(``fbi.api.services.story.record_facts``). IA-529: ``as_ended``, the form, the record at a ground and the runs of a side whose matches went
to extra time, as they ended (``fbi.ai.as_ended``): what a reader is told, while every model keeps the 90 minutes its markets are
settled on. IA-534: ``table_form``, where the rivals of each side's last matches are in the table today and the figure in which it is
alone at an end of it (``fbi.ai.table_form``), for two more sentences of its own paragraph (``fbi.api.services.story.form_facts``).
IA-538: ``market_form``, how many matches of the competition's last year had more than 2.5 goals and both sides scoring
(``fbi.ai.market_form``), for the paragraph of the markets to watch (``fbi.api.services.story.market_facts``). IA-590: ``count_form``, the same
of the corners, the cards, the shots and the goals of the first half (``fbi.ai.count_form``, ``fbi.api.services.story.count_facts``). IA-554:
``news_certainty``, how sure a reader is told each piece of news is - its status by the measured record of its source, where that is not
the one the ``evidence`` block carries (``fbi.ai.packet.NEWS_CERTAINTY``): what the chronicle and the story of a match tell, while every
model keeps the statuses its reviews were built on until the owner's seventh axis measures what a pick should read. IA-587: ``absence_causes``, why a
player the provider only calls «Inactive» is out, as two outlets or a confirmed fact tell it (``fbi.ai.absence_cause``), for the cause the chronicle
gives of an absence (``fbi.api.services.story.absence_facts``)."""


def model_view(content: dict[str, Any]) -> dict[str, Any]:
    """The packet as a model that reads it whole reads it (the brief): every block but the ones only code reads (``CODE_BLOCKS``).
    Not a copy: the blocks are the packet's own."""
    return {k: v for k, v in content.items() if k not in CODE_BLOCKS}


def validated_factors(content: dict[str, Any]) -> frozenset[str]:
    """The factors the packet states as VALIDATED (``content["factors"]``, written by the server from the registry). Anything else -
    no block, an entry that is not one, a status that is not that word - is DESCRIPTIVE, which is the safe side of every doubt."""
    block = content.get("factors")
    if not isinstance(block, dict):
        return frozenset()
    return frozenset(k for k, v in block.items() if k in factors.BY_KEY and isinstance(v, dict) and v.get("status") == factors.VALIDATED)


def _holder(view: dict[str, Any], path: tuple[str, ...]) -> dict[str, Any] | None:
    """The mapping that holds the last step of ``path``, or None when the packet has not the steps before it."""
    node: Any = view
    for step in path[:-1]:
        node = node.get(step) if isinstance(node, dict) else None
    return node if isinstance(node, dict) else None


def review_view(content: dict[str, Any]) -> dict[str, Any]:
    """The packet as the pick reviewer reads it: a copy of ``content`` without the blocks of plan F6 that are still DESCRIPTIVE - the
    scenarios, the tactics, the registry, and the head-to-head but for the two keys it always carried - and with the ones a person has
    VALIDATED (and their entries in the registry) whole; and without the blocks only code reads (``CODE_BLOCKS``). The packet itself
    is not touched."""
    view = copy.deepcopy(model_view(content))  # IA-354: never a block only code reads
    validated = validated_factors(content)
    for f in factors.CATALOGUE:
        if f.key in validated or f.key in OLDER:
            continue
        holder, key = _holder(view, f.block), f.block[-1]
        if holder is None or key not in holder:
            continue
        keep, block = PLAIN.get(f.key), holder[key]
        if keep is None:
            del holder[key]
        elif isinstance(block, dict):
            holder[key] = {k: v for k, v in block.items() if k in keep}
    registry = view.get("factors")
    if validated and isinstance(registry, dict):
        view["factors"] = {k: v for k, v in registry.items() if k in factors.RESERVED or k in validated}
    else:
        view.pop("factors", None)
    return view


LIVE_BLOCKS: Final = ("market", "models", "evidence")
"""The blocks of a packet that move with the clock and so do not belong in the part of a request the prompt cache keeps (plan section 28:
«hora, precio, minuto y evidencias nuevas ... va siempre al final», «no meter datos variables en un bloque cacheado»): the prices
(``market``; ``models`` carries each selection's edge against them) and the news (``evidence``)."""


def split_live(view: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """A packet view in two: what is the same for every call about the match while the packet is - the common block, which the prompt
    cache keeps for five minutes - and the blocks of ``LIVE_BLOCKS`` that are present, in their order. Neither is a copy and nothing in
    ``view`` is changed; the two together are the view."""
    live: dict[str, Any] = {k: view[k] for k in LIVE_BLOCKS if k in view}
    return {k: v for k, v in view.items() if k not in LIVE_BLOCKS}, live


def review_missing(missing: Sequence[str]) -> list[str]:
    """What the packet could not say, as far as the reviewer is concerned: a block it is not given is not missing from what it reads."""
    return [m for m in missing if m not in HIDDEN_MISSING]


def review_hash(packet: Packet, view: dict[str, Any]) -> str:
    """The hash of what the reviewer reads, made the way ``Packet.hash`` is: two packets that differ only in what the reviewer is not given
    have the same one, and a review already paid for is reused (``fbi.ai.review``)."""
    return content_hash({"v": packet.version, "content": view, "missing": sorted(review_missing(packet.missing))})
