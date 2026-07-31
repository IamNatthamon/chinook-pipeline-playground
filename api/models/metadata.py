from datetime import datetime

from sqlalchemy import Boolean, ForeignKey, Integer, String, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from models.base import Base

SCHEMA = "metadata"


class DatasetRegistry(Base):
    __tablename__ = "dataset_registry"
    __table_args__ = {"schema": SCHEMA}

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    source_type: Mapped[str] = mapped_column(String(50), nullable=False)
    resource: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str | None] = mapped_column(String(500))
    config: Mapped[dict | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())

    columns: Mapped[list["ColumnCatalog"]] = relationship(
        back_populates="dataset", cascade="all, delete-orphan"
    )
    snapshots: Mapped[list["SchemaSnapshot"]] = relationship(
        back_populates="dataset", cascade="all, delete-orphan"
    )


class ColumnCatalog(Base):
    __tablename__ = "column_catalog"
    __table_args__ = (
        UniqueConstraint("dataset_id", "column_name"),
        {"schema": SCHEMA},
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey(f"{SCHEMA}.dataset_registry.id"), nullable=False)
    column_name: Mapped[str] = mapped_column(String(120), nullable=False)
    data_type: Mapped[str] = mapped_column(String(120), nullable=False)
    nullable: Mapped[bool] = mapped_column(Boolean, nullable=False)
    is_primary_key: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())

    dataset: Mapped["DatasetRegistry"] = relationship(back_populates="columns")


class SchemaSnapshot(Base):
    __tablename__ = "schema_snapshot"
    __table_args__ = {"schema": SCHEMA}

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey(f"{SCHEMA}.dataset_registry.id"), nullable=False)
    snapshot: Mapped[dict] = mapped_column(JSONB, nullable=False)
    captured_at: Mapped[datetime] = mapped_column(server_default=func.now())

    dataset: Mapped["DatasetRegistry"] = relationship(back_populates="snapshots")


class LineageEdge(Base):
    __tablename__ = "lineage_edge"
    __table_args__ = (
        UniqueConstraint("source_dataset", "source_column", "target_dataset", "target_column"),
        {"schema": SCHEMA},
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_dataset: Mapped[str] = mapped_column(String(120), nullable=False)
    source_column: Mapped[str | None] = mapped_column(String(120))
    target_dataset: Mapped[str] = mapped_column(String(120), nullable=False)
    target_column: Mapped[str | None] = mapped_column(String(120))
    edge_type: Mapped[str] = mapped_column(String(20), nullable=False, default="fk_auto")
    reason: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())
