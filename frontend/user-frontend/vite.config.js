import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
  plugins: [vue()],
  server: {
    host: '0.0.0.0',
    port: 5180,
    proxy: {
      // customer-service:8010（含 WebSocket）
      '/cs-api': {
        target: 'http://127.0.0.1:8010',
        changeOrigin: true,
        ws: true,
        rewrite: (path) => path.replace(/^\/cs-api/, ''),
      },
      // audio-data:8005 未配置 CORS，浏览器请求统一走代理
      '/audio-api': {
        target: 'http://127.0.0.1:8005',
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/audio-api/, ''),
      },
    },
  },
})
