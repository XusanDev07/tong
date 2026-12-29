import { useState } from 'react'
import { TaskRow } from '../TaskRow'
import type { Task } from '../types'

export type Close = (task: Task, how: 'done' | 'dismissed') => void
type Props = { tasks: Task[]; questions: Task[]; today: string; notice: string | null; onClose: Close }

export function TodayPage({ tasks, questions, today, notice, onClose }: Props) {
  const [open, setOpen] = useState<string | null>(null)
  const row = (task: Task) => (
    <TaskRow key={task.id} task={task} today={today} question={questions.includes(task)} open={open === task.id}
      onToggle={() => setOpen(open === task.id ? null : task.id)}
      onClose={(how) => { setOpen(null); onClose(task, how) }} />
  )
  return (
    <main>
      {notice && <p className="note" role="status">{notice}</p>}
      <ul>{tasks.map(row)}</ul>
      {questions.length > 0 && <><h2>Sizdan javob kutyapti</h2><ul>{questions.map(row)}</ul></>}
    </main>
  )
}
