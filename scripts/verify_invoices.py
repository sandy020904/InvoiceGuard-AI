"""Run a real extraction benchmark on fictional samples and preserve each run."""
from argparse import ArgumentParser
from datetime import datetime, timezone
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter, sleep

from backend.app.config import Settings
from backend.app.schemas import InvoiceData, Line
from backend.app.services.document_processor import DocumentError, process
from backend.app.services.duplicate_detection import match_kind, normalize
from backend.app.services.extraction import (
    ExtractionError, OpenRouterProvider, OpenRouterRateLimit, create_provider, enforce_document_type,
)
from backend.app.services.validation import verify

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "sample_invoices"


def score(expected, actual):
    metrics = {key: [0, 0] for key in ("exact", "normalized", "numeric", "line_completeness")}
    discrepancies = []

    def compare_fields(prefix, target, observed, typed):
        for field, wanted in target.items():
            got = observed.get(field)
            key = prefix + field
            equal = wanted == got
            normalized = equal
            metrics["exact"][1] += 1
            metrics["exact"][0] += equal
            if isinstance(getattr(typed, field), Decimal) and wanted is not None:
                normalized = getattr(typed, field) == Decimal(wanted)
            elif isinstance(got, str) and isinstance(wanted, str):
                normalized = normalize(wanted) == normalize(got)
            if wanted is not None and field in {
                "subtotal", "discount", "shipping", "additional_charges", "tax_amount", "grand_total",
                "amount_due", "quantity", "unit_price", "line_amount", "tax_rate"
            }:
                metrics["numeric"][1] += 1
                metrics["numeric"][0] += isinstance(getattr(typed, field), Decimal) and normalized
            metrics["normalized"][1] += 1
            metrics["normalized"][0] += normalized
            if not equal:
                discrepancies.append({"field": key, "expected": wanted, "actual": got, "normalized_match": normalized})

    observed = actual.model_dump(mode="json")
    compare_fields("", {k: v for k, v in expected.items() if k != "line_items"}, observed, actual)
    for index, expected_line in enumerate(expected["line_items"]):
        current = actual.line_items[index] if index < len(actual.line_items) else Line()
        compare_fields(f"line_items.{index}.", expected_line, current.model_dump(mode="json"), current)
    for index, line in enumerate(observed["line_items"][len(expected["line_items"]):], len(expected["line_items"])):
        discrepancies.append({"field": f"line_items.{index}", "expected": None, "actual": line, "normalized_match": False})
    expected_descriptions = [normalize(line["description"]) for line in expected["line_items"]]
    matched = 0
    for line in actual.line_items:
        description = normalize(line.description)
        if description and description in expected_descriptions:
            expected_descriptions.remove(description)
            matched += 1
    metrics["line_completeness"] = [matched, len(expected["line_items"])]
    return metrics, discrepancies


def run(manifest, selected_ids=None):
    settings = Settings()
    provider = create_provider(settings)
    started = datetime.now(timezone.utc)
    configured = provider.configured
    next_request = 0.0
    rate_limited = False
    rows, previous = [], []
    for case in manifest:
        if selected_ids and case["id"] not in selected_ids:
            continue
        result = {**case, "status": "NOT RUN", "actual": None, "discrepancies": None,
                  "checks": None, "duplicates": None, "latency_seconds": None}
        rows.append(result)
        if rate_limited:
            result["error"] = "Skipped after OpenRouter rate limited the benchmark."
            continue
        if not configured:
            continue
        raw = (SAMPLES / case["filename"]).read_bytes()
        digest = sha256(raw).hexdigest()
        if isinstance(provider, OpenRouterProvider):
            sleep(max(0, next_request - perf_counter()))
        start = perf_counter()
        try:
            document = process(raw, settings.max_pdf_pages)
            next_request = perf_counter() + 4
            actual = provider.extract(document)
            raw_extraction = actual.model_dump(mode="json")
            actual = enforce_document_type(actual, document)
            if actual.model_dump(mode="json") != raw_extraction:
                result["provider_actual"] = raw_extraction
        except (DocumentError, ExtractionError) as exc:
            rate_limited = isinstance(exc, OpenRouterRateLimit)
            print(f"{case['id']} FAIL: {exc}", flush=True)
            result.update(status="FAIL", error=str(exc), latency_seconds=round(perf_counter() - start, 3))
            previous.append((case["id"], digest, None))
            continue
        latency = round(perf_counter() - start, 3)
        checks = verify(actual)
        found = []
        for previous_id, old_digest, old_data in previous:
            match = match_kind(digest, actual, old_digest, old_data)
            if match:
                found.append(f"{previous_id}:{match[0]}")
        previous.append((case["id"], digest, actual))
        issue_ids = {f"{check.code}:{check.field}:{check.status}" for check in checks}
        metrics, discrepancies = score(case["expected"], actual)
        expected_issues, expected_matches = set(case["expected_issues"]), set(case["expected_duplicates"])
        metrics["issue_detection"] = [len(expected_issues & issue_ids), len(expected_issues)]
        metrics["duplicate_detection"] = [len(expected_matches & set(found)), len(expected_matches)]
        relevant = {"extraction_warning", "source", "line_fields", "line_math"} if case["id"] == "T11" else {"extraction_warning", "source"}
        unexpected = sorted(f"{check.code}:{check.field}:{check.status}" for check in checks
                            if check.status in {"FAIL", "WARNING"} and check.code not in relevant
                            and f"{check.code}:{check.field}:{check.status}" not in expected_issues)
        passed = not any(not item["normalized_match"] for item in discrepancies) and (
            expected_issues <= issue_ids and not unexpected and expected_matches == set(found)
        )
        result.update(status="PASS" if passed else "FAIL", actual=actual.model_dump(mode="json"),
                      checks=[check.model_dump(mode="json") for check in checks], duplicates=found,
                      discrepancies=discrepancies, unexpected_issues=unexpected,
                      latency_seconds=latency, metrics=metrics)
        print(f"{case['id']} {result['status']} ({latency:.1f}s)", flush=True)
    totals = {}
    for row in rows:
        for key, (matched, compared) in row.get("metrics", {}).items():
            entry = totals.setdefault(key, {"matched": 0, "compared": 0})
            entry["matched"] += matched
            entry["compared"] += compared
    output = ROOT / "verification_runs" / started.strftime("%Y%m%dT%H%M%S%fZ")
    output.mkdir(parents=True)
    payload = {"date": started.isoformat(), "provider": provider.name, "model": provider.model or None,
               "configured": configured, "metrics": totals, "samples": rows}
    (output / "results.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    lines = ["# Live invoice verification", "", f"UTC run {started.isoformat()}. Provider {provider.name}. Model {provider.model or 'unconfigured'}.",
             "", "Only successfully returned extractions contribute to aggregate metrics.",
             "Exact and normalized denominators include all listed expected fields, including nulls, and expected row fields.",
             "Numeric denominator includes explicitly printed numeric fields. Line completeness counts expected descriptions matched once.",
             "Issue and duplicate denominators count listed expected positive findings. Each row records extra findings separately."]
    if not configured:
        lines += ["", "**NOT RUN**. Configure the selected extraction provider's API key and model."]
    if selected_ids:
        lines += ["", "Targeted run. Duplicate comparisons use only the selected cases in manifest order."]
    for row in rows:
        lines += ["", f"## {row['id']} · {row['filename']} · {row['status']}", "", row["purpose"],
                  f"Expected fields and lines, actual extraction, discrepancies, checks and matches are recorded in results.json.",
                  f"Expected issues {row['expected_issues']}. Expected duplicates {row['expected_duplicates']}.",
                  f"Observed duplicates {row['duplicates']}. Latency {row['latency_seconds']} seconds.",
                  row["human_review"]]
        if row.get("error"):
            lines.append(row["error"])
    (output / "REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Report: {output.relative_to(ROOT)}")
    return 2 if not configured else int(any(row["status"] == "FAIL" for row in rows))


if __name__ == "__main__":
    manifest = json.loads((SAMPLES / "manifest.json").read_text(encoding="utf-8"))
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--case", action="append", choices=[case["id"] for case in manifest],
                        help="Run this case only. Repeat to include multiple cases.")
    raise SystemExit(run(manifest, parser.parse_args().case))

