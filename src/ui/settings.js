import { modoConfig } from '../state.js'
import { updateText } from '../anonymize/run.js'

// ===========================================
// CHECKBOXES AJUSTES
// ===========================================

const checkIA       = document.getElementById('check-ia')
const checkRegex    = document.getElementById('check-regex')
const checkDic      = document.getElementById('check-diccionario')
const panelTipos    = document.getElementById('panel-tipos-ia')

// Muestra el panel de tipos de entidad solo cuando la IA está activada.
function syncTiposPanel() { panelTipos.classList.toggle('oculto', !checkIA.checked) }

let debounceTimer = null
// Agrupa cambios rápidos para evitar ejecutar la anonimización repetidamente.
function debouncedUpdateText(delay = 400) {
  clearTimeout(debounceTimer)
  debounceTimer = setTimeout(() => updateText(), delay)
}

checkIA.addEventListener('change', () => { modoConfig.ia = checkIA.checked; syncTiposPanel(); debouncedUpdateText(); actualizarLeyenda() })
checkRegex.addEventListener('change', () => { modoConfig.regex = checkRegex.checked; debouncedUpdateText(); actualizarLeyenda() })
checkDic.addEventListener('change', () => { modoConfig.diccionario = checkDic.checked; debouncedUpdateText(); actualizarLeyenda() })

// Sincroniza los tipos elegidos en la interfaz con la configuración de IA.
document.querySelectorAll('.chip-tipo input').forEach(cb => {
  cb.disabled = false
  cb.addEventListener('change', () => {
    if (cb.checked) modoConfig.tiposIA.add(cb.dataset.tipo)
    else modoConfig.tiposIA.delete(cb.dataset.tipo)
    debouncedUpdateText()
  })
})

// ===========================================
// LEYENDA DINÁMICA
// ===========================================

// Actualiza la visibilidad de la leyenda y de cada método según la configuración activa.
function actualizarLeyenda() {
  const leyenda      = document.getElementById('leyenda-metodos')
  const itemIA       = document.getElementById('leyenda-ia')
  const itemRegex    = document.getElementById('leyenda-regex')
  const itemDic      = document.getElementById('leyenda-dic')

  if (!leyenda) return
  leyenda.classList.toggle('oculta', !(modoConfig.ia || modoConfig.regex || modoConfig.diccionario))

  if (itemIA)       itemIA.style.display       = modoConfig.ia          ? 'inline-flex' : 'none'
  if (itemRegex)    itemRegex.style.display    = modoConfig.regex       ? 'inline-flex' : 'none'
  if (itemDic)      itemDic.style.display      = modoConfig.diccionario ? 'inline-flex' : 'none'
}

// ===========================================
// INICIALIZACIÓN
// ===========================================

// Ajusta los controles y la leyenda al cargar este módulo.
syncTiposPanel()
actualizarLeyenda()
