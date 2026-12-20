// B06 开发前端配置。客户安装包不会运行 Vite，而是使用构建后的静态文件。
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { fileURLToPath, URL } from 'node:url'

// 代理目标由启动器注入，默认值与 Spring Boot B06 开发端口保持一致。
const apiProxyTarget = process.env.VITE_API_PROXY_TARGET || 'http://127.0.0.1:5100'

export default defineConfig({
  plugins: [vue()],
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url)),
    },
  },
  server: {
    port: 5173,
    open: true,
    proxy: {
      '/api': {
        target: apiProxyTarget,
        changeOrigin: true,
      },
    },
  },
})
