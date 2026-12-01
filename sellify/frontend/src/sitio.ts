const base = import.meta.env.VITE_DOMINIO_BASE || 'sellos.plicdreft.com'

/** <slug>.sellos.plicdreft.com → negocio; sellos.plicdreft.com (o localhost) → landing. */
export const esNegocio = location.hostname.endsWith(`.${base}`)
