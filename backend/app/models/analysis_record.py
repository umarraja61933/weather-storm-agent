
from datetime import datetime, timezone

from sqlalchemy import (
    Integer,
    String,
    DateTime,
    JSON,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database.database import Base


class AnalysisRecord(Base):
    __tablename__ = "analysis_history"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        index=True,
    )

    city: Mapped[str] = mapped_column(
        String(100),
        index=True,
    )

    country: Mapped[str] = mapped_column(
        String(100),
        default="Unknown",
    )

    analysis_hours: Mapped[int] = mapped_column(
        Integer,
    )

    risk_level: Mapped[str] = mapped_column(
        String(30),
    )

    risk_score: Mapped[int] = mapped_column(
        Integer,
    )

    analysis_data: Mapped[dict] = mapped_column(
        JSON,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )
