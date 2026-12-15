import { state } from '../state.js'
import { ApiError, SesionCaducada, describirError, fetchApiStatus } from '../api.js'

const botonChat = document.getElementById('boton-chat')
const textoBotonChat = document.getElementById('texto-boton-chat')
const modalChat = document.getElementById('modal-chat')
const estadoChat = document.getElementById('chat-estado')
const mensajesChat = document.getElementById('chat-mensajes')
const formularioChat = document.getElementById('formulario-chat')
const entradaChat = document.getElementById('entrada-chat')
const botonEnviar = document.getElementById('enviar-chat')
// Invalida respuestas de indexaciones antiguas cuando se cambia de PDF o se limpia el visor.
let indexGeneration = 0

function actualizarDisponibilidad(disponible) {
  entradaChat.disabled = !disponible
  botonEnviar.disabled = !disponible
}

function mostrarMensaje(role, content, sources = []) {
  const article = document.createElement('article')
  article.className = `chat-mensaje chat-mensaje-${role}`

  const etiqueta = document.createElement('strong')
  etiqueta.textContent = role === 'user' ? 'Tú' : 'Asistente'
  const texto = document.createElement('p')
  // textContent muestra texto literal y evita interpretar el documento o la respuesta como HTML.
  texto.textContent = content
  article.append(etiqueta, texto)

  if (sources.length) {
    const fuente = document.createElement('p')
    fuente.className = 'chat-fuentes'
    fuente.textContent = `Páginas: ${sources.map(source => source.page).join(', ')}`
    article.append(fuente)
  }

  mensajesChat.append(article)
  mensajesChat.scrollTop = mensajesChat.scrollHeight
}

function reiniciarMensajes() {
  mensajesChat.replaceChildren()
  mostrarMensaje(
    'assistant',
    'Puedo responder preguntas sobre el PDF abierto. Revisa siempre las páginas citadas.'
  )
}

async function eliminarIndice(documentId) {
  try {
    const { ok, status, data } = await fetchApiStatus(
      `/chat/documents/${encodeURIComponent(documentId)}`,
      null,
      { method: 'DELETE', silent401: true }
    )
    // 401 al cerrar sesión y 404 si ya expiró son esperables: no requieren otro aviso.
    if (!ok && status !== 401 && status !== 404) {
      const message = (data && typeof data.error === 'string' && data.error) ||
        `No se pudo borrar el índice temporal (error ${status})`
      console.warn(message)
    }
  } catch (error) {
    console.warn('No se pudo borrar el índice temporal del chat.', error)
  }
}

export async function indexarDocumentoChat(pages) {
  const generation = ++indexGeneration
  state.chatDocumentId = null
  state.chatHistory = []
  reiniciarMensajes()
  actualizarDisponibilidad(false)
  textoBotonChat.textContent = 'Preparando chat…'
  estadoChat.classList.remove('chat-estado-error')
  estadoChat.textContent = 'Preparando el texto del PDF para consultas locales…'

  try {
    const { ok, status, data } = await fetchApiStatus('/chat/documents', { pages })
    if (!ok) {
      const message = (data && typeof data.error === 'string' && data.error) ||
        `No se pudo preparar el PDF (error ${status})`
      throw new ApiError(message, status, data)
    }
    if (!data || typeof data.documentId !== 'string' || !data.documentId) {
      throw new ApiError('El servidor devolvió un identificador de documento inválido.', 200, data)
    }
    if (generation !== indexGeneration) {
      // Si el usuario cambió de PDF durante la espera, elimina el índice que ya no usará.
      await eliminarIndice(data.documentId)
      return
    }

    state.chatDocumentId = data.documentId
    textoBotonChat.textContent = 'Preguntar al PDF'
    estadoChat.classList.remove('chat-estado-error')
    estadoChat.textContent = `PDF preparado: ${data.pages} páginas disponibles para consultar.`
    actualizarDisponibilidad(true)
  } catch (error) {
    if (generation !== indexGeneration) return
    if (error instanceof SesionCaducada) return
    textoBotonChat.textContent = 'Preguntar al PDF'
    mostrarErrorChat(`El chat no está disponible para este PDF: ${describirError(error)}`)
    console.error(error)
  }
}

export function mostrarErrorChat(message) {
  textoBotonChat.textContent = 'Preguntar al PDF'
  estadoChat.textContent = message
  estadoChat.classList.add('chat-estado-error')
  actualizarDisponibilidad(false)
}

export async function limpiarDocumentoChat() {
  // Cambiar la generación hace que cualquier respuesta pendiente quede obsoleta.
  indexGeneration++
  const documentId = state.chatDocumentId
  state.chatDocumentId = null
  state.chatHistory = []
  actualizarDisponibilidad(false)
  textoBotonChat.textContent = 'Preguntar al PDF'
  estadoChat.classList.remove('chat-estado-error')
  estadoChat.textContent = 'Abre un PDF para preparar el chat.'
  reiniciarMensajes()
  entradaChat.value = ''

  if (!documentId) return
  await eliminarIndice(documentId)
}

botonChat.addEventListener('click', () => {
  modalChat.hidden = false
  entradaChat.focus()
})

document.getElementById('cerrar-chat').addEventListener('click', () => {
  modalChat.hidden = true
  botonChat.focus()
})

modalChat.addEventListener('click', event => {
  if (event.target === modalChat) modalChat.hidden = true
})

document.addEventListener('keydown', event => {
  if (event.key === 'Escape' && !modalChat.hidden) modalChat.hidden = true
})

entradaChat.addEventListener('keydown', event => {
  if (event.key === 'Enter' && !event.shiftKey) {
    event.preventDefault()
    formularioChat.requestSubmit()
  }
})

formularioChat.addEventListener('submit', async event => {
  event.preventDefault()
  const question = entradaChat.value.trim()
  if (!state.chatDocumentId || !question || botonEnviar.disabled) return

  const documentId = state.chatDocumentId
  // El backend admite como máximo seis mensajes previos para limitar el contexto.
  const history = state.chatHistory.slice(-6)
  mostrarMensaje('user', question)
  entradaChat.value = ''
  entradaChat.disabled = true
  botonEnviar.disabled = true
  botonEnviar.textContent = 'Consultando…'
  estadoChat.classList.remove('chat-estado-error')
  estadoChat.textContent = 'Buscando en el documento…'

  try {
    const { ok, status, data } = await fetchApiStatus('/chat/ask', {
      documentId,
      question,
      history,
    })
    // No mostrar una respuesta del PDF anterior si el usuario cambió de documento mientras esperaba.
    if (state.chatDocumentId !== documentId) return
    if (!ok) {
      const message = (data && typeof data.error === 'string' && data.error) ||
        `No se pudo responder (error ${status})`
      throw new ApiError(message, status, data)
    }
    if (!data || typeof data.answer !== 'string' || !Array.isArray(data.sources)) {
      throw new ApiError('El servidor devolvió una respuesta inválida.', 200, data)
    }

    mostrarMensaje('assistant', data.answer, data.sources)
    state.chatHistory = [
      ...history,
      { role: 'user', content: question },
      { role: 'assistant', content: data.answer },
    ].slice(-6)
    estadoChat.textContent = 'Respuesta generada localmente.'
  } catch (error) {
    if (state.chatDocumentId !== documentId) return
    if (error instanceof SesionCaducada) return
    estadoChat.textContent = describirError(error)
    estadoChat.classList.add('chat-estado-error')
    console.error(error)
  } finally {
    // Solo se vuelve a habilitar el campo si sigue habiendo un PDF indexado.
    const ready = Boolean(state.chatDocumentId)
    entradaChat.disabled = !ready
    botonEnviar.disabled = !ready
    botonEnviar.textContent = 'Enviar'
    if (ready && !estadoChat.classList.contains('chat-estado-error')) {
      entradaChat.focus()
    }
  }
})
