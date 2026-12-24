"""The basic chronicle (IA-343, ``basic-narrative-v1``): what a match's facts say, written by the code and checked like a model's answer.
Pure - the pass that stores it and what the API shows are ``tests/integration/test_user_narrative.py``."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

from fbi.narrative import basic
from fbi.narrative import job as un

from .test_user_narrative import CAPS, FACTS, LIV, MU, F, inp, tie


def story(**changes: Any) -> un.NarrativeInput:
    return inp(**{"news": (), "caps": {k: v for k, v in CAPS.items() if k != "risks"}, **changes})


def text(content: dict[str, Any], lang: str, section: str) -> list[str]:
    return [s["text"] for sec in content[lang] if sec["key"] == section for s in sec["sentences"]]


def test_what_the_facts_say_in_both_languages_ia343() -> None:
    verdict = basic.told(story())
    assert verdict.ok and verdict.content is not None and not verdict.dropped, verdict.problems
    c = verdict.content
    assert c["level"] == "basic" and c["basic"] == {"v": "basic-narrative-v1"} and c["sources"] == []
    assert [sec["key"] for sec in c["es"]] == ["summary", "home", "away", "h2h"] == [sec["key"] for sec in c["en"]]
    # IA-351: each side's place in the table is the checker's own sentence, at the end of the lead - the same one the model's chronicle
    # carries. Liverpool's facts say only that it «plays for the title»: no position, no distance, nothing to tell
    assert text(c, "es", "summary") == [f"{MU} recibe a {LIV} en la Premier League.", f"{MU} es 4.º, en plazas internacionales."]
    assert text(c, "en", "summary") == [f"{MU} hosts {LIV} in Premier League.", f"{MU} is 4th, in the international places."]
    assert [x.get("by") for sec in c["es"] if sec["key"] == "summary" for x in sec["sentences"]] == [None, un.BY_CODE]
    assert text(c, "es", "home") == [
        f"{MU} suma 3 victorias, 1 empate y 1 derrota en sus últimos 5 partidos.",
        "Su último partido fue una victoria 2-1 en casa ante Fulham.",
        f"{MU} no cuenta con Lisandro Martínez."]
    assert text(c, "en", "home") == [
        f"{MU} has 3 wins, 1 draw and 1 defeat in its last 5 matches.",
        "Its latest match was a 2-1 win at home against Fulham.",
        f"{MU} is without Lisandro Martínez."]
    assert text(c, "es", "away") == [
        f"{LIV} suma 4 victorias y 1 empate en sus últimos 5 partidos.",
        "Su último partido fue una victoria 3-0 como visitante ante Everton.",
        f"{LIV} no cuenta con Trent Alexander-Arnold."], "a doubt is not told: only who the provider gives as out"
    assert text(c, "es", "h2h") == [
        f"En sus últimos 8 enfrentamientos hubo 2 victorias de {MU}, 3 empates y 3 victorias de {LIV}.",
        f"El más reciente, hace 8 meses en el campo de {MU}, lo ganó {LIV} 2-1."]
    assert text(c, "en", "h2h") == [
        f"Their last 8 meetings brought 2 wins for {MU}, 3 draws and 3 wins for {LIV}.",
        f"The latest, 8 months ago at the ground of {MU}, was won 2-1 by {LIV}."]
    assert all(s["refs"] for lang in ("es", "en") for sec in c[lang] for s in sec["sentences"]), "every sentence stands on a fact"
    assert basic.told(story()).content == c, "the same story, the same chronicle"


def test_a_record_at_a_ground_is_told_as_the_last_matches_there_ia426() -> None:
    """IA-426: «En casa, Ajax tiene 6 victorias en 6 partidos» read as every home match of the season; the record is the side's last
    matches at that ground (among its last ten), as IA-386 asks of a model's chronicle."""
    facts = (*FACTS, F("P:dossier.teams.home", "home", "venue_record", side="home", team=MU, n=4, wins=2, draws=1, losses=1),
             F("P:dossier.teams.away", "away", "venue_record", side="away", team=LIV, n=5, wins=5, draws=0, losses=0))
    verdict = basic.told(story(facts=facts))
    assert verdict.ok and verdict.content is not None and not verdict.dropped, verdict.problems
    c = verdict.content
    assert f"En sus últimos 4 partidos en casa, {MU} tiene 2 victorias, 1 empate y 1 derrota." in text(c, "es", "home")
    assert f"In its last 4 home matches, {MU} has 2 wins, 1 draw and 1 defeat." in text(c, "en", "home")
    assert f"En sus últimos 5 partidos como visitante, {LIV} tiene 5 victorias." in text(c, "es", "away")
    assert f"In its last 5 away matches, {LIV} has 5 wins." in text(c, "en", "away")


def test_it_is_checked_like_an_answer_and_a_refused_sentence_goes_ia343(monkeypatch: Any) -> None:
    real = basic._latest

    def wrong(facts: Any) -> basic.Pair | None:
        pair = real(facts)
        return None if pair is None else (pair[0].replace("Su último partido", "Su último partido, el más antiguo,").replace("2-1", "2-2"),
                                          pair[1].replace("2-1", "2-2"), pair[2])

    monkeypatch.setattr(basic, "_latest", wrong)
    verdict = basic.told(story())
    assert verdict.ok and verdict.content is not None
    assert not any("2-2" in t for lang in ("es", "en") for t in text(verdict.content, lang, "home")), "the wrong sentence is not shown"
    assert any(p.where.endswith("home[1]") for p in verdict.dropped), "… and what the checks said of it is kept"
    assert len(text(verdict.content, "es", "home")) == len(text(verdict.content, "en", "home")) == 2


def test_limits_sections_and_what_is_not_told_ia343() -> None:
    short = basic.told(story(caps={"summary": 1, "home": 2, "away": 1}))
    assert short.ok and short.content is not None
    assert [sec["key"] for sec in short.content["es"]] == ["summary", "home", "away"], "no head-to-head in the story, none written"
    assert len(text(short.content, "es", "home")) == 2 and len(text(short.content, "es", "away")) == 1
    with_risks = basic.told(inp())  # the story has news and a risks paragraph: the basic chronicle tells neither
    assert with_risks.ok and with_risks.content is not None
    assert "risks" not in [sec["key"] for sec in with_risks.content["es"]] and with_risks.content["sources"] == []
    no_side = basic.told(story(facts=tuple(f for f in FACTS if f.section != "away")))
    assert not no_side.ok and any(p.why == "empty" for p in no_side.problems), "a side with nothing to tell: no basic chronicle"
    # IA-351: the table is the checker's (``job.side_table``, shown in ``test_table_told_ia351``): here, that the lead carries it
    placed = tuple(replace(f, params={**f.params, "place": "ucl"}) if f.code == "stakes_zone" else f for f in FACTS)
    assert text(basic.told(story(facts=placed)).content or {"es": []}, "es", "summary")[1] == f"{MU} es 4.º, en puestos de Champions League."
    far = tuple(F("P:stakes.home", "home", "stakes_gap_up", side="home", team=MU, gap=14, zone="europe") if f.code == "stakes_zone"
                else f for f in FACTS)
    assert text(basic.told(story(facts=far)).content or {"es": []}, "es", "summary") == [f"{MU} recibe a {LIV} en la Premier League."], \
        "fourteen points from a zone is no news of a side: the lead says who plays and no more"
    sunk = (*(f for f in FACTS if f.code != "stakes_pressure"),
            F("P:stakes.away", "away", "stakes_zone", side="away", team=LIV, rank=18, zone="relegation"),
            F("P:stakes.away", "away", "stakes_gap_up", side="away", team=LIV, gap=5, zone="europe"))
    assert text(basic.told(story(facts=sunk)).content or {"es": []}, "es", "summary")[2] == f"{LIV} es 18.º, en zona de descenso.", \
        "a side in the relegation zone is not told its distance to the places above"
    near = tuple(F("P:stakes.home", "home", "stakes_gap_up", side="home", team=MU, gap=1, zone="europe") if f.code == "stakes_zone"
                 else f for f in FACTS)
    assert f"{MU} está a 1 punto de las plazas internacionales." in text(basic.told(story(facts=near)).content or {"es": []}, "es", "summary")


def test_the_lead_names_the_round_and_how_it_is_settled_ia343() -> None:
    """The round by its name (``job.round_named``) and, when the packet's phase knows it, how it is settled (IA-344). The story marks a
    neutral ground only when the catalogue knows it (true or absent): a final or a semi-final that is not a leg of two may be at a
    ground that is neither side's, so its lead says the two sides meet; a leg of a tie, or any other round, has its host."""
    def lead(lang: str = "es", tie: str | None = None, size: int | None = None, **intro: Any) -> str:
        facts = tuple(F("P:fixture", "summary", "match_intro", **{"competition": "Copa Uruguay", **intro}) if f.code == "match_intro"
                      else f for f in FACTS)
        seen = {**({"kind": tie} if tie else {}), **({"round_size": size} if size else {})}
        verdict = basic.told(story(facts=facts, competition="Copa Uruguay", tie=seen))
        assert verdict.ok and verdict.content is not None, verdict.problems
        assert not verdict.dropped, verdict.dropped
        return text(verdict.content, lang, "summary")[0]

    assert lead(round="Final") == f"{MU} y {LIV} se enfrentan en la final de la Copa Uruguay."
    assert lead("en", round="Final") == f"{MU} and {LIV} meet in the final of Copa Uruguay."
    assert lead(round="Final", tie="single_match") == f"{MU} y {LIV} se enfrentan en la final de la Copa Uruguay, a partido único."
    assert lead("en", round="Final", tie="single_match") == f"{MU} and {LIV} meet in the final of Copa Uruguay, a single-match tie."
    assert lead(round="Final", tie="first_leg") == f"{MU} recibe a {LIV} en la ida de la final de la Copa Uruguay."
    assert lead("en", round="Final", tie="first_leg") == f"{MU} hosts {LIV} in the first leg of the final of Copa Uruguay."
    assert lead(round="Clausura - Semi-finals") == f"{MU} y {LIV} se enfrentan en las semifinales del Clausura de la Copa Uruguay."
    assert lead(round="Final", neutral=True) == f"{MU} y {LIV} se enfrentan en campo neutral en la final de la Copa Uruguay."
    assert lead(round="Quarter-finals") == f"{MU} recibe a {LIV} en los cuartos de final de la Copa Uruguay."
    assert lead(round="4th Round", tie="single_match") == f"{MU} recibe a {LIV} en la cuarta ronda de la Copa Uruguay, a partido único."
    assert lead("en", round="Round of 128", tie="single_match") == f"{MU} hosts {LIV} in the round of 128 of Copa Uruguay, a single-match tie."
    assert lead(round="Round of 32") == f"{MU} recibe a {LIV} en los dieciseisavos de final de la Copa Uruguay."
    assert lead(round="Semi-finals", tie="single_match", size=27) == f"{MU} recibe a {LIV} en la Copa Uruguay, a partido único.", \
        "27 matches filed as «Semi-finals» are not the semi-finals: the round is not named"
    assert lead(round="Semi-finals", tie="single_match", size=2) == f"{MU} y {LIV} se enfrentan en las semifinales de la Copa Uruguay, a partido único."
    assert lead(round="Play Offs") == f"{MU} recibe a {LIV} en la Copa Uruguay.", "a round with no name here is not named"
    assert lead(round="Play Offs", tie="first_leg") == f"{MU} recibe a {LIV} en la ida de una eliminatoria de la Copa Uruguay."
    assert lead("en", round="Play Offs", tie="single_match") == f"{MU} hosts {LIV} in Copa Uruguay, a single-match tie."
    # IA-351: with its half-season, which the label carries
    assert lead(round="Apertura - Play Offs") == f"{MU} recibe a {LIV} en el Apertura de la Copa Uruguay."
    assert lead(round="Apertura - Play Offs", tie="first_leg") == f"{MU} recibe a {LIV} en la ida de una eliminatoria del Apertura de la Copa Uruguay."
    assert lead("en", round="Apertura - Play Offs", tie="single_match") == f"{MU} hosts {LIV} in the Copa Uruguay Apertura, a single-match tie."
    friendly = basic.told(story(facts=(*(f for f in FACTS if f.code not in un.TABLE_CODES),  # a friendly has no table
                                       F("P:dossier.context", "summary", "match_kind", kind="friendly"))))
    assert friendly.ok and friendly.content is not None and not friendly.dropped, friendly.problems
    assert text(friendly.content, "es", "summary") == [f"{MU} y {LIV} juegan un amistoso."]
    assert text(friendly.content, "en", "summary") == [f"{MU} and {LIV} play a friendly."]
    assert lead(match_day=22, round=None) == f"{MU} recibe a {LIV} en la jornada 22 de la Copa Uruguay."
    assert lead("en", match_day=22, round=None) == f"{MU} hosts {LIV} on matchday 22 of Copa Uruguay."


def test_the_half_season_of_a_round_and_a_meeting_told_alone_ia351() -> None:
    """IA-351 (the first basic chronicles read, 11-dic-2026): «… en la final de Primera B» of the round «Clausura - Final» - the season
    has another final; and «El más reciente, hace 8 meses…» with no sentence of the head-to-head before it."""
    def lead(lang: str = "es", tie: str | None = None, competition: str = "Primera B", **intro: Any) -> str:
        facts = tuple(F("P:fixture", "summary", "match_intro", **{"competition": competition, **intro}) if f.code == "match_intro" else f
                      for f in FACTS if f.code not in un.TABLE_CODES)
        verdict = basic.told(story(facts=facts, competition=competition, tie={"kind": tie} if tie else {}))
        assert verdict.ok and verdict.content is not None and not verdict.dropped, (verdict.problems, verdict.dropped)
        return text(verdict.content, lang, "summary")[0]

    assert lead(round="Clausura - Final") == f"{MU} y {LIV} se enfrentan en la final del Clausura de la Primera B."
    assert lead("en", round="Clausura - Final") == f"{MU} and {LIV} meet in the final of the Primera B Clausura."
    assert lead(round="Clausura - Final", tie="first_leg") == f"{MU} recibe a {LIV} en la ida de la final del Clausura de la Primera B."
    assert lead(round="Apertura - Semi-finals", tie="single_match") == (
        f"{MU} y {LIV} se enfrentan en las semifinales del Apertura de la Primera B, a partido único.")
    assert lead(round=None, match_day=22, stage="Clausura") == f"{MU} recibe a {LIV} en la jornada 22 del Clausura de la Primera B."
    assert lead("en", round=None, match_day=22, stage="Clausura") == f"{MU} hosts {LIV} on matchday 22 of the Primera B Clausura."
    assert lead(round="Apertura - Play Offs") == f"{MU} recibe a {LIV} en el Apertura de la Primera B."
    assert lead(round="Clausura - Final", competition="Division Profesional - Clausura") == (
        f"{MU} y {LIV} se enfrentan en la final de la Division Profesional - Clausura."), "a competition that names its half-season says it once"
    assert lead(round=None, match_day=9, stage=None) == f"{MU} recibe a {LIV} en la jornada 9 de la Primera B."
    alone = basic.told(story(facts=tuple(f for f in FACTS if f.code != "h2h")))
    assert alone.ok and alone.content is not None and not alone.dropped, alone.problems
    assert text(alone.content, "es", "h2h") == [f"Su último enfrentamiento, hace 8 meses en el campo de {MU}, lo ganó {LIV} 2-1."]
    assert text(alone.content, "en", "h2h") == [f"Their latest meeting, 8 months ago at the ground of {MU}, was won 2-1 by {LIV}."]


def test_a_second_leg_keeps_the_sentence_of_the_code_ia343() -> None:
    second = tie(1, 2)
    facts = second.facts + tuple(f for f in FACTS if f.section in ("home", "away"))
    verdict = basic.told(replace(second, facts=facts, caps={"summary": 2, "home": 3, "away": 3}))
    assert verdict.ok and verdict.content is not None, verdict.problems
    lead = [s for sec in verdict.content["es"] if sec["key"] == "summary" for s in sec["sentences"]]
    assert [s["text"] for s in lead[:2]] == [f"{MU} recibe a {LIV} en las semifinales de la Liga MX.",
                                            f"La ida, en el campo de {LIV}, la ganó {LIV} 2-1."]
    assert lead[-1].get("by") == "code" and "En el global" in lead[-1]["text"] and len(lead) == 4
    assert lead[2] == {"text": f"{MU} es 4.º, en plazas internacionales.", "refs": ["P:stakes.home"], "by": "code"}, \
        "IA-351: the table (these facts carry one) before the worth of the second leg"
    assert text(verdict.content, "en", "summary")[1] == f"The first leg, at the ground of {LIV}, was won 2-1 by {LIV}."
    known = basic.told(replace(second, facts=facts, caps={"summary": 2, "home": 3, "away": 3}, tie={"kind": "second_leg"}))
    assert known.ok and known.content is not None and not known.dropped, known.problems
    assert text(known.content, "es", "summary")[0] == f"{MU} recibe a {LIV} en la vuelta de las semifinales de la Liga MX."
    assert text(known.content, "en", "summary")[0] == f"{MU} hosts {LIV} in the second leg of the semi-finals of Liga MX."
    level = basic.told(replace(tie(1, 1), facts=tie(1, 1).facts + tuple(f for f in FACTS if f.section in ("home", "away")),
                               caps={"summary": 2, "home": 3, "away": 3}))
    assert level.ok and level.content is not None, level.problems
    assert text(level.content, "es", "summary")[1] == f"La ida, en el campo de {LIV}, terminó en empate 1-1."


def test_a_players_goals_are_those_of_the_latest_matches_ia349() -> None:
    """IA-349: «Su máximo goleador es K. Ajer, con 2 goles» (the first basic chronicles read, 11-dic-2026) of a player picked for his
    minutes. The fact is told in the checker's own words, and not at all without its matches or for a single goal."""
    def away(*scorer: Any) -> list[str]:
        verdict = basic.told(story(facts=(*FACTS, *scorer), caps={"summary": 2, "home": 5, "away": 5, "h2h": 2}))
        assert verdict.ok and verdict.content is not None, verdict.problems
        return text(verdict.content, "es", "away") + text(verdict.content, "en", "away")

    told = away(F("P:dossier.players.away", "away", "top_scorer", side="away", team=LIV, player="Mohamed Salah", goals=3, minutes=700, matches=8))
    assert "Mohamed Salah lleva 3 goles en 8 partidos recientes." in told and "Mohamed Salah has 3 goals in 8 recent matches." in told
    assert not any("goleador" in t or "scorer" in t for t in told)
    for scorer in (F("P:dossier.players.away", "away", "top_scorer", side="away", team=LIV, player="Mohamed Salah", goals=3, minutes=700),
                   F("P:dossier.players.away", "away", "top_scorer", side="away", team=LIV, player="Mohamed Salah", goals=1, minutes=700,
                     matches=8)):
        assert not any("Salah lleva" in t or "Salah has" in t for t in away(scorer)), scorer.params



def misread_as_latin1(name: str) -> str:
    return name.encode("utf-8").decode("latin-1")


def test_a_name_stored_as_utf8_read_as_latin1_is_not_written_ia364() -> None:
    """IA-364: 787 players of ``core.players`` (13-dic-2026) have their name as UTF-8 read as Latin-1 - «M. TufekoviÄ», «J. GarcÃ­a».
    The basic chronicle names players (who is out, a player's goals): such a name is left out, never mended."""
    real = ("M. Tufeković", "J. García", "B. Ásmundsdóttir", "O. Søe", "U. İslamoğlu", "N. Čelik", "R. Bădulescu")
    assert all(basic.misread(misread_as_latin1(n)) for n in real)
    assert basic.misread(misread_as_latin1("N\u2019Golo Kanté")), "three bytes too: the right quotation mark"
    fine = ("Åge Hareide", "Ängelholm", "João Félix", "Thomas Müller", "M. Tufeković", "Jørgensen", "Saúl Ñíguez", "Martin Ødegaard",
            "Łukasz Fabiański", "Šimić", "Hakan Çalhanoğlu", "N'Golo Kanté", "Erling Haaland", "E. Viðarsdóttir", "İlkay Gündoğan",
            "Ángel Di María", "Óscar Mingueza", "Jérôme Boateng", "Sadio Mané", "Ştefan Radu", "Mesut Özil", "Sondre Brunstad Fet")
    assert not any(basic.misread(n) for n in fine), [n for n in fine if basic.misread(n)]

    def section(lang: str, side: str, *facts: Any) -> list[str]:
        verdict = basic.told(story(facts=facts, caps={"summary": 2, "home": 5, "away": 5, "h2h": 2}))
        assert verdict.ok and verdict.content is not None, verdict.problems
        return text(verdict.content, lang, side)

    out = [f for f in FACTS if f.code == "absence" and f.params.get("player") == "Lisandro Martínez"]
    assert len(out) == 1
    bad = replace(out[0], params={**out[0].params, "player": misread_as_latin1("Lisandro Martínez")})
    told = section("es", "home", *(bad if f is out[0] else f for f in FACTS))
    assert not any("no cuenta con" in t for t in told), "his only absence: no sentence of absences"
    assert f"{MU} no cuenta con Lisandro Martínez." in section("es", "home", *FACTS), "the name as stored right is told"
    scorer = F("P:dossier.players.away", "away", "top_scorer", side="away", team=LIV, player=misread_as_latin1("Luis Díaz"), goals=3,
               minutes=700, matches=8)
    assert not any("lleva 3 goles" in t for t in section("es", "away", *FACTS, scorer)), "no scorer's sentence with such a name"
    right = F("P:dossier.players.away", "away", "top_scorer", side="away", team=LIV, player="Luis Díaz", goals=3, minutes=700, matches=8)
    assert "Luis Díaz lleva 3 goles en 8 partidos recientes." in section("es", "away", *FACTS, right)
