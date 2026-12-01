import { useEffect, useRef, useState } from 'react'
import QRCode from 'qrcode'
import type { TarjetaCliente } from '../api'
import { useTarjetaEnVivo } from './useTarjetaEnVivo'

export function Tarjeta(p: { inicial: TarjetaCliente; icono: string; onSalir: () => void }) {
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
  const faltan = Math.max(t.meta_sellos - t.sellos, 0)

  return (
    <section>
      <p className="saludo">Hola, <strong>{t.nombre}</strong></p>

      {t.premio_disponible && (
        <div className="premio" role="status">
          <strong>🎉 ¡Ganaste {t.premio}!</strong>
          Muestra tu código en caja para canjearlo.
        </div>
      )}

      <div className="sellos" aria-label={`${t.sellos} de ${t.meta_sellos} sellos`}>
        {Array.from({ length: t.meta_sellos }, (_, i) => (
          <div key={i} className={`sello${i < llenos ? ' lleno' : ''}${i === nuevo ? ' nuevo' : ''}`} aria-hidden>
            {i < llenos ? p.icono : i + 1}
          </div>
        ))}
      </div>

      <p className="progreso" aria-live="polite">
        {t.premio_disponible
          ? t.sellos > t.meta_sellos
            ? `Llevas ${t.sellos} sellos: al canjear te quedan ${t.sellos - t.meta_sellos}.`
            : 'Tarjeta completa'
          : `Te ${faltan === 1 ? 'falta 1 sello' : `faltan ${faltan} sellos`} para ${t.premio}`}
      </p>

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
