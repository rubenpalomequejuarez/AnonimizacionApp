import { state } from '../state.js'
import { fetchApi, fetchApiStatus } from '../api.js'
import { mostrarToast } from './toast.js'
import { renderEstadisticas, limpiarEstadisticas } from './adminStats.js'
import { iniciarMonitor, detenerMonitor } from './resourceMonitor.js'

// ===========================================
// PANEL DE ADMINISTRACIÓN
// El botón solo se muestra a los admins, pero la protección real está en el
// servidor: todo /admin/* responde 403 a cualquier otro rol.
// Los datos se pintan con textContent (nunca innerHTML): son nombres escritos por usuarios.
// ===========================================

const modal        = document.getElementById('modal-admin')
const botonAdmin   = document.getElementById('boton-admin')
const tablaUsuarios = document.getElementById('tabla-usuarios')
const formNuevo    = document.getElementById('form-nuevo-usuario')
const seccionReset = document.getElementById('seccion-reset-clave')
const formReset    = document.getElementById('form-reset-clave')
const etiquetaReset = document.getElementById('reset-clave-usuario')

// Copia de MIN_PASSWORD_LENGTH y ROLES de server/config.py, solo para avisar antes de enviar:
// el servidor es quien valida. Si cambian allí, actualízalos aquí.
const MIN_CLAVE = 8
const ROLES     = ['user', 'admin']
let usuarioReset = null   // usuario cuya contraseña se está restableciendo

// Muestra el botón de administración y el monitor de recursos solo a los admins
// (lo llama auth.js al entrar).
export function actualizarVisibilidadAdmin(user) {
  const esAdmin = user?.role === 'admin'
  botonAdmin.hidden = !esAdmin
  if (esAdmin) iniciarMonitor()
  else detenerMonitor()
}

// Al salir o caducar la sesión: cierra el panel y borra datos y contraseñas escritas,
// para que no los encuentre quien entre después en la misma pestaña.
export function limpiarAdmin() {
  cerrarAdmin()
  tablaUsuarios.replaceChildren()
  limpiarEstadisticas()
  marcarPestana(pestanas[0])   // el siguiente admin que entre empieza en la primera pestaña
  botonAdmin.hidden = true
  detenerMonitor()
}

// ===========================================
// APERTURA, CIERRE Y PESTAÑAS
// ===========================================

// Al abrir se recarga la pestaña que estuviera activa.
function abrirAdmin() {
  modal.style.display = 'flex'
  activarPestana(pestanaActiva())
}

function cerrarAdmin() {
  modal.style.display = 'none'
  cerrarReset()
  formNuevo.reset()
}

botonAdmin.addEventListener('click', abrirAdmin)
document.getElementById('cerrar-admin').addEventListener('click', cerrarAdmin)
modal.addEventListener('click', e => { if (e.target === modal) cerrarAdmin() })
document.addEventListener('keydown', e => {
  if (e.key === 'Escape' && modal.style.display === 'flex') cerrarAdmin()
})

// Cada pestaña indica en data-panel el id de su panel. Una sección nueva necesita su HTML
// y, si carga datos del servidor, su función aquí (se llama cada vez que se muestra).
const CARGAR_PANEL = {
  'panel-admin-usuarios':     renderUsuarios,
  'panel-admin-estadisticas': renderEstadisticas,
}
const pestanas = [...modal.querySelectorAll('.pestana-admin')]

// Marca la pestaña como activa y muestra solo su panel (sin cargar datos).
function marcarPestana(pestana) {
  pestanas.forEach(p => {
    const activa = p === pestana
    p.classList.toggle('activa', activa)
    p.setAttribute('aria-selected', String(activa))
    document.getElementById(p.dataset.panel).hidden = !activa
  })
}

function activarPestana(pestana) {
  marcarPestana(pestana)
  CARGAR_PANEL[pestana.dataset.panel]?.()
}

pestanas.forEach(pestana => pestana.addEventListener('click', () => activarPestana(pestana)))

const pestanaActiva = () => pestanas.find(p => p.classList.contains('activa')) || pestanas[0]

// ===========================================
// PETICIONES
// ===========================================

// Envía una acción de admin. Las respuestas correctas devuelven la lista actualizada de usuarios.
// Si falla, muestra el error y repinta para deshacer el cambio visual del control.
// `control` se desactiva mientras dura la petición (evita dobles envíos y peticiones que se pisan).
async function enviarAccion(endpoint, body, mensajeOk, control) {
  if (control) control.disabled = true
  try {
    const { ok, data } = await fetchApiStatus(endpoint, body)
    if (!ok) {
      mostrarToast(data?.error || 'No se pudo completar la operación', 'error')
      renderUsuarios()
      return false
    }
    mostrarToast(mensajeOk)
    if (Array.isArray(data?.users)) pintarUsuarios(data.users)
    return true
  } catch (e) {
    // Si la sesión caducó, auth.js ya ha mostrado el login; cualquier otro fallo es de red.
    if (e?.name !== 'SesionCaducada') {
      mostrarToast('No se puede conectar con el servidor', 'error')
      renderUsuarios()
    }
    return false
  } finally {
    if (control) control.disabled = false
  }
}

const rutaUsuario = (nombre, accion) => `/admin/users/${encodeURIComponent(nombre)}/${accion}`

// ===========================================
// TABLA DE USUARIOS
// ===========================================

async function renderUsuarios() {
  try {
    const lista = await fetchApi('/admin/users')
    if (!Array.isArray(lista)) throw new Error(lista?.error || 'Respuesta inesperada')
    if (state.usuario?.role !== 'admin') return   // la sesión se cerró mientras llegaba la respuesta
    pintarUsuarios(lista)
  } catch (e) {
    if (e?.name === 'SesionCaducada') return
    tablaUsuarios.replaceChildren(filaMensaje('Error cargando usuarios'))
  }
}

function filaMensaje(texto) {
  const tr = document.createElement('tr')
  const td = document.createElement('td')
  td.colSpan = 5
  td.className = 'celda-vacia'
  td.textContent = texto
  tr.append(td)
  return tr
}

function celda(...hijos) {
  const td = document.createElement('td')
  td.append(...hijos)
  return td
}

function formatearFecha(iso) {
  if (!iso) return '—'
  const fecha = new Date(iso)
  return Number.isNaN(fecha.getTime()) ? '—' : fecha.toLocaleDateString('es-ES')
}

function pintarUsuarios(lista) {
  if (lista.length === 0) {
    tablaUsuarios.replaceChildren(filaMensaje('No hay usuarios'))
    return
  }
  tablaUsuarios.replaceChildren(...lista.map(crearFilaUsuario))
}

function crearFilaUsuario(u) {
  // El admin no puede quitarse permisos a sí mismo (el servidor también lo impide).
  const esYo = u.username === state.usuario?.username
  const tr = document.createElement('tr')
  tr.classList.toggle('fila-inactiva', !u.active)

  const nombre = document.createElement('span')
  nombre.textContent = u.username
  if (esYo) {
    const tu = document.createElement('span')
    tu.className = 'etiqueta-propietario'
    tu.textContent = 'tú'
    nombre.append(tu)
  }

  const rol = document.createElement('select')
  rol.setAttribute('aria-label', `Rol de ${u.username}`)
  for (const valor of ROLES) rol.add(new Option(valor, valor, false, valor === u.role))
  rol.disabled = esYo
  rol.addEventListener('change', () =>
    enviarAccion(rutaUsuario(u.username, 'role'), { role: rol.value }, `"${u.username}" ahora es ${rol.value}`, rol))

  const activo = document.createElement('input')
  activo.type = 'checkbox'
  activo.checked = u.active
  activo.disabled = esYo
  activo.setAttribute('aria-label', `${u.username} activo`)
  activo.addEventListener('change', () =>
    enviarAccion(rutaUsuario(u.username, 'active'), { active: activo.checked },
                 `"${u.username}" ${activo.checked ? 'activado' : 'desactivado'}`, activo))

  // La propia contraseña no se cambia aquí: invalidaría la sesión actual y expulsaría al admin.
  const reset = document.createElement('button')
  reset.type = 'button'
  reset.className = 'boton-admin-secundario'
  reset.textContent = 'Restablecer'
  reset.disabled = esYo
  if (esYo) reset.title = 'Usa manage_users.py passwd para cambiar tu propia contraseña'
  reset.addEventListener('click', () => abrirReset(u.username))

  tr.append(celda(nombre), celda(rol), celda(activo), celda(formatearFecha(u.created)), celda(reset))
  return tr
}

// ===========================================
// FORMULARIOS
// ===========================================

// Comprueba en el cliente lo básico para dar aviso inmediato; el servidor vuelve a validarlo todo.
function claveValida(form) {
  const { password, confirm } = form.elements
  if (password.value.length < MIN_CLAVE) {
    mostrarToast(`La contraseña debe tener al menos ${MIN_CLAVE} caracteres`, 'error')
    return false
  }
  if (password.value !== confirm.value) {
    mostrarToast('Las contraseñas no coinciden', 'error')
    return false
  }
  return true
}

formNuevo.addEventListener('submit', async e => {
  e.preventDefault()
  const { username, password, role } = formNuevo.elements
  const nombre = username.value.trim()
  if (!nombre) { mostrarToast('Introduce un nombre de usuario', 'error'); return }
  if (!claveValida(formNuevo)) return

  const ok = await enviarAccion('/admin/users',
    { username: nombre, password: password.value, role: role.value },
    `Usuario "${nombre}" creado`, formNuevo.querySelector('[type="submit"]'))
  if (ok) formNuevo.reset()
})

function abrirReset(nombre) {
  usuarioReset = nombre
  etiquetaReset.textContent = nombre
  formReset.reset()
  seccionReset.hidden = false
  formReset.elements.password.focus()
}

function cerrarReset() {
  usuarioReset = null
  formReset.reset()
  seccionReset.hidden = true
}

document.getElementById('cancelar-reset-clave').addEventListener('click', cerrarReset)

formReset.addEventListener('submit', async e => {
  e.preventDefault()
  if (!usuarioReset || !claveValida(formReset)) return
  const ok = await enviarAccion(rutaUsuario(usuarioReset, 'password'),
    { password: formReset.elements.password.value },
    `Contraseña de "${usuarioReset}" actualizada (sus sesiones abiertas se cierran)`,
    formReset.querySelector('[type="submit"]'))
  if (ok) cerrarReset()
})
