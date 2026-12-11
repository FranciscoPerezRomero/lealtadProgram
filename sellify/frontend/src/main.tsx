import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import App from './App'
import { esNegocio } from './sitio'
import './fuentes.css'
import '@fontsource/shantell-sans/latin-600.css'
// Fuentes de los estilos de tarjeta: el navegador solo descarga las que el estilo usa.
import '@fontsource/courier-prime/latin-400.css'
import '@fontsource/courier-prime/latin-700.css'
import '@fontsource/zilla-slab/latin-700.css'
import '@fontsource/tilt-neon/latin-400.css'
import '@fontsource/rammetto-one/latin-400.css'
import './estilos.css'

if (esNegocio) {
  // PWA por negocio: manifest dinámico y service worker solo en subdominios de negocio.
  const link = document.createElement('link')
  link.rel = 'manifest'
  link.href = '/manifest.webmanifest'
  document.head.appendChild(link)
  if (import.meta.env.PROD) {
    import('virtual:pwa-register').then(({ registerSW }) => registerSW({ immediate: true }))
  }
}

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
)
