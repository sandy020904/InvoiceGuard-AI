from contextlib import asynccontextmanager, contextmanager
from hashlib import sha256
from pathlib import Path
import secrets
from threading import BoundedSemaphore
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, BackgroundTasks, Depends, FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from fastapi.staticfiles import StaticFiles
from sqlalchemy import create_engine, event, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from .config import ROOT, Settings
from .models import AuditEvent, Base, DuplicateMatch, Invoice, ValidationResult, utc
from .schemas import Approval, AuditRecord, Correction, Dashboard, Decision, Detail, History, Revision
from .services.document_processor import DocumentError, process, render_preview
from .services.export import make_csv
from .services.extraction import ExtractionError, create_provider, enforce_document_type, verify_evidence
from .workflow import EDITABLE, approve, audit, candidates, change_data, check_invoice, model_data, persist_lines

security = HTTPBasic(auto_error=False)


def create_app(settings=None, provider=None):
    config = settings or Settings()
    if provider is not None and config.app_env != "test":
        raise ValueError("Provider overrides are restricted to test mode.")
    extraction = provider if provider is not None else create_provider(config)
    upload_slots = BoundedSemaphore(2)
    storage = config.upload_dir.resolve()
    db_file = config.database_url.removeprefix("sqlite:///")
    Path(db_file).parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(config.database_url, connect_args={"check_same_thread": False, "timeout": 10})

    @event.listens_for(engine, "connect")
    def sqlite_options(connection, _):
        connection.execute("PRAGMA foreign_keys=ON")

    @contextmanager
    def transaction(write=False):
        with Session(engine, expire_on_commit=False) as db:
            with db.begin():
                if write:
                    db.execute(text("BEGIN IMMEDIATE"))
                yield db

    @asynccontextmanager
    async def lifespan(_):
        storage.mkdir(parents=True, exist_ok=True)
        Base.metadata.create_all(engine)
        with transaction(True) as db:
            for invoice in db.scalars(select(Invoice).where(Invoice.status == "PROCESSING")):
                invoice.status = "PROCESSING_FAILED"
                invoice.stage = "Processing failed"
                invoice.error = "Processing was interrupted. Upload the document again."
                invoice.version += 1
                audit(db, invoice, "EXTRACTION_FAILED", actor, reason=invoice.error)
        yield
        engine.dispose()

    actor = config.clerk_display_name
    app = FastAPI(title="InvoiceGuard AI", lifespan=lifespan,
                  docs_url=None if config.app_env == "production" else "/docs",
                  redoc_url=None if config.app_env == "production" else "/redoc",
                  openapi_url=None if config.app_env == "production" else "/openapi.json")
    if config.app_env == "development":
        app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
                           allow_methods=["GET", "POST", "PATCH"], allow_headers=["Content-Type"])

    def authenticate(request: Request, creds: Annotated[HTTPBasicCredentials | None, Depends(security)]):
        if config.app_env != "production":
            return
        if not creds or not (
            secrets.compare_digest(creds.username.encode(), config.demo_user.encode())
            & secrets.compare_digest(creds.password.encode(), config.demo_password.get_secret_value().encode())
        ):
            raise HTTPException(401, "Demo credentials required.", headers={"WWW-Authenticate": "Basic"})
        if request.method in {"POST", "PATCH"}:
            origin = request.headers.get("origin")
            host = request.headers.get("host")
            if origin and origin != f"https://{host}":
                raise HTTPException(403, "Cross-origin writes are unavailable.")

    api = APIRouter(prefix="/api", dependencies=[Depends(authenticate)])

    @app.exception_handler(RequestValidationError)
    async def invalid_request(_request, error):
        return JSONResponse(status_code=422, content={"detail": [
            {"loc": list(item["loc"]), "msg": item["msg"], "type": item["type"]}
            for item in error.errors()
        ]})

    @app.middleware("http")
    async def private_headers(request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Frame-Options"] = "DENY"
        if request.url.path.startswith("/api"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/api/health")
    def health():
        with transaction() as db:
            db.execute(text("SELECT 1"))
        return {"status": "ok"}

    @api.get("/config")
    def public_config():
        return {"max_upload_mb": config.max_upload_mb, "max_pdf_pages": config.max_pdf_pages,
                "extraction_configured": provider is not None or extraction.configured}

    def get(db, invoice_id):
        invoice = db.get(Invoice, invoice_id)
        if invoice is None:
            raise HTTPException(404, "Invoice was not found.")
        return invoice

    def entry(invoice):
        return {"id": invoice.id, "filename": invoice.filename, "pages": invoice.pages,
                "created_at": invoice.created_at, "updated_at": invoice.updated_at, "approved_at": invoice.approved_at,
                "status": invoice.status, "stage": invoice.stage, "error": invoice.error, "version": invoice.version,
                "current": invoice.current}

    def duplicate_entry(row, other):
        data = other.current or {}
        return {"id": row.id, "matched_id": other.id, "kind": row.kind, "reason": row.reason,
                "resolution": row.resolution, "status": other.status, "filename": other.filename,
                **{field: data.get(field) for field in
                   ("vendor_name", "invoice_number", "invoice_date", "grand_total", "currency")}}

    def details(db, invoice):
        matches = candidates(db, invoice, model_data(invoice))
        checks = db.scalars(select(ValidationResult).where(
            ValidationResult.invoice_id == invoice.id).order_by(ValidationResult.id))
        return {**entry(invoice), "original": invoice.original, "provider": invoice.metadata_json,
                "checks": [row.result for row in checks],
                "duplicates": [duplicate_entry(row, other) for row, other in matches]}

    def set_stage(invoice_id, stage):
        with transaction(True) as db:
            get(db, invoice_id).stage = stage

    def extract_invoice(invoice_id, document):
        try:
            set_stage(invoice_id, "Extracting invoice fields")
            data = enforce_document_type(extraction.extract(document), document)
            data = verify_evidence(data, document)
            set_stage(invoice_id, "Running verification checks")
            with transaction(True) as db:
                invoice = get(db, invoice_id)
                invoice.original = data.model_dump(mode="json")
                invoice.current = invoice.original
                audit(db, invoice, "EXTRACTED", actor,
                      new={"provider": extraction.name, "model": extraction.model})
                persist_lines(db, invoice)
                check_invoice(db, invoice, actor)
                invoice.stage = "Ready for review"
                invoice.version += 1
        except Exception as exc:
            message = str(exc) if isinstance(exc, (DocumentError, ExtractionError)) else "Extraction failed unexpectedly."
            with transaction(True) as db:
                invoice = get(db, invoice_id)
                invoice.status = "PROCESSING_FAILED"
                invoice.stage = "Processing failed"
                invoice.error = message
                invoice.version += 1
                audit(db, invoice, "EXTRACTION_FAILED", actor, reason=message)
        finally:
            upload_slots.release()

    async def receive_document(request, filename):
        limit = config.max_upload_mb * 1024 * 1024
        formats = {".pdf": "pdf", ".png": "png", ".jpg": "jpeg", ".jpeg": "jpeg"}
        suffix = Path(filename).suffix.lower()
        if suffix not in formats or any(ord(character) < 32 for character in filename):
            raise HTTPException(415, "Choose a PDF, PNG, JPG or JPEG file.")
        content = bytearray()
        async for chunk in request.stream():
            if len(content) + len(chunk) > limit:
                raise HTTPException(413, f"The file exceeds {config.max_upload_mb} MB.")
            content.extend(chunk)
        raw = bytes(content)
        try:
            document = await run_in_threadpool(process, raw, config.max_pdf_pages)
        except DocumentError as exc:
            raise HTTPException(422, str(exc)) from exc
        if formats[suffix] != document.suffix:
            raise HTTPException(415, "The filename extension does not match the file content.")
        return raw, document

    def store_document(raw, document, filename):
        invoice_id = uuid4().hex
        storage_name = f"{invoice_id}.{document.suffix}"
        path = storage / storage_name
        path.write_bytes(raw)
        try:
            with transaction(True) as db:
                invoice = Invoice(id=invoice_id, filename=filename.replace("\\", "/").split("/")[-1],
                                  file_hash=sha256(raw).hexdigest(), storage_name=storage_name,
                                  pages=len(document.images),
                                  metadata_json={"name": extraction.name, "model": extraction.model})
                db.add(invoice)
                db.flush()
                audit(db, invoice, "UPLOADED", actor)
        except Exception:
            path.unlink(missing_ok=True)
            raise
        return invoice_id

    @api.post("/invoices/upload", status_code=202, openapi_extra={"requestBody": {
        "required": True, "content": {"application/octet-stream": {"schema": {"type": "string", "format": "binary"}}}
    }})
    async def upload(request: Request, background: BackgroundTasks,
                     filename: Annotated[str, Query(min_length=1, max_length=250)]):
        if request.headers.get("content-type", "").split(";")[0].lower() != "application/octet-stream":
            raise HTTPException(415, "Send the invoice bytes as application/octet-stream.")
        if not upload_slots.acquire(blocking=False):
            raise HTTPException(429, "Two invoices are being processed. Try again shortly.",
                                headers={"Retry-After": "10"})
        queued = False
        try:
            raw, document = await receive_document(request, filename)
            invoice_id = await run_in_threadpool(store_document, raw, document, filename)
            background.add_task(extract_invoice, invoice_id, document)
            queued = True
        finally:
            if not queued:
                upload_slots.release()
        return {"id": invoice_id, "stage": "Reading document"}

    @api.post("/preview")
    async def preview_selection(request: Request, filename: Annotated[str, Query(min_length=1, max_length=250)]):
        if request.headers.get("content-type", "").split(";")[0].lower() != "application/octet-stream":
            raise HTTPException(415, "Send the invoice bytes as application/octet-stream.")
        if not upload_slots.acquire(blocking=False):
            raise HTTPException(429, "Two invoices are being processed. Try again shortly.",
                                headers={"Retry-After": "10"})
        try:
            _, document = await receive_document(request, filename)
            return Response(document.images[0], media_type="image/jpeg")
        finally:
            upload_slots.release()

    @api.get("/dashboard", response_model=Dashboard)
    def dashboard():
        with transaction() as db:
            records = list(db.scalars(select(Invoice).order_by(Invoice.created_at.desc())))
            matches = set(db.scalars(select(DuplicateMatch.invoice_id).where(DuplicateMatch.resolution.is_(None))))
            return {"total": sum(item.status not in {"PROCESSING", "PROCESSING_FAILED"} for item in records),
                    "review": sum(item.status in {"READY_FOR_REVIEW", "REVIEW_REQUIRED"} for item in records),
                    "approved": sum(item.status == "APPROVED" for item in records),
                    "flagged": sum(item.status == "FLAGGED" for item in records),
                    "duplicates": len(matches), "recent": [{**entry(item), "duplicate": item.id in matches}
                                                           for item in records[:6]]}

    @api.get("/invoices/export")
    def export():
        with transaction() as db:
            csv = make_csv(db.scalars(select(Invoice).where(Invoice.status == "APPROVED")
                                      .order_by(Invoice.approved_at)))
        return Response(csv, media_type="text/csv",
                        headers={"Content-Disposition": 'attachment; filename="approved-invoices.csv"'})

    @api.get("/invoices", response_model=History)
    def history(q: str = Query("", max_length=200), status: str = "", vendor: str = Query("", max_length=200),
                date: str = "", duplicate: bool = False, issue: bool = False, queue: bool = False,
                page: int = Query(1, ge=1), limit: int = Query(15, ge=1, le=100)):
        with transaction() as db:
            records = db.scalars(select(Invoice).order_by(Invoice.created_at.desc(), Invoice.id))
            duplicates = set(db.scalars(select(DuplicateMatch.invoice_id).where(DuplicateMatch.resolution.is_(None))))
            issues = {item.invoice_id for item in db.scalars(select(ValidationResult))
                      if item.result["severity"] != "INFO"} if issue else set()
            result = []
            for row in records:
                if (queue and row.status not in EDITABLE) or (status and row.status != status):
                    continue
                data = row.current or {}
                name = data.get("vendor_name") or ""
                search = " ".join([row.filename, name, data.get("invoice_number") or ""])
                if (q.casefold() not in search.casefold() or vendor.casefold() not in name.casefold()
                    or (date and data.get("invoice_date") != date) or (duplicate and row.id not in duplicates)
                    or (issue and row.id not in issues)):
                    continue
                result.append({**entry(row), "duplicate": row.id in duplicates})
            start = (page - 1) * limit
            return {"items": result[start:start + limit], "total": len(result), "page": page, "limit": limit}

    @api.get("/invoices/{invoice_id}", response_model=Detail)
    def detail(invoice_id: str):
        with transaction(True) as db:
            return details(db, get(db, invoice_id))

    @api.get("/invoices/{invoice_id}/document")
    def original_document(invoice_id: str):
        with transaction() as db:
            invoice = get(db, invoice_id)
            path = stored_document(invoice)
            return FileResponse(path, filename=invoice.filename, media_type="application/octet-stream")

    def stored_document(invoice):
        path = storage / invoice.storage_name
        if path.parent != storage or path.is_symlink() or not path.is_file():
            raise HTTPException(404, "Original document is unavailable.")
        return path

    @api.get("/invoices/{invoice_id}/pages/{page}")
    def preview(invoice_id: str, page: int):
        with transaction() as db:
            invoice = get(db, invoice_id)
            if not 1 <= page <= invoice.pages:
                raise HTTPException(404, "Page was not found.")
            path = stored_document(invoice)
        try:
            image = render_preview(path.read_bytes(), page)
        except (OSError, DocumentError) as exc:
            raise HTTPException(404, "Document preview is unavailable.") from exc
        return Response(image, media_type="image/jpeg")

    def mutate(invoice_id, revision, operation):
        try:
            with transaction(True) as db:
                invoice = get(db, invoice_id)
                if invoice.version != revision.version:
                    raise HTTPException(409, "Invoice changed. Reload before applying this action.")
                if invoice.status not in EDITABLE:
                    raise HTTPException(409, "This action is unavailable for the current status.")
                failure = operation(db, invoice)
                invoice.version += 1
                invoice.updated_at = utc()
                result = details(db, invoice)
            if failure:
                return JSONResponse(status_code=409, content={"detail": failure, "invoice": result})
            return result
        except IntegrityError as exc:
            raise HTTPException(409, "A matching invoice has already been approved.") from exc

    @api.patch("/invoices/{invoice_id}", response_model=Detail)
    def correct(invoice_id: str, payload: Correction):
        def operation(db, invoice):
            change_data(db, invoice, payload.data, actor)
            check_invoice(db, invoice, actor, change_status=invoice.status != "FLAGGED")
        return mutate(invoice_id, payload, operation)

    @api.post("/invoices/{invoice_id}/validate", response_model=Detail)
    def validate(invoice_id: str, payload: Revision):
        def operation(db, invoice):
            check_invoice(db, invoice, actor, change_status=invoice.status != "FLAGGED")
        return mutate(invoice_id, payload, operation)

    @api.post("/invoices/{invoice_id}/approve", response_model=Detail)
    def approve_route(invoice_id: str, payload: Approval):
        return mutate(invoice_id, payload, lambda db, invoice: approve(db, invoice, payload, actor))

    def set_decision(invoice_id, payload, status):
        def operation(db, invoice):
            previous = invoice.status
            invoice.status = status
            audit(db, invoice, status, actor, {"status": previous}, {"status": status}, payload.reason)
        return mutate(invoice_id, payload, operation)

    @api.post("/invoices/{invoice_id}/flag", response_model=Detail)
    def flag(invoice_id: str, payload: Decision):
        return set_decision(invoice_id, payload, "FLAGGED")

    @api.post("/invoices/{invoice_id}/reject", response_model=Detail)
    def reject(invoice_id: str, payload: Decision):
        return set_decision(invoice_id, payload, "REJECTED")

    @api.post("/invoices/{invoice_id}/duplicates/{match_id}/resolve", response_model=Detail)
    def resolve(invoice_id: str, match_id: int, payload: Decision):
        def operation(db, invoice):
            for row, other in candidates(db, invoice, model_data(invoice)):
                if row.id == match_id:
                    prior = row.resolution
                    row.resolution = payload.reason
                    audit(db, invoice, "DUPLICATE_REVIEWED", actor,
                          {"resolution": prior}, {"matched_id": other.id, "kind": row.kind}, payload.reason)
                    check_invoice(db, invoice, actor, change_status=invoice.status != "FLAGGED")
                    return
            raise HTTPException(404, "Duplicate finding is no longer available.")
        return mutate(invoice_id, payload, operation)

    @api.get("/invoices/{invoice_id}/audit", response_model=list[AuditRecord])
    def history_audit(invoice_id: str):
        with transaction() as db:
            get(db, invoice_id)
            events = db.scalars(select(AuditEvent).where(AuditEvent.invoice_id == invoice_id)
                                .order_by(AuditEvent.id.desc()))
            return [{field: getattr(row, field) for field in
                     ("id", "event", "actor", "timestamp", "previous", "new", "reason")} for row in events]

    @api.get("/samples/{filename}")
    def sample(filename: str):
        if not filename.startswith("T") or Path(filename).name != filename or Path(filename).suffix not in {".pdf", ".png", ".jpg"}:
            raise HTTPException(404, "Sample was not found.")
        path = ROOT / "sample_invoices" / filename
        if not path.is_file():
            raise HTTPException(404, "Sample was not found.")
        return FileResponse(path, filename=filename)

    app.include_router(api)
    dist = ROOT / "frontend" / "dist"
    if (dist / "index.html").is_file():
        app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

        @app.get("/{route:path}", include_in_schema=False)
        def frontend(route: str, _=Depends(authenticate)):
            if route.startswith("api/"):
                raise HTTPException(404, "API route was not found.")
            return FileResponse(dist / "index.html", headers={"Cache-Control": "no-cache"})
    return app

