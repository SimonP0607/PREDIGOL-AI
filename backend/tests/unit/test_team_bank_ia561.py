"""IA-561 (the owner's fifth axis, step 5): the bank of a team - what is known of who can play for a team across its matches. Pure: the
walk the bank shows and the measure counts, what is carried to a match and what is not, the history of a player, what should be asked
again, the rights a fact keeps of its source, and that nothing on the way to a reader reads any of it. No database."""

from __future__ import annotations

import ast
from datetime import UTC, datetime, timedelta
from pathlib import Path

from scripts import ia_team_bank

import fbi
from fbi.ai import collectors, source_policy, team_bank
from fbi.ai.team_bank import Match, Read, Word

T0 = datetime(2026, 12, 1, 20, tzinfo=UTC)
D = timedelta(days=1)
SQUAD = range(100, 125)
STRIKER, KEEPER, WINGER, BACK, YOUTH = 101, 102, 103, 104, 124


def listed(*absent: int) -> frozenset[int]:
    """An official list of the team: everybody of the squad but the ones named."""
    return frozenset(set(SQUAD) - set(absent))


def word(n: int, fixture: int, player: int, state: team_bank.State = "out", *, kind: str = "injury", origin: str = "web",
         source: str = "elespectador.com", name: str | None = None) -> Word:
    return Word(n, fixture, player, name or f"Jugador {player}", kind, state, origin, source if origin == "web" else "", T0 - D + timedelta(minutes=n))


def last(matches: list[Match], words: dict[int, list[Word]]) -> team_bank.Step:
    return list(team_bank.walk(matches, words))[-1]


def lines(matches: list[Match], words: dict[int, list[Word]]) -> dict[tuple[int, str], team_bank.Entry]:
    return {(e.player, e.validity): e for e in team_bank.entries(last(matches, words))}


# ── what the words of one match say ────────────────────────────────────────────────────────────────────────────────

def test_one_match_says_one_thing_of_a_player_with_every_source_that_said_it() -> None:
    got = team_bank.said([word(1, 7, STRIKER, source="b.com"), word(2, 7, STRIKER, source="a.com"), word(3, 7, STRIKER, origin="provider"),
                          word(4, 7, STRIKER, "doubtful", kind="doubtful", source="c.com"), word(5, 7, KEEPER, "doubtful", kind="doubtful"),
                          word(6, 7, KEEPER, "available", source="d.com", name="Portero Uno")])
    striker, keeper = got[STRIKER], got[KEEPER]
    assert (striker.state, striker.sources, striker.by_provider, striker.evidence) == ("out", ("a.com", "b.com"), True, (1, 2, 3))
    assert striker.kinds == ("injury",), "the kinds of the words that say it, not of the ones that say another thing"
    assert (keeper.state, keeper.sources, keeper.name) == ("available", ("d.com",), "Portero Uno"), "with no «out», a return is over a doubt"
    assert team_bank.ORDER == ("out", "available", "doubtful")


# ── the walk ──────────────────────────────────────────────────────────────────────────────────────────────────────────────

def test_an_absence_is_carried_until_an_official_list_names_the_player() -> None:
    matches = [Match(1, T0, "Beta", listed(STRIKER)), Match(2, T0 + 3 * D, "Gama", listed(STRIKER)), Match(3, T0 + 7 * D, "Delta", listed()),
               Match(4, T0 + 10 * D, "Épsilon", None, True)]
    steps = list(team_bank.walk(matches, {1: [word(1, 1, STRIKER)]}))
    assert [sorted(s.carried) for s in steps] == [[], [STRIKER], [STRIKER], []], "match 3 named him: nothing is carried to match 4"
    second, third = steps[1].carried[STRIKER], steps[2].carried[STRIKER]
    assert (second.missed, second.checked_at, second.told_at, second.fixture_id) == (0, T0, T0, 1), "checked against the list of its own match"
    assert (third.missed, third.checked_at, third.since) == (1, T0 + 3 * D, T0), "one more match missed, and the last list it was set against"
    assert steps[1].carried is not steps[2].carried and second.missed == 0, "each step is a copy: the walk does not move what it gave"


def test_an_absence_the_list_of_its_own_match_denies_never_enters() -> None:
    matches = [Match(1, T0, "Beta", listed()), Match(2, T0 + 3 * D, "Gama", None, True)]
    assert last(matches, {1: [word(1, 1, STRIKER)]}).carried == {}


def test_without_an_official_list_the_word_is_carried_unchecked() -> None:
    matches = [Match(1, T0, "Beta", None), Match(2, T0 + 3 * D, "Gama", None), Match(3, T0 + 6 * D, "Delta", None, True)]
    absence = last(matches, {1: [word(1, 1, STRIKER)]}).carried[STRIKER]
    assert (absence.missed, absence.checked_at) == (0, None), "nobody knows whether he was named: no match is counted as missed"


def test_a_newer_word_that_he_is_available_ends_it_and_a_doubt_does_not() -> None:
    matches = [Match(1, T0, "Beta", listed(STRIKER, KEEPER)), Match(2, T0 + 3 * D, "Gama", listed(STRIKER, KEEPER)),
               Match(3, T0 + 6 * D, "Delta", None, True)]
    words = {1: [word(1, 1, STRIKER), word(2, 1, KEEPER)], 2: [word(3, 2, STRIKER, "available"), word(4, 2, KEEPER, "doubtful", kind="doubtful")]}
    carried = last(matches, words).carried
    assert sorted(carried) == [KEEPER], "he was said to be back - though the list did not name him, the absence that was told is over"
    assert carried[KEEPER].missed == 1, "a doubt says nothing new: the list of that match is one more he missed"


def test_said_again_it_starts_counting_again_and_keeps_since_when() -> None:
    matches = [Match(1, T0, "Beta", listed(STRIKER)), Match(2, T0 + 3 * D, "Gama", listed(STRIKER)), Match(3, T0 + 6 * D, "Delta", None, True)]
    absence = last(matches, {1: [word(1, 1, STRIKER)], 2: [word(2, 2, STRIKER, source="marca.com")]}).carried[STRIKER]
    assert (absence.since, absence.told_at, absence.fixture_id, absence.missed) == (T0, T0 + 3 * D, 2, 0)
    assert absence.said.sources == ("marca.com",), "the last word is the one of the last match"


# ── what is carried to a match ────────────────────────────────────────────────────────────────────────────────────────────

def test_the_lines_of_a_match_say_what_each_thing_is() -> None:
    matches = [Match(1, T0, "Beta", listed(STRIKER, KEEPER, WINGER, BACK)), Match(2, T0 + 3 * D, "Gama", None, True)]
    words = {1: [word(1, 1, STRIKER), word(2, 1, KEEPER), word(3, 1, WINGER, kind="suspension"), word(4, 1, BACK)],
             2: [word(5, 2, STRIKER, source="marca.com"), word(6, 2, BACK, "available"), word(7, 2, YOUTH, "doubtful", kind="doubtful")]}
    got = lines(matches, words)
    assert sorted(got) == sorted([(STRIKER, "current"), (YOUTH, "current"), (BACK, "current"), (KEEPER, "carried"), (WINGER, "expired"),
                                  (BACK, "superseded")])
    again = got[(STRIKER, "current")]
    assert (again.state, again.reason, again.since, again.told_at, again.fixture_id) == ("out", "said_for_this_match", T0, T0 + 3 * D, 2)
    assert again.sources == ("marca.com",), "one line: the word of this match, and since when he has been out"
    carried = got[(KEEPER, "carried")]
    assert (carried.state, carried.reason, carried.told_at, carried.fixture_id, carried.checked_at) == ("out", "nothing_new_since", T0, 1, T0)
    assert got[(WINGER, "expired")].reason == "suspension_of_another_match", "a suspension is of its match: never carried"
    assert (got[(BACK, "current")].state, got[(BACK, "superseded")].reason) == ("available", "newer_word")
    assert got[(YOUTH, "current")].since is None, "a doubt has no «since»"
    order = [(e.player, e.validity) for e in team_bank.entries(last(matches, words))]
    assert order[:3] == [(STRIKER, "current"), (BACK, "current"), (YOUTH, "current")] and order[3:] == [(KEEPER, "carried"), (BACK, "superseded"),
                                                                                                    (WINGER, "expired")]


def test_an_absence_is_not_carried_past_sixty_days() -> None:
    matches = [Match(1, T0, "Beta", listed(STRIKER)), Match(2, T0 + 60 * D, "Gama", None, True)]
    assert lines(matches, {1: [word(1, 1, STRIKER)]})[(STRIKER, "carried")].reason == "nothing_new_since"
    late = [matches[0], Match(2, T0 + 60 * D + timedelta(hours=1), "Gama", None, True)]
    assert lines(late, {1: [word(1, 1, STRIKER)]})[(STRIKER, "expired")].reason == "too_old"
    assert (team_bank.CARRY.days, team_bank.HISTORY.days) == (60, 60), "as far as the measure reaches, and no further"


def test_who_usually_plays_is_told_by_the_lists_before_the_first_word() -> None:
    before = [Match(n, T0 - (5 - n) * 3 * D, f"R{n}", listed(YOUTH) if n < 4 else listed(YOUTH, STRIKER)) for n in range(1, 5)]
    matches = [*before, Match(5, T0, "Beta", listed(STRIKER, YOUTH, WINGER)), Match(6, T0 + 3 * D, "Gama", None, True)]
    got = lines(matches, {5: [word(1, 5, STRIKER), word(2, 5, YOUTH), word(3, 5, WINGER)], 6: [word(4, 6, BACK)]})
    assert got[(STRIKER, "carried")].regular == "usual", "in three of the four lists before the word"
    assert got[(YOUTH, "carried")].regular == "never" and got[(WINGER, "carried")].regular == "usual"
    assert got[(BACK, "current")].regular == "usual", "a word of this match is read against every list before it"
    assert [team_bank.regular(x) for x in ((1, 1), (0, 0), (2, 0), (4, 1), (4, 2), (3, 3))] == ["unknown", "unknown", "never", "sometimes", "usual",
                                                                                              "usual"]


def test_the_history_of_a_player_is_what_was_said_and_what_each_list_did() -> None:
    matches = [Match(1, T0, "Beta", listed(STRIKER)), Match(2, T0 + 3 * D, "Gama", listed(STRIKER)), Match(3, T0 + 6 * D, "Delta", listed()),
               Match(4, T0 + 9 * D, "Épsilon", None, True)]
    words = {1: [word(1, 1, STRIKER), word(2, 1, STRIKER, origin="provider")], 4: [word(3, 4, STRIKER, "doubtful", kind="doubtful")]}
    got = team_bank.history(matches, words)
    assert [(c.fixture_id, c.what, c.sources) for c in got[STRIKER]] == [
        (1, "told_out", 2), (1, "not_listed", 0), (2, "not_listed", 0), (3, "listed", 0), (4, "told_doubtful", 1)]
    assert sorted(got) == [STRIKER], "only of the players somebody spoke of"


# ── the measure ───────────────────────────────────────────────────────────────────────────────────────────────────────────────

def test_the_measure_counts_each_carried_absence_once_by_what_the_match_said() -> None:
    matches = [Match(1, T0, "Beta", listed(STRIKER, KEEPER, WINGER, BACK, YOUTH)), Match(2, T0 + 3 * D, "Gama", listed(STRIKER, KEEPER, 110))]
    words = {1: [word(1, 1, STRIKER), word(2, 1, KEEPER), word(3, 1, WINGER, kind="suspension"), word(4, 1, BACK), word(5, 1, YOUTH)],
             2: [word(6, 2, STRIKER), word(7, 2, BACK, "available"), word(8, 2, YOUTH, "doubtful", kind="doubtful"), word(9, 2, 110), word(10, 2, 111)]}
    tally: team_bank.Tally = {}
    team_bank.judge(matches, words, since=T0, into=tally)
    assert tally == {
        ("carried_and_said_again", "out"): [1, 1],  # the striker
        ("carried_nothing_new", "all"): [1, 1], ("carried_by_lists_missed", "0"): [1, 1], ("carried_by_regular", "unknown"): [1, 1],  # the keeper
        ("carried_by_age", "30 days or less"): [1, 1],
        ("suspension_of_another_match", "all"): [1, 0],  # the winger played
        ("carried_and_newer_word", "available"): [1, 0], ("carried_and_newer_word", "doubtful"): [1, 0],  # the back and the youth played
        ("new_at_this_match", "out"): [2, 1],  # 110 was out, 111 was named
    }, "match 1 is not judged (not after `since`), and nobody is counted twice"
    everything: team_bank.Tally = {}
    team_bank.judge(matches, words, since=T0 - D, into=everything)
    assert everything[("new_at_this_match", "out")] == [7, 6], "with match 1 inside: its five words, all true"


# ── reading: the bank of a team from what was read ────────────────────────────────────────────────────────────────────────────

def read_of(matches: list[Match], words: dict[int, list[Word]], *, at: datetime) -> Read:
    return Read(at, {7: tuple(matches)}, {7: {f: tuple(ws) for f, ws in words.items()}}, {})


def test_the_bank_of_a_team_is_for_its_next_match_and_without_one_as_of_the_moment() -> None:
    played = [Match(1, T0, "Beta", listed(STRIKER)), Match(2, T0 + 3 * D, "Gama", listed(STRIKER))]
    ahead = Match(3, T0 + 6 * D, "Delta", None, True)
    words = {1: [word(1, 1, STRIKER)], 3: [word(2, 3, KEEPER)]}
    got = team_bank.sheet(read_of([*played, ahead, Match(4, T0 + 9 * D, "Épsilon", None, True)], words, at=T0 + 4 * D), 7)
    assert got.match == ahead and got.last_list_at == T0 + 3 * D
    assert [(e.player, e.validity, e.missed) for e in got.lines] == [(KEEPER, "current", 0), (STRIKER, "carried", 1)]
    assert [c.what for c in got.history[STRIKER]] == ["told_out", "not_listed", "not_listed"]
    # a match already played, by its id: what the bank said for it before its kick-off - its own list is not read
    second = team_bank.sheet(read_of([*played, ahead], words, at=T0 + 4 * D), 7, fixture_id=2)
    assert second.match == played[1] and [(e.player, e.validity, e.missed) for e in second.lines] == [(STRIKER, "carried", 0)]
    assert second.last_list_at == T0
    # nothing ahead: what it carries now
    idle = team_bank.sheet(read_of(played, words, at=T0 + 4 * D), 7)
    assert idle.match is None and [(e.player, e.validity, e.missed, e.told_at) for e in idle.lines] == [(STRIKER, "carried", 1, T0)]
    stale = team_bank.sheet(read_of(played, words, at=T0 + 61 * D), 7)
    assert [(e.validity, e.reason) for e in stale.lines] == [("expired", "too_old")]
    assert team_bank.sheet(read_of(played, words, at=T0 + 4 * D), 99).lines == (), "a team nobody read anything of"


def test_what_should_be_asked_again_is_the_carried_absence_of_someone_who_was_being_named() -> None:
    before = [Match(n, T0 - (4 - n) * 3 * D, f"R{n}", listed(YOUTH)) for n in range(1, 4)]
    matches = [*before, Match(4, T0, "Beta", listed(STRIKER, YOUTH, WINGER, KEEPER)), Match(5, T0 + 3 * D, "Gama", None, True)]
    words = {4: [word(1, 4, STRIKER), word(2, 4, YOUTH), word(3, 4, WINGER, kind="suspension"), word(4, 4, KEEPER)], 5: [word(5, 5, KEEPER)]}
    got = team_bank.due(read_of(matches, words, at=T0 + D), [{"id": 5, "home_team_id": 7, "away_team_id": 8}])
    assert [(fixture, team, e.player) for fixture, team, e in got] == [(5, 7, STRIKER)], (
        "not the one nobody was naming, not the suspension, not the one the match itself has spoken of, and nothing of a team nobody read")


def test_the_day_an_absence_began_is_never_made_up() -> None:
    """The owner's line: an absence whose first word is at the edge of the sixty days that are read began «at least» then."""
    at = T0 + 59 * D

    def line(since: datetime) -> str:
        return ia_team_bank.line_text(team_bank.Entry(STRIKER, "Delantero Uno", "out", ("injury",), "carried", "nothing_new_since", since,
                                                      T0 + 50 * D, 1, ("a.com",), False, 2, T0 + 55 * D, "usual", (1,)), at=at)

    assert "de baja al menos desde el 1-dic" in line(T0) and "de baja desde el 11-dic" in line(T0 + 10 * D)
    assert "Delantero Uno [101] · baja (lesión) · 1 fuente (a.com) · dicho para el partido del 20-ene" in line(T0)
    assert "convocatorias perdidas desde la noticia: 2 (última comprobada: 25-ene) · suele estar convocado" in line(T0)


# ── the rights of a source, as a fact keeps them ──────────────────────────────────────────────────────────────────────────

def test_a_fact_keeps_what_may_be_done_with_its_source() -> None:
    authority = {"lesiones": {"level": "informa"}, "contexto": {"level": "confirma"}}
    signed = source_policy.Standing("www.club.example", "club.example", source_policy.AUTHORISED, "S1", True, authority=authority,
                                    registry_version="dir-2+exc-1")
    assert source_policy.rights(signed, "injury") == {"state": "verificada_autorizada", "signed": True, "store": "facts", "publish": "summary",
                                                      "authority": "informa", "registry": "dir-2+exc-1"}
    assert source_policy.rights(signed, "coach")["authority"] == "confirma", "the authority is for the type of claim"
    pending = source_policy.Standing("m.example", "m.example", "verificada_pendiente_derechos", "S2", registry_version="v")
    assert (source_policy.rights(pending)["store"], source_policy.rights(pending)["publish"]) == ("link", "link")
    nobody = source_policy.Standing("blog.example", None, source_policy.UNKNOWN, registry_version="v")
    assert source_policy.rights(nobody, "injury") == {"state": "desconocida", "signed": False, "store": "none", "publish": "none",
                                                      "authority": "desconocida", "registry": "v"}
    unsigned = source_policy.Standing("u.example", "u.example", source_policy.AUTHORISED, "S3", False, registry_version="v")
    assert source_policy.rights(unsigned)["publish"] == "link", "authorised by the directory and not signed by the owner: as pending"
    assert collectors._rights(None, "https://blog.example/x", "injury") == {}, "the registry could not be read: nobody said, nothing is kept"


def test_each_word_of_the_web_keeps_which_outlet_told_which_fact() -> None:
    """IA-569: ``sources`` is who told it, in alphabetical order; a chronicle cites ONE fact and names the outlet of that fact."""
    a, b = Match(1, T0 - 3 * D, "Rival"), Match(2, T0, "Otro")
    words = {1: [word(12, 1, 7, source="marca.com"), word(11, 1, 7, origin="provider"), word(13, 1, 7, source="as.com")]}
    (line,) = team_bank.entries(last([a, b], words))
    assert line.validity == "carried" and line.sources == ("as.com", "marca.com") and line.by_provider
    assert line.evidence == (11, 12, 13) and line.web == ((12, "marca.com"), (13, "as.com")), "in the order they were read, the provider's apart"
    (own,) = team_bank.entries(last([a], words))
    assert own.validity == "current" and own.web == line.web
    (alone,) = team_bank.entries(last([a, b], {1: [word(11, 1, 7, origin="provider")]}))
    assert alone.web == () and alone.evidence == (11,) and alone.by_provider, "only the provider told it: there is no outlet to name"


# ── in shadow ─────────────────────────────────────────────────────────────────────────────────────────────────────────────────

def test_what_a_reader_may_be_told_of_the_bank() -> None:
    """``unheard``: carried, still out, a player the team was naming, from a match already played; the ones it named most first."""
    matches = [Match(n, T0 + n * D, f"Rival {n}", frozenset({STRIKER, WINGER, *range(900, 917)}) if n < 3 else None) for n in range(1, 4)]
    matches += [Match(4, T0 + 4 * D, "Rival 4", None), Match(5, T0 + 6 * D, "Rival 5", None, ahead=True)]
    words = {4: (word(1, 4, STRIKER), word(2, 4, WINGER, kind="suspension"), word(3, 4, 77)), 5: ()}
    got = Read(T0 + 5 * D, {7: tuple(matches)}, {7: words}, {})
    assert [(e.player, e.regular) for e in team_bank.unheard(got, 7, 5, at=T0 + 5 * D)] == [(STRIKER, "usual")], (
        "neither the suspended one nor the one the team never named")
    assert team_bank.unheard(got, 7, 5, at=T0 + 4 * D) == [], "the match of the last word has not been played: «fue baja» is not true yet"
    again = Read(got.at, got.matches, {7: {**words, 5: (word(4, 5, STRIKER, state="doubtful", kind="doubtful"),)}}, {})
    assert team_bank.unheard(again, 7, 5, at=got.at) == [], "somebody has spoken of him for this match: that is the match's own news"


def test_nothing_of_the_code_that_serves_decides_or_writes_reads_the_bank() -> None:
    """The bank is read by its own command line and, each with the owner's yes to its sample of 26-dic-2026, by the readers' chronicle
    (IA-569, only while ``FBI_NARRATIVE_NEWS`` is on) and by the news of the match (IA-572, only while ``FBI_NEWS_CARRIED`` is): no
    packet, no decision, no pick. Whoever makes one of them read it changes this list, with what was measured for it and the owner's yes."""
    root = Path(fbi.__file__).resolve().parent
    readers = set()
    for path in root.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            names = ([a.name for a in node.names] if isinstance(node, ast.Import) else
                     [f"{node.module or ''}.{a.name}" for a in node.names] if isinstance(node, ast.ImportFrom) else [])
            if any("team_bank" in n.split(".") for n in names):  # absolute or relative, the module or a name of it
                readers.add(path.relative_to(root).as_posix())
    assert readers == {"narrative/job.py", "api/services/news.py"}, f"read by {sorted(readers)}"
    assert team_bank.VERSION == "team-bank-v1"
    job = ast.parse((root / "narrative" / "job.py").read_text(encoding="utf-8"))
    functions = {f.name: f for f in ast.walk(job) if isinstance(f, ast.FunctionDef)}
    uses = [n for n in ast.walk(job) if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == "team_bank"]
    inside = {id(n) for n in ast.walk(functions["context_news"])}
    assert len(uses) == 2 and all(id(n) in inside for n in uses), "read in one place: what the code tells of the carried absences"
    calls = [n for n in ast.walk(job) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "context_news"]
    switched = [n for n in ast.walk(functions["build_input"]) if isinstance(n, ast.If) and "news_mode()" in ast.unparse(n.test)]
    assert len(calls) == 1 and len(switched) == 1 and any(n is calls[0] for n in ast.walk(switched[0])), "and only with the switch on"


def test_the_bank_reads_only_what_v1_wrote_about_who_plays_and_never_after_the_moment() -> None:
    words = " ".join(team_bank.WORDS_SQL.split())
    assert "e.subject_type IS NULL" in words and "NOT (e.attributes ? 'news_type')" in words
    assert "e.retrieved_at <= %(at)s AND e.retrieved_at <= f.kickoff_at" in words
    assert "l.fetched_at <= %(at)s" in " ".join(team_bank.LISTS_SQL.split())
    news = " ".join(team_bank.NEWS_SQL.split())
    assert "e.subject_type IS NULL" in news and "e.retrieved_at <= %(at)s" in news and "e.attributes ? 'news_type'" in news
    assert "e.subject_type IS NULL" in " ".join(team_bank.PROVENANCE_SQL.split())
