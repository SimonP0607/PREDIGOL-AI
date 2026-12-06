"""Migration 0193 (SEG-008, H-BD-01 and H-BD-03): the maintenance switch counts only for the owner, the security trail is append-only
for the application. Here the shape of the migration: its chain, a bounded lock wait, no table rewritten and no row written, the guards
rewritten from their own definition and counted, a downgrade that undoes it. What it does to the roles is proved against the
database in ``tests/integration/test_db_roles.py``."""

from __future__ import annotations

import importlib.util
import re
from pathlib import Path
from types import ModuleType

ROOT = Path(__file__).resolve().parents[2]
MIGRATION = ROOT / "migrations" / "versions" / "0193_maintenance_switch_owner_only.py"


def load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("migration_0193", MIGRATION)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Recorder:
    def __init__(self) -> None:
        self.statements: list[str] = []

    def execute(self, sql: str) -> None:
        self.statements.append(sql)


def render(direction: str) -> list[str]:
    module = load()
    recorder = Recorder()
    vars(module)["op"] = recorder
    getattr(module, direction)()
    return recorder.statements


def test_revision_chains_on_0192() -> None:
    m = load()
    assert (m.revision, m.down_revision) == ("0193", "0192")


def test_functions_and_one_trigger_with_a_bounded_lock_and_nothing_rewritten() -> None:
    up = render("upgrade")
    assert up[0] == "SET LOCAL lock_timeout = '10s'"
    body = " ".join(up[1:])
    assert "CREATE FUNCTION public.maintenance_switch_on(setting text, rel oid)" in body
    assert body.count("CREATE TRIGGER") == 1 and "ON auth.audit_events" in body
    assert not re.search(r"ALTER TABLE|DROP TABLE|TRUNCATE|INSERT INTO|DISABLE TRIGGER", body)
    # the only DELETE statements are the bodies of the two lifecycle functions, run when the API calls them
    assert body.count("DELETE FROM") == 2 and body.count("customer.lifecycle_snapshots") == 2


def test_the_switch_counts_for_the_owners_session_or_a_function_of_the_owner_called_directly() -> None:
    helper = load().HELPER
    assert "pg_has_role(session_user, c.relowner, 'USAGE')" in helper
    assert "pg_has_role(current_user, c.relowner, 'USAGE') AND pg_trigger_depth() = 1" in helper
    assert "SECURITY DEFINER" not in helper, "the helper must see the caller's roles"
    assert "SET search_path = pg_catalog, pg_temp" in helper


def test_the_guards_are_rewritten_from_their_definition_and_counted() -> None:
    m = load()
    up = " ".join(render("upgrade"))
    assert "pg_get_functiondef(fn)" in up and f"IF n <> {m.GUARDS} THEN" in up
    old = "coalesce(current_setting('fbi.ai_maintenance', true), '') = 'on'"
    assert re.sub(m.OLD, r"public.maintenance_switch_on(\1, TG_RELID)", old) == \
        "public.maintenance_switch_on('fbi.ai_maintenance', TG_RELID)"
    assert re.sub(m.NEW, r"coalesce(current_setting(\1, true), '') = 'on'",
                  "public.maintenance_switch_on('fbi.ai_maintenance', TG_RELID)") == old


def test_the_lifecycle_functions_are_the_owners_and_nobody_elses() -> None:
    sql = load().LIFECYCLE
    assert sql.count("SECURITY DEFINER") == 2 and sql.count("SET search_path = pg_catalog, pg_temp") == 2
    assert "REVOKE ALL ON FUNCTION customer.forget_lifecycle(bigint) FROM PUBLIC" in sql
    assert "REVOKE ALL ON FUNCTION customer.purge_lifecycle(date) FROM PUBLIC" in sql
    assert "- 730" in sql, "the retention never deletes a day younger than 730 days"


def test_downgrade_undoes_it() -> None:
    down = " ".join(render("downgrade"))
    for dropped in ("DROP TRIGGER IF EXISTS audit_events_append_only ON auth.audit_events", "DROP FUNCTION IF EXISTS auth.audit_events_guard()",
                    "DROP FUNCTION IF EXISTS customer.purge_lifecycle(date)", "DROP FUNCTION IF EXISTS customer.forget_lifecycle(bigint)",
                    "DROP FUNCTION IF EXISTS public.maintenance_switch_on(text, oid)"):
        assert dropped in down
    assert down.index("coalesce(current_setting") < down.index("DROP FUNCTION IF EXISTS public.maintenance_switch_on")
