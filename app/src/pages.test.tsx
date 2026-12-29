// @vitest-environment jsdom
import { act } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import type { Today } from './types'

const call = vi.fn()
vi.mock('./telegram', () => ({ call: (...args: unknown[]) => call(...args), now: () => undefined, tap: () => {}, telegram: async () => null }))
const { App } = await import('./App')
await Promise.all([import('./pages/Work'), import('./pages/Chats')])

;(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true
const at = Math.floor(Date.now() / 1000)
const draft = { id: 'd1', kind: 'message', request: 'Bekzodga yoz', targetTitle: 'Bekzod', choices: null, text: 'Salom, tayyor', sendAt: null, status: 'ready', error: null, at }
const base = {
  tasks: [{ id: 'tg:-1:5', source: 'tg', title: 'Narxni yangila', due: null, asker: 'Bekzod' }], questions: [{ id: 'tg:-1:6', source: 'tg', title: 'Qachon?', due: null, asker: 'CTO' }],
  unread: 0, mcp: { at, error: null }, agentAt: at, reading: 1, refreshing: false,
  drafts: [draft],
} as Today
const chats = { groups: [{ id: '-1', title: 'Frontend', on: false, topics: [] }, { id: '-2', title: 'Loyiha', on: false, topics: [{ id: '-2:7', title: 'Billing', on: true }] }], people: [], agentAt: at }
let answers: Record<string, unknown>
let root: Root
const text = () => document.body.textContent
const press = (label: string) => act(async () => {
  const found = [...document.querySelectorAll('button')].find((button) => button.textContent === label || button.querySelector('.row-title')?.textContent === label || button.getAttribute('aria-label') === label)
  if (!found) throw new Error(`Tugma yo'q: ${label}`)
  found.click()
  await new Promise((done) => setTimeout(done, 5))
})
const sent = (name: string) => call.mock.calls.filter(([endpoint, input]) => endpoint === name && input).map(([, input]) => input)

beforeEach(async () => {
  call.mockReset(); localStorage.clear(); window.scrollTo = () => {}
  answers = { today: base, chats, act: base, taskState: {} }
  call.mockImplementation(async (name: string) => { if (answers[name] instanceof Error) throw answers[name]; return answers[name] })
  document.body.innerHTML = '<div id="root"></div>'
  root = createRoot(document.getElementById('root')!)
  await act(async () => { root.render(<App />) })
  await act(async () => { await new Promise((done) => setTimeout(done, 20)) })
})
afterEach(() => act(async () => root.unmount()))

it('Telegram taski yopiladi, qaytariladi, xato bo\'lsa joyiga qaytadi', async () => {
  await press('Narxni yangila')
  await press('Bajarildi')
  expect(text()).not.toContain('Narxni yangila')
  await press('Qaytarish')
  expect(sent('taskState')).toEqual([{ id: 'tg:-1:5', state: 'done' }, { id: 'tg:-1:5', state: 'open' }])
  expect(text()).toContain('Narxni yangila')
  answers.taskState = new Error('Bot javob bermadi.')
  await press('Qachon?')
  await press('Javob berdim')
  expect(text()).toContain('Qachon?')
  expect(text()).toContain('Bot javob bermadi.')
})

it('tasdiq kutayotgan xabar: yuborish, tuzatish, bekor', async () => {
  await press('Xabarlar')
  expect(text()).toContain('1 ta xabar sizni kutyapti.')
  await press('Salom, tayyor')
  await press('Tuzat')
  await press('Saqla')
  await press('Salom, tayyor')
  await press('Yubor')
  expect(sent('act')).toEqual([{ draft: 'd1', do: 'edit', text: 'Salom, tayyor' }, { draft: 'd1', do: 'approve' }])
})

it('gapirish yo\'q, report so\'raladi', async () => {
  await press('Xabarlar')
  expect(text()).not.toContain('Gapirish')
  await press('Report tayyorla')
  await press('Tayyorla')
  expect(sent('act')).toEqual([{ report: '' }])
  answers.act = { drafts: [] }
  await press('Report tayyorla')
  await press('Tayyorla')
  expect(text()).toContain("Kutayotgan xabar yo'q.")
})

const names = () => [...document.querySelectorAll('.row b')].map((title) => title.textContent)

it("yig'ilgan guruh qidiruvda chiqadi, hech narsa yoqilmagan bo'lsa hammasi ko'rinadi", async () => {
  await press('Chatlar')
  const search = document.querySelector<HTMLInputElement>('.search')!
  await act(async () => {
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value')!.set!.call(search, 'front')
    search.dispatchEvent(new Event('input', { bubbles: true }))
  })
  expect(names()).toEqual(['Frontend'])
  await press('Bugun')
  answers.chats = { ...chats, groups: chats.groups.map((group) => ({ ...group, topics: [] })) }
  await press('Chatlar')
  expect(names()).toEqual(['Frontend', 'Loyiha'])
})

it('chat yoqiladi, xatoda orqaga qaytadi, guruh yoqilsa topik alohida bosilmaydi', async () => {
  await press('Chatlar')
  expect(text()).toContain("1 ta chat o'qiladi.")
  expect(names()).toEqual(['Loyiha', 'Boshqa guruhlar'])
  await press('Boshqa guruhlar1 ta')
  expect(names()).toEqual(['Loyiha', 'Boshqa guruhlar', 'Frontend'])
  await press('Frontend')
  expect(sent('chats')).toEqual([{ set: '-1', on: true }])
  expect(text()).toContain("2 ta chat o'qiladi.")
  answers.chats = new Error('Bot javob bermadi.')
  await press('Frontend')
  expect(text()).toContain("2 ta chat o'qiladi.")
  answers.chats = chats
  await press('Loyiha, hamma topigi')
  await press("LoyihaHamma topigi o'qiladi")
  await press('Billing')
  expect(sent('chats').at(-1)).toEqual({ set: '-2', on: true })
})
