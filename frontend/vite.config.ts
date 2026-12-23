import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    // The API has no CORS, so the browser talks to Vite and Vite forwards to it.
    // `vite preview` reuses this proxy; in Docker the API is at http://api:8000, not localhost.
    proxy: { '/api': { target: process.env.API_URL ?? 'http://localhost:8000', rewrite: (p) => p.replace(/^\/api/, '') } },
  },
})
