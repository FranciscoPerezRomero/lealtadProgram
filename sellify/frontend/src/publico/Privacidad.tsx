import { useEffect, useState } from 'react'
import { api } from '../api'
import { TEXTOS } from './idioma'
import './publico.css'

export default function Privacidad() {
  const [datos, setDatos] = useState<{ negocio: string; texto: string } | null>(null)
  const [error, setError] = useState(false)
  // Solo cambia lo de alrededor: el aviso es un documento legal y va en español.
  const t = TEXTOS[localStorage.getItem('sellito-idioma') === 'en' ? 'en' : 'es']

  useEffect(() => {
    api<{ negocio: string; texto: string }>('/privacidad').then(setDatos, () => setError(true))
  }, [])

  return (
    <main className="pub" style={{ paddingTop: 24 }}>
      <p><a href="/">{t.volver}</a></p>
      {error && <p className="aviso error">{t.sinAviso}</p>}
      {t.avisoSoloEs && <p className="aviso info" lang="en">{t.avisoSoloEs}</p>}
      {!datos && !error && <div className="cargando" />}
      {datos && <article className="privacidad" lang="es">{datos.texto}</article>}
    </main>
  )
}
