import { useEffect } from 'react'
import './landing.css'

const base = import.meta.env.VITE_DOMINIO_BASE || 'sellos.plicdreft.com'
// Acepta "2461234567", "52 246 123 4567" o "+522461234567": wa.me necesita la lada del país.
const digitos = import.meta.env.VITE_WHATSAPP?.replace(/\D/g, '')
const whatsapp = digitos?.length === 10 ? `52${digitos}` : digitos
const demo = `${location.protocol}//demo.${base}${location.port ? `:${location.port}` : ''}`
const mensajeWa = encodeURIComponent('Hola, me interesa Sellito para mi negocio.')

const planes = [
  { nombre: 'Básico', mes: 300, instalacion: 1000, incluye: ['Tu logo y colores', 'Premio personalizado', 'Cartel QR impreso', 'Panel para tus cajeros'] },
  { nombre: 'Pro', mes: 400, instalacion: 1500, incluye: ['Todo lo del Básico', 'Ícono de sello propio', 'Textos personalizados', 'Métricas del día'], destacado: true },
  { nombre: 'Premium', mes: 600, instalacion: 2500, incluye: ['Todo lo del Pro', 'Métricas avanzadas', 'Atención prioritaria'] },
]

function BotonContacto({ claro = false }: { claro?: boolean }) {
  if (!whatsapp) return null
  return (
    <a className={`l-boton ${claro ? 'lleno' : 'wa'}`} href={`https://wa.me/${whatsapp}?text=${mensajeWa}`} target="_blank" rel="noreferrer">
      Escríbeme por WhatsApp
    </a>
  )
}

export default function Landing() {
  useEffect(() => {
    document.title = 'Sellito · Tarjetas de lealtad digitales para tu negocio'
  }, [])
  return (
    <div className="landing">
      <nav className="l-nav">
        <div className="l-logo"><i>✓</i>Sellito</div>
        <a href="#demo" className="l-boton" style={{ padding: '9px 18px' }}>Ver demo</a>
      </nav>

      <section className="l-hero">
        <div>
          <h1>La tarjeta de sellos que tus clientes <em>no pueden perder</em></h1>
          <p>
            Tus clientes escanean un QR en el mostrador y su tarjeta vive en su celular, sin instalar nada.
            Tú das sellos desde tu teléfono en un segundo. Más visitas, cero tarjetas de cartón.
          </p>
          <div className="l-ctas">
            <a className="l-boton lleno" href={demo}>Probar como cliente</a>
            <BotonContacto />
          </div>
        </div>
        <div className="l-cel" aria-hidden>
          <div className="l-cel-pantalla">
            <div className="l-cel-cab">Cafetería Lupita</div>
            <div className="l-cel-cuerpo">
              <div className="l-cel-sellos">
                {Array.from({ length: 10 }, (_, i) => <span key={i} className={i < 7 ? 'si' : ''}>{i < 7 ? '☕' : ''}</span>)}
              </div>
              <p>Te faltan 3 sellos para tu café gratis</p>
            </div>
          </div>
        </div>
      </section>

      <section>
        <h2 className="l-titulo">Así funciona</h2>
        <p className="l-bajada">Listo en un día. Sin app, sin aparatos extra.</p>
        <div className="l-pasos">
          <div className="l-paso"><h3>Pones el QR en tu mostrador</h3><p>Te entregamos el cartel con los colores y el logo de tu negocio.</p></div>
          <div className="l-paso"><h3>Tu cliente lo escanea</h3><p>Escribe su número y en segundos tiene su tarjeta. La próxima vez entra directo.</p></div>
          <div className="l-paso"><h3>Tú le das su sello</h3><p>Escaneas su código con tu celular, un toque y listo. Su tarjeta se actualiza al instante.</p></div>
        </div>
      </section>

      <section>
        <h2 className="l-titulo">Hecho para negocios de barrio</h2>
        <ul className="l-ventajas">
          <li><b>Nada que instalar</b>Funciona en cualquier celular con cámara, también con señal débil.</li>
          <li><b>Con tu marca</b>Tu logo, tus colores y tus premios, incluso premios en el camino. Tus clientes ven tu negocio, no el nuestro.</li>
          <li><b>Sin trampas</b>Cada cliente tiene un PIN, y un límite de tiempo evita sellos repetidos en la misma visita.</li>
          <li><b>Sabes cómo vas</b>Ve cuántos sellos y premios diste hoy y cuántos clientes nuevos llegaron.</li>
        </ul>
      </section>

      <section>
        <h2 className="l-titulo">Precios claros</h2>
        <p className="l-bajada">Pago mensual, sin contratos forzosos. Precios en pesos mexicanos.</p>
        <div className="l-planes">
          {planes.map((p) => (
            <div key={p.nombre} className={`l-plan${p.destacado ? ' destacado' : ''}`}>
              <h3>{p.nombre}</h3>
              <div className="l-precio">${p.mes}<small>/mes</small></div>
              <p className="l-instalacion">Instalación única: ${p.instalacion.toLocaleString('es-MX')}</p>
              <ul>{p.incluye.map((i) => <li key={i}>{i}</li>)}</ul>
            </div>
          ))}
        </div>
      </section>

      <section id="demo">
        <div className="l-demo">
          <h2>Pruébalo tú mismo, ahora</h2>
          <p>
            Abre la demo en tu celular y crea una tarjeta. Luego, en otro dispositivo, entra al panel con{' '}
            <code>cajero@demo.mx</code> / <code>demo1234</code> y dale un sello: verás cómo se actualiza al instante.
          </p>
          <div className="l-ctas">
            <a className="l-boton lleno" href={demo}>Tarjeta del cliente</a>
            <a className="l-boton" href={`${demo}/panel`}>Panel del negocio</a>
            <BotonContacto claro />
          </div>
        </div>
      </section>

      <footer className="l-pie">Sellito · Tarjetas de lealtad digitales · Hecho en México</footer>
    </div>
  )
}
