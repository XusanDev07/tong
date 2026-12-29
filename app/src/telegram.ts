type WebApp = {
  initData: string
  platform: string
  version: string
  colorScheme: 'light' | 'dark'
  ready(): void
  expand(): void
  isVersionAtLeast(version: string): boolean
  onEvent(name: string, run: () => void): void
  setHeaderColor(color: string): void
  setBackgroundColor(color: string): void
  setBottomBarColor?(color: string): void
  disableVerticalSwipes?(): void
  enableVerticalSwipes?(): void
  openTelegramLink(url: string): void
  HapticFeedback?: { impactOccurred(style: 'light' | 'medium'): void; notificationOccurred(type: 'success' | 'error'): void }
  Serverless?: { call(name: string, input: object, done: (error: Error | null, result: unknown) => void): void }
}
declare global {
  interface Window {
    Telegram?: { WebApp: WebApp }
    boot: { mood?: string; headline?: string[]; theme?: string }
  }
}

/** Telegram skripti kechroq yuklanadi: birinchi chizish uni kutmaydi. */
const loaded = new Promise<WebApp | null>((resolve) => {
  const started = Date.now()
  const look = () => {
    if (window.Telegram?.WebApp) resolve(window.Telegram.WebApp)
    else if (Date.now() - started > 15000) resolve(null)
    else setTimeout(look, 30)
  }
  look()
})

export const telegram = () => loaded
export const now = () => window.Telegram?.WebApp

export async function call<T>(name: string, input: object = {}): Promise<T> {
  const app = await loaded
  if (!app) throw new Error("Internet yo'q.")
  if (!app.initData || !app.Serverless) throw new Error('Ilovani Telegram ichidan oching.')
  return new Promise((resolve, reject) =>
    app.Serverless!.call(name, input, (error, result) => {
      if (!error) resolve(result as T)
      else {
        const { type, parameters } = error as { type?: string; parameters?: { code?: string } }
        const known = type === 'ENDPOINT_ERROR'
        reject(Object.assign(new Error(known ? error.message : 'Bot javob bermadi. Internetni tekshiring.'), { code: known ? parameters?.code : undefined }))
      }
    }))
}

export const tap = () => now()?.HapticFeedback?.impactOccurred('light')
