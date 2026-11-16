import { state } from '../state.js'
import { fetchApi } from '../api.js'

// ===========================================
// PANEL DE ADMINISTRACIÓN — ESTADÍSTICAS
// Fila de tarjetas con cifras (GET /admin/stats). El periodo lo fija el servidor
// (STATS_PERIOD_DAYS en server/config.py) y llega en la respuesta.
// ===========================================

const contenedor = document.getElementById('tarjetas-estadisticas')

// Una entrada por tarjeta: añadir una cifra nueva es añadir una línea aquí
// (y su clave en server/stats.py). `nota` recibe el periodo en días.
const TARJETAS_USUARIOS = [
  { clave: 'total',         etiqueta: 'Usuarios' },
  { clave: 'active',        etiqueta: 'Activos' },
  { clave: 'inactive',      etiqueta: 'Desactivados' },
  { clave: 'active_admins', etiqueta: 'Administradores activos' },
  { clave: 'new',           etiqueta: 'Altas nuevas', nota: dias => `Últimos ${dias} días` },
]

const formato = new Intl.NumberFormat('es-ES')

function crearTarjeta({ etiqueta, valor, nota }) {
  const tarjeta = document.createElement('div')
  tarjeta.className = 'tarjeta-estadistica'

  const titulo = document.createElement('span')
  titulo.className = 'tarjeta-etiqueta'
  titulo.textContent = etiqueta

  const cifra = document.createElement('span')
  cifra.className = 'tarjeta-valor'
  // Si falta el dato se muestra '—': un 0 inventado parecería una cifra real.
  cifra.textContent = typeof valor === 'number' ? formato.format(valor) : '—'

  tarjeta.append(titulo, cifra)
  if (nota) {
    const pie = document.createElement('span')
    pie.className = 'tarjeta-nota'
    pie.textContent = nota
    tarjeta.append(pie)
  }
  return tarjeta
}

function mensaje(texto) {
  const p = document.createElement('p')
  p.className = 'descripcion-ajustes'
  p.textContent = texto
  return p
}

// Se llama cada vez que se abre la pestaña, para que las cifras estén al día.
export async function renderEstadisticas() {
  contenedor.replaceChildren(mensaje('Cargando…'))
  try {
    const datos = await fetchApi('/admin/stats')
    if (!datos?.users) throw new Error(datos?.error || 'Respuesta inesperada')
    if (state.usuario?.role !== 'admin') return   // la sesión se cerró mientras llegaba la respuesta
    contenedor.replaceChildren(...TARJETAS_USUARIOS.map(t => crearTarjeta({
      etiqueta: t.etiqueta,
      valor:    datos.users[t.clave],
      nota:     t.nota?.(datos.period_days),
    })))
  } catch (e) {
    if (e?.name === 'SesionCaducada') return   // auth.js ya ha mostrado el login
    contenedor.replaceChildren(mensaje('Error cargando las estadísticas'))
  }
}

export function limpiarEstadisticas() {
  contenedor.replaceChildren()
}
