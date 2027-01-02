import react from '@vitejs/plugin-react'
import { defineConfig, loadEnv } from 'vite'

// https://vite.dev/config/
export default defineConfig(({ mode }) => {
  // Set ODOO_URL in frontend/.env.local to use another Odoo, such as the shared server.
  const odooUrl = loadEnv(mode, import.meta.dirname, 'ODOO_').ODOO_URL || 'http://localhost:8069'
  const odoo = { target: odooUrl, changeOrigin: true }

  return {
    plugins: [react()],
    // In development, calls to these paths go to Odoo, so the browser doesn't block them.
    server: { proxy: { '/web': odoo, '/json': odoo } },
  }
})
