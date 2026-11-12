// Convierte caracteres especiales en entidades HTML para mostrar texto como contenido,
// evitando que se interprete como marcado.
export function escapeHtml(str) {
  return String(str)
    .replace(/&/g, '&amp;').replace(/</g, '&lt;')
    .replace(/>/g, '&gt;').replace(/"/g, '&quot;')
}

// Indica si el texto original del token es un número entero, opcionalmente seguido
// de una letra (por ejemplo, "12" o "12A").
export function isNumericToken(tok) {
  return /^\d+[A-Za-z]?$/.test(tok.original.trim())
}
