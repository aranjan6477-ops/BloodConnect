"""Database layer: SQLite for local development, PostgreSQL for persistent deployment."""
import os
from datetime import datetime
from pathlib import Path

from sqlalchemy import Boolean, Integer, String, create_engine, inspect, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

BASE_DIR = Path(__file__).resolve().parent


def _database_url():
    raw = os.environ.get("DATABASE_URL", "").strip()
    if raw:
        if raw.startswith("postgres://"):
            raw = raw.replace("postgres://", "postgresql+psycopg://", 1)
        elif raw.startswith("postgresql://") and "+psycopg" not in raw:
            raw = raw.replace("postgresql://", "postgresql+psycopg://", 1)
        return raw
    if os.environ.get("VERCEL"):
        # Temporary fallback so a first deployment can render. Data in /tmp is not durable.
        return "sqlite:////tmp/bloodconnect-demo.db"
    instance = BASE_DIR / "instance"
    instance.mkdir(parents=True, exist_ok=True)
    return f"sqlite:///{instance / 'bloodconnect.db'}"


DATABASE_URL = _database_url()
_engine_options = {"pool_pre_ping": True}
if DATABASE_URL.startswith("sqlite:"):
    _engine_options["connect_args"] = {"check_same_thread": False, "timeout": 20}
engine = create_engine(DATABASE_URL, **_engine_options)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


class Donor(Base):
    __tablename__ = "donors"

    donor_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    full_name: Mapped[str] = mapped_column(String(60), nullable=False)
    age: Mapped[int] = mapped_column(Integer, nullable=False)
    gender: Mapped[str] = mapped_column(String(12), nullable=False)
    blood_group: Mapped[str] = mapped_column(String(3), nullable=False, index=True)
    mobile: Mapped[str] = mapped_column(String(10), nullable=False, unique=True)
    email: Mapped[str] = mapped_column(String(100), nullable=False, default="")
    city: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    state: Mapped[str] = mapped_column(String(50), nullable=False)
    address: Mapped[str] = mapped_column(String(150), nullable=False, default="")
    last_donation_date: Mapped[str] = mapped_column(String(10), nullable=False, default="")
    availability: Mapped[str] = mapped_column(String(12), nullable=False, default="Available", index=True)
    created_at: Mapped[str] = mapped_column(String(19), nullable=False, default=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    public_listing: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=text("false"))


def initialize_database():
    Base.metadata.create_all(engine)
    # create_all does not add columns to a pre-existing table; migrate older project DBs safely.
    columns = {item["name"] for item in inspect(engine).get_columns("donors")}
    if "public_listing" not in columns:
        default = "0" if DATABASE_URL.startswith("sqlite:") else "FALSE"
        with engine.begin() as connection:
            connection.execute(text(f"ALTER TABLE donors ADD COLUMN public_listing BOOLEAN NOT NULL DEFAULT {default}"))


def get_session():
    return SessionLocal()


def is_persistent_database_configured():
    return bool(os.environ.get("DATABASE_URL", "").strip())


def get_statistics(session):
    total = session.query(Donor).count()
    available = session.query(Donor).filter_by(availability="Available").count()
    by_group = session.query(Donor.blood_group, Donor.donor_id).all()
    grouped = {}
    for group, _donor_id in by_group:
        grouped[group] = grouped.get(group, 0) + 1
    by_city_rows = session.query(Donor.city, Donor.donor_id).all()
    cities = {}
    for city, _donor_id in by_city_rows:
        cities[city] = cities.get(city, 0) + 1
    return {
        "total": total,
        "available": available,
        "unavailable": total - available,
        "public": session.query(Donor).filter_by(public_listing=True, availability="Available").count(),
        "by_group": sorted(grouped.items(), key=lambda item: (-item[1], item[0])),
        "by_city": sorted(cities.items(), key=lambda item: (-item[1], item[0].lower())),
    }
