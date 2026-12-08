import re
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, localcontext

from pycountry import currencies

from ..schemas import Check, InvoiceData

REQUIRED = ("vendor_name", "invoice_number", "invoice_date", "currency", "grand_total", "line_items")
EVIDENCE_FIELDS = ("vendor_name", "invoice_number", "invoice_date", "due_date", "currency", "grand_total")
ZERO_MINOR = set("BIF CLP DJF GNF ISK JPY KMF KRW PYG RWF UGX UYI VND VUV XAF XOF XPF".split())
THREE_MINOR = set("BHD IQD JOD KWD LYD OMR TND".split())


def tolerance(code: str | None) -> Decimal:
    places = 0 if code in ZERO_MINOR else 3 if code in THREE_MINOR else 4 if code in {"CLF", "UYW"} else 2
    return Decimal(1).scaleb(-places)


def verify(data: InvoiceData, today: date | None = None, *, source_supports_invoice: bool = True) -> list[Check]:
    with localcontext() as context:
        context.prec = 48  # Two 20-digit operands plus headroom for comparisons.
        return _verify(data, today, source_supports_invoice)


def _verify(data: InvoiceData, today: date | None, source_supports_invoice: bool) -> list[Check]:
    today = today or datetime.now(timezone.utc).date()
    checks = []
    minor = tolerance((data.currency or "").upper())

    def add(code, field, state, message, expected=None, observed=None, severity=None):
        level = severity or {"PASS": "INFO", "NOT_CHECKED": "INFO",
                             "WARNING": "REVIEW_REQUIRED", "FAIL": "BLOCKING"}[state]
        checks.append(Check(code=code, field=field, status=state, severity=level,
                            message=message, expected=None if expected is None else str(expected),
                            observed=None if observed is None else str(observed),
                            action="Continue reviewing." if state == "PASS" else "Compare with the original document."))

    def compare(code, field, expected, observed):
        if expected is None or observed is None:
            add(code, field, "NOT_CHECKED", "Printed values or a comparable calculation are unavailable.", expected, observed)
        else:
            matches = abs(expected - observed) <= minor
            add(code, field, "PASS" if matches else "FAIL",
                f"Printed amount {'matches' if matches else 'differs from'} the calculation. Tolerance {minor}.",
                expected, observed)

    standard_invoice = source_supports_invoice and data.document_type == "invoice"
    for field in REQUIRED if standard_invoice else ():
        value = getattr(data, field)
        present = value is not None and value != "" and value != []
        if field == "line_items":
            present = any(line.description or line.line_amount is not None for line in data.line_items)
        add("required", field, "PASS" if present else "FAIL",
            "Required value is present." if present else "Required value is missing.")

    for index, line in enumerate(data.line_items):
        field = f"line_items.{index}.line_amount"
        if line.adjusted or (data.tax_layout == "inclusive" and line.adjusted is None):
            add("line_math", field, "WARNING", "Adjustments or inclusive tax prevent a direct comparison.")
        else:
            expected = line.quantity * line.unit_price if None not in (line.quantity, line.unit_price) else None
            compare("line_math", field, expected, line.line_amount)
        if not line.description or None in (line.quantity, line.unit_price, line.line_amount):
            add("line_fields", field, "WARNING", "Some line item details are missing.")

    amounts = [line.line_amount for line in data.line_items]
    subtotal = sum(amounts, Decimal(0)) if data.subtotal_comparable and amounts and None not in amounts else None
    compare("subtotal_math", "subtotal", subtotal, data.subtotal)

    total = None
    if data.subtotal is not None and (
        data.tax_layout == "inclusive" or (data.tax_layout == "exclusive" and data.tax_amount is not None)
    ):
        total = data.subtotal - (data.discount or 0) + (data.shipping or 0) + (data.additional_charges or 0)
        if data.tax_layout == "exclusive":
            total += data.tax_amount
    compare("grand_total_math", "grand_total", total, data.grand_total)
    if total is None:
        add("total_review", "grand_total", "WARNING", "Check the tax layout and financial components manually.")

    dates = {}
    for field in ("invoice_date", "due_date"):
        value = getattr(data, field)
        source_date = next((e.printed for e in data.evidence
                            if e.field == field and e.status != "human_confirmed"), "")
        printed = source_date or value or ""
        if not printed:
            continue
        if re.fullmatch(r"\d{1,2}[/.-]\d{1,2}[/.-]\d{2,4}", printed):
            first, second, *_ = re.split(r"[/.-]", printed)
            if 1 <= int(first) <= 12 and 1 <= int(second) <= 12 and int(first) != int(second):
                add("date_ambiguous", field, "WARNING", "The printed date can be read in more than one order.", observed=printed)
        if value:
            try:
                if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
                    raise ValueError
                dates[field] = date.fromisoformat(value)
                add("date_format", field, "PASS", "Valid calendar date.")
            except ValueError:
                add("date_format", field, "FAIL", "Enter a valid date in YYYY-MM-DD format.", observed=value)
    if dates.get("invoice_date", today) > today + timedelta(days=7):
        add("future_date", "invoice_date", "WARNING", "Invoice date is over seven days in the future.")
    if dates.keys() >= {"invoice_date", "due_date"} and dates["due_date"] < dates["invoice_date"]:
        add("date_order", "due_date", "WARNING", "Due date precedes invoice date.")

    if data.currency:
        code = data.currency.upper()
        conflict = set(c.upper() for c in data.currencies_seen if c) - {code}
        if not currencies.get(alpha_3=code):
            add("currency_code", "currency", "FAIL", "Use a recognized ISO 4217 currency code.")
        elif conflict:
            add("currency_conflict", "currency", "WARNING", "Other currency codes were found.", observed=", ".join(sorted(conflict)))
        else:
            add("currency_code", "currency", "PASS", "Recognized currency code.")
    add("document_type", "document_type", "PASS" if standard_invoice else "FAIL",
        "Standard supplier invoice." if standard_invoice else "Only standard supplier invoices can be approved.")
    for field in EVIDENCE_FIELDS:
        if not getattr(data, field):
            continue
        states = {item.status for item in data.evidence if item.field == field}
        if "human_confirmed" in states:
            add("source", field, "NOT_CHECKED", "Value was recorded by the clerk.")
        elif "source_matched" in states:
            add("source", field, "PASS", "Reported evidence occurs in embedded page text. Verify the field context.")
        elif "ai_reported" in states:
            add("source", field, "NOT_CHECKED", "AI-reported evidence from a page without embedded text.")
        else:
            add("source", field, "NOT_CHECKED", "Matching embedded evidence is unavailable.")
    for warning in data.warnings:
        if warning:
            add("extraction_warning", "document", "WARNING", warning)
    return checks

