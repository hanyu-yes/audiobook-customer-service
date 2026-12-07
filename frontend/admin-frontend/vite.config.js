import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
  plugins: [vue()],
  server: {
    host: '0.0.0.0',
    port: 5181,
    proxy: {
      // customer-service:8010（含 WebSocket）
      '/cs-api': {
        target: 'http://127.0.0.1:8010',
        changeOrigin: true,
        ws: true,
        rewrite: (path) => path.replace(/^\/cs-api/, ''),
      },
      // ai-service:8011（管理后台：指标 / 轨迹 / 知识库）
      '/ai-api': {
        target: 'http://127.0.0.1:8011',
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/ai-api/, ''),
      },
    },
  },
})
