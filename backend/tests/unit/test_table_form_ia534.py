"""IA-534 (the owner's third axis, level A of the chronicle: «rivales enfrentados y dificultad de esos partidos», «estadísticas que
realmente merecen atención»): where the rivals of a side's last matches are in the table today, and the one figure in which the side is
alone at an end of it - a block of the packet only code reads, two facts of the story no model is sent, and two sentences the code
writes in the side's paragraph."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from fbi.ai import packet, table_form, views
from fbi.api.services import reading, story
from fbi.narrative import job as un

from .test_calendar_told_ia520 import AWAY, HOME
from .test_side_told_ia521 import everything, the_facts
from .test_user_narrative import FACTS, good, inp

START = datetime(2026, 8, 1, 15, tzinfo=UTC)
TEAMS = 12
RANKS = {n: n for n in range(1, TEAMS + 1)}
"""A table of twelve where each side's number is its place."""


def match(day: int, home: int, away: int, gh: int, ga: int) -> table_form.Match:
    return START + timedelta(days=7 * day), home, away, gh, ga


def row(wins: tuple[int, int], draws: tuple[int, int], losses: tuple[int, int], **more: Any) -> dict[str, Any]:
    """A row of the table by (home, away) wins, draws and losses."""
    return {"home_wins": wins[0], "away_wins": wins[1], "home_draws": draws[0], "away_draws": draws[1], "home_losses": losses[0],
            "away_losses": losses[1], **more}


SIX = [match(1, 3, 12, 2, 0), match(2, 9, 3, 1, 1), match(3, 3, 1, 0, 2), match(4, 7, 3, 0, 1), match(5, 3, 5, 3, 3),
       match(6, 11, 3, 0, 4)]
"""Six matches of side 3, the oldest first: won, drew, lost, won, drew, won."""
ROW = row((1, 2), (1, 1), (1, 0))


# ── the rivals a side has just faced ─────────────────────────────────────────────────────

def test_the_last_five_rivals_are_told_by_their_place_today() -> None:
    assert table_form.rivals_faced(3, RANKS, SIX, ROW) == {"n": 5, "ranks": [1, 5, 7, 9, 11], "teams": 12, "wins": 2, "draws": 2,
                                                          "losses": 1}, "the five newest: not the one against the last side"
    assert table_form.rivals_faced(3, RANKS, list(reversed(SIX)), ROW) == table_form.rivals_faced(3, RANKS, SIX, ROW), "by their date"
    assert table_form.FACED_N == 5 and table_form.TEAMS_MIN == packet.RECORD_TEAMS


def test_nothing_is_added_up_from_results_that_are_not_the_rows_own() -> None:
    assert table_form.rivals_faced(3, RANKS, SIX[1:], ROW) is None, "a result is missing: the row counts six matches"
    assert table_form.rivals_faced(3, RANKS, SIX, row((1, 2), (1, 1), (0, 1))) is not None, "win for win, whatever the ground"
    assert table_form.rivals_faced(3, RANKS, SIX, row((2, 2), (1, 1), (0, 0))) is None
    assert table_form.rivals_faced(3, RANKS, SIX, {**ROW, "away_losses": None}) is None, "a row that does not say"
    assert table_form.rivals_faced(3, RANKS, SIX[:4], row((1, 1), (0, 1), (1, 0))) is None, "four matches are not five"
    assert table_form.rivals_faced(3, {**RANKS, 12: 13}, SIX, ROW) is None, "ranks that do not run from one to the table's size"
    assert table_form.rivals_faced(3, {n: n for n in range(1, 9)}, SIX, ROW) is None, "a table of eight"
    assert table_form.rivals_faced(13, RANKS, SIX, ROW) is None, "a side that is not in the table"
    gone = {n: n for n in range(1, 11)}
    assert table_form.rivals_faced(3, gone, [m for m in SIX if m[1] != 3 or m[2] != 12], row((0, 2), (1, 1), (1, 0))) is None, \
        "a rival of the five that is not in the table"


# ── the figure in which a side is alone ───────────────────────────────────────────────────

def rows(**changed: tuple[int, int, int]) -> dict[int, dict[str, Any]]:
    """Twelve rows of ten matches, every side with 12 goals scored and 12 conceded but the ones given as (played, scored, conceded)."""
    out = {n: {"played": 10, "goals_for": 12, "goals_against": 12} for n in RANKS}
    for key, (played, scored, conceded) in changed.items():
        out[int(key[1:])] = {"played": played, "goals_for": scored, "goals_against": conceded}
    return out


def stats(corners: dict[int, int] | None = None, made: dict[int, int] | None = None, rounds: int = 10,
          without: tuple[int, int] = (0, 0)) -> list[dict[str, Any]]:
    """``rounds`` rounds of 1 v 2, 3 v 4… in which every side takes 5 corners and has 4 shots on target a match, but the ones given;
    ``without``: the side whose first matches have no statistics, and how many."""
    corners, made = corners or {}, made or {}
    out = []
    for r in range(rounds):
        for h in range(1, TEAMS, 2):
            a = h + 1
            bare = without[0] in (h, a) and r < without[1]
            out.append({"kickoff_at": START + timedelta(days=7 * r), "round": f"Regular Season - {r + 1}", "home_team_id": h,
                        "away_team_id": a, "goals_home": 1, "goals_away": 1,
                        "corners_home": None if bare else corners.get(h, 5), "corners_away": None if bare else corners.get(a, 5),
                        "sot_home": None if bare else made.get(h, 4), "sot_away": None if bare else made.get(a, 4)})
    return out


def best(team: int, of: dict[int, dict[str, Any]], matches: list[dict[str, Any]] | None = None) -> dict[str, Any] | None:
    return table_form.standout(team, table_form.figures(RANKS, of, matches or []), TEAMS)


def test_a_side_alone_at_an_end_of_a_figure_is_told_it_with_its_matches() -> None:
    assert best(4, rows(t4=(10, 24, 12))) == {"metric": "goals_for", "end": "most", "value": 2.4, "total": 24, "n": 10, "next": 1.2,
                                              "teams": 12}
    assert best(4, rows(t4=(10, 12, 3))) == {"metric": "goals_against", "end": "least", "value": 0.3, "total": 3, "n": 10, "next": 1.2,
                                             "teams": 12}
    assert best(4, rows(t4=(10, 12, 30)))["end"] == "most" and best(4, rows(t4=(10, 2, 12)))["metric"] == "goals_for"  # type: ignore[index]
    assert best(4, rows(t4=(10, 24, 3)))["metric"] == "goals_for", "one figure a side: the goals it scores before the ones it concedes"  # type: ignore[index]
    assert best(5, rows(t4=(10, 24, 12))) is None, "… and nothing of a side in the middle of every figure"
    assert best(4, rows(t4=(8, 12, 12))) == {"metric": "goals_for", "end": "most", "value": 1.5, "total": 12, "n": 8, "next": 1.2,
                                             "teams": 12}, "by the figure a match: the same goals in fewer matches"


def test_a_figure_is_compared_only_when_every_side_has_it_and_a_side_is_alone() -> None:
    assert best(4, rows(t4=(10, 24, 12), t7=(10, 24, 12))) is None, "two sides at the top: nobody is alone"
    assert best(4, rows(t4=(10, 24, 12), t7=(7, 3, 9))) is None, "a side with seven matches: the table is not compared"
    assert table_form.STANDOUT_MIN == 8
    assert best(4, rows(t4=(17, 41, 21), t7=(32, 77, 40))) is None, "2,41 and 2,41 as a reader is shown them: not beyond"
    assert best(4, rows(t4=(17, 42, 21), t7=(32, 77, 40))) == {"metric": "goals_for", "end": "most", "value": 2.47, "total": 42, "n": 17,
                                                               "next": 2.41, "teams": 12}
    missing = rows(t4=(10, 24, 12))
    del missing[9]["goals_for"]
    assert best(4, missing) is None, "a row that does not say its goals: the goals of the table are not compared"


def test_the_statistics_are_told_from_the_stages_matches_when_the_provider_gives_them_for_all() -> None:
    level = rows()
    assert best(4, level, stats()) is None
    assert best(4, level, stats(corners={4: 8})) == {"metric": "corners", "end": "most", "value": 8.0, "total": 80, "n": 10, "next": 5.0,
                                                    "teams": 12}
    assert best(4, level, stats(made={4: 7})) == {"metric": "sot_for", "end": "most", "value": 7.0, "total": 70, "n": 10, "next": 4.0,
                                                  "teams": 12}
    assert best(3, level, stats(made={4: 7})) == {"metric": "sot_against", "end": "most", "value": 7.0, "total": 70, "n": 10,
                                                  "next": 4.0, "teams": 12}, "what its rival of every round made, it faced"
    assert best(4, level, stats(made={4: 1}))["end"] == "least" and best(3, level, stats(made={4: 1}))["metric"] == "sot_against"  # type: ignore[index]
    assert best(4, level, stats(corners={4: 8}, without=(9, 3))) is None, "a side with 7 matches of 10 with statistics: under four in five"
    assert best(4, level, stats(corners={4: 8}, without=(9, 2))) is not None and table_form.STANDOUT_SHARE * 10 == 8
    assert best(4, level, stats(corners={4: 8}, rounds=7)) is None, "seven matches are a start of season"
    assert best(4, rows(t4=(10, 24, 12)), stats(corners={4: 8}))["metric"] == "goals_for"  # type: ignore[index]
    assert {m for m, _ in table_form.STANDOUT_ORDER} == set(table_form.METRICS) and len(set(table_form.STANDOUT_ORDER)) == 10


def test_the_block_is_of_the_two_sides_and_of_nothing_else() -> None:
    table_rows = {n: {**r, **row((0, 0), (5, 5), (0, 0))} for n, r in rows(t4=(10, 24, 12)).items()}
    got = table_form.block(3, 4, RANKS, table_rows, stats(corners={3: 9}))
    assert got == {"version": "table-form-v1",
                   "home": {"faced": {"n": 5, "ranks": [4, 4, 4, 4, 4], "teams": 12, "wins": 0, "draws": 5, "losses": 0},
                            "standout": {"metric": "corners", "end": "most", "value": 9.0, "total": 90, "n": 10, "next": 5.0, "teams": 12}},
                   "away": {"faced": {"n": 5, "ranks": [3, 3, 3, 3, 3], "teams": 12, "wins": 0, "draws": 5, "losses": 0},
                            "standout": {"metric": "goals_for", "end": "most", "value": 2.4, "total": 24, "n": 10, "next": 1.2,
                                         "teams": 12}}}
    assert table_form.block(5, 6, RANKS, rows(), stats()) is None, "no row that counts the results, nobody alone: no block"
    assert table_form.block(3, 3, RANKS, table_rows, stats()) is None and table_form.block(3, 13, RANKS, table_rows, stats()) is None
    assert table_form.block(3, 4, {n: n for n in range(1, 9)}, table_rows, stats()) is None, "a table of eight"


def test_no_model_is_given_the_block_and_the_reading_hands_it_to_the_story() -> None:
    assert "table_form" in views.CODE_BLOCKS and "table_form" in reading.PACKET_BLOCKS
    assert "table_form" not in views.model_view({"table_form": {}, "schedule": {}})
    assert {story.FACED_CODE, story.STANDOUT_CODE} <= story.CODE_ONLY and {story.FACED_CODE, story.STANDOUT_CODE} <= un.NOT_SENT
    assert "goals_for, st.goals_against" in packet.STANDINGS_SQL and "fetched_at <= %(at)s" in table_form.STAGE_SQL


# ── the story ────────────────────────────────────────────────────────────�

FACED = {"n": 5, "ranks": [4, 9, 13, 17, 20], "teams": 20, "wins": 3, "draws": 1, "losses": 1}
ALONE = {"metric": "goals_for", "end": "most", "value": 2.41, "total": 41, "n": 17, "next": 2.12, "teams": 20}


def content(**sides: dict[str, Any]) -> dict[str, Any]:
    return {"fixture": {"home": {"name": HOME}, "away": {"name": AWAY}}, "table_form": {"version": table_form.VERSION, **sides}}


def test_the_story_keeps_two_facts_of_each_side() -> None:
    found = story.form_facts(content(home={"faced": FACED, "standout": ALONE}, away={"faced": {**FACED, "wins": 0, "draws": 0, "losses": 5}}))
    assert [(f.ref, f.section, f.code) for f in found] == [("P:table_form.home.faced", "home", story.FACED_CODE),
                                                           ("P:table_form.home.standout", "home", story.STANDOUT_CODE),
                                                           ("P:table_form.away.faced", "away", story.FACED_CODE)]
    assert found[0].params == {"side": "home", "team": HOME, "n": 5, "ranks": [4, 9, 13, 17, 20], "teams": 20, "wins": 3, "draws": 1,
                               "losses": 1, "points": 10}
    assert found[1].params == {"side": "home", "team": HOME, "metric": "goals_for", "end": "most", "value": 2.41, "total": 41, "n": 17,
                               "next": 2.12, "teams": 20}
    assert found[2].params["points"] == 0
    whole = story.story_facts(content(home={"faced": FACED, "standout": ALONE}), [], [])
    assert [f.code for f in whole.facts if f.code in (story.FACED_CODE, story.STANDOUT_CODE)] == [story.FACED_CODE, story.STANDOUT_CODE]
    assert whole.unranked == story.story_facts(content(), [], []).unranked, "the model is sent the same: the chronicle shown is carried"


def test_a_block_that_is_not_what_the_packet_writes_tells_nothing() -> None:
    def facts(**changed: Any) -> list[story.Fact]:
        return story.form_facts(content(home={"faced": {**FACED, **{k: v for k, v in changed.items() if k in FACED}},
                                              "standout": {**ALONE, **{k: v for k, v in changed.items() if k in ALONE and k not in FACED}}}))

    assert len(facts()) == 2
    for bad in ({"ranks": [4, 9, 13, 17]}, {"ranks": [9, 4, 13, 17, 20]}, {"ranks": [4, 9, 13, 17, 21]}, {"ranks": [0, 9, 13, 17, 20]},
                {"wins": 4}, {"wins": -1, "draws": 5}, {"ranks": [4, 9, 13, 17, True]}, {"ranks": "4, 9"}):
        assert [f.code for f in facts(**bad)] == [story.STANDOUT_CODE], bad
    wrong: tuple[dict[str, Any], ...] = ({"metric": "cards"}, {"end": "top"}, {"value": 2.0}, {"next": 2.41}, {"next": 2.5}, {"total": 44},
                                         {"value": True}, {"value": -1.0})
    for other in wrong:
        assert [f.code for f in story.form_facts(content(home={"faced": FACED, "standout": {**ALONE, **other}}))] == [story.FACED_CODE], other
    assert [f.code for f in story.form_facts(content(home={"faced": {**FACED, "n": 4, "ranks": [4, 9, 13, 17], "wins": 2}}))] == []
    assert story.form_facts(content(home={"standout": {**ALONE, "n": 7, "total": 17, "value": 2.43}})) == [], "seven matches"
    assert story.form_facts(content(home={"standout": {**ALONE, "teams": 8}})) == []
    assert story.form_facts(content(home={"standout": {**ALONE, "end": "least", "value": 0.59, "total": 10, "next": 0.71}})) != []
    assert story.form_facts({"table_form": {"home": {"faced": FACED}}}) == [], "a match whose sides have no name"
    assert story.form_facts({}) == [] and story.form_facts(content(home="x")) == []  # type: ignore[arg-type]


# ── the sentences ──────────────────────────────────────────────────────────�

FACED_ES = (f"En sus últimos 5 partidos de este torneo, {HOME} ha sumado 10 puntos de 15 posibles ante rivales que hoy son 4.º, 9.º, 13.º, "
            "17.º y 20.º de la tabla.")
FACED_EN = (f"In their last 5 matches of this competition, {HOME} have taken 10 points of a possible 15, against sides that are now 4th, "
            "9th, 13th, 17th and 20th in the table.")
ALONE_ES = f"Ningún equipo de la tabla marca más goles que {HOME}: 2,41 por partido (41 en 17 partidos)."
ALONE_EN = f"No side in the table scores more goals than {HOME}: 2.41 a match (41 in 17 matches)."


def told(c: dict[str, Any], *more: story.Fact) -> dict[str, dict[str, list[dict[str, Any]]]]:
    return un.side_told(inp(home=HOME, away=AWAY, facts=(*story.form_facts(c), *more)))


def test_the_code_writes_the_two_sentences_in_the_sides_paragraph() -> None:
    got = told(content(home={"faced": FACED, "standout": ALONE}, away={"faced": {**FACED, "wins": 0, "draws": 1, "losses": 4}}))
    assert [x["text"] for x in got["home"]["es"]] == [FACED_ES, ALONE_ES] and [x["text"] for x in got["home"]["en"]] == [FACED_EN, ALONE_EN]
    assert [x["refs"] for x in got["home"]["es"]] == [["P:table_form.home.faced"], ["P:table_form.home.standout"]]
    assert all(x["by"] == un.BY_CODE for lang in ("es", "en") for x in got["home"][lang])
    assert [x["text"] for x in got["away"]["es"]] == [f"En sus últimos 5 partidos de este torneo, {AWAY} ha sumado 1 punto de 15 posibles ante "
                                                     "rivales que hoy son 4.º, 9.º, 13.º, 17.º y 20.º de la tabla."]
    assert got["away"]["en"][0]["text"].startswith(f"In their last 5 matches of this competition, {AWAY} have taken 1 point of a possible 15")


def test_every_figure_has_its_words_and_none_says_what_it_does_to_the_match() -> None:
    assert set(un._STANDOUT_WORDS) == set(table_form.STANDOUT_ORDER)
    for (metric, end), (es, en) in un._STANDOUT_WORDS.items():
        said = un._standout({"team": HOME, "metric": metric, "end": end, "value": 3.0, "total": 30, "n": 10})
        assert said == (f"Ningún equipo de la tabla {es} {HOME}: 3,00 por partido (30 en 10 partidos).",
                        f"No side in the table {en} {HOME}: 3.00 a match (30 in 10 matches)."), (metric, end)
        assert ("más" in es) is (end == "most") and ("more" in en) is (end == "most")
        for lang, text in (("es", said[0]), ("en", said[1])):
            assert not un.FORBIDDEN[lang].search(un.fold(text)), text
    assert "tiros a puerta" in un._STANDOUT_WORDS[("sot_for", "most")][0] and "córners" in un._STANDOUT_WORDS[("corners", "most")][0]
    assert un._standout({"team": HOME, "metric": "cards", "end": "most", "value": 3.0, "total": 30, "n": 10}) is None
    assert un._standout({"team": HOME, "metric": "corners", "end": "most", "value": "3", "total": 30, "n": 10}) is None
    assert un._faced({"team": HOME, "n": 5, "ranks": [1, 2, 3, 4], "points": 3}) is None and un._faced({"team": "", **FACED}) is None
    for text in (FACED_ES, FACED_EN):
        assert not any(w in text.lower() for w in ("fácil", "difícil", "easy", "hard", "tough", "exigente")), "the places, never a reading"


def test_the_rivals_faced_are_one_more_and_take_the_place_of_no_sentence_there_was() -> None:
    before = un.side_told(inp(home=HOME, away=AWAY, facts=the_facts(everything())))
    assert [len(before[s]["es"]) for s in ("home", "away")] == [3, 2] and un.SIDE_CAP == 3
    faced, alone = story.form_facts(content(home={"faced": FACED, "standout": ALONE}))
    with_faced = un.side_told(inp(home=HOME, away=AWAY, facts=(*the_facts(everything()), faced)))
    assert [x["text"] for x in with_faced["home"]["es"]] == [FACED_ES, *(x["text"] for x in before["home"]["es"])], "first, and one more"
    assert with_faced["away"] == before["away"]
    both = un.side_told(inp(home=HOME, away=AWAY, facts=(*the_facts(everything()), faced, alone)))
    texts = [x["text"] for x in both["home"]["es"]]
    assert texts[:2] == [FACED_ES, ALONE_ES] and len(texts) == 4, "the figure is one of the three: after the next match and the line-ups"
    assert [x["text"] for x in before["home"]["es"] if x["text"] not in texts] == [before["home"]["es"][0]["text"]], "the record gives way"
    only = un.side_told(inp(home=HOME, away=AWAY, facts=(*the_facts(everything()), alone)))
    assert len(only["home"]["es"]) == 3 and ALONE_ES in [x["text"] for x in only["home"]["es"]]
    lead = un.calendar_told(inp(home=HOME, away=AWAY, facts=(*the_facts(everything()), faced, alone)))
    assert not any("tabla" in x["text"] for x in lead["es"]), "a chronicle with no paragraph for each side is not told them"


def test_a_chronicle_gets_them_after_the_models_own_and_read_back_it_stands() -> None:
    faced, alone = story.form_facts({"fixture": {"home": {"name": "Manchester United"}, "away": {"name": "Liverpool"}},
                                     "table_form": {"home": {"faced": FACED, "standout": ALONE}}})
    given = inp(facts=(*FACTS, faced, alone))
    verdict = un.validate(un.NarrativeOut.model_validate(good()), given)
    plain = un.validate(un.NarrativeOut.model_validate(good()), inp())
    assert verdict.ok and verdict.content is not None and plain.content is not None, verdict.problems
    for lang in ("es", "en"):
        home, was = ({sec["key"]: sec["sentences"] for sec in v[lang]}["home"] for v in (verdict.content, plain.content))
        assert home[:len(was)] == was and [x["by"] for x in home[len(was):]] == [un.BY_CODE] * 2
        assert [x["refs"] for x in home[len(was):]] == [["P:table_form.home.faced"], ["P:table_form.home.standout"]]
    assert un.rechecked(verdict.content, given)[0] == "stands"
    assert un.rechecked(plain.content, given)[0] == "rechecked", "a chronicle of before is the same one with the two sentences"
