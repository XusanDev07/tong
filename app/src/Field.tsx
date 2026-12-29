import { useEffect, useRef, useState } from 'react'
import type { Mood } from './types'

// Quyosh soat bilan yuradi: 06:00 va 20:00 da ufqda, 13:00 da eng baland
const drop = () => {
  const hour = ((Date.now() / 3600_000 + 5) % 24)
  const height = Math.sin(((hour - 6) / 14) * Math.PI)
  return hour < 6 || hour > 20 ? '100%' : `${Math.round(78 - height * 60)}%`
}

export function Field({ mood, headline, top, low }: { mood: Mood; headline: string; top?: string; low?: boolean }) {
  const [under, setUnder] = useState<Mood>(mood)
  const first = useRef(true)
  useEffect(() => {
    if (first.current) { first.current = false; return }
    const timer = setTimeout(() => setUnder(mood), 320)
    return () => clearTimeout(timer)
  }, [mood])
  return (
    <header className={low ? 'field low' : 'field'} data-mood={mood}>
      {under !== mood && <div className="field-paint" data-mood={under} />}
      <div key={mood} className={under !== mood ? 'field-paint enter' : 'field-paint'}>
        {!low && <div className="sun" style={{ '--sun-drop': drop() } as React.CSSProperties} />}
      </div>
      <div key={`text-${mood}`} className={under !== mood ? 'field-text enter' : 'field-text'}>
        {top && <p>{top}</p>}
        <h1>{headline}</h1>
      </div>
    </header>
  )
}
