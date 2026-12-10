"""The demo's local database loads a copy of web/auth/schema.sql. This test fails when the copy drifts."""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_demo_migration_is_a_copy_of_the_auth_schema():
    schema = (ROOT / "web/auth/schema.sql").read_text(encoding="utf-8")
    migration = (ROOT / "demo/supabase/migrations/20260101000000_auth.sql").read_text(encoding="utf-8")

    assert migration == schema
