/**
 * Vite config: dev server bound to 127.0.0.1; /api, /health, /ready proxied to the backend
 * (UIP_API_URL, default http://127.0.0.1:8000). Vitest runs on jsdom.
 */

import { defineConfig } from 'vitest/config';
import react from '@vitejs/plugin-react';

const api = process.env.UIP_API_URL ?? 'http://127.0.0.1:8000';

export default defineConfig({
  plugins: [react()],
  server: { host: '127.0.0.1', port: 5173, proxy: { '/api': api, '/health': api, '/ready': api } },
  test: { environment: 'jsdom' },
});
