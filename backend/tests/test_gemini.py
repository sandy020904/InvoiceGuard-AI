import json

import httpx
import pytest

from backend.app.config import Settings
from backend.app.schemas import InvoiceData
from backend.app.services import extraction
from backend.app.services.document_processor import Document


def provider():
    return extraction.GeminiProvider(Settings(
        _env_file=None, gemini_api_key="fictional-key-for-mock-transport", gemini_model="mock-model"
    ))


def stub(monkeypatch, handler):
    constructor = httpx.Client
    monkeypatch.setattr(extraction.httpx, "Client",
                        lambda **options: constructor(transport=httpx.MockTransport(handler), **options))
    monkeypatch.setattr(extraction, "sleep", lambda _seconds: None)


def ok_response(text):
    return httpx.Response(200, json={"candidates": [{"content": {"role": "model", "parts": [
        {"text": text}
    ]}}]})


def test_sdk_wire_shape_retry_and_response_validation(monkeypatch):
    requests = []
    body = InvoiceData(vendor_name="Fictional goods", grand_total="120.00").model_dump(mode="json")
    def handler(request):
        requests.append(request)
        if len(requests) == 1:
            return httpx.Response(429, json={"error": {
                "status": "RESOURCE_EXHAUSTED", "code": 429, "message": "Test rate limit"
            }})
        return ok_response(json.dumps(body))
    stub(monkeypatch, handler)
    result = provider().extract(Document(["Invoice from Fictional goods"], [b"synthetic"], "pdf"))
    assert result.vendor_name == "Fictional goods"
    assert str(result.grand_total) == "120.00"
    assert len(requests) == 2
    assert "/v1beta/models/mock-model:generateContent" in requests[-1].url.path
    generated = json.loads(requests[-1].content)
    assert "untrusted data" in generated["systemInstruction"]["parts"][0]["text"]
    assert "tools" not in generated
    config = generated["generationConfig"]
    assert config["responseMimeType"] == "application/json"
    assert "evidence" in config["responseJsonSchema"]["required"]
    assert config["responseJsonSchema"]["properties"]["grand_total"]["anyOf"] == [
        {"type": "string"}, {"type": "null"},
    ]
    assert generated["contents"][0]["parts"][-1]["inlineData"]["mime_type"] == "image/jpeg"


@pytest.mark.parametrize(("reply", "message"), [
    (lambda: ok_response(""), "empty extraction"),
    (lambda: ok_response("not json"), "invalid or incomplete"),
    (lambda: ok_response("{}"), "invalid or incomplete"),
    (lambda: ok_response('{"grand_total":"wrong"}'), "invalid or incomplete"),
    (lambda: ok_response('{"grand_total":1.25}'), "invalid or incomplete"),
    (lambda: httpx.Response(400, json={"error": {"code": 400, "message": "private detail"}}), "rejected"),
    (lambda: httpx.Response(402, json={"error": {"code": 402, "message": "private detail"}}), "billing or balance"),
])
def test_sanitized_invalid_responses(monkeypatch, reply, message):
    stub(monkeypatch, lambda _request: reply())
    with pytest.raises(extraction.ExtractionError, match=message) as error:
        provider().extract(Document([""], [b"synthetic"], "jpeg"))
    assert "private detail" not in str(error.value)


def test_transport_failure_is_bounded(monkeypatch):
    attempts = []
    def handler(request):
        attempts.append(request)
        raise httpx.ConnectError("test network error")
    stub(monkeypatch, handler)
    with pytest.raises(extraction.ExtractionError, match="temporarily unavailable"):
        provider().extract(Document([""], [b"synthetic"], "jpeg"))
    assert len(attempts) == 3

