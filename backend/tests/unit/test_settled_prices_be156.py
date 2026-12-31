"""When the prices of a match are reduced to the last ones (BE-156): the one rule the clean-up and the reader share, and where it runs on the server."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta, timezone
from pathlib import Path

import pytest

from fbi.odds import settled_prices as sp
from tests.unit._vps_sandbox import Sandbox, tools_present


@pytest.mark.parametrize(("now", "first"), [
    (datetime(2027, 1, 1, 23, 59, tzinfo=UTC), date(2026, 11, 1)),  # the copy that is kept for a year is of this day: November waits for it
    (datetime(2027, 1, 2, tzinfo=UTC), date(2026, 12, 1)),
    (datetime(2027, 1, 31, 12, tzinfo=UTC), date(2026, 12, 1)),
    (datetime(2027, 2, 2, 5, 35, tzinfo=UTC), date(2027, 1, 1)),
    (datetime(2027, 3, 1, 5, 35, tzinfo=UTC), date(2027, 1, 1)),
])
def test_the_current_month_and_the_one_before_are_always_whole(now: datetime, first: date) -> None:
    assert sp.settled_before(now) == first


def test_whatever_looks_back_four_weeks_finds_every_price() -> None:
    day = datetime(2027, 1, 1, tzinfo=UTC)
    while day < datetime(2028, 3, 1, tzinfo=UTC):
        assert (day.date() - sp.settled_before(day)).days >= 29, day
        day += timedelta(hours=13)


def test_a_match_belongs_to_the_month_it_was_played_in_utc() -> None:
    now = datetime(2027, 2, 20, tzinfo=UTC)
    assert sp.is_settled(datetime(2026, 12, 31, 23, 59, tzinfo=UTC), now) and not sp.is_settled(datetime(2027, 1, 1, tzinfo=UTC), now)
    bogota = timezone(timedelta(hours=-5))
    assert not sp.is_settled(datetime(2026, 12, 31, 20, tzinfo=bogota), now), "one in the morning of 1 January, UTC"


def test_every_series_cites_by_the_whole_key_of_a_price() -> None:
    for series in sp.SERIES:
        for column in (*series.key, "captured_at"):
            assert column in series.cited, f"{series.name}: a cited price is told by its key and its moment"


@pytest.mark.parametrize(("copy", "month", "has_it"), [
    ("predigol-20270101T041657Z", date(2026, 11, 1), True), ("predigol-20270101T041657Z", date(2026, 12, 1), True),
    ("predigol-20261201T041657Z", date(2026, 11, 1), True), ("predigol-20261130T235959Z", date(2026, 11, 1), False),  # one more day of November was to come
    ("predigol-20270101T041657Z-auto-1a2b3c4", date(2026, 11, 1), False), ("", date(2026, 11, 1), False), ("predigol-", date(2026, 11, 1), False),
])
def test_a_month_is_in_a_copy_made_once_it_was_over(copy: str, month: date, has_it: bool) -> None:
    assert sp.in_the_copy(copy, month) is has_it


@pytest.mark.parametrize(("hour", "left"), [
    ((2, 49), 0), ((2, 50), 165), ((5, 30), 5), ((5, 35), 0), ((13, 0), 0),
])
def test_nothing_is_reduced_while_the_copies_of_the_day_are_made(hour: tuple[int, int], left: int) -> None:
    assert sp.copies_left(datetime(2027, 1, 2, *hour, tzinfo=UTC)) == timedelta(minutes=left)
    assert sp.copies_left(datetime(2027, 1, 2, *hour, tzinfo=UTC).astimezone(timezone(timedelta(hours=-5)))) == timedelta(minutes=left), "told in UTC wherever it is asked from"


# --- bin/maint.sh, run for real with a Docker and a Telegram that only take note --------------------------------------------------------------------------

NOTES = """#!/usr/bin/env bash
note() { printf '%s\\n' "$1" >> "@home@/notes"; }
said="$*"
case "@name@ $said" in
  docker*"scripts.db_maintenance "*) step="${said#*scripts.db_maintenance }"; note "$step"; [[ ! -e "@home@/fails-${step%% *}" ]] || exit 1 ;;
  curl*text=*) cat > /dev/null; note "he is told: ${said#*text=}" ;;
  curl*) url="$(cat)"; url="${url#*\\"}"; note "ping ${url%\\"}" ;;
esac
"""


@pytest.fixture()
def maintenance(tmp_path: Path) -> Sandbox:
    box = Sandbox(tmp_path)
    for name in ("docker", "curl"):
        (box.stubs / name).write_text(NOTES.replace("@home@", str(tmp_path)).replace("@name@", name))
        (box.stubs / name).chmod(0o755)
    box.set_env(PREDIGOL_DATA=str(box.data), PREDIGOL_ALERT_BOT_TOKEN="1:x", PREDIGOL_ALERT_CHAT_ID="1", HC_PING_MAINT="https://hc.test/maint")
    return box


def _night(box: Sandbox, *args: str) -> tuple[int, list[str]]:
    done = box.run("maint.sh", *args)
    return done.returncode, (box.root / "notes").read_text(encoding="utf-8").splitlines()


@pytest.mark.skipif(not tools_present(), reason="bash, jq, flock and sha256sum are needed")
class TestTheNight:
    def test_the_maintenance_says_that_it_is_done_before_the_prices_begin(self, maintenance: Sandbox) -> None:
        assert _night(maintenance) == (0, ["ping https://hc.test/maint/start", "all --confirm --backups /backups", "ping https://hc.test/maint",
                                           "prices --confirm --backups /backups --year-copy "])

    @pytest.mark.parametrize(("proof", "name"), [
        ('{"dump": "predigol-20270101T041657Z", "verified_at": "2027-01-01T04:48:08Z"}', "predigol-20270101T041657Z"),
        ('{"dump": "predigol-20270101T041657Z"}', ""), ("torn", ""),
    ])
    def test_it_says_which_copy_is_kept_for_a_year(self, maintenance: Sandbox, proof: str, name: str) -> None:
        maintenance.state.mkdir(parents=True, exist_ok=True)
        (maintenance.state / "offsite-monthly.json").write_text(proof)
        assert _night(maintenance)[1][-1] == f"prices --confirm --backups /backups --year-copy {name}", "only one that was checked there"

    def test_what_fails_there_is_not_the_maintenance(self, maintenance: Sandbox) -> None:
        (maintenance.root / "fails-prices").touch()
        code, notes = _night(maintenance)
        assert code != 0 and notes[2] == "ping https://hc.test/maint" and "ping https://hc.test/maint/fail" not in notes
        assert notes[4:] == ["he is told: No se pudieron vaciar las cuotas de los partidos ya jugados. No se perdió nada y mañana se intenta otra vez. Díselo a Seguridad."]

    def test_a_maintenance_that_failed_leaves_the_prices_for_another_night(self, maintenance: Sandbox) -> None:
        (maintenance.root / "fails-all").touch()
        code, notes = _night(maintenance)
        assert code != 0 and not [n for n in notes if n.startswith("prices")]
        assert notes[2:] == ["ping https://hc.test/maint/fail", "he is told: El mantenimiento de la noche falló. La página sigue igual. Díselo a Seguridad."], "once"

    def test_the_rehearsal_of_the_night_copies_no_month(self, maintenance: Sandbox) -> None:
        assert _night(maintenance, "--dry-run")[1][-2:] == ["all --backups /backups", "ping https://hc.test/maint"]
