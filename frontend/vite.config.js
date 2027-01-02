import react from '@vitejs/plugin-react'
import { defineConfig, loadEnv } from 'vite'

// https://vite.dev/config/
export default defineConfig(({ command, mode }) => {
  // Set ODOO_URL in frontend/.env.local to use another Odoo, such as the shared server.
  const odooUrl = loadEnv(mode, import.meta.dirname, 'ODOO_').ODOO_URL || 'http://localhost:8069'
  const odoo = { target: odooUrl, changeOrigin: true }

  return {
    plugins: [react()],
    // "npm run build" puts the app inside our Odoo module, which shows it at /pashumitra.
    base: command === 'build' ? '/pashumitra/static/app/' : '/',
    build: { outDir: '../backend/addons/pashumitra/static/app', emptyOutDir: true },
    // In development, calls to these paths go to Odoo, so the browser doesn't block them.
    server: { proxy: { '/web': odoo, '/json': odoo, '/odoo': odoo, '/pashumitra': odoo } }, // the last one is for the login and invoice PDFs
  }
})
