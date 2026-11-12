import { output } from './dom.js'

// ===========================================
// BÚSQUEDA — no destruye spans anonimizados
// ===========================================

// Quita resaltados anteriores y resalta coincidencias sin modificar las etiquetas anonimizadas.
function resaltarEnContenedor(contenedor, termino) {
  // Reemplaza cada <mark> por su texto original y une nodos de texto adyacentes.
  contenedor.querySelectorAll('mark.resaltado').forEach(mark => {
    mark.replaceWith(document.createTextNode(mark.textContent))
  })
  contenedor.normalize()
  if (!termino) return

  // Escapa caracteres especiales para buscar el término literalmente.
  const escaped = termino.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
  const regex   = new RegExp(escaped, 'gi')

  // Recorre los nodos de texto, excluyendo el contenido de etiquetas anonimizadas.
  const textNodes = []
  const walker = document.createTreeWalker(contenedor, NodeFilter.SHOW_TEXT, {
    acceptNode(node) {
      return node.parentElement && node.parentElement.classList.contains('tag-anonimizado')
        ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT
    }
  })
  let node
  while ((node = walker.nextNode())) textNodes.push(node)

  textNodes.forEach(textNode => {
    const texto = textNode.textContent
    if (!regex.test(texto)) return
    regex.lastIndex = 0
    // Construye nodos de texto y <mark> en lugar de insertar HTML desde el texto buscado.
    const fragment = document.createDocumentFragment()
    let lastIndex = 0, match
    while ((match = regex.exec(texto)) !== null) {
      if (match.index > lastIndex) fragment.appendChild(document.createTextNode(texto.slice(lastIndex, match.index)))
      const mark = document.createElement('mark')
      mark.className = 'resaltado'
      mark.textContent = match[0]
      fragment.appendChild(mark)
      lastIndex = regex.lastIndex
    }
    if (lastIndex < texto.length) fragment.appendChild(document.createTextNode(texto.slice(lastIndex)))
    textNode.replaceWith(fragment)
  })
}

// Aplica la búsqueda actual a las dos representaciones del texto: capa PDF y resultado.
export function reaplicarBusqueda() {
  const val = document.getElementById('entrada-busqueda').value.trim()
  if (!val) return
  resaltarEnContenedor(document.getElementById('capa-texto'), val)
  resaltarEnContenedor(output, val)
}

// Actualiza los resaltados mientras el usuario escribe.
document.getElementById('entrada-busqueda').addEventListener('input', (e) => {
  const val = e.target.value.trim()
  resaltarEnContenedor(document.getElementById('capa-texto'), val)
  resaltarEnContenedor(output, val)
})

// La tecla Escape limpia la búsqueda y elimina sus resaltados.
document.getElementById('entrada-busqueda').addEventListener('keydown', (e) => {
  if (e.key === 'Escape') {
    e.target.value = ''
    resaltarEnContenedor(document.getElementById('capa-texto'), '')
    resaltarEnContenedor(output, '')
  }
})
