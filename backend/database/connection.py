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
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)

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

    # Safe non-destructive schema migration for existing databases
    migration_statements = [
        "ALTER TABLE patients ADD COLUMN pin_hash VARCHAR(255)",
        "ALTER TABLE patients ADD COLUMN blood_group VARCHAR(10) DEFAULT 'O+'",
        "ALTER TABLE patients ADD COLUMN chronic_conditions TEXT DEFAULT 'None reported'",
        "ALTER TABLE patients ADD COLUMN current_medications TEXT DEFAULT 'None reported'",
        "ALTER TABLE patients ADD COLUMN allergies TEXT DEFAULT 'No known allergies'",
        "ALTER TABLE lab_reports ADD COLUMN lab_name VARCHAR(120) DEFAULT 'Diagnostic Laboratory'",
        "ALTER TABLE lab_reports ADD COLUMN report_type VARCHAR(80) DEFAULT 'Blood Test'",
        "ALTER TABLE doctors ADD COLUMN email_address VARCHAR(255)",
        "ALTER TABLE doctors ADD COLUMN password_hash VARCHAR(255)",
        "ALTER TABLE clinical_recommendations ADD COLUMN urgency_level VARCHAR(20) DEFAULT 'Medium'",
        "ALTER TABLE clinical_recommendations ADD COLUMN rec_type VARCHAR(40) DEFAULT 'Follow-up Test'",
        "ALTER TABLE clinical_recommendations ADD COLUMN notify_immediately BOOLEAN DEFAULT TRUE NOT NULL",
        "ALTER TABLE patients ADD COLUMN failed_pin_attempts INTEGER DEFAULT 0 NOT NULL",
        "ALTER TABLE patients ADD COLUMN pin_locked_until TIMESTAMP WITH TIME ZONE",
        "ALTER TABLE otp_verifications ADD COLUMN email VARCHAR(255)",
        "ALTER TABLE otp_verifications ADD COLUMN purpose VARCHAR(20) DEFAULT 'signup' NOT NULL",
        "ALTER TABLE otp_verifications ADD COLUMN attempts INTEGER DEFAULT 0 NOT NULL",
        "ALTER TABLE otp_verifications ADD COLUMN last_sent_at TIMESTAMP WITH TIME ZONE",
        "ALTER TABLE doctors ADD COLUMN verification_status VARCHAR(20) DEFAULT 'approved' NOT NULL",
        "ALTER TABLE doctors ADD COLUMN verified_at TIMESTAMP WITH TIME ZONE",
        "ALTER TABLE doctors ADD COLUMN verified_by VARCHAR(255)",
        "ALTER TABLE doctors ADD COLUMN rejection_reason TEXT",
    ]
    for stmt in migration_statements:
        try:
            with engine.connect() as conn:
                conn.execute(text(stmt))
                conn.commit()
        except Exception:
            pass

    # Auto-seed MedicalReference ranges on fresh databases (e.g. new Supabase PostgreSQL)
    try:
        from .models import MedicalReference
        db = SessionLocal()
        try:
            if db.query(MedicalReference).count() == 0:
                from .seed_references import PAKISTAN_LAB_MEDICAL_REFERENCES
                for item in PAKISTAN_LAB_MEDICAL_REFERENCES:
                    db.add(MedicalReference(**item))
                db.commit()
        finally:
            db.close()
    except Exception:
        pass
