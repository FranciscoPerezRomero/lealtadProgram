import { Suspense, lazy } from 'react'
import { esNegocio } from './sitio'

const Publico = lazy(() => import('./publico/Publico'))
const Panel = lazy(() => import('./panel/Panel'))
const Landing = lazy(() => import('./landing/Landing'))
const Privacidad = lazy(() => import('./publico/Privacidad'))
const Muestra = lazy(() => import('./publico/Muestra'))


function Pagina() {
  // /muestra: los estilos de tarjeta con negocios de ejemplo, dentro del celular de la landing.
  if (!esNegocio) return location.pathname.startsWith('/muestra') ? <Muestra /> : <Landing />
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
