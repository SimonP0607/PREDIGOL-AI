"""IA-397: a club's official site is an official source about its own team, and only about it (``fbi.ai.club_sources``)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from fbi.ai import club_sources as cs
from fbi.ai import evidence
from fbi.ai.source_registry import source_of

AT = datetime(2026, 12, 15, 12, 0, tzinfo=UTC)

COPENHAGEN = ("FC Copenhagen", "F.C. København", "København")
MAN_UNITED = ("Manchester United", "Man United")
MAN_CITY = ("Manchester City", "Man City")
ATLETICO = ("Atletico Madrid", "Atlético de Madrid")
REAL = ("Real Madrid", "Real Madrid CF")


@pytest.mark.parametrize(("club", "team", "other", "own"), [
    (("F.C. København",), COPENHAGEN, ("FC Midtjylland",), True),  # one of the team's names is the club's
    (("Manchester City",), MAN_CITY, MAN_UNITED, True),
    (("Manchester City",), MAN_UNITED, MAN_CITY, False),  # a derby: the site of one about the other
    (("Real Madrid CF",), ATLETICO, REAL, False),
    (("Real Madrid CF",), REAL, ATLETICO, True),
    (("Newcastle United",), MAN_UNITED, ("Newcastle",), False),  # another team altogether
    (("Budapest Honvéd FC (Kispest-Honvéd)",), ("Budapest Honved",), ("Ferencvarosi TC", "Ferencváros Budapest"), True),  # two words to one
    (("Wolverhampton Wanderers",), ("Wolves",), ("Wrexham",), False),  # no name in common: it cannot tell, so it does not confirm
    (("Wolverhampton Wanderers",), ("Wolves", "Wolverhampton Wanderers"), ("Wrexham",), True),  # with the team's aliases it can
    (("Portland Timbers",), ("Barbados",), ("Guadeloupe",), False),  # a club's site about a national team
])
def test_a_club_site_speaks_of_its_own_team_only_when_the_names_say_so(club: tuple[str, ...], team: tuple[str, ...], other: tuple[str, ...],
                                                                       own: bool) -> None:
    assert cs.owns(club, team, other) is own


def test_without_an_opponent_to_tell_them_apart_only_the_very_name_counts() -> None:
    assert cs.owns(("Real Madrid CF",), REAL, None)
    assert not cs.owns(("Real Madrid CF",), ATLETICO, None)  # «madrid» in common is not enough
    assert cs.owns(("F.C. København",), COPENHAGEN, None)


def test_a_club_without_a_name_or_a_team_without_one_is_never_its_own() -> None:
    assert not cs.owns((), MAN_UNITED, MAN_CITY)
    assert not cs.owns(("Manchester United",), (), MAN_CITY)


def test_when_both_teams_carry_the_clubs_very_name_it_cannot_tell() -> None:
    assert not cs.owns(("Inter",), ("Inter", "Inter Milan"), ("Inter Club d'Escaldes", "Inter"))


def test_the_names_in_parentheses_are_names_of_their_own() -> None:
    assert cs.variants(["Budapest Honvéd FC (Kispest-Honvéd)"]) == ("Budapest Honvéd FC (Kispest-Honvéd)", "Budapest Honvéd FC", "Kispest-Honvéd")
    assert cs.variants(["Ajax", ""]) == ("Ajax",)


def _record(sid: str, domain: str, *, kind: str = "oficial", scope: str = "club", verified: Any = True, club: str = "Club Uno",
            country: str = "CO") -> dict[str, Any]:
    return {"id": sid, "nombre": club, "tipo": kind, "familia": "E", "ambito": scope, "dominio": domain, "url": f"https://{domain}/", "url_verificada": verified,
            "clubes_cubiertos": club, "pais_codigo": country, "estado_verificacion": "verificada_pendiente_derechos" if verified else "no_comprobada",
            "autoridad_por_afirmacion": "lesiones:confirma (solo del propio club)"}


def test_the_directory_gives_its_verified_club_sites_one_per_domain_and_leaves_a_leagues_pages_out() -> None:
    sources = [source_of(_record("club-uno", "cluburno.co", club="Club Uno")),
               source_of(_record("club-dos", "clubdos.co", verified=False, club="Club Dos")),
               source_of(_record("liga-a", "liga.co", club="Club Tres (ficha oficial en la liga)")),
               source_of(_record("liga-b", "liga.co", club="Club Cuatro (ficha oficial en la liga)")),
               source_of(_record("diario", "diario.co", kind="prensa_deportiva", scope="nacional")),
               source_of(_record("federacion", "fcf.co", scope="nacional"))]
    sites, shared = cs.directory_sites(sources)
    assert [(s.domain, s.names, s.country) for s in sites] == [("cluburno.co", ("Club Uno",), "CO")]
    assert shared == ["liga.co"]
    every, _ = cs.directory_sites(sources, verified_only=False)
    assert [s.domain for s in every] == ["clubdos.co", "cluburno.co"]  # to name a club site already in ai.sources, any of them says whose it is


def test_the_seeded_club_sites_the_directory_does_not_list_carry_their_clubs_name_here() -> None:
    from fbi.ai.source_registry import bundled_directory

    listed = {s.domain for s in cs.directory_sites(bundled_directory().sources, verified_only=False)[0]}
    assert set(cs.SEEDED_NAMES).isdisjoint(listed)
    seeded = {d for d, t in evidence.seed_rows() if t == "club"}
    assert set(cs.SEEDED_NAMES) <= seeded
    assert all(names for names in cs.SEEDED_NAMES.values())


def test_the_bundled_directory_gives_407_verified_club_sites_and_one_shared_domain() -> None:
    from fbi.ai.source_registry import bundled_directory

    sites, shared = cs.directory_sites(bundled_directory().sources)
    assert len(sites) == 407 and shared == ["dimayor.com.co"]
    by = {s.domain: s for s in sites}
    assert by["atromitosfc.gr"].names == ("Atromitos FC",)  # the fifth v4 sample's «rumor sin confirmar»
    assert by["fck.dk"].names == ("F.C. København",)


def _row(rid: int, *, tier: str, domain: str, foreign: bool = False, published: datetime | None = AT - timedelta(hours=6),
         story: str = "s:1", team: int = 1) -> evidence.Row:
    return evidence.Row(rid, 10, team, 7, "jugador siete", "injury", "web", tier, domain, "out", published, AT - timedelta(hours=1), story,
                        "PROBABLE", {}, foreign=foreign)


def test_a_dated_club_site_about_its_own_team_confirms_alone_and_about_another_it_informs() -> None:
    own = evidence.classify([_row(1, tier="club", domain="atromitosfc.gr")], kickoff=AT + timedelta(hours=8), at=AT, lineup_starters={},
                            absences_checked_at=None)
    assert own[1] == ("CONFIRMED", "an official source (club) with a date")
    other = evidence.classify([_row(1, tier="club", domain="newcastleunited.com", foreign=True)], kickoff=AT + timedelta(hours=8), at=AT,
                              lineup_starters={}, absences_checked_at=None)
    assert other[1] == ("PROBABLE", "one media source")


def test_a_club_site_about_another_team_and_a_media_outlet_are_two_outlets() -> None:
    rows = [_row(1, tier="club", domain="newcastleunited.com", foreign=True), _row(2, tier="media", domain="bbc.co.uk")]
    out = evidence.classify(rows, kickoff=AT + timedelta(hours=8), at=AT, lineup_starters={}, absences_checked_at=None)
    assert out[1] == out[2] == ("CONFIRMED", "2 independent media outlets")


def test_an_undated_club_site_about_its_own_team_is_probable_never_a_rumour() -> None:
    out = evidence.classify([_row(1, tier="club", domain="atromitosfc.gr", published=None)], kickoff=AT + timedelta(hours=8), at=AT,
                            lineup_starters={}, absences_checked_at=None)
    assert out[1] == ("PROBABLE", "one club source")


def test_a_page_that_reads_like_an_order_stays_unknown_whoever_it_speaks_of() -> None:
    row = evidence.Row(1, 10, 1, 7, "x", "injury", "web", "club", "a.com", "out", AT, AT, "s", "PROBABLE", {"instruction_like": True}, foreign=True)
    assert row.effective_tier == "unknown"
    assert _row(2, tier="club", domain="b.com", foreign=True).effective_tier == "media"
    assert _row(3, tier="club", domain="c.com").effective_tier == "club"


def test_the_host_and_its_parents_the_most_specific_first() -> None:
    assert cs.suffixes_of("en.atromitosfc.gr") == ["en.atromitosfc.gr", "atromitosfc.gr"]
    assert cs.split_names("Wolverhampton Wanderers; Wolves ;") == ("Wolverhampton Wanderers", "Wolves")
