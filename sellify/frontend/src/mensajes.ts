import { ErrorApi } from './api'

const hora = (iso: unknown) =>
  typeof iso === 'string'
    ? new Date(iso).toLocaleTimeString('es-MX', { hour: 'numeric', minute: '2-digit' })
    : 'más tarde'

/** Traduce un error de la API a un mensaje para la persona. */
export function mensaje(e: unknown): string {
  if (!(e instanceof ErrorApi)) return 'Algo salió mal. Intenta de nuevo.'
  const d = e.datos
  switch (e.codigo) {
    case 'sin_conexion': return 'Sin conexión. Revisa tu internet e intenta de nuevo.'
    case 'telefono_invalido': return 'Escribe un número de 10 dígitos.'
    case 'privacidad_requerida': return 'Para continuar acepta el aviso de privacidad.'
    case 'ya_registrado': return 'Este número ya está registrado. Entra con tu PIN.'
    case 'no_registrado': return 'Este número no está registrado.'
    case 'pin_incorrecto': {
      const n = Number(d.intentos_restantes)
      return `PIN incorrecto. Te quedan ${n} ${n === 1 ? 'intento' : 'intentos'}.`
    }
    case 'pin_bloqueado': return `Demasiados intentos. Intenta de nuevo a las ${hora(d.hasta)} o pide ayuda en caja.`
    case 'negocio_inactivo': return 'Este programa está temporalmente pausado. Tus sellos se conservan.'
    case 'negocio_no_encontrado': return 'Este negocio no existe.'
    case 'credenciales_invalidas': return 'Correo o contraseña incorrectos.'
    case 'password_incorrecta': return 'La contraseña actual no es correcta.'
    case 'password_igual': return 'La nueva contraseña debe ser distinta.'
    case 'demo_no_modificable': return 'En la demo no se puede cambiar la contraseña.'
    case 'tarjeta_no_encontrada': return 'Este QR no pertenece a una tarjeta de este negocio.'
    case 'cliente_no_encontrado': return 'No hay ningún cliente con ese número.'
    case 'muy_pronto': return `Ya recibió un sello hace poco. El siguiente se puede dar a las ${hora(d.proximo_sello_at)}.`
    case 'sellos_insuficientes': return `Aún no le alcanza para ${d.premio ?? 'el premio'} (${d.sellos} de ${d.meta_sellos} sellos).`
    case 'premio_ya_canjeado': return `${d.premio ?? 'Este premio'} ya se entregó en esta vuelta.`
    case 'recompensa_invalida': return 'Ese premio ya no existe. Recarga la página.'
    case 'pin_igual': return 'Elige un PIN distinto al que te dieron.'
    case 'requiere_plan': return 'Esta opción es del paquete Pro.'

    case 'solo_dueno': return 'Solo el dueño puede hacer esto.'
    case 'sin_sesion': return 'Tu sesión terminó. Vuelve a entrar.'
    case 'demasiados_intentos': return 'Demasiados intentos seguidos. Espera un minuto.'
    case 'datos_invalidos': return 'Revisa los datos e intenta de nuevo.'
    default: return 'Algo salió mal. Intenta de nuevo.'
  }
}
