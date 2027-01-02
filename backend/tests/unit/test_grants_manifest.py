"""SEG-008 (H-BD-05): the table manifest at the end of ``deploy/vps/db/grants.sql`` - its lines are well formed, sorted and unique,
and the rules no line may break: the worker never reaches ``auth`` or ``customer``, never deletes the history of picks and
predictions (H-BD-02), and the API never deletes or rewrites the security trail nor an account (H-BD-03). Whether every relation of
the migrated database has its line, and whether the roles can do exactly what it says, is ``tests/integration/test_db_roles.py``."""

from __future__ import annotations

import re

from tests import db_manifest
from tests.db_manifest import GRANTS, Line

HISTORY = ("picks.picks", "picks.pick_results", "picks.pick_events", "picks.pick_line_value", "picks.pick_candidates",
           "picks.parlays", "picks.parlay_legs", "picks.daily_sets", "picks.daily_set_items", "picks.resettlements",
           "picks.settlement_latency", "models.predictions", "core.fixtures")


def manifest() -> dict[str, Line]:
    return db_manifest.by_relation()


def test_every_line_is_well_formed() -> None:
    entries = db_manifest.lines()
    assert len(entries) > 300
    for line in entries:
        assert re.fullmatch(r"[a-z_][a-z0-9_]*\.[a-z_][a-z0-9_]*", line.relation), line
        assert line.klass in db_manifest.CLASSES, line
        for letters in (line.worker, line.api):
            assert letters == "-" or (re.fullmatch(r"a?r?w?d?", letters) and letters), f"{line}: a, r, w, d in this order, or -"
            assert letters == "-" or "r" in letters, f"{line}: a role that writes a relation also reads it"


def test_the_lines_are_sorted_and_each_relation_has_one() -> None:
    """Sorted by name: a new line has one place, two sessions adding tables meet in the file only when their tables are neighbours."""
    names = [line.relation for line in db_manifest.lines()]
    assert len(names) == len(set(names)), "a relation is listed twice"
    assert names == sorted(names), "the manifest is sorted by name"


def test_the_classes_and_letters_are_the_ones_the_sql_block_accepts() -> None:
    text = GRANTS.read_text(encoding="utf-8")
    accepted = re.search(r"f\[2\] NOT IN \(([^)]*)\)", text)
    assert accepted is not None
    assert tuple(re.findall(r"'([a-z]+)'", accepted.group(1))) == db_manifest.CLASSES
    assert "ARRAY['a', 'r', 'w', 'd']" in text and "ARRAY['INSERT', 'SELECT', 'UPDATE', 'DELETE']" in text


def test_the_worker_never_reaches_the_accounts_nor_the_customers_data() -> None:
    for line in db_manifest.lines():
        schema = line.relation.split(".")[0]
        if schema == "auth":
            assert line.klass == "credencial", line
        if schema == "customer":
            assert line.klass == "cliente", line
        if line.klass in ("credencial", "cliente"):
            assert line.worker == "-", f"{line}: the worker of PrediGol Intelligence never reads auth nor customer"


def test_the_worker_never_deletes_the_history_of_picks_and_predictions() -> None:
    """H-BD-02: no code deletes them; a DELETE of core.fixtures would cascade into the predictions and the candidates."""
    lines = manifest()
    for relation in HISTORY:
        assert "d" not in lines[relation].worker, relation
        assert lines[relation].api == "r", relation


def test_the_api_never_deletes_an_account_nor_a_line_of_the_security_trail() -> None:
    """H-BD-03: the API inserts the trail and masks one column of it (a column grant after the manifest, and the trigger of 0193)."""
    lines = manifest()
    assert lines["auth.audit_events"].api == "ar"
    assert lines["auth.users"].api == "arw"
    assert lines["auth.roles"].api == "r"
    assert "GRANT UPDATE (email) ON auth.audit_events TO predigol_api;" in GRANTS.read_text(encoding="utf-8")
    block = GRANTS.read_text(encoding="utf-8").split("DO $manifest$", 1)[1]
    assert "DO $audit_trail$" in block, "the column grant comes after the manifest, which revokes every UPDATE of the table"


def test_the_api_deletes_a_readers_states_only_through_the_owners_function() -> None:
    assert manifest()["customer.lifecycle_snapshots"].api == "r"
    text = GRANTS.read_text(encoding="utf-8")
    assert "GRANT EXECUTE ON FUNCTION customer.forget_lifecycle(bigint) TO predigol_api;" in text


def test_what_only_the_messenger_writes_the_api_only_reads() -> None:
    """SEG-023: until the messenger had its own user (SEG-020) the API held all of it."""
    lines = manifest()
    assert {name: lines[name].api for name in ("raw.ingestion_runs", "customer.activity_daily", "customer.lifecycle_snapshots")} == {
        "raw.ingestion_runs": "r", "customer.activity_daily": "r", "customer.lifecycle_snapshots": "r"}
    assert "d" not in lines["customer.product_events"].api + lines["auth.account_tokens"].api, "what is past its retention, the messenger deletes"


def test_the_api_edits_nothing_of_a_favourite_but_the_bell_of_a_team() -> None:
    """SEG-019: a column grant, after the manifest, which takes every UPDATE of the table away."""
    assert manifest()["customer.favorites"].api == "ard"
    after = GRANTS.read_text(encoding="utf-8").split("$manifest$;", 1)[1]
    assert "FOREACH one IN ARRAY ARRAY['notify', 'notices'] LOOP" in after, "the bell of a team and, since UX-594, what it wants told of it"
    assert "EXECUTE format('GRANT UPDATE (%I) ON customer.favorites TO predigol_api', one);" in after


def test_a_new_schema_gives_the_worker_nothing_by_default() -> None:
    loop = GRANTS.read_text(encoding="utf-8").split("DO $grants$", 1)[1].split("$grants$;", 1)[0]
    assert re.search(r"ELSIF s = ANY \(ARRAY\[[^]]*\]\) THEN", loop), "the worker's data schemas are a list"
    assert "    ELSE\n" not in loop, "no branch grants the worker a schema it does not name"


def test_the_parser_refuses_a_line_it_cannot_read() -> None:
    bad = "-- manifest:begin\n    'core.fixtures futbol arw',\n-- manifest:end\n"
    try:
        db_manifest.lines(bad)
    except ValueError as exc:
        assert "four fields" in str(exc)
    else:
        raise AssertionError("a line of three fields was read")
