import { lazy, Suspense, useEffect, useRef, useState } from 'react'
import { MCP_NAME } from '../../tgcloud/lib/config.js'
import { headlineOf, moodOf, sortTasks } from '../../tgcloud/lib/day.js'
import { localDate, localTime } from '../../tgcloud/lib/time.js'
import { Field } from './Field'
import { TodayPage } from './pages/Today'
import { asksOf, isPending, readingOf, workHeadline } from './board'
import { call, now, telegram } from './telegram'
import type { Board, Chats, Mood, Task, Today } from './types'
import { useToday } from './useToday'

const loadChats = () => import('./pages/Chats')
const loadWork = () => import('./pages/Work')
const ChatsPage = lazy(loadChats)
const WorkPage = lazy(loadWork)

type Page = 'today' | 'chats' | 'work'
const PAGES: [Page, string][] = [['today', 'Bugun'], ['chats', 'Chatlar'], ['work', 'Xabarlar']]
const COLOR: Record<Mood, string> = { calm: '#c6f648', late: '#fd8358' }
const DAYS = ['Yakshanba', 'Dushanba', 'Seshanba', 'Chorshanba', 'Payshanba', 'Juma', 'Shanba']
const MONTHS = ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr']

const dateLine = (day: string) => {
  const date = new Date(day)
  return `${DAYS[date.getUTCDay()]}, ${date.getUTCDate()}-${MONTHS[date.getUTCMonth()]}`
}

export function noticeOf(data: Today | undefined, error: string | null, savedAt: number | undefined): string | null {
  if (error) return savedAt ? `${error} Bu ${localTime(savedAt)} dagi holat.` : error
  if (!data) return null
  const since = data.mcp.at ? ` Bu ${localTime(data.mcp.at)} dagi holat.` : ''
  if (data.mcp.error === 'auth') return `MCP tokeni ishlamadi. Kompyuterda yangisini kiriting.${since}`
  if (data.mcp.error) return `${MCP_NAME} javob bermadi.${since}`
  return null
}

export function App() {
  const { saved, error, refused, load, setSaved } = useToday()
  const [page, setPage] = useState<Page>('today')
  const [closed, setClosed] = useState<string[]>([])
  const [chats, setChats] = useState<Chats | null>(null)
  const [toast, setToast] = useState<{ text: string; undo?: () => void } | null>(null)
  const timer = useRef(0)

  const data = saved?.data
  const today = localDate(Date.now() / 1000)
  const tasks: Task[] = sortTasks(data?.tasks ?? [], today).filter((task: Task) => !closed.includes(task.id))
  const mood = moodOf(tasks, today) as Mood
  const loading = !data || (!data.mcp.at && !data.mcp.error)
  const headline = loading ? 'Tasklar olinyapti.' : headlineOf(tasks, today).join('\n')
  const reading = chats ? readingOf(chats) : data?.reading ?? 0
  // Agent daqiqada bir ko'rinadi: uch daqiqa jim bo'lsa, kompyuterda Claude yopiq
  const away = !data?.agentAt || Date.now() / 1000 - data.agentAt > 180

  const say = (text: string, undo?: () => void) => {
    clearTimeout(timer.current)
    setToast({ text, undo })
    timer.current = window.setTimeout(() => setToast(null), undo ? 5000 : 2500)
  }
  const setBoard = (next: Board) => setSaved((old) => old && { ...old, data: { ...old.data, ...next } })

  useEffect(() => {
    telegram().then((app) => {
      if (!app) return
      const theme = () => { document.documentElement.dataset.theme = app.colorScheme }
      if (app.initData) { theme(); app.onEvent('themeChanged', theme) }
      app.ready()
      app.expand()
    })
    const idle = window.setTimeout(() => { loadChats(); loadWork() }, 600)
    return () => { clearTimeout(idle); clearTimeout(timer.current) }
  }, [])

  useEffect(() => {
    let live = true
    telegram().then((app) => {
      if (!live) return
      const theme = document.documentElement.dataset.theme
      if (app?.isVersionAtLeast('6.9')) app.setHeaderColor(COLOR[mood])
      if (app?.isVersionAtLeast('7.10')) app.setBottomBarColor?.(theme === 'dark' ? '#1e221b' : '#f7f7f1')
      if (!loading) try { localStorage.setItem('tong:boot', JSON.stringify({ mood, headline: headline.split('\n'), theme })) } catch { /* ixtiyoriy */ }
    })
    return () => { live = false }
  }, [mood, headline, loading])

  // Begona ochsa, shu qurilmada qolgan nusxa ham o'chadi
  useEffect(() => { if (refused) try { localStorage.clear() } catch { /* ixtiyoriy */ } }, [refused])

  const go = (next: Page) => { setPage(next); window.scrollTo(0, 0) }
  const closeTask = (task: Task, how: 'done' | 'dismissed') => {
    setClosed((old) => [...old, task.id])
    now()?.HapticFeedback?.notificationOccurred('success')
    const back = () => setClosed((old) => old.filter((id) => id !== task.id))
    const save = (state: string) => call('taskState', { id: task.id, state })
    const sent = save(how).catch((problem: Error) => { back(); say(problem.message) })
    say(how === 'done' ? 'Yopildi.' : 'Olib tashlandi.', () => { back(); sent.then(() => save('open')).then(load).catch((problem: Error) => say(problem.message)) })
  }
  const change = async (input: object) => {
    try {
      setBoard(await call<Board>('act', input))
      return true
    } catch (problem) {
      say((problem as Error).message)
      return false
    }
  }

  // Kutilayotgan narsa bor ekan, ro'yxat o'zi yangilanadi. Kompyuter o'chiq bo'lsa sekinroq.
  const pending = Boolean(data && isPending(data))
  const pace = away ? 15000 : 2500
  useEffect(() => {
    if (!pending) return
    const poll = setInterval(() => { if (document.visibilityState === 'visible') call<Board>('act').then(setBoard, () => {}) }, pace)
    return () => clearInterval(poll)
  }, [pending, pace]) // eslint-disable-line react-hooks/exhaustive-deps

  // Server egasini tasdiqlamaguncha ilovaning o'zi ham chizilmaydi
  if (refused) return <Closed headline="Bu shaxsiy bot." note="Undan faqat egasi foydalanadi." />
  if (!data) return <Closed headline={error ? 'Ochilmadi.' : ''} note={error} />

  return (
    <>
      {page === 'today' && <Field mood={mood} headline={headline} top={dateLine(today)} />}
      {page === 'chats' && <Field low mood={mood} headline={reading ? `${reading} ta chat o'qiladi.` : "Hech qaysi chat o'qilmaydi."} />}
      {page === 'work' && <Field low mood={mood} headline={workHeadline(data)} />}
      <Suspense fallback={<main />}>
        {page === 'today' && <TodayPage tasks={tasks} questions={data.questions.filter((item) => !closed.includes(item.id))} today={today}
          notice={noticeOf(data, error, saved?.at)} onClose={closeTask} />}
        {page === 'chats' && <ChatsPage chats={chats} onChange={setChats} onError={say} />}
        {page === 'work' && <WorkPage board={data} today={today} away={away} onChange={change} />}
      </Suspense>
      {toast && <div className="toast" role="status"><span>{toast.text}</span>{toast.undo && <button onClick={() => { toast.undo!(); setToast(null) }}>Qaytarish</button>}</div>}
      <nav className="dock">
        <div className="tabs">
          {PAGES.map(([id, label]) => <button key={id} className="tab" aria-current={page === id ? 'page' : undefined} onClick={() => { go(id); if (id === 'today' && page !== id) load() }}><span>{label}{id === 'work' && page !== id && asksOf(data) > 0 && <i className="dot" aria-label="Qaroringiz kutilyapti" />}</span></button>)}
        </div>
      </nav>
    </>
  )
}

function Closed({ headline, note }: { headline: string; note: string | null }) {
  return <><Field mood="calm" headline={headline} />{note && <main><p className="note" role="status">{note}</p></main>}</>
}
