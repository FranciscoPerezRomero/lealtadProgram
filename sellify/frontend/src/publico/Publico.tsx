import { useEffect, useState, type FormEvent } from 'react'
import { api, ErrorApi, type InfoNegocio, type TarjetaCliente } from '../api'
import { mensaje } from '../mensajes'
import { aplicarTema } from '../tema'
import { Tarjeta } from './Tarjeta'
import './publico.css'

type Paso = 'cargando' | 'no-existe' | 'telefono' | 'pin' | 'registro' | 'nuevo-pin' | 'tarjeta'

export default function Publico() {
  const [paso, setPaso] = useState<Paso>('cargando')
  const [negocio, setNegocio] = useState<InfoNegocio | null>(null)
  const [tarjeta, setTarjeta] = useState<TarjetaCliente | null>(null)
  const [telefono, setTelefono] = useState('')
  const [error, setError] = useState('')
  const [enviando, setEnviando] = useState(false)
  // El PIN con que acaba de entrar: si era el temporal de caja, no se lo volvemos a pedir para cambiarlo.
  const [pinEntrada, setPinEntrada] = useState('')

  useEffect(() => {
    ;(async () => {
      try {
        const info = await api<InfoNegocio>('/tema')
        aplicarTema(info.tema)
        document.title = info.nombre
        setNegocio(info)
      } catch {
        setPaso('no-existe')
        return
      }
      try {
        const t = await api<TarjetaCliente>('/tarjeta')
        setTarjeta(t)
        setPaso(t.debe_cambiar_pin ? 'nuevo-pin' : 'tarjeta')
      } catch {
        setPaso('telefono')
      }
    })()
  }, [])

  async function enviar(accion: () => Promise<void>) {
    setError('')
    setEnviando(true)
    try {
      await accion()
    } catch (e) {
      setError(mensaje(e))
      if (e instanceof ErrorApi && e.codigo === 'ya_registrado') setPaso('pin')
    } finally {
      setEnviando(false)
    }
  }

  const entrarATarjeta = (t: TarjetaCliente) => {
    setTarjeta(t)
    setPaso(t.debe_cambiar_pin ? 'nuevo-pin' : 'tarjeta')
  }

  if (paso === 'cargando') return <div className="cargando" aria-label="Cargando" />
  if (paso === 'no-existe' || !negocio) {
    return (
      <main className="pub pausado">
        <div className="icono">🔍</div>
        <h2>Este negocio no existe</h2>
        <p className="sub">Revisa que el código QR sea el correcto.</p>
      </main>
    )
  }

  return (
    <main className="pub">
      <header className="pub-cabecera">
        {negocio.tema.logo_url && <img src={negocio.tema.logo_url} alt="" />}
        <h1>{negocio.nombre}</h1>
        {paso !== 'tarjeta' && paso !== 'nuevo-pin' && (
          <p>
            {negocio.tema.texto_bienvenida ??
              (negocio.recompensas.length > 1
                ? `Junta sellos y gana ${new Intl.ListFormat('es', { type: 'conjunction' }).format(negocio.recompensas.map((r) => r.premio))}`
                : `Junta ${negocio.meta_sellos} sellos y gana ${negocio.premio}`)}
          </p>
        )}
      </header>

      {!negocio.activo && (
        <p className="aviso info">Este programa está temporalmente pausado. Tus sellos se conservan.</p>
      )}

      {error && <p className="aviso error" role="alert">{error}</p>}

      {paso === 'telefono' && (
        <FormTelefono
          valor={telefono}
          onCambio={setTelefono}
          enviando={enviando || !negocio.activo}
          onEnviar={() =>
            enviar(async () => {
              const { existe } = await api<{ existe: boolean }>('/identificar', { cuerpo: { telefono } })
              setPaso(existe ? 'pin' : 'registro')
            })
          }
        />
      )}

      {paso === 'pin' && (
        <FormPin
          telefono={telefono}
          enviando={enviando}
          onAtras={() => { setError(''); setPaso('telefono') }}
          onEnviar={(pin) =>
            enviar(async () => {
              const t = await api<TarjetaCliente>('/entrar', { cuerpo: { telefono, pin } })
              setPinEntrada(pin)
              entrarATarjeta(t)
            })
          }
        />
      )}

      {paso === 'registro' && (
        <FormRegistro
          telefono={telefono}
          enviando={enviando}
          onAtras={() => { setError(''); setPaso('telefono') }}
          onEnviar={(nombre, pin) =>
            enviar(async () =>
              entrarATarjeta(
                await api<TarjetaCliente>('/registrar', {
                  cuerpo: { telefono, nombre, pin, acepta_privacidad: true },
                }),
              ),
            )
          }
        />
      )}

      {paso === 'nuevo-pin' && tarjeta && (
        <FormNuevoPin
          nombre={tarjeta.nombre}
          pinActual={pinEntrada}
          enviando={enviando}
          onEnviar={(pin_actual, pin_nuevo) =>
            enviar(async () => {
              entrarATarjeta(await api<TarjetaCliente>('/cambiar-pin', { cuerpo: { pin_actual, pin_nuevo } }))
              setPinEntrada('')
            })
          }
        />
      )}

      {paso === 'tarjeta' && tarjeta && (
        <Tarjeta
          inicial={tarjeta}
          sello={{ imagen: negocio.tema.sello_url, emoji: negocio.tema.icono_sello ?? '★' }}
          dobleSello={negocio.doble_sello}
          onSalir={async () => {
            await api('/salir', { metodo: 'POST' }).catch(() => undefined)
            setTarjeta(null)
            setTelefono('')
            setPaso('telefono')
          }}
        />
      )}

      <footer className="pub-pie">
        <a href="/privacidad">Aviso de privacidad</a>
        <span>Hecho con Sellito</span>
      </footer>
    </main>
  )
}

function FormTelefono(p: { valor: string; onCambio: (v: string) => void; enviando: boolean; onEnviar: () => void }) {
  const digitos = p.valor.replace(/\D/g, '')
  const submit = (e: FormEvent) => { e.preventDefault(); p.onEnviar() }
  return (
    <form onSubmit={submit}>
      <h2>¡Hola! 👋</h2>
      <p className="sub">Escribe tu número de celular para ver tus sellos o crear tu tarjeta.</p>
      <label className="campo">
        <span>Número de celular</span>
        <input
          type="tel" inputMode="tel" autoComplete="tel-national" placeholder="55 1234 5678"
          value={p.valor} onChange={(e) => p.onCambio(e.target.value)} autoFocus
        />
      </label>
      <button className="boton" disabled={p.enviando || digitos.length < 10}>Continuar</button>
    </form>
  )
}

function CampoPin(p: { etiqueta: string; valor: string; onCambio: (v: string) => void; autoFocus?: boolean }) {
  return (
    <label className="campo">
      <span>{p.etiqueta}</span>
      <input
        className="pin" type="password" inputMode="numeric" autoComplete="one-time-code" maxLength={4}
        placeholder="••••" value={p.valor} autoFocus={p.autoFocus}
        onChange={(e) => p.onCambio(e.target.value.replace(/\D/g, '').slice(0, 4))}
      />
    </label>
  )
}

function FormPin(p: { telefono: string; enviando: boolean; onAtras: () => void; onEnviar: (pin: string) => void }) {
  const [pin, setPin] = useState('')
  return (
    <form onSubmit={(e) => { e.preventDefault(); p.onEnviar(pin) }}>
      <h2>Escribe tu PIN</h2>
      <p className="sub">El PIN de 4 dígitos que creaste al registrarte con el {p.telefono}.</p>
      <CampoPin etiqueta="PIN" valor={pin} onCambio={setPin} autoFocus />
      <button className="boton" disabled={p.enviando || pin.length !== 4}>Entrar</button>
      <p style={{ textAlign: 'center', marginTop: 10 }}>
        <button type="button" className="enlace" onClick={p.onAtras}>Cambiar número</button>
      </p>
      <p className="sub" style={{ textAlign: 'center', fontSize: '0.88rem' }}>
        ¿Olvidaste tu PIN? Pide en caja que te den uno nuevo.
      </p>
    </form>
  )
}

function FormRegistro(p: {
  telefono: string
  enviando: boolean
  onAtras: () => void
  onEnviar: (nombre: string, pin: string) => void
}) {
  const [nombre, setNombre] = useState('')
  const [pin, setPin] = useState('')
  const [pin2, setPin2] = useState('')
  const [acepta, setAcepta] = useState(false)
  const pinsDistintos = pin2.length === 4 && pin !== pin2
  const valido = nombre.trim() && pin.length === 4 && pin === pin2 && acepta
  return (
    <form onSubmit={(e) => { e.preventDefault(); if (valido) p.onEnviar(nombre.trim(), pin) }}>
      <h2>Crea tu tarjeta</h2>
      <p className="sub">Es la primera vez que usas el {p.telefono} aquí.</p>
      <label className="campo">
        <span>¿Cómo te llamas?</span>
        <input autoComplete="given-name" maxLength={60} value={nombre} onChange={(e) => setNombre(e.target.value)} autoFocus />
      </label>
      <CampoPin etiqueta="Crea un PIN de 4 dígitos" valor={pin} onCambio={setPin} />
      <CampoPin etiqueta="Repite tu PIN" valor={pin2} onCambio={setPin2} />
      {pinsDistintos && <p className="aviso error">Los PIN no coinciden.</p>}
      <label className="check">
        <input type="checkbox" checked={acepta} onChange={(e) => setAcepta(e.target.checked)} />
        <span>
          Acepto el <a href="/privacidad" target="_blank" rel="noreferrer">aviso de privacidad</a>. Solo se usa mi
          nombre y teléfono para este programa de lealtad.
        </span>
      </label>
      <button className="boton" disabled={p.enviando || !valido}>Crear mi tarjeta</button>
      <p style={{ textAlign: 'center', marginTop: 10 }}>
        <button type="button" className="enlace" onClick={p.onAtras}>Cambiar número</button>
      </p>
    </form>
  )
}

/** Después de entrar con el PIN que le dieron en caja: el cliente crea uno que solo él conozca. */
function FormNuevoPin(p: {
  nombre: string
  pinActual: string // vacío si recargó la página: entonces se lo pedimos
  enviando: boolean
  onEnviar: (pinActual: string, pinNuevo: string) => void
}) {
  const [actual, setActual] = useState('')
  const [pin, setPin] = useState('')
  const [pin2, setPin2] = useState('')
  const pinActual = p.pinActual || actual
  const distintos = pin2.length === 4 && pin !== pin2
  const valido = pinActual.length === 4 && pin.length === 4 && pin === pin2
  return (
    <form onSubmit={(e) => { e.preventDefault(); if (valido) p.onEnviar(pinActual, pin) }}>
      <h2>Crea tu PIN</h2>
      <p className="sub">
        {p.nombre}, entraste con el PIN que te dieron en caja. Crea uno nuevo que solo tú conozcas.
      </p>
      {!p.pinActual && (
        <CampoPin etiqueta="PIN que te dieron en caja" valor={actual} onCambio={setActual} autoFocus />
      )}
      <CampoPin etiqueta="Tu PIN nuevo de 4 dígitos" valor={pin} onCambio={setPin} autoFocus={!!p.pinActual} />
      <CampoPin etiqueta="Repite tu PIN nuevo" valor={pin2} onCambio={setPin2} />
      {distintos && <p className="aviso error">Los PIN no coinciden.</p>}
      <button className="boton" disabled={p.enviando || !valido}>Guardar y ver mi tarjeta</button>
    </form>
  )
}
