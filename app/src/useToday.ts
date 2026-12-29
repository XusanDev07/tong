import { useCallback, useEffect, useState } from 'react'
import { call } from './telegram'
import type { Today } from './types'

const KEY = 'tong:today'
type Saved = { data: Today; at: number }

export function readSaved(): Saved | null {
  try {
    const saved = JSON.parse(localStorage.getItem(KEY) ?? 'null')
    return Array.isArray(saved?.data?.tasks) && Array.isArray(saved.data.drafts) ? saved : null
  } catch {
    return null
  }
}

/** Saqlangan ma'lumot darhol, yangisi orqadan. Xatoda eskisi joyida qoladi. */
export function useToday() {
  const [saved, setSaved] = useState(readSaved)
  const [error, setError] = useState<string | null>(null)
  const [refused, setRefused] = useState(false)

  const load = useCallback(async () => {
    try {
      const next = { data: await call<Today>('today'), at: Math.floor(Date.now() / 1000) }
      setSaved(next)
      setError(null)
      try { localStorage.setItem(KEY, JSON.stringify(next)) } catch { /* xotira to'la: keyingi safar tarmoqdan */ }
      return next.data
    } catch (problem) {
      if ((problem as { code?: string }).code === 'NOT_OWNER') {
        setSaved(null)
        setRefused(true)
        return null
      }
      setError((problem as Error).message)
      return null
    }
  }, [])

  useEffect(() => {
    let timer = 0
    let tries = 0
    const run = async () => {
      const data = await load()
      if (data?.refreshing || (data && !data.mcp.at && !data.mcp.error)) {
        if (tries++ < 6) timer = window.setTimeout(run, 2500)
      }
    }
    run()
    const back = () => { if (document.visibilityState === 'visible') { tries = 0; clearTimeout(timer); run() } }
    document.addEventListener('visibilitychange', back)
    return () => { clearTimeout(timer); document.removeEventListener('visibilitychange', back) }
  }, [load])

  return { saved, error, refused, load, setSaved }
}
