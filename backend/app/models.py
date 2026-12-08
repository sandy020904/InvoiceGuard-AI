from datetime import datetime, timezone

from sqlalchemy import JSON, ForeignKey, Index, String, Text, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utc():
    return datetime.now(timezone.utc).isoformat()


class Base(DeclarativeBase):
    pass


class Invoice(Base):
    __tablename__ = "invoices"
    __table_args__ = (
        Index("approved_identity", "vendor_key", "number_key", unique=True,
              sqlite_where=text("status = 'APPROVED'")),
        Index("approved_hash", "file_hash", unique=True,
              sqlite_where=text("status = 'APPROVED'")),
        Index("invoice_identity", "vendor_key", "number_key"),
    )
    id: Mapped[str] = mapped_column(String, primary_key=True)
    filename: Mapped[str]
    file_hash: Mapped[str] = mapped_column(index=True)
    storage_name: Mapped[str]
    pages: Mapped[int]
    status: Mapped[str] = mapped_column(index=True, default="PROCESSING")
    stage: Mapped[str] = mapped_column(default="Reading document")
    error: Mapped[str | None]
    vendor_key: Mapped[str | None]
    number_key: Mapped[str | None]
    original: Mapped[dict | None] = mapped_column(JSON)
    current: Mapped[dict | None] = mapped_column(JSON)
    metadata_json: Mapped[dict | None] = mapped_column(JSON)
    created_at: Mapped[str] = mapped_column(index=True, default=utc)
    updated_at: Mapped[str] = mapped_column(default=utc, onupdate=utc)
    approved_at: Mapped[str | None]
    version: Mapped[int] = mapped_column(default=1)


class InvoiceLineItem(Base):
    __tablename__ = "invoice_lines"
    id: Mapped[int] = mapped_column(primary_key=True)
    invoice_id: Mapped[str] = mapped_column(ForeignKey("invoices.id"), index=True)
    position: Mapped[int]
    values: Mapped[dict] = mapped_column(JSON)


class ValidationResult(Base):
    __tablename__ = "validation_results"
    id: Mapped[int] = mapped_column(primary_key=True)
    invoice_id: Mapped[str] = mapped_column(ForeignKey("invoices.id"), index=True)
    result: Mapped[dict] = mapped_column(JSON)


class DuplicateMatch(Base):
    __tablename__ = "duplicate_matches"
    id: Mapped[int] = mapped_column(primary_key=True)
    invoice_id: Mapped[str] = mapped_column(ForeignKey("invoices.id"), index=True)
    matched_id: Mapped[str] = mapped_column(ForeignKey("invoices.id"), index=True)
    kind: Mapped[str]
    reason: Mapped[str]
    resolution: Mapped[str | None] = mapped_column(Text)
    fingerprint: Mapped[str]


class AuditEvent(Base):
    __tablename__ = "audit_events"
    id: Mapped[int] = mapped_column(primary_key=True)
    invoice_id: Mapped[str] = mapped_column(ForeignKey("invoices.id"), index=True)
    event: Mapped[str]
    actor: Mapped[str]
    timestamp: Mapped[str] = mapped_column(default=utc)
    previous: Mapped[dict | None] = mapped_column(JSON)
    new: Mapped[dict | None] = mapped_column(JSON)
    reason: Mapped[str | None] = mapped_column(Text)

