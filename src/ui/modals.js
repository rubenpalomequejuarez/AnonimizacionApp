import { state, modoConfig } from '../state.js'
import { fetchApi, fetchApiStatus, SesionCaducada, describirError } from '../api.js'
import { mostrarToast } from './toast.js'
import { updateText } from '../anonymize/run.js'

// ===========================================
// MODAL DICCIONARIO
// ===========================================

const modalDiccionario = document.getElementById('modal-diccionario')

// Crea una etiqueta para identificar palabras globales o mostrar el propietario.
function crearEtiqueta(texto, esGlobal) {
  const tag = document.createElement('span')
  tag.className   = 'etiqueta-propietario' + (esGlobal ? ' etiqueta-global' : '')
  tag.textContent = texto
  return tag
}

// Cada usuario ve sus palabras y las globales (y solo puede eliminar las suyas).
// El admin ve las de todos y puede eliminar cualquiera.
// Se construye con textContent (no innerHTML): el admin ve palabras escritas por otros usuarios.
// Consulta el diccionario y construye su lista con las acciones permitidas para el usuario.
async function renderDictionary() {
  const list = document.getElementById('lista-diccionario')
  try {
    const entries = await fetchApi('/get-dictionary')

    if (entries.length === 0) {
      list.innerHTML = '<li style="padding:8px 0;color:#64748b;">No hay palabras en el diccionario</li>'
      return
    }

    const esAdmin = state.usuario?.role === 'admin'
    list.innerHTML = ''
    entries.forEach(entry => {
      const li = document.createElement('li')
      li.style.cssText = 'display:flex;justify-content:space-between;align-items:center;padding:6px 0;border-bottom:1px solid #eee;'

      const texto = document.createElement('span')
      texto.textContent = entry.word
      if (entry.owner === null) texto.append(crearEtiqueta('global', true))
      else if (esAdmin && entry.owner !== state.usuario.username) texto.append(crearEtiqueta(entry.owner, false))
      li.append(texto)

      if (!entry.editable) {
        const candado = document.createElement('span')
        candado.className   = 'palabra-bloqueada'
        candado.textContent = '🔒'
        candado.title       = 'Solo un administrador puede eliminar esta palabra'
        li.append(candado)
      } else {
        const boton = document.createElement('button')
        boton.style.cssText = 'background:none;border:none;color:red;cursor:pointer;font-size:16px;'
        boton.title         = 'Eliminar'
        boton.textContent   = '❌'
        // Elimina la palabra con el alcance adecuado y actualiza la lista y el texto.
        boton.addEventListener('click', async () => {
          const body = { word: entry.word }
          if (esAdmin) {                       // el admin indica de quién es la palabra que borra
            if (entry.owner === null) body.global = true
            else body.owner = entry.owner
          }
          try {
            const { ok, data } = await fetchApiStatus('/remove-from-dictionary', body)
            if (!ok) { mostrarToast((data && data.error) || 'No se pudo eliminar', 'error'); return }
            li.remove()
            mostrarToast(`"${entry.word}" eliminada del diccionario`, 'advertencia')
            if (modoConfig.diccionario) updateText()
          } catch { /* si la sesión caducó, auth.js ya ha mostrado el login */ }
        })
        li.append(boton)
      }
      list.appendChild(li)
    })
  } catch (err) {
    // Con la sesión caducada auth.js ya ha cerrado el modal y mostrado el login.
    if (err instanceof SesionCaducada) return
    const li = document.createElement('li')
    li.textContent = `Error cargando el diccionario: ${describirError(err)}`
    list.replaceChildren(li)
  }
}

// Abre el modal del diccionario y carga su contenido.
document.getElementById('boton-diccionario').onclick = async () => { modalDiccionario.style.display = 'flex'; await renderDictionary() }
// Cierra el modal con su botón o al hacer clic en el fondo.
document.getElementById('cerrar-diccionario').onclick = () => { modalDiccionario.style.display = 'none' }
modalDiccionario.addEventListener('click', e => { if (e.target === modalDiccionario) modalDiccionario.style.display = 'none' })

// ===========================================
// MODAL AJUSTES
// ===========================================

// Abre o cierra el modal de ajustes desde sus controles o al pulsar fuera.
const modalAjustes = document.getElementById('modal-ajustes')
document.getElementById('boton-ajustes').onclick  = () => { modalAjustes.style.display = 'flex' }
document.getElementById('cerrar-ajustes').onclick = () => { modalAjustes.style.display = 'none' }
modalAjustes.addEventListener('click', e => { if (e.target === modalAjustes) modalAjustes.style.display = 'none' })

document.addEventListener('keydown', e => {
  // Escape cierra cualquiera de los dos modales si está abierto.
  if (e.key === 'Escape') {
    if (modalAjustes.style.display     === 'flex') modalAjustes.style.display     = 'none'
    if (modalDiccionario.style.display === 'flex') modalDiccionario.style.display = 'none'
  }
})

// Expone la apertura de ajustes para elementos que la invocan desde HTML.
window.abrirAjustes = function() { modalAjustes.style.display = 'flex' }
