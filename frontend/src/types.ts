export type Line = {
  description: string | null
  quantity: string | null
  unit_price: string | null
  line_amount: string | null
  tax_rate: string | null
  adjusted: boolean | null
}
export type Evidence = {field:string; printed:string; snippet:string; page:number|null; status:string}
export type Data = {
  vendor_name:string|null; vendor_address:string|null; vendor_tax_id:string|null
  invoice_number:string|null; invoice_date:string|null; due_date:string|null
  purchase_order_number:string|null; currency:string|null; subtotal:string|null
  discount:string|null; shipping:string|null; additional_charges:string|null
  tax_amount:string|null; grand_total:string|null; amount_due:string|null
  document_type:string|null; tax_layout:string|null; subtotal_comparable:boolean|null
  line_items:Line[]; evidence:Evidence[]; warnings:string[]; currencies_seen:string[]
}
export type RecordRow = {
  id:string; filename:string; status:string; stage:string; error:string|null; version:number
  created_at:string; pages:number; current:Data|null; duplicate?:boolean
}
export type Check = {
  code:string; field:string; status:string; severity:string; message:string
  expected:string|null; observed:string|null; action:string
}
export type Match = {
  id:number; matched_id:string; kind:string; reason:string; resolution:string|null; status:string
  filename:string; vendor_name:string|null; invoice_number:string|null; invoice_date:string|null
  grand_total:string|null; currency:string|null
}
export type Detail = RecordRow & {original:Data|null; checks:Check[]; duplicates:Match[]; provider:{name:string;model:string}|null}
export type Audit = {id:number;event:string;actor:string;timestamp:string;reason:string|null;previous:unknown;new:unknown}
export type Dashboard = {total:number;review:number;approved:number;duplicates:number;flagged:number;recent:RecordRow[]}
export type History = {items:RecordRow[];total:number;page:number;limit:number}
export type Config = {max_upload_mb:number;max_pdf_pages:number;extraction_configured:boolean}

