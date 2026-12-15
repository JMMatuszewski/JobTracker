import logging
from collections.abc import Generator

from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from backend.core.config import get_settings
from backend.utils.names import normalized_name

logger = logging.getLogger(__name__)

settings = get_settings()

settings.database_path.parent.mkdir(
    parents=True,
    exist_ok=True,
)

engine = create_engine(
    settings.database_url,
    connect_args={
        "check_same_thread": False,
        "timeout": 5.0,
    },
    pool_pre_ping=True,
    echo=False,
    hide_parameters=True,
)


@event.listens_for(engine, "connect")
def configure_sqlite(dbapi_connection, connection_record) -> None:
    # SQLite NOCASE handles ASCII only.
    dbapi_connection.create_function(
        "fold_name", 1, lambda text: normalized_name(text).casefold(), deterministic=True
    )
    cursor = dbapi_connection.cursor()

    try:
        cursor.execute("PRAGMA foreign_keys = ON")
    finally:
        cursor.close()


SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    expire_on_commit=False,
)


def get_db() -> Generator[Session]:
    session = SessionLocal()

    try:
        yield session

    except Exception:
        session.rollback()
        raise

    finally:
        session.close()
