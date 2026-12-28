import { svelte } from '@sveltejs/vite-plugin-svelte'
export default {
  plugins: [svelte()],
  worker: { format: 'es' },
  build: { target: 'chrome120', chunkSizeWarningLimit: 1500 },
  server: { proxy: { '/api': 'http://127.0.0.1:8765', '/tiles': 'http://127.0.0.1:8765' } },
}
