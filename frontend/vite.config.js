import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

// B01 先服务本地界面预览，后续接入后端时再在这里补 API 代理。
export default defineConfig({
  plugins: [vue()],
  server: {
    host: '127.0.0.1',
    port: 5173,
    strictPort: false,
  },
  preview: {
    host: '127.0.0.1',
    port: 4173,
  },
})
