"""IA-595: what each site is. A level that can hold a fact up takes two proofs, one of them from outside; one that cannot, takes one; and the lot in force
keeps the rule row by row."""

from __future__ import annotations

import hashlib
import json
from typing import Any

import pytest

from fbi.ai import outlet_sources as outlets
from fbi.ai import source_registry as registry
from fbi.ai.evidence import TIER_RANK, seed_rows
from fbi.ai.source_registry import (
    OUTLETS,
    Pinned,
    RegistryError,
    bundled_directory,
    bundled_exclusion,
)
from fbi.api.services import reading

OUTSIDE = {"url": "https://en.wikipedia.org/wiki/The_Paper", "says": "Periódico local de Newsquest"}
OWN = {"url": "https://www.paper.co.uk/about", "says": "Da la empresa editora y el director"}


def lot(*rows: dict[str, Any], count: int | None = None) -> tuple[Pinned, bytes]:
    data = json.dumps({"format": outlets.FORMAT, "version": "outlets-9", "count": len(rows) if count is None else count, "sites": list(rows)}).encode()
    return Pinned("outlets", "prueba.json", hashlib.sha256(data).hexdigest(), "outlets-9-prueba"), data


def row(**kw: Any) -> dict[str, Any]:
    return {"domain": "paper.co.uk", "name": "The Paper", "country": "Reino Unido", "tier": "media", "kind": "prensa", "proofs": [OUTSIDE, OWN]} | kw


def test_a_newspaper_with_a_proof_of_its_own_and_one_from_outside_is_an_outlet() -> None:
    pin, data = lot(row())
    assert outlets.lot_outlets(pin, data=data) == [outlets.Outlet("paper.co.uk", "media", "The Paper", "Reino Unido", "outlets-9-prueba")]


@pytest.mark.parametrize(("why", "change"), [
    ("one proof only", {"proofs": [OUTSIDE]}),
    ("the same page twice", {"proofs": [OUTSIDE, OUTSIDE]}),
    ("nobody but itself says it", {"proofs": [OWN, {"url": "https://news.paper.co.uk/team", "says": "Nombra a sus periodistas"}]}),
    ("a listing that takes any site is nobody", {"proofs": [OWN, {"url": "https://bloggers.feedspot.com/uk_blogs", "says": "Lo lista"}]}),
    ("the parent of a section is the site itself", {"domain": "sport.paper.co.uk", "proofs": [OWN, {"url": "https://paper.co.uk/", "says": "El diario"}]}),
    ("a level that is not the one of what it is", {"kind": "aficion"}),
    ("no word of what it is", {"kind": "revista"}),
    ("a club goes by its own lots", {"kind": "club", "tier": "club"}),
    ("no name", {"name": " "}),
    ("an address, not a domain", {"domain": "https://www.paper.co.uk"}),
    ("no proof says anything", {"proofs": [{"url": "https://en.wikipedia.org/wiki/The_Paper"}]}),
])
def test_a_lot_with_a_row_that_lacks_what_its_level_takes_is_refused_whole(why: str, change: dict[str, Any]) -> None:
    pin, data = lot(row(domain="other.com", name="Otro"), row(**change))
    with pytest.raises(RegistryError):
        outlets.lot_outlets(pin, data=data)


def test_what_confirms_nothing_takes_one_proof() -> None:
    fans = row(domain="fans.net", name="Los hinchas", tier="aggregator", kind="aficion", proofs=[{"url": "https://fans.net/about", "says": "La hacen aficionados"}])
    pin, data = lot(fans)
    assert outlets.lot_outlets(pin, data=data)[0].tier == "aggregator"
    with pytest.raises(RegistryError):
        outlets.lot_outlets(pin, data=data + b" ")  # not the bytes that were pinned
    for bad in (lot(fans, fans), lot(fans, count=3)):
        with pytest.raises(RegistryError):
            outlets.lot_outlets(bad[0], data=bad[1])


@pytest.mark.parametrize(("raw", "said"), [
    ("Abendzeitung München \u2013 Sport", "Abendzeitung München"), ("Al-Raya (الراية)", "Al-Raya"), ("LaPresse \u2014 Sport/Calcio", "LaPresse"),
    ("Canal 13 / T13 Deportes", "Canal 13"), ("Doble Amarilla", "Doble Amarilla"), ("Al-Masry", "Al-Masry"), ("(الراية)", "(الراية)"), (None, "")])
def test_the_name_is_the_one_a_reader_is_told(raw: str | None, said: str) -> None:
    assert outlets.outlet_name(raw) == said


def test_the_directory_gives_the_sources_whose_address_it_checked_and_no_club() -> None:
    sources = bundled_directory().sources
    known, mixed = outlets.directory_outlets(sources)
    by_domain = {o.domain: o for o in known}
    checked = {s.domain for s in sources if str(s.record.get("url_verificada")).lower() == "true"}
    clubs = {s.domain for s in sources if s.source_type == "oficial" and s.record.get("ambito") == "club"}
    assert len(known) > 900 and set(by_domain) <= checked and not mixed
    assert not set(by_domain) & (clubs - {s.domain for s in sources if s.record.get("ambito") != "club"})
    assert by_domain["bbc.co.uk"].name == "BBC Sport" and by_domain["bbc.co.uk"].tier == "media", "what the names of its desks have in common"
    assert by_domain["rsssf.org"].tier == "aggregator", "a page of statistics is not a provider's report"
    assert {o.tier for o in known} == {"media", "official", "competition", "aggregator"}


def test_the_lots_in_force_keep_the_rule_and_name_nobody_twice() -> None:
    found = [o for pin in OUTLETS for o in outlets.lot_outlets(pin)]
    assert len(found) >= 190 and {o.tier for o in found} == {"media", "aggregator"} and all(o.tier in TIER_RANK for o in found)
    directory = {o.domain for o in outlets.directory_outlets(bundled_directory().sources)[0]}
    assert not {o.domain for o in found} & (directory | {d for d, _ in seed_rows()}), "a lot says only what nobody said"
    assert not any(ch in o.name for o in found for ch in "<>{}|")


def test_the_second_lot_is_what_was_left_without_a_level() -> None:
    first, second = ({o.domain: o for o in outlets.lot_outlets(pin)} for pin in OUTLETS[:2])
    assert len(second) == 46 and not set(first) & set(second) and sum(o.tier == "media" for o in second.values()) == 24
    assert second["thethao247.vn"].tier == second["xemketqua.net"].tier == "aggregator", "what they write of a match is a prediction"
    assert {second[d].tier for d in ("dartfordonline.co.uk", "chesteronline.co.uk", "enfieldtoday.co.uk", "barrowafcnews.co.uk")} == {"aggregator"}, "written from the clubs' own pages"
    assert outlets.publisher_of("dulwichtoday.co.uk") == outlets.publisher_of("stalbansdaily.co.uk") != "dulwichtoday.co.uk", "one house, one voice"
    assert outlets.name_of("worcestercitizen.substack.com") == "The Worcester Citizen" and "worcestercitizen.substack.com" not in second, "a name, and no level: nobody else describes it"


def test_no_site_of_betting_is_press() -> None:
    """The owner's word of 16 Dec 2026 on the sites that write to sell bets: none of the list he signed comes back as an outlet."""
    betting = {r.domain for r in bundled_exclusion() if r.domain_class == "apuestas_o_pronosticos"}
    known, _ = outlets.outlets(bundled_directory().sources)
    assert not betting & {o.domain for o in known if o.tier != "aggregator"}
    assert not {o.domain for o in known if o.tier == "media"} & {"germanijak.hr", "topmercato.com", "soccernews.nl"}, "a bookmaker's or a betting network's"


@pytest.mark.parametrize(("host", "house"), [
    ("www.bristolpost.co.uk", "reach"), ("liverpoolecho.co.uk", "reach"), ("yorkshirepost.co.uk", "national world"), ("portsmouth.co.uk", "national world"),
    ("as.com", "prisa"), ("colombia.as.com", "prisa"), ("marca.com", "unidad editorial"), ("amp.marca.com", "unidad editorial"), ("corriere.it", "rcs"),
    ("kicker.de", "kicker.de"), ("tablet.kicker.de", "kicker.de"), ("un.diario.com.ar", "diario.com.ar"), ("otro.co.uk", "otro.co.uk"),
    ("localhost", "localhost"), ("", None), (None, None)])
def test_two_papers_of_one_house_have_one_publisher(host: str | None, house: str | None) -> None:
    assert outlets.publisher_of(host) == house


@pytest.mark.parametrize(("raw", "house"), [
    ("Newsquest (Gannett)", "newsquest"), ("Newsquest Media Group Ltd", "newsquest"), ("Reach plc", "reach"), ("DMG Media (Daily Mail and General Trust)", "dmg"),
    ("Grupo Clarín", "grupo clarin"), ("Mediahuis Ireland", "mediahuis"), ("RCS MediaGroup S.p.A.", "rcs"), ("", None), (None, None)])
def test_a_house_is_one_however_it_was_written(raw: str | None, house: str | None) -> None:
    assert outlets.house(raw) == house


@pytest.mark.parametrize(("host", "name"), [
    ("www.lanazione.it", "La Nazione"), ("goal.com", "Goal"), ("x.gazzetta.it", "La Gazzetta dello Sport"), ("malagacf.com", "Málaga CF"),
    ("rbleipzig.com", "RB Leipzig"), ("m.dongqiudi.com", "Dongqiudi"), ("football24.ua", None), ("sport-fm.gr", None), ("nadie-lo-conoce.example", None), ("", None),
    (None, None)])
def test_an_outlet_is_told_by_its_name(host: str | None, name: str | None) -> None:
    assert outlets.name_of(host) == name


@pytest.mark.parametrize(("written", "told"), [
    ("Berti está en duda, según lanazione.it, y Corazza, según www.lanazione.it.", "Berti está en duda, según La Nazione, y Corazza, según La Nazione."),
    ("Lo cuentan https://www.mediagol.it y nadie-lo-conoce.example.", "Lo cuentan Mediagol y nadie-lo-conoce.example."),
    ("Según www.nadie-lo-conoce.example, vuelve.", "Según nadie-lo-conoce.example, vuelve."),
    ("Escriba a alguien@goal.com o mire goal.com/es.", "Escriba a alguien@goal.com o mire goal.com/es."),
    ("Ganó la J.League con 2.5 goles por partido.", "Ganó la J.League con 2.5 goles por partido."), ("", "")])
def test_a_sentence_says_the_name_and_not_the_address(written: str, told: str) -> None:
    assert outlets.named(written) == told
    assert outlets.named(told) == told, "what already says it stays"


def test_a_stored_chronicle_is_shown_with_the_outlets_by_their_name() -> None:
    section = {"key": "home", "sentences": [{"text": "El portero está en duda, según lanazione.it.", "refs": ["E:1"]}]}
    assert reading._as_told(section, spanish=True)["sentences"] == [{"text": "El arquero está en duda, según La Nazione.", "refs": ["E:1"]}]
    english = {"key": "home", "sentences": [{"text": "He is a doubt, according to www.lanazione.it.", "refs": ["E:1"]}]}
    assert reading._as_told(english, spanish=False)["sentences"][0]["text"] == "He is a doubt, according to La Nazione."
    assert section["sentences"][0]["text"].endswith("lanazione.it."), "what is stored is not touched"  # type: ignore[index]
    raw = [{"name": n} for n in ("www.lanazione.it", "sport.lanazione.it", "www.nadie-lo-conoce.example", "Marca")]
    assert [s.name for s in reading._outlets(raw)] == ["La Nazione", "nadie-lo-conoce.example", "Marca"], "two addresses of one outlet are one line"
    assert reading._outlets(None) == [] and reading._as_told("nada", spanish=True) == "nada"


def test_nobody_is_called_by_an_alphabet_a_reader_here_does_not_read_nor_with_an_address() -> None:
    names = outlets._names()
    assert len(names) > 2000 and not any(outlets._FOREIGN.search(n) for n in names.values()) and not any(" / " in n or "www." in n.lower() for n in names.values())
    assert max(len(n) for n in names.values()) <= 60


def test_without_the_files_every_page_is_told_and_counted_by_its_address(monkeypatch: pytest.MonkeyPatch) -> None:
    def broken() -> Any:
        raise OSError("no file")

    monkeypatch.setattr(outlets, "bundled_directory", broken)
    for cached in (outlets._names, outlets._houses):
        cached.cache_clear()
    try:
        assert outlets.name_of("lanazione.it") is None and outlets.name_of("goal.com") == "Goal"
        assert outlets.publisher_of("www.marca.com") == "marca.com"
    finally:
        for cached in (outlets._names, outlets._houses):
            cached.cache_clear()


def test_the_directory_speaks_first() -> None:
    sources = [s for s in bundled_directory().sources if s.domain == "bbc.co.uk"]
    known, _ = outlets.outlets(sources, OUTLETS[:1])
    assert next(o for o in known if o.domain == "bbc.co.uk").origin == "directorio" and [o.domain for o in known] == sorted(o.domain for o in known)
    assert registry.OUTLETS[0].path.is_file()
