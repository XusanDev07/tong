import { MCP_NAME } from '../../tgcloud/lib/config.js'
import { dueLabel } from '../../tgcloud/lib/time.js'
import { now } from './telegram'
import type { Task } from './types'

type Props = { task: Task; today: string; open: boolean; question?: boolean; onToggle(): void; onClose(how: 'done' | 'dismissed'): void }

export function TaskRow({ task, today, open, question, onToggle, onClose }: Props) {
  const when = !task.due ? '' : task.due < today ? ' late' : task.due === today ? ' now' : ''
  return (
    <li className={open ? 'row open' : 'row'}>
      <button className="row-head" aria-expanded={open} onClick={onToggle}>
        <span className="row-title">{task.title}</span>
        <span className="row-meta">
          <span>{task.key ?? task.asker}</span>
          {!question && <span className={`due${when}`}>{dueLabel(task.due, today)}</span>}
        </span>
      </button>
      {open && (
        <div className="row-body">
          {task.snippet && <blockquote>{task.source === 'mcp' && task.asker ? `${task.asker}: ` : ''}{task.snippet}</blockquote>}
          {task.source === 'mcp' && <p className="muted">{task.status ?? "Holati ko'rsatilmagan"}. Holatni {MCP_NAME}'da o'zgartirasiz.</p>}
          {(task.link || task.source === 'tg') && (
            <div className="actions">
              {task.source === 'tg' && <button className="button main" onClick={() => onClose('done')}>{question ? 'Javob berdim' : 'Bajarildi'}</button>}
              {task.source === 'tg' && <button className="button" onClick={() => onClose('dismissed')}>{question ? 'Kerak emas' : 'Task emas'}</button>}
              {task.link && <button className="button" onClick={() => now()?.openTelegramLink(task.link!)}>Xabarni och</button>}
            </div>
          )}
        </div>
      )}
    </li>
  )
}
