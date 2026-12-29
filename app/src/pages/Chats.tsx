import { BOT } from '../../../tgcloud/lib/config.js'
import { useEffect, useState } from 'react'
import { matches } from '../search'
import { call, tap } from '../telegram'
import type { Chat, Chats } from '../types'

type Props = { chats: Chats | null; onChange(change: (old: Chats | null) => Chats | null): void; onError(text: string): void }

const withSwitch = (chats: Chats, id: string, on: boolean): Chats => {
  const flip = <T extends Chat>(chat: T) => (chat.id === id ? { ...chat, on } : chat)
  return { ...chats, groups: chats.groups.map((group) => ({ ...flip(group), topics: group.topics.map(flip) })) }
}
type Group = Chats['groups'][number]
const usedIn = (chats: Chats) => chats.groups.filter((group) => group.on || group.topics.some((topic) => topic.on)).map((group) => group.id)

export default function ChatsPage({ chats, onChange, onError }: Props) {
  const [query, setQuery] = useState('')
  const [open, setOpen] = useState<string[]>([])
  const [rest, setRest] = useState(false)
  // Yoqilganlari ko'rinib turadi. Faqat sahifa ochilganda ajratiladi: bosganda qator boshqa joyga sakrab ketmasin
  const [used, setUsed] = useState(() => chats && usedIn(chats))
  useEffect(() => {
    call<Chats>('chats').then((next) => { setUsed(usedIn(next)); onChange(() => next) }, (error: Error) => onError(error.message))
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  const flip = async (chat: Chat) => {
    tap()
    onChange((old) => old && withSwitch(old, chat.id, !chat.on))
    try {
      await call('chats', { set: chat.id, on: !chat.on })
    } catch (error) {
      onChange((old) => old && withSwitch(old, chat.id, chat.on))
      onError((error as Error).message)
    }
  }
  if (!chats) return <main><p className="note">Guruhlar olinyapti.</p></main>
  const searching = query.trim() !== ''
  const row = (group: Group) => {
    const named = matches(group.title, query)
    const topics = named ? group.topics : group.topics.filter((topic) => matches(topic.title, query))
    const some = group.topics.filter((topic) => topic.on).length
    const shown = open.includes(group.id) || (searching && !named)
    const about = group.on ? "Hamma topigi o'qiladi" : some ? `${some} ta topigi o'qiladi` : `${group.topics.length} ta topik`
    return (
      <li className="row" key={group.id}>
        {group.topics.length > 0 ? (
          <div className="pick split">
            <button aria-expanded={shown} onClick={() => setOpen(shown ? open.filter((id) => id !== group.id) : [...open, group.id])}>
              <b>{group.title}</b><small className="muted">{about}</small>
            </button>
            <button role="switch" aria-checked={group.on} aria-label={`${group.title}, hamma topigi`} onClick={() => flip(group)}><span className="switch" /></button>
          </div>
        ) : (
          <button className="pick" role="switch" aria-checked={group.on} onClick={() => flip(group)}><b>{group.title}</b><span className="switch" /></button>
        )}
        {shown && topics.map((topic) => (
          <button className="pick topic" role="switch" key={topic.id} aria-checked={group.on || topic.on} aria-disabled={group.on} onClick={() => !group.on && flip(topic)}>
            <b>{topic.title}</b><span className="switch" />
          </button>
        ))}
      </li>
    )
  }
  const main = chats.groups.filter((group) => used?.includes(group.id))
  const others = chats.groups.filter((group) => !used?.includes(group.id))
  const found = [...main, ...others].filter((group) => matches(group.title, query) || group.topics.some((topic) => matches(topic.title, query)))
  // Hali hech narsa yoqilmagan bo'lsa yig'ilmaydi: tanlash uchun hammasi kerak
  const folds = !searching && main.length > 0 && others.length > 0

  return (
    <main>
      <p className="note">Faqat yoqqanlaringiz o'qiladi. Sizga aytilgan ish bo'lsa, Bugun sahifasiga tushadi.</p>
      {chats.groups.length > 0 && (
        <input className="search" type="search" placeholder="Guruh yoki topik" aria-label="Guruh yoki topik qidirish" value={query} onChange={(event) => setQuery(event.target.value)} />
      )}
      <ul>
        {(folds ? main : found).map(row)}
        {folds && (
          <li className="row">
            <button className="pick" aria-expanded={rest} onClick={() => setRest(!rest)}><b>Boshqa guruhlar</b>
              <small className="fold muted">{others.length} ta<svg aria-hidden="true" width="14" height="14" viewBox="0 0 14 14" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round"><path d="M2.5 5 7 9.5 11.5 5" /></svg></small>
            </button>
          </li>
        )}
        {folds && rest && others.map(row)}
      </ul>
      {!chats.groups.length && <p className="note">Guruhlar ro'yxati kompyuterda Claude ochilganda keladi.</p>}
      {chats.groups.length > 0 && !found.length && <p className="note">Bunday guruh yo'q. Nomini boshqacha yozib ko'ring.</p>}
      <h2>Shaxsiy chatlar</h2>
      {chats.people.length > 0 && <ul>{chats.people.map((person) => <li className="row pick" key={person.id}><b>{person.title}</b></li>)}</ul>}
      <p className="note">Ularni Telegram'ning o'zida tanlaysiz: Sozlamalar, keyin Chatbotlar, @{BOT}.</p>
    </main>
  )
}
