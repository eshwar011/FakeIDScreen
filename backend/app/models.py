"""SQLAlchemy model for Screening History Records."""
from __future__ import annotations

from datetime import datetime, timezone
from sqlalchemy import Column, DateTime, Integer, JSON, String, Text

from app.database import Base


def utcnow():
    return datetime.now(timezone.utc)


class ScreeningRecord(Base):
    __tablename__ = "screenings"

    id = Column(String(36), primary_key=True, index=True)
    mode = Column(String(32), nullable=False, index=True)  # document | academic | image | face_match
    title = Column(String(255), nullable=False)
    secondary_title = Column(String(255), default="", nullable=False)
    file_size_bytes = Column(Integer, default=0, nullable=False)
    sha256_hash = Column(String(64), default="", nullable=False)
    mime_type = Column(String(120), default="", nullable=False)

    # Crystal-clear verdict: PASS | REVIEW | FAIL | INCOMPLETE
    verdict = Column(String(20), nullable=False, index=True)
    headline = Column(String(160), nullable=False)
    summary = Column(Text, nullable=False)
    trust_score = Column(Integer, nullable=False)  # 0..100 (higher = looks more genuine)
    checks_passed = Column(Integer, default=0, nullable=False)
    checks_total = Column(Integer, default=0, nullable=False)
    official_status = Column(String(120), default="Forensic Screening Only — Not Officially Verified", nullable=False)

    # Structured evidence lists
    checks = Column(JSON, default=list, nullable=False)         # [{name, status, reason}]
    extracted = Column(JSON, default=dict, nullable=False)      # key/value fields, subjects table, similarity metrics
    regions = Column(JSON, default=list, nullable=False)        # bounding boxes
    artifacts = Column(JSON, default=dict, nullable=False)      # {original, secondary, ela, noise, face1, face2}
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)
