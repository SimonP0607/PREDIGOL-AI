"""IA-609 (27-dec-2026, asked by UX): the clubs of Spain, Portugal and Latin America as their press writes them, and what compares their names."""

from __future__ import annotations

from collections import Counter

import pytest

from fbi.ai.source_select import Team, same_club
from fbi.competitions import card
from fbi.ingestion import club_names
from fbi.news.entities import catalogue, teams_named
from fbi.providers.football_data.names import similarity

ASKED = {
    530: "Atlético de Madrid", 542: "Alavés", 724: "Cádiz", 537: "Leganés", 723: "Almería", 535: "Málaga", 713: "Córdoba", 544: "Deportivo de La Coruña",
    731: "Sporting de Gijón", 799: "Mirandés", 711: "Alcorcón", 714: "Gimnàstic de Tarragona", 538: "Celta de Vigo", 4665: "Racing de Santander",
    9409: "Racing de Ferrol", 2287: "América", 2289: "León", 2290: "Querétaro", 2298: "FC Juárez", 2314: "Atlético San Luis", 2286: "Pumas UNAM",
    2278: "Guadalajara", 2280: "Tijuana", 2296: "Lobos BUAP", 445: "Huracán", 438: "Vélez Sarsfield", 446: "Lanús", 456: "Talleres de Córdoba",
    441: "Unión de Santa Fe", 448: "Colón de Santa Fe", 457: "Newell's Old Boys", 455: "Atlético Tucumán", 1065: "Central Córdoba", 474: "Sarmiento de Junín",
    440: "Belgrano", 478: "Instituto de Córdoba", 459: "Arsenal de Sarandí", 473: "Independiente Rivadavia", 461: "San Martín de San Juan",
    485: "San Martín de Tucumán", 2424: "Estudiantes de Río Cuarto", 450: "Estudiantes de La Plata", 1066: "Gimnasia de Mendoza", 2994: "Universidad Católica",
    2325: "Everton de Viña del Mar", 2326: "Unión La Calera", 2321: "Unión Española", 2316: "Curicó Unido", 2337: "Ñublense", 2324: "Universidad de Concepción",
    2343: "Deportes Copiapó", 2329: "Audax Italiano", 2341: "Deportes La Serena", 2339: "Deportes Melipilla", 2564: "Atlético Grau", 2541: "César Vallejo",
    2560: "Alianza Atlético", 2552: "Unión Comercio", 2549: "Universidad San Martín", 1151: "Técnico Universitario",
    1155: "Macará", 2348: "Peñarol", 1174: "Guaraní", 1176: "Cerro Porteño", 1183: "Sportivo Luqueño", 2807: "Deportivo Táchira",
    2818: "Estudiantes de Mérida", 28293: "Mineros Potosí", 1146: "Cortuluá", 1130: "Atlético Huila", 820: "Cartaginés", 824: "Santos de Guápiles",
    1050: "Marathón", 1058: "Real España", 1062: "Atlético Mineiro", 125: "América Mineiro", 144: "Atlético Goianiense", 126: "São Paulo", 129: "Ceará",
    145: "Avaí", 151: "Goiás", 136: "Vitória", 1193: "Cuiabá", 140: "Criciúma", 141: "Brasil de Pelotas", 1201: "Inter de Limeira"}
"""What UX asked for (``PETICION_UX_A_INTELLIGENCE_NOMBRES_DE_CLUBES_20261227``)."""
OTHERWISE = {434: "Gimnasia La Plata", 1175: "Nacional Asunción", 1157: "Universidad Católica de Quito", 1179: "Libertad Asunción"}
"""Two of its names no page writes: these are the ones ESPN and the Paraguayan federation do. The other two are also the name of a club that plays
the same cups: Chile's Universidad Católica was with Ecuador's in eight of them since 2019."""


def test_the_names_ux_asked_for() -> None:
    names = club_names.read()
    assert {i: names[i].name for i in ASKED | OTHERWISE} == ASKED | OTHERWISE
    assert len(ASKED | OTHERWISE) == 90 and 1990 not in names, "the ninety-first, América de Quito, was found in no page"


def test_two_clubs_with_one_name_are_of_two_countries() -> None:
    """The city stays in «Nacional Asunción», and the first word in «Sportivo Huracán» and «Club Nacional»: another club of the continent has the name."""
    again = {n for n, k in Counter(c.name for c in club_names.read().values()).items() if k > 1}
    assert again == {"Atlético FC"}, "of Colombia's second division and of Ecuador: they meet in no cup"
    assert club_names.corrected(2356, "Club Nacional") == "Club Nacional" and club_names.corrected(2377, "Sportivo Huracan") == "Sportivo Huracán"


def test_spain_s_second_teams_are_told_by_the_name_they_play_under() -> None:
    own = {9570: "Atlético Madrileño", 9575: "Real Madrid Castilla", 9579: "Bilbao Athletic", 9584: "Osasuna Promesas", 9610: "Deportivo Fabril",
           9765: "Betis Deportivo", 730: "Sevilla Atlético", 9585: "Real Sociedad B", 9595: "Villarreal B"}
    names = club_names.read()
    assert {i: names[i].name for i in own} == own
    assert set(card.reserve_sides([*own.values(), "Athletic Club", "Real Madrid", "Deportivo de La Coruña"])) == set(own.values()), "and none can go up for its first"


def test_a_women_s_side_has_the_name_of_its_club() -> None:
    names = club_names.read()
    assert names[1910].name == f"{names[530].name} W"
    # the ones the provider already writes well: their men's side is now called the same (the packet ties them by the name, IA-360)
    for men, womens in ((2287, "América W"), (2289, "León W"), (2290, "Querétaro W"), (2286, "Pumas UNAM W"), (2278, "Guadalajara W"), (2280, "Tijuana W"),
                        (2314, "Atlético San Luis W"), (544, "Deportivo de La Coruña W")):
        assert f"{names[men].name} W" == womens


@pytest.mark.parametrize(("provider_team_id", "theirs"), [
    (530, "Atlético Madrid"), (530, "Atletico"), (542, "Deportivo Alavés"), (538, "RC Celta de Vigo"), (238, "Viseu"), (544, "Deportivo De La Coruna"),
    (2298, "FC Juarez"), (242, "FC Famalicão"), (731, "Real Sporting de Gijon"), (4665, "Santander"), (9585, "Real Sociedad B"), (2280, "Club Tijuana")])
def test_the_exchanges_still_find_them(provider_team_id: int, theirs: str) -> None:
    """The names Kalshi, Polymarket and Smarkets wrote on 27-dec-2026, against the ones we write now (``fbi.ingestion.exchanges.ALIKE``)."""
    assert similarity(club_names.read()[provider_team_id].name, theirs) >= 0.9


def test_the_news_still_find_them() -> None:
    """A headline names a club with accents or without, and by the name it had here."""
    names = club_names.read()
    world = catalogue([Team(i, names[i].name) for i in (2348, 2337, 126, 2289)])
    for title, team in (("Peñarol gana el clásico", 2348), ("Penarol win again", 2348), ("Ñublense suma dos bajas", 2337), ("Sao Paulo confirma su once", 126)):
        assert [n.team_id for n in teams_named(title, world)] == [team], title
    assert all(same_club(c.provider_says, c.name) for i, c in names.items() if i in (530, 542, 2348, 2337, 126, 1176, 1183, 2807))
