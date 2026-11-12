import { TYPE_LABELS } from '../config.js'
import { state, modoConfig } from '../state.js'
import { output } from '../dom.js'
import { fetchApi } from '../api.js'
import { isNumericToken } from '../utils.js'
import { fusionarResultados } from './merge.js'

// ===========================================
// REVISIÓN INTERACTIVA
// ===========================================

function groupEntities(tokens) {
  // Un número junto a una dirección suele formar parte de ella (por ejemplo,
  // el número de portal); reclasifícalo antes de agrupar las partes contiguas.
  const reclassified = tokens.map((tok, i) => {
    if (isNumericToken(tok) && tok.type !== 'FECHA') {
      const prev = tokens[i - 1]
      const next = tokens[i + 1]
      if ((prev && prev.type === 'DIRECCION') || (next && next.type === 'DIRECCION'))
        return { ...tok, type: 'DIRECCION' }
    }
    return tok
  })

  const entities = []
  let i = 0
  while (i < reclassified.length) {
    const tok = reclassified[i]
    if (tok.type === 'DIRECCION') {
      // Presenta una dirección completa como una sola decisión, no palabra a palabra.
      let j = i + 1
      while (j < reclassified.length && reclassified[j].type === 'DIRECCION') j++
      const merged = reclassified.slice(i, j)
      entities.push({ type: 'DIRECCION', original: merged.map(t => t.original).join(' '), replacement: '[DIRECCION]', indices: merged.map(t => t.index) })
      i = j
    } else {
      entities.push({ type: tok.type, original: tok.original, replacement: `[${tok.type}]`, indices: [tok.index] })
      i++
    }
  }
  return entities
}

function askUser(entity, current, total) {
  return new Promise((resolve) => {
    // El modal devuelve una decisión y se limpia antes de continuar con la siguiente entidad.
    const modal  = document.getElementById('modal-revision')
    const yes    = document.getElementById('boton-anonimizar-modal')
    const no     = document.getElementById('boton-dejar')
    const cancel = document.getElementById('boton-cancelar')

    document.getElementById('contador-revision').textContent        = `${current} / ${total}`
    document.getElementById('etiqueta-tipo-revision').textContent   = TYPE_LABELS[entity.type] || entity.type
    document.getElementById('texto-original-revision').textContent  = entity.original
    document.getElementById('valor-reemplazo-revision').textContent = entity.replacement
    modal.style.display = 'flex'

    const cleanup = () => { modal.style.display = 'none'; yes.onclick = no.onclick = cancel.onclick = null }
    yes.onclick    = () => { cleanup(); resolve('yes') }
    no.onclick     = () => { cleanup(); resolve('no') }
    cancel.onclick = () => { cleanup(); resolve('cancel') }
  })
}

async function reviewAnonymization() {
  // Sin documento cargado no hay texto que revisar.
  if (!state.pdfDoc) return

  // Extrae el texto de la página actual y actualiza la referencia visible de página.
  const page     = await state.pdfDoc.getPage(state.pageNum)
  const content  = await page.getTextContent()
  const pageText = content.items.map(item => item.str).join(' ')
  state.textoOriginalActual = pageText
  document.getElementById('info-pagina-derecha').textContent = `${state.pageNum} / ${state.totalPages}`

  if (!modoConfig.ia && !modoConfig.regex && !modoConfig.diccionario) {
    state.originalMap = []; output.innerText = pageText; return
  }

  // Cada método recibe el mismo original; si un método está desactivado,
  // su resultado se queda igual al texto original.
  let textoIA = pageText, textoRegex = pageText, textoDic = pageText

  try {
    // Ejecuta solo los métodos seleccionados y conserva el original si la respuesta
    // no contiene anonymizedText.
    if (modoConfig.ia)          { const d = await fetchApi('/anonymize', { text: pageText, tipos: [...modoConfig.tiposIA] }); textoIA = d.anonymizedText || pageText }
    if (modoConfig.regex)       { const d = await fetchApi('/anonymize-regex', { text: pageText }); textoRegex = d.anonymizedText || pageText }
    if (modoConfig.diccionario) { const d = await fetchApi('/anonymize-dictionary', { text: pageText }); textoDic = d.anonymizedText || pageText }
  } catch { output.innerText = 'Error conectando con el backend'; return }

  // Elige un resultado como guía para localizar las etiquetas por posición.
  // Este orden también determina qué método sirve de referencia si hay varios activos.
  const originalWords = pageText.split(' ')
  const textoRef  = modoConfig.ia ? textoIA : modoConfig.regex ? textoRegex : textoDic
  const anonWords = textoRef.split(' ')
  const changedTokens = []

  // Cada etiqueta [TIPO] marca una palabra que se ofrecerá para revisión.
  // Se limita el recorrido a la longitud compartida entre original y resultado.
  for (let i = 0; i < Math.min(originalWords.length, anonWords.length); i++) {
    const match = anonWords[i].match(/^\[([A-Z]+)\]$/)
    if (match) changedTokens.push({ index: i, original: originalWords[i], type: match[1] })
  }

  if (modoConfig.diccionario) {
    // El diccionario usa [CENSURADO]; añade esos casos si aún no los detectó
    // el método de referencia.
    const dicWords = textoDic.split(' ')
    for (let i = 0; i < Math.min(originalWords.length, dicWords.length); i++) {
      const match = dicWords[i].match(/^\[(CENSURADO)\]$/)
      if (match && !changedTokens.find(t => t.index === i))
        changedTokens.push({ index: i, original: originalWords[i], type: 'CENSURADO' })
    }
    changedTokens.sort((a, b) => a.index - b.index)
  }

  if (changedTokens.length === 0) {
    // Aunque no haya decisiones que preguntar, fusiona los métodos activos
    // para mostrar sus resultados en el formato habitual.
    fusionarResultados(pageText, modoConfig.ia ? textoIA : null, modoConfig.regex ? textoRegex : null, modoConfig.diccionario ? textoDic : null)
    return
  }

  // Conserva copias modificables para poder deshacer en cada método las entidades
  // que el usuario decida dejar sin anonimizar.
  const entities            = groupEntities(changedTokens)
  const rIA                 = textoIA.split(' ')
  const rRegex              = textoRegex.split(' ')
  const rDic                = textoDic.split(' ')

  for (let e = 0; e < entities.length; e++) {
    const entity   = entities[e]
    const decision = await askUser(entity, e + 1, entities.length)
    // Cancelar detiene las preguntas restantes; las decisiones ya tomadas se conservan.
    if (decision === 'cancel') break
    if (decision === 'no') {
      // La palabra queda excluida en revisiones futuras y se restaura en cada
      // método que la hubiera sustituido.
      entity.original.split(' ').forEach(w => state.palabrasExcluidas.add(w.toLowerCase()))
      entity.indices.forEach((idx, pos) => {
        const orig = entity.original.split(' ')[pos] ?? originalWords[idx]
        if (rIA[idx]      && /^\[[A-Z]+\]$/.test(rIA[idx]))      rIA[idx]      = orig
        if (rRegex[idx]   && /^\[[A-Z]+\]$/.test(rRegex[idx]))   rRegex[idx]   = orig
        if (rDic[idx]     && /^\[[A-Z]+\]$/.test(rDic[idx]))     rDic[idx]     = orig
      })
    }
  }

  // Fusiona las versiones revisadas; los métodos desactivados se pasan como null
  // para que no participen en la presentación final.
  fusionarResultados(
    originalWords.join(' '),
    modoConfig.ia          ? rIA.join(' ')      : null,
    modoConfig.regex       ? rRegex.join(' ')   : null,
    modoConfig.diccionario ? rDic.join(' ')     : null
  )
}

document.getElementById('boton-anonimizar').onclick = () => reviewAnonymization()
