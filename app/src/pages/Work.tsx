import { useState } from 'react'
import { localDate, localTime, whenLabel } from '../../../tgcloud/lib/time.js'
import { ASKS, isPending, PENDING } from '../board'
import type { Board, Draft } from '../types'

export type Change = (input: object) => Promise<boolean>
type Props = { board: Board; today: string; away: boolean; onChange: Change }

const when = (at: number, today: string) => {
  const day = localDate(at)
  return `${day === today ? 'Bugun' : day.split('-').reverse().slice(0, 2).join('.')}, soat ${localTime(at)}`
}
const DRAFT: Record<Draft['status'], string> = {
  requested: 'Tayyorlanyapti', ready: 'Tasdiq kutyapti', choose: 'Kimga?', approved: 'Yuborilyapti', sending: 'Yuborilyapti', sent: 'Yuborildi', failed: 'Ketmadi',
}
/** Matn yoziladigan joy: tuzatish va report uchun bitta */
function Editor({ label, start = '', save, empty, onSave, onCancel }: { label: string; start?: string; save: string; empty?: boolean; onSave(text: string): void; onCancel(): void }) {
  const [text, setText] = useState(start)
  return (
    <div className="row-edit">
      <textarea autoFocus aria-label={label} placeholder={label} value={text} onChange={(event) => setText(event.target.value)} />
      <div className="actions">
        <button className="button main" disabled={!empty && !text.trim()} onClick={() => onSave(text)}>{save}</button>
        <button className="button" onClick={onCancel}>Bekor</button>
      </div>
    </div>
  )
}

export default function WorkPage({ board, today, away, onChange }: Props) {
  const { drafts } = board
  const [open, setOpen] = useState<string | null>(null)
  const [editing, setEditing] = useState(false)
  const show = (id: string | null) => { setOpen(id); setEditing(false) }
  const run = async (input: object) => { if (await onChange(input)) show(null) }
  const row = (id: string, title: string, left: string, right: string, waits: boolean, body: () => React.ReactNode) => (
    <li className={open === id ? 'row open' : 'row'} key={id}>
      <button className="row-head" aria-expanded={open === id} onClick={() => show(open === id ? null : id)}>
        <span className="row-title">{title}</span>
        <span className="row-meta"><span>{left}</span><span className={waits ? 'due ask' : 'due'}>{right}</span></span>
      </button>
      {open === id && body()}
    </li>
  )

  const draftRow = (draft: Draft) => {
    const act = (step: string, more = {}) => run({ draft: draft.id, do: step, ...more })
    const name = draft.kind === 'report' ? 'Daily report' : draft.text ?? draft.request
    const status = draft.status === 'approved' && away ? 'Kompyuter kutilyapti' : draft.status === 'sent' && draft.sendAt ? 'Rejalandi' : DRAFT[draft.status]
    return row(draft.id, name, draft.targetTitle ? `Kimga: ${draft.targetTitle}` : when(draft.at, today), status, ASKS.includes(draft.status), () => editing
      ? <Editor label="Xabar matni" start={draft.text ?? ''} save="Saqla" onSave={(text) => act('edit', { text })} onCancel={() => setEditing(false)} />
      : (
        <div className="row-body">
          {draft.text && draft.kind === 'report' && <blockquote className="long">{draft.text}</blockquote>}
          {draft.error && <p>{draft.error}</p>}
          {draft.sendAt && draft.status !== 'failed' && <p className="muted">{draft.status === 'ready' ? 'Tasdiqlasangiz ' : 'Vaqti: '}{whenLabel(draft.sendAt, Date.now() / 1000)}{draft.status === 'ready' && ' ketadi'}.</p>}
          <div className="actions">
            {draft.status === 'ready' && <button className="button main" onClick={() => act('approve')}>Yubor</button>}
            {draft.status === 'choose' && draft.choices?.map((title, choice) => <button className="button" key={choice} onClick={() => act('pick', { choice })}>{title}</button>)}
            {draft.status === 'failed' && <button className="button main" onClick={() => act('retry')}>Qayta urin</button>}
            {(draft.status === 'ready' || draft.status === 'approved') && <button className="button" onClick={() => setEditing(true)}>Tuzat</button>}
            {draft.status !== 'sending' && <button className="button" onClick={() => act('cancel')}>{draft.status === 'sent' ? 'Yop' : 'Bekor'}</button>}
          </div>
        </div>
      ))
  }

  const rank = (item: Draft) => (ASKS.includes(item.status) ? 0 : PENDING.includes(item.status) ? 1 : item.status === 'failed' ? 2 : 3)
  const moving = [...drafts].sort((a, b) => rank(a) - rank(b) || b.at - a.at)
  return (
    <main>
      {away && isPending(board) && <p className="note" role="status">Kompyuterda Claude ochilganda davom etadi.</p>}
      <ul>{moving.map(draftRow)}</ul>
      <h2>Daily report</h2>
      {open === 'report'
        ? <div className="edge"><Editor label="Muammo bo'ldimi? Bo'lmasa bo'sh qoldiring" save="Tayyorla" empty onSave={(report) => run({ report })} onCancel={() => show(null)} /></div>
        : <><p className="note">Kecha qilganlaringiz commit va tasklardan yig'iladi.</p><div className="edge"><button className="button" onClick={() => show('report')}>Report tayyorla</button></div></>}
    </main>
  )
}
