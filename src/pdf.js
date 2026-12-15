import * as pdfjsLib from 'pdfjs-dist/build/pdf'
import pdfWorker from 'pdfjs-dist/build/pdf.worker?url'

import { state } from './state.js'
import { output } from './dom.js'
import { reaplicarBusqueda } from './search.js'
import { updateText } from './anonymize/run.js'
import { indexarDocumentoChat, limpiarDocumentoChat, mostrarErrorChat } from './ui/chatbot.js'

pdfjsLib.GlobalWorkerOptions.workerSrc = pdfWorker
// Identifica la carga vigente para descartar resultados tardíos si se abre otro PDF o se reinicia.
let pdfLoadGeneration = 0

// ===========================================
// PDF — RENDERIZADO Y CARGA
// ===========================================

// Extrae y muestra el texto de una página, actualiza el indicador y reaplica la búsqueda.
async function renderPage(num) {
  const page        = await state.pdfDoc.getPage(num)
  const textContent = await page.getTextContent()
  const fullText    = textContent.items.map(item => item.str).join(' ')

  const textLayerDiv = document.getElementById('capa-texto')
  textLayerDiv.innerHTML = ''
  textLayerDiv.innerText = fullText

  document.getElementById('info-pagina').textContent = `${state.pageNum} / ${state.totalPages}`
  reaplicarBusqueda()
}

// Abre el selector de archivos al pulsar el botón de carga.
document.getElementById('boton-cargar').onclick = () =>
  document.getElementById('entrada-archivo').click()

// Carga el PDF seleccionado y muestra la primera página.
// La firma electrónica no se quita aquí: el backend la elimina del texto en
// cada anonimización (remove_firma en server/anonymizers.py).
document.getElementById('entrada-archivo').addEventListener('change', async (e) => {
  const file = e.target.files[0]
  if (!file) return

  const generation = ++pdfLoadGeneration
  // El índice anterior no debe quedar asociado al nuevo PDF.
  await limpiarDocumentoChat()
  if (generation !== pdfLoadGeneration) return
  state.palabrasExcluidas = new Set()
  const typedarray = new Uint8Array(await file.arrayBuffer())
  const pdfDoc = await pdfjsLib.getDocument(typedarray).promise
  if (generation !== pdfLoadGeneration) return
  state.pdfDoc = pdfDoc
  state.totalPages = state.pdfDoc.numPages
  state.pageNum    = 1
  await renderPage(state.pageNum)
  updateText()
  try {
    // El visor renderiza una página cada vez; el chat necesita extraer todas para citarlas.
    const pages = []
    for (let pageNum = 1; pageNum <= state.totalPages; pageNum++) {
      if (generation !== pdfLoadGeneration) return
      const page = await pdfDoc.getPage(pageNum)
      const content = await page.getTextContent()
      pages.push({
        page: pageNum,
        text: content.items.map(item => item.str).join(' '),
      })
    }
    if (generation !== pdfLoadGeneration) return
    await indexarDocumentoChat(pages)
  } catch (err) {
    if (generation === pdfLoadGeneration) {
      mostrarErrorChat(`No se pudo leer el texto del PDF para el chat: ${err.message}`)
    }
  }
})

// ===========================================
// NAVEGACIÓN
// ===========================================

// Los controles de ambos lados cambian de página y vuelven a ejecutar la anonimización.
document.getElementById('boton-anterior').onclick = () => {
  if (state.pdfDoc && state.pageNum > 1) { state.pageNum--; state.palabrasExcluidas.clear(); renderPage(state.pageNum); updateText() }
}
document.getElementById('boton-siguiente').onclick = () => {
  if (state.pdfDoc && state.pageNum < state.totalPages) { state.pageNum++; state.palabrasExcluidas.clear(); renderPage(state.pageNum); updateText() }
}
document.getElementById('boton-anterior-derecho').onclick = () => {
  if (state.pdfDoc && state.pageNum > 1) { state.pageNum--; state.palabrasExcluidas.clear(); renderPage(state.pageNum); updateText() }
}
document.getElementById('boton-siguiente-derecho').onclick = () => {
  if (state.pdfDoc && state.pageNum < state.totalPages) { state.pageNum++; state.palabrasExcluidas.clear(); renderPage(state.pageNum); updateText() }
}

// ===========================================
// REINICIAR
// ===========================================

// Limpia el visor, los campos de búsqueda y el estado asociado al documento abierto.
export function reiniciarVisor() {
  pdfLoadGeneration++
  // Invalida también cualquier extracción pendiente y libera el índice en memoria.
  void limpiarDocumentoChat()
  output.innerHTML = ''
  document.getElementById('entrada-archivo').value = ''
  document.getElementById('capa-texto').innerHTML            = ''
  document.getElementById('entrada-busqueda').value          = ''
  document.getElementById('info-pagina').textContent         = '0 / 0'
  document.getElementById('info-pagina-derecha').textContent = '0 / 0'
  state.pdfDoc = null; state.pageNum = 1; state.totalPages = 0
  state.textoOriginalActual = ''; state.originalMap = []; state.palabrasExcluidas = new Set()
}

document.getElementById('boton-reiniciar').onclick = reiniciarVisor
