import { useEffect, useRef, useState, type CSSProperties } from 'react'
import QRCode from 'qrcode'
import type { DobleSello, TarjetaCliente } from '../api'
import { diasDobleSello } from '../dias'
import { nombrePremio, useIdioma, useTextos } from './idioma'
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
  enVivo?: boolean
}) {
  const t = useTarjetaEnVivo(p.inicial, p.onSalir, p.enVivo ?? true)
  const tx = useTextos()
  const idioma = useIdioma()
  const premio = (r: (typeof t.recompensas)[number]) => nombrePremio(r, idioma)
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
    <section className="tarjeta">
      <p className="saludo">{tx.holaNombre}<strong>{t.nombre}</strong></p>

      {disponibles.length > 0 && (
        <div className="premio" role="status">
          <strong>{tx.ganaste(disponibles.map(premio))}</strong>
          {tx.muestraParaCanjear(disponibles.length > 1)}
        </div>
      )}

      {/* .carton y .plastico no se ven en el estilo clásico (display: contents); los usan
          Retro (cartón perforado) y Perforado (tarjeta de plástico). */}
      <div className="carton">
      <div className="plastico">
      <p className="cuenta" aria-hidden>
        <b>{t.sellos}</b> <span>{tx.deSellos(t.meta_sellos)}</span>
      </p>
      <div className="barra" aria-hidden>
        <i style={{ width: `${Math.min(100, (100 * t.sellos) / t.meta_sellos)}%` }} />
      </div>
      <div className="sellos" aria-label={tx.sellosDe(t.sellos, t.meta_sellos)}>
        {Array.from({ length: t.meta_sellos }, (_, i) => {
          const r = varios ? porSello.get(i + 1) : undefined
          return (
            <div
              key={i} aria-hidden title={r ? premio(r) : undefined}
              style={{ '--i': i } as CSSProperties}
              className={`sello${i < llenos ? ' lleno' : ''}${i === nuevo ? ' nuevo' : ''}${r ? ' hito' : ''}`}
            >
              {i < llenos ? (p.sello.imagen ? <img src={p.sello.imagen} alt="" /> : p.sello.emoji) : i + 1}
              {r && <span className="marca">{r.canjeado ? '✓' : '🎁'}</span>}
            </div>
          )
        })}
      </div>
      </div>

      <p className="progreso" aria-live="polite">
        {siguiente
          ? tx.faltan(faltan, premio(siguiente))
          : t.sellos > t.meta_sellos
            ? tx.teQuedan(t.sellos, t.sellos - t.meta_sellos)
            : tx.completa}
      </p>

      {p.dobleSello && (
        <p className={`doble-sello${p.dobleSello.hoy ? ' hoy' : ''}`}>
          {p.dobleSello.hoy ? tx.dobleHoy : tx.dobleDias(diasDobleSello(p.dobleSello.dias, idioma))}
        </p>
      )}

      {varios && (
        <ul className="recompensas">
          {t.recompensas.map((r) => (
            <li key={r.sellos} className={r.canjeado ? 'canjeado' : r.disponible ? 'disponible' : ''}>
              <b>{r.sellos}</b>
              <span>{premio(r)}</span>
              <small>{r.canjeado ? tx.canjeado : r.disponible ? tx.listo : ''}</small>
            </li>
          ))}
        </ul>
      )}
      </div>

      <div className="qr">
        <div dangerouslySetInnerHTML={{ __html: qr }} />
        <p>{tx.muestraCodigo}</p>
      </div>

      <p style={{ textAlign: 'center', marginTop: 16 }}>
        <button className="enlace" onClick={p.onSalir}>{tx.salir}</button>
      </p>
    </section>
  )
}
