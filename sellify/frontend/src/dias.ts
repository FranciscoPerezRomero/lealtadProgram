const NOMBRES = ['lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábados', 'domingos']
const NAMES = ['Mondays', 'Tuesdays', 'Wednesdays', 'Thursdays', 'Fridays', 'Saturdays', 'Sundays']

/** [2, 5] → "Los martes y viernes" (o "on Tuesdays and Fridays"); 1 = lunes … 7 = domingo. */
export function diasDobleSello(dias: number[], idioma: 'es' | 'en' = 'es'): string {
  if (idioma === 'en') {
    const lista = new Intl.ListFormat('en', { type: 'conjunction' }).format(dias.map((d) => NAMES[d - 1]))
    return dias.length === 7 ? 'every day' : `on ${lista}`
  }
  const lista = new Intl.ListFormat('es', { type: 'conjunction' }).format(dias.map((d) => NOMBRES[d - 1]))
  return dias.length === 7 ? 'Todos los días' : `Los ${lista}`
}
