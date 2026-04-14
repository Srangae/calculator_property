"""
SQLAlchemy ORM model for persisting affordability calculation audit logs.
"""

from datetime import datetime

from sqlalchemy import DateTime, Integer, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class AffordabilityLog(Base):
    """
    Stores every affordability calculation request/response pair for
    audit, analytics, and model improvement purposes.
    """

    __tablename__ = "affordability_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)

    # Raw request payload — stored as JSONB for flexible querying
    request_payload: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        comment="Original AffordabilityRequest fields",
    )

    # Computed response payload
    response_payload: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        comment="AffordabilityResponse fields",
    )

    # Timezone-aware server timestamp set by the database
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    def __repr__(self) -> str:
        return f"<AffordabilityLog id={self.id} created_at={self.created_at}>"
