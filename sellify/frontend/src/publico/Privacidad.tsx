import { useEffect, useState } from 'react'
import { api } from '../api'
import './publico.css'

export default function Privacidad() {
  const [datos, setDatos] = useState<{ negocio: string; texto: string } | null>(null)
  const [error, setError] = useState(false)

  useEffect(() => {
    api<{ negocio: string; texto: string }>('/privacidad').then(setDatos, () => setError(true))
  }, [])

  return (
    <main className="pub" style={{ paddingTop: 24 }}>
      <p><a href="/">← Volver</a></p>
      {error && <p className="aviso error">No se pudo cargar el aviso de privacidad.</p>}
      {!datos && !error && <div className="cargando" />}
      {datos && <article className="privacidad">{datos.texto}</article>}
    </main>
  )
}
