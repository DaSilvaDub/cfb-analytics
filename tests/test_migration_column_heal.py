"""A store whose version 17 was applied by a different branch must still heal.

Two branches once both claimed migration 17. The runner tracks versions by
number, so a store that recorded the other branch's 17 skipped master's
``games_kickoff_tbd`` and every schedule upsert then failed on the missing
column.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

from cfb_analytics import db


def _columns(conn: sqlite3.Connection, table: str) -> set[str]:
    return {str(row[1]) for row in conn.execute(f"PRAGMA table_info({table})")}


def test_migrate_restores_column_lost_to_a_version_clash(tmp_path: Path) -> None:
    conn = db._connect(tmp_path / "cfb.sqlite3")
    try:
        db.migrate(conn)
        # Simulate the clash: version 17 is recorded, but the column never landed.
        conn.execute("ALTER TABLE games DROP COLUMN kickoff_tbd")
        conn.commit()
        assert "kickoff_tbd" not in _columns(conn, "games")

        assert db.migrate(conn) == []  # nothing pending, yet it heals
        assert "kickoff_tbd" in _columns(conn, "games")
    finally:
        conn.close()


def test_heal_is_a_noop_when_the_column_exists(tmp_path: Path) -> None:
    conn = db._connect(tmp_path / "cfb.sqlite3")
    try:
        db.migrate(conn)
        before = _columns(conn, "games")
        db.migrate(conn)
        assert _columns(conn, "games") == before
    finally:
        conn.close()
