import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// Proxy Socket.io and API traffic to the Node server on :3000
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/socket.io': {
        target: 'http://localhost:3000',
        ws: true,
      },
    },
  },
})
