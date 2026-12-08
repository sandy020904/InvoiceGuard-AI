import {createRoot} from 'react-dom/client'
import {ArrowRight, ClipboardCheck, FileCheck2, Files, Flag, History as HistoryIcon, LayoutDashboard, Plus, ShieldCheck, UploadCloud} from 'lucide-react'
import {useState} from 'react'
import {useResource} from './api'
import {Feedback, Heading, Records} from './components'
import {Upload} from './upload'
import {Review} from './review'
import type {Dashboard, History} from './types'
import './style.css'

const uploadLink = <a className="button primary" href="/upload"><Plus size={18}/> Upload Invoice</a>
const nav = [
  ['/', 'Overview', LayoutDashboard], ['/upload', 'Upload Invoice', UploadCloud],
  ['/queue', 'Review Queue', ClipboardCheck], ['/history', 'Invoice History', HistoryIcon],
] as const

export function Overview() {
  const {data, error} = useResource<Dashboard>('/dashboard')
  const cards = [
    ['Invoices processed', data?.total, Files, 'blue'], ['Awaiting review', data?.review, ClipboardCheck, 'amber'],
    ['Approved invoices', data?.approved, FileCheck2, 'green'], ['Potential duplicates', data?.duplicates, Files, 'violet'],
    ['Flagged invoices', data?.flagged, Flag, 'red'],
  ] as const
  return <><Heading title="Overview" description="Track invoice processing and see what needs your attention." action={uploadLink}/>
    <Feedback error={error} loading={!error && !data}/>
    {data && <><section className="metrics" aria-label="Invoice statistics">{cards.map(([label,value,Icon,color])=>
      <article className="metric" key={label}><span className={`metric-icon ${color}`}><Icon size={20}/></span><div className="metric-number">{value}</div><div className="metric-name">{label}</div></article>
    )}</section><section className="panel"><div className="panel-head"><div><h2>Recent invoices</h2><p>Latest uploads and their review status.</p></div>
    <a className="button subtle" href="/history">View history <ArrowRight size={16}/></a></div><Records rows={data.recent}/></section></>}
  </>
}

export function InvoiceList({queue=false}:{queue?:boolean}) {
  const [filters,setFilters] = useState({q:'',status:'',vendor:'',date:'',duplicate:false,issue:false})
  const [page,setPage] = useState(1)
  const query = new URLSearchParams({queue:String(queue),page:String(page)})
  for(const [key,value] of Object.entries(filters)) if(value) query.set(key,String(value))
  const {data,error} = useResource<History>('/invoices?' + query)
  function change(key:keyof typeof filters, value:string|boolean) {
    setFilters({...filters,[key]:value}); setPage(1)
  }
  return <><Heading title={queue ? 'Review Queue' : 'Invoice History'}
    description={queue ? 'Open an invoice to verify fields and resolve issues.' : 'Find previous uploads and export approved invoices.'}
    action={queue ? uploadLink : <a className="button primary" href="/api/invoices/export">Export approved CSV</a>}/>
    <section className="panel"><div className="filters">
      <label>Search<input type="search" value={filters.q} onChange={e=>change('q',e.target.value)} placeholder="Invoice number or filename"/></label>
      <label>Vendor<input value={filters.vendor} onChange={e=>change('vendor',e.target.value)} placeholder="Vendor name"/></label>
      <label>Status<select value={filters.status} onChange={e=>change('status',e.target.value)}>
        <option value="">All statuses</option>
        <option value="READY_FOR_REVIEW">Ready for review</option><option value="REVIEW_REQUIRED">Review required</option><option value="FLAGGED">Flagged</option>
        {!queue && <><option value="APPROVED">Approved</option><option value="REJECTED">Rejected</option><option value="PROCESSING">Processing</option><option value="PROCESSING_FAILED">Processing failed</option></>}
      </select></label>
      <label>Invoice date<input type="date" value={filters.date} onChange={e=>change('date',e.target.value)}/></label>
      <label className="toggle"><input type="checkbox" checked={filters.duplicate} onChange={e=>change('duplicate',e.target.checked)}/> Duplicate warning</label>
      <label className="toggle"><input type="checkbox" checked={filters.issue} onChange={e=>change('issue',e.target.checked)}/> Validation issue</label>
    </div><Feedback error={error} loading={!data && !error}/>{data && <><Records rows={data.items}/>
      {data.total > data.limit && <div className="pagination"><button disabled={page===1} onClick={()=>setPage(page-1)}>Previous</button><span>Page {page} of {Math.ceil(data.total/data.limit)}</span><button disabled={page*data.limit>=data.total} onClick={()=>setPage(page+1)}>Next</button></div>}</>}</section>
  </>
}

function App() {
  const path = window.location.pathname.replace(/\/$/, '') || '/'
  const match = path.match(/^\/invoices\/([a-f0-9]+)$/)
  return <div className="shell"><a className="skip" href="#main">Skip to content</a><aside className="sidebar">
    <a className="brand" href="/"><span className="brand-icon"><ShieldCheck size={26}/></span><span>InvoiceGuard AI<small>Invoice Processing &amp; Verification</small></span></a>
    <nav aria-label="Main navigation">{nav.map(([href,label,Icon])=><a key={href} href={href} aria-current={path===href ? 'page' : undefined}><Icon size={19}/>{label}</a>)}</nav>
    <div className="sidebar-footer"><span className="status-dot"/> Clerk workspace</div>
    </aside><main id="main"><div className="topbar"><span>Accounts workspace</span><span className="prototype">Prototype</span></div><div className="content">
    {match ? <Review id={match[1]}/> : path==='/upload' ? <Upload/> : path==='/queue' ? <InvoiceList queue/> : path==='/history' ? <InvoiceList/> : <Overview/>}
    </div></main></div>
}
const root = document.getElementById('root')
if(root) createRoot(root).render(<App/>)

