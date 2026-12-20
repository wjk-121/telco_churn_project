import test from 'node:test'
import assert from 'node:assert/strict'
import { createHttpClient } from '../http.ts'
import { createSetupApi } from '../setup.ts'

test('setup api maps status and first super-admin creation endpoints', async () => {
  const calls: Array<{ url: string; method: string; body?: string }> = []
  const fetcher = async (url: string | URL | Request, init?: RequestInit) => {
    calls.push({ url: String(url), method: init?.method ?? 'GET', body: init?.body as string | undefined })
    const data = String(url).endsWith('/status')
      ? { needsInitialization: true, localAllowed: true, message: '请设置超级管理员' }
      : { userId: 8, username: '13800000000', message: '初始化完成' }
    return new Response(JSON.stringify({ code: 200, message: 'success', data, traceId: 't' }), {
      status: 200,
      headers: { 'content-type': 'application/json' },
    })
  }
  const api = createSetupApi(createHttpClient({ baseUrl: '/api', fetcher }))

  const status = await api.status()
  const result = await api.createSuperAdmin({
    name: '运维管理员',
    phone: '13800000000',
    password: 'Test1234!',
    confirmPassword: 'Test1234!',
  })

  assert.equal(status.localAllowed, true)
  assert.equal(result.userId, 8)
  assert.deepEqual(calls.map(call => `${call.method} ${call.url}`), [
    'GET /api/setup/status',
    'POST /api/setup/super-admin',
  ])
  assert.deepEqual(JSON.parse(calls[1].body ?? '{}'), {
    name: '运维管理员',
    phone: '13800000000',
    password: 'Test1234!',
    confirmPassword: 'Test1234!',
  })
})
