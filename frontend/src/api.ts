import {useEffect, useState} from 'react'

export async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch('/api' + path, options)
  if (!response.ok) {
    const body = await response.json().catch(() => null)
    const detail = body?.detail
    const message = typeof detail === 'string' ? detail : Array.isArray(detail)
      ? detail.map(item => `${item.loc.slice(1).join('.')}: ${item.msg}`).join(' • ')
      : 'The request could not be completed.'
    throw Object.assign(new Error(message), {invoice:body?.invoice})
  }
  return response.json() as Promise<T>
}

export function json(method:string, value:object): RequestInit {
  return {method, headers:{'Content-Type':'application/json'}, body:JSON.stringify(value)}
}

export function useResource<T>(path:string) {
  const [state, setState] = useState<{path:string; data?:T; error?:string}>({path})
  useEffect(() => {
    const controller = new AbortController()
    request<T>(path, {signal:controller.signal}).then(data => setState({path, data})).catch(error => {
      if (!controller.signal.aborted) setState({path, error:error.message})
    })
    return () => controller.abort()
  }, [path])
  return state.path === path ? state : {path}
}

