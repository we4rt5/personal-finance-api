import argparse
import os
import sqlite3
import subprocess
import sys
from decimal import Decimal
from pathlib import Path


def migrate(source: Path, target: Path):
    if not source.is_file() or target.exists():
        raise ValueError("Source must exist and target must not exist")
    original = sqlite3.connect(f"file:{source.resolve()}?mode=ro", uri=True)
    original.row_factory = sqlite3.Row
    tables = {
        row[0]
        for row in original.execute("SELECT name FROM sqlite_master WHERE type='table'")
    }
    if "operation" in tables:
        raise ValueError(
            "Database already contains history; use a dedicated version migration"
        )
    users = [dict(row) for row in original.execute("SELECT * FROM user")]
    wallets = [dict(row) for row in original.execute("SELECT * FROM wallet")]
    if any(not user.get("hashed_password") for user in users):
        raise ValueError(
            "Legacy users have no password hashes: set passwords before migration"
        )
    ids = {user["id"] for user in users}
    for wallet in wallets:
        if wallet.get("user_id") not in ids:
            raise ValueError("Wallet owner is missing")
        amount = Decimal(str(wallet["balance"])) * 100
        if not amount.is_finite() or amount < 0 or amount != amount.to_integral_value():
            raise ValueError("Legacy balance is invalid or has fractional cents")
        wallet["balance"] = int(amount)
    original.close()
    env = {**os.environ, "DATABASE_URL": f"sqlite+aiosqlite:///{target.resolve()}"}
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"], env=env, check=True
    )
    try:
        with sqlite3.connect(target) as db:
            db.executemany(
                "INSERT INTO user(id, login, hashed_password, token_version) VALUES(?,?,?,0)",
                [(u["id"], u["login"], u["hashed_password"]) for u in users],
            )
            db.executemany(
                "INSERT INTO wallet(id,name,balance,user_id) VALUES(?,?,?,?)",
                [(w["id"], w["name"], w["balance"], w["user_id"]) for w in wallets],
            )
    except Exception:
        target.unlink(missing_ok=True)
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("target", type=Path)
    args = parser.parse_args()
    migrate(args.source, args.target)
