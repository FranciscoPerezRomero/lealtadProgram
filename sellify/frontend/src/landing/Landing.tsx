import { useCallback, useEffect, useRef, useState, type CSSProperties } from 'react'
import type { Estilo } from '../api'
import './landing.css'

const base = import.meta.env.VITE_DOMINIO_BASE || 'sellos.plicdreft.com'
// Acepta "2461234567", "52 246 123 4567" o "+522461234567": wa.me necesita la lada del país.
const digitos = import.meta.env.VITE_WHATSAPP?.replace(/\D/g, '')
const whatsapp = digitos?.length === 10 ? `52${digitos}` : digitos
const demo = `${location.protocol}//demo.${base}${location.port ? `:${location.port}` : ''}`
const mensajeWa = encodeURIComponent('Hola, me interesa Sellito para mi negocio.')

// Lo mismo que se le explica al vendedor (SELLITO_PAQUETE_INTERMEDIO.md). Sin costo de instalación.
const planes = [
  {
    clave: 'basico',
    nombre: 'Básico',
    mes: 300,
    resumen: 'Todo para empezar a dar sellos mañana.',
    incluye: [
      'Página con los colores de tu negocio',
      '6 estilos de tarjeta para elegir: clásico, limpio, retro, papel picado, perforado o neón',
      'Tu logo y tu mensaje de bienvenida',
      'Panel para escanear y dar sellos',
      'Tarjeta digital con el emoji de sello que elijas: ☕, 🍩, ★…',
      'Un premio al completar la tarjeta',
      'QR impreso para caja o barra',
      'Tu logo como ícono en el celular del cliente',
    ],
  },
  {
    clave: 'pro',
    nombre: 'Pro',
    mes: 400,
    resumen: 'Todo lo del Básico, y además:',
    nota: 'premios en el camino',
    incluye: [
      'Premios intermedios: a los 3 sellos una galleta, a los 10 un café',
      'Doble sello en los días que tú elijas, como los martes',
      'Sello con tu propia imagen, como tu logo',
      'Métricas: clientes registrados y premios entregados',
      'Tarjeta en español e inglés para tus clientes extranjeros',
    ],
  },
]

const pasos = [
  { titulo: 'Pegas el QR en tu mostrador', texto: 'Te lo damos impreso, listo para la caja o la barra.' },
  { titulo: 'Tu cliente lo escanea', texto: 'Escribe su celular y ya tiene su tarjeta. La próxima vez entra directo.' },
  { titulo: 'Le das su sello', texto: 'Escaneas su código desde tu teléfono. Su tarjeta se llena al instante.' },
]

function BotonContacto({ variante = 'wa' }: { variante?: 'wa' | 'claro' }) {
  if (!whatsapp) return null
  return (
    <a className={`l-boton ${variante}`} href={`https://wa.me/${whatsapp}?text=${mensajeWa}`} target="_blank" rel="noreferrer">
      Escríbeme por WhatsApp
    </a>
  )
}

// Los 6 estilos de tarjeta, con el tipo de negocio al que le quedan (la muestra usa uno así).
const estilos: { clave: Estilo; nombre: string; texto: string }[] = [
  { clave: 'clasico', nombre: 'Clásico', texto: 'Toldo de tienda y sellos puestos a mano. Para cafés y fondas.' },
  { clave: 'limpio', nombre: 'Limpio', texto: 'Blanco y ordenado, con barra de avance. Para estéticas y consultorios.' },
  { clave: 'retro', nombre: 'Retro', texto: 'Cartulina con timbre postal y máquina de escribir. Para panaderías.' },
  { clave: 'papel_picado', nombre: 'Papel picado', texto: 'Cartel de feria con banderitas. Para paleterías y taquerías.' },
  { clave: 'perforado', nombre: 'Perforado', texto: 'Tarjeta de plástico: cada sello es un hoyo. Para barberías y gimnasios.' },
  { clave: 'neon', nombre: 'Neón', texto: 'Letrero luminoso en una pared oscura. Para bares y lugares de noche.' },
]
const colores = ['#7a3b12', '#2f7d4a', '#34b89a', '#7c3aed', '#1e3a5f', '#e11d74']

function BotonEstilo({ e, activo, onElegir }: { e: (typeof estilos)[number]; activo: boolean; onElegir: () => void }) {
  return (
    <li>
      <button type="button" className="l-estilo" aria-pressed={activo} onClick={onElegir}>
        <span className={`l-mini ${e.clave}`} aria-hidden />
        <b>{e.nombre}</b>
        <small>{e.texto}</small>
      </button>
    </li>
  )
}

/**
 * Probador de estilos: la tarjeta de verdad (la página /muestra) dentro de un celular.
 * Los botones le mandan el estilo, la vista y el color por postMessage, sin recargarla.
 */
function Estilos() {
  const [estilo, setEstilo] = useState<Estilo>('clasico')
  const [vista, setVista] = useState<'tarjeta' | 'telefono'>('tarjeta')
  const [color, setColor] = useState<string | null>(null)
  const marco = useRef<HTMLIFrameElement>(null)

  const enviar = useCallback(() => {
    marco.current?.contentWindow?.postMessage(
      { tipo: 'sellito-muestra', estilo, vista, color: color ?? undefined },
      location.origin,
    )
  }, [estilo, vista, color])

  useEffect(() => {
    enviar()
    // Si el celular termina de cargar después de que el usuario eligió algo, se lo repetimos.
    const alListo = (m: MessageEvent) => {
      if (m.origin === location.origin && m.data?.tipo === 'sellito-muestra-lista') enviar()
    }
    addEventListener('message', alListo)
    return () => removeEventListener('message', alListo)
  }, [enviar])

  const elegir = (e: Estilo) => {
    setEstilo(e)
    setColor(null)
  }
  const boton = (e: (typeof estilos)[number]) => (
    <BotonEstilo key={e.clave} e={e} activo={e.clave === estilo} onElegir={() => elegir(e.clave)} />
  )

  return (
    <section className="l-seccion l-estilos" id="estilos">
      <h2 className="l-titulo">Elige cómo se ve tu tarjeta</h2>
      <p className="l-bajada">
        Los seis estilos vienen en los dos paquetes. Toca uno y míralo en el celular, también con otro color.
      </p>
      <div className="l-probador">
        <ul className="l-estilos-lista">{estilos.slice(0, 3).map(boton)}</ul>
        <div className="l-centro">
          <div className="l-vistas" role="group" aria-label="Qué pantalla ver">
            <button type="button" aria-pressed={vista === 'tarjeta'} onClick={() => setVista('tarjeta')}>
              La tarjeta
            </button>
            <button type="button" aria-pressed={vista === 'telefono'} onClick={() => setVista('telefono')}>
              Al entrar
            </button>
          </div>
          <div className="l-telefono">
            <iframe
              ref={marco} src="/muestra?estilo=clasico&vista=tarjeta" loading="lazy"
              title="Vista previa de la tarjeta en un celular"
            />
          </div>
          <div className="l-colores" role="group" aria-label="Probar con otro color">
            <span>Con otro color:</span>
            {colores.map((c) => (
              <button
                key={c} type="button" aria-pressed={color === c} aria-label={`Color ${c}`}
                style={{ '--c': c } as CSSProperties} onClick={() => setColor(c)}
              />
            ))}
          </div>
        </div>
        <ul className="l-estilos-lista">{estilos.slice(3).map(boton)}</ul>
      </div>
    </section>
  )
}

// Tarjeta de muestra del hero: los sellos caen uno por uno al cargar la página.
function TarjetaMuestra() {
  return (
    <div className="l-muestra" aria-hidden>
      <div className="l-muestra-cab">
        <span className="l-muestra-logo">☕</span>
        <b>Café La Esquina</b>
      </div>
      <div className="l-muestra-sellos">
        {Array.from({ length: 10 }, (_, i) => (
          <span
            key={i}
            className={i < 7 ? 'lleno' : ''}
            style={{ '--i': i, '--giro': `${((i * 37) % 13) - 6}deg` } as CSSProperties}
          >
            {i < 7 ? '☕' : i + 1}
          </span>
        ))}
      </div>
      <p className="l-muestra-nota">¡te faltan 3 para tu café!</p>
    </div>
  )
}

export default function Landing() {
  useEffect(() => {
    document.title = 'Sellito · Tarjetas de sellos digitales para tu negocio'
  }, [])
  return (
    <div className="landing">
      <nav className="l-nav">
        <a className="l-marca" href="/">
          <span className="l-marca-sello">S</span>Sellito
        </a>
        <a href="#demo" className="l-boton chico">Ver la demo</a>
      </nav>

      <header className="l-hero">
        <div className="l-hero-texto">
          <h1>La tarjeta de sellos que nadie pierde</h1>
          <p>
            Tus clientes escanean un QR y su tarjeta vive en su celular, sin instalar nada.
            Tú das el sello desde tu teléfono en un segundo.
          </p>
          <div className="l-ctas">
            <a className="l-boton tinta" href={demo}>Probar como cliente</a>
            <BotonContacto />
          </div>
        </div>
        <div className="l-hero-arte">
          <TarjetaMuestra />
          <span className="l-calco menta">sin app</span>
          <span className="l-calco durazno">sin cartoncitos</span>
        </div>
      </header>

      <section className="l-seccion">
        <h2 className="l-titulo">Así funciona</h2>
        <ol className="l-pasos">
          {pasos.map((p) => (
            <li key={p.titulo}>
              <h3>{p.titulo}</h3>
              <p>{p.texto}</p>
            </li>
          ))}
        </ol>
      </section>

      <Estilos />

      <section className="l-seccion l-porque">
        <h2 className="l-titulo">¿Por qué digital?</h2>
        <div className="l-porque-grid">
          <p className="l-dicho">
            Las tarjetas de cartón se mojan, se olvidan en otra cartera o se quedan en la casa.
            <span>La digital siempre va en el celular.</span>
          </p>
          <ul className="l-ventajas">
            <li><b>Funciona en cualquier celular</b>Solo necesita la cámara. También con poca señal.</li>
            <li><b>Se ve como tu negocio</b>Tus colores, tu logo, tus premios y el estilo de tarjeta que más te guste. De 1 a 50 sellos, como tú decidas.</li>
            <li><b>Sin trampas</b>Cada cliente tiene un PIN y no se pueden dar dos sellos en la misma visita.</li>
          </ul>
        </div>
      </section>

      <section className="l-seccion" id="precios">
        <h2 className="l-titulo">Precios</h2>
        <p className="l-bajada">Pago mensual en pesos mexicanos. Sin costo de instalación y sin contrato forzoso.</p>
        <div className="l-planes">
          {planes.map((p) => (
            <article key={p.clave} className={`l-plan ${p.clave}`}>
              {p.nota && <span className="l-calco amarillo l-plan-nota">{p.nota}</span>}
              <h3>{p.nombre}</h3>
              <p className="l-precio">
                <b>${p.mes}</b> al mes
              </p>
              <p className="l-plan-resumen">{p.resumen}</p>
              <ul>{p.incluye.map((i) => <li key={i}>{i}</li>)}</ul>
            </article>
          ))}
        </div>
      </section>

      <section className="l-seccion" id="demo">
        <div className="l-demo">
          <h2>Pruébalo ahora</h2>
          <p>
            Abre la demo en tu celular y crea una tarjeta. En otro dispositivo entra al panel con{' '}
            <code>cajero@demo.mx</code> y la contraseña <code>demo1234</code>, dale un sello y mira cómo cae en la tarjeta.
          </p>
          <div className="l-ctas">
            <a className="l-boton claro" href={demo}>Abrir la tarjeta</a>
            <a className="l-boton borde" href={`${demo}/panel`}>Abrir el panel</a>
            <BotonContacto />
          </div>
        </div>
      </section>

      <footer className="l-pie">
        <span className="l-marca-sello">S</span>
        Sellito, tarjetas de sellos digitales. Hecho en México.
      </footer>
    </div>
  )
}
