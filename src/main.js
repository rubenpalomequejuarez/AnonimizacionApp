import './style.css'
import * as pdfjsLib from 'pdfjs-dist/build/pdf'
import pdfWorker from 'pdfjs-dist/build/pdf.worker?url'

pdfjsLib.GlobalWorkerOptions.workerSrc = pdfWorker

// ===========================================
// CONSTANTES
// ===========================================

const API_BASE = 'http://127.0.0.1:5000'

const ANON_TAGS = [
  '[NOMBRE]', '[DIRECCION]', '[PROFESION]', '[LUGAR]',
  '[ORGANIZACION]', '[EDAD]', '[FECHA]', '[EMAIL]', '[TEL]', '[CENSURADO]'
]

const TYPE_LABELS = {
  NOMBRE:    'Nombre de persona',
  DIRECCION: 'Dirección',
  PROFESION: 'Profesión',
  FECHA:     'Fecha',
  TELEFONO:  'Teléfono',
  EMAIL:     'Correo electrónico',
  DNI:       'DNI / Identificación',
  CENSURADO: 'Palabra censurada (diccionario)',
  OTRO:      'Otro dato personal'
}

const COLORES_METODO = {
  ia:          { bg: '#1a1919', color: '#e0e0e0', borde: '#000000' },
  regex:       { bg: '#696969', color: '#e0e0e0', borde: '#2e2e2e' },
  diccionario: { bg: '#be9d06', color: '#e0e0e0', borde: '#584b00' },
  presidio:    { bg: '#0078d4', color: '#ffffff', borde: '#005a9e' },
}

// ===========================================
// ESTADO GLOBAL
// ===========================================

let pdfDoc              = null
let pageNum             = 1
let totalPages          = 0
let originalMap         = []
let textoOriginalActual = ''
let palabrasExcluidas   = new Set()

let modoConfig = {
  ia:          true,
  regex:       false,
  diccionario: false,
  presidio:    false,
  tiposIA:     new Set(['NOMBRE','LUGAR','ORGANIZACION','FECHA','PROFESION','EDAD','EMAIL','TEL','DNI'])
}

// ===========================================
// REFERENCIAS DOM
// ===========================================

const canvas = document.getElementById('lienzo-pdf')
const output = document.getElementById('textoSalida')
canvas.style.display = 'none'

// ===========================================
// UTILIDADES
// ===========================================

function escapeHtml(str) {
  return String(str)
    .replace(/&/g, '&amp;').replace(/</g, '&lt;')
    .replace(/>/g, '&gt;').replace(/"/g, '&quot;')
}

function isNumericToken(tok) {
  return /^\d+[A-Za-z]?$/.test(tok.original.trim())
}

async function fetchApi(endpoint, body = null) {
  const options = body
    ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }
    : { method: 'GET' }
  const res = await fetch(`${API_BASE}${endpoint}`, options)
  return res.json()
}

// ===========================================
// TOAST
// ===========================================

function mostrarToast(mensaje, tipo = 'exito') {
  const col = {
    exito:       { bg: '#166534', borde: '#15803d' },
    advertencia: { bg: '#92400e', borde: '#b45309' },
    error:       { bg: '#991b1b', borde: '#b91c1c' },
  }[tipo] || { bg: '#166534', borde: '#15803d' }

  const toast = document.createElement('div')
  toast.style.cssText = `position:fixed;bottom:24px;right:24px;z-index:99999;background:${col.bg};color:white;padding:12px 20px;border-radius:8px;border:1px solid ${col.borde};box-shadow:0 4px 16px rgba(0,0,0,0.25);font-size:13.5px;font-weight:600;font-family:var(--fuente);max-width:320px;opacity:0;transition:opacity 0.25s;`
  toast.textContent = mensaje
  document.body.appendChild(toast)
  requestAnimationFrame(() => { toast.style.opacity = '1' })
  setTimeout(() => { toast.style.opacity = '0'; setTimeout(() => toast.remove(), 300) }, 3000)
}

// ===========================================
// QUITAR ANONIMIZACIÓN
// ===========================================

window.quitarAnonimizacion = function(span) {
  const idx   = parseInt(span.dataset.idx, 10)
  const entry = originalMap.find(e => e.idx === idx)
  if (!entry) { alert('No se encontró el texto original.'); return }

  palabrasExcluidas.add(entry.original.toLowerCase().trim())
  originalMap = originalMap.filter(e => e.idx !== idx)

  const restored = document.createElement('span')
  restored.style.cssText = 'background:#dcfce7;border-radius:3px;padding:0 2px;'
  restored.textContent = entry.original
  span.replaceWith(restored)
}

// ===========================================
// FUSIONAR RESULTADOS — soporta IA + Regex + Diccionario + Presidio
// ===========================================

function alinearConOriginal(wordsOrig, wordsAnon) {
  const result = []
  let iOrig = 0, iAnon = 0

  while (iOrig < wordsOrig.length) {
    const orig = wordsOrig[iOrig]
    if (iAnon >= wordsAnon.length) { result.push({ orig, tag: null }); iOrig++; continue }

    const anon  = wordsAnon[iAnon]
    const esTag = /^\[([A-Z]+)\]$/.test(anon)

    if (!esTag) {
      result.push({ orig, tag: null })
      iOrig++; iAnon++
    } else {
      const nextAnon  = wordsAnon[iAnon + 1] || null
      const esTagNext = nextAnon ? /^\[([A-Z]+)\]$/.test(nextAnon) : false
      const palabrasOrig = [orig]
      iOrig++

      if (!esTagNext && nextAnon) {
        let intentos = 0
        while (iOrig < wordsOrig.length && intentos < 10) {
          const sig = wordsOrig[iOrig]
          if (sig.toLowerCase() === nextAnon.toLowerCase()) break
          palabrasOrig.push(sig)
          iOrig++; intentos++
        }
      }
      result.push({ orig: palabrasOrig.join(' '), tag: anon })
      iAnon++
    }
  }
  return result
}

function fusionarResultados(original, textoIA, textoRegex, textoDic, textoPresidio) {
  const wordsOrig    = original.split(' ')
  const alinIA       = textoIA       ? alinearConOriginal(wordsOrig, textoIA.split(' '))       : null
  const alinRegex    = textoRegex    ? alinearConOriginal(wordsOrig, textoRegex.split(' '))    : null
  const alinDic      = textoDic      ? alinearConOriginal(wordsOrig, textoDic.split(' '))      : null
  const alinPresidio = textoPresidio ? alinearConOriginal(wordsOrig, textoPresidio.split(' ')) : null

  originalMap = []
  const htmlParts = []
  let idxMap = 0

  const base = alinIA || alinRegex || alinDic || alinPresidio
  if (!base) { output.innerHTML = escapeHtml(original); return }

  for (let i = 0; i < base.length; i++) {
    const item = base[i]

    const tagIA       = alinIA       && alinIA[i]       ? alinIA[i].tag       : null
    const tagRegex    = alinRegex    && alinRegex[i]    ? alinRegex[i].tag    : null
    const tagDic      = alinDic      && alinDic[i]      ? alinDic[i].tag      : null
    const tagPresidio = alinPresidio && alinPresidio[i] ? alinPresidio[i].tag : null

    if (!tagIA && !tagRegex && !tagDic && !tagPresidio) {
      htmlParts.push(escapeHtml(item.orig))
      continue
    }

    const tag    = tagIA || tagRegex || tagDic || tagPresidio
    const metodo = tagIA ? 'ia' : tagRegex ? 'regex' : tagDic ? 'diccionario' : 'presidio'
    const tipo   = tag.replace(/[\[\]]/g, '')
    const col    = COLORES_METODO[metodo]

    const origReal = (tagIA       && alinIA[i].orig)       ||
                     (tagRegex    && alinRegex[i].orig)    ||
                     (tagDic      && alinDic[i].orig)      ||
                     (tagPresidio && alinPresidio[i].orig) ||
                     item.orig

    if (palabrasExcluidas.has(origReal.toLowerCase().trim())) {
      htmlParts.push(escapeHtml(origReal))
      continue
    }

    originalMap.push({ idx: idxMap, tag: `[${tipo}]`, original: origReal })
    htmlParts.push(
      `<span class="tag-anonimizado tag-${metodo}" data-idx="${idxMap}" ` +
      `style="background:${col.bg};color:${col.color};border:1px solid ${col.borde};cursor:pointer;" ` +
      `title="Clic para restaurar '${escapeHtml(origReal)}'" ` +
      `onclick="quitarAnonimizacion(this)">[${tipo}]</span>`
    )
    idxMap++
  }

  output.innerHTML = htmlParts.join(' ')
}

// ===========================================
// PDF — RENDERIZADO Y CARGA
// ===========================================

async function renderPage(num) {
  const page        = await pdfDoc.getPage(num)
  const textContent = await page.getTextContent()
  const fullText    = textContent.items.map(item => item.str).join(' ')

  const textLayerDiv = document.getElementById('capa-texto')
  textLayerDiv.innerHTML = ''
  textLayerDiv.innerText = fullText

  document.getElementById('info-pagina').textContent = `${pageNum} / ${totalPages}`
  reaplicarBusqueda()
}

document.getElementById('boton-cargar').onclick = () =>
  document.getElementById('entrada-archivo').click()

document.getElementById('entrada-archivo').addEventListener('change', async (e) => {
  const file = e.target.files[0]
  if (!file) return

  palabrasExcluidas = new Set()
  let arrayBuffer   = await file.arrayBuffer()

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
  pdfDoc     = await pdfjsLib.getDocument(typedarray).promise
  totalPages = pdfDoc.numPages
  pageNum    = 1
  await renderPage(pageNum)
  updateText()
})

// ===========================================
// NAVEGACIÓN
// ===========================================

document.getElementById('boton-anterior').onclick = () => {
  if (pdfDoc && pageNum > 1) { pageNum--; palabrasExcluidas.clear(); renderPage(pageNum); updateText() }
}
document.getElementById('boton-siguiente').onclick = () => {
  if (pdfDoc && pageNum < totalPages) { pageNum++; palabrasExcluidas.clear(); renderPage(pageNum); updateText() }
}
document.getElementById('boton-anterior-derecho').onclick = () => {
  if (pdfDoc && pageNum > 1) { pageNum--; palabrasExcluidas.clear(); renderPage(pageNum); updateText() }
}
document.getElementById('boton-siguiente-derecho').onclick = () => {
  if (pdfDoc && pageNum < totalPages) { pageNum++; palabrasExcluidas.clear(); renderPage(pageNum); updateText() }
}

// ===========================================
// ANONIMIZAR — MODO DIRECTO
// ===========================================

async function updateText() {
  if (!pdfDoc) return

  const page     = await pdfDoc.getPage(pageNum)
  const content  = await page.getTextContent()
  const pageText = content.items.map(i => i.str).join(' ')
  textoOriginalActual = pageText
  document.getElementById('info-pagina-derecha').textContent = `${pageNum} / ${totalPages}`

  if (!modoConfig.ia && !modoConfig.regex && !modoConfig.diccionario && !modoConfig.presidio) {
    output.innerText = pageText
    originalMap = []
    return
  }

  try {
    let textoIA       = pageText
    let textoRegex    = pageText
    let textoDic      = pageText
    let textoPresidio = pageText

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
    if (modoConfig.presidio) {
      const data = await fetchApi('/anonymize-presidio', { text: pageText })
      textoPresidio = data.anonymizedText || pageText
    }

    fusionarResultados(
      pageText,
      modoConfig.ia          ? textoIA       : null,
      modoConfig.regex       ? textoRegex    : null,
      modoConfig.diccionario ? textoDic      : null,
      modoConfig.presidio    ? textoPresidio : null
    )
  } catch (err) {
    console.error(err)
    output.innerText = 'Error conectando con el backend'
  }
}

// ===========================================
// REVISIÓN INTERACTIVA
// ===========================================

function groupEntities(tokens) {
  const reclassified = tokens.map((tok, i) => {
    if (isNumericToken(tok) && tok.type !== 'FECHA') {
      const prev = tokens[i - 1]
      const next = tokens[i + 1]
      if ((prev && prev.type === 'DIRECCION') || (next && next.type === 'DIRECCION'))
        return { ...tok, type: 'DIRECCION' }
    }
    return tok
  })

  const entities = []
  let i = 0
  while (i < reclassified.length) {
    const tok = reclassified[i]
    if (tok.type === 'DIRECCION') {
      let j = i + 1
      while (j < reclassified.length && reclassified[j].type === 'DIRECCION') j++
      const merged = reclassified.slice(i, j)
      entities.push({ type: 'DIRECCION', original: merged.map(t => t.original).join(' '), replacement: '[DIRECCION]', indices: merged.map(t => t.index) })
      i = j
    } else {
      entities.push({ type: tok.type, original: tok.original, replacement: `[${tok.type}]`, indices: [tok.index] })
      i++
    }
  }
  return entities
}

function askUser(entity, current, total) {
  return new Promise((resolve) => {
    const modal  = document.getElementById('modal-revision')
    const yes    = document.getElementById('boton-anonimizar-modal')
    const no     = document.getElementById('boton-dejar')
    const cancel = document.getElementById('boton-cancelar')

    document.getElementById('contador-revision').textContent        = `${current} / ${total}`
    document.getElementById('etiqueta-tipo-revision').textContent   = TYPE_LABELS[entity.type] || entity.type
    document.getElementById('texto-original-revision').textContent  = entity.original
    document.getElementById('valor-reemplazo-revision').textContent = entity.replacement
    modal.style.display = 'flex'

    const cleanup = () => { modal.style.display = 'none'; yes.onclick = no.onclick = cancel.onclick = null }
    yes.onclick    = () => { cleanup(); resolve('yes') }
    no.onclick     = () => { cleanup(); resolve('no') }
    cancel.onclick = () => { cleanup(); resolve('cancel') }
  })
}

async function reviewAnonymization() {
  if (!pdfDoc) return

  const page     = await pdfDoc.getPage(pageNum)
  const content  = await page.getTextContent()
  const pageText = content.items.map(item => item.str).join(' ')
  textoOriginalActual = pageText
  document.getElementById('info-pagina-derecha').textContent = `${pageNum} / ${totalPages}`

  if (!modoConfig.ia && !modoConfig.regex && !modoConfig.diccionario && !modoConfig.presidio) {
    originalMap = []; output.innerText = pageText; return
  }

  let textoIA = pageText, textoRegex = pageText, textoDic = pageText, textoPresidio = pageText

  try {
    if (modoConfig.ia)          { const d = await fetchApi('/anonymize', { text: pageText, tipos: [...modoConfig.tiposIA] }); textoIA = d.anonymizedText || pageText }
    if (modoConfig.regex)       { const d = await fetchApi('/anonymize-regex', { text: pageText }); textoRegex = d.anonymizedText || pageText }
    if (modoConfig.diccionario) { const d = await fetchApi('/anonymize-dictionary', { text: pageText }); textoDic = d.anonymizedText || pageText }
    if (modoConfig.presidio)    { const d = await fetchApi('/anonymize-presidio', { text: pageText }); textoPresidio = d.anonymizedText || pageText }
  } catch { output.innerText = 'Error conectando con el backend'; return }

  const originalWords = pageText.split(' ')
  const textoRef  = modoConfig.ia ? textoIA : modoConfig.regex ? textoRegex : modoConfig.presidio ? textoPresidio : textoDic
  const anonWords = textoRef.split(' ')
  const changedTokens = []

  for (let i = 0; i < Math.min(originalWords.length, anonWords.length); i++) {
    const match = anonWords[i].match(/^\[([A-Z]+)\]$/)
    if (match) changedTokens.push({ index: i, original: originalWords[i], type: match[1] })
  }

  if (modoConfig.diccionario) {
    const dicWords = textoDic.split(' ')
    for (let i = 0; i < Math.min(originalWords.length, dicWords.length); i++) {
      const match = dicWords[i].match(/^\[(CENSURADO)\]$/)
      if (match && !changedTokens.find(t => t.index === i))
        changedTokens.push({ index: i, original: originalWords[i], type: 'CENSURADO' })
    }
    changedTokens.sort((a, b) => a.index - b.index)
  }

  if (changedTokens.length === 0) {
    fusionarResultados(pageText, modoConfig.ia ? textoIA : null, modoConfig.regex ? textoRegex : null, modoConfig.diccionario ? textoDic : null, modoConfig.presidio ? textoPresidio : null)
    return
  }

  const entities            = groupEntities(changedTokens)
  const rIA                 = textoIA.split(' ')
  const rRegex              = textoRegex.split(' ')
  const rDic                = textoDic.split(' ')
  const rPresidio           = textoPresidio.split(' ')

  for (let e = 0; e < entities.length; e++) {
    const entity   = entities[e]
    const decision = await askUser(entity, e + 1, entities.length)
    if (decision === 'cancel') break
    if (decision === 'no') {
      entity.original.split(' ').forEach(w => palabrasExcluidas.add(w.toLowerCase()))
      entity.indices.forEach((idx, pos) => {
        const orig = entity.original.split(' ')[pos] ?? originalWords[idx]
        if (rIA[idx]      && /^\[[A-Z]+\]$/.test(rIA[idx]))      rIA[idx]      = orig
        if (rRegex[idx]   && /^\[[A-Z]+\]$/.test(rRegex[idx]))   rRegex[idx]   = orig
        if (rDic[idx]     && /^\[[A-Z]+\]$/.test(rDic[idx]))     rDic[idx]     = orig
        if (rPresidio[idx] && /^\[[A-Z]+\]$/.test(rPresidio[idx])) rPresidio[idx] = orig
      })
    }
  }

  fusionarResultados(
    originalWords.join(' '),
    modoConfig.ia          ? rIA.join(' ')      : null,
    modoConfig.regex       ? rRegex.join(' ')   : null,
    modoConfig.diccionario ? rDic.join(' ')     : null,
    modoConfig.presidio    ? rPresidio.join(' '): null
  )
}

document.getElementById('boton-anonimizar').onclick = () => reviewAnonymization()

// ===========================================
// GUARDAR — PDF, TXT, JSON
// ===========================================

document.getElementById('boton-guardar').onclick = () => {
  const text = output.innerText.trim()
  if (!text) { alert('No hay texto para guardar'); return }

  const menu = document.createElement('div')
  menu.style.cssText = 'position:fixed;z-index:9999;background:white;border:1px solid #ddd;border-radius:8px;box-shadow:0 4px 16px rgba(0,0,0,0.15);min-width:180px;font-size:14px;overflow:hidden;'
  const btn  = document.getElementById('boton-guardar')
  const rect = btn.getBoundingClientRect()
  menu.style.left = rect.left + 'px'
  menu.style.top  = (rect.bottom + 6) + 'px'

  const items = [
    { label: '📄 Guardar como PDF',  fn: () => { const { jsPDF } = window.jspdf; const doc = new jsPDF(); doc.text(doc.splitTextToSize(text, 180), 10, 10); doc.save('documento_anonimizado.pdf') } },
    { label: '📝 Guardar como TXT',  fn: () => { const a = Object.assign(document.createElement('a'), { href: URL.createObjectURL(new Blob([text], { type: 'text/plain;charset=utf-8' })), download: 'documento_anonimizado.txt' }); a.click() } },
    { label: '🗂️ Guardar como JSON', fn: () => exportarJSON() },
  ]

  items.forEach((item, idx) => {
    if (idx > 0) { const s = document.createElement('div'); s.style.cssText = 'height:1px;background:#f0f0f0;'; menu.appendChild(s) }
    const el = document.createElement('div')
    el.style.cssText = 'padding:10px 16px;cursor:pointer;'
    el.textContent   = item.label
    el.addEventListener('mouseenter', () => { el.style.background = '#f5f7fa' })
    el.addEventListener('mouseleave', () => { el.style.background = 'white' })
    el.addEventListener('click', () => { closeMenu(); item.fn() })
    menu.appendChild(el)
  })

  document.body.appendChild(menu)
  const closeMenu = () => { if (menu.parentNode) menu.parentNode.removeChild(menu) }
  setTimeout(() => document.addEventListener('click', closeMenu, { once: true }), 0)
}

function exportarJSON() {
  const tokens = []
  output.childNodes.forEach(nodo => {
    if (nodo.nodeType === Node.TEXT_NODE) {
      nodo.textContent.split(' ').filter(p => p.length > 0).forEach(p => tokens.push({ texto: p, anonimizado: false, tipo: null, metodo: null }))
    } else if (nodo.nodeType === Node.ELEMENT_NODE && nodo.classList.contains('tag-anonimizado')) {
      const entry = originalMap.find(e => e.idx === parseInt(nodo.dataset.idx, 10))
      const metodo = ['ia','regex','diccionario','presidio'].find(m => nodo.classList.contains(`tag-${m}`)) || null
      tokens.push({ texto: entry ? entry.original : nodo.textContent, anonimizado: true, tipo: nodo.textContent.replace(/[\[\]]/g,'').trim(), metodo, reemplazo: nodo.textContent })
    } else if (nodo.nodeType === Node.ELEMENT_NODE) {
      nodo.textContent.split(' ').filter(p => p.length > 0).forEach(p => tokens.push({ texto: p, anonimizado: false, tipo: null, metodo: null, restaurado: true }))
    }
  })

  const exportData = {
    metadatos: { fecha_exportacion: new Date().toISOString(), pagina: pageNum, total_paginas: totalPages, metodos_activos: { ia: modoConfig.ia, regex: modoConfig.regex, diccionario: modoConfig.diccionario, presidio: modoConfig.presidio }, total_tokens: tokens.length, total_anonimizados: tokens.filter(t => t.anonimizado).length, palabras_excluidas_manualmente: [...palabrasExcluidas] },
    texto_plano: output.innerText.trim(),
    tokens
  }

  const a = Object.assign(document.createElement('a'), { href: URL.createObjectURL(new Blob([JSON.stringify(exportData, null, 2)], { type: 'application/json;charset=utf-8' })), download: `documento_anonimizado_p${pageNum}.json` })
  a.click()
  mostrarToast('JSON exportado correctamente ✅', 'exito')
}

// ===========================================
// IMPRIMIR
// ===========================================

document.getElementById('boton-imprimir').onclick = () => {
  const text = output.innerText.trim()
  if (!text) { alert('No hay texto para imprimir'); return }
  const v = window.open('', '_blank')
  v.document.write(`<html><head><title>Imprimir</title><style>body{font-family:Arial;padding:40px;white-space:pre-wrap;}</style></head><body>${text}</body></html>`)
  v.document.close()
  v.onload = () => v.print()
}

// ===========================================
// REINICIAR
// ===========================================

document.getElementById('boton-reiniciar').onclick = () => {
  output.innerHTML = ''
  document.getElementById('capa-texto').innerHTML            = ''
  document.getElementById('entrada-busqueda').value          = ''
  document.getElementById('info-pagina').textContent         = '0 / 0'
  document.getElementById('info-pagina-derecha').textContent = '0 / 0'
  pdfDoc = null; pageNum = 1; totalPages = 0
  textoOriginalActual = ''; originalMap = []; palabrasExcluidas = new Set()
}

// ===========================================
// BÚSQUEDA — no destruye spans anonimizados
// ===========================================

function resaltarEnContenedor(contenedor, termino) {
  contenedor.querySelectorAll('mark.resaltado').forEach(mark => {
    mark.replaceWith(document.createTextNode(mark.textContent))
  })
  contenedor.normalize()
  if (!termino) return

  const escaped = termino.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
  const regex   = new RegExp(escaped, 'gi')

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

function reaplicarBusqueda() {
  const val = document.getElementById('entrada-busqueda').value.trim()
  if (!val) return
  resaltarEnContenedor(document.getElementById('capa-texto'), val)
  resaltarEnContenedor(output, val)
}

document.getElementById('entrada-busqueda').addEventListener('input', (e) => {
  const val = e.target.value.trim()
  resaltarEnContenedor(document.getElementById('capa-texto'), val)
  resaltarEnContenedor(output, val)
})

document.getElementById('entrada-busqueda').addEventListener('keydown', (e) => {
  if (e.key === 'Escape') {
    e.target.value = ''
    resaltarEnContenedor(document.getElementById('capa-texto'), '')
    resaltarEnContenedor(output, '')
  }
})

// ===========================================
// MODO OSCURO
// ===========================================

document.getElementById('boton-tema').addEventListener('click', () => {
  document.body.classList.toggle('oscuro')
  const isDark = document.body.classList.contains('oscuro')
  document.getElementById('boton-tema').innerHTML = isDark
    ? `<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="5"/><line x1="12" y1="1" x2="12" y2="3"/><line x1="12" y1="21" x2="12" y2="23"/><line x1="4.22" y1="4.22" x2="5.64" y2="5.64"/><line x1="18.36" y1="18.36" x2="19.78" y2="19.78"/><line x1="1" y1="12" x2="3" y2="12"/><line x1="21" y1="12" x2="23" y2="12"/><line x1="4.22" y1="19.78" x2="5.64" y2="18.36"/><line x1="18.36" y1="5.64" x2="19.78" y2="4.22"/></svg> Modo claro`
    : `<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/></svg> Modo oscuro`
})

// ===========================================
// MENÚ CONTEXTUAL (clic derecho)
// ===========================================

let savedSelection = ''
const ctxMenu  = document.createElement('div')
ctxMenu.style.cssText = 'display:none;position:fixed;z-index:9999;background:white;border:1px solid #ddd;border-radius:8px;box-shadow:0 4px 16px rgba(0,0,0,0.15);min-width:210px;font-size:14px;overflow:hidden;'

const deanonItem = document.createElement('div')
const sepItem    = document.createElement('div')
sepItem.style.cssText = 'height:1px;background:#f0f0f0;display:none;'
const dictItem   = document.createElement('div')
dictItem.style.cssText = 'padding:10px 16px;cursor:pointer;display:flex;align-items:center;gap:8px;'
dictItem.textContent   = '📖 Añadir al diccionario'

ctxMenu.appendChild(deanonItem)
ctxMenu.appendChild(sepItem)
ctxMenu.appendChild(dictItem)
document.body.appendChild(ctxMenu)

;[deanonItem, dictItem].forEach(el => {
  el.addEventListener('mouseenter', () => { el.style.background = '#f5f7fa' })
  el.addEventListener('mouseleave', () => { el.style.background = 'white' })
})

document.addEventListener('click',   () => { ctxMenu.style.display = 'none' })
document.addEventListener('keydown', ev => { if (ev.key === 'Escape') ctxMenu.style.display = 'none' })

function showContextMenu(e) {
  const selection = window.getSelection().toString().trim()
  if (!selection) return
  e.preventDefault()
  savedSelection = selection

  const isAnonTag = ANON_TAGS.some(tag => selection.includes(tag))
  deanonItem.style.display = isAnonTag ? 'flex' : 'none'
  sepItem.style.display    = isAnonTag ? 'block' : 'none'

  const x = Math.min(e.clientX, window.innerWidth - 230)
  const y = Math.min(e.clientY, window.innerHeight - 110)
  ctxMenu.style.left = x + 'px'
  ctxMenu.style.top  = y + 'px'
  ctxMenu.style.display = 'block'
}

deanonItem.addEventListener('click', () => {
  ctxMenu.style.display = 'none'
  const sel = window.getSelection()
  if (!sel || sel.rangeCount === 0) return
  let node = sel.anchorNode
  while (node && node.nodeType !== 1) node = node.parentNode
  if (node && node.classList && node.classList.contains('tag-anonimizado')) quitarAnonimizacion(node)
})

dictItem.addEventListener('click', async () => {
  ctxMenu.style.display = 'none'
  const selection = savedSelection
  if (!selection) return

  try {
    const palabrasActuales = await fetchApi('/get-dictionary')
    if (palabrasActuales.some(w => w.toLowerCase() === selection.toLowerCase())) {
      mostrarToast(`"${selection}" ya está en el diccionario`, 'advertencia')
      return
    }
  } catch { /* continuar */ }

  if (!confirm(`¿Añadir "${selection}" al diccionario?`)) return

  try {
    await fetchApi('/add-to-dictionary', { word: selection })
    mostrarToast(`"${selection}" añadida al diccionario ✅`, 'exito')
    updateText()
  } catch {
    mostrarToast('Error de conexión con el servidor', 'error')
  }
})

document.getElementById('capa-texto').addEventListener('contextmenu', showContextMenu)
output.addEventListener('contextmenu', showContextMenu)

// ===========================================
// MODAL DICCIONARIO
// ===========================================

const modalDiccionario = document.getElementById('modal-diccionario')

async function renderDictionary() {
  try {
    const words = await fetchApi('/get-dictionary')
    const list  = document.getElementById('lista-diccionario')

    if (words.length === 0) {
      list.innerHTML = '<li style="padding:8px 0;color:#64748b;">No hay palabras en el diccionario</li>'
      return
    }

    list.innerHTML = ''
    words.forEach(word => {
      const li = document.createElement('li')
      li.style.cssText = 'display:flex;justify-content:space-between;align-items:center;padding:6px 0;border-bottom:1px solid #eee;'
      li.innerHTML = `<span>${word}</span><button style="background:none;border:none;color:red;cursor:pointer;font-size:16px;" title="Eliminar">❌</button>`
      li.querySelector('button').addEventListener('click', async () => {
        await fetchApi('/remove-from-dictionary', { word })
        li.remove()
        mostrarToast(`"${word}" eliminada del diccionario`, 'advertencia')
        if (modoConfig.diccionario) updateText()
      })
      list.appendChild(li)
    })
  } catch {
    document.getElementById('lista-diccionario').innerHTML = '<li>Error cargando diccionario</li>'
  }
}

document.getElementById('boton-diccionario').onclick = async () => { modalDiccionario.style.display = 'flex'; await renderDictionary() }
document.getElementById('cerrar-diccionario').onclick = () => { modalDiccionario.style.display = 'none' }
modalDiccionario.addEventListener('click', e => { if (e.target === modalDiccionario) modalDiccionario.style.display = 'none' })

// ===========================================
// MODAL AJUSTES
// ===========================================

const modalAjustes = document.getElementById('modal-ajustes')
document.getElementById('boton-ajustes').onclick  = () => { modalAjustes.style.display = 'flex' }
document.getElementById('cerrar-ajustes').onclick = () => { modalAjustes.style.display = 'none' }
modalAjustes.addEventListener('click', e => { if (e.target === modalAjustes) modalAjustes.style.display = 'none' })

document.addEventListener('keydown', e => {
  if (e.key === 'Escape') {
    if (modalAjustes.style.display     === 'flex') modalAjustes.style.display     = 'none'
    if (modalDiccionario.style.display === 'flex') modalDiccionario.style.display = 'none'
  }
})

window.abrirAjustes = function() { modalAjustes.style.display = 'flex' }

// ===========================================
// CHECKBOXES AJUSTES
// ===========================================

const checkIA       = document.getElementById('check-ia')
const checkRegex    = document.getElementById('check-regex')
const checkDic      = document.getElementById('check-diccionario')
const checkPresidio = document.getElementById('check-presidio')
const panelTipos    = document.getElementById('panel-tipos-ia')

function syncTiposPanel() { panelTipos.classList.toggle('oculto', !checkIA.checked) }

let debounceTimer = null
function debouncedUpdateText(delay = 400) {
  clearTimeout(debounceTimer)
  debounceTimer = setTimeout(() => updateText(), delay)
}

checkIA.addEventListener('change', () => { modoConfig.ia = checkIA.checked; syncTiposPanel(); debouncedUpdateText(); actualizarLeyenda() })
checkRegex.addEventListener('change', () => { modoConfig.regex = checkRegex.checked; debouncedUpdateText(); actualizarLeyenda() })
checkDic.addEventListener('change', () => { modoConfig.diccionario = checkDic.checked; debouncedUpdateText(); actualizarLeyenda() })
checkPresidio.addEventListener('change', () => { modoConfig.presidio = checkPresidio.checked; debouncedUpdateText(); actualizarLeyenda() })

// Chips de tipos IA — habilitados y funcionales
document.querySelectorAll('.chip-tipo input').forEach(cb => {
  cb.disabled = false
  cb.addEventListener('change', () => {
    if (cb.checked) modoConfig.tiposIA.add(cb.dataset.tipo)
    else modoConfig.tiposIA.delete(cb.dataset.tipo)
    debouncedUpdateText()
  })
})

// Comprobar disponibilidad de Presidio al arrancar
fetchApi('/presidio-status').then(data => {
  if (checkPresidio && !data.disponible) {
    checkPresidio.disabled = true
    const desc = checkPresidio.closest('label')?.querySelector('.desc-opcion')
    if (desc) desc.textContent = 'No disponible — instala presidio-analyzer y presidio-anonymizer'
  }
}).catch(() => {})

// ===========================================
// LEYENDA DINÁMICA
// ===========================================

function actualizarLeyenda() {
  const leyenda      = document.getElementById('leyenda-metodos')
  const itemIA       = document.getElementById('leyenda-ia')
  const itemRegex    = document.getElementById('leyenda-regex')
  const itemDic      = document.getElementById('leyenda-dic')
  const itemPresidio = document.getElementById('leyenda-presidio')

  if (!leyenda) return
  leyenda.classList.toggle('oculta', !(modoConfig.ia || modoConfig.regex || modoConfig.diccionario || modoConfig.presidio))

  if (itemIA)       itemIA.style.display       = modoConfig.ia          ? 'inline-flex' : 'none'
  if (itemRegex)    itemRegex.style.display    = modoConfig.regex       ? 'inline-flex' : 'none'
  if (itemDic)      itemDic.style.display      = modoConfig.diccionario ? 'inline-flex' : 'none'
  if (itemPresidio) itemPresidio.style.display = modoConfig.presidio    ? 'inline-flex' : 'none'
}

// ===========================================
// INICIALIZACIÓN
// ===========================================

syncTiposPanel()
actualizarLeyenda()