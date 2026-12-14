import { fetchApiStatus } from '../api.js'

// ===========================================
// MONITOR DE RECURSOS (esquina inferior izquierda, solo admins)
// Consulta GET /admin/resources cada INTERVALO_MS y pinta CPU y RAM de cada
// contenedor (api, web y Ollama). Los datos los mide cAdvisor y los guarda Prometheus.
// Lo arranca y lo para admin.js, igual que el botón de Administración: ocultarlo es
// comodidad; la protección real es el 403 del servidor a quien no sea admin.
// ===========================================

// Prometheus recoge datos cada 1 segundo: consultar más a menudo devolvería lo mismo.
const INTERVALO_MS   = 1000  // entre el final de una consulta y el inicio de la siguiente
const UMBRAL_ALTO    = 70     // % a partir del cual la barra se pone ámbar
const UMBRAL_CRITICO = 90     // % a partir del cual la barra se pone roja

// Nombre visible de cada servicio de compose.yaml (si falta, se muestra el del servicio).
const NOMBRES = { api: 'Backend', web: 'Web', ollama: 'Modelos locales (Ollama)' }

// Texto para cada motivo de "available: false" que envía server/resources.py.
const AVISOS = {
  not_configured: 'Monitor no configurado en el servidor',
  unreachable:    'Prometheus no responde',
  no_data:        'Aún no hay datos de cAdvisor',
}
const AVISO_CONEXION = 'Sin conexión con el servidor'

const monitor = document.getElementById('monitor-recursos')
const cuerpo  = document.getElementById('monitor-filas')
const aviso   = document.getElementById('monitor-aviso')

const formatoPct = new Intl.NumberFormat('es-ES', { minimumFractionDigits: 1, maximumFractionDigits: 1 })

let activo = false
let temporizador = null
let filas = new Map()   // servicio -> { fila, estado, cpu: {barra, valor}, mem: {barra, valor} }
// Cada arranque/parada cambia la generación: una respuesta que llega tarde de una
// sesión anterior (otro usuario, logout) se descarta en vez de pintarse.
let generacion = 0

// ===========================================
// CONSTRUIR FILAS (createElement + textContent, nunca innerHTML)
// ===========================================

function crear(tag, clase, texto) {
  const el = document.createElement(tag)
  if (clase) el.className = clase
  if (texto) el.textContent = texto
  return el
}

function crearMedida() {
  const medida = crear('span', 'monitor-medida')
  const carril = crear('span', 'monitor-barra')
  const barra  = crear('span', 'monitor-relleno')
  const valor  = crear('span', 'monitor-valor', '—')
  carril.append(barra)
  medida.append(carril, valor)
  return { medida, barra, valor }
}

function crearFila(servicio) {
  const fila   = crear('div', 'monitor-fila')
  const nombre = crear('span', 'monitor-nombre', NOMBRES[servicio] || servicio)
  const estado = crear('span', 'monitor-estado')
  nombre.append(estado)
  const cpu = crearMedida()
  const mem = crearMedida()
  fila.append(nombre, cpu.medida, mem.medida)
  return { fila, estado, cpu, mem }
}

// Rehace las filas solo si cambia la lista de servicios; si no, se reutilizan
// (así la barra se anima de un valor al siguiente).
function asegurarFilas(servicios) {
  const iguales = servicios.length === filas.size && servicios.every(s => filas.has(s))
  if (iguales) return
  filas = new Map(servicios.map(s => [s, crearFila(s)]))
  cuerpo.replaceChildren(...[...filas.values()].map(f => f.fila))
}

// ===========================================
// PINTAR
// ===========================================

function pintarMedida({ barra, valor }, pct) {
  const hayDato = typeof pct === 'number'
  barra.style.width = hayDato ? `${pct}%` : '0'
  barra.classList.toggle('alto',    hayDato && pct >= UMBRAL_ALTO && pct < UMBRAL_CRITICO)
  barra.classList.toggle('critico', hayDato && pct >= UMBRAL_CRITICO)
  // '—' si falta el dato: un 0 inventado parecería una medida real
  valor.textContent = hayDato ? `${formatoPct.format(pct)} %` : '—'
}

function pintar(contenedores) {
  asegurarFilas(contenedores.map(c => c.service))
  for (const c of contenedores) {
    const f = filas.get(c.service)
    f.fila.classList.toggle('parado', !c.running)
    f.estado.textContent = c.running ? '' : 'parado'
    pintarMedida(f.cpu, c.cpu?.percent)
    pintarMedida(f.mem, c.memory?.percent)
  }
  mostrarAviso('')
}

// Sin datos no se sabe nada de ningún contenedor: también se quita el "parado" anterior.
function sinDatos(texto) {
  for (const f of filas.values()) {
    f.fila.classList.remove('parado')
    f.estado.textContent = ''
    pintarMedida(f.cpu, null)
    pintarMedida(f.mem, null)
  }
  mostrarAviso(texto)
}

function mostrarAviso(texto) {
  aviso.textContent = texto
  aviso.hidden = !texto
  monitor.classList.toggle('sin-datos', Boolean(texto))
}

// ===========================================
// CONSULTA PERIÓDICA
// ===========================================

async function consultar(gen) {
  try {
    const { ok, status, data } = await fetchApiStatus('/admin/resources')
    if (gen !== generacion) return                  // se paró mientras llegaba la respuesta
    if (status === 403) { detenerMonitor(); return } // ya no es admin
    if (!ok || !data) sinDatos(AVISO_CONEXION)
    else if (!data.available) sinDatos(AVISOS[data.reason] || 'Sin datos de recursos')
    else pintar(Array.isArray(data.containers) ? data.containers : [])
  } catch (e) {
    if (e?.name === 'SesionCaducada') return        // auth.js vuelve al login y nos para
    if (gen !== generacion) return
    sinDatos(AVISO_CONEXION)
  }
  programar(gen)
}

// setTimeout encadenado (no setInterval): nunca hay dos consultas a la vez.
function programar(gen) {
  if (gen !== generacion || !activo) return
  clearTimeout(temporizador)
  temporizador = document.hidden ? null : setTimeout(() => consultar(gen), INTERVALO_MS)
}

// Con la pestaña en segundo plano no se consulta; al volver se actualiza al momento.
document.addEventListener('visibilitychange', () => {
  if (!activo) return
  clearTimeout(temporizador)
  temporizador = null
  if (!document.hidden) consultar(generacion)
})

// El hueco que style.css reserva abajo (--hueco-monitor) sigue la altura real del
// indicador, que crece cuando se muestra un aviso: así nunca tapa los botones del visor.
const MARGEN_HUECO = 16   // px entre el visor y el indicador
new ResizeObserver(() => {
  if (monitor.hidden) return
  document.body.style.setProperty('--hueco-monitor', `${monitor.offsetHeight + MARGEN_HUECO}px`)
}).observe(monitor)

// ===========================================
// ARRANCAR / PARAR (los llama admin.js)
// ===========================================

export function iniciarMonitor() {
  if (activo) return
  activo = true
  generacion++
  mostrarAviso('')
  monitor.hidden = false
  document.body.classList.add('con-monitor')   // style.css le reserva su hueco abajo
  consultar(generacion)
}

export function detenerMonitor() {
  activo = false
  generacion++
  clearTimeout(temporizador)
  temporizador = null
  monitor.hidden = true
  document.body.classList.remove('con-monitor')
  document.body.style.removeProperty('--hueco-monitor')
  filas = new Map()
  cuerpo.replaceChildren()
  mostrarAviso('')
}
