import react, { reactCompilerPreset } from '@vitejs/plugin-react'
import babel from '@rolldown/plugin-babel'
import { defineConfig } from 'vite'
import { VitePWA } from 'vite-plugin-pwa'

// La API resuelve el negocio por el header Host, así que el proxy NO cambia
// el origen (changeOrigin: false): demo.sellos.localhost:5173 → API con ese Host.
const api = { target: 'http://127.0.0.1:8050', changeOrigin: false }

export default defineConfig({
  devtools: { apply: 'serve' },
  plugins: [
    react(),
    babel({ presets: [reactCompilerPreset()] }),
    VitePWA({
      // El manifest lo genera la API por negocio (/manifest.webmanifest).
      manifest: false,
      injectRegister: null, // se registra a mano solo en páginas de negocio
      registerType: 'autoUpdate',
      workbox: {
        navigateFallback: '/index.html',
        navigateFallbackDenylist: [/^\/api\//, /^\/manifest\.webmanifest$/],
        globPatterns: ['**/*.{js,css,html,png,svg,woff2}'],
      },
    }),
  ],
  server: {
    allowedHosts: ['.sellos.localhost', 'sellos.localhost', 'localhost'],
    proxy: {
      '/api': api,
      '/manifest.webmanifest': { ...api, rewrite: () => '/api/manifest' },
    },
  },
})
