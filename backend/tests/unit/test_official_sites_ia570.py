"""IA-570: the official sites of clubs the directory does not have, in lots of files (``source_registry.CLUB_SITES``). A lot is pinned by
its bytes, and every site of it carries two proofs that it is the club's."""

from __future__ import annotations

import json
from typing import Any

import pytest

from fbi.ai import club_sources, source_registry
from fbi.ai.club_sources import SUPPLEMENT_NOTE, lot_sites, supplement_sites
from fbi.ai.source_registry import CLUB_SITES, Pinned, RegistryError, normalize_domain, sha256_of

(LOT_1, *_) = CLUB_SITES


def body(*sites: dict[str, Any], **extra: Any) -> bytes:
    return json.dumps({"format": "predigol-club-sites/1", "count": len(sites), "sites": list(sites)} | extra).encode()


def pinned(raw: bytes) -> Pinned:
    return Pinned("club_sites", "lote.json", sha256_of(raw), "club-sites-x")


def a_site(domain: str = "clubuno.co", **extra: Any) -> dict[str, Any]:
    return {"domain": domain, "clubs": ["Club Uno"], "country": "CO",
            "proofs": [{"kind": "reference", "url": "https://enciclopedia.org/Club_Uno"}, {"kind": "wikidata", "item": "Q1", "says": f"https://{domain}/"}]} | extra


def test_the_first_lot_is_the_one_the_owner_approved_each_with_its_two_proofs() -> None:
    sites = lot_sites(LOT_1)
    assert len(sites) == 104, "the 103 clubs of 26-dic-2026, one of them with two addresses"
    assert len({s.names[0] for s in sites}) == 103
    assert [s.domain for s in sites] == sorted(s.domain for s in sites)
    raw = json.loads(LOT_1.path.read_bytes())
    for r in raw["sites"]:
        assert normalize_domain(r["domain"]) == r["domain"] and len(r["country"]) == 2
        assert len(r["proofs"]) >= 2 and r["proofs"][0]["kind"] == "reference"
        assert not any(r["domain"] in p.get("url", "") for p in r["proofs"]), "the club's own page proves nothing of itself"
    assert LOT_1.version.endswith(LOT_1.sha256[:12]) and "26-dic-2026" in SUPPLEMENT_NOTE


def test_the_lots_have_no_site_the_directory_blocks_nor_one_it_gives_already() -> None:
    sites = {s.domain for s in supplement_sites()}
    blocked = {r.domain for r in source_registry.bundled_exclusion() if r.domain_class in source_registry.BLOCKED_CLASSES}
    assert not sites & blocked
    directory, _ = club_sources.directory_sites(source_registry.bundled_directory().sources)
    assert not sites & {s.domain for s in directory}


def test_a_lot_that_is_not_the_pinned_one_or_lacks_a_proof_is_refused_whole() -> None:
    good = body(a_site())
    assert [(s.domain, s.names, s.country, s.source_id) for s in lot_sites(pinned(good), data=good)] == [("clubuno.co", ("Club Uno",), "CO", "club-sites-x")]
    with pytest.raises(RegistryError, match="pinned"):
        lot_sites(pinned(good), data=body(a_site("otro.co")))
    for bad in (body(a_site(proofs=[{"kind": "reference", "url": "https://enciclopedia.org/Club_Uno"}])),
                body(a_site(proofs=[{"kind": "reference", "url": "https://a.org"}, {"kind": "me lo dijeron", "url": "https://b.org"}])),
                body(a_site(clubs=[])), body(a_site("www.ClubUno.co")), body(a_site(clubs=["Uno; Dos"])), body(a_site(), a_site()),
                body(a_site(), count=2), body(a_site(), format="otro/1")):
        with pytest.raises(RegistryError):
            lot_sites(pinned(bad), data=bad)
