"""IA-308 (C-15): the type of a banked page from its title, in the languages of the first group. Measured on the 128 pages the match
searches banked for the first group (5-6 dic-2026, labelled by hand): 65 typed right before, 110 after; every page typed as line-ups,
injuries, squad lists or statements was one."""

from __future__ import annotations

import pytest

from fbi.news.grouping import claim_type_of_title


@pytest.mark.parametrize(("title", "kind"), [
    ("Milan-Parma, le probabili formazioni: Modric recuperato. Cisse ancora in panchina", "alineaciones"),
    ("Sunderland predicted lineup vs. Newcastle United: Le Bris faces selection headache amid injury crisis", "alineaciones"),
    ("Trio diabólico e grande dúvida: onze provável do Benfica para o Nacional", "alineaciones"),
    ("Villarreal vs Real Sociedad: Predicted line-ups and team news", "alineaciones"),
    ("Ten players could miss Man Utd vs Coventry City as Mauricio Pochettino given defensive boost", "lesiones"),
    ("Neuf joueurs d'Auxerre absents pour le déplacement à Lille", "lesiones"),
    ("André Gomes volta a desfalcar Casa Pia com o Rio Ave", "lesiones"),
    ("Burger im Teiltraining: Freiburg-Spiel offen", "lesiones"),
    ("Team News: Everton vs. Fulham injury, suspension list, predicted XIs", "sanciones"),
    ("The squad to face Celta", "convocatorias"),
    ("La lista del Barça ante el Celta con novedades del filial", "convocatorias"),
    ("Lazio Atalanta, Gattuso: la conferenza stampa LIVE", "declaraciones"),
    ("VfB Stuttgart | Pressekonferenz vor SV Elversberg gegen VfB Stuttgart", "declaraciones"),
    ("Die Leverkusen-PK vor Gladbach", "declaraciones"),
    ("RC Strasbourg - FC Lorient : Le point presse d'Alexandre Dujeux", "declaraciones"),
    ("ESTAC-LYON (J13) : LA CONF D'AVANT-MATCH", "declaraciones"),
    ("Vasco Seabra e Filipe Coelho fazem antevisão do Rio Ave x Casa Pia", "declaraciones"),
    ('Zanetti: "Dobbiamo dare il massimo contro una grande squadra"', "declaraciones"),
    ("Bruno Pinheiro: «Não estou a prever um Famalicão com grandes surpresas»", "declaraciones"),
    ("Hansi Flick: 'I trust the team'", "declaraciones"),
    ("Spurs vs Arsenal | How to watch, team news, kit colours, key information", "contexto"),
    ("Osasuna busca hacerse fuerte en El Sadar ante un Elche en crisis deportiva", "contexto"),
])
def test_a_title_in_any_language_of_the_first_group_says_its_type_ia308(title: str, kind: str) -> None:
    assert claim_type_of_title(title) == kind


def test_what_was_typed_before_keeps_its_type_ia308() -> None:
    assert claim_type_of_title("Pérez, baja por lesión") == "lesiones"
    assert claim_type_of_title("Real Madrid could sign a striker") == "fichajes"
    assert claim_type_of_title("Real Madrid linked with a striker") == "rumores"
    assert claim_type_of_title('He said "nothing" today') == "declaraciones"
    assert claim_type_of_title("Una tarde en el estadio") == "contexto"
    assert claim_type_of_title("Onze jogos sem perder") == "contexto", "«onze» is also eleven: only «o onze», «no onze» is the line-up"
    assert claim_type_of_title("João Gião não deve mexer muito no onze do Estoril") == "alineaciones"
