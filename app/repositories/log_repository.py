"""
Repository layer for affordability audit log persistence.

Responsibility: all database read/write operations for AffordabilityLog.
No business logic lives here — only data access.
"""

import logging

from sqlalchemy.orm import Session

from app.models.affordability_log import AffordabilityLog

logger = logging.getLogger(__name__)


class LogRepository:
    """Handles all DB operations for the affordability_logs table."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def create(self, request_payload: dict, response_payload: dict) -> AffordabilityLog:
        """
        Persist a new affordability calculation audit record.

        Args:
            request_payload:   Serialised AffordabilityRequest fields.
            response_payload:  Serialised AffordabilityResponse fields.

        Returns:
            The newly created AffordabilityLog ORM instance (unflushed).
            The caller's session (get_db) commits on request completion.
        """
        entry = AffordabilityLog(
            request_payload=request_payload,
            response_payload=response_payload,
        )
        self._db.add(entry)
        logger.debug("Queued affordability log entry for commit.")
        return entry
