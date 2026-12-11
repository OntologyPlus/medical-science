import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import type { IncomingMessage } from 'http'

/** 另一套前端（ai-knowledge）若仍开在同一 5173 代理上，会轮询这些路径。 */
function isForeignKnowledgeApi(req: IncomingMessage): boolean {
  const url = req.url ?? ''
  return url.startsWith('/api/knowledges') || url.startsWith('/api/knowledge-bases')
}

export default defineConfig({
  plugins: [react(), tailwindcss()],
  build: {
    rolldownOptions: {
      output: {
        codeSplitting: {
          includeDependenciesRecursively: false,
          groups: [
            { name: 'chart-renderer', test: /node_modules[/]zrender[/]/ },
            { name: 'chart-series', test: /node_modules[/]echarts[/]lib[/]chart[/]/, priority: 1 },
            { name: 'chart-components', test: /node_modules[/]echarts[/]lib[/]component[/]/, priority: 1 },
            { name: 'chart-engine', test: /node_modules[/](echarts|echarts-for-react)[/]/ },
          ],
        },
      },
    },
  },
  server: {
    proxy: {
      '/api': {
        // Use 127.0.0.1 so the proxy hits uvicorn (IPv4). localhost may resolve to
        // ::1 where another service can occupy port 8000 and return 404 for /api/*.
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
        bypass(req) {
          if (isForeignKnowledgeApi(req)) {
            return '/__foreign_api_ignored'
          }
        },
      },
    },
  },
})
