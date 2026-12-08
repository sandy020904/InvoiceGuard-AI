import csv
import io

FIELDS = ("vendor_name", "invoice_number", "invoice_date", "due_date", "purchase_order_number",
          "currency", "subtotal", "tax_amount", "discount", "shipping", "additional_charges",
          "grand_total", "approved_at")
AMOUNTS = {"subtotal", "tax_amount", "discount", "shipping", "additional_charges", "grand_total"}


def safe_text(value):
    text = str(value) if value is not None else ""
    stripped = text.lstrip()
    if text.startswith(("\t", "\r", "\n")) or stripped.startswith(("=", "+", "-", "@", "＝", "＋", "－", "＠")):
        return "'" + text
    return text


def make_csv(records):
    output = io.StringIO(newline="")
    writer = csv.writer(output, quoting=csv.QUOTE_ALL)
    writer.writerow(FIELDS)
    for record in records:
        values = {**record.current, "approved_at": record.approved_at}
        writer.writerow([values.get(field) if field in AMOUNTS else safe_text(values.get(field))
                         for field in FIELDS])
    return output.getvalue()

