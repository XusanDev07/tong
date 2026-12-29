import react from '@vitejs/plugin-react'
import { fileURLToPath } from 'node:url'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react()],
  build: { target: 'es2022', assetsInlineLimit: 0 },
  resolve: process.env.VITEST ? { alias: [{ find: /^.*\/lib\/config\.js$/, replacement: fileURLToPath(new URL('../test/config.js', import.meta.url)) }] } : {},
  server: { fs: { allow: ['..'] } },
})
