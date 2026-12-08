from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, StringConstraints

Short = Annotated[str, StringConstraints(max_length=300, strip_whitespace=True)]
Text = Annotated[str, StringConstraints(max_length=1000, strip_whitespace=True)]
def exact_input(value):
    if isinstance(value, (float, bool)):
        raise ValueError("Send monetary values and quantities as decimal strings.")
    return value


Money = Annotated[Decimal, Field(max_digits=20, decimal_places=6, allow_inf_nan=False),
                  BeforeValidator(exact_input)]
Layout = Literal["exclusive", "inclusive", "ambiguous"]


class Payload(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Line(Payload):
    description: Short | None = None
    quantity: Money | None = None
    unit_price: Money | None = None
    line_amount: Money | None = None
    tax_rate: Money | None = None
    adjusted: bool | None = None


class Evidence(Payload):
    field: Short
    printed: Short
    snippet: Short
    page: int | None = Field(default=None, ge=1)
    status: Literal["unavailable", "source_matched", "ai_reported", "human_confirmed"] = "unavailable"


class InvoiceData(Payload):
    vendor_name: Short | None = None
    vendor_address: Text | None = None
    vendor_tax_id: Short | None = None
    invoice_number: Short | None = None
    invoice_date: Short | None = None
    due_date: Short | None = None
    purchase_order_number: Short | None = None
    currency: Short | None = None
    subtotal: Money | None = None
    discount: Money | None = None
    shipping: Money | None = None
    additional_charges: Money | None = None
    tax_amount: Money | None = None
    grand_total: Money | None = None
    amount_due: Money | None = None
    document_type: Literal["invoice", "credit_note", "receipt", "purchase_order", "other"] | None = None
    tax_layout: Layout | None = None
    subtotal_comparable: bool | None = None
    line_items: list[Line] = Field(default_factory=list, max_length=250)
    currencies_seen: list[Short] = Field(default_factory=list, max_length=20)
    warnings: list[Short] = Field(default_factory=list, max_length=50)
    evidence: list[Evidence] = Field(default_factory=list, max_length=100)


class Check(Payload):
    code: str
    field: str
    status: Literal["PASS", "WARNING", "FAIL", "NOT_CHECKED"]
    severity: Literal["INFO", "REVIEW_REQUIRED", "BLOCKING"]
    message: str
    expected: str | None = None
    observed: str | None = None
    action: str


class Revision(Payload):
    version: int = Field(ge=1)


class Correction(Revision):
    data: InvoiceData


class Decision(Revision):
    reason: Text = Field(min_length=1)


class Approval(Revision):
    confirmed: bool
    acknowledge_warnings: bool = False


class Record(Payload):
    id: str
    filename: str
    pages: int
    created_at: str
    updated_at: str
    approved_at: str | None
    status: str
    stage: str
    error: str | None
    version: int
    current: InvoiceData | None


class ListRecord(Record):
    duplicate: bool


class MatchResult(Payload):
    id: int
    matched_id: str
    kind: str
    reason: str
    resolution: str | None
    status: str
    filename: str
    vendor_name: str | None
    invoice_number: str | None
    invoice_date: str | None
    grand_total: Money | None
    currency: str | None


class Detail(Record):
    original: InvoiceData | None
    provider: dict[str, str] | None
    checks: list[Check]
    duplicates: list[MatchResult]


class History(Payload):
    items: list[ListRecord]
    total: int
    page: int
    limit: int


class Dashboard(Payload):
    total: int
    review: int
    approved: int
    flagged: int
    duplicates: int
    recent: list[ListRecord]


class AuditRecord(Payload):
    id: int
    event: str
    actor: str
    timestamp: str
    previous: dict | None
    new: dict | None
    reason: str | None

