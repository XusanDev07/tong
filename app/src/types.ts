export type Mood = 'calm' | 'late'
export type Task = {
  id: string
  source: 'mcp' | 'tg'
  key?: string | null
  title: string
  due: string | null
  status?: string | null
  priority?: string | null
  asker?: string | null
  snippet?: string | null
  link?: string | null
  firstSeen?: number
}
export type Draft = {
  id: string
  kind: 'message' | 'report'
  request: string
  targetTitle: string | null
  choices: string[] | null
  text: string | null
  sendAt: number | null
  status: 'requested' | 'ready' | 'choose' | 'approved' | 'sending' | 'sent' | 'failed'
  error: string | null
  at: number
}
export type Board = { drafts: Draft[] }
export type Today = Board & {
  tasks: Task[]
  questions: Task[]
  unread: number
  mcp: { at: number | null; error: 'auth' | 'tool' | 'http' | null }
  agentAt: number | null
  reading: number
  refreshing: boolean
}
export type Chat = { id: string; title: string; on: boolean }
export type Chats = { groups: (Chat & { topics: Chat[] })[]; people: Chat[]; agentAt: number | null }
