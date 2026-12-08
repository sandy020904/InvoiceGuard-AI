import {defineConfig} from '@playwright/test'
import {existsSync} from 'node:fs'
import {resolve} from 'node:path'

const root=resolve(process.cwd(),'..')
const windows=process.platform==='win32'
const localPython=windows ? '.venv/Scripts/python.exe' : '.venv/bin/python'
const python=process.env.INVOICEGUARD_TEST_PYTHON || (existsSync(resolve(root,localPython))?localPython:'python')
const port=Number(process.env.INVOICEGUARD_TEST_PORT || 8011)
const baseURL=`http://127.0.0.1:${port}`
export default defineConfig({
  testDir:'./e2e',
  workers:1,
  timeout:45_000,
  webServer:{
    command:`"${python}" -m uvicorn scripts.e2e_server:app --host 127.0.0.1 --port ${port}`,
    cwd:root,url:baseURL+'/api/health',reuseExistingServer:false,
  },
  use:{baseURL,channel:process.env.PLAYWRIGHT_CHANNEL || undefined,trace:'retain-on-failure',
    video:process.env.INVOICEGUARD_RECORD_DEMO ? {mode:'on',size:{width:1280,height:800}} : 'off',
    viewport:{width:1280,height:800}},
})
