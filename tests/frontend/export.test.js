// El JSON exportado no debe contener los datos originales. DOM simulado mínimo.
import test from 'node:test'
import assert from 'node:assert/strict'

test('el JSON exportado no incluye los textos originales', async t => {
  t.mock.timers.enable({ apis: ['setTimeout'] })   // el menú y los avisos usan temporizadores
  const elementos = {}
  const crear = () => ({ style: {}, classList: { add() {}, remove() {}, toggle() {}, contains: () => false },
    appendChild() {}, append() {}, remove() {}, addEventListener(_, fn) { this.pulsar = fn }, click() {},
    getBoundingClientRect: () => ({ left: 0, bottom: 0 }) })
  const creados = []
  globalThis.document = {
    getElementById: id => (elementos[id] ??= crear()),
    createElement: () => { const el = crear(); creados.push(el); return el },
    body: crear(), addEventListener() {},
  }
  globalThis.requestAnimationFrame = () => {}
  globalThis.Node = { TEXT_NODE: 3, ELEMENT_NODE: 1 }
  let blob
  URL.createObjectURL = b => { blob = b; return 'blob:prueba' }

  const { state } = await import('../../src/state.js')
  const { output } = await import('../../src/dom.js')
  await import('../../src/export.js')

  state.originalMap = [{ idx: 0, tag: '[NOMBRE]', original: 'Juan Pérez' }]
  state.palabrasExcluidas = new Set(['mérida'])
  output.innerText = '[NOMBRE] vive aquí'
  output.childNodes = [
    { nodeType: 1, textContent: '[NOMBRE]', dataset: { idx: '0' },
      classList: { contains: c => ['tag-anonimizado', 'tag-ia'].includes(c) } },
    { nodeType: 3, textContent: ' vive aquí' },
  ]

  elementos['boton-guardar'].onclick()
  creados.find(el => el.textContent?.includes('JSON')).pulsar()

  const texto = await blob.text()
  assert.doesNotMatch(texto, /Juan|Pérez|mérida/i)
  const datos = JSON.parse(texto)
  assert.deepEqual(datos.tokens[0], { texto: '[NOMBRE]', anonimizado: true, tipo: 'NOMBRE', metodo: 'ia' })
  assert.equal(datos.metadatos.total_excluidas_manualmente, 1)
  assert.equal(datos.metadatos.total_anonimizados, 1)
})
