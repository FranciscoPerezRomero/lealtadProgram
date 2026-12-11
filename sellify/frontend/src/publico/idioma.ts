/** Tarjeta en español e inglés (Pro). Solo la parte del cliente; el panel sigue en español. */
import { createContext, useContext } from 'react'
import type { InfoNegocio, Recompensa } from '../api'

export type Idioma = 'es' | 'en'
const CLAVE = 'sellito-idioma'

/** El que eligió antes en este celular; si no, el del celular. Sin inglés, siempre español. */
export function idiomaInicial(ofreceIngles: boolean): Idioma {
  if (!ofreceIngles) return 'es'
  const guardado = localStorage.getItem(CLAVE)
  if (guardado === 'es' || guardado === 'en') return guardado
  return navigator.languages?.some((l) => l.toLowerCase().startsWith('es')) ? 'es'
    : navigator.language?.toLowerCase().startsWith('en') ? 'en' : 'es'
}

export function guardarIdioma(i: Idioma): void {
  localStorage.setItem(CLAVE, i)
  document.documentElement.lang = i
}

export const IdiomaContexto = createContext<Idioma>('es')
export const useIdioma = () => useContext(IdiomaContexto)

/** El premio en el idioma de la tarjeta; si el negocio no lo tradujo, en español. */
export const nombrePremio = (r: Recompensa, i: Idioma) => (i === 'en' && r.premio_en) || r.premio

const lista = (cosas: string[], i: Idioma) =>
  new Intl.ListFormat(i === 'en' ? 'en' : 'es', { type: 'conjunction' }).format(cosas)

export const TEXTOS = {
  es: {
    cambiarIdioma: 'English',
    tipo: 'Tarjeta de cliente',
    bienvenidaVarias: (premios: string[]) => `Junta sellos y gana ${lista(premios, 'es')}`,
    bienvenidaUna: (meta: number, premio: string) => `Junta ${meta} sellos y gana ${premio}`,
    pausado: 'Este programa está temporalmente pausado. Tus sellos se conservan.',
    noExiste: 'Este negocio no existe',
    revisaQr: 'Revisa que el código QR sea el correcto.',
    privacidad: 'Aviso de privacidad',
    hechoCon: 'Hecho con Sellito',
    estrella: (n: number, premio: string) => `${n} sellos = ${premio}`,
    // Teléfono
    hola: '¡Hola! 👋',
    escribeCelular: 'Escribe tu número de celular para ver tus sellos o crear tu tarjeta.',
    numeroCelular: 'Número de celular',
    continuar: 'Continuar',
    // PIN
    escribePin: 'Escribe tu PIN',
    pinDe: (tel: string) => `El PIN de 4 dígitos que creaste al registrarte con el ${tel}.`,
    pin: 'PIN',
    entrar: 'Entrar',
    cambiarNumero: 'Cambiar número',
    olvidastePin: '¿Olvidaste tu PIN? Pide en caja que te den uno nuevo.',
    // Registro
    creaTarjeta: 'Crea tu tarjeta',
    primeraVez: (tel: string) => `Es la primera vez que usas el ${tel} aquí.`,
    comoTeLlamas: '¿Cómo te llamas?',
    tuNombre: 'Tu nombre',
    creaPin: 'Crea un PIN de 4 dígitos',
    repitePin: 'Repite tu PIN',
    pinsDistintos: 'Los PIN no coinciden.',
    aceptoAntes: 'Acepto el ',
    aceptoAviso: 'aviso de privacidad',
    aceptoDespues: '. Solo se usa mi nombre y teléfono para este programa de lealtad.',
    crearTarjeta: 'Crear mi tarjeta',
    // PIN nuevo
    creaTuPin: 'Crea tu PIN',
    pinDeCaja: (nombre: string) =>
      `${nombre}, entraste con el PIN que te dieron en caja. Crea uno nuevo que solo tú conozcas.`,
    pinQueTeDieron: 'PIN que te dieron en caja',
    pinNuevo: 'Tu PIN nuevo de 4 dígitos',
    repitePinNuevo: 'Repite tu PIN nuevo',
    guardarPin: 'Guardar y ver mi tarjeta',
    // Tarjeta
    holaNombre: 'Hola, ',
    ganaste: (premios: string[]) => `🎉 ¡Ganaste ${lista(premios, 'es')}!`,
    muestraParaCanjear: (varios: boolean) => `Muestra tu código en caja para ${varios ? 'canjearlos' : 'canjearlo'}.`,
    deSellos: (meta: number) => `de ${meta} sellos`,
    sellosDe: (n: number, meta: number) => `${n} de ${meta} sellos`,
    faltan: (n: number, premio: string) => `Te ${n === 1 ? 'falta 1 sello' : `faltan ${n} sellos`} para ${premio}`,
    teQuedan: (n: number, resto: number) => `Llevas ${n} sellos: al canjear te quedan ${resto}.`,
    completa: 'Tarjeta completa',
    dobleHoy: '¡Hoy tus sellos valen doble!',
    dobleDias: (dias: string) => `${dias}, doble sello`,
    canjeado: 'Canjeado',
    listo: '¡Listo!',
    muestraCodigo: 'Muestra este código en caja para recibir tu sello',
    salir: 'Salir de este celular',
    // Aviso de privacidad
    volver: '← Volver',
    sinAviso: 'No se pudo cargar el aviso de privacidad.',
    avisoSoloEs: '',
  },
  en: {
    cambiarIdioma: 'Español',
    tipo: 'Loyalty card',
    bienvenidaVarias: (premios: string[]) => `Collect stamps and get ${lista(premios, 'en')}`,
    bienvenidaUna: (meta: number, premio: string) => `Collect ${meta} stamps and get ${premio}`,
    pausado: 'This program is paused for now. Your stamps are kept.',
    noExiste: 'This business does not exist',
    revisaQr: 'Check that you scanned the right QR code.',
    privacidad: 'Privacy notice',
    hechoCon: 'Made with Sellito',
    estrella: (n: number, premio: string) => `${n} stamps = ${premio}`,
    hola: 'Hi! 👋',
    escribeCelular: 'Enter your phone number to see your stamps or create your card.',
    numeroCelular: 'Phone number (10 digits)',
    continuar: 'Continue',
    escribePin: 'Enter your PIN',
    pinDe: (tel: string) => `The 4-digit PIN you created when you signed up with ${tel}.`,
    pin: 'PIN',
    entrar: 'Log in',
    cambiarNumero: 'Use another number',
    olvidastePin: 'Forgot your PIN? Ask at the counter for a new one.',
    creaTarjeta: 'Create your card',
    primeraVez: (tel: string) => `This is the first time ${tel} is used here.`,
    comoTeLlamas: 'What is your name?',
    tuNombre: 'Your name',
    creaPin: 'Create a 4-digit PIN',
    repitePin: 'Repeat your PIN',
    pinsDistintos: 'The PINs do not match.',
    aceptoAntes: 'I accept the ',
    aceptoAviso: 'privacy notice',
    aceptoDespues: '. Only my name and phone number are used, for this loyalty program.',
    crearTarjeta: 'Create my card',
    creaTuPin: 'Create your PIN',
    pinDeCaja: (nombre: string) =>
      `${nombre}, you logged in with the PIN from the counter. Create a new one that only you know.`,
    pinQueTeDieron: 'PIN you got at the counter',
    pinNuevo: 'Your new 4-digit PIN',
    repitePinNuevo: 'Repeat your new PIN',
    guardarPin: 'Save and see my card',
    holaNombre: 'Hi, ',
    ganaste: (premios: string[]) => `🎉 You won ${lista(premios, 'en')}!`,
    muestraParaCanjear: (varios: boolean) => `Show your code at the counter to redeem ${varios ? 'them' : 'it'}.`,
    deSellos: (meta: number) => `of ${meta} stamps`,
    sellosDe: (n: number, meta: number) => `${n} of ${meta} stamps`,
    faltan: (n: number, premio: string) => `${n} more ${n === 1 ? 'stamp' : 'stamps'} for ${premio}`,
    teQuedan: (n: number, resto: number) => `You have ${n} stamps: ${resto} left after you redeem.`,
    completa: 'Card complete',
    dobleHoy: 'Double stamps today!',
    dobleDias: (dias: string) => `Double stamps ${dias}`,
    canjeado: 'Redeemed',
    listo: 'Ready!',
    muestraCodigo: 'Show this code at the counter to get your stamp',
    salir: 'Log out on this phone',
    volver: '← Back',
    sinAviso: 'The privacy notice could not be loaded.',
    avisoSoloEs: 'This privacy notice is available in Spanish only.',
  },
} satisfies Record<Idioma, Record<string, unknown>>

export const useTextos = () => TEXTOS[useIdioma()]

/** La bienvenida en el idioma de la tarjeta: la del negocio (traducida si hay) o una automática. */
export function bienvenidaDe(negocio: InfoNegocio, idioma: Idioma): string {
  const t = TEXTOS[idioma]
  const premios = negocio.recompensas.map((r) => nombrePremio(r, idioma))
  return (
    (idioma === 'en' ? negocio.tema.texto_bienvenida_en : negocio.tema.texto_bienvenida) ||
    (premios.length > 1 ? t.bienvenidaVarias(premios) : t.bienvenidaUna(negocio.meta_sellos, premios[0]))
  )
}
