"""tests for schema indexes and migrating an existing database"""

import sqlite3

from database import db

EXPECTED_INDEXES = {
    "idx_frames_job_created",
    "idx_jobs_status_created",
    "idx_jobs_created",
    "idx_jobs_machine",
    "idx_incidents_job",
}


def _tables_only_schema():
    return "\n".join(
        line
        for line in db.SCHEMA_PATH.read_text().splitlines()
        if not line.strip().startswith("CREATE INDEX")
    )


def test_init_db_adds_indexes_to_existing_database(tmp_path, monkeypatch):
    path = tmp_path / "existing.db"
    conn = sqlite3.connect(str(path))
    conn.executescript(_tables_only_schema())
    conn.execute(
        "INSERT INTO machines (name, machine_type) VALUES ('Old Cam', 'camera')"
    )
    conn.execute(
        "INSERT INTO jobs (machine_id, job_name, status) VALUES (1, 'Old Job', 'completed')"
    )
    conn.execute("INSERT INTO frames (job_id, status) VALUES (1, 'normal')")
    conn.commit()
    conn.close()

    monkeypatch.setattr(db, "DB_PATH", path)
    db.init_db()
    db.init_db()

    conn = sqlite3.connect(str(path))
    indexes = {
        row[0]
        for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'index'"
        ).fetchall()
    }
    assert EXPECTED_INDEXES <= indexes
    assert conn.execute("SELECT COUNT(*) FROM jobs").fetchone()[0] == 1
    assert conn.execute("SELECT COUNT(*) FROM frames").fetchone()[0] == 1
    conn.close()
