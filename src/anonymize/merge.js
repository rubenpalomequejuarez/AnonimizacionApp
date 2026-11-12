import { COLORES_METODO } from '../config.js'
import { state } from '../state.js'
import { output } from '../dom.js'
import { escapeHtml } from '../utils.js'

// ===========================================
// QUITAR ANONIMIZACIÓN
// ===========================================

export function quitarAnonimizacion(span) {
  // El índice conecta la etiqueta pulsada con el texto guardado al fusionar resultados.
  const idx   = parseInt(span.dataset.idx, 10)
  const entry = state.originalMap.find(e => e.idx === idx)
  if (!entry) { alert('No se encontró el texto original.'); return }

  // Además de restaurar esta aparición, se excluye el término de futuras anonimaciones.
  state.palabrasExcluidas.add(entry.original.toLowerCase().trim())
  state.originalMap = state.originalMap.filter(e => e.idx !== idx)

  // Se usa textContent para insertar el original como texto, no como HTML.
  const restored = document.createElement('span')
  restored.className = 'texto-restaurado'
  restored.textContent = entry.original
  span.replaceWith(restored)
}

// Hace la función accesible para el onclick inline creado en fusionarResultados.
window.quitarAnonimizacion = quitarAnonimizacion

// ===========================================
// FUSIONAR RESULTADOS — soporta IA + Regex + Diccionario
// ===========================================

function alinearConOriginal(wordsOrig, wordsAnon) {
  const result = []
  let iOrig = 0, iAnon = 0

  // Recorre a la vez el original y la versión anonimizada para asociar cada etiqueta
  // con la palabra o el fragmento original que reemplazó.
  while (iOrig < wordsOrig.length) {
    const orig = wordsOrig[iOrig]
    if (iAnon >= wordsAnon.length) { result.push({ orig, tag: null }); iOrig++; continue }

    const anon  = wordsAnon[iAnon]
    // Las etiquetas de anonimización tienen el formato [TIPO], por ejemplo [NOMBRE].
    const esTag = /^\[([A-Z]+)\]$/.test(anon)

    if (!esTag) {
      // Si no hay etiqueta, se asume que esta palabra corresponde a la misma posición.
      result.push({ orig, tag: null })
      iOrig++; iAnon++
    } else {
      const nextAnon  = wordsAnon[iAnon + 1] || null
      const esTagNext = nextAnon ? /^\[([A-Z]+)\]$/.test(nextAnon) : false
      const palabrasOrig = [orig]
      iOrig++

      // Si después de la etiqueta viene una palabra normal, agrupa palabras del
      // original hasta encontrarla. El límite evita búsquedas indefinidas si difieren.
      if (!esTagNext && nextAnon) {
        let intentos = 0
        while (iOrig < wordsOrig.length && intentos < 10) {
          const sig = wordsOrig[iOrig]
          if (sig.toLowerCase() === nextAnon.toLowerCase()) break
          palabrasOrig.push(sig)
          iOrig++; intentos++
        }
      }
      result.push({ orig: palabrasOrig.join(' '), tag: anon })
      iAnon++
    }
  }
  return result
}

export function fusionarResultados(original, textoIA, textoRegex, textoDic) {
  // Alinea cada resultado con el texto base para poder combinar etiquetas por posición.
  const wordsOrig    = original.split(' ')
  const alinIA       = textoIA       ? alinearConOriginal(wordsOrig, textoIA.split(' '))       : null
  const alinRegex    = textoRegex    ? alinearConOriginal(wordsOrig, textoRegex.split(' '))    : null
  const alinDic      = textoDic      ? alinearConOriginal(wordsOrig, textoDic.split(' '))      : null

  state.originalMap = []
  const htmlParts = []
  let idxMap = 0

  // El resultado de IA define la estructura de salida si está disponible;
  // en su defecto se usa regex y después diccionario.
  const base = alinIA || alinRegex || alinDic
  if (!base) { output.innerHTML = escapeHtml(original); return }

  for (let i = 0; i < base.length; i++) {
    const item = base[i]

    // Recupera la etiqueta que aporta cada método para esta posición.
    const tagIA       = alinIA       && alinIA[i]       ? alinIA[i].tag       : null
    const tagRegex    = alinRegex    && alinRegex[i]    ? alinRegex[i].tag    : null
    const tagDic      = alinDic      && alinDic[i]      ? alinDic[i].tag      : null

    // Si ningún método detectó esta parte, se muestra el texto original escapado.
    if (!tagIA && !tagRegex && !tagDic) {
      htmlParts.push(escapeHtml(item.orig))
      continue
    }

    // La prioridad cuando varios métodos coinciden es IA > regex > diccionario.
    const tag    = tagIA || tagRegex || tagDic
    const metodo = tagIA ? 'ia' : tagRegex ? 'regex' : 'diccionario'
    const tipo   = tag.replace(/[\[\]]/g, '')
    const col    = COLORES_METODO[metodo]

    // Toma el fragmento original asociado al método que ganó la prioridad.
    const origReal = (tagIA       && alinIA[i].orig)       ||
                     (tagRegex    && alinRegex[i].orig)    ||
                     (tagDic      && alinDic[i].orig)      ||
                     item.orig

    // Respeta las exclusiones manuales incluso si un método volvió a detectar la palabra.
    if (state.palabrasExcluidas.has(origReal.toLowerCase().trim())) {
      htmlParts.push(escapeHtml(origReal))
      continue
    }

    // Guarda el texto original para que quitarAnonimizacion pueda restaurarlo al pulsar.
    state.originalMap.push({ idx: idxMap, tag: `[${tipo}]`, original: origReal })
    // Escapa el texto original que se inserta en el atributo title.
    htmlParts.push(
      `<span class="tag-anonimizado tag-${metodo}" data-idx="${idxMap}" ` +
      `style="background:${col.bg};color:${col.color};border:1px solid ${col.borde};cursor:pointer;" ` +
      `title="Clic para restaurar '${escapeHtml(origReal)}'" ` +
      `onclick="quitarAnonimizacion(this)">[${tipo}]</span>`
    )
    idxMap++
  }

  output.innerHTML = htmlParts.join(' ')
}
