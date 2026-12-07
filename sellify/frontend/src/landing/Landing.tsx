import { useEffect, type CSSProperties } from 'react'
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
      'Tu logo y tu mensaje de bienvenida',
      'Panel para escanear y dar sellos',
      'Tarjeta digital con sello ★',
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

      <section className="l-seccion l-porque">
        <h2 className="l-titulo">¿Por qué digital?</h2>
        <div className="l-porque-grid">
          <p className="l-dicho">
            Las tarjetas de cartón se mojan, se olvidan en otra cartera o se quedan en la casa.
            <span>La digital siempre va en el celular.</span>
          </p>
          <ul className="l-ventajas">
            <li><b>Funciona en cualquier celular</b>Solo necesita la cámara. También con poca señal.</li>
            <li><b>Se ve como tu negocio</b>Tus colores, tu logo y tus premios. De 1 a 50 sellos, como tú decidas.</li>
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
