const NOMBRES = ['lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábados', 'domingos']

/** [2, 5] → "Los martes y viernes"; 1 = lunes … 7 = domingo. */
export function diasDobleSello(dias: number[]): string {
  const lista = new Intl.ListFormat('es', { type: 'conjunction' }).format(dias.map((d) => NOMBRES[d - 1]))
  return dias.length === 7 ? 'Todos los días' : `Los ${lista}`
}
