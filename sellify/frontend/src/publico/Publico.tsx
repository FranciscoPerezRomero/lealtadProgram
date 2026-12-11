import { useEffect, useState, type FormEvent } from 'react'
import { api, ErrorApi, type Estilo, type InfoNegocio, type TarjetaCliente } from '../api'
import { mensaje } from '../mensajes'
import { aplicarTema } from '../tema'
import { bienvenidaDe, guardarIdioma, idiomaInicial, IdiomaContexto, nombrePremio, TEXTOS, useIdioma, useTextos, type Idioma } from './idioma'
import { Tarjeta } from './Tarjeta'
import type { ReactNode } from 'react'
import './publico.css'
import './estilos-tarjeta.css'

export type Paso = 'cargando' | 'no-existe' | 'telefono' | 'pin' | 'registro' | 'nuevo-pin' | 'tarjeta'

export default function Publico() {
  const [paso, setPaso] = useState<Paso>('cargando')
  const [negocio, setNegocio] = useState<InfoNegocio | null>(null)
  const [tarjeta, setTarjeta] = useState<TarjetaCliente | null>(null)
  const [telefono, setTelefono] = useState('')
  const [error, setError] = useState<unknown>(null)
  const [enviando, setEnviando] = useState(false)
  // El PIN con que acaba de entrar: si era el temporal de caja, no se lo volvemos a pedir para cambiarlo.
  const [pinEntrada, setPinEntrada] = useState('')
  const [idioma, setIdioma] = useState<Idioma>('es')
  const t = TEXTOS[idioma]

  useEffect(() => {
    ;(async () => {
      try {
        const info = await api<InfoNegocio>('/tema')
        // En la demo, ?estilo=neon enseña cualquier estilo (para mostrarlos al vender).
        const probar = info.es_demo ? new URLSearchParams(location.search).get('estilo') : null
        aplicarTema(probar ? { ...info.tema, estilo: probar as Estilo } : info.tema)
        document.title = info.nombre
        const i = idiomaInicial(info.ingles)
        if (info.ingles) guardarIdioma(i) // también lo usa la página del aviso de privacidad
        else document.documentElement.lang = 'es'
        setIdioma(i)
        setNegocio(info)
      } catch {
        setPaso('no-existe')
        return
      }
      try {
        const tc = await api<TarjetaCliente>('/tarjeta')
        setTarjeta(tc)
        setPaso(tc.debe_cambiar_pin ? 'nuevo-pin' : 'tarjeta')
      } catch {
        setPaso('telefono')
      }
    })()
  }, [])

  async function enviar(accion: () => Promise<void>) {
    setError(null)
    setEnviando(true)
    try {
      await accion()
    } catch (e) {
      setError(e)
      if (e instanceof ErrorApi && e.codigo === 'ya_registrado') setPaso('pin')
    } finally {
      setEnviando(false)
    }
  }

  const entrarATarjeta = (tc: TarjetaCliente) => {
    setTarjeta(tc)
    setPaso(tc.debe_cambiar_pin ? 'nuevo-pin' : 'tarjeta')
  }

  const cambiarIdioma = () => {
    const otro: Idioma = idioma === 'es' ? 'en' : 'es'
    guardarIdioma(otro)
    setIdioma(otro)
  }

  if (paso === 'cargando') return <div className="cargando" aria-label="Cargando" />
  if (paso === 'no-existe' || !negocio) {
    return (
      <main className="pub pausado">
        <div className="icono">🔍</div>
        <h2>{t.noExiste}</h2>
        <p className="sub">{t.revisaQr}</p>
      </main>
    )
  }

  const bienvenida = bienvenidaDe(negocio, idioma)

  return (
    <IdiomaContexto.Provider value={idioma}>
      <Marco negocio={negocio} paso={paso} bienvenida={bienvenida} onIdioma={cambiarIdioma}>
        {!negocio.activo && <p className="aviso info">{t.pausado}</p>}

        {error !== null && <p className="aviso error" role="alert">{mensaje(error, idioma)}</p>}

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
            onAtras={() => { setError(null); setPaso('telefono') }}
            onEnviar={(pin) =>
              enviar(async () => {
                const tc = await api<TarjetaCliente>('/entrar', { cuerpo: { telefono, pin } })
                setPinEntrada(pin)
                entrarATarjeta(tc)
              })
            }
          />
        )}

        {paso === 'registro' && (
          <FormRegistro
            telefono={telefono}
            enviando={enviando}
            onAtras={() => { setError(null); setPaso('telefono') }}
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

      </Marco>
    </IdiomaContexto.Provider>
  )
}

export function FormTelefono(p: {
  valor: string
  onCambio: (v: string) => void
  enviando: boolean
  onEnviar: () => void
  enfocar?: boolean // false en la muestra de la landing: que no robe el foco a la página
}) {
  const t = useTextos()
  const digitos = p.valor.replace(/\D/g, '')
  const submit = (e: FormEvent) => { e.preventDefault(); p.onEnviar() }
  return (
    <form onSubmit={submit}>
      <h2>{t.hola}</h2>
      <p className="sub">{t.escribeCelular}</p>
      <label className="campo">
        <span>{t.numeroCelular}</span>
        <input
          type="tel" inputMode="tel" autoComplete="tel-national" placeholder="55 1234 5678"
          value={p.valor} onChange={(e) => p.onCambio(e.target.value)} autoFocus={p.enfocar ?? true}
        />
      </label>
      <button className="boton" disabled={p.enviando || digitos.length < 10}>{t.continuar}</button>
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
  const t = useTextos()
  const [pin, setPin] = useState('')
  return (
    <form onSubmit={(e) => { e.preventDefault(); p.onEnviar(pin) }}>
      <h2>{t.escribePin}</h2>
      <p className="sub">{t.pinDe(p.telefono)}</p>
      <CampoPin etiqueta={t.pin} valor={pin} onCambio={setPin} autoFocus />
      <button className="boton" disabled={p.enviando || pin.length !== 4}>{t.entrar}</button>
      <p style={{ textAlign: 'center', marginTop: 10 }}>
        <button type="button" className="enlace" onClick={p.onAtras}>{t.cambiarNumero}</button>
      </p>
      <p className="sub" style={{ textAlign: 'center', fontSize: '0.88rem' }}>{t.olvidastePin}</p>
    </form>
  )
}

export function FormRegistro(p: {
  telefono: string
  enfocar?: boolean
  enviando: boolean
  onAtras: () => void
  onEnviar: (nombre: string, pin: string) => void
}) {
  const t = useTextos()
  const [nombre, setNombre] = useState('')
  const [pin, setPin] = useState('')
  const [pin2, setPin2] = useState('')
  const [acepta, setAcepta] = useState(false)
  const pinsDistintos = pin2.length === 4 && pin !== pin2
  const valido = nombre.trim() && pin.length === 4 && pin === pin2 && acepta
  return (
    <form onSubmit={(e) => { e.preventDefault(); if (valido) p.onEnviar(nombre.trim(), pin) }}>
      <h2>{t.creaTarjeta}</h2>
      <p className="sub">{t.primeraVez(p.telefono)}</p>
      <label className="campo">
        <span>{t.comoTeLlamas}</span>
        <input
          autoComplete="given-name" maxLength={60} placeholder={t.tuNombre} value={nombre}
          onChange={(e) => setNombre(e.target.value)} autoFocus={p.enfocar ?? true}
        />
      </label>
      <CampoPin etiqueta={t.creaPin} valor={pin} onCambio={setPin} />
      <CampoPin etiqueta={t.repitePin} valor={pin2} onCambio={setPin2} />
      {pinsDistintos && <p className="aviso error">{t.pinsDistintos}</p>}
      <label className="check">
        <input type="checkbox" checked={acepta} onChange={(e) => setAcepta(e.target.checked)} />
        <span>
          {t.aceptoAntes}<a href="/privacidad" target="_blank" rel="noreferrer">{t.aceptoAviso}</a>{t.aceptoDespues}
        </span>
      </label>
      <button className="boton" disabled={p.enviando || !valido}>{t.crearTarjeta}</button>
      <p style={{ textAlign: 'center', marginTop: 10 }}>
        <button type="button" className="enlace" onClick={p.onAtras}>{t.cambiarNumero}</button>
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
  const t = useTextos()
  const [actual, setActual] = useState('')
  const [pin, setPin] = useState('')
  const [pin2, setPin2] = useState('')
  const pinActual = p.pinActual || actual
  const distintos = pin2.length === 4 && pin !== pin2
  const valido = pinActual.length === 4 && pin.length === 4 && pin === pin2
  return (
    <form onSubmit={(e) => { e.preventDefault(); if (valido) p.onEnviar(pinActual, pin) }}>
      <h2>{t.creaTuPin}</h2>
      <p className="sub">{t.pinDeCaja(p.nombre)}</p>
      {!p.pinActual && (
        <CampoPin etiqueta={t.pinQueTeDieron} valor={actual} onCambio={setActual} autoFocus />
      )}
      <CampoPin etiqueta={t.pinNuevo} valor={pin} onCambio={setPin} autoFocus={!!p.pinActual} />
      <CampoPin etiqueta={t.repitePinNuevo} valor={pin2} onCambio={setPin2} />
      {distintos && <p className="aviso error">{t.pinsDistintos}</p>}
      <button className="boton" disabled={p.enviando || !valido}>{t.guardarPin}</button>
    </form>
  )
}

/**
 * Todo lo que rodea al formulario o a la tarjeta: botón de idioma, cabecera, adornos del estilo
 * y pie. La usan la página del cliente y la muestra de estilos de la landing.
 * La clase paso-* deja que cada estilo se vea distinto al entrar y en la tarjeta.
 */
export function Marco(p: {
  negocio: InfoNegocio
  paso: Paso
  bienvenida: string
  onIdioma?: () => void
  children: ReactNode
}) {
  const idioma = useIdioma()
  const t = TEXTOS[idioma]
  const { negocio, paso } = p
  const enTarjeta = paso === 'tarjeta' || paso === 'nuevo-pin'
  const meta = negocio.recompensas.at(-1)
  const clases = ['pub', `paso-${paso}`, negocio.ingles && 'con-idioma', !negocio.activo && 'inactivo']
  return (
    <main className={clases.filter(Boolean).join(' ')}>
      {negocio.ingles && p.onIdioma && (
        // lang del idioma al que cambia: el lector de pantalla lo pronuncia bien.
        <button type="button" className="idioma" lang={idioma === 'es' ? 'en' : 'es'} onClick={p.onIdioma}>
          {t.cambiarIdioma}
        </button>
      )}
      <header className="pub-cabecera">
        {negocio.tema.logo_url && <img src={negocio.tema.logo_url} alt="" />}
        <h1>{negocio.nombre}</h1>
        {paso === 'tarjeta' && <p className="pub-tipo">{t.tipo}</p>}
        {!enTarjeta && <p>{p.bienvenida}</p>}
        {/* Calcomanía con el premio: solo la usan algunos estilos (papel picado). */}
        {meta && (
          <p className="pub-estrella" aria-hidden>
            {t.estrella(meta.sellos, nombrePremio(meta, idioma))}
          </p>
        )}
      </header>
      {/* Adornos del estilo (banderitas, letrero, puntos…): decorativos, cada estilo decide. */}
      <div className="adorno" aria-hidden>
        {Array.from({ length: 6 }, (_, i) => <span key={i} />)}
      </div>
      {p.children}
      <footer className="pub-pie">
        <a href="/privacidad">{t.privacidad}</a>
        <span>{t.hechoCon}</span>
      </footer>
    </main>
  )
}
