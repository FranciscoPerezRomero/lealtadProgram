import { useEffect, useRef, useState } from 'react'
import type { TarjetaCliente } from '../api'

/**
 * Mantiene la tarjeta al día con Server-Sent Events.
 * Cierra la conexión cuando la pestaña se oculta (celular bloqueado, otra app)
 * y la reabre al volver: así el servidor no carga conexiones inútiles.
 */
export function useTarjetaEnVivo(
  inicial: TarjetaCliente,
  onSesionTerminada: () => void,
  enVivo = true, // false en la muestra de la landing: no hay sesión que escuchar
): TarjetaCliente {
  const [tarjeta, setTarjeta] = useState(inicial)
  // Ref para que un callback nuevo en cada render no reabra la conexión.
  const alTerminar = useRef(onSesionTerminada)
  useEffect(() => {
    alTerminar.current = onSesionTerminada
  })

  useEffect(() => {
    if (!enVivo) return
    let fuente: EventSource | null = null

    const abrir = () => {
      if (fuente) return
      fuente = new EventSource('/api/sse')
      fuente.addEventListener('tarjeta', (e) => setTarjeta(JSON.parse((e as MessageEvent).data)))
      fuente.addEventListener('fin', () => {
        cerrar()
        alTerminar.current()
      })
    }
    const cerrar = () => {
      fuente?.close()
      fuente = null
    }
    const alCambiarVisibilidad = () => (document.hidden ? cerrar() : abrir())

    if (!document.hidden) abrir()
    document.addEventListener('visibilitychange', alCambiarVisibilidad)
    return () => {
      document.removeEventListener('visibilitychange', alCambiarVisibilidad)
      cerrar()
    }
  }, [enVivo])

  return tarjeta
}
