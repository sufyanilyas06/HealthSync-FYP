"""
HealthSync Database Connection Manager
Provides SQLAlchemy engine, session maker, and DB lifecycle utilities.
Defaults to local SQLite for offline dev fallback (Risk R05), seamlessly switching to Supabase PostgreSQL when DATABASE_URL is configured.
"""

import os
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

# Database URL configuration
# Format for Supabase/PostgreSQL: postgresql://postgres:[password]@db.[ref].supabase.co:5432/postgres
_default_sqlite_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "healthsync.db")).replace("\\", "/")
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{_default_sqlite_path}")

# SQLite needs connect_args={"check_same_thread": False}
if DATABASE_URL.startswith("sqlite"):
    engine = create_engine(
        DATABASE_URL,
        connect_args={"check_same_thread": False}
    )
else:
    engine = create_engine(
        DATABASE_URL,
        pool_pre_ping=True,
        pool_size=10,
        max_overflow=20
    )

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    """FastAPI dependency for yielding database session with automatic cleanup."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    """Initializes tables in the connected database according to models and runs safe column migrations."""
    from sqlalchemy import text
    from .models import Base
    Base.metadata.create_all(bind=engine)

    # Safe non-destructive schema migration for existing SQLite databases
    migration_statements = [
        "ALTER TABLE patients ADD COLUMN pin_hash VARCHAR(255)",
        "ALTER TABLE patients ADD COLUMN blood_group VARCHAR(10) DEFAULT 'O+'",
        "ALTER TABLE patients ADD COLUMN chronic_conditions TEXT DEFAULT 'None reported'",
        "ALTER TABLE patients ADD COLUMN current_medications TEXT DEFAULT 'None reported'",
        "ALTER TABLE patients ADD COLUMN allergies TEXT DEFAULT 'No known allergies'",
        "ALTER TABLE lab_reports ADD COLUMN lab_name VARCHAR(120) DEFAULT 'Diagnostic Laboratory'",
        "ALTER TABLE lab_reports ADD COLUMN report_type VARCHAR(80) DEFAULT 'Blood Test'",
    ]
    with engine.connect() as conn:
        for stmt in migration_statements:
            try:
                conn.execute(text(stmt))
                conn.commit()
            except Exception:
                pass
