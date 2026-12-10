
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'
import { resolve } from 'node:path'

const apiTarget =
  process.env.VITE_API_TARGET || 'http://127.0.0.1:8002'

export default defineConfig({
  plugins: [react()],

  build: {
    rollupOptions: {
      input: {
        main: resolve(import.meta.dirname, 'index.html'),

        home: resolve(import.meta.dirname, 'home.html'),

        courseContent: resolve(
          import.meta.dirname,
          'course-content.html'
        ),

        myLearning: resolve(
          import.meta.dirname,
          'src/pages/index.html'
        ),
      },
    },
  },

  server: {
    proxy: {
      '/api': {
        target: apiTarget,
        changeOrigin: true,
      },

      '/admin': {
        target: apiTarget,
        changeOrigin: true,
      },

      '/static': {
        target: apiTarget,
        changeOrigin: true,
      },
    },
  },
})
