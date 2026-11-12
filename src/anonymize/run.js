import { state, modoConfig } from '../state.js'
import { output } from '../dom.js'
import { fetchApi } from '../api.js'
import { fusionarResultados } from './merge.js'

// ===========================================
// ANONIMIZAR — MODO DIRECTO
// ===========================================

export async function updateText() {
  // Sin un PDF abierto no hay una página que procesar.
  if (!state.pdfDoc) return

  // Extrae el texto de la página actual y lo conserva para las acciones posteriores.
  const page     = await state.pdfDoc.getPage(state.pageNum)
  const content  = await page.getTextContent()
  const pageText = content.items.map(i => i.str).join(' ')
  state.textoOriginalActual = pageText
  document.getElementById('info-pagina-derecha').textContent = `${state.pageNum} / ${state.totalPages}`

  // Si no hay métodos activos, muestra el texto original y elimina datos de anonimización anteriores.
  if (!modoConfig.ia && !modoConfig.regex && !modoConfig.diccionario) {
    output.innerText = pageText
    state.originalMap = []
    return
  }

  try {
    // Cada resultado parte del original; solo se reemplaza si su método está activado.
    let textoIA       = pageText
    let textoRegex    = pageText
    let textoDic      = pageText

    // Ejecuta únicamente los métodos seleccionados y envía a IA los tipos configurados.
    if (modoConfig.ia) {
      const data = await fetchApi('/anonymize', { text: pageText, tipos: [...modoConfig.tiposIA] })
      textoIA = data.anonymizedText || pageText
    }
    if (modoConfig.regex) {
      const data = await fetchApi('/anonymize-regex', { text: pageText })
      textoRegex = data.anonymizedText || pageText
    }
    if (modoConfig.diccionario) {
      const data = await fetchApi('/anonymize-dictionary', { text: pageText })
      textoDic = data.anonymizedText || pageText
    }
    // La fusión combina los resultados activos y genera la vista con opción de restaurar entidades.
    fusionarResultados(
      pageText,
      modoConfig.ia          ? textoIA       : null,
      modoConfig.regex       ? textoRegex    : null,
      modoConfig.diccionario ? textoDic      : null
    )
  } catch (err) {
    // Registra el detalle técnico y muestra un mensaje sencillo en la interfaz.
    console.error(err)
    output.innerText = 'Error conectando con el backend'
  }
}
