from datetime import datetime

from sqlalchemy import (JSON, DateTime, ForeignKey, String, Text,
                        UniqueConstraint, func)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import (DeclarativeBase, Mapped, mapped_column,
                            relationship)

Document = JSON().with_variant(JSONB(), "postgresql")


class Base(DeclarativeBase):
    pass


def created():
    return mapped_column(DateTime(timezone=True), server_default=func.now())


class SavedStrategy(Base):
    __tablename__ = "strategies"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    description: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = created()
    versions: Mapped[list["StrategyVersion"]] = relationship(
        back_populates="strategy", order_by="StrategyVersion.number",
        cascade="all, delete-orphan")


class StrategyVersion(Base):
    """Never edited after saving, so old results stay explainable."""
    __tablename__ = "strategy_versions"
    __table_args__ = (UniqueConstraint("strategy_id", "number"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    strategy_id: Mapped[int] = mapped_column(ForeignKey("strategies.id"))
    number: Mapped[int]
    definition: Mapped[dict] = mapped_column(Document)
    created_at: Mapped[datetime] = created()
    strategy: Mapped[SavedStrategy] = relationship(back_populates="versions")
    runs: Mapped[list["BacktestRun"]] = relationship(
        cascade="all, delete-orphan"
    )


class BacktestRun(Base):
    __tablename__ = "backtest_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    version_id: Mapped[int] = mapped_column(
        ForeignKey("strategy_versions.id"), index=True)
    config: Mapped[dict] = mapped_column(Document)
    report: Mapped[dict] = mapped_column(Document)
    created_at: Mapped[datetime] = created()