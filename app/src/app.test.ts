import { readdirSync, readFileSync } from 'node:fs'
import { gzipSync } from 'node:zlib'
import { describe, expect, it } from 'vitest'
import { matches } from './search'

const css = readFileSync(new URL('./tokens.css', import.meta.url), 'utf8')
const color = (name: string, from = css) => from.match(new RegExp(`--${name}: (#[0-9a-f]{6})`))![1]
const dark = css.slice(css.indexOf("[data-theme='dark']"))
const light = (hex: string) => {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255).map((v) => (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4))
  return 0.2126 * r + 0.7152 * g + 0.0722 * b
}
const contrast = (a: string, b: string) => {
  const [high, low] = [light(a), light(b)].sort((x, y) => y - x)
  return (high + 0.05) / (low + 0.05)
}
const suns = [...css.matchAll(/--sun: (#[0-9a-f]{6})/g)].map((found) => found[1])

describe('kontrast kamida 4.5', () => {
  const ink = color('ink'), paper = color('paper')
  it.each([
    ['laym', ink, color('lime')], ['laym quyosh', ink, suns[0]],
    ['marjon', ink, color('coral')], ['marjon quyosh', ink, suns[1]],
    ['matn kunduzi', ink, paper], ['xira kunduzi', color('muted'), paper],
    ['matn tunda', paper, color('sheet', dark)], ['xira tunda', color('muted', dark), color('sheet', dark)],
  ])('%s', (_, text, back) => expect(contrast(text, back)).toBeGreaterThanOrEqual(4.5))
})

it("o' ning uch xil yozilishi bir xil topiladi", () => {
  for (const title of ["O'zbek", 'Oʻzbek', 'O‘zbek']) for (const query of ["o'z", 'oʻz', 'o‘Z ']) expect(matches(title, query)).toBe(true)
  expect(matches('Billing', "o'z")).toBe(false)
})

it('JS va CSS 90 KB dan oshmaydi (gzip)', () => {
  const dir = new URL('../dist/assets/', import.meta.url)
  const size = readdirSync(dir).filter((name) => /\.(js|css)$/.test(name)).reduce((sum, name) => sum + gzipSync(readFileSync(new URL(name, dir))).length, 0)
  expect(size).toBeGreaterThan(1000)
  expect(size).toBeLessThan(90 * 1024)
})
