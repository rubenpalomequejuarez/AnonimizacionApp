// ===========================================
// ALINEACIÓN ORIGINAL ↔ ANONIMIZADO
// Funciones puras (sin DOM) para poder probarlas con Node.
//
// El backend devuelve texto, no posiciones. Para saber qué palabras del
// original sustituye cada etiqueta se buscan "anclas": palabras normales del
// texto anonimizado que también aparecen en el original. Lo que queda entre
// dos anclas es un "hueco":
//   - si en el hueco del texto anonimizado hay etiquetas, las palabras
//     originales del hueco se reparten entre ellas;
//   - si el hueco del original no tiene nada enfrente, el backend lo eliminó
//     (firma electrónica, códigos de verificación...);
//   - en cualquier otro caso, las palabras originales se quedan como están.
//
// Así se toleran los cambios que hace el backend y que rompían la antigua
// comparación posición a posición: espacios colapsados, etiquetas repetidas
// fusionadas, una etiqueta que sustituye varias palabras, puntuación pegada
// a la etiqueta ("[NOMBRE],") y bloques de firma eliminados.
// ===========================================

// Una palabra marcada como eliminada por el backend (no se muestra).
export const ELIMINADA = Object.freeze({ eliminada: true })

// Orden de prioridad cuando varios métodos marcan la misma palabra.
export const METODOS = ['ia', 'regex', 'diccionario']

const TAG_RE = /\[([A-ZÁÉÍÓÚÑ]+)\]/

// Distancia máxima para aceptar un ancla sin confirmar con la palabra siguiente.
const VENTANA_SIN_CONFIRMAR = 5

export function tokenizar(texto) {
  return (texto || '').split(/\s+/).filter(Boolean)
}

const igual = (a, b) => a.toLowerCase() === b.toLowerCase()
const esTag = tok => TAG_RE.test(tok)

/**
 * Etiqueta cada palabra del original según un texto anonimizado.
 * Devuelve un array de la misma longitud que `palabras` con:
 *   null                      -> palabra sin cambios
 *   ELIMINADA                 -> el backend la quitó
 *   { tag: '[NOMBRE]', grupo } -> sustituida; las palabras con el mismo grupo
 *                                forman una sola entidad
 */
export function etiquetarPalabras(palabras, textoAnon) {
  const anon = tokenizar(textoAnon)
  const etiquetas = new Array(palabras.length).fill(null)
  let grupo = 0
  let inicioHueco = 0     // primera palabra del original sin emparejar
  let tagsHueco = []      // etiquetas encontradas desde la última ancla
  let anonSueltas = false // palabras del anonimizado sin pareja en este hueco

  // Busca la posición en el original de la palabra anon[j]. Para no anclar
  // palabras comunes ("de", "la") en el sitio equivocado, se exige que la
  // palabra siguiente también coincida, salvo que sea una etiqueta.
  function buscarAncla(j) {
    const tok = anon[j]
    const sig = anon[j + 1]
    let primeraSinConfirmar = -1
    for (let k = inicioHueco; k < palabras.length; k++) {
      if (!igual(palabras[k], tok)) continue
      if (!sig || esTag(sig) || (k + 1 < palabras.length && igual(palabras[k + 1], sig))) return k
      if (primeraSinConfirmar === -1) primeraSinConfirmar = k
    }
    return primeraSinConfirmar !== -1 && primeraSinConfirmar - inicioHueco <= VENTANA_SIN_CONFIRMAR
      ? primeraSinConfirmar : -1
  }

  // Asigna las palabras originales [inicioHueco, fin) a las etiquetas del hueco.
  function cerrarHueco(fin) {
    const n = fin - inicioHueco
    if (n > 0 && tagsHueco.length) {
      // Una palabra por etiqueta; las que sobran van a la primera
      // (p. ej. "Juan Pérez García" -> un solo [NOMBRE]).
      let k = inicioHueco
      tagsHueco.forEach((tag, t) => {
        const cuantas = t === 0 ? Math.max(1, n - (tagsHueco.length - 1)) : 1
        const g = grupo++
        for (let c = 0; c < cuantas && k < fin; c++) etiquetas[k++] = { tag, grupo: g }
      })
    } else if (n > 0 && !anonSueltas) {
      for (let k = inicioHueco; k < fin; k++) etiquetas[k] = ELIMINADA
    }
  }

  for (let j = 0; j < anon.length; j++) {
    const tok = anon[j]
    if (esTag(tok)) { tagsHueco.push(tok.match(TAG_RE)[0]); continue }
    const k = buscarAncla(j)
    if (k === -1) { anonSueltas = true; continue }
    cerrarHueco(k)
    inicioHueco = k + 1
    tagsHueco = []
    anonSueltas = false
  }
  cerrarHueco(palabras.length)
  return etiquetas
}

/**
 * Combina los resultados de los métodos activos sobre las palabras del original.
 * `textos` = { ia, regex, diccionario }, con null en los métodos desactivados.
 * Devuelve por palabra: null | ELIMINADA | { tag, metodo, clave }.
 * `clave` identifica la entidad: palabras contiguas con la misma clave van juntas.
 */
export function combinarMetodos(palabras, textos) {
  const porMetodo = METODOS
    .filter(m => textos[m] != null)
    .map(m => ({ metodo: m, etiquetas: etiquetarPalabras(palabras, textos[m]) }))

  return palabras.map((_, i) => {
    let eliminada = false
    for (const { metodo, etiquetas } of porMetodo) {
      const e = etiquetas[i]
      if (e === ELIMINADA) { eliminada = true; continue }
      if (e) return { tag: e.tag, metodo, clave: `${metodo}:${e.grupo}` }
    }
    return eliminada ? ELIMINADA : null
  })
}

/**
 * Convierte las etiquetas por palabra en una secuencia de fragmentos:
 *   { tipo: 'texto', texto }                          palabra sin cambios
 *   { tipo: 'entidad', texto, tag, metodo, indices }  entidad anonimizada
 * Las palabras eliminadas no aparecen.
 */
export function agruparFragmentos(palabras, etiquetas) {
  const fragmentos = []
  let i = 0
  while (i < palabras.length) {
    const e = etiquetas[i]
    if (e === ELIMINADA) { i++; continue }
    if (!e) { fragmentos.push({ tipo: 'texto', texto: palabras[i] }); i++; continue }
    let j = i + 1
    while (j < palabras.length && etiquetas[j] && etiquetas[j].clave === e.clave) j++
    const indices = []
    for (let k = i; k < j; k++) indices.push(k)
    fragmentos.push({ tipo: 'entidad', texto: palabras.slice(i, j).join(' '), tag: e.tag, metodo: e.metodo, indices })
    i = j
  }
  return fragmentos
}

// Normaliza un fragmento para compararlo con las exclusiones del usuario.
export const claveExclusion = texto => texto.toLowerCase().trim()
