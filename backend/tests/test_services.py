from decimal import Decimal
from copy import deepcopy
from datetime import date
from hashlib import sha256

import pymupdf
import pytest
from pydantic import ValidationError

from backend.app.schemas import InvoiceData
from backend.app.services.document_processor import DocumentError, process
from backend.app.services.duplicate_detection import match_kind, normalize
from backend.app.services.export import safe_text
from backend.app.services.extraction import verify_evidence
from backend.app.services.validation import tolerance, verify
from test_workflow import MANIFEST, SAMPLES


def fixture(case, **values):
    return InvoiceData.model_validate({**deepcopy(MANIFEST[case - 1]["expected"]), **values})


def key(check):
    return f"{check.code}:{check.field}:{check.status}"


@pytest.mark.parametrize("case", range(1, 16))
def test_fixture_deterministic_expectations(case):
    item = MANIFEST[case - 1]
    raw = (SAMPLES / item["filename"]).read_bytes()
    doc = process(raw, 10)
    data = fixture(case)
    if case == 9:
        data = fixture(case, evidence=[{"field":"invoice_date","printed":"03/04/2026","snippet":"Document date: 03/04/2026","page":1}])
    checks = verify(data, today=date(2026, 12, 7))
    assert set(item["expected_issues"]) <= {key(check) for check in checks}
    if not item["expected_issues"]:
        assert not [check for check in checks if check.severity == "BLOCKING"]
    if case in {2, 3}:
        assert doc.text == [""]
    if case == 8:
        assert len(doc.images) == 2 and "Grand total" in doc.text[1] and "Grand total" not in doc.text[0]
    matches = []
    for previous in MANIFEST[:case - 1]:
        old = (SAMPLES / previous["filename"]).read_bytes()
        match = match_kind(sha256(raw).hexdigest(), data, sha256(old).hexdigest(),
                           InvoiceData.model_validate(previous["expected"]))
        if match:
            matches.append(f"{previous['id']}:{match[0]}")
    assert matches == item["expected_duplicates"]


def test_decimal_and_rounding():
    assert [tolerance(code) for code in ("GBP", "JPY", "KWD")] == list(map(Decimal, ("0.01", "1", "0.001")))
    data = fixture(1)
    data.line_items[0].quantity = Decimal("0.30")
    data.line_items[0].unit_price = Decimal("0.10")
    data.line_items[0].line_amount = Decimal("0.04")
    checks = {key(check): check for check in verify(data)}
    assert checks["line_math:line_items.0.line_amount:PASS"].expected == "0.0300"
    assert "subtotal_math:subtotal:FAIL" in checks
    data.line_items[0].line_amount = Decimal("0.040001")
    assert "line_math:line_items.0.line_amount:FAIL" in set(map(key, verify(data)))


def test_invalid_dates_currencies_and_missing_components():
    data = fixture(1, invoice_date="03/04/2026", currency="GBP", currencies_seen=["GBP","EUR"], tax_amount=None)
    checks = set(map(key, verify(data)))
    assert {"date_ambiguous:invoice_date:WARNING", "date_format:invoice_date:FAIL",
            "grand_total_math:grand_total:NOT_CHECKED", "currency_conflict:currency:WARNING"} <= checks
    assert "currency_code:currency:FAIL" in set(map(key, verify(fixture(1, currency="QQQ"))))
    assert "date_order:due_date:WARNING" in set(map(key, verify(fixture(1, due_date="2026-01-01"))))
    assert "future_date:invoice_date:WARNING" in set(map(key, verify(fixture(1, invoice_date="2099-01-01"))))
    with pytest.raises(ValidationError):
        fixture(1, grand_total="NaN")


def test_duplicate_identity_preserves_meaningful_punctuation():
    assert normalize(" Aster   FINCH ") == "aster finch"
    data = fixture(1, invoice_number=" af-26001 ", vendor_name=" aster  finch supplies ")
    assert match_kind("a", data, "b", fixture(1))[0] == "IDENTITY"
    assert match_kind("a", data, "b", fixture(1, invoice_number="AF/26001"))[0] == "NEAR"
    assert match_kind("a", data, "b", fixture(1, invoice_number="ZX-10000")) is None


def test_encrypted_and_excessive_page_documents():
    with pymupdf.open() as doc:
        doc.new_page()
        raw = doc.tobytes(encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="password")
    with pytest.raises(DocumentError, match="Password"):
        process(raw, 10)
    with pymupdf.open() as doc:
        doc.new_page()
        restricted = doc.tobytes(encryption=pymupdf.PDF_ENCRYPT_AES_256, owner_pw="owner")
    with pytest.raises(DocumentError, match="Password"):
        process(restricted, 10)
    with pytest.raises(DocumentError, match="pages"):
        process((SAMPLES / "T08-multipage.pdf").read_bytes(), 1)


def test_evidence_requires_value_snippet_and_page():
    doc = process((SAMPLES / "T01-clean.pdf").read_bytes(), 10)
    evidence = [
        {"field":"invoice_number","printed":"AF-26001","snippet":"Invoice number: AF-26001","page":1},
        {"field":"grand_total","printed":"100.00","snippet":"Subtotal: 100.00","page":1},
        {"field":"vendor_name","printed":"Aster Finch Supplies","snippet":"Supplier: Aster Finch Supplies","page":2},
    ]
    data = fixture(1, evidence=evidence)
    assert [item.status for item in verify_evidence(data, doc).evidence] == ["source_matched","unavailable","unavailable"]
    raster = process((SAMPLES / "T02-scan.png").read_bytes(), 10)
    assert verify_evidence(data, raster).evidence[0].status == "ai_reported"


@pytest.mark.parametrize("value", ["=SUM(A1:A3)", " +2", "@cmd", "-1+1", "\tvalue", "＝1", "\rformula"])
def test_csv_formula_injection(value):
    assert safe_text(value) == "'" + value

