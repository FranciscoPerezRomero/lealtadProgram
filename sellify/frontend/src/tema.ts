import type { Tema } from './api'

/** Elige blanco o casi negro para el texto sobre un color de fondo (contraste WCAG). */
export function textoSobre(hex: string): string {
  const m = /^#?([0-9a-f]{6})$/i.exec(hex.trim())
  if (!m) return '#ffffff'
  const n = parseInt(m[1], 16)
  const canal = (v: number) => {
    const c = v / 255
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4
  }
  const l = 0.2126 * canal((n >> 16) & 255) + 0.7152 * canal((n >> 8) & 255) + 0.0722 * canal(n & 255)
  return (1.05) / (l + 0.05) >= (l + 0.05) / 0.05 ? '#ffffff' : '#111111'
}

/** Aplica el tema del negocio como variables CSS en :root. */
export function aplicarTema(tema: Tema): void {
  const raiz = document.documentElement.style
  const primario = tema.color_primario ?? '#1f2937'
  raiz.setProperty('--primario', primario)
  raiz.setProperty('--sobre-primario', textoSobre(primario))
  raiz.setProperty('--fondo', tema.color_secundario ?? '#f8f5f0')
  raiz.setProperty('--texto', tema.color_texto ?? '#1c1917')
  document.querySelector('meta[name="theme-color"]')?.setAttribute('content', primario)
  // iOS toma el ícono de "Agregar a inicio" de apple-touch-icon, no del manifest.
  const icono = tema.iconos_app?.['192']
  if (icono) document.querySelector('link[rel="apple-touch-icon"]')?.setAttribute('href', icono)
  if (tema.logo_url) document.querySelector('link[rel="icon"]')?.setAttribute('href', tema.logo_url)
}
