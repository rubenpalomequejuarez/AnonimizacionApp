import { API_BASE } from './config.js'

// El servidor responde 401 cuando no hay sesión válida (nunca iniciada o caducada).
// auth.js registra aquí qué hacer en ese caso (volver a la pantalla de login).
let alNoAutenticado = () => {}

// Permite que el módulo de autenticación conecte su acción para sesiones no válidas.
export function setUnauthorizedHandler(fn) { alNoAutenticado = fn }

// Error específico para distinguir una sesión caducada de otros fallos de API.
export class SesionCaducada extends Error {
  constructor() { super('Sesión no válida o caducada'); this.name = 'SesionCaducada' }
}

// Devuelve { ok, status, data }. Un 401 avisa al manejador de sesión y lanza SesionCaducada
// (salvo con silent401, que usa el propio login para mostrar "contraseña incorrecta").
export async function fetchApiStatus(endpoint, body = null, { silent401 = false } = {}) {
  // Con body realiza POST JSON; sin body realiza GET.
  const options = body
    ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }
    : { method: 'GET' }

  // Incluye credenciales de la misma web para que el servidor pueda validar la sesión.
  const res = await fetch(`${API_BASE}${endpoint}`, { credentials: 'same-origin', ...options })

  // Intenta leer JSON; si la respuesta no contiene JSON, data queda en null.
  let data = null
  try { data = await res.json() } catch { data = null }

  if (res.status === 401 && !silent401) {
    alNoAutenticado(data)   // data puede traer el motivo (p. ej. cuenta desactivada)
    throw new SesionCaducada()
  }
  return { ok: res.ok, status: res.status, data }
}

// Atajo para los consumidores que solo necesitan el contenido de la respuesta.
export async function fetchApi(endpoint, body = null) {
  const { data } = await fetchApiStatus(endpoint, body)
  return data
}
