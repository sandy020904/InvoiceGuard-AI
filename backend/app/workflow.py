from hashlib import sha256
import json

from fastapi import HTTPException
from sqlalchemy import delete, select

from .models import AuditEvent, DuplicateMatch, Invoice, InvoiceLineItem, ValidationResult, utc
from .schemas import Evidence, InvoiceData
from .services.duplicate_detection import identity, match_kind
from .services.validation import verify

EDITABLE = {"REVIEW_REQUIRED", "READY_FOR_REVIEW", "FLAGGED"}


def audit(db, invoice, event, actor, previous=None, new=None, reason=None):
    db.add(AuditEvent(invoice_id=invoice.id, event=event, actor=actor,
                      previous=previous, new=new, reason=reason))


def model_data(invoice):
    return InvoiceData.model_validate(invoice.current) if invoice.current is not None else None


def persist_lines(db, invoice):
    db.execute(delete(InvoiceLineItem).where(InvoiceLineItem.invoice_id == invoice.id))
    for index, item in enumerate(invoice.current["line_items"]):
        db.add(InvoiceLineItem(invoice_id=invoice.id, position=index, values=item))


def candidates(db, invoice, data):
    existing = {(m.matched_id, m.kind): m for m in db.scalars(
        select(DuplicateMatch).where(DuplicateMatch.invoice_id == invoice.id)
    )}
    result = []
    for other in db.scalars(select(Invoice).where(Invoice.id != invoice.id).order_by(Invoice.created_at, Invoice.id)):
        finding = match_kind(invoice.file_hash, data, other.file_hash, model_data(other))
        if not finding:
            continue
        kind, reason = finding
        signature_fields = ("vendor_name", "invoice_number", "invoice_date", "currency", "grand_total")
        signature = [
            {field: (record.current or {}).get(field) for field in signature_fields}
            for record in (invoice, other)
        ]
        fingerprint = sha256(json.dumps([signature, other.status], sort_keys=True).encode()).hexdigest()
        row = existing.pop((other.id, kind), None)
        if row is None:
            row = DuplicateMatch(invoice_id=invoice.id, matched_id=other.id, kind=kind,
                                 reason=reason, fingerprint=fingerprint)
            db.add(row)
        elif row.fingerprint != fingerprint:
            row.fingerprint = fingerprint
            row.resolution = None
        result.append((row, other))
    for row in existing.values():
        db.delete(row)
    db.flush()
    return result


def check_invoice(db, invoice, actor, change_status=True):
    data = model_data(invoice)
    invoice.vendor_key, invoice.number_key = identity(data) if data else ("", "")
    source_type = (invoice.original or {}).get("document_type")
    checks = verify(data, source_supports_invoice=source_type == "invoice") if data else []
    db.execute(delete(ValidationResult).where(ValidationResult.invoice_id == invoice.id))
    for check in checks:
        db.add(ValidationResult(invoice_id=invoice.id, result=check.model_dump(mode="json")))
    matches = candidates(db, invoice, data)
    unresolved = any(row.resolution is None for row, _ in matches)
    if change_status:
        invoice.status = "REVIEW_REQUIRED" if (
            unresolved or any(item.severity != "INFO" for item in checks)
        ) else "READY_FOR_REVIEW"
    audit(db, invoice, "VERIFIED", actor, new={"checks": len(checks), "duplicates": len(matches)})
    return checks, matches


def change_data(db, invoice, proposed, actor):
    before = model_data(invoice)
    if proposed.document_type == "invoice" and (invoice.original or {}).get("document_type") != "invoice":
        raise HTTPException(409, "The source was not classified as a standard supplier invoice.")
    old = before.model_dump(mode="json")
    for field in ("evidence", "warnings", "currencies_seen"):
        setattr(proposed, field, getattr(before, field))
    changed = {field for field in old if getattr(before, field) != getattr(proposed, field)}
    for evidence in proposed.evidence:
        if evidence.field in changed:
            evidence.status = "human_confirmed"
    for field in changed & {"vendor_name", "invoice_number", "invoice_date", "due_date", "currency", "grand_total"}:
        value = getattr(proposed, field)
        if value and not any(e.field == field for e in proposed.evidence):
            proposed.evidence.append(Evidence(field=field, printed=str(value), snippet="",
                                             status="human_confirmed"))
    invoice.current = proposed.model_dump(mode="json")
    for field in sorted(changed - {"line_items"}):
        audit(db, invoice, "FIELD_CORRECTED", actor, {field: old[field]}, {field: invoice.current[field]})
    if "line_items" in changed:
        # Match exact retained rows first so deleting a middle row stays a removal.
        removed = list(old["line_items"])
        added = []
        for line in invoice.current["line_items"]:
            if line in removed:
                removed.remove(line)
            else:
                added.append(line)
        pairs = min(len(removed), len(added))
        for previous, new in zip(removed[:pairs], added[:pairs]):
            audit(db, invoice, "LINE_CORRECTED", actor, previous, new)
        for previous in removed[pairs:]:
            audit(db, invoice, "LINE_REMOVED", actor, previous)
        for new in added[pairs:]:
            audit(db, invoice, "LINE_ADDED", actor, new=new)
        if not removed and not added:
            audit(db, invoice, "LINES_REORDERED", actor, {"line_items": old["line_items"]},
                  {"line_items": invoice.current["line_items"]})
        persist_lines(db, invoice)


def approve(db, invoice, payload, actor):
    if not payload.confirmed:
        raise HTTPException(409, "Explicit review confirmation is required.")
    checks, matches = check_invoice(db, invoice, actor, change_status=invoice.status != "FLAGGED")
    if any(check.severity == "BLOCKING" for check in checks):
        return "Resolve blocking checks before approving."
    if any(other.status == "APPROVED" and row.kind in {"EXACT", "IDENTITY"} for row, other in matches):
        return "An approved invoice already uses this file or invoice identity."
    if any(row.resolution is None for row, _ in matches):
        return "Review and resolve all duplicate findings first."
    if any(check.severity == "REVIEW_REQUIRED" for check in checks) and not payload.acknowledge_warnings:
        return "Acknowledge the review warnings before approving."
    invoice.status = "APPROVED"
    invoice.approved_at = utc()
    audit(db, invoice, "APPROVED", actor, new={"warnings_acknowledged": payload.acknowledge_warnings})
    return None

