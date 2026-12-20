"""Standalone script to initialize pgvector extension and database tables."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db.session import init_db


def main() -> None:
    """Create pgvector extension and all ORM tables."""
    init_db()
    print("Database initialized successfully (pgvector + tables created).")


if __name__ == "__main__":
    main()
