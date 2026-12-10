import react from '@vitejs/plugin-react'
import { defineConfig, loadEnv } from 'vite'

// https://vite.dev/config/
export default defineConfig(({ command, mode }) => {
  if (command === 'build' && process.env.VERCEL === '1') {
    const apiBase = loadEnv(mode, process.cwd(), 'VITE_').VITE_API_BASE_URL
    const apiUrl = URL.parse(apiBase ?? '')
    const hostname = apiUrl?.hostname.replace(/\.$/, '') ?? ''
    const loopback = hostname === 'localhost' || hostname.endsWith('.localhost') ||
      hostname.startsWith('127.') || hostname === '[::1]'

    if (!apiUrl || apiUrl.protocol !== 'https:' || loopback ||
        !apiUrl.pathname.replace(/\/$/, '').endsWith('/api/v1') ||
        apiUrl.username || apiUrl.password || apiUrl.search || apiUrl.hash) {
      throw new Error('Set VITE_API_BASE_URL in the Vercel frontend project to the public HTTPS Django API URL ending in /api/v1. Redeploy the frontend after saving it.')
    }
  }

  return {
    plugins: [react()],
    server: {
      host: '0.0.0.0',
      port: 5173,
      allowedHosts: true,
    },
    preview: {
      host: '0.0.0.0',
      port: 5173,
      allowedHosts: true,
    },
  }
})
