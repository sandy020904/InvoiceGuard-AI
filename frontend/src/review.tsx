import {useEffect,useState} from 'react'
import {ArrowLeft, CheckCircle2, ChevronLeft, ChevronRight, FileText, Flag, RefreshCw, Save, ZoomIn, ZoomOut} from 'lucide-react'
import {json,request,useResource} from './api'
import {Badge,Feedback,Heading,readable,recordPath} from './components'
import type {Audit,Check,Data,Detail,Line,Match} from './types'

const identity = [
  ['vendor_name','Vendor name'],['vendor_address','Vendor address'],['vendor_tax_id','Vendor tax identifier'],
  ['invoice_number','Invoice number'],['invoice_date','Invoice date'],['due_date','Due date'],
  ['purchase_order_number','Purchase order number'],['currency','Currency'],
] as const
const amounts = [
  ['subtotal','Subtotal'],['tax_amount','Tax'],['discount','Discount'],['shipping','Shipping'],
  ['additional_charges','Additional charges'],['grand_total','Grand total'],['amount_due','Amount due'],
] as const
const lineFields = [['description','Description'],['quantity','Quantity'],['unit_price','Unit price'],
  ['line_amount','Line amount'],['tax_rate','Tax %']] as const
const emptyLine:Line = {description:null,quantity:null,unit_price:null,line_amount:null,tax_rate:null,adjusted:null}
const active = ['READY_FOR_REVIEW','REVIEW_REQUIRED','FLAGGED']

function Preview({record}:{record:Detail}) {
  const [page,setPage]=useState(1)
  const [zoom,setZoom]=useState(100)
  const [failed,setFailed]=useState(false)
  const base='/api'+recordPath(record.id)
  return <section className="panel document"><div className="panel-head"><div><h2><FileText size={18}/> Original document</h2><p>{record.filename}</p></div>
    <a className="button subtle" href={base+'/document'}>Download</a></div>
    <div className="preview-controls"><button className="icon-button" disabled={page<=1} aria-label="Previous page" onClick={()=>{setPage(page-1);setFailed(false)}}><ChevronLeft size={19}/></button>
      <span>Page {page} of {record.pages}</span><button className="icon-button" disabled={page>=record.pages} aria-label="Next page" onClick={()=>{setPage(page+1);setFailed(false)}}><ChevronRight size={19}/></button>
      <button className="icon-button" disabled={zoom<=75} aria-label="Zoom out" onClick={()=>setZoom(zoom-25)}><ZoomOut size={18}/></button>
      <button className="icon-button" disabled={zoom>=200} aria-label="Zoom in" onClick={()=>setZoom(zoom+25)}><ZoomIn size={18}/></button><span>{zoom}%</span></div>
    <div className="preview-pane">{failed ? <Feedback error="Preview could not be loaded."/> :
      <img src={base+'/pages/'+page} style={{width:zoom+'%'}} onError={()=>setFailed(true)} alt={'Original invoice page '+page}/>}</div>
  </section>
}

function MatchCard({item,canResolve,resolve}:{item:Match;canResolve:boolean;resolve:(reason:string)=>void}) {
  const [reason,setReason]=useState('')
  return <article className="duplicate-card"><strong>{readable(item.kind)} duplicate candidate</strong><p>{item.reason}</p>
    <p><a href={recordPath(item.matched_id)}>{item.invoice_number || item.filename}</a> · {item.vendor_name || 'Unknown vendor'} · {item.invoice_date || 'Unknown date'} · {item.currency || ''} {item.grand_total ?? 'Unknown total'} <Badge status={item.status}/></p>
    {item.resolution ? <p>Resolved: {item.resolution}</p> : canResolve && <form className="inline-form" onSubmit={e=>{e.preventDefault();if(reason.trim())resolve(reason.trim())}}>
      <label>Resolution explanation<input value={reason} maxLength={1000} onChange={e=>setReason(e.target.value)} required/></label><button disabled={!reason.trim()}>Record resolution</button>
    </form>}
  </article>
}

function AuditPanel({id,version}:{id:string;version:number}) {
  const {data,error}=useResource<Audit[]>('/invoices/'+id+'/audit?revision='+version)
  return <section className="panel padded"><h2>Audit history</h2><Feedback error={error} loading={!data && !error}/>
    {data?.map(event=><details key={event.id}><summary>{readable(event.event)} · {event.actor} · {new Date(event.timestamp).toLocaleString()}</summary>
      {event.reason && <p>{event.reason}</p>}
      {event.previous != null && <><strong>Previous</strong><pre>{JSON.stringify(event.previous,null,2)}</pre></>}
      {event.new != null && <><strong>Recorded</strong><pre>{JSON.stringify(event.new,null,2)}</pre></>}
    </details>)}
  </section>
}

function difference(a:string|null,b:string|null) {
  if(a==null || b==null) return '—'
  const decimal=/^(-?)(\d+)(?:\.(\d+))?$/
  const parts=[a,b].map(value=>decimal.exec(value))
  if(!parts[0] || !parts[1]) return '—'
  const scale=Math.max(...parts.map(part=>part?.[3]?.length ?? 0))
  const integer=(part:RegExpExecArray)=>BigInt(part[1]+part[2]+(part[3]??'').padEnd(scale,'0'))
  const delta=integer(parts[0])-integer(parts[1])
  const digits=(delta<0n?-delta:delta).toString().padStart(scale+1,'0')
  return (delta<0n?'-':'')+(scale?digits.slice(0,-scale)+'.'+digits.slice(-scale):digits)
}

export function Review({id}:{id:string}) {
  const [record,setRecord]=useState<Detail>()
  const [draft,setDraft]=useState<Data|null>(null)
  const [error,setError]=useState('')
  const [message,setMessage]=useState('')
  const [busy,setBusy]=useState(false)
  const [ack,setAck]=useState(false)
  const [confirmed,setConfirmed]=useState(false)
  const [decision,setDecision]=useState<'flag'|'reject'|''>('')
  const [reason,setReason]=useState('')
  const base='/invoices/'+id

  function apply(value:Detail) {
    setRecord(value); setDraft(value.current); setAck(false); setConfirmed(false)
  }
  useEffect(()=>{
    const controller=new AbortController()
    let timer:ReturnType<typeof setTimeout>
    function refresh() {
      request<Detail>(base,{signal:controller.signal}).then(value=>{
        if(controller.signal.aborted) return
        apply(value)
        if(value.status==='PROCESSING') timer=setTimeout(refresh,800)
      }).catch(failure=>{if(!controller.signal.aborted)setError(failure.message)})
    }
    refresh()
    return ()=>{controller.abort();clearTimeout(timer)}
  },[base])

  const dirty=JSON.stringify(draft)!==JSON.stringify(record?.current)
  const editable=!!record && active.includes(record.status)
  async function save(action:string, values:object={}, method='POST') {
    if(!record) return
    setBusy(true);setError('');setMessage('')
    try {
      const updated=await request<Detail>(base+action,json(method,{version:record.version,...values}))
      apply(updated);setDecision('');setReason('');setMessage('Invoice record updated.')
    } catch(failure) {
      const problem=failure as Error & {invoice?:Detail}
      if(problem.invoice) apply(problem.invoice)
      setError(problem.message)
    } finally {setBusy(false)}
  }

  if(!record) return <><Heading title="Invoice review"/><Feedback error={error} loading={!error}/></>
  const checks=record.checks
  const blockers=checks.filter(check=>check.severity==='BLOCKING')
  const warnings=checks.filter(check=>check.severity==='REVIEW_REQUIRED')
  const hardDuplicate=record.duplicates.some(item=>item.status==='APPROVED' && ['EXACT','IDENTITY'].includes(item.kind))
  const unresolved=record.duplicates.some(item=>!item.resolution)
  const total=checks.find(item=>item.code==='grand_total_math')
  const lock=!editable || busy
  const actionBlocked=busy || dirty
  function update<K extends keyof Data>(field:K,value:Data[K]) {
    setDraft(current=>current ? {...current,[field]:value} : null)
    setAck(false);setConfirmed(false)
  }
  function fieldChecks(field:string) {return checks.filter(check=>check.field===field)}
  function statusFor(field:keyof Data,value:string|null) {
    const evidence=draft?.evidence.filter(item=>item.field===field) || []
    if(!value) return 'Missing'
    if(value!==record?.current?.[field]) return 'Unsaved edit'
    if(fieldChecks(field).some(item=>item.status==='FAIL' && item.code.endsWith('_math'))) return 'Calculation mismatch'
    if(fieldChecks(field).some(item=>item.severity!=='INFO')) return 'Needs review'
    if(record?.original && value!==record.original[field]) return 'Human corrected'
    if(evidence.some(item=>item.status==='human_confirmed')) return 'Human confirmed'
    if(record?.status==='APPROVED') return 'Human confirmed'
    if(evidence.some(item=>item.status==='source_matched')) return 'Source text matched'
    if(fieldChecks(field).some(item=>item.status==='PASS' && item.code.endsWith('_math'))) return 'Checks passed'
    return 'Extracted — not yet reviewed'
  }
  function input(field:typeof identity[number][0]|typeof amounts[number][0], label:string) {
    const value=draft?.[field] ?? null
    return <div key={field}><label>{label}<input disabled={lock} value={value??''} onChange={e=>update(field,e.target.value||null)}
      placeholder={field.endsWith('_date')?'YYYY-MM-DD':undefined}/></label>
      <small className="field-status">{statusFor(field,value)}</small>
      {draft?.evidence.filter(item=>item.field===field && item.snippet).map((item,index)=><details key={index}>
        <summary>{item.page ? 'Page '+item.page+' · ' : ''}{readable(item.status)}</summary>
        <p>{item.snippet}</p><small>Printed value: {item.printed}</small></details>)}
    </div>
  }
  function changeLine(index:number, patch:Partial<Line>) {
    if(draft) update('line_items',draft.line_items.map((item,i)=>i===index?{...item,...patch}:item))
  }

  return <><a className="back" href="/history"><ArrowLeft size={16}/> Invoice history</a>
    <Heading title={record.current?.invoice_number || 'Invoice review'} description={record.filename} action={<Badge status={record.status}/>}/>
    <Feedback error={error || record.error || undefined}/>{message && <p role="status" className="notice">{message}</p>}
    {record.status==='PROCESSING' && <p role="status" className="notice">{record.stage}…</p>}
    <div className="review-grid"><Preview record={record}/><div className="review-detail">
    {draft && <>
      <section className="panel padded"><h2>Review summary</h2>
        <div className="counts"><span className="badge fail">{blockers.length} blocking</span><span className="badge warning">{warnings.length} warnings</span>
          <span className="badge pass">{checks.filter(item=>item.status==='PASS').length} passed</span>
          <span className="badge">{checks.filter(item=>item.status==='NOT_CHECKED').length} not checked</span>
          <span className="badge">{record.duplicates.length} duplicate candidates</span></div>
        {hardDuplicate && <p className="notice fail">An approved invoice already uses this file or invoice identity.</p>}
        {blockers.length>0 && <p className="notice fail">Resolve the blocking checks before approving.</p>}
        {unresolved && <p className="notice warning">Review the unresolved duplicate findings.</p>}
        {dirty && <p className="notice warning">Save changes to refresh checks before approval.</p>}
        {editable && !hardDuplicate && !blockers.length && !unresolved && !dirty &&
          <p>Compare the fields with the document, then confirm your review.</p>}
      </section>
      <section className="panel padded"><h2>Invoice information</h2><div className="field-grid">{identity.map(([field,label])=>input(field,label))}
        <label>Document type<select disabled={lock} value={draft.document_type??''} onChange={e=>update('document_type',e.target.value||null)}>
          <option value="">Unknown</option>{['invoice','credit_note','receipt','purchase_order','other'].map(value=>
            <option key={value} value={value} disabled={value==='invoice'&&record.original?.document_type!=='invoice'}>{readable(value)}</option>)}
        </select></label>
      </div></section>
      <section className="panel padded"><div className="section-title"><h2>Line items</h2>{editable && <button disabled={busy||draft.line_items.length>=250} onClick={()=>update('line_items',[...draft.line_items,{...emptyLine}])}>Add line item</button>}</div>
        {!draft.line_items.length ? <p>No line items found.</p> : <div className="table-scroll"><table className="line-table"><thead><tr>
          {lineFields.map(([field,label])=><th scope="col" key={field}>{label}</th>)}<th scope="col">Adjusted</th>{editable && <th scope="col">Action</th>}
        </tr></thead><tbody>{draft.line_items.map((line,index)=><tr key={index}>
          {lineFields.map(([field,label])=><td key={field}><input aria-label={`Line ${index+1} ${label}`} disabled={lock} value={line[field]??''}
            onChange={e=>changeLine(index,{[field]:e.target.value||null})}/></td>)}
          <td><input type="checkbox" aria-label={`Line ${index+1} has adjustments`} checked={line.adjusted===true} disabled={lock} onChange={e=>changeLine(index,{adjusted:e.target.checked})}/></td>
          {editable && <td><button disabled={busy} aria-label={`Remove line ${index+1}`} onClick={()=>update('line_items',draft.line_items.filter((_,i)=>i!==index))}>Remove</button></td>}
        </tr>)}</tbody></table></div>}
      </section>
      <section className="panel padded"><h2>Financial summary</h2><div className="totals">
        <div><span>Printed total</span><strong>{total?.observed ?? '—'}</strong></div>
        <div><span>Calculated total</span><strong>{total?.expected ?? '—'}</strong></div>
        <div><span>Difference</span><strong>{difference(total?.observed??null,total?.expected??null)}</strong></div>
      </div><div className="field-grid">{amounts.map(([field,label])=>input(field,label))}
        <label>Tax treatment<select disabled={lock} value={draft.tax_layout??''} onChange={e=>update('tax_layout',e.target.value||null)}>
          <option value="">Unknown</option><option value="exclusive">Tax exclusive</option><option value="inclusive">Tax inclusive</option><option value="ambiguous">Ambiguous</option>
        </select></label>
        <label>Line amounts comparable to subtotal<select disabled={lock} value={draft.subtotal_comparable==null?'':String(draft.subtotal_comparable)}
          onChange={e=>update('subtotal_comparable',e.target.value===''?null:e.target.value==='true')}>
          <option value="">Unknown</option><option value="true">Yes</option><option value="false">No</option></select></label>
      </div></section>
      <section className="panel padded"><h2>Verification checks</h2>
        {[...blockers,...warnings,...checks.filter(item=>item.severity==='INFO')].map((item:Check,index)=>
          <details className="check" key={index}><summary><Badge status={item.status}/> <strong>{readable(item.field)}</strong> · {item.message}</summary>
            <p>{item.expected!==null && <>Expected {item.expected}. </>}{item.observed!==null && <>Observed {item.observed}. </>}{item.action}</p></details>)}
      </section>
    </>}
    <section className="panel padded"><h2>Potential duplicates</h2>
      {record.duplicates.length ? record.duplicates.map(item=><MatchCard key={item.id} item={item} canResolve={editable&&!actionBlocked}
        resolve={value=>save('/duplicates/'+item.id+'/resolve',{reason:value})}/>) : <p>No matches in local invoice records.</p>}
    </section>
    {editable && <section className="panel padded actions"><h2>Review decision</h2>
      {warnings.length>0 && <label className="toggle"><input type="checkbox" disabled={actionBlocked} checked={ack} onChange={e=>setAck(e.target.checked)}/> I reviewed the warnings against the document.</label>}
      <label className="toggle"><input type="checkbox" disabled={actionBlocked} checked={confirmed} onChange={e=>setConfirmed(e.target.checked)}/> I reviewed this invoice and confirm it is ready for downstream processing.</label>
      <div className="action-row"><button disabled={!dirty||busy} onClick={()=>save('',{data:draft},'PATCH')}><Save size={17}/> Save changes</button>
        <button disabled={actionBlocked} onClick={()=>save('/validate')}><RefreshCw size={17}/> Re-run checks</button>
        <button disabled={actionBlocked} onClick={()=>setDecision('flag')}><Flag size={17}/> Flag invoice</button>
        <button disabled={actionBlocked} onClick={()=>setDecision('reject')}>Reject</button>
        <button className="primary" disabled={actionBlocked||!!blockers.length||hardDuplicate||unresolved||!confirmed||(!!warnings.length&&!ack)}
          onClick={()=>save('/approve',{confirmed,acknowledge_warnings:ack})}><CheckCircle2 size={17}/> Approve invoice</button></div>
      {decision && <form className="inline-form" onSubmit={e=>{e.preventDefault();if(reason.trim())save('/'+decision,{reason:reason.trim()})}}>
        <label>{readable(decision)} reason<input value={reason} maxLength={1000} onChange={e=>setReason(e.target.value)} required/></label>
        <button disabled={busy||!reason.trim()}>Confirm {decision}</button><button type="button" onClick={()=>setDecision('')}>Cancel</button></form>}
    </section>}
    {record.original && <section className="panel padded"><h2>Extraction details</h2><p>{record.provider?.name} · {record.provider?.model}</p>
      <details><summary>Original extracted data</summary><pre>{JSON.stringify(record.original,null,2)}</pre></details>
      <details><summary>Current reviewed data</summary><pre>{JSON.stringify(record.current,null,2)}</pre></details>
    </section>}
    <AuditPanel id={record.id} version={record.version}/></div></div>
  </>
}
