// @vitest-environment jsdom
import { act } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'

const call = vi.fn()
vi.mock('./telegram', () => ({ call: (...args: unknown[]) => call(...args), now: () => undefined, tap: () => {}, telegram: async () => null }))
const { App } = await import('./App')

;(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true
let root: Root
const open = async () => {
  document.body.innerHTML = '<div id="root"></div>'
  root = createRoot(document.getElementById('root')!)
  await act(async () => { root.render(<App />) })
  await act(async () => { await new Promise((done) => setTimeout(done, 20)) })
}
const today = { tasks: [{ id: 'mcp:DD-6', source: 'mcp', key: 'DD-6', title: 'Maxfiy ish', due: null }], unread: 0, mcp: { at: 1, error: null }, drafts: [], questions: [], agentAt: null, reading: 0, refreshing: false }
const refusal = Object.assign(new Error("Ruxsat yo'q"), { code: 'NOT_OWNER' })

beforeEach(() => { call.mockReset(); localStorage.clear(); window.scrollTo = () => {} })
afterEach(() => act(async () => root.unmount()))

it('begona odam faqat yopiq sahifani ko\'radi', async () => {
  call.mockRejectedValue(refusal)
  await open()
  expect(document.body.textContent).toContain('Bu shaxsiy bot')
  expect(document.querySelectorAll('button')).toHaveLength(0)
})

it('shu qurilmada saqlangan ma\'lumot begonaga ko\'rinmaydi va o\'chadi', async () => {
  localStorage.setItem('tong:today', JSON.stringify({ data: today, at: 1 }))
  localStorage.setItem('tong:boot', '{}')
  call.mockRejectedValue(refusal)
  await open()
  expect(document.body.textContent).not.toContain('Maxfiy ish')
  expect(localStorage.getItem('tong:today')).toBeNull()
  expect(localStorage.getItem('tong:boot')).toBeNull()
})

it('server egasini tasdiqlamaguncha hech qanday tugma yo\'q', async () => {
  call.mockReturnValue(new Promise(() => {}))
  await open()
  expect(document.querySelectorAll('button')).toHaveLength(0)
  await act(async () => root.unmount())
  call.mockRejectedValue(new Error("Internet yo'q."))
  await open()
  expect(document.body.textContent).toContain("Internet yo'q.")
  expect(document.querySelectorAll('button')).toHaveLength(0)
})

it('egasi ishlatadi, aloqa uzilsa saqlangani qoladi', async () => {
  call.mockResolvedValue(today)
  await open()
  expect(document.body.textContent).toContain('Maxfiy ish')
  await act(async () => root.unmount())
  call.mockRejectedValue(new Error('Bot javob bermadi.'))
  await open()
  expect(document.body.textContent).toContain('Maxfiy ish')
  expect(document.body.textContent).toContain('Bot javob bermadi.')
})
