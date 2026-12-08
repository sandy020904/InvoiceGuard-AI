"""Explicit mocked provider for browser testing only. Run on loopback."""
import json
from uuid import uuid4

from backend.app.config import ROOT, Settings
from backend.app.main import create_app
from backend.app.schemas import InvoiceData


class BrowserTestProvider:
    name = "Mock (browser test only)"
    model = "synthetic fixture"

    def extract(self, document):
        cases = json.loads((ROOT / "sample_invoices" / "manifest.json").read_text(encoding="utf-8"))
        sample = cases[3] if "DV-04004" in document.text[0] else cases[0]
        data = {**sample["expected"], "vendor_address": "Incorrect mock address"}
        if sample["id"] == "T01":
            data["evidence"] = [{"field": "invoice_number", "printed": "AF-26001",
                                 "snippet": "Invoice number: AF-26001", "page": 1}]
        return InvoiceData.model_validate(data)


directory = ROOT / "data" / "e2e" / uuid4().hex
app = create_app(Settings(_env_file=None, app_env="test", upload_dir=directory / "uploads",
                          database_url=f"sqlite:///{(directory / 'test.db').as_posix()}"),
                 BrowserTestProvider())

