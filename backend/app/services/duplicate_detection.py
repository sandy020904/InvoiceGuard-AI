from datetime import date
from difflib import SequenceMatcher

from ..schemas import InvoiceData


def normalize(value: str | None) -> str:
    return " ".join((value or "").casefold().split())


def identity(data: InvoiceData):
    return normalize(data.vendor_name), normalize(data.invoice_number)


def match_kind(file_hash, data, other_hash, other):
    if file_hash == other_hash:
        return "EXACT", "The uploaded bytes have the same SHA-256 hash."
    if not data or not other or data.document_type != "invoice" or other.document_type != "invoice":
        return None
    vendor, number = identity(data)
    other_vendor, other_number = identity(other)
    if vendor and number and (vendor, number) == (other_vendor, other_number):
        return "IDENTITY", "Vendor and invoice number match after case and whitespace normalization."
    if not all((vendor, number, other_vendor, other_number, data.currency,
                data.invoice_date, other.invoice_date)):
        return None
    if data.currency.upper() != (other.currency or "").upper() or (
        data.grand_total is None or data.grand_total != other.grand_total
    ):
        return None
    try:
        nearby = abs((date.fromisoformat(data.invoice_date) - date.fromisoformat(other.invoice_date)).days) <= 7
    except ValueError:
        return None
    if nearby and len(number) >= 5 and len(other_number) >= 5 and (
        SequenceMatcher(None, vendor, other_vendor, autojunk=False).ratio() >= .9
        and SequenceMatcher(None, number, other_number, autojunk=False).ratio() >= .85
    ):
        return "NEAR", "Similar vendor and invoice number, equal currency and total, and dates within seven days."
    return None

