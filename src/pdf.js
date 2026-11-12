import * as pdfjsLib from 'pdfjs-dist/build/pdf'
import pdfWorker from 'pdfjs-dist/build/pdf.worker?url'

import { API_BASE } from './config.js'
import { state } from './state.js'
import { output } from './dom.js'
import { reaplicarBusqueda } from './search.js'
import { updateText } from './anonymize/run.js'

pdfjsLib.GlobalWorkerOptions.workerSrc = pdfWorker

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

// Carga el PDF seleccionado, intenta redactar su firma en el backend y muestra la primera página.
document.getElementById('entrada-archivo').addEventListener('change', async (e) => {
  const file = e.target.files[0]
  if (!file) return

  state.palabrasExcluidas = new Set()
  let arrayBuffer   = await file.arrayBuffer()

  // Si el servicio de redacción no está disponible o falla, continúa con el PDF original.
  try {
    const base64Input = btoa(String.fromCharCode(...new Uint8Array(arrayBuffer)))
    const res = await fetch(`${API_BASE}/redact-firma`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ pdf: base64Input })
    })
    if (res.ok) {
      const data = await res.json()
      if (data.pdf) {
        const binary = atob(data.pdf)
        const bytes  = new Uint8Array(binary.length)
        for (let i = 0; i < binary.length; i++) bytes[i] = binary.charCodeAt(i)
        arrayBuffer = bytes.buffer
      }
    }
  } catch {
    console.warn('No se pudo redactar la firma, cargando PDF original')
  }

  const typedarray = new Uint8Array(arrayBuffer)
  state.pdfDoc     = await pdfjsLib.getDocument(typedarray).promise
  state.totalPages = state.pdfDoc.numPages
  state.pageNum    = 1
  await renderPage(state.pageNum)
  updateText()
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
