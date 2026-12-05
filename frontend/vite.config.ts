import react from '@vitejs/plugin-react'
import { defineConfig, loadEnv } from 'vite'

// https://vite.dev/config/
export default defineConfig(({ command, mode }) => {
  const env = loadEnv(mode, process.cwd(), 'VITE_')

  // Without VITE_API_BASE_URL the app silently calls http://localhost:8000,
  // which never works for visitors. Stop a Vercel build that forgot it.
  if (command === 'build' && process.env.VERCEL === '1' && !env.VITE_API_BASE_URL) {
    throw new Error(
      'VITE_API_BASE_URL is not set. Add it in the Vercel project settings, ' +
        'for example https://<backend domain>/api/v1, then redeploy.',
    )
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
