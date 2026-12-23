"""IA-531: a match is a derby or a clásico when the written list says so, and it is called by its name. Before, by two grounds in the same city:
«Es un derbi» of Enppi - El Geish, and nothing of Real Madrid - Barcelona."""

from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any

import pytest
from pydantic import ValidationError
from scripts.rivalries import wrong_names

from fbi.api.contracts.common import RivalryName
from fbi.api.services import reading, story
from fbi.api.services.matches import rivalry_name, summary
from fbi.competitions import rivalries as rv
from fbi.intel import dossier
from fbi.intel.narrative import rules_narrative
from fbi.narrative import basic
from fbi.narrative import job as un

from .test_user_narrative import CAPS, FACTS, LIV, MU, F, S, good, inp, news, verdict

MADRID, BARCELONA, ATLETICO, GETAFE = 541, 529, 530, 546
SEVILLA, BETIS = 536, 543
ENPPI, EL_GEISH = 1037, 1039
AT = datetime(2026, 12, 23, 18, tzinfo=UTC)


# ── the list ─────────────────────────────────────────────────────────────────────────────────────────────────────────

def test_the_file_is_whole() -> None:
    f = rv.rivalries_file()
    assert len(f.rivalries) >= 300 and f.checked_at.year == 2026
    assert all(rv.sources(r) and all(u.startswith("https://") for u in rv.sources(r)) for r in f.rivalries)
    assert {r.kind for r in f.rivalries} == set(rv.KINDS)


@pytest.mark.parametrize(("pair", "kind", "es", "en"), [
    ((MADRID, BARCELONA), "classic", "el clásico del fútbol español", "El Clásico"),
    ((SEVILLA, BETIS), "derby", "el derbi sevillano", "the Seville derby"),
    ((42, 47), "derby", "el derbi del norte de Londres", "the North London derby"),
    ((42, 49), "derby", "un derbi londinense", "a London derby"),
    ((49, 36), "derby", "un derbi del oeste de Londres", "a West London derby"),
    ((435, 451), "classic", "el superclásico del fútbol argentino", "the Superclásico"),
    ((1125, 1139), "classic", "el clásico capitalino", "the Bogotá derby"),
    ((247, 257), "derby", "el Old Firm", "the Old Firm"),
    ((1577, 1040), "derby", "el derbi de El Cairo", "the Cairo derby"),
])
def test_a_match_has_its_own_name_whoever_plays_at_home(pair: tuple[int, int], kind: str, es: str, en: str) -> None:
    for home, away in (pair, pair[::-1]):
        r = rv.between(home, away)
        assert r is not None and (r.kind, r.es, r.en) == (kind, es, en)


def test_two_clubs_of_a_city_are_no_derby_by_that_alone() -> None:
    assert rv.between(ENPPI, EL_GEISH) is None and rv.between(1046, 14651) is None, "Wadi Degla - Ceramica Cleopatra: they share Cairo"
    assert rv.between(GETAFE, MADRID) is None and rv.between(MADRID, MADRID) is None and rv.between(None, BARCELONA) is None


def entry(**changes: Any) -> dict[str, Any]:
    return {"clubs": [1, 2], "who": "A, B", "kind": "derby", "es": "el derbi de aquí", "en": "the local derby", "source": ["Q1"], **changes}


@pytest.mark.parametrize(("entries", "why"), [
    ([entry(es="derbi de aquí")], "with its article"),
    ([entry(es="el clásico de aquí")], "what its name says"),
    ([entry(who="A")], "a name for each club"),
    ([entry(source=["la prensa"])], "a source is an item"),
    ([entry(), entry(clubs=[2, 1])], "named twice"),
    ([entry(clubs=[1, 2, 3], who="A, B, C", es="un derbi de aquí"), entry()], "after an entry of several"),
])
def test_an_entry_that_is_not_whole_is_refused(entries: list[dict[str, Any]], why: str) -> None:
    with pytest.raises(ValidationError, match=why):
        rv.RivalriesFile.model_validate({"schema": "rivalries/1", "checked_at": "2026-12-23", "pages": {}, "rivalries": entries})


def test_names_are_folded_as_the_checks_fold_a_sentence() -> None:
    for r in rv.rivalries_file().rivalries:
        assert rv.fold(r.es) == un.fold(r.es) and rv.fold(r.en) == un.fold(r.en)
    assert "derbi de ostfold" in rv.proper_names("es") and "el clasico" in rv.proper_names("en")
    assert "derbi londinense" not in rv.proper_names("es") and "london derby" not in rv.proper_names("en"), "one of several is no match's own name"


def test_the_check_says_which_id_is_another_club_s() -> None:
    f = rv.rivalries_file()
    names = {c: n for r in f.rivalries for c, n in zip(r.clubs, r.names, strict=True)}
    assert wrong_names(names, f.rivalries) == [], "one club, one name in the whole file"
    assert wrong_names({**names, MADRID: "Getafe"}, f.rivalries) == [f"{MADRID}: «Real Madrid» in the file, Getafe in the database"]


# ── the packet and the reading ───────────────────────────────────────────────────────────────────────────────────────

def fx(home: int, away: int, **changes: Any) -> dict[str, Any]:
    return {"id": None, "home_provider_id": home, "away_provider_id": away, "competition": "La Liga", "competition_kind": "League", "round": "Regular Season - 17",
            "home_base_city": "Madrid", "away_base_city": "Madrid", **changes}


def context(home: int, away: int, **changes: Any) -> dict[str, Any]:
    return dossier.context_profile(SimpleNamespace(), fx(home, away, **changes), at=AT)  # type: ignore[arg-type]


def test_the_dossier_reads_the_list_and_not_the_city() -> None:
    city = context(GETAFE, MADRID)
    assert city["derby"] is False and "rivalry" not in city
    derby = context(ATLETICO, MADRID)
    assert derby["derby"] is True and derby["rivalry"] == {"kind": "derby", "es": "el derbi madrileño", "en": "the Madrid derby"}
    classic = context(MADRID, BARCELONA, away_base_city="Barcelona")
    assert classic["derby"] is False and classic["rivalry"]["kind"] == "classic"


def content(ctx: dict[str, Any]) -> dict[str, Any]:
    return {"fixture": {"competition": "La Liga", "round": "Regular Season - 17"}, "dossier": {"context": ctx}}


def test_the_reading_says_the_kind_and_the_name() -> None:
    def kind(ctx: dict[str, Any]) -> dict[str, Any] | None:
        r = reading.Reading()
        reading.summary(r, content(ctx), [], None)
        return next((f.params for f in r.sections["summary"] if f.code == "match_kind"), None)
    assert kind(context(SEVILLA, BETIS)) == {"kind": "derby", "rivalry": "derby", "rivalry_es": "el derbi sevillano", "rivalry_en": "the Seville derby"}
    assert (kind(context(MADRID, BARCELONA)) or {})["kind"] == "classic"
    cup = kind(context(SEVILLA, BETIS, competition="Copa del Rey", competition_kind="Cup", round="Quarter-finals")) or {}
    assert (cup["kind"], cup["rivalry_es"]) == ("knockout", "el derbi sevillano"), "a cup tie is one, and keeps its name"
    friendly = kind(context(SEVILLA, BETIS, competition="Friendlies Clubs", round="Club Friendlies")) or {}
    assert (friendly["kind"], friendly["rivalry"]) == ("friendly", "derby")
    assert kind(context(GETAFE, MADRID)) is None
    assert kind({"derby": True}) is None, "a packet of before the list: its mark was the city"


def test_a_list_of_matches_has_a_line_for_a_derby_and_for_a_clasico() -> None:
    """UX-412: the web words both with the match's name; until it did, the list told a clásico's stakes."""
    derby, classic = (reading.headline(content(context(*p))) for p in ((SEVILLA, BETIS), (MADRID, BARCELONA)))
    assert derby is not None and (derby.params["kind"], derby.params["rivalry_es"]) == ("derby", "el derbi sevillano")
    assert classic is not None and (classic.params["kind"], classic.params["rivalry_es"]) == ("classic", "el clásico del fútbol español")
    assert reading.headline(content(context(GETAFE, MADRID))) is None


# ── the match the API gives (UX-412) ─────────────────────────────────────────────────────────────────────────────────

def test_a_match_carries_its_name_whichever_side_is_at_home_and_whatever_the_competition() -> None:
    assert rivalry_name(SEVILLA, BETIS) == rivalry_name(BETIS, SEVILLA) == RivalryName(kind="derby", es="el derbi sevillano", en="the Seville derby")
    clasico = rivalry_name(MADRID, BARCELONA)
    assert clasico is not None and (clasico.kind, clasico.es, clasico.en) == ("classic", "el clásico del fútbol español", "El Clásico")
    assert rivalry_name(GETAFE, MADRID) is None and rivalry_name(None, MADRID) is None


def test_the_name_goes_in_every_summary_of_a_match() -> None:
    row = {"id": 1, "provider_fixture_id": 1, "kickoff_at": AT, "status_short": "NS", "status_group": "scheduled", "round": "Quarter-finals",
           "provider_league_id": 143, "season": 2026, "competition_type": "domestic_cup", "competition_id": 1, "competition_name": "Copa del Rey",
           "competition_country": "Spain", "is_tracked": True, "home_id": 1, "home_name": "Sevilla", "home_provider_id": SEVILLA, "away_id": 2,
           "away_name": "Real Betis", "away_provider_id": BETIS, "odds_snapshots": 0, "odds_bookmakers": 0, "odds_markets": 0, "odds_first_at": None,
           "odds_last_at": None, "near_close_snapshots": 0, "predictions": 0}
    named = summary(row, AT)
    assert named.rivalry is not None and named.model_dump()["rivalry"] == {"kind": "derby", "es": "el derbi sevillano", "en": "the Seville derby"}
    assert summary({**row, "away_provider_id": GETAFE}, AT).rivalry is None


def test_the_owner_s_narrative_names_it() -> None:
    text = rules_narrative({"dossier": {"context": {"derby": True, "rivalry": {"kind": "derby", "es": "el derbi sevillano", "en": "the Seville derby"}}}})
    assert any("Es el derbi sevillano: la historia del cruce no cambia las probabilidades." in x for x in text.values())
    assert not any("derbi" in x for x in rules_narrative({"dossier": {"context": {"derby": True}}}).values())


# ── the chronicle ────────────────────────────────────────────────────────────────────────────────────────────────────

def named(kind: str, es: str, en: str, of: str | None = None) -> story.Fact:
    return F("P:dossier.context", "summary", "match_kind", kind=of or kind, rivalry=kind, rivalry_es=es, rivalry_en=en)


NORTH_WEST = named("derby", "el derbi del noroeste de Inglaterra", "the North West derby")
CLASICO = named("classic", "el clásico del fútbol español", "El Clásico")


def why(es: str, *facts: story.Fact, en: str | None = None, refs: tuple[str, ...] = ("P:fixture",), **changes: Any) -> str | None:
    text, lang = (es, "es") if en is None else (en, "en")
    return un.check_sentence(un.SentenceOut(text=text, refs=list(refs)), lang=lang, section="summary", inp=inp(facts=(*FACTS, *facts), **changes))


def lead(data: dict[str, Any], es: str, en: str, *refs: str) -> dict[str, Any]:
    data["es"]["summary"], data["en"]["summary"] = [S(es, *refs)], [S(en, *refs)]
    return data


def told(v: un.Verdict, lang: str = "es") -> list[tuple[str, str | None]]:
    assert v.ok and v.content is not None, [p.as_json() for p in v.problems]
    return [(x["text"], x.get("by")) for x in v.content[lang][0]["sentences"]]


def test_a_derby_told_with_no_fact_is_not_shown() -> None:
    assert "no fact does" in str(why("El derbi llega con el Liverpool tras cuatro victorias en cinco partidos.", refs=("P:form.away",)))
    assert "no fact does" in str(why("Es un clásico de la Premier League."))
    assert "no fact does" in str(why("", en="It is a classic fixture of the Premier League."))
    assert "no fact does" in str(why("", en="The derby comes on matchday 9 of the Premier League."))
    assert why("Manchester United recibe al Liverpool en la jornada 9 de la Premier League.") is None


def test_the_club_called_derby_is_no_derby_and_a_shape_is_no_clasico() -> None:
    beaten = F("P:results.home.3", "home", "result", side="home", team=MU, opponent="Derby", venue="home", goals_for=2, goals_against=0, outcome="W",
               competition="FA Cup", order=3)
    assert why("Manchester United ganó 2-0 en casa a Derby.", beaten, refs=("P:results.home.3",)) is None
    assert why("", beaten, en="Manchester United beat Derby 2-0 at home.", refs=("P:results.home.3",)) is None
    assert un.RIVALRY_SAID["es"].search("con un dibujo 4-4-2 clasico") is None and un.RIVALRY_SAID["en"].search("a classic counter-attacking side") is None


def test_a_news_item_that_says_it_may_be_told() -> None:
    said = news(104, "CONFIRMED", "The derby will be played without away fans, the clubs confirm.", source="BBC")
    assert why("El derbi se jugará sin aficionados visitantes, confirma BBC.", refs=("E:104",), news=(said,)) is None
    assert "no fact does" in str(why("El derbi se jugará sin aficionados visitantes, confirma Marca.", refs=("E:101",)))


def test_a_match_is_called_by_its_own_name_and_by_no_other() -> None:
    assert why("El derbi del noroeste de Inglaterra se juega en la jornada 9 de la Premier League.", NORTH_WEST) is None
    assert why("", NORTH_WEST, en="The North West derby comes on matchday 9 of the Premier League.") is None
    assert why("El derbi se juega en la jornada 9 de la Premier League.", NORTH_WEST) is None, "once named, «the derby»"
    assert "derbi de manchester" in str(why("El derbi de Mánchester se juega en la jornada 9 de la Premier League.", NORTH_WEST))
    assert "calls a derby" in str(why("El derbi se juega en la jornada 9 de La Liga.", CLASICO))
    assert "superclasico" in str(why("El superclásico se juega en la jornada 9 de La Liga.", CLASICO))
    assert why("El clásico se juega en la jornada 9 de La Liga.", CLASICO) is None
    rosario = named("classic", "el clásico rosarino", "the Rosario derby")
    assert why("El derbi se juega en la jornada 9 de la Premier League.", rosario) is None, "its English name is a derby"
    assert why("", CLASICO, en="The two meet in a derby on matchday 9 of La Liga.") is None, "in English any such match is called a derby"


def test_one_of_several_is_not_the_name_of_another() -> None:
    north = named("derby", "el derbi del norte de Londres", "the North London derby")
    assert why("", north, en="London derby for matchday 9 of the Premier League, with Manchester United at home.") is None
    assert why("Derbi de Londres por la jornada 9 de la Premier League.", north) is None
    south = named("derby", "el derbi del sur de Madrid", "the South Madrid derby")
    assert why("Un derbi madrileño en la jornada 9 de la Premier League.", south) is None
    assert "derbi madrileno" in str(why("El derbi madrileño se juega en la jornada 9 de la Premier League.", south))
    dundee = named("derby", "el derbi de Dundee", "the Dundee derby")
    marked = un._sides_marked(un.SentenceOut(text="Es el derbi de Dundee.", refs=["P:dossier.context"]), "es", inp(facts=(*FACTS, dundee), home="Dundee", away="Dundee Utd"))
    assert marked == [], "the name of the match names no side"


def test_the_name_says_nothing_of_a_side_nor_a_figure() -> None:
    rome = named("derby", "el derbi de Roma", "the Rome derby")
    base = inp(facts=(*FACTS, rome), home="Lazio", away="Roma")
    assert un._unnamed("El derbi de Roma llega en la jornada 9.", "es", base) == "El derbi llega en la jornada 9."
    road = named("derby", "el derbi de la M23", "the M23 derby")
    assert why("El derbi de la M23 se juega en la jornada 9 de la Premier League.", road) is None, "23 is no figure of a fact"
    pair = inp(facts=(*FACTS, road))
    assert un._same_numbers("El derbi de la M23 llega en la jornada 9.", "The derby comes on matchday 9.", pair)


def test_the_code_names_the_match_when_the_lead_does_not() -> None:
    facts = (*FACTS, NORTH_WEST)
    assert told(verdict(good(), facts=facts)) == [
        ("Manchester United recibe al Liverpool en la jornada 9 de la Premier League.", None),
        ("Es el derbi del noroeste de Inglaterra.", un.BY_CODE), ("Manchester United es 4.º, en plazas internacionales.", un.BY_CODE)]
    assert told(verdict(good(), facts=facts), "en")[1] == ("It is the North West derby.", un.BY_CODE)
    data = lead(good(), "El derbi del Noroeste de Inglaterra se juega en la jornada 9 de la Premier League.",
                "The North West derby comes on matchday 9 of the Premier League.", "P:fixture", "P:dossier.context")
    assert [by for _, by in told(verdict(data, facts=facts))] == [None, un.BY_CODE], "the lead says it: only the table is the code's"
    assert [t for t, _ in told(verdict(good()))][1:] == ["Manchester United es 4.º, en plazas internacionales."], "a match with no name"


def test_the_basic_chronicle_names_it_too() -> None:
    v = basic.told(inp(facts=(*FACTS, NORTH_WEST), news=(), version=reading.BASIC_NARRATIVE_VERSION))
    assert ("Es el derbi del noroeste de Inglaterra.", un.BY_CODE) in told(v) and ("It is the North West derby.", un.BY_CODE) in told(v, "en")


def test_a_chronicle_shown_that_called_a_derby_what_is_not_loses_that_sentence() -> None:
    data = good()
    data["es"]["risks"].append(S("El derbi siempre es un partido abierto.", "P:h2h"))
    data["en"]["risks"].append(S("The derby is always an open match.", "P:h2h"))
    content = {lang: [{"key": k, "sentences": v} for k, v in data[lang].items()] for lang in ("es", "en")}
    outcome, v = un.rechecked(content, inp(caps={**CAPS, "risks": 4}))
    assert outcome == "rechecked" and v is not None and v.content is not None
    assert not any("derbi" in x["text"] for sec in v.content["es"] for x in sec["sentences"])


def test_what_the_code_added_is_not_read_back_as_the_model_s() -> None:
    v = verdict(good(), facts=(*FACTS, NORTH_WEST))
    assert v.content is not None
    out = un._stored_out(v.content)
    assert out is not None and [s.text for s in out.es.summary] == ["Manchester United recibe al Liverpool en la jornada 9 de la Premier League."]
    assert un.rechecked(v.content, inp(facts=(*FACTS, NORTH_WEST)))[0] == "stands"


def test_the_model_is_given_the_name() -> None:
    facts = inp(facts=(*FACTS, NORTH_WEST)).body()["facts"]
    given = next(f for f in facts if f["code"] == "match_kind")["params"]
    assert given["rivalry_es"] == "el derbi del noroeste de Inglaterra" and "[rivalry_es]" in un.GLOSSARY["match_kind"]
    assert "never call it a derby" in un.GLOSSARY["match_kind"].replace("\n", " ") and (inp().home, inp().away) == (MU, LIV)
