import { ANON_TAGS } from '../config.js'
import { output } from '../dom.js'
import { fetchApi, fetchApiStatus, SesionCaducada, describirError } from '../api.js'
import { mostrarToast } from './toast.js'
import { quitarAnonimizacion } from '../anonymize/merge.js'
import { updateText } from '../anonymize/run.js'

// ===========================================
// MENÚ CONTEXTUAL (clic derecho)
// ===========================================

let savedSelection = ''

// Construye una única instancia del menú contextual y sus tres elementos.
const ctxMenu  = document.createElement('div')
ctxMenu.className = 'menu-contextual-anonimizacion'
ctxMenu.style.display = 'none'

const deanonItem = document.createElement('div')
deanonItem.className = 'menu-contextual-opcion'
const sepItem    = document.createElement('div')
sepItem.className = 'menu-contextual-separador'
sepItem.style.display = 'none'
const dictItem   = document.createElement('div')
dictItem.className = 'menu-contextual-opcion'
dictItem.textContent   = '📖 Añadir al diccionario'

ctxMenu.appendChild(deanonItem)
ctxMenu.appendChild(sepItem)
ctxMenu.appendChild(dictItem)
document.body.appendChild(ctxMenu)

document.addEventListener('click',   () => { ctxMenu.style.display = 'none' })
document.addEventListener('keydown', ev => { if (ev.key === 'Escape') ctxMenu.style.display = 'none' })

// Muestra el menú junto al cursor cuando hay texto seleccionado.
function showContextMenu(e) {
  const selection = window.getSelection().toString().trim()
  if (!selection) return
  e.preventDefault()
  savedSelection = selection

  const isAnonTag = ANON_TAGS.some(tag => selection.includes(tag))
  deanonItem.style.display = isAnonTag ? 'flex' : 'none'
  sepItem.style.display    = isAnonTag ? 'block' : 'none'

  const x = Math.min(e.clientX, window.innerWidth - 230)
  const y = Math.min(e.clientY, window.innerHeight - 110)
  ctxMenu.style.left = x + 'px'
  ctxMenu.style.top  = y + 'px'
  ctxMenu.style.display = 'block'
}

// Si la selección corresponde a una etiqueta anonimizada, permite restaurar el original.
deanonItem.addEventListener('click', () => {
  ctxMenu.style.display = 'none'
  const sel = window.getSelection()
  if (!sel || sel.rangeCount === 0) return
  let node = sel.anchorNode
  while (node && node.nodeType !== 1) node = node.parentNode
  if (node && node.classList && node.classList.contains('tag-anonimizado')) quitarAnonimizacion(node)
})

// Añade al diccionario la selección, comprobando duplicados y actualizando el texto.
dictItem.addEventListener('click', async () => {
  ctxMenu.style.display = 'none'
  const selection = savedSelection
  if (!selection) return

  try {
    const palabrasActuales = await fetchApi('/get-dictionary')
    if (palabrasActuales.some(e => e.word.toLowerCase() === selection.toLowerCase())) {
      mostrarToast(`"${selection}" ya está en el diccionario`, 'advertencia')
      return
    }
  } catch { /* Si no se puede consultar, permite intentar la operación de alta. */ }

  if (!confirm(`¿Añadir "${selection}" al diccionario?`)) return

  try {
    const { ok, data } = await fetchApiStatus('/add-to-dictionary', { word: selection })
    if (!ok) { mostrarToast(data?.error || 'No se pudo añadir la palabra', 'error'); return }
    mostrarToast(`"${selection}" añadida al diccionario ✅`, 'exito')
    updateText()
  } catch (err) {
    // Con la sesión caducada auth.js ya ha mostrado el login.
    if (!(err instanceof SesionCaducada)) mostrarToast(describirError(err), 'error')
  }
})

// Habilita el mismo menú sobre el texto extraído del PDF y el resultado anonimizado.
document.getElementById('capa-texto').addEventListener('contextmenu', showContextMenu)
output.addEventListener('contextmenu', showContextMenu)
