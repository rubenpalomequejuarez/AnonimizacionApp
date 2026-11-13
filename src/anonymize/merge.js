import { COLORES_METODO } from '../config.js'
import { state } from '../state.js'
import { output } from '../dom.js'
import { escapeHtml } from '../utils.js'
import { tokenizar, combinarMetodos, agruparFragmentos, claveExclusion } from './align.js'

// ===========================================
// QUITAR ANONIMIZACIÓN
// ===========================================

export function quitarAnonimizacion(span) {
  // El índice conecta la etiqueta pulsada con el texto guardado al pintar el resultado.
  const idx   = parseInt(span.dataset.idx, 10)
  const entry = state.originalMap.find(e => e.idx === idx)
  if (!entry) { alert('No se encontró el texto original.'); return }

  // Además de restaurar esta aparición, se excluye el término de futuras anonimizaciones.
  state.palabrasExcluidas.add(claveExclusion(entry.original))
  state.originalMap = state.originalMap.filter(e => e.idx !== idx)

  // Se usa textContent para insertar el original como texto, no como HTML.
  const restored = document.createElement('span')
  restored.className = 'texto-restaurado'
  restored.textContent = entry.original
  span.replaceWith(restored)
}

// Hace la función accesible para el onclick inline de las etiquetas.
window.quitarAnonimizacion = quitarAnonimizacion

// ===========================================
// FUSIONAR RESULTADOS — IA + Regex + Diccionario
// ===========================================

/**
 * Calcula, para el texto original, qué entidades marca cada método activo.
 * `textos` = { ia, regex, diccionario } (null = método desactivado).
 * Devuelve { palabras, fragmentos } (ver agruparFragmentos en align.js).
 */
export function calcularFragmentos(original, textos) {
  const palabras = tokenizar(original)
  return { palabras, fragmentos: agruparFragmentos(palabras, combinarMetodos(palabras, textos)) }
}

/**
 * Pinta los fragmentos en el panel de salida. Las entidades que el usuario
 * haya excluido (state.palabrasExcluidas) se muestran como texto normal.
 */
export function pintarFragmentos(fragmentos) {
  state.originalMap = []
  const htmlParts = []
  let idxMap = 0

  for (const f of fragmentos) {
    if (f.tipo === 'texto' || state.palabrasExcluidas.has(claveExclusion(f.texto))) {
      htmlParts.push(escapeHtml(f.texto))
      continue
    }
    const col  = COLORES_METODO[f.metodo]
    const tipo = f.tag.replace(/[\[\]]/g, '')
    // Guarda el texto original para que quitarAnonimizacion pueda restaurarlo al pulsar.
    state.originalMap.push({ idx: idxMap, tag: f.tag, original: f.texto })
    htmlParts.push(
      `<span class="tag-anonimizado tag-${f.metodo}" data-idx="${idxMap}" ` +
      `style="background:${col.bg};color:${col.color};border:1px solid ${col.borde};cursor:pointer;" ` +
      `title="Clic para restaurar '${escapeHtml(f.texto)}'" ` +
      `onclick="quitarAnonimizacion(this)">[${escapeHtml(tipo)}]</span>`
    )
    idxMap++
  }

  output.innerHTML = htmlParts.join(' ')
}

// Atajo: combina los resultados de los métodos y los pinta.
// Prioridad cuando varios métodos marcan la misma palabra: IA > regex > diccionario.
export function fusionarResultados(original, textoIA, textoRegex, textoDic) {
  const { fragmentos } = calcularFragmentos(original, { ia: textoIA, regex: textoRegex, diccionario: textoDic })
  pintarFragmentos(fragmentos)
}
