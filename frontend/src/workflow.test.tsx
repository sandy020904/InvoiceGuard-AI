import {cleanup,fireEvent,render,screen,waitFor} from '@testing-library/react'
import {afterEach,beforeEach,describe,expect,it,vi} from 'vitest'
import {Overview,InvoiceList} from './main'
import {Upload} from './upload'
import {Review} from './review'
import type {Detail} from './types'

const fetchMock=vi.fn()
const jsonResponse=(data:unknown,status=200)=>new Response(JSON.stringify(data),{status,headers:{'Content-Type':'application/json'}})
const current={
  vendor_name:'Aster Finch Supplies', invoice_number:'AF-26001', grand_total:'120.00', currency:'GBP',
  line_items:[], evidence:[], warnings:[], currencies_seen:[],
}
const record={
  id:'abc',filename:'invoice.pdf',status:'REVIEW_REQUIRED',stage:'Ready for review',
  version:1,pages:1,created_at:'2026-04-15',current,original:current,error:null,provider:null,
  duplicates:[], checks:[],
} as unknown as Detail

beforeEach(()=>{
  fetchMock.mockReset()
  vi.stubGlobal('fetch',fetchMock)
  Object.assign(URL,{createObjectURL:vi.fn(()=> 'blob:fixture'),revokeObjectURL:vi.fn()})
})
afterEach(()=>{cleanup();vi.unstubAllGlobals()})

describe('clerk workflow',()=>{
  it('shows an empty dashboard with real counts',async()=>{
    fetchMock.mockResolvedValue(jsonResponse({total:0,review:0,approved:0,duplicates:0,flagged:0,recent:[]}))
    render(<Overview/>)
    expect(await screen.findByText('No invoices found')).toBeTruthy()
    expect(screen.getAllByText('0')).toHaveLength(5)
  })
  it('transmits history filters and shows the empty state',async()=>{
    fetchMock.mockImplementation(()=>Promise.resolve(jsonResponse({items:[],total:0,page:1,limit:15})))
    render(<InvoiceList queue/>)
    fireEvent.change(screen.getByLabelText('Vendor'),{target:{value:'Aster'}})
    fireEvent.click(screen.getByLabelText('Duplicate warning'))
    await waitFor(()=>expect(fetchMock.mock.calls.at(-1)?.[0]).toContain('duplicate=true'))
    expect(fetchMock.mock.calls.at(-1)?.[0]).toContain('vendor=Aster')
    expect(await screen.findByText('No invoices found')).toBeTruthy()
  })
  it('selects a file, shows upload progress and displays an API error',async()=>{
    fetchMock.mockResolvedValueOnce(jsonResponse({max_upload_mb:15,max_pdf_pages:10,extraction_configured:true}))
    let finish:(response:Response)=>void=()=>{}
    fetchMock.mockImplementationOnce(()=>new Promise<Response>(resolve=>{finish=resolve}))
    render(<Upload/>)
    await screen.findByText(/Up to 15 MB/)
    fireEvent.change(screen.getByLabelText('Invoice file'),{target:{files:[new File(['invoice'],'synthetic.pdf',{type:'application/pdf'})]}})
    expect(screen.getByText('synthetic.pdf')).toBeTruthy()
    const button=screen.getByRole('button',{name:'Upload and extract'}) as HTMLButtonElement
    await waitFor(()=>expect(button.disabled).toBe(false))
    fireEvent.click(button)
    expect(screen.getByRole('status').textContent).toContain('Uploading')
    finish(jsonResponse({detail:'Choose a readable PDF.'},422))
    expect((await screen.findByRole('alert')).textContent).toContain('Choose a readable PDF.')
  })
  it('renders duplicates, validation warnings and disables approval with unsaved edits',async()=>{
    const response={...record,
      checks:[{code:'total_review',field:'grand_total',status:'WARNING',severity:'REVIEW_REQUIRED',
        message:'Check tax layout manually.',expected:null,observed:null,action:'Open page one.'}],
      duplicates:[{id:7,matched_id:'def',kind:'IDENTITY',reason:'Vendor and identifier match.',resolution:null,
        status:'READY_FOR_REVIEW',filename:'matching.pdf',vendor_name:'Aster Finch Supplies',
        invoice_number:'AF-26001',invoice_date:'2026-04-15',grand_total:'120.00',currency:'GBP'}]}
    fetchMock.mockImplementation((path:string)=>Promise.resolve(jsonResponse(path.includes('/audit')?[]:response)))
    render(<Review id="abc"/>)
    expect(await screen.findByText('Identity duplicate candidate')).toBeTruthy()
    expect(screen.getByText(/Check tax layout manually/)).toBeTruthy()
    const approve=screen.getByRole('button',{name:'Approve invoice'}) as HTMLButtonElement
    expect(approve.disabled).toBe(true)
    fireEvent.change(screen.getByLabelText('Vendor name'),{target:{value:'Corrected vendor'}})
    expect(screen.getByText('Save changes to refresh checks before approval.')).toBeTruthy()
    expect((screen.getByRole('button',{name:'Save changes'}) as HTMLButtonElement).disabled).toBe(false)
    expect(approve.disabled).toBe(true)
  })
  it('requires acknowledgement and confirmation before enabling approval',async()=>{
    fetchMock.mockImplementation((path:string)=>Promise.resolve(jsonResponse(path.includes('/audit')?[]:{
      ...record, checks:[{code:'future_date',field:'invoice_date',status:'WARNING',severity:'REVIEW_REQUIRED',
        message:'Future date.',expected:null,observed:null,action:'Compare source.'}]})))
    render(<Review id="abc"/>)
    const approve=(await screen.findByRole('button',{name:'Approve invoice'})) as HTMLButtonElement
    fireEvent.click(screen.getByLabelText(/I reviewed this invoice and confirm/))
    expect(approve.disabled).toBe(true)
    fireEvent.click(screen.getByLabelText(/I reviewed the warnings/))
    expect(approve.disabled).toBe(false)
  })
})

