import type {ReactNode} from 'react'
import {ArrowUpRight, FileText, Inbox} from 'lucide-react'
import type {RecordRow} from './types'

export const readable = (value:string) => value.toLowerCase().replaceAll('_', ' ').replace(/^./, letter => letter.toUpperCase())
export const recordPath = (id:string) => '/invoices/' + id
export const day = (value:string) => value.slice(0,10)

export function Heading({title, description, action}:{title:string;description?:string;action?:ReactNode}) {
  return <header className="heading"><div><h1>{title}</h1>{description && <p>{description}</p>}</div>{action}</header>
}
export function Badge({status}:{status:string}) {
  return <span className={`badge ${status.toLowerCase()}`}>{readable(status)}</span>
}
export function Empty({title, children}:{title:string;children?:ReactNode}) {
  return <div className="empty"><span className="empty-icon"><Inbox size={26}/></span><h3>{title}</h3>{children && <p>{children}</p>}</div>
}
export function Records({rows}:{rows:RecordRow[]}) {
  if (!rows.length) return <Empty title="No invoices found">Uploaded invoices will appear here.</Empty>
  return <div className="table-scroll"><table><thead><tr>
    {['Invoice', 'Vendor', 'Invoice date', 'Total', 'Status', 'Uploaded', ''].map((name,index)=><th key={index} scope="col">{name || <span className="sr-only">Open</span>}</th>)}
  </tr></thead><tbody>{rows.map(row=><tr key={row.id}>
    <td><a className="record-link" href={recordPath(row.id)}><FileText size={16}/>{row.current?.invoice_number || row.filename}</a></td>
    <td>{row.current?.vendor_name || '—'}</td><td>{row.current?.invoice_date || '—'}</td>
    <td>{row.current?.grand_total == null ? '—' : `${row.current.currency || ''} ${row.current.grand_total}`}</td>
    <td><Badge status={row.status}/>{row.duplicate && <span className="badge warning">Duplicate</span>}</td>
    <td>{day(row.created_at)}</td><td><a className="icon-button" href={recordPath(row.id)} aria-label={`Open ${row.filename}`}><ArrowUpRight size={17}/></a></td>
  </tr>)}</tbody></table></div>
}
export function Feedback({error, loading}:{error?:string;loading?:boolean}) {
  if(error) return <p role="alert" className="notice fail">{error}</p>
  if(loading) return <p role="status" className="notice">Loading…</p>
  return null
}

