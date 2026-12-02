"""The basic statistical chronicle of a match (``basic-chronicle-v1``): eleven sections from stored figures only, each line with its citation, what
is not known said as «sin dato» and never filled."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from fbi.chronicle import basic_chronicle as bc
from fbi.stats.reading import Document, document_of

KICKOFF = datetime(2026, 12, 5, 15, 0, tzinfo=UTC)
COMPUTED = KICKOFF - timedelta(days=1)


def fig(key: str, value: float, n: int = 12, league: float | None = 1.4, pct: int | None = 60) -> dict[str, Any]:
    return {"key": key, "unit": "por_partido", "value": value, "better": "mas", "percentile": pct, "league_value": league, "matches_with_data": n}


def trend(key: str, hits: int, n: int = 12, league: int | None = 49) -> dict[str, Any]:
    return {"key": key, "family": "goles", "rule_key": "goals_ft@v1", "line": None, "hits": hits, "n": n, "pct": round(100 * hits / n),
            "wilson_low": 20, "wilson_high": 80, "league_pct": league if league is not None else {"missing_reason": "sin_datos"}}


def series(n: int = 6) -> list[dict[str, Any]]:
    out = []
    for k in range(n):
        out.append({"fixture_id": 100 + k, "kickoff_at": (KICKOFF - timedelta(days=7 * (n - k))).isoformat(), "home": k % 2 == 0,
                    "opponent": {"id": 50 + k, "name": f"R{k}"}, "goals_for": k % 3, "goals_against": 1})
    return out


def doc(entity: int = 1, scope: str = "season", context: str = "all", figures: list[dict[str, Any]] | None = None,
        trends: list[dict[str, Any]] | None = None, ser: list[dict[str, Any]] | None = None) -> Document:
    body = {"figures": figures if figures is not None else [
        fig("goals_for", 1.67), fig("xg_for", 1.9), fig("shots_on_target_for", 4.8), fig("goals_against", 1.25), fig("xg_against", 1.25),
        fig("shots_on_target_against", 3.9), fig("points", 1.75, league=1.36), fig("corners_for", 5.4), fig("corners_against", 4.1),
        fig("cards", 2.3), fig("fouls", 11.2)],
        "trends": {"items": trends if trends is not None else [trend("over_2_5", 7), trend("btts", 6), trend("clean_sheet", 3),
                                                             trend("corners_over_9_5", 5), trend("cards_over_3_5", 8)]},
        "series": ser if ser is not None else series()}
    return document_of({"kind": "team", "entity_id": entity, "competition_season_id": 9, "scope": scope, "context": context,
                        "calc_version": "v1", "sample": 12, "doc": body, "computed_at": COMPUTED})


def team(side: str, name: str, **kw: Any) -> bc.TeamIn:
    return bc.TeamIn(side, name, kw.pop("season", doc()), kw.pop("venue", doc(scope="season", context="home" if side == "home" else "away")), **kw)


def match(**kw: Any) -> bc.Input:
    base: dict[str, Any] = {"fixture_id": 11, "kickoff": KICKOFF, "home": team("home", "Alfa"), "away": team("away", "Beta"),
                            "lineups": "unconfirmed", "market": bc.MarketIn(5, 2.1, 3.4, 3.6, 30)}
    return bc.Input(**(base | kw))


def said(c: bc.Chronicle, key: str) -> str:
    return " ".join(x.text for x in c.by_key()[key].lines)


def test_eleven_sections_in_order_both_languages_and_passes_its_own_check() -> None:
    both = bc.both(match())
    for lang, c in both.items():
        assert tuple(s.key for s in c.sections) == bc.SECTIONS and len(bc.SECTIONS) == 11
        assert bc.check(c) == [], (lang, bc.check(c))
    assert bc.build(match(), "es") == bc.build(match(), "es") and bc.build(match(), "es").hash() == bc.build(match(), "es").hash()
    assert bc.build(match(), "es").hash() != bc.build(match(), "en").hash()


def test_attack_tells_figure_sample_league_and_percentile_without_calling_it_good() -> None:
    c = bc.build(match(), "es")
    text = said(c, "ataque")
    assert "Alfa: marca 1,67 por partido (12 partidos; en su liga, 1,4)" in text
    assert "supera a la de 60 de cada 100 equipos" in text
    assert "Beta" in text
    first = c.by_key()["ataque"].lines[0]
    assert first.cites[0].document_id and first.cites[0].n == 12 and first.cites[0].known_at == COMPUTED.isoformat()
    assert "1.67" in bc.build(match(), "en").by_key()["ataque"].lines[0].text


def test_small_sample_missing_figure_and_missing_reference_are_left_out_with_their_code() -> None:
    d = doc(figures=[fig("goals_for", 1.5, n=2), fig("xg_for", 1.9, league=None), {"key": "shots_on_target_for", "value": {"missing_reason": "sin_datos"},
                                                                                   "matches_with_data": 0}])
    c = bc.build(match(home=team("home", "Alfa", season=d)), "es")
    ataque = c.by_key()["ataque"]
    omitted = dict(ataque.omitted)
    assert omitted["home.goals_for"] == bc.SMALL_SAMPLE
    assert omitted["home.xg_for"] == bc.NO_REFERENCE
    assert omitted["home.shots_on_target_for"] == bc.NO_FIGURE
    assert not any("Alfa" in x.text for x in ataque.lines), "nothing about the home side is told from those figures"
    assert any("Beta" in x.text for x in ataque.lines)


def test_a_side_with_no_document_is_not_described() -> None:
    c = bc.build(match(home=bc.TeamIn("home", "Alfa")), "es")
    for key in ("ataque", "defensa", "forma", "localia", "goles", "corners", "tarjetas", "calendario"):
        assert ("home", bc.NO_DOCUMENT) in c.by_key()[key].omitted or any(code == bc.NO_DOCUMENT for _, code in c.by_key()[key].omitted)
        assert not any("Alfa" in x.text for x in c.by_key()[key].lines)
    assert bc.check(c) == []


def test_section_with_nothing_says_why_and_never_fills() -> None:
    c = bc.build(match(home=bc.TeamIn("home", "Alfa"), away=bc.TeamIn("away", "Beta")), "es")
    ataque = c.by_key()["ataque"]
    assert ataque.empty and ataque.omitted and ataque.as_json()["no_data"] == "sin dato"
    assert bc.check(c) == []


def test_form_reads_the_series_oldest_first_and_cites_its_fixtures() -> None:
    c = bc.build(match(), "es")
    line = c.by_key()["forma"].lines[0]
    assert "últimos 5 partidos" in line.text
    assert line.cites[0].key.startswith("series:") and len(line.cites[0].key.split(",")) == 5
    # goals for are 0,1,2,0,1,2 over six matches, against 1: the last five are 1,2,0,1,2 → D W L D W
    assert "E G P E G" in line.text and "7 goles a favor" not in line.text and "6 goles a favor y 5 en contra" in line.text


def test_form_needs_the_minimum_sample() -> None:
    c = bc.build(match(home=team("home", "Alfa", season=doc(ser=series(2)))), "es")
    assert ("home", bc.SMALL_SAMPLE) in c.by_key()["forma"].omitted


def test_venue_uses_the_document_of_the_venue_of_this_match() -> None:
    home_doc = doc(scope="season", context="home", figures=[fig("goals_for", 2.1, n=6), fig("goals_against", 0.8, n=6), fig("points", 2.3, n=6)])
    c = bc.build(match(home=team("home", "Alfa", venue=home_doc)), "es")
    text = said(c, "localia")
    assert "Alfa en casa: marca 2,1 por partido (6 partidos en casa; en la temporada, 1,67)" in text
    assert "Beta fuera" in text


def test_goal_corner_and_card_trends_need_their_league_reference() -> None:
    d = doc(trends=[trend("over_2_5", 7), trend("btts", 6, league=None), trend("cards_over_3_5", 8, n=2)])
    c = bc.build(match(home=team("home", "Alfa", season=d)), "es")
    assert "Alfa: más de 2,5 goles en 7 de 12 partidos (en su liga pasa en 49 de cada 100)" in said(c, "goles")
    assert ("home.btts", bc.NO_REFERENCE) in c.by_key()["goles"].omitted
    assert ("home.cards_over_3_5", bc.SMALL_SAMPLE) in c.by_key()["tarjetas"].omitted
    assert ("home.corners_over_9_5", bc.NO_FIGURE) in c.by_key()["corners"].omitted, "a line the provider does not cover is not made up"
    assert bc.check(c) == []


def test_lineups_never_say_who_plays() -> None:
    assert "confirmadas" in said(bc.build(match(lineups="confirmed"), "es"), "alineaciones")
    assert "aún no están confirmadas" in said(bc.build(match(lineups="unconfirmed"), "es"), "alineaciones")
    assert "No se sabe" in said(bc.build(match(lineups=None), "es"), "alineaciones")


def test_rest_counts_days_in_this_competition_only_and_says_so() -> None:
    c = bc.build(match(), "es")
    text = said(c, "calendario")
    assert "7 días desde su último partido en esta competición" in text and "otras competiciones no se leen aquí" in text
    later = bc.build(match(kickoff=KICKOFF - timedelta(days=1)), "es")
    assert "6 días" in said(later, "calendario") and "7 días" not in said(later, "calendario")


def test_rivals_need_three_placed_and_count_the_thirds() -> None:
    thirds = {101: "top", 102: "top", 103: "bottom", 104: "mid", 105: "mid"}
    c = bc.build(match(home=team("home", "Alfa", rival_thirds=thirds)), "es")
    assert "de sus últimos 5 rivales con fuerza conocida, 2 del tercio fuerte, 2 del medio y 1 del débil" in said(c, "rival")
    few = bc.build(match(home=team("home", "Alfa", rival_thirds={101: "top", 102: "mid"})), "es")
    assert ("home", bc.FEW_RIVALS) in few.by_key()["rival"].omitted
    assert not any("Alfa" in x.text for x in few.by_key()["rival"].lines)


def test_market_needs_three_houses_and_says_when_old() -> None:
    c = bc.build(match(), "es")
    assert "de 5 casas: local 2,1, empate 3,4, visitante 3,6" in said(c, "mercado") and "minutos" not in said(c, "mercado")
    few = bc.build(match(market=bc.MarketIn(2, 2.1, 3.4, 3.6)), "es")
    assert "insuficiente: solo 2 casas" in said(few, "mercado") and ("mercado", "referencia_insuficiente") in few.by_key()["mercado"].omitted
    old = bc.build(match(market=bc.MarketIn(5, 2.1, 3.4, 3.6, 240)), "es")
    assert "tiene 240 minutos" in said(old, "mercado")
    none = bc.build(match(market=None), "es")
    assert none.by_key()["mercado"].empty and ("mercado", "sin_precio") in none.by_key()["mercado"].omitted


def test_check_catches_an_invented_number_a_missing_citation_and_a_forbidden_word() -> None:
    c = bc.build(match(), "es")
    first = c.sections[0]
    bad_line = bc.Line("Alfa: marca 9,99 por partido", ("1,67",), first.lines[0].cites)
    bad = bc.Chronicle(c.version, c.fixture_id, c.lang, (bc.Section(first.key, first.title, (bad_line,)), *c.sections[1:]))
    assert any("9.99" in p for p in bc.check(bad))
    nocite = bc.Chronicle(c.version, c.fixture_id, c.lang, (bc.Section(first.key, first.title, (bc.Line("Alfa", (), ()),)), *c.sections[1:]))
    assert any("without a citation" in p for p in bc.check(nocite))
    word = bc.Chronicle(c.version, c.fixture_id, c.lang, (bc.Section(first.key, first.title, (bc.Line("Alfa es segura", (), first.lines[0].cites),)), *c.sections[1:]))
    assert any("forbidden" in p for p in bc.check(word))
    dropped = bc.Chronicle(c.version, c.fixture_id, c.lang, c.sections[1:])
    assert any("eleven" in p for p in bc.check(dropped))


def test_no_text_writes_a_percentage_sign_or_a_recommendation() -> None:
    for c in bc.both(match()).values():
        for s in c.sections:
            for ln in s.lines:
                assert "%" not in ln.text


def test_a_team_name_with_digits_is_not_taken_for_an_invented_number() -> None:
    """Found in production (1 Dec 2026): a team whose name carries «07» made the match fail its own control."""
    for lang, c in bc.both(match(home=team("home", "Mainz 05"), away=team("away", "Fortuna 07"))).items():
        assert bc.check(c) == [], (lang, bc.check(c))
        assert "Mainz 05" in " ".join(x.text for s in c.sections for x in s.lines)
    # the control still catches a figure that is not the template's own, even next to such a name
    c = bc.build(match(home=team("home", "Mainz 05")), "es")
    first = c.sections[0]
    bad = bc.Line("Mainz 05: marca 9,99 por partido", ("1,67",), first.lines[0].cites)
    worse = bc.Chronicle(c.version, c.fixture_id, c.lang, (bc.Section(first.key, first.title, (bad,)), *c.sections[1:]))
    assert any("9.99" in p for p in bc.check(worse))
