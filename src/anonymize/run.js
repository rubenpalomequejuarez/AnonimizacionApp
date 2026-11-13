import { state, modoConfig } from '../state.js'
import { output } from '../dom.js'
import { fetchApi, ApiError, SesionCaducada, describirError } from '../api.js'
import { fusionarResultados } from './merge.js'

// ===========================================
// UTILIDADES COMPARTIDAS (modo directo y revisión)
// ===========================================

// Extrae el texto de la página actual, lo guarda en el estado y actualiza el indicador.
export async function leerPaginaActual() {
  const page    = await state.pdfDoc.getPage(state.pageNum)
  const content = await page.getTextContent()
  const texto   = content.items.map(i => i.str).join(' ')
  state.textoOriginalActual = texto
  document.getElementById('info-pagina-derecha').textContent = `${state.pageNum} / ${state.totalPages}`
  return texto
}

export const hayMetodosActivos = () => modoConfig.ia || modoConfig.regex || modoConfig.diccionario

// Llama solo a los métodos activos. Devuelve { ia, regex, diccionario } con el
// texto anonimizado de cada uno, o null si el método está desactivado.
// Lanza los errores de api.js (ApiError, ErrorConexion, SesionCaducada).
export async function anonimizarConMetodos(texto) {
  const pedir = async (endpoint, body) => {
    const data = await fetchApi(endpoint, body)
    if (!data || typeof data.anonymizedText !== 'string') {
      throw new ApiError(`Respuesta inválida de ${endpoint}`, 200, data)
    }
    return data.anonymizedText
  }
  return {
    ia:          modoConfig.ia          ? await pedir('/anonymize', { text: texto, tipos: [...modoConfig.tiposIA] }) : null,
    regex:       modoConfig.regex       ? await pedir('/anonymize-regex', { text: texto }) : null,
    diccionario: modoConfig.diccionario ? await pedir('/anonymize-dictionary', { text: texto }) : null,
  }
}

// ===========================================
// ANONIMIZAR — MODO DIRECTO
// ===========================================

export async function updateText() {
  // Sin un PDF abierto no hay una página que procesar.
  if (!state.pdfDoc) return

  const pageText = await leerPaginaActual()

  // Si no hay métodos activos (o la página no tiene texto), muestra el texto
  // original y elimina datos de anonimización anteriores.
  if (!hayMetodosActivos() || !pageText.trim()) {
    output.innerText = pageText
    state.originalMap = []
    return
  }

  try {
    const r = await anonimizarConMetodos(pageText)
    fusionarResultados(pageText, r.ia, r.regex, r.diccionario)
  } catch (err) {
    mostrarErrorAnonimizacion(err)
  }
}

// Muestra el error en el panel de salida (nunca el texto original sin anonimizar).
export function mostrarErrorAnonimizacion(err) {
  console.error(err)
  // Con la sesión caducada auth.js ya ha limpiado el visor y mostrado el login.
  if (err instanceof SesionCaducada) return
  state.originalMap = []
  output.innerText = `No se pudo anonimizar: ${describirError(err)}`
}
