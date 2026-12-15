import { API_BASE } from './config.js'

// ===========================================
// ACCESO A LA API Y GESTIÓN DE ERRORES
// Todas las peticiones al backend pasan por aquí. Los fallos se convierten
// en uno de estos tres errores, para que el resto de módulos los distinga:
//   - SesionCaducada: el servidor respondió 401 (además vuelve al login).
//   - ErrorConexion:  no se pudo contactar con el servidor.
//   - ApiError:       el servidor respondió con un error (400, 403, 500...).
// describirError(err) da un mensaje apto para mostrar al usuario.
// ===========================================

// El servidor responde 401 cuando no hay sesión válida (nunca iniciada o caducada).
// auth.js registra aquí qué hacer en ese caso (volver a la pantalla de login).
let alNoAutenticado = () => {}

// Permite que el módulo de autenticación conecte su acción para sesiones no válidas.
export function setUnauthorizedHandler(fn) { alNoAutenticado = fn }

export class SesionCaducada extends Error {
  constructor() { super('Sesión no válida o caducada'); this.name = 'SesionCaducada' }
}

export class ErrorConexion extends Error {
  constructor(causa) { super('No se puede conectar con el servidor'); this.name = 'ErrorConexion'; this.cause = causa }
}

export class ApiError extends Error {
  // `mensaje` viene del campo "error" de la respuesta (server/errors.py).
  constructor(mensaje, status, data) {
    super(mensaje); this.name = 'ApiError'; this.status = status; this.data = data
  }
}

// Mensaje legible para cualquier error capturado.
export function describirError(err) {
  if (err instanceof SesionCaducada || err instanceof ErrorConexion || err instanceof ApiError) return err.message
  return 'Error inesperado'
}

// Devuelve { ok, status, data }. `method` permite peticiones como DELETE; si se omite,
// con body usa POST y sin body GET. Un 401 avisa al manejador salvo con silent401.
// Un fallo de red lanza ErrorConexion; los demás códigos se devuelven para que el llamador los gestione.
export async function fetchApiStatus(endpoint, body = null, { silent401 = false, method = null } = {}) {
  // Por defecto, con body realiza POST y sin body realiza GET.
  const options = { method: method || (body ? 'POST' : 'GET') }
  if (body !== null) {
    options.headers = { 'Content-Type': 'application/json' }
    options.body = JSON.stringify(body)
  }

  // Incluye credenciales de la misma web para que el servidor pueda validar la sesión.
  let res
  try {
    res = await fetch(`${API_BASE}${endpoint}`, { credentials: 'same-origin', ...options })
  } catch (err) {
    throw new ErrorConexion(err)
  }

  // Intenta leer JSON; si la respuesta no contiene JSON, data queda en null.
  let data = null
  try { data = await res.json() } catch { data = null }

  if (res.status === 401 && !silent401) {
    alNoAutenticado(data)   // data puede traer el motivo (p. ej. cuenta desactivada)
    throw new SesionCaducada()
  }
  return { ok: res.ok, status: res.status, data }
}

// Para los consumidores que solo necesitan el contenido: devuelve los datos
// si la respuesta es correcta y lanza ApiError si no lo es.
export async function fetchApi(endpoint, body = null) {
  const { ok, status, data } = await fetchApiStatus(endpoint, body)
  if (!ok) {
    // Sin JSON (p. ej. el proxy de Vite no llega al backend) no hay mensaje del servidor.
    const mensaje = (data && typeof data.error === 'string' && data.error) ||
      (status >= 500 ? 'El servidor no está disponible' : `Error ${status}`)
    throw new ApiError(mensaje, status, data)
  }
  return data
}
