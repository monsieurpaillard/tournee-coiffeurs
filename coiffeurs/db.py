"""Moteur et sessions SQLAlchemy."""
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from coiffeurs import config


class Base(DeclarativeBase):
    pass


_engine = None
_Session = None


def configure(engine=None):
    """Branche l'appli sur un moteur (celui des tests, ou celui de DATABASE_URL)."""
    global _engine, _Session
    _engine = engine or create_engine(config.database_url(), pool_pre_ping=True)
    _Session = sessionmaker(bind=_engine, expire_on_commit=False)
    return _engine


def get_engine():
    if _engine is None:
        configure()
    return _engine


def get_session():
    if _Session is None:
        configure()
    s = _Session()
    try:
        yield s
    finally:
        s.close()
