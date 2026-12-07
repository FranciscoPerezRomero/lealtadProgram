import { useEffect, useRef, useState } from 'react'
import QRCode from 'qrcode'
import type { DobleSello, TarjetaCliente } from '../api'
import { diasDobleSello } from '../dias'
import { useTarjetaEnVivo } from './useTarjetaEnVivo'

/** Sello lleno: la imagen del negocio (Pro) o su emoji; ★ si no tiene ninguno. */
export interface SelloNegocio {
  imagen?: string
  emoji: string
}

export function Tarjeta(p: {
  inicial: TarjetaCliente
  sello: SelloNegocio
  dobleSello: DobleSello | null
  onSalir: () => void
}) {
  const t = useTarjetaEnVivo(p.inicial, p.onSalir)
  const [qr, setQr] = useState('')
  const anteriores = useRef(t.sellos)
  const [nuevo, setNuevo] = useState<number | null>(null)

  useEffect(() => {
    QRCode.toString(t.token, { type: 'svg', margin: 1, errorCorrectionLevel: 'M' }).then(setQr)
  }, [t.token])

  // Anima el sello recién recibido y vibra el celular si se puede.
  useEffect(() => {
    if (t.sellos > anteriores.current) {
      setNuevo(t.sellos - 1)
      navigator.vibrate?.(120)
      const id = setTimeout(() => setNuevo(null), 800)
      anteriores.current = t.sellos
      return () => clearTimeout(id)
    }
    anteriores.current = t.sellos
  }, [t.sellos])

  const llenos = Math.min(t.sellos, t.meta_sellos)
  const disponibles = t.recompensas.filter((r) => r.disponible)
  const porSello = new Map(t.recompensas.map((r) => [r.sellos, r]))
  // El siguiente premio que todavía no alcanza (null si ya alcanzó la meta).
  const siguiente = t.recompensas.find((r) => t.sellos < r.sellos) ?? null
  const faltan = siguiente ? siguiente.sellos - t.sellos : 0
  const varios = t.recompensas.length > 1

  return (
    <section>
      <p className="saludo">Hola, <strong>{t.nombre}</strong></p>

      {disponibles.length > 0 && (
        <div className="premio" role="status">
          <strong>
            🎉 ¡Ganaste {disponibles.map((r) => r.premio).join(' y ')}!
          </strong>
          Muestra tu código en caja para {disponibles.length > 1 ? 'canjearlos' : 'canjearlo'}.
        </div>
      )}

      <div className="sellos" aria-label={`${t.sellos} de ${t.meta_sellos} sellos`}>
        {Array.from({ length: t.meta_sellos }, (_, i) => {
          const r = varios ? porSello.get(i + 1) : undefined
          return (
            <div
              key={i} aria-hidden title={r ? r.premio : undefined}
              className={`sello${i < llenos ? ' lleno' : ''}${i === nuevo ? ' nuevo' : ''}${r ? ' hito' : ''}`}
            >
              {i < llenos ? (p.sello.imagen ? <img src={p.sello.imagen} alt="" /> : p.sello.emoji) : i + 1}
              {r && <span className="marca">{r.canjeado ? '✓' : '🎁'}</span>}
            </div>
          )
        })}
      </div>

      <p className="progreso" aria-live="polite">
        {siguiente
          ? `Te ${faltan === 1 ? 'falta 1 sello' : `faltan ${faltan} sellos`} para ${siguiente.premio}`
          : t.sellos > t.meta_sellos
            ? `Llevas ${t.sellos} sellos: al canjear te quedan ${t.sellos - t.meta_sellos}.`
            : 'Tarjeta completa'}
      </p>

      {p.dobleSello && (
        <p className={`doble-sello${p.dobleSello.hoy ? ' hoy' : ''}`}>
          {p.dobleSello.hoy ? '¡Hoy tus sellos valen doble!' : `${diasDobleSello(p.dobleSello.dias)}, doble sello`}
        </p>
      )}

      {varios && (
        <ul className="recompensas">
          {t.recompensas.map((r) => (
            <li key={r.sellos} className={r.canjeado ? 'canjeado' : r.disponible ? 'disponible' : ''}>
              <b>{r.sellos}</b>
              <span>{r.premio}</span>
              <small>{r.canjeado ? 'Canjeado' : r.disponible ? '¡Listo!' : ''}</small>
            </li>
          ))}
        </ul>
      )}

      <div className="qr">
        <div dangerouslySetInnerHTML={{ __html: qr }} />
        <p>Muestra este código en caja para recibir tu sello</p>
      </div>

      <p style={{ textAlign: 'center', marginTop: 16 }}>
        <button className="enlace" onClick={p.onSalir}>Salir de este celular</button>
      </p>
    </section>
  )
}
