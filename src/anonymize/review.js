import { TYPE_LABELS } from '../config.js'
import { state } from '../state.js'
import { output } from '../dom.js'
import { calcularFragmentos, pintarFragmentos } from './merge.js'
import { claveExclusion } from './align.js'
import { leerPaginaActual, hayMetodosActivos, anonimizarConMetodos } from './run.js'

// ===========================================
// REVISIÓN INTERACTIVA
// Pregunta entidad por entidad (Anonimizar / Dejar / Cancelar) y después
// pinta el resultado. "Dejar" añade la entidad a state.palabrasExcluidas,
// así que tampoco se vuelve a anonimizar en esta página.
// ===========================================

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

  const pageText = await leerPaginaActual()
  if (!hayMetodosActivos() || !pageText.trim()) {
    state.originalMap = []; output.innerText = pageText; return
  }

  let resultados
  try {
    resultados = await anonimizarConMetodos(pageText)
  } catch (err) {
    console.error(err)
    output.innerText = 'Error conectando con el backend'
    return
  }

  // Las entidades salen ya combinadas de todos los métodos activos
  // (prioridad IA > regex > diccionario) y agrupadas: "Juan Pérez" o una
  // dirección completa son una sola decisión.
  const { fragmentos } = calcularFragmentos(pageText, resultados)
  const entidades = fragmentos.filter(f => f.tipo === 'entidad')

  for (let e = 0; e < entidades.length; e++) {
    const f = entidades[e]
    // Si el usuario ya dejó este mismo texto antes, no se vuelve a preguntar.
    if (state.palabrasExcluidas.has(claveExclusion(f.texto))) continue

    const tipo = f.tag.replace(/[\[\]]/g, '')
    const decision = await askUser({ type: tipo, original: f.texto, replacement: f.tag }, e + 1, entidades.length)
    // Cancelar detiene las preguntas restantes; las decisiones ya tomadas se conservan.
    if (decision === 'cancel') break
    if (decision === 'no') state.palabrasExcluidas.add(claveExclusion(f.texto))
  }

  pintarFragmentos(fragmentos)
}

document.getElementById('boton-anonimizar').onclick = () => reviewAnonymization()
