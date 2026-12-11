import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Em desenvolvimento (npm run dev) os pedidos /api, /gtfs-rt e /admin vão para a API local.
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/api': 'http://localhost:8000',
      '/gtfs-rt': 'http://localhost:8000',
      '/admin': 'http://localhost:8000',
    },
  },
})
