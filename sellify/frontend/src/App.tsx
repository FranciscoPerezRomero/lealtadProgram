import { Suspense, lazy } from 'react'
import { esNegocio } from './sitio'

const Publico = lazy(() => import('./publico/Publico'))
const Panel = lazy(() => import('./panel/Panel'))
const Landing = lazy(() => import('./landing/Landing'))
const Privacidad = lazy(() => import('./publico/Privacidad'))


function Pagina() {
  if (!esNegocio) return <Landing />
  const ruta = location.pathname
  if (ruta.startsWith('/panel')) return <Panel />
  if (ruta.startsWith('/privacidad')) return <Privacidad />
  return <Publico />
}

export default function App() {
  return (
    <Suspense fallback={<div className="cargando" aria-label="Cargando" />}>
      <Pagina />
    </Suspense>
  )
}
