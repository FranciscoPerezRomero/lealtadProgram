import { useCallback, useEffect, useRef, useState, type FormEvent } from 'react'
import { api, ErrorApi, type EstadoPanel, type Metricas, type TarjetaPanel, type Usuario } from '../api'
import { mensaje } from '../mensajes'
import { ClienteVista } from './ClienteVista'
import { Escaner } from './Escaner'
import '../estilos.css'
import './panel.css'

// cambiar-password: obligatorio (contraseña temporal); cuenta: lo pidió el usuario desde el panel.
type Vista = 'cargando' | 'login' | 'cambiar-password' | 'cuenta' | 'principal'

export default function Panel() {
  const [vista, setVista] = useState<Vista>('cargando')
  const [usuario, setUsuario] = useState<Usuario | null>(null)
  const [avisoOk, setAvisoOk] = useState('')

  const alEntrar = useCallback((u: Usuario) => {
    setUsuario(u)
    setVista(u.debe_cambiar_password ? 'cambiar-password' : 'principal')
  }, [])

  useEffect(() => {
    document.title = 'Panel · Sellito'
    api<Usuario>('/auth/yo').then(alEntrar, () => setVista('login'))
  }, [alEntrar])

  const salir = async () => {
    await api('/auth/logout', { metodo: 'POST' }).catch(() => undefined)
    setUsuario(null)
    setVista('login')
  }

  return (
    <main className="panel">
      {vista === 'cargando' && <div className="cargando" />}
      {vista === 'login' && <Login onEntrar={alEntrar} />}
      {vista === 'cambiar-password' && <CambiarPassword onListo={alEntrar} />}
      {vista === 'cuenta' && (
        <CambiarPassword
          voluntario
          onListo={(u) => { setAvisoOk('Listo, tu contraseña cambió.'); alEntrar(u) }}
          onCancelar={() => setVista('principal')}
        />
      )}
      {vista === 'principal' && usuario && (
        <Principal
          usuario={usuario}
          avisoOk={avisoOk}
          onSalir={() => { setAvisoOk(''); salir() }}
          onCambiarPassword={() => { setAvisoOk(''); setVista('cuenta') }}
          onSesionTerminada={() => setVista('login')}
        />
      )}
    </main>
  )
}

function Login(p: { onEntrar: (u: Usuario) => void }) {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [enviando, setEnviando] = useState(false)

  async function enviar(e: FormEvent) {
    e.preventDefault()
    setEnviando(true)
    setError('')
    try {
      p.onEntrar(await api<Usuario>('/auth/login', { cuerpo: { email, password } }))
    } catch (err) {
      setError(mensaje(err))
    } finally {
      setEnviando(false)
    }
  }

  return (
    <form className="login caja" onSubmit={enviar}>
      <h1>Panel del negocio</h1>
      <p className="sub">Entra para dar sellos y canjear premios</p>
      {error && <p className="aviso error" role="alert">{error}</p>}
      <label className="campo">
        <span>Correo</span>
        <input type="email" autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)} required autoFocus />
      </label>
      <label className="campo">
        <span>Contraseña</span>
        <input type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} required />
      </label>
      <button className="boton" disabled={enviando}>Entrar</button>
    </form>
  )
}

function CambiarPassword(p: { onListo: (u: Usuario) => void; voluntario?: boolean; onCancelar?: () => void }) {
  const [actual, setActual] = useState('')
  const [nueva, setNueva] = useState('')
  const [repetir, setRepetir] = useState('')
  const [error, setError] = useState('')
  const valido = nueva.length >= 8 && nueva === repetir

  async function enviar(e: FormEvent) {
    e.preventDefault()
    setError('')
    try {
      p.onListo(await api<Usuario>('/auth/cambiar-password', { cuerpo: { actual, nueva } }))
    } catch (err) {
      setError(mensaje(err))
    }
  }

  return (
    <form className="login caja" onSubmit={enviar}>
      <h1>{p.voluntario ? 'Cambiar contraseña' : 'Crea tu contraseña'}</h1>
      <p className="sub">
        {p.voluntario
          ? 'Escribe tu contraseña actual y la nueva.'
          : 'Por seguridad, cambia la contraseña temporal que te dieron.'}
      </p>
      {error && <p className="aviso error" role="alert">{error}</p>}
      <label className="campo"><span>{p.voluntario ? 'Contraseña actual' : 'Contraseña temporal'}</span>
        <input type="password" autoComplete="current-password" value={actual} onChange={(e) => setActual(e.target.value)} required />
      </label>
      <label className="campo"><span>Nueva contraseña (mínimo 8 caracteres)</span>
        <input type="password" autoComplete="new-password" value={nueva} onChange={(e) => setNueva(e.target.value)} required />
      </label>
      <label className="campo"><span>Repite la nueva contraseña</span>
        <input type="password" autoComplete="new-password" value={repetir} onChange={(e) => setRepetir(e.target.value)} required />
      </label>
      {repetir && nueva !== repetir && <p className="aviso error">No coinciden.</p>}
      <button className="boton" disabled={!valido}>{p.voluntario ? 'Cambiar contraseña' : 'Guardar'}</button>
      {p.onCancelar && (
        <button type="button" className="boton secundario" style={{ marginTop: 10 }} onClick={p.onCancelar}>Cancelar</button>
      )}
    </form>
  )
}

function Principal(p: {
  usuario: Usuario
  avisoOk: string
  onSalir: () => void
  onCambiarPassword: () => void
  onSesionTerminada: () => void
}) {
  const [estado, setEstado] = useState<EstadoPanel | null>(null)
  const [metricas, setMetricas] = useState<Metricas | null>(null)
  const [escaneando, setEscaneando] = useState(false)
  const [cliente, setCliente] = useState<TarjetaPanel | null>(null)
  const [telefono, setTelefono] = useState('')
  const [error, setError] = useState('')
  const esDueno = p.usuario.rol === 'dueno'
  const sesionTerminada = useRef(p.onSesionTerminada)
  useEffect(() => {
    sesionTerminada.current = p.onSesionTerminada
  })

  const manejarError = useCallback((e: unknown) => {
    if (e instanceof ErrorApi && e.codigo === 'sin_sesion') sesionTerminada.current()
    else setError(mensaje(e))
  }, [])

  const recargar = useCallback(() => {
    api<EstadoPanel>('/panel/estado').then((e) => {
      setEstado(e)
      // Las métricas son del paquete Pro y solo las ve el dueño.
      if (esDueno && e.funciones.metricas_dia) api<Metricas>('/panel/metricas').then(setMetricas, () => undefined)
    }, manejarError)
  }, [esDueno, manejarError])

  useEffect(recargar, [recargar])

  async function abrirCliente(ruta: string) {
    setError('')
    try {
      setCliente(await api<TarjetaPanel>(ruta))
    } catch (e) {
      manejarError(e)
    }
  }

  return (
    <>
      <div className="panel-barra">
        <h1>
          {estado?.negocio ?? 'Panel'}
          <small>{p.usuario.email} · {esDueno ? 'Dueño' : 'Cajero'}</small>
        </h1>
        <div className="panel-cuenta">
          {/* El cajero de la demo no puede: sus datos de acceso son públicos. */}
          {estado && !(estado.es_demo && !esDueno) && (
            <button className="enlace" onClick={p.onCambiarPassword}>Cambiar contraseña</button>
          )}
          <button className="enlace" onClick={p.onSalir}>Salir</button>
        </div>
      </div>

      {p.avisoOk && <p className="aviso ok" role="status">{p.avisoOk}</p>}

      {estado?.es_demo && <p className="aviso info">Estás en la demo: los datos se borran cada noche.</p>}
      {estado?.aviso_pago && (
        <p className="aviso error">
          {estado.dias_para_vencer! < 0
            ? `Tu pago venció hace ${-estado.dias_para_vencer!} días. El programa se pausará pronto.`
            : `Tu mensualidad vence en ${estado.dias_para_vencer} días (${estado.pagado_hasta}).`}
        </p>
      )}
      {estado && !estado.activo && (
        <p className="aviso error">El programa está pausado por falta de pago. Los sellos de tus clientes se conservan.</p>
      )}

      {estado?.doble_sello?.hoy && (
        <p className="aviso ok">Hoy es día de doble sello: cada visita suma 2.</p>
      )}

      {metricas && !cliente && (
        <>
          <div className="metricas">
            <div className="metrica"><b>{metricas.hoy.sellos}</b><span>sellos hoy</span></div>
            <div className="metrica"><b>{metricas.hoy.canjes}</b><span>canjes hoy</span></div>
            <div className="metrica"><b>{metricas.hoy.clientes_nuevos}</b><span>clientes nuevos</span></div>
          </div>
          <div className="metricas dos">
            <div className="metrica"><b>{metricas.clientes_total}</b><span>clientes registrados</span></div>
            <div className="metrica"><b>{metricas.premios_total}</b><span>premios entregados</span></div>
          </div>
        </>
      )}

      {error && <p className="aviso error" role="alert">{error}</p>}

      {cliente ? (
        <ClienteVista
          key={cliente.token}
          inicial={cliente}
          esDueno={esDueno}
          activo={estado?.activo ?? true}
          dobleHoy={estado?.doble_sello?.hoy ?? false}
          onCerrar={() => { setCliente(null); setTelefono(''); recargar() }}
        />
      ) : (
        <>
          <button className="boton boton-escanear" onClick={() => setEscaneando(true)}>
            <span className="ico" aria-hidden>📷</span>Escanear QR del cliente
          </button>
          <div className="caja" style={{ marginTop: 14 }}>
            <h2>¿El cliente no trae su celular?</h2>
            <form className="buscar" onSubmit={(e) => { e.preventDefault(); abrirCliente(`/panel/buscar?telefono=${encodeURIComponent(telefono)}`) }}>
              <input type="tel" inputMode="tel" placeholder="Su número de celular" value={telefono} onChange={(e) => setTelefono(e.target.value)} />
              <button className="boton" disabled={telefono.replace(/\D/g, '').length < 10}>Buscar</button>
            </form>
          </div>
        </>
      )}

      {escaneando && (
        <Escaner
          onCerrar={() => setEscaneando(false)}
          onLeido={(texto) => {
            setEscaneando(false)
            abrirCliente(`/panel/tarjeta/${encodeURIComponent(texto.trim())}`)
          }}
        />
      )}
    </>
  )
}
