/** Cliente mínimo de la API. Los errores llegan como {detail: {codigo, ...}}. */

export class ErrorApi extends Error {
  readonly status: number
  readonly codigo: string
  readonly datos: Record<string, unknown>

  constructor(status: number, codigo: string, datos: Record<string, unknown> = {}) {
    super(codigo)
    this.status = status
    this.codigo = codigo
    this.datos = datos
  }
}

export async function api<T>(ruta: string, opciones: { metodo?: string; cuerpo?: unknown } = {}): Promise<T> {
  let r: Response
  try {
    r = await fetch(`/api${ruta}`, {
      method: opciones.metodo ?? (opciones.cuerpo === undefined ? 'GET' : 'POST'),
      headers: opciones.cuerpo === undefined ? undefined : { 'Content-Type': 'application/json' },
      body: opciones.cuerpo === undefined ? undefined : JSON.stringify(opciones.cuerpo),
      credentials: 'same-origin',
    })
  } catch {
    throw new ErrorApi(0, 'sin_conexion')
  }
  if (r.status === 204) return undefined as T
  const datos = await r.json().catch(() => ({}))
  if (!r.ok) {
    const detalle = datos?.detail
    if (detalle && typeof detalle === 'object' && 'codigo' in detalle) {
      throw new ErrorApi(r.status, String(detalle.codigo), detalle)
    }
    throw new ErrorApi(r.status, r.status === 429 ? 'demasiados_intentos' : 'error_servidor')
  }
  return datos as T
}

// --- Tipos de la API -------------------------------------------------------

/** Estilo de la tarjeta (todos los planes). Sin estilo = 'clasico'. */
export type Estilo = 'clasico' | 'limpio' | 'retro' | 'papel_picado' | 'perforado' | 'neon'

export interface Tema {
  estilo?: Estilo
  color_primario?: string
  color_secundario?: string
  color_texto?: string
  icono_sello?: string
  texto_bienvenida?: string
  texto_bienvenida_en?: string
  logo_url?: string
  sello_url?: string // imagen del sello (Pro); gana sobre icono_sello
  iconos_app?: { '192': string; '512': string }
}

export interface Recompensa {
  sellos: number
  premio: string
  premio_en?: string // solo llega si la tarjeta ofrece inglés
}

/** Recompensa con lo que la tarjeta puede canjear ahora. La última es la meta. */
export interface RecompensaTarjeta extends Recompensa {
  es_meta: boolean
  canjeado: boolean // premio intermedio ya entregado en esta vuelta
  disponible: boolean
}

/** Días con doble sello (1 = lunes … 7 = domingo) y si hoy es uno. null = no hay. */
export interface DobleSello {
  dias: number[]
  hoy: boolean
}

export type Funcion = 'sello_personalizado' | 'metricas_dia' | 'premios_intermedios' | 'doble_sello' | 'ingles'

export interface InfoNegocio {
  nombre: string
  tema: Tema
  meta_sellos: number
  premio: string
  recompensas: Recompensa[]
  doble_sello: DobleSello | null
  ingles: boolean // ofrece el botón ES / EN (Pro)
  activo: boolean
  es_demo: boolean
}

export interface TarjetaCliente {
  nombre: string
  token: string
  sellos: number
  meta_sellos: number
  premio: string
  premio_disponible: boolean
  recompensas: RecompensaTarjeta[]
  canjes_total: number
  debe_cambiar_pin: boolean // entró con el PIN temporal que le dieron en caja
}

export interface TarjetaPanel extends TarjetaCliente {
  cliente_id: number
  telefono: string
  ultimo_sello_at: string | null
  proximo_sello_at: string | null
  cliente_desde: string
  sellos_sumados?: number // solo en la respuesta de dar sello: 2 en día de doble sello
}

export interface Usuario {
  email: string
  rol: 'dueno' | 'cajero'
  debe_cambiar_password: boolean
}

export interface EstadoPanel {
  negocio: string
  slug: string
  plan: string
  activo: boolean
  es_demo: boolean
  meta_sellos: number
  premio: string
  recompensas: Recompensa[]
  funciones: Record<Funcion, boolean>
  doble_sello: DobleSello | null
  horas_entre_sellos: number
  usuario: { email: string; rol: 'dueno' | 'cajero' }
  pagado_hasta: string | null
  aviso_pago: boolean
  dias_para_vencer: number | null
}

export interface Metricas {
  hoy: { clientes_nuevos: number; sellos: number; canjes: number }
  clientes_total: number
  premios_total: number
}
