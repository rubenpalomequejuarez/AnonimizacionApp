import { state } from './state.js'
import { fetchApiStatus, setUnauthorizedHandler } from './api.js'
import { reiniciarVisor } from './pdf.js'
import { limpiarDocumentoChat } from './ui/chatbot.js'
import { actualizarVisibilidadAdmin, limpiarAdmin } from './ui/admin.js'

// ===========================================
// LOGIN Y SESIÓN
// La herramienta está oculta (clases auth-* en <body>) hasta que el servidor
// confirma la sesión. Eso mejora la experiencia, pero la protección real es
// que el backend rechaza con 401 toda petición sin sesión válida.
// ===========================================

const formulario = document.getElementById('formulario-login')
const campoUser  = document.getElementById('login-usuario')
const campoClave = document.getElementById('login-clave')
const botonMostrarClave = document.getElementById('login-mostrar-clave')
const cajaError  = document.getElementById('login-error')
const botonEnvio = document.getElementById('login-enviar')
const chipUser   = document.getElementById('usuario-actual')

const MODALES = ['modal-revision', 'modal-diccionario', 'modal-ajustes', 'modal-admin']

function mostrarClave(visible) {
  campoClave.type = visible ? 'text' : 'password'
  botonMostrarClave.setAttribute('aria-pressed', String(visible))
  const etiqueta = visible ? 'Ocultar contraseña' : 'Mostrar contraseña'
  botonMostrarClave.setAttribute('aria-label', etiqueta)
  botonMostrarClave.title = etiqueta
}

botonMostrarClave.addEventListener('click', () => {
  mostrarClave(campoClave.type === 'password')
})

// Cambia la pantalla visible según el estado de autenticación.
function setEstado(estado) {          // 'comprobando' | 'login' | 'app'
  document.body.classList.toggle('auth-comprobando', estado === 'comprobando')
  document.body.classList.toggle('auth-login',       estado === 'login')
}

// Muestra u oculta el mensaje de error del formulario.
function mostrarError(mensaje) {
  cajaError.textContent = mensaje
  cajaError.hidden      = !mensaje
}

// Al salir o caducar la sesión, limpia el documento anterior y cierra los modales.
function limpiarDatosLocales() {
  reiniciarVisor()
  MODALES.forEach(id => {
    const modal = document.getElementById(id)
    if (modal) modal.style.display = 'none'
  })
  const modalChat = document.getElementById('modal-chat')
  if (modalChat) {
    // Restaura el estado cerrado sin dejar un display inline que pueda ocultarlo al reabrirlo.
    modalChat.hidden = true
    modalChat.style.removeProperty('display')
  }
  document.getElementById('lista-diccionario').innerHTML = ''
  limpiarAdmin()
  state.usuario = null
}

// Limpia la sesión local, muestra el formulario y enfoca el campo apropiado.
function mostrarLogin(mensaje = '') {
  limpiarDatosLocales()
  campoClave.value = ''
  mostrarClave(false)
  mostrarError(mensaje)
  setEstado('login')
  const campo = campoUser.value ? campoClave : campoUser
  campo.focus()
}

// Guarda el usuario, actualiza el indicador de sesión y muestra la aplicación.
function entrarEnApp(user) {
  state.usuario = user

  chipUser.textContent = ''
  const nombre = document.createElement('span')
  nombre.textContent = user.username
  chipUser.append(nombre)
  if (user.role === 'admin') {
    const rol = document.createElement('span')
    rol.className   = 'usuario-rol'
    rol.textContent = 'admin'
    chipUser.append(rol)
  }
  chipUser.title = `Sesión iniciada como ${user.username}`
  actualizarVisibilidadAdmin(user)

  setEstado('app')
}

// Comprueba si ya existe una sesión válida al iniciar la aplicación.
export async function iniciarSesion() {
  setEstado('comprobando')
  try {
    const { data } = await fetchApiStatus('/session', null, { silent401: true })
    if (data && data.authenticated) { entrarEnApp(data.user); return }
    mostrarLogin(mensajeCuentaDesactivada(data))
  } catch {
    mostrarLogin('No se puede conectar con el servidor. ¿Está en marcha el backend?')
  }
}

// Si el servidor indica que la cuenta se ha desactivado, devuelve su mensaje; si no, cadena vacía.
function mensajeCuentaDesactivada(data) {
  return (data?.reason === 'account_disabled' && data.error) || ''
}

// Cualquier 401 posterior devuelve al login, explicando si es porque la cuenta se ha desactivado
setUnauthorizedHandler(data =>
  mostrarLogin(mensajeCuentaDesactivada(data) || 'La sesión ha caducado. Vuelve a iniciar sesión.'))

// Procesa el envío del formulario de login y muestra errores según la respuesta.
formulario.addEventListener('submit', async (e) => {
  e.preventDefault()
  const username = campoUser.value.trim()
  const password = campoClave.value
  if (!username || !password) { mostrarError('Introduce usuario y contraseña'); return }

  botonEnvio.disabled = true
  mostrarError('')
  try {
    const { ok, status, data } = await fetchApiStatus('/login', { username, password }, { silent401: true })
    if (ok && data && data.authenticated) {
      campoClave.value = ''
      mostrarClave(false)
      entrarEnApp(data.user)
      return
    }
    if (status === 429) {
      const minutos = Math.max(1, Math.ceil(((data && data.retry_after) || 60) / 60))
      mostrarError(`Demasiados intentos fallidos. Espera ${minutos} min e inténtalo de nuevo.`)
    } else {
      mostrarError((data && data.error) || 'No se pudo iniciar sesión')
    }
    campoClave.value = ''
    mostrarClave(false)
    campoClave.focus()
  } catch {
    mostrarError('No se puede conectar con el servidor')
  } finally {
    botonEnvio.disabled = false
  }
})

// Solicita cerrar la sesión en el servidor y limpia siempre el estado del cliente.
document.getElementById('boton-salir').addEventListener('click', async () => {
  // El índice contiene texto del PDF y debe eliminarse antes de abandonar la sesión.
  await limpiarDocumentoChat()
  try {
    await fetchApiStatus('/logout', {}, { silent401: true })
  } catch { /* aunque falle la red, se cierra en el cliente */ }
  mostrarLogin()
})
