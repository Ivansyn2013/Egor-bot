import logging
import os
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from loguru import logger
from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import sessionmaker

from .subscribers import Base, Subscriber, UserRequest

__all__ = [
    "Base",
    "Subscriber",
    "UserRequest",
    "engine",
    "Session",
    "get_session",
    "get_engine",
    "init_db",
]

_engine = None
_Session = None


def _build_db_url() -> str:
    """Resolve DB URL from env. Prefer SQLITE_TEST_URL for isolated pytest runs."""
    sqlite_url = os.getenv("SQLITE_TEST_URL")
    if sqlite_url:
        return sqlite_url

    # Prefer project .env, fall back to .env_test for local tooling
    load_dotenv(dotenv_path=".env")
    load_dotenv(dotenv_path=".env_test", override=False)

    username = os.getenv("MYSQL_USER")
    password = os.getenv("MYSQL_PASSWORD")
    host = os.getenv("DB_HOST", "localhost")
    port = os.getenv("DB_PORT", "3306")
    database_name = os.getenv("MYSQL_DATABASE")
    return f"mysql+mysqlconnector://{username}:{password}@{host}:{port}/{database_name}"


def get_engine():
    """Lazy engine factory — import of models must not require a live DB."""
    global _engine, _Session
    if _engine is None:
        db_url = _build_db_url()
        logger.debug(f"Строка подключения для алхимии: {db_url}")
        connect_args = {"check_same_thread": False} if db_url.startswith("sqlite") else {}
        _engine = create_engine(db_url, echo=os.getenv("SQL_ECHO", "").lower() == "true", connect_args=connect_args)
        _Session = sessionmaker(bind=_engine)
    return _engine


def init_db(create_missing: bool = True):
    """Ensure required tables exist. Safe to call repeatedly."""
    eng = get_engine()
    if not create_missing:
        return eng
    try:
        inspector = inspect(eng)
        table_names = inspector.get_table_names()
        required = (Subscriber.__tablename__, UserRequest.__tablename__)
        if any(name not in table_names for name in required):
            logging.debug("Tables not found in database and try to create")
            Base.metadata.create_all(eng)
    except Exception as exc:
        # Do not crash import-time callers; connection errors surface on first use
        logger.warning(f"init_db skipped/failed: {exc}")
        raise
    return eng


class _EngineProxy:
    """Module-level `engine` compatible with `from models import engine`."""

    def __getattr__(self, item):
        return getattr(get_engine(), item)

    def __repr__(self):
        return repr(get_engine())


class _SessionFactoryProxy:
    def __call__(self, *args, **kwargs):
        get_engine()
        return _Session(*args, **kwargs)

    def __getattr__(self, item):
        get_engine()
        return getattr(_Session, item)


engine = _EngineProxy()
Session = _SessionFactoryProxy()


@asynccontextmanager
async def get_session():
    get_engine()
    session = _Session()

    try:
        yield session
        session.commit()
    except Exception as e:
        logger.error(f"Ошибка сессии: {e}")
        session.rollback()
        yield session
    finally:
        session.close()
