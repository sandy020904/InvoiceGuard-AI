import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from threading import Barrier

import pytest
from fastapi.testclient import TestClient

from backend.app.config import ROOT, Settings
from backend.app.main import create_app
from backend.app.schemas import InvoiceData
from backend.app.services.extraction import ExtractionError

SAMPLES = ROOT / "sample_invoices"
MANIFEST = json.loads((SAMPLES / "manifest.json").read_text(encoding="utf-8"))


def configured(tmp_path, **kwargs):
    return Settings(_env_file=None, app_env=kwargs.pop("app_env", "test"),
                    database_url=f"sqlite:///{(tmp_path / 'test.db').as_posix()}",
                    upload_dir=tmp_path / "documents", **kwargs)


class MockProvider:
    name = "Mock (test only)"
    model = "fixed synthetic response"

    def __init__(self):
        self.data = deepcopy(MANIFEST[0]["expected"])
        self.fail = False

    def extract(self, document):
        if self.fail:
            raise ExtractionError("Test extraction failure.")
        return InvoiceData.model_validate(self.data)


@pytest.fixture
def harness(tmp_path):
    provider = MockProvider()
    with TestClient(create_app(configured(tmp_path, max_upload_mb=1), provider)) as client:
        yield client, provider


def upload(client, filename="T01-clean.pdf", raw=None, name=None):
    return client.post("/api/invoices/upload", params={"filename": name or filename},
                       content=(SAMPLES / filename).read_bytes() if raw is None else raw,
                       headers={"content-type": "application/octet-stream"})


def get(client, invoice):
    return client.get(f"/api/invoices/{invoice}").json()


def post(client, record, action, **kwargs):
    return client.post(f"/api/invoices/{record['id']}/{action}",
                       json={"version": record["version"], **kwargs})


def add(client, filename="T01-clean.pdf"):
    result = upload(client, filename)
    assert result.status_code == 202, result.text
    return get(client, result.json()["id"])


def test_clean_correction_audit_and_export(harness):
    client, _ = harness
    preview = client.post("/api/preview", params={"filename": "T01-clean.pdf"},
                          content=(SAMPLES / "T01-clean.pdf").read_bytes(),
                          headers={"content-type": "application/octet-stream"})
    assert preview.headers["content-type"] == "image/jpeg"
    assert client.get("/api/dashboard").json()["total"] == 0
    record = add(client)
    assert record["status"] == "READY_FOR_REVIEW"
    assert record["provider"]["name"] == "Mock (test only)"
    page = f"/api/invoices/{record['id']}/pages/"
    assert client.get(page + "1").headers["content-type"] == "image/jpeg"
    assert client.get(page + "2").status_code == 404
    original = client.get(f"/api/invoices/{record['id']}/document")
    assert original.content == (SAMPLES / "T01-clean.pdf").read_bytes()
    assert "attachment" in original.headers["content-disposition"]
    assert post(client, record, "approve", confirmed=False).status_code == 409
    data = deepcopy(record["current"])
    data["vendor_address"] = "New address"
    data["purchase_order_number"] = "=1+1"
    data["grand_total"] = "110"
    edited = client.patch(f"/api/invoices/{record['id']}",
                          json={"version": record["version"], "data": data})
    assert edited.status_code == 200, edited.text
    updated = edited.json()
    assert updated["original"]["grand_total"] == "120.00"
    assert updated["status"] == "REVIEW_REQUIRED"
    assert post(client, record, "approve", confirmed=True).status_code == 409
    failed = post(client, updated, "approve", confirmed=True)
    assert failed.status_code == 409
    updated = failed.json()["invoice"]
    data["grand_total"] = "120.00"
    corrected = client.patch(f"/api/invoices/{record['id']}",
                             json={"version": updated["version"], "data": data}).json()
    validated = post(client, corrected, "validate").json()
    approved = post(client, validated, "approve", confirmed=True)
    assert approved.status_code == 200, approved.text
    assert approved.json()["status"] == "APPROVED"
    assert client.patch(f"/api/invoices/{record['id']}",
                        json={"version": approved.json()["version"], "data": data}).status_code == 409
    audit = client.get(f"/api/invoices/{record['id']}/audit").json()
    assert {"UPLOADED", "EXTRACTED", "VERIFIED", "FIELD_CORRECTED", "APPROVED"} <= {e["event"] for e in audit}
    assert client.get("/api/invoices", params={"status": "APPROVED", "vendor": "aster"}).json()["total"] == 1
    assert client.get("/api/dashboard").json()["approved"] == 1
    assert "'=1+1" in client.get("/api/invoices/export").text


def test_duplicate_approved_block_and_resolution(harness):
    client, _ = harness
    first = add(client)
    assert post(client, first, "approve", confirmed=True).status_code == 200
    exact = add(client, "T05-exact-copy.pdf")
    finding = exact["duplicates"][0]
    assert finding["kind"] == "EXACT" and finding["matched_id"] == first["id"]
    resolved = post(client, exact, f"duplicates/{finding['id']}/resolve", reason="Reviewed same bytes")
    assert resolved.status_code == 200, resolved.text
    assert post(client, resolved.json(), "approve", confirmed=True).status_code == 409
    reformatted = add(client, "T06-reformatted.pdf")
    assert {match["kind"] for match in reformatted["duplicates"]} == {"IDENTITY"}
    assert client.get("/api/invoices?duplicate=true").json()["total"] >= 1


@pytest.mark.parametrize(("filename", "reported_type", "expected_type"), [
    ("T10-purchase-order.pdf", "invoice", "purchase_order"),
    ("T10-purchase-order.pdf", "purchase_order", "purchase_order"),
    ("T02-scan.png", "credit_note", "credit_note"),
    ("T02-scan.png", "receipt", "receipt"),
    ("T02-scan.png", "other", "other"),
    ("T02-scan.png", None, None),
])
def test_unsupported_source_cannot_be_approved_or_reclassified(harness, filename, reported_type, expected_type):
    client, provider = harness
    provider.data.update(document_type=reported_type, invoice_number="DEMO-PO-11",
                         purchase_order_number="DEMO-PO-11")
    record = add(client, filename)
    assert record["original"]["document_type"] == expected_type
    if expected_type == "purchase_order":
        assert record["original"]["invoice_number"] is None
        assert record["original"]["purchase_order_number"] == "DEMO-PO-11"
    assert any(check["code"] == "document_type" and check["severity"] == "BLOCKING"
               for check in record["checks"])
    blocked = post(client, record, "approve", confirmed=True, acknowledge_warnings=True)
    assert blocked.status_code == 409
    current = blocked.json()["invoice"]
    data = {**current["current"], "document_type": "invoice", "invoice_number": "DEMO-PO-11"}
    corrected = client.patch(f"/api/invoices/{current['id']}", json={"version": current["version"], "data": data})
    assert corrected.status_code == 409
    assert get(client, current["id"])["status"] == "REVIEW_REQUIRED"
    assert "DEMO-PO-11" not in client.get("/api/invoices/export").text


def test_approval_rechecks_source_for_older_reclassified_record(tmp_path):
    settings = configured(tmp_path)
    with TestClient(create_app(settings, MockProvider())) as client:
        record = add(client, "T10-purchase-order.pdf")
        legacy_values = {**record["current"], "document_type": "invoice", "invoice_number": "DEMO-PO-11"}
        # Simulate a record reclassified through the correction flow before the source guard.
        db = sqlite3.connect(tmp_path / "test.db")
        try:
            with db:
                db.execute("UPDATE invoices SET current = ?, status = 'READY_FOR_REVIEW' WHERE id = ?",
                           (json.dumps(legacy_values), record["id"]))
                db.execute("DELETE FROM validation_results WHERE invoice_id = ?", (record["id"],))
        finally:
            db.close()
        result = post(client, record, "approve", confirmed=True, acknowledge_warnings=True)
        assert result.status_code == 409
        assert any(check["code"] == "document_type" and check["severity"] == "BLOCKING"
                   for check in result.json()["invoice"]["checks"])


def test_concurrent_approval_of_two_matching_records(harness):
    client, _ = harness
    first = add(client)
    second = add(client, "T06-reformatted.pdf")
    first = get(client, first["id"])
    for key, item in enumerate((first, second)):
        other = item["duplicates"][0]
        result = post(client, item, f"duplicates/{other['id']}/resolve", reason="Reviewed against original")
        assert result.status_code == 200, result.text
        if key == 0:
            first = result.json()
        else:
            second = result.json()
    # Resolutions are invalidated when the matched record changes state.
    for item in (first, second):
        refreshed = get(client, item["id"])
        for match in refreshed["duplicates"]:
            if not match["resolution"]:
                refreshed = post(client, refreshed, f"duplicates/{match['id']}/resolve", reason="Checked").json()
        if item["id"] == first["id"]:
            first = refreshed
        else:
            second = refreshed
    barrier = Barrier(2)
    def attempt(record):
        barrier.wait(timeout=5)
        return post(client, record, "approve", confirmed=True).status_code
    with ThreadPoolExecutor(2) as executor:
        outcomes = list(executor.map(attempt, (first, second)))
    assert sorted(outcomes) == [200, 409]
    assert client.get("/api/invoices?status=APPROVED").json()["total"] == 1


def test_image_flags_and_warnings(harness):
    client, provider = harness
    provider.data["warnings"] = ["Clerk must check the due date."]
    row = add(client, "T02-scan.png")
    assert row["status"] == "REVIEW_REQUIRED"
    flagged = post(client, row, "flag", reason="Check vendor registration").json()
    assert flagged["status"] == "FLAGGED"
    blocked = post(client, flagged, "approve", confirmed=True)
    assert blocked.status_code == 409 and blocked.json()["invoice"]["status"] == "FLAGGED"
    latest = blocked.json()["invoice"]
    rejected = post(client, latest, "reject", reason="Vendor not verified").json()
    assert rejected["status"] == "REJECTED"
    assert post(client, rejected, "approve", confirmed=True, acknowledge_warnings=True).status_code == 409
    provider.data["invoice_number"] = "ZZ-99999"
    second = add(client, "T03-messy.jpg")
    assert post(client, second, "approve", confirmed=True, acknowledge_warnings=True).json()["status"] == "APPROVED"


def test_invalid_upload_and_extraction_failure(harness):
    client, provider = harness
    assert upload(client, raw=b"not a PDF").status_code == 422
    assert upload(client, raw=b"x" * (1024 * 1024 + 1)).status_code == 413
    assert upload(client, "T02-scan.png", name="renamed.pdf").status_code == 415
    provider.fail = True
    failed = add(client)
    assert failed["status"] == "PROCESSING_FAILED"
    assert failed["original"] is None and failed["current"] is None
    assert failed["error"] == "Test extraction failure."
    assert post(client, failed, "approve", confirmed=True).status_code == 409


def test_production_restricts_private_endpoints(tmp_path):
    settings = configured(tmp_path, app_env="production", demo_password="test-only-strong-password")
    with TestClient(create_app(settings)) as client:
        assert client.get("/api/health").status_code == 200
        for path in ("/api/config", "/api/invoices", "/api/dashboard", "/api/invoices/export",
                     "/api/invoices/example/document", "/api/invoices/example/pages/1"):
            assert client.get(path).status_code == 401
        auth = ("reviewer", "test-only-strong-password")
        assert client.get("/api/invoices", auth=auth).status_code == 200
        assert client.post("/api/invoices/upload?filename=test.pdf", auth=auth,
                           headers={"Origin": "https://outside.example"}).status_code == 403


def test_no_silent_mock_fallback(tmp_path):
    settings = configured(tmp_path, gemini_api_key="", gemini_model="")
    with TestClient(create_app(settings)) as client:
        assert client.get("/api/config").json()["extraction_configured"] is False
        record = add(client)
        assert record["status"] == "PROCESSING_FAILED"
        assert "GEMINI_API_KEY" in record["error"]

