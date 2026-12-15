import os
import subprocess
import sys


def test_migration_and_lifespan(tmp_path):
    env = {
        **os.environ,
        "DATABASE_URL": f"sqlite+aiosqlite:///{tmp_path}/test.db",
        "JWT_SECRET_KEY": "migration-test-secret-123456789012345",
    }
    for _ in range(2):
        result = subprocess.run(
            [sys.executable, "-m", "alembic", "upgrade", "head"],
            env=env,
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0, result.stderr
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            'from fastapi.testclient import TestClient; from main import app\nwith TestClient(app) as c: assert c.get("/").status_code == 200',
        ],
        env=env,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr


def test_legacy_copy(tmp_path):
    import sqlite3

    from scripts.migrate_legacy import migrate

    source, target = tmp_path / "old.db", tmp_path / "new.db"
    with sqlite3.connect(source) as db:
        db.executescript(
            "CREATE TABLE user(id INTEGER,login TEXT,hashed_password TEXT);"
            "CREATE TABLE wallet(id INTEGER,name TEXT,balance NUMERIC,user_id INTEGER);"
            "INSERT INTO user VALUES(1,'alice','hash');"
            "INSERT INTO wallet VALUES(1,'cash',12.34,1);"
        )
    migrate(source, target)
    with sqlite3.connect(target) as db:
        assert db.execute("SELECT balance FROM wallet").fetchone()[0] == 1234
    with sqlite3.connect(source) as db:
        assert db.execute("SELECT balance FROM wallet").fetchone()[0] == 12.34


def test_backup(tmp_path):
    import sqlite3

    import pytest

    from scripts.backup import backup

    source, target = tmp_path / "source.db", tmp_path / "backup.db"
    with sqlite3.connect(source) as db:
        db.execute("CREATE TABLE example(value TEXT)")
        db.execute("INSERT INTO example VALUES ('saved')")
    backup(source, target)
    with sqlite3.connect(target) as db:
        assert db.execute("SELECT value FROM example").fetchone()[0] == "saved"
    with pytest.raises(ValueError):
        backup(source, target)
