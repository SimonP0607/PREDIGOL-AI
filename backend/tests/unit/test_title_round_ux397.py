"""UX-397: the header of a match calls the winner of a tie with the code ``title`` its champion («Campeón: Once Caldas»). So the code may only
be a last round's: a semi-final that carried it would crown who has only reached the final."""

from __future__ import annotations

from fbi.competitions import round_words as rw


def titles() -> dict[str, rw.Words]:
    """Every tie whose words carry the code of the title, by where the file names it."""
    file = rw.words_file()
    said = {f"ties.{name}": words for name, words in file.ties.items()}
    said |= {f"{league}.{key}": file.words(league, key) for league, c in file.competitions.items() for key in c.rounds}
    said |= {f"finals.{league}": prize.words() for league, prize in file.finals.items()}
    return {where: words for where, words in said.items() if words.decides == "title"}


def test_only_a_last_round_decides_the_title() -> None:
    found = titles()
    assert len(found) >= 5, "the finals of the Copa Colombia, the MLS, the A-League and the Primera B at least"
    assert [where for where, words in found.items() if not words.last] == []


def test_the_code_of_the_title_goes_with_the_final() -> None:
    assert {words.said for words in titles().values()} == {("final",)}
