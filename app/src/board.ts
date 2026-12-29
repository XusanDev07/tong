import type { Board, Chats } from './types'

export const ASKS = ['ready', 'choose']
export const PENDING = ['requested', 'approved', 'sending']

/** Egasining qarorini kutayotganlari */
export const asksOf = ({ drafts }: Board) => drafts.filter((item) => ASKS.includes(item.status)).length
/** O'zi o'zgarishi kutilayotgani bor: ro'yxat yangilanib turadi */
export const isPending = ({ drafts }: Board) => drafts.some((item) => PENDING.includes(item.status))

export const readingOf = (chats: Chats) =>
  chats.people.length + chats.groups.reduce((sum, group) => sum + (group.on ? 1 : group.topics.filter((topic) => topic.on).length), 0)

export function workHeadline(board: Board) {
  const asks = asksOf(board)
  if (asks) return `${asks} ta xabar sizni kutyapti.`
  if (isPending(board)) return 'Tayyorlanyapti.'
  const failed = board.drafts.filter((item) => item.status === 'failed').length
  return failed ? `${failed} ta xabar ketmadi.` : "Kutayotgan xabar yo'q."
}
