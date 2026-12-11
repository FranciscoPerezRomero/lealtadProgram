/**
 * Muestra de los estilos de tarjeta para la landing (sellos.plicdreft.com/muestra).
 * Son las mismas piezas que ve el cliente (Marco, formularios y Tarjeta) con negocios de
 * ejemplo y sin hablar con la API. La landing la pone en un iframe dentro de un celular y
 * le cambia el estilo, la vista y el color con postMessage.
 */
import { useEffect, useState } from 'react'
import type { Estilo, InfoNegocio, TarjetaCliente } from '../api'
import { aplicarTema, ESTILOS } from '../tema'
import { bienvenidaDe, IdiomaContexto } from './idioma'
import { FormTelefono, FormRegistro, Marco } from './Publico'
import { Tarjeta } from './Tarjeta'
import './publico.css'
import './estilos-tarjeta.css'

export type Vista = 'tarjeta' | 'telefono' | 'registro'
export interface Pedido {
  estilo: Estilo
  vista: Vista
  color?: string
}

interface Ejemplo {
  nombre: string
  color: string
  emoji: string
  sellos: number
  premios: [number, string][] // [sellos, premio]; el último es la meta
}

// Un giro distinto por estilo, para que se vea para quién está pensado cada uno.
const EJEMPLOS: Record<Estilo, Ejemplo> = {
  clasico: { nombre: 'Café La Esquina', color: '#7a3b12', emoji: '☕', sellos: 7, premios: [[5, '1 galleta'], [10, '1 café gratis']] },
  limpio: { nombre: 'Estudio Uñas Lila', color: '#7c3aed', emoji: '💅', sellos: 5, premios: [[8, '1 manicure gratis']] },
  retro: { nombre: 'Panadería San Juan', color: '#9a3412', emoji: '🥐', sellos: 6, premios: [[10, '1 pan dulce gratis']] },
  papel_picado: { nombre: 'Paletas Doña Lupe', color: '#2f7d4a', emoji: '🍧', sellos: 6, premios: [[4, '1 agua fresca'], [8, '1 paleta gratis']] },
  perforado: { nombre: 'Barbería El Bigote', color: '#1e3a5f', emoji: '💈', sellos: 4, premios: [[6, '1 corte gratis']] },
  neon: { nombre: 'Bar La Luna', color: '#e11d74', emoji: '🍸', sellos: 7, premios: [[10, '1 cóctel gratis']] },
}

/** Logo de ejemplo: el emoji sobre un círculo del color del negocio. */
function logo(e: Ejemplo, color: string): string {
  const svg =
    `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><circle cx="50" cy="50" r="48" fill="${color}"/>` +
    `<text x="50" y="66" font-size="46" text-anchor="middle">${e.emoji}</text></svg>`
  return `data:image/svg+xml,${encodeURIComponent(svg)}`
}

function leerPedido(): Pedido {
  const q = new URLSearchParams(location.search)
  const estilo = q.get('estilo') as Estilo
  const vista = q.get('vista') as Vista
  return {
    estilo: ESTILOS.includes(estilo) ? estilo : 'clasico',
    vista: vista === 'telefono' || vista === 'registro' ? vista : 'tarjeta',
    color: q.get('color') ?? undefined,
  }
}

const esColor = (c?: string) => !!c && /^#[0-9a-f]{6}$/i.test(c)

export default function Muestra() {
  const [pedido, setPedido] = useState<Pedido>(leerPedido)
  const [telefono, setTelefono] = useState('55 1234 5678')
  const e = EJEMPLOS[pedido.estilo]
  const color = esColor(pedido.color) ? pedido.color! : e.color

  useEffect(() => {
    document.documentElement.classList.add('vitrina')
    document.documentElement.lang = 'es'
    const alMensaje = (m: MessageEvent) => {
      if (m.origin !== location.origin || m.data?.tipo !== 'sellito-muestra') return
      setPedido({ estilo: m.data.estilo, vista: m.data.vista, color: m.data.color })
      scrollTo({ top: 0 })
    }
    addEventListener('message', alMensaje)
    // Avisa a la landing que ya escucha (si el usuario eligió algo antes de que cargara).
    parent.postMessage({ tipo: 'sellito-muestra-lista' }, location.origin)
    return () => removeEventListener('message', alMensaje)
  }, [])

  const meta = e.premios.at(-1)!
  const negocio: InfoNegocio = {
    nombre: e.nombre,
    tema: { estilo: pedido.estilo, color_primario: color, icono_sello: e.emoji, logo_url: logo(e, color) },
    meta_sellos: meta[0],
    premio: meta[1],
    recompensas: e.premios.map(([sellos, premio]) => ({ sellos, premio })),
    doble_sello: null,
    ingles: false,
    activo: true,
    es_demo: true,
  }

  useEffect(() => {
    aplicarTema(negocio.tema)
  })

  const tarjeta: TarjetaCliente = {
    nombre: 'Rosa',
    token: 'muestra-sellito',
    sellos: e.sellos,
    meta_sellos: meta[0],
    premio: meta[1],
    premio_disponible: false,
    recompensas: e.premios.map(([sellos, premio], i, todos) => ({
      sellos, premio, es_meta: i === todos.length - 1, canjeado: false, disponible: false,
    })),
    canjes_total: 0,
    debe_cambiar_pin: false,
  }

  const nada = () => undefined
  return (
    <IdiomaContexto.Provider value="es">
      <Marco negocio={negocio} paso={pedido.vista} bienvenida={bienvenidaDe(negocio, 'es')}>
        {pedido.vista === 'tarjeta' && (
          // key: al cambiar de estilo se monta de nuevo y los sellos vuelven a caer.
          <Tarjeta
            key={pedido.estilo + color} inicial={tarjeta} enVivo={false}
            sello={{ emoji: e.emoji }} dobleSello={null} onSalir={nada}
          />
        )}
        {pedido.vista === 'telefono' && (
          <FormTelefono valor={telefono} onCambio={setTelefono} enviando={false} onEnviar={nada} enfocar={false} />
        )}
        {pedido.vista === 'registro' && (
          <FormRegistro telefono="55 1234 5678" enviando={false} onAtras={nada} onEnviar={nada} enfocar={false} />
        )}
      </Marco>
    </IdiomaContexto.Provider>
  )
}
