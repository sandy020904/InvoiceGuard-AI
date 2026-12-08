import {useEffect, useRef, useState} from 'react'
import {Download, FileText, Info, UploadCloud, X} from 'lucide-react'
import {request,useResource} from './api'
import {Feedback,Heading,recordPath} from './components'
import type {Config,Detail} from './types'

export function Upload() {
  const {data:config,error:configError} = useResource<Config>('/config')
  const input=useRef<HTMLInputElement>(null)
  const [file,setFile]=useState<File>()
  const [preview,setPreview]=useState('')
  const [pdfPreview,setPdfPreview]=useState<Blob>()
  const [previewing,setPreviewing]=useState(false)
  const [stage,setStage]=useState('')
  const [error,setError]=useState('')
  const [failedId,setFailedId]=useState('')
  const [dragging,setDragging]=useState(false)
  const abort=useRef<AbortController|null>(null)
  useEffect(()=>()=>abort.current?.abort(),[])
  useEffect(()=>{
    const source=pdfPreview || (file && !/\.pdf$/i.test(file.name) ? file : undefined)
    if(!source) {setPreview(''); return}
    const url = URL.createObjectURL(source)
    setPreview(url)
    return ()=>URL.revokeObjectURL(url)
  },[file,pdfPreview])
  function pick(next?:File) {
    setError(''); setFailedId('')
    setPdfPreview(undefined)
    if(next && (!/\.(pdf|png|jpe?g)$/i.test(next.name) || next.size > (config?.max_upload_mb ?? 15)*1024*1024)) {
      setFile(undefined)
      setError('Choose a PDF, PNG or JPEG within the upload limit.')
      return
    }
    setFile(next)
  }
  async function showPdf() {
    if(!file) return
    setPreviewing(true);setError('')
    try {
      const response=await fetch('/api/preview?filename='+encodeURIComponent(file.name),{
        method:'POST',body:file,headers:{'Content-Type':'application/octet-stream'},
      })
      if(!response.ok) {
        const result=await response.json().catch(()=>null)
        throw new Error(typeof result?.detail==='string'?result.detail:'Preview could not be loaded.')
      }
      setPdfPreview(await response.blob())
    } catch(failure) {
      setError((failure as Error).message)
    } finally {setPreviewing(false)}
  }
  async function upload() {
    if(!file) return
    const controller=new AbortController()
    abort.current=controller
    setError(''); setFailedId(''); setStage('Uploading')
    try {
      const {id}=await request<{id:string}>('/invoices/upload?filename='+encodeURIComponent(file.name),
        {method:'POST',body:file,headers:{'Content-Type':'application/octet-stream'},signal:controller.signal})
      setStage('Reading document')
      while(!controller.signal.aborted) {
        const detail=await request<Detail>('/invoices/'+id,{signal:controller.signal})
        if(detail.status==='PROCESSING_FAILED') {
          setFailedId(id)
          throw new Error(detail.error || 'Processing failed.')
        }
        setStage(detail.stage)
        if(detail.status!=='PROCESSING') {window.location.assign(recordPath(id)); return}
        await new Promise(resolve=>setTimeout(resolve,700))
      }
    } catch (failure) {
      if(!controller.signal.aborted) {setError((failure as Error).message); setStage('')}
    }
  }
  return <><Heading title="Upload Invoice" description="Upload a supplier invoice to extract and verify its fields."/>
    <p className="notice privacy"><Info size={20}/> Prototype: uploaded invoices may be processed by an external AI service. Use synthetic or non-sensitive documents only.</p>
    <div className="upload-grid"><section className="panel padded"><h2>Invoice document</h2>
      <div className={`dropzone ${dragging?'dragging':''}`} onDragOver={e=>{e.preventDefault();setDragging(!stage && !previewing)}} onDragLeave={()=>setDragging(false)}
        onDrop={e=>{e.preventDefault();setDragging(false);if(!stage && !previewing)pick(e.dataTransfer.files[0])}}>
        <span className="empty-icon"><UploadCloud size={25}/></span><h3>Drag and drop an invoice</h3><p>PDF, PNG, JPG or JPEG · Up to {config?.max_upload_mb ?? 15} MB · {config?.max_pdf_pages ?? 10} PDF pages</p>
        <input ref={input} hidden type="file" accept=".pdf,.png,.jpg,.jpeg" aria-label="Invoice file" onChange={e=>{pick(e.target.files?.[0]);e.target.value=''}}/>
        <button type="button" disabled={!!stage||previewing} onClick={()=>input.current?.click()}>Choose file</button>
      </div>
      {file && <div className="file-row"><FileText size={19}/><span>{file.name}</span><button className="icon-button" disabled={!!stage||previewing} aria-label="Remove file" onClick={()=>pick()}><X size={18}/></button></div>}
      <Feedback error={error || configError}/>
      {failedId && <a href={recordPath(failedId)}>Open failed invoice record</a>}
      {config && !config.extraction_configured && <p className="notice warning">Invoice extraction requires a server-side key and model configuration.</p>}
      {stage && <p className="notice" role="status">{stage}…</p>}
      <button className="primary" disabled={!file || !!stage || previewing || !config?.extraction_configured} onClick={upload}><UploadCloud size={17}/> Upload and extract</button>
    </section><section className="panel padded"><h2>{file ? 'File preview' : 'Sample invoices'}</h2>
      {file ? (preview ? <img className="upload-preview" src={preview} alt="Selected invoice preview"/> :
        <button disabled={previewing||!!stage} onClick={showPdf}>{previewing?'Rendering preview…':'Preview first page'}</button>) :
        <><p>Download a synthetic invoice to try the workflow.</p>
        {[['T01-clean.pdf','Clean digital invoice'],['T03-messy.jpg','Messy scan'],['T04-wrong-total.pdf','Incorrect grand total'],['T06-reformatted.pdf','Reformatted duplicate']].map(([name,label])=>
          <a key={name} className="sample-link" href={'/api/samples/'+name}><FileText size={18}/>{label}<Download size={17}/></a>)}</>}
    </section></div>
  </>
}

