// Tests de la alineación original ↔ anonimizado (src/anonymize/align.js).
// Ejecutar con:  npm test
import { test } from 'node:test'
import assert from 'node:assert/strict'

import {
  tokenizar, etiquetarPalabras, combinarMetodos, agruparFragmentos, ELIMINADA,
} from '../../src/anonymize/align.js'

// Devuelve el resultado como lo vería el usuario: "[TAG]{original}" para las
// entidades y el texto tal cual para el resto.
function ver(original, textos) {
  const palabras = tokenizar(original)
  return agruparFragmentos(palabras, combinarMetodos(palabras, textos))
    .map(f => f.tipo === 'texto' ? f.texto : `${f.tag}{${f.texto}}${f.metodo}`)
    .join(' ')
}

test('sustitución simple palabra a palabra', () => {
  assert.equal(
    ver('Hola Juan, ¿qué tal?', { ia: 'Hola [NOMBRE] ¿qué tal?' }),
    'Hola [NOMBRE]{Juan,}ia ¿qué tal?')
})

test('una etiqueta que sustituye varias palabras forma una sola entidad', () => {
  assert.equal(
    ver('Firma Juan Pérez García en Sevilla', { ia: 'Firma [NOMBRE] en [LUGAR]' }),
    'Firma [NOMBRE]{Juan Pérez García}ia en [LUGAR]{Sevilla}ia')
})

test('teléfono de varias palabras al final del texto', () => {
  assert.equal(
    ver('Llame al 612 345 678', { regex: 'Llame al [TEL]' }),
    'Llame al [TEL]{612 345 678}regex')
})

test('espacios múltiples en el original no desplazan las etiquetas', () => {
  assert.equal(
    ver('Hola   Juan  y  Ana', { ia: 'Hola [NOMBRE] y [NOMBRE]' }),
    'Hola [NOMBRE]{Juan}ia y [NOMBRE]{Ana}ia')
})

test('el bloque de firma eliminado por el backend no se muestra', () => {
  const original = 'Resolución de Juan. Es copia auténtica de documento electrónico Fin del texto'
  const anon     = 'Resolución de Juan. Fin del texto'
  assert.equal(ver(original, { regex: anon }), 'Resolución de Juan. Fin del texto')
})

test('LIMITACIÓN CONOCIDA: firma eliminada justo después de una etiqueta', () => {
  // El texto anonimizado no dice dónde acaba la entidad y empieza la firma,
  // así que la firma queda dentro de la etiqueta. Es seguro (sigue oculta),
  // pero al restaurar la etiqueta se vería también la firma.
  const original = 'Resolución de Juan. FIRMADO POR MARIA LOPEZ 01/02/2024 Fin del texto'
  const anon     = 'Resolución de [NOMBRE] Fin del texto'
  assert.equal(ver(original, { ia: anon }),
    'Resolución de [NOMBRE]{Juan. FIRMADO POR MARIA LOPEZ 01/02/2024}ia Fin del texto')
})

test('las etiquetas eliminadas antes no desplazan el resto (antes se perdía la alineación)', () => {
  const original = 'Puede verificar la integridad de este documento indicando el código de VERIFICACIÓN Don Juan vive aquí'
  const anon     = 'Don [NOMBRE] vive aquí'
  assert.equal(ver(original, { ia: anon }), 'Don [NOMBRE]{Juan}ia vive aquí')
})

test('etiqueta con puntuación pegada se reconoce como etiqueta', () => {
  const etiquetas = etiquetarPalabras(tokenizar('Visto Juan, firma'), 'Visto [NOMBRE], firma')
  assert.deepEqual(etiquetas.map(e => e && e.tag), [null, '[NOMBRE]', null])
})

test('palabras comunes no se anclan en el sitio equivocado', () => {
  // "de" aparece dentro del nombre; debe anclarse en "de Sevilla", no en "Juan de Dios".
  assert.equal(
    ver('Juan de Dios de Sevilla', { ia: '[NOMBRE] de Sevilla' }),
    '[NOMBRE]{Juan de Dios}ia de Sevilla')
})

test('prioridad IA > regex > diccionario y combinación de métodos', () => {
  const original = 'Juan llamó al 612345678 desde Alfa'
  assert.equal(
    ver(original, {
      ia: '[NOMBRE] llamó al 612345678 desde Alfa',
      regex: 'Juan llamó al [TEL] desde Alfa',
      diccionario: '[CENSURADO] llamó al 612345678 desde [CENSURADO]',
    }),
    '[NOMBRE]{Juan}ia llamó al [TEL]{612345678}regex desde [CENSURADO]{Alfa}diccionario')
})

test('un método desactivado (null) no participa', () => {
  assert.equal(ver('Hola Juan', { ia: null, regex: null, diccionario: 'Hola [CENSURADO]' }),
    'Hola [CENSURADO]{Juan}diccionario')
})

test('sin cambios: todas las palabras quedan como texto', () => {
  const palabras = tokenizar('nada que ocultar')
  assert.deepEqual(etiquetarPalabras(palabras, 'nada que ocultar'), [null, null, null])
})

test('texto anonimizado vacío marca todo como eliminado', () => {
  const palabras = tokenizar('solo firma')
  assert.deepEqual(etiquetarPalabras(palabras, ''), [ELIMINADA, ELIMINADA])
})
