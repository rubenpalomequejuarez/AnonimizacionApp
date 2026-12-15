// Estado compartido de la aplicación.
// Lo que se reasigna vive como propiedad de `state`: un módulo no puede
// reasignar un `let` importado de otro.

export const state = {
  // Documento PDF abierto, página actual y cantidad total de páginas.
  pdfDoc:              null,
  pageNum:             1,
  totalPages:          0,
  // Relaciona cada etiqueta visible con el texto original que se puede restaurar.
  originalMap:         [],
  // Texto extraído de la página actual y palabras que el usuario excluyó manualmente.
  textoOriginalActual: '',
  palabrasExcluidas:   new Set(),
  // Usuario de la sesión iniciada: { username, role }.
  usuario:             null,
  // ID del índice temporal actual: si es null, la interfaz mantiene deshabilitado el envío.
  // El historial corto se manda a la API para conservar referencias entre turnos.
  chatDocumentId:      null,
  chatHistory:         [],
}

// Métodos de anonimización activos y tipos de entidad que procesa la IA.
export const modoConfig = {
  ia:          true,
  regex:       false,
  diccionario: false,
  tiposIA:     new Set(['NOMBRE','LUGAR','ORGANIZACION','FECHA','PROFESION','EDAD','EMAIL','TEL','DNI'])
}
