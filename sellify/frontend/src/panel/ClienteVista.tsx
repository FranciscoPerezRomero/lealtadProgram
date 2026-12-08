import { useState } from 'react'
import { api, type RecompensaTarjeta, type TarjetaPanel } from '../api'
import { mensaje } from '../mensajes'

export function ClienteVista(p: {
  inicial: TarjetaPanel
  esDueno: boolean
  activo: boolean
  dobleHoy: boolean
  onCerrar: () => void
}) {
  const [t, setT] = useState(p.inicial)
  const [aviso, setAviso] = useState<{ tipo: 'ok' | 'error'; texto: string } | null>(null)
  const [ocupado, setOcupado] = useState(false)
  const [confirmarCanje, setConfirmarCanje] = useState<RecompensaTarjeta | null>(null)
  const [pinTemporal, setPinTemporal] = useState('')

  async function accion(ruta: string, exito: (t: TarjetaPanel) => string, cuerpo?: unknown) {
    setOcupado(true)
    setAviso(null)
    try {
      const nueva = await api<TarjetaPanel>(ruta, { metodo: 'POST', cuerpo })
      setT(nueva)
      setAviso({ tipo: 'ok', texto: exito(nueva) })
      navigator.vibrate?.(80)
    } catch (e) {
      setAviso({ tipo: 'error', texto: mensaje(e) })
    } finally {
      setOcupado(false)
      setConfirmarCanje(null)
    }
  }

  async function resetPin() {
    setOcupado(true)
    try {
      const r = await api<{ pin_temporal: string }>(`/panel/clientes/${t.cliente_id}/reset-pin`, { metodo: 'POST' })
      setPinTemporal(r.pin_temporal)
    } catch (e) {
      setAviso({ tipo: 'error', texto: mensaje(e) })
    } finally {
      setOcupado(false)
    }
  }

  const token = encodeURIComponent(t.token)
  const porcentaje = Math.min((t.sellos / t.meta_sellos) * 100, 100)
  const esperando = t.proximo_sello_at && new Date(t.proximo_sello_at) > new Date()
  const disponibles = t.recompensas.filter((r) => r.disponible)
  // Premios intermedios que se perderían si se canjea la meta ahora.
  const pendientes = t.recompensas.filter((r) => !r.es_meta && r.disponible)

  return (
    <div className="caja">
      <div className="cliente-cabecera">
        <h2>{t.nombre}</h2>
        <span>{t.telefono}</span>
      </div>

      <div className="barra-sellos"><div style={{ width: `${porcentaje}%` }} /></div>
      <p className="conteo">
        <b>{t.sellos}</b> de {t.meta_sellos} sellos
        {t.canjes_total > 0 && <> · {t.canjes_total} {t.canjes_total === 1 ? 'premio canjeado' : 'premios canjeados'}</>}
      </p>

      {aviso && <p className={`aviso ${aviso.tipo}`} role="status">{aviso.texto}</p>}
      {!p.activo && <p className="aviso error">El programa está pausado: no se pueden dar sellos ni canjear.</p>}

      <div className="acciones">
        {!confirmarCanje && disponibles.map((r) => (
          <button
            key={r.sellos} className="boton canje" disabled={ocupado || !p.activo} onClick={() => setConfirmarCanje(r)}
          >
            🎁 Canjear: {r.premio}
          </button>
        ))}
        {confirmarCanje && (
          <>
            <p className="aviso info">
              ¿Entregaste <b>{confirmarCanje.premio}</b>?{' '}
              {confirmarCanje.es_meta
                ? `Se descontarán ${t.meta_sellos} sellos.`
                : 'No se descuentan sellos.'}
            </p>
            {confirmarCanje.es_meta && pendientes.length > 0 && (
              <p className="aviso error">
                Antes entrega {pendientes.map((r) => r.premio).join(' y ')}: al canjear la meta{' '}
                {pendientes.length > 1 ? 'se pierden' : 'se pierde'} en esta vuelta.
              </p>
            )}
            <button
              className="boton canje" disabled={ocupado}
              onClick={() =>
                accion(
                  `/panel/canjear/${token}`,
                  (n) => `${confirmarCanje.premio} canjeado ✓ Lleva ${n.sellos} sellos.`,
                  { sellos: confirmarCanje.sellos },
                )
              }
            >
              Sí, canjear
            </button>
            <button className="boton secundario" onClick={() => setConfirmarCanje(null)}>No</button>
          </>
        )}
        {!confirmarCanje && (
          <button
            className="boton sello" disabled={ocupado || !p.activo}
            onClick={() =>
              accion(
                `/panel/sello/${token}`,
                (n) =>
                  `${n.sellos_sumados === 2 ? '2 sellos dados (día de doble sello)' : 'Sello dado'} ✓ Lleva ${n.sellos} de ${n.meta_sellos}.`,
              )
            }
          >
            {p.dobleHoy ? '+2 sellos' : '+1 sello'}
          </button>
        )}
        {esperando && !aviso && (
          <p className="aviso info">
            Recibió un sello hace poco. El siguiente se puede dar a las{' '}
            {new Date(t.proximo_sello_at!).toLocaleTimeString('es-MX', { hour: 'numeric', minute: '2-digit' })}.
          </p>
        )}
        <button className="boton secundario" onClick={p.onCerrar}>Siguiente cliente</button>
        {!pinTemporal && (
          <button className="enlace" disabled={ocupado} onClick={resetPin}>El cliente olvidó su PIN</button>
        )}
        {pinTemporal && (
          <div className="aviso info">
            Verifica que sea {t.nombre} y díctale este PIN temporal:
            <div className="pin-temporal">{pinTemporal}</div>
            Al entrar con él, su tarjeta le pedirá crear uno propio.
          </div>
        )}
      </div>
    </div>
  )
}
