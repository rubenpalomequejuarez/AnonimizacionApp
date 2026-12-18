import { fetchApi } from '../api.js'

// ===========================================
// CHAT DE AYUDA (Guía IA)
// Responde dudas sobre la aplicación con la guía de usuario y las FAQ
// (server/rag.py). La documentación se indexa desde la consola, no desde aquí.
// ===========================================

const modal = document.getElementById('modal-chat')
const boton = document.getElementById('boton-chat')
const cerrar = document.getElementById('cerrar-chat')
const form = document.getElementById('form-chat')
const entrada = document.getElementById('entrada-chat')
const enviar = document.getElementById('enviar-chat')
const mensajes = document.getElementById('mensajes-chat')
const estado = document.getElementById('estado-chat')

// El backend solo usa los últimos mensajes (RAG_HISTORY_MESSAGES); se envían algunos más de margen.
const MAX_HISTORIAL = 6
const bienvenida = mensajes?.firstElementChild

let history = []

// Al cerrar sesión: cierra el chat y borra la conversación, para que el siguiente
// usuario de este navegador no la vea ni se envíe como historial.
export function limpiarChat() {
  history = []
  if (!modal) return
  modal.hidden = true
  mensajes.replaceChildren(...(bienvenida ? [bienvenida] : []))
  entrada.value = ''
}

function abrir() {
  modal.hidden = false
  entrada.focus()
  cargarEstado()
}

function cerrarModal() {
  modal.hidden = true
}

function agregarMensaje(texto, tipo) {
  const elemento = document.createElement('div')
  elemento.className = `mensaje-chat mensaje-${tipo}`
  elemento.textContent = texto
  mensajes.append(elemento)
  mensajes.scrollTop = mensajes.scrollHeight
  return elemento
}

async function cargarEstado() {
  try {
    const data = await fetchApi('/chat/status')
    estado.textContent = data.indexed
      ? `Documentación local · ${data.chunks} fragmentos`
      : 'La documentación todavía no está indexada'
  } catch {
    estado.textContent = 'Asistente no disponible'
  }
}

// Muestra el apartado de cada fragmento usado (sin repetir), p. ej. "Preguntas frecuentes › Guardar".
function mostrarFuentes(sources) {
  if (!sources?.length) return
  const titulos = [...new Set(sources.map(source => source.titulo))]
  agregarMensaje(`Fuentes: ${titulos.join(' · ')}`, 'fuentes')
}

async function enviarPregunta(event) {
  event.preventDefault()
  const pregunta = entrada.value.trim()
  if (!pregunta) return

  agregarMensaje(pregunta, 'usuario')
  entrada.value = ''
  enviar.disabled = true
  const esperando = agregarMensaje('Consultando la guía…', 'espera')

  try {
    const data = await fetchApi('/chat/message', {
      question: pregunta,
      history: history.slice(-MAX_HISTORIAL),
    })
    esperando.remove()
    agregarMensaje(data.answer, 'asistente')
    history.push({ role: 'user', content: pregunta }, { role: 'assistant', content: data.answer })
    mostrarFuentes(data.sources)
  } catch (error) {
    esperando.remove()
    agregarMensaje(error.message || 'No se pudo consultar el asistente.', 'error')
  } finally {
    enviar.disabled = false
    entrada.focus()
  }
}

boton?.addEventListener('click', abrir)
cerrar?.addEventListener('click', cerrarModal)
form?.addEventListener('submit', enviarPregunta)

// Enter envía; Mayús+Enter hace un salto de línea.
entrada?.addEventListener('keydown', event => {
  if (event.key === 'Enter' && !event.shiftKey) {
    event.preventDefault()
    form.requestSubmit()
  }
})

modal?.addEventListener('click', event => {
  if (event.target === modal) cerrarModal()
})
