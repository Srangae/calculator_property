"""
Shared SQLAlchemy declarative base.

All ORM models must inherit from this single Base so they all register
under the same MetaData object. Alembic's env.py imports this module
(along with every model file) to detect schema changes for autogenerate.
"""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass
