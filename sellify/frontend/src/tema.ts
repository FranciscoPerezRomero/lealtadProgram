import type { Estilo, Tema } from './api'

type Rgb = [number, number, number]

function rgb(hex: string): Rgb | null {
  const m = /^#?([0-9a-f]{6})$/i.exec(hex.trim())
  if (!m) return null
  const n = parseInt(m[1], 16)
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255]
}

const hex = (c: Rgb) => '#' + c.map((v) => Math.round(v).toString(16).padStart(2, '0')).join('')

/** `a` al `pct` % sobre `b` (como color-mix de CSS, pero da un hex para poder medir el contraste). */
export function mezclar(a: string, pct: number, b: string): string {
  const x = rgb(a), y = rgb(b)
  if (!x || !y) return a
  return hex(x.map((v, i) => v * (pct / 100) + y[i] * (1 - pct / 100)) as Rgb)
}

function luminancia(color: string): number {
  const c = rgb(color)
  if (!c) return 1
  const canal = (v: number) => {
    const s = v / 255
    return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4
  }
  return 0.2126 * canal(c[0]) + 0.7152 * canal(c[1]) + 0.0722 * canal(c[2])
}

function contraste(a: string, b: string): number {
  const [x, y] = [luminancia(a), luminancia(b)].sort((m, n) => n - m)
  return (x + 0.05) / (y + 0.05)
}

/** Elige blanco o casi negro para el texto sobre un color de fondo (contraste WCAG). */
export function textoSobre(fondo: string): string {
  const l = luminancia(fondo)
  return 1.05 / (l + 0.05) >= (l + 0.05) / 0.05 ? '#ffffff' : '#111111'
}

export const ESTILOS: Estilo[] = ['clasico', 'limpio', 'retro', 'papel_picado', 'perforado', 'neon']

/**
 * Fondo de la página. Manda el color secundario que se eligió en Hatchway; si no hay, sale del
 * primario según el estilo. Neón siempre es oscuro: un secundario claro no aplica ahí.
 */
export function fondoDe(estilo: Estilo, primario: string, secundario?: string): string {
  const auto: Record<Estilo, string> = {
    clasico: '#f8f5f0',
    limpio: '#ffffff',
    retro: mezclar(primario, 28, '#efe4d0'), // cartulina teñida del color del negocio
    papel_picado: mezclar(primario, 10, '#fbf6ee'),
    perforado: mezclar(primario, 12, '#fbf8f3'),
    neon: mezclar(primario, 10, '#0c0b10'),
  }
  if (!secundario || !rgb(secundario)) return auto[estilo]
  if (estilo === 'neon' && luminancia(secundario) > 0.06) return auto.neon
  return secundario
}

const xml = (s: string) => s.replace(/[<>&'"]/g, (c) => `&#${c.charCodeAt(0)};`)

/** Papel tapiz con el emoji del sello, tenue y en diagonal (lo usa el estilo clásico). */
function patron(emoji: string): string {
  const e = xml(emoji)
  return (
    `<svg xmlns="http://www.w3.org/2000/svg" width="88" height="88" font-size="20" opacity=".13">` +
    `<text x="10" y="30" transform="rotate(-12 20 24)">${e}</text>` +
    `<text x="54" y="74" transform="rotate(10 64 68)">${e}</text></svg>`
  )
}

/** Aplica el tema del negocio: estilo en <html data-estilo> y colores como variables CSS. */
export function aplicarTema(tema: Tema): void {
  const raiz = document.documentElement
  const estilo: Estilo = ESTILOS.includes(tema.estilo as Estilo) ? (tema.estilo as Estilo) : 'clasico'
  const primario = tema.color_primario && rgb(tema.color_primario) ? tema.color_primario : '#1f2937'
  const fondo = fondoDe(estilo, primario, tema.color_secundario)
  // El color de texto elegido solo se respeta si se lee sobre el fondo; si no, blanco o negro.
  const texto = tema.color_texto && contraste(tema.color_texto, fondo) >= 4.5 ? tema.color_texto : textoSobre(fondo)

  raiz.dataset.estilo = estilo
  // El emoji del sello también decora: timbre, calcomanía y papel tapiz de algunos estilos.
  const emoji = tema.icono_sello || '★'
  raiz.style.setProperty('--emoji', JSON.stringify(emoji))
  raiz.style.setProperty('--patron', `url("data:image/svg+xml,${encodeURIComponent(patron(emoji))}")`)
  raiz.style.setProperty('--primario', primario)
  raiz.style.setProperty('--sobre-primario', textoSobre(primario))
  raiz.style.setProperty('--fondo', fondo)
  raiz.style.setProperty('--texto', texto)
  document.querySelector('meta[name="theme-color"]')?.setAttribute('content', estilo === 'neon' ? fondo : primario)
  // iOS toma el ícono de "Agregar a inicio" de apple-touch-icon, no del manifest.
  const icono = tema.iconos_app?.['192']
  if (icono) document.querySelector('link[rel="apple-touch-icon"]')?.setAttribute('href', icono)
  if (tema.logo_url) document.querySelector('link[rel="icon"]')?.setAttribute('href', tema.logo_url)
}
