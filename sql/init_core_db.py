"""
TlachIA Unified Prototype - Initialize tlachia_core.db SQLite database.
"""
import sqlite3
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.db.core_store import init_core_db  # noqa: E402


def main() -> None:
    db_path = init_core_db()
    with sqlite3.connect(str(db_path)) as conn:
        tables = [
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
            ).fetchall()
        ]
    print(f"Initialized {db_path}")
    print("Tables:", ", ".join(tables))


if __name__ == "__main__":
    main()
