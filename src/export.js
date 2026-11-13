import { state, modoConfig } from './state.js'
import { output } from './dom.js'
import { mostrarToast } from './ui/toast.js'
import { escapeHtml } from './utils.js'

// ===========================================
// GUARDAR — PDF, TXT, JSON
// ===========================================

// Abre un menú con los formatos de descarga disponibles para el texto actual.
document.getElementById('boton-guardar').onclick = () => {
  const text = output.innerText.trim()
  if (!text) { alert('No hay texto para guardar'); return }

  // Coloca el menú junto al botón de guardar.
  const menu = document.createElement('div')
  menu.className = 'menu-guardar'
  const btn  = document.getElementById('boton-guardar')
  const rect = btn.getBoundingClientRect()
  menu.style.left = rect.left + 'px'
  menu.style.top  = (rect.bottom + 6) + 'px'

  // Cada opción realiza la exportación en el formato indicado.
  const items = [
    { label: '📄 Guardar como PDF',  fn: () => { const { jsPDF } = window.jspdf; const doc = new jsPDF(); doc.text(doc.splitTextToSize(text, 180), 10, 10); doc.save('documento_anonimizado.pdf') } },
    { label: '📝 Guardar como TXT',  fn: () => { const a = Object.assign(document.createElement('a'), { href: URL.createObjectURL(new Blob([text], { type: 'text/plain;charset=utf-8' })), download: 'documento_anonimizado.txt' }); a.click() } },
    { label: '🗂️ Guardar como JSON', fn: () => exportarJSON() },
  ]

  // Cierra el menú al elegir una opción o al hacer clic fuera de él.
  items.forEach((item, idx) => {
    if (idx > 0) { const s = document.createElement('div'); s.className = 'menu-guardar-separador'; menu.appendChild(s) }
    const el = document.createElement('div')
    el.className = 'menu-guardar-opcion'
    el.textContent   = item.label
    el.addEventListener('click', () => { closeMenu(); item.fn() })
    menu.appendChild(el)
  })

  document.body.appendChild(menu)
  const closeMenu = () => { if (menu.parentNode) menu.parentNode.removeChild(menu) }
  setTimeout(() => document.addEventListener('click', closeMenu, { once: true }), 0)
}

// Construye y descarga un JSON con metadatos y el detalle de cada token mostrado.
function exportarJSON() {
  const tokens = []
  output.childNodes.forEach(nodo => {
    // Los nodos de texto corresponden a contenido no anonimizado.
    if (nodo.nodeType === Node.TEXT_NODE) {
      nodo.textContent.split(' ').filter(p => p.length > 0).forEach(p => tokens.push({ texto: p, anonimizado: false, tipo: null, metodo: null }))
    // Para cada etiqueta busca el original y el método que la generó.
    } else if (nodo.nodeType === Node.ELEMENT_NODE && nodo.classList.contains('tag-anonimizado')) {
      const entry = state.originalMap.find(e => e.idx === parseInt(nodo.dataset.idx, 10))
      const metodo = ['ia','regex','diccionario'].find(m => nodo.classList.contains(`tag-${m}`)) || null
      tokens.push({ texto: entry ? entry.original : nodo.textContent, anonimizado: true, tipo: nodo.textContent.replace(/[\[\]]/g,'').trim(), metodo, reemplazo: nodo.textContent })
    // Otros elementos representan texto que ya fue restaurado por el usuario.
    } else if (nodo.nodeType === Node.ELEMENT_NODE) {
      nodo.textContent.split(' ').filter(p => p.length > 0).forEach(p => tokens.push({ texto: p, anonimizado: false, tipo: null, metodo: null, restaurado: true }))
    }
  })

  // Añade contexto de la página y de los métodos activos, además del texto resultante.
  const exportData = {
    metadatos: { fecha_exportacion: new Date().toISOString(), pagina: state.pageNum, total_paginas: state.totalPages, metodos_activos: { ia: modoConfig.ia, regex: modoConfig.regex, diccionario: modoConfig.diccionario }, total_tokens: tokens.length, total_anonimizados: tokens.filter(t => t.anonimizado).length, palabras_excluidas_manualmente: [...state.palabrasExcluidas] },
    texto_plano: output.innerText.trim(),
    tokens
  }

  const a = Object.assign(document.createElement('a'), { href: URL.createObjectURL(new Blob([JSON.stringify(exportData, null, 2)], { type: 'application/json;charset=utf-8' })), download: `documento_anonimizado_p${state.pageNum}.json` })
  a.click()
  mostrarToast('JSON exportado correctamente ✅', 'exito')
}

// ===========================================
// IMPRIMIR
// ===========================================

// Abre una ventana con el texto actual y lanza el diálogo de impresión del navegador.
document.getElementById('boton-imprimir').onclick = () => {
  const text = output.innerText.trim()
  if (!text) { alert('No hay texto para imprimir'); return }
  const v = window.open('', '_blank')
  if (!v) { mostrarToast('El navegador ha bloqueado la ventana de impresión', 'error'); return }
  // El texto viene del PDF y del usuario: se escapa para que no se interprete como HTML.
  v.document.write(`<html><head><title>Imprimir</title><style>body{font-family:Arial;padding:40px;white-space:pre-wrap;}</style></head><body>${escapeHtml(text)}</body></html>`)
  v.document.close()
  v.onload = () => v.print()
}
