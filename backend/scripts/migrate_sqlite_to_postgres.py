"""Non-destructive migration script to copy data from local SQLite (intervyou.db) to PostgreSQL.

Usage (from backend/ directory):
    python scripts/migrate_sqlite_to_postgres.py --target-url "postgresql://..."
or set TARGET_DATABASE_URL / DATABASE_URL in environment.
"""
import argparse
import os
import sys

# Ensure backend/ is on sys.path
BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from app.database import Base
import app.models  # noqa: F401 - register all SQLAlchemy models


TABLE_ORDER = [
    "users",
    "resumes",
    "interviews",
    "interview_questions",
    "answers",
    "evaluations",
    "quizzes",
    "quiz_questions",
    "quiz_attempts",
    "progress",
]


def normalize_pg_url(url: str) -> str:
    if url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql://", 1)
    return url


def migrate(source_url: str, target_url: str) -> None:
    target_url = normalize_pg_url(target_url)
    if not target_url.startswith("postgresql"):
        raise ValueError("Target URL must be a PostgreSQL connection string.")

    src_engine = create_engine(source_url, connect_args={"check_same_thread": False})
    dst_engine = create_engine(target_url, pool_pre_ping=True)

    # Create tables if they do not exist (never drops existing tables)
    Base.metadata.create_all(bind=dst_engine)

    SrcSession = sessionmaker(bind=src_engine)
    DstSession = sessionmaker(bind=dst_engine)

    with SrcSession() as src_db, DstSession() as dst_db:
        for table_name in TABLE_ORDER:
            table = Base.metadata.tables.get(table_name)
            if table is None:
                continue

            existing_count = dst_db.execute(
                text(f'SELECT COUNT(*) FROM "{table_name}"')
            ).scalar()
            if existing_count and existing_count > 0:
                print(f"[SKIP] {table_name}: target already has {existing_count} rows.")
                continue

            rows = src_db.execute(table.select()).mappings().all()
            if not rows:
                print(f"[EMPTY] {table_name}: 0 rows in SQLite.")
                continue

            dst_db.execute(table.insert(), [dict(r) for r in rows])
            dst_db.commit()
            print(f"[OK] {table_name}: migrated {len(rows)} rows.")

            # Reset PostgreSQL sequence for 'id' column if present
            if "id" in table.c:
                dst_db.execute(
                    text(
                        f"SELECT setval(pg_get_serial_sequence('{table_name}', 'id'), "
                        f"COALESCE((SELECT MAX(id) FROM \"{table_name}\"), 1), true)"
                    )
                )
                dst_db.commit()

    print("Migration completed successfully.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Migrate IntervYou SQLite DB to PostgreSQL")
    parser.add_argument(
        "--source-url",
        default=f"sqlite:///{os.path.join(BACKEND_DIR, 'intervyou.db')}",
        help="Source SQLite database URL",
    )
    parser.add_argument(
        "--target-url",
        default=os.getenv("TARGET_DATABASE_URL") or os.getenv("DATABASE_URL"),
        help="Target PostgreSQL database URL",
    )
    args = parser.parse_args()

    if not args.target_url:
        print("Error: Provide --target-url or set DATABASE_URL / TARGET_DATABASE_URL.", file=sys.stderr)
        sys.exit(1)

    migrate(args.source_url, args.target_url)
