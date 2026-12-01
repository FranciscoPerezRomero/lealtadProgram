import { useEffect, useRef, useState } from 'react'
import QrScanner from 'qr-scanner'

/** Cámara a pantalla completa; devuelve el primer QR leído. */
export function Escaner(p: { onLeido: (texto: string) => void; onCerrar: () => void }) {
  const video = useRef<HTMLVideoElement>(null)
  const [error, setError] = useState('')
  const onLeido = useRef(p.onLeido)
  useEffect(() => {
    onLeido.current = p.onLeido
  })

  useEffect(() => {
    if (!video.current) return
    let leido = false
    const escaner = new QrScanner(
      video.current,
      (r) => {
        if (leido) return
        leido = true
        navigator.vibrate?.(60)
        onLeido.current(r.data)
      },
      { preferredCamera: 'environment', highlightScanRegion: true, maxScansPerSecond: 8, returnDetailedScanResult: true },
    )
    escaner.start().catch(() =>
      setError('No se pudo abrir la cámara. Revisa que el navegador tenga permiso para usarla.'),
    )
    return () => {
      escaner.stop()
      escaner.destroy()
    }
  }, [])

  return (
    <div className="escaner" role="dialog" aria-label="Escanear código QR">
      <video ref={video} muted playsInline />
      <div className="escaner-pie">
        <p>{error || 'Apunta al código QR del cliente'}</p>
        <button className="boton secundario" style={{ color: '#fff', borderColor: '#fff6' }} onClick={p.onCerrar}>
          Cancelar
        </button>
      </div>
    </div>
  )
}
