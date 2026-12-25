"""Which database dumps the server keeps (deploy/vps/bin/rotate-dumps.sh, called by backup.sh after every dump)."""

from __future__ import annotations

import subprocess
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "deploy" / "vps" / "bin" / "rotate-dumps.sh"


def _dumps(folder: Path, names: list[str]) -> None:
    for n in names:
        (folder / f"predigol-{n}.dump").write_bytes(b"x")
        (folder / f"predigol-{n}.json").write_text("{}")


def _rotate(folder: Path, daily: int = 3, weekly: int = 2, offsite: int = 0, unverified: int | None = None) -> set[str]:
    extra = [] if unverified is None else [str(unverified)]
    subprocess.run(["bash", str(SCRIPT), str(folder), str(daily), str(weekly), str(offsite), *extra], check=True,
                   capture_output=True, text=True)
    return {p.name.removeprefix("predigol-").removesuffix(".dump") for p in folder.glob("predigol-*.dump")}


def _copied(folder: Path, *names: str) -> None:
    for n in names:
        (folder / f"predigol-{n}.json").write_text('{"offsite": {"verified_at": "2026-10-20T05:00:00Z"}}')


def test_a_morning_of_deploys_keeps_the_previous_days(tmp_path: Path) -> None:
    """Regression (13 Oct 2026): the newest three dumps were kept, whatever their day - three deploys in one morning
    rotated out the 12 Oct dumps and the 13 Oct daily one; only the 11 Oct dump (a weekly one) survived."""
    _dumps(tmp_path, ["20261011T164349Z-pre-deploy-a", "20261012T042026Z", "20261012T110007Z-pre-deploy-b",
                      "20261013T041939Z", "20261013T065428Z-pre-deploy-c", "20261013T071704Z-pre-deploy-d",
                      "20261013T081932Z-pre-deploy-e"])
    kept = _rotate(tmp_path)
    assert {"20261013T081932Z-pre-deploy-e", "20261013T071704Z-pre-deploy-d",
            "20261013T065428Z-pre-deploy-c"} <= kept, "the newest three: each deploy's own"
    assert "20261012T110007Z-pre-deploy-b" in kept, "the newest of 12 Oct"
    assert "20261011T164349Z-pre-deploy-a" in kept, "the newest of 11 Oct (and of last week)"
    assert "20261012T042026Z" not in kept and "20261013T041939Z" not in kept
    assert not (tmp_path / "predigol-20261012T042026Z.json").exists(), "its description goes with it"


def test_an_ordinary_week_keeps_three_days_and_two_weeks(tmp_path: Path) -> None:
    _dumps(tmp_path, [f"202610{d:02d}T041939Z" for d in range(1, 16)])  # 12-15 Oct: ISO week 42; 5-11 Oct: week 41
    assert _rotate(tmp_path) == {"20261015T041939Z", "20261014T041939Z", "20261013T041939Z", "20261011T041939Z"}


def test_with_an_off_server_copy_an_unchecked_dump_is_kept(tmp_path: Path) -> None:
    _dumps(tmp_path, [f"202610{d:02d}T041939Z" for d in range(1, 8)])
    (tmp_path / "predigol-20261001T041939Z.json").write_text('{"offsite": {"verified_at": "2026-10-01T05:00:00Z"}}')
    kept = _rotate(tmp_path, offsite=1)
    assert "20261001T041939Z" not in kept and "20261002T041939Z" in kept, "only a checked copy lets it go"


def test_an_unchecked_dump_goes_once_a_newer_one_has_been_copied(tmp_path: Path) -> None:
    """The local copy of a night whose upload failed is kept only while it may be the only one: when a LATER dump reached the
    bucket, it is superseded and rotates out like any other (otherwise it would stay for ever)."""
    _dumps(tmp_path, [f"202610{d:02d}T041939Z" for d in range(1, 11)])
    _copied(tmp_path, "20261007T041939Z")
    kept = _rotate(tmp_path, offsite=1)
    assert kept == {"20261010T041939Z", "20261009T041939Z", "20261008T041939Z", "20261004T041939Z"}, (
        "the rules' own: the newest three and the newest of the last two weeks; nothing older is kept for being unchecked")


def test_an_unchecked_dump_is_kept_while_nothing_newer_was_copied(tmp_path: Path) -> None:
    _dumps(tmp_path, [f"202610{d:02d}T041939Z" for d in range(1, 11)])
    _copied(tmp_path, "20261002T041939Z")  # older than the ones in doubt
    kept = _rotate(tmp_path, offsite=1)
    assert {"20261003T041939Z", "20261005T041939Z", "20261006T041939Z", "20261007T041939Z"} <= kept
    assert "20261002T041939Z" not in kept, "its own copy is checked: it goes"


def test_the_dumps_in_doubt_are_capped_so_that_a_bucket_down_for_weeks_cannot_fill_the_disk(tmp_path: Path) -> None:
    _dumps(tmp_path, [f"202610{d:02d}T041939Z" for d in range(1, 15)])  # none ever copied
    kept = _rotate(tmp_path, offsite=1, unverified=3)
    # by the rules: 12, 13, 14 and the newest of the week before (11); in doubt, the newest three of the rest: 10, 9, 8
    assert kept == {f"202610{d:02d}T041939Z" for d in (14, 13, 12, 11, 10, 9, 8)}
    assert not (tmp_path / "predigol-20261007T041939Z.json").exists()


def test_without_an_off_server_copy_the_rules_alone_decide(tmp_path: Path) -> None:
    _dumps(tmp_path, [f"202610{d:02d}T041939Z" for d in range(1, 15)])
    assert _rotate(tmp_path, offsite=0, unverified=99) == {f"202610{d:02d}T041939Z" for d in (14, 13, 12, 11)}


def _rotate_protecting(folder: Path, protect: str, daily: int = 3, weekly: int = 2) -> tuple[set[str], str]:
    out = subprocess.run(["bash", str(SCRIPT), str(folder), str(daily), str(weekly), "0", "6", protect], check=True,
                         capture_output=True, text=True)
    return {p.name.removeprefix("predigol-").removesuffix(".dump") for p in folder.glob("predigol-*.dump")}, out.stdout


def test_the_dump_that_passed_its_restore_test_never_leaves_for_untested_ones(tmp_path: Path) -> None:
    """OPS-005 (11 Nov 2026): four deploys in a day - each untested pre-deploy dump pushed the chain's restore-tested
    dump off the disk. The proved one stays, whatever its rank."""
    _dumps(tmp_path, ["20261111T124958Z-auto-10d637d", "20261111T150110Z-auto-de1e29d", "20261111T152000Z-pre-deploy-a",
                      "20261111T163354Z-auto-fa598f6", "20261111T173919Z-pre-deploy-b", "20261111T180000Z-pre-deploy-c",
                      "20261111T190000Z-pre-deploy-d"])
    kept, said = _rotate_protecting(tmp_path, "predigol-20261111T150110Z-auto-de1e29d")
    assert "20261111T150110Z-auto-de1e29d" in kept, "the proved dump stays"
    assert "the last dump that passed its restore test" in said
    assert (tmp_path / "predigol-20261111T150110Z-auto-de1e29d.json").exists(), "with its description"
    assert {"20261111T190000Z-pre-deploy-d", "20261111T180000Z-pre-deploy-c", "20261111T173919Z-pre-deploy-b"} <= kept
    assert "20261111T124958Z-auto-10d637d" not in kept and "20261111T152000Z-pre-deploy-a" not in kept


def test_protecting_nothing_or_a_dump_that_is_gone_rotates_as_before(tmp_path: Path) -> None:
    names = ["20261011T164349Z-pre-deploy-a", "20261012T042026Z", "20261012T110007Z-pre-deploy-b", "20261013T041939Z",
             "20261013T065428Z-pre-deploy-c", "20261013T071704Z-pre-deploy-d", "20261013T081932Z-pre-deploy-e"]
    _dumps(tmp_path, names)
    plain = _rotate(tmp_path)
    for protect in ("", "predigol-20260101T000000Z-gone"):
        other = tmp_path / f"again{len(protect)}"
        other.mkdir()
        _dumps(other, names)
        kept, _ = _rotate_protecting(other, protect)
        assert kept == plain


def test_a_deploys_dump_that_was_never_meant_to_go_off_the_server_rotates_normally(tmp_path: Path) -> None:
    """SEG-005: backup.sh marks a deploy's dump `offsite.skipped`; the rotation must not keep it waiting for a copy that is
    not coming (six of them would hold 24 GB of disk)."""
    _dumps(tmp_path, [f"202610{d:02d}T061939Z-pre-deploy-x{d}" for d in range(1, 9)])
    for d in range(1, 9):
        (tmp_path / f"predigol-202610{d:02d}T061939Z-pre-deploy-x{d}.json").write_text(
            '{"offsite": {"skipped": "deploy dump", "at": "2026-10-01T06:20:00Z"}}'
        )
    kept = _rotate(tmp_path, offsite=1, unverified=6)
    assert kept == _rotate(tmp_path, offsite=0), "the same choice as with no off-server copy at all"
    assert "20261001T061939Z-pre-deploy-x1" not in kept


# OPS-036. Two dumps at most on the server, with the older ones in R2 (the owner, 25 Dec 2026): KEEP_DAILY 1 and KEEP_WEEKLY 1.


def _two_at_most(folder: Path, proved: str = "", testing: str = "") -> tuple[set[str], str]:
    out = subprocess.run(["bash", str(SCRIPT), str(folder), "1", "1", "1", "6", proved, testing], check=True, capture_output=True, text=True)
    return {p.name.removeprefix("predigol-").removesuffix(".dump") for p in folder.glob("predigol-*.dump")}, out.stdout


def _new(folder: Path, stamp: str) -> str:
    """A dump as backup.sh leaves it before the rotation: the timer's, copied off the server; a deploy's, marked as staying."""
    _dumps(folder, [stamp])
    if "-auto-" in stamp:
        (folder / f"predigol-{stamp}.json").write_text('{"offsite": {"skipped": "deploy dump"}}')
    else:
        _copied(folder, stamp)
    return stamp


def test_two_dumps_at_most_whatever_the_fortnight_brings(tmp_path: Path) -> None:
    """Every night a copy; from none to three deploys a day, each with its own dump and its test, and one test in five fails."""
    proved, tests = "", 0
    for day in range(7, 21):
        newest = _new(tmp_path, f"202612{day:02d}T041900Z")
        kept, _ = _two_at_most(tmp_path, proved and f"predigol-{proved}")
        assert kept == {newest} | ({proved} if proved else set()), f"the night of the {day}"
        for deploy in range(day % 4):
            newest = _new(tmp_path, f"202612{day:02d}T{9 + 4 * deploy:02d}0000Z-auto-{day}{deploy}")
            kept, _ = _two_at_most(tmp_path, proved and f"predigol-{proved}")
            assert kept == {newest} | ({proved} if proved else set()) and len(kept) <= 2, f"deploy {deploy} of the {day}"
            tests += 1
            proved = proved if tests % 5 == 0 else newest
    assert tests > 15 and proved in kept


def test_a_copy_that_ends_in_the_middle_of_a_test_leaves_that_dump_alone(tmp_path: Path) -> None:
    """The night's copy ended while a deploy's dump was being restored: with two at most it was neither the newest nor the proved one, its files went
    and the test died with no result (rehearsed with a real restore)."""
    proved, testing, night = "20261225T181729Z-auto-8891931", "20261226T030500Z-auto-abc1234", "20261226T041700Z"
    for name in (proved, testing, night):
        _new(tmp_path, name)
    kept, said = _two_at_most(tmp_path, f"predigol-{proved}", f"predigol-{testing}")
    assert kept == {proved, testing, night} and "its restore test is running" in said
    assert (tmp_path / f"predigol-{testing}.json").exists(), "the test reads its manifest at the end"
    kept, _ = _two_at_most(tmp_path, f"predigol-{testing}")
    assert kept == {testing, night}, "it passed: two again at the next copy"


def test_testing_nothing_or_a_dump_that_is_gone_changes_nothing(tmp_path: Path) -> None:
    for n, testing in enumerate(("", "predigol-20260101T000000Z-gone")):
        folder = tmp_path / str(n)
        folder.mkdir()
        for name in ("20261224T180118Z-auto-50977cd", "20261225T061844Z-auto-a81d872", "20261225T181729Z-auto-8891931", "20261226T041700Z"):
            _new(folder, name)
        assert _two_at_most(folder, "predigol-20261225T181729Z-auto-8891931", testing)[0] == {"20261225T181729Z-auto-8891931", "20261226T041700Z"}
