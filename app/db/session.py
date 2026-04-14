"""
Database session factory and dependency injection helper.

Exposes:
    engine          — SQLAlchemy async-compatible engine
    SessionLocal    — session factory
    get_db()        — FastAPI dependency that yields a scoped session
"""

import logging

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings

logger = logging.getLogger(__name__)

engine = create_engine(
    settings.database_url,
    pool_pre_ping=True,       # validates connections before use
    pool_size=10,
    max_overflow=20,
    echo=settings.db_echo,    # logs SQL when DEBUG=true
)

SessionLocal: sessionmaker[Session] = sessionmaker(
    bind=engine,
    autocommit=False,
    autoflush=False,
)


def get_db():
    """
    FastAPI dependency — yields a database session and ensures it is
    closed after each request, even if an exception occurs.
    """
    db: Session = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
