import uuid
import enum
from decimal import Decimal

from sqlalchemy import ForeignKey, Numeric, Integer, Text, Enum as SAEnum, String, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class RiskLevel(str, enum.Enum):
    low = "low"
    medium = "medium"
    high = "high"


class JobSummary(Base):
    __tablename__ = "job_summaries"

    id: Mapped[uuid.UUID] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    job_id: Mapped[uuid.UUID] = mapped_column(String(36), ForeignKey("jobs.id", ondelete="CASCADE"), unique=True, nullable=False)

    total_spend_inr: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0"))
    total_spend_usd: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0"))
    top_merchants: Mapped[list[dict]] = mapped_column(JSON, default=list)
    anomaly_count: Mapped[int] = mapped_column(Integer, default=0)
    narrative: Mapped[str] = mapped_column(Text, nullable=False)
    risk_level: Mapped[RiskLevel] = mapped_column(SAEnum(RiskLevel), nullable=False)

    job: Mapped["Job"] = relationship("Job", back_populates="summary")
