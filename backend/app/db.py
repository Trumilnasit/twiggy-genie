from collections.abc import Iterator

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings


class Base(DeclarativeBase):
    pass


_url = get_settings().database_url
# SQLite connections are per-thread by default; FastAPI uses a thread pool.
_connect_args = {"check_same_thread": False} if _url.startswith("sqlite") else {}

# Postgres: pre-ping replaces connections dropped while Neon was scaled to zero.
_pool_args = {} if _url.startswith("sqlite") else {"pool_pre_ping": True, "pool_size": 5, "max_overflow": 5}
engine = create_engine(_url, connect_args=_connect_args, **_pool_args)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_session() -> Iterator[Session]:
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


# Columns added after the first release. Per table: name, SQL type, NOT NULL default for existing rows (None = nullable).
_ADDED_COLUMNS = {
    "users": (
        ("name", "VARCHAR(80)", "''"),
        ("address_line", "VARCHAR(200)", "''"),
        ("onboarded", "BOOLEAN", "TRUE"),  # existing users must not be sent through onboarding
    ),
    "order_items": (("veg_type", "VARCHAR(16)", None),),
    "tokens": (("created_at", "TIMESTAMP", None),),
    "conversations": (("seen_dishes", "JSON", None), ("profile_snapshot", "JSON", None),
                      ("title", "VARCHAR(80)", "''"), ("updated_at", "TIMESTAMP", None)),
}


def ensure_schema(bind=None) -> None:
    """Add missing columns to existing tables (create_all never alters tables)."""
    bind = bind or engine
    tables = set(inspect(bind).get_table_names())
    for table, columns in _ADDED_COLUMNS.items():
        if table not in tables:
            continue
        existing = {c["name"] for c in inspect(bind).get_columns(table)}
        with bind.begin() as conn:
            for name, sql_type, default in columns:
                if name not in existing:
                    constraint = f" NOT NULL DEFAULT {default}" if default else ""
                    conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {name} {sql_type}{constraint}"))
